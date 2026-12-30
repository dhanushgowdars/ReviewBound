"""Stage 7: refund proposal and confirmation in PostgreSQL and through the API. Nothing is sent."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import os
import threading
import unittest

import psycopg

from api.db import apply_migrations, connect
from api.main import create_app
from api.services.merchant_orders import MerchantOrderService
from api.services.refunds import RefundService
from api.services.review_desk import DeskRefused, ReviewDeskService
from core import refunds as rf
from tests.merchant_sign_in import as_reviewer
from tests.test_review_desk import order, settings
from tests.test_test_mode_view import call

DSN = os.environ.get("REVIEWBOUND_REFUND_TEST_DATABASE_URL")
READY = unittest.skipUnless(DSN, "set the refund database")
FINGERPRINT = "c" * 64
NOW = datetime(2026, 12, 26, 12, tzinfo=timezone.utc)
TABLES = ("merchant_refund_events", "merchant_refund_intents", "merchant_payment_outcomes",
          "merchant_review_decisions", "merchant_review_overrides", "merchant_case_locks", "merchant_value_cutoffs",
          "merchant_order_audit_events", "merchant_order_versions", "merchant_orders", "test_mode_entity_states")


@READY
class Refunds(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        apply_migrations(DSN)

    def setUp(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute(f"TRUNCATE {', '.join(TABLES)} CASCADE")
        self.orders = MerchantOrderService(DSN, settings())
        self.desk = ReviewDeskService(DSN, settings())
        self.refunds = RefundService(DSN, settings())

    def sql(self, statement, *args):
        with connect(DSN, autocommit=True) as connection:
            return connection.execute(statement, args)

    def cancelled(self, name, amount=1000, payment_amount=None, decision="cancel", status="captured"):
        body = order(f"order_{name}", amount=amount)
        self.orders.register(body, NOW)
        self.sql("""INSERT INTO test_mode_entity_states (environment, account_fingerprint, payment_id, order_id, status,
                        amount, currency, source_event_id, source_time)
                    VALUES ('test', %s, %s, %s, %s, %s, 'INR', %s, '2026-12-26 09:59:00+00')""",
                 FINGERPRINT, f"pay_{name}", f"order_{name}", status,
                 amount if payment_amount is None else payment_amount, f"evt_{name}")
        if decision:
            lock = self.desk.open_case(f"order_{name}", {"reviewer": "asha", "minutes_available": 60})
            self.desk.decide(f"order_{name}", {"reviewer": "asha", "lock_token": lock["lock_token"],
                                               "action": decision, "reason": "Customer asked to cancel"})
        return f"pay_{name}"

    def refused(self, code, fn, *args, **kwargs):
        with self.assertRaises(DeskRefused) as caught:
            fn(*args, **kwargs)
        self.assertEqual(code, caught.exception.code, caught.exception.detail)
        return caught.exception

    def propose(self, payment_id, reviewer="asha"):
        return self.refunds.propose(payment_id, {"reviewer": reviewer})

    def confirm(self, proposal, reviewer="asha", **changes):
        body = {"reviewer": reviewer, "confirm_token": proposal["confirm_token"], "amount": proposal["amount"],
                "currency": proposal["currency"], **changes}
        return self.refunds.confirm(proposal["intent_id"], body)

    def test_propose_then_confirm_saves_the_key_and_sends_nothing(self):
        payment = self.cancelled("R1")
        proposal = self.propose(payment)
        self.assertEqual(("proposed", 1000, "INR", False), (proposal["state"], proposal["amount"],
                                                             proposal["currency"], proposal["sent"]))
        self.assertIn("fee and GST", proposal["fee_warning"])
        confirmed = self.confirm(proposal)
        self.assertEqual("confirmed", confirmed["state"])
        self.assertIn("Not sent", confirmed["note"])
        key = self.sql("SELECT idempotency_key FROM merchant_refund_intents").fetchone()[0]
        self.assertEqual(rf.idempotency_key(FINGERPRINT, payment), key)
        self.assertEqual(["proposed", "confirmed"],
                         [r[0] for r in self.sql("SELECT to_state FROM merchant_refund_events ORDER BY event_id")])
        with self.assertRaisesRegex(rf.RefundRefused, "locked"):
            self.refunds.send(proposal["intent_id"])

    def test_the_same_confirmation_again_changes_nothing(self):
        proposal = self.propose(self.cancelled("R2"))
        first = self.confirm(proposal)
        again = self.confirm(proposal)
        self.assertEqual(first["confirmed_at"], again["confirmed_at"])
        self.assertEqual(1, self.sql("SELECT count(*) FROM merchant_refund_intents").fetchone()[0])
        self.refused("refund_not_proposed", self.confirm, proposal, "ravi")

    def test_only_one_refund_per_payment_even_at_the_same_moment(self):
        payment = self.cancelled("R3")
        barrier = threading.Barrier(2)

        def attempt(reviewer):
            barrier.wait()
            try:
                return self.propose(payment, reviewer)["state"]
            except DeskRefused as refused:
                return refused.code

        with ThreadPoolExecutor(2) as pool:
            results = sorted(pool.map(attempt, ["asha", "ravi"]))
        self.assertEqual(["proposed", "refund_not_allowed"], results)
        self.assertEqual(1, self.sql("SELECT count(*) FROM merchant_refund_intents").fetchone()[0])

    def test_the_amount_must_be_repeated_and_the_token_is_needed(self):
        proposal = self.propose(self.cancelled("R4"))
        self.refused("amount_not_repeated", self.confirm, proposal, "asha", amount=999)
        self.refused("amount_not_repeated", self.confirm, proposal, "asha", currency="USD")
        self.refused("refund_not_found", self.confirm, proposal, "asha",
                     confirm_token="00000000-0000-0000-0000-000000000000")
        self.assertEqual("proposed", self.refunds.read(proposal["intent_id"])["state"])

    def test_an_expired_proposal_cannot_be_confirmed_and_a_new_one_may_follow(self):
        payment = self.cancelled("R5")
        proposal = self.propose(payment)
        with connect(DSN, autocommit=True) as connection:
            connection.execute("ALTER TABLE merchant_refund_intents DISABLE TRIGGER merchant_refund_intents_protect")
            connection.execute("UPDATE merchant_refund_intents SET confirm_by = proposed_at")
            connection.execute("ALTER TABLE merchant_refund_intents ENABLE TRIGGER merchant_refund_intents_protect")
        self.refused("confirmation_expired", self.confirm, proposal)
        self.assertEqual("expired", self.refunds.read(proposal["intent_id"])["state"])
        self.assertEqual("proposed", self.propose(payment)["state"])

    def test_refunds_follow_every_rule_of_the_lifecycle(self):
        cases = {
            "order_not_cancelled": self.cancelled("R6", decision="hold_dispatch"),
            "payment_amount_differs": self.cancelled("R7", payment_amount=900),
        }
        no_decision = self.cancelled("R8", decision=None)
        for code, payment in cases.items():
            with self.subTest(code=code):
                self.assertIn(code, self.refused("refund_not_allowed", self.propose, payment).detail)
        self.assertIn("order_not_cancelled", self.refused("refund_not_allowed", self.propose, no_decision).detail)
        disputed = self.cancelled("R9")
        self.desk.record_outcome(disputed, {"outcome": "fraud_dispute", "source": "synthetic_demo", "recorded_by": "asha"})
        self.assertIn("disputed", self.refused("refund_not_allowed", self.propose, disputed).detail)

    def test_facts_that_change_after_proposing_stop_the_confirmation(self):
        payment = self.cancelled("R10")
        proposal = self.propose(payment)
        self.orders.register(order("order_R10", updated="2026-12-26T11:00:00+00:00", state="dispatched"), NOW)
        self.assertIn("already_dispatched", self.refused("refund_not_allowed", self.confirm, proposal).detail)

    def test_the_database_keeps_money_facts_and_the_lifecycle(self):
        proposal = self.propose(self.cancelled("R11"))
        for change in ("amount = 1", "idempotency_key = repeat('0', 40)", "state = 'sent'"):
            with self.subTest(change=change), self.assertRaisesRegex(psycopg.Error, "never change|cannot move"):
                self.sql(f"UPDATE merchant_refund_intents SET {change}")
        with self.assertRaisesRegex(psycopg.Error, "append-only"):
            self.sql("DELETE FROM merchant_refund_intents")
        self.assertEqual("proposed", self.refunds.read(proposal["intent_id"])["state"])

    def test_routes_and_the_break_even_calculator(self):
        app = as_reviewer(create_app(DSN, test_mode_settings=settings()), DSN, settings())
        payment = self.cancelled("R12")
        made = asyncio.run(call(app, "POST", f"/merchant/payments/{payment}/refunds", json_body={}))
        self.assertEqual(201, made.status_code)
        body = made.json()
        done = asyncio.run(call(app, "POST", f"/merchant/refunds/{body['intent_id']}/confirm", json_body={
            "confirm_token": body["confirm_token"], "amount": 1000, "currency": "INR"}))
        self.assertEqual((200, "confirmed", False), (done.status_code, done.json()["state"], done.json()["sent"]))
        self.assertEqual(404, asyncio.run(call(app, "POST", "/merchant/payments/pay_Nope/refunds",
                                               json_body={})).status_code)
        self.assertEqual(401, asyncio.run(call(create_app(DSN, test_mode_settings=settings()), "POST",
                                               f"/merchant/refunds/{body['intent_id']}/confirm", json_body={
            "confirm_token": body["confirm_token"], "amount": 1000, "currency": "INR"})).status_code)
        economics = asyncio.run(call(app, "POST", "/merchant/economics/break-even", json_body={"assumptions": {
            "net_loss_per_fraud": 3000, "catch_rate": 0.7, "stoppable_rate": 0.8, "review_cost": 20,
            "good_order_cost": 50}}))
        self.assertEqual((200, "Your assumptions"), (economics.status_code, economics.json()["label"]))
        bad = asyncio.run(call(app, "POST", "/merchant/economics/break-even",
                               json_body={"assumptions": {"catch_rate": 9}}))
        self.assertEqual((422, "invalid_assumptions"), (bad.status_code, bad.json()["code"]))
