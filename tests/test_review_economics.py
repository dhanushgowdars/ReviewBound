"""Stage 7: review economics and the pure refund rules. Invented numbers only."""

from __future__ import annotations

from unittest import TestCase

from core import refunds as rf
from core import review_economics as econ

EXAMPLE = {"net_loss_per_fraud": 3000, "catch_rate": 0.7, "stoppable_rate": 0.8, "review_cost": 20,
           "good_order_cost": 50}


class BreakEven(TestCase):
    def test_the_reconciliation_example_is_reproduced(self):
        result = econ.break_even(EXAMPLE, 0.3)
        self.assertAlmostEqual(70 / 1730, result["break_even_share"]["low"])
        self.assertAlmostEqual(449.0, result["net_per_review"]["low"])
        self.assertEqual("Your assumptions", result["label"])
        self.assertIn("1 in 24 checked orders", result["sentence"])

    def test_ranges_give_a_range_and_never_a_saving(self):
        ranged = {**EXAMPLE, "catch_rate": {"low": 0.5, "high": 0.9}, "review_cost": {"low": 10, "high": 40}}
        result = econ.break_even(ranged, {"low": 0.02, "high": 0.1})
        share = result["break_even_share"]
        self.assertLess(share["low"], share["high"])
        self.assertIn("between 1 in", result["sentence"])
        self.assertLess(result["net_per_review"]["low"], result["net_per_review"]["high"])
        self.assertNotIn("sav", repr(result).lower().replace("not a saving", ""))

    def test_assumptions_that_never_pay_are_said_plainly(self):
        never = {**EXAMPLE, "catch_rate": 0, "good_order_cost": 0}
        self.assertIn("does not pay for itself", econ.break_even(never)["sentence"])
        some = {**EXAMPLE, "catch_rate": {"low": 0, "high": 0.7}, "good_order_cost": 0}
        self.assertTrue(econ.break_even(some)["never_pays_for_some_assumptions"])

    def test_bad_inputs_are_refused(self):
        for bad in ({**EXAMPLE, "catch_rate": 1.5}, {**EXAMPLE, "review_cost": -1},
                    {**EXAMPLE, "review_cost": {"low": 5, "high": 1}}, {"net_loss_per_fraud": 1},
                    {**EXAMPLE, "fraud_rate_from_history": 0.03}, {**EXAMPLE, "review_cost": float("nan")}):
            with self.subTest(bad=bad), self.assertRaises(econ.EconomicsRefused):
                econ.break_even(bad)


class RefundRules(TestCase):
    OK = dict(environment="test", payment_status="captured", payment_amount=1000, order_amount=1000,
              fulfilment_state="not_dispatched", last_decision="cancel", outcome="unknown", open_refund=False)

    def test_every_condition_of_the_lifecycle_is_checked(self):
        self.assertTrue(rf.eligibility(**self.OK).eligible)
        for change, code in (({"environment": "live"}, "not_test_mode"),
                             ({"payment_status": "authorized"}, "payment_not_captured"),
                             ({"payment_amount": 900}, "payment_amount_differs"),
                             ({"fulfilment_state": "dispatched"}, "already_dispatched"),
                             ({"last_decision": "hold_dispatch"}, "order_not_cancelled"),
                             ({"outcome": "other_dispute"}, "disputed"),
                             ({"open_refund": True}, "refund_already_exists")):
            with self.subTest(change=change):
                result = rf.eligibility(**{**self.OK, **change})
                self.assertFalse(result.eligible)
                self.assertIn(code, result.reasons)
        self.assertTrue(rf.eligibility(**{**self.OK, "outcome": "no_dispute_120_days"}).eligible)

    def test_sending_is_locked_and_the_lifecycle_only_moves_forward(self):
        self.assertFalse(rf.REFUND_SENDING_APPROVED)
        rf.check_move("proposed", "confirmed")
        with self.assertRaisesRegex(rf.RefundRefused, "locked"):
            rf.check_move("confirmed", "sent")
        for current, new in (("confirmed", "proposed"), ("processed", "failed"), ("expired", "confirmed")):
            with self.subTest(current=current, new=new), self.assertRaises(rf.RefundRefused):
                rf.check_move(current, new)

    def test_one_key_per_payment(self):
        key = rf.idempotency_key("a" * 64, "pay_1")
        self.assertEqual(key, rf.idempotency_key("a" * 64, "pay_1"))
        self.assertNotEqual(key, rf.idempotency_key("a" * 64, "pay_2"))
        self.assertNotEqual(key, rf.idempotency_key("b" * 64, "pay_1"))
        self.assertEqual(40, len(key))

    def test_reconciliation_never_invents_a_provider_answer(self):
        sent = {"state": "sent", "payment_id": "pay_1", "amount": 1000, "currency": "INR"}
        self.assertEqual("unknown", rf.reconcile(sent, None)["next_state"])
        self.assertEqual("processed", rf.reconcile(sent, {**sent, "status": "processed"})["next_state"])
        self.assertEqual("mismatch", rf.reconcile(sent, {**sent, "amount": 500, "status": "processed"})["result"])
        confirmed = {**sent, "state": "confirmed"}
        warned = rf.reconcile(confirmed, {**sent, "status": "processed"})
        self.assertEqual(("provider_refund_without_send", "confirmed"), (warned["result"], warned["next_state"]))
        self.assertEqual("nothing_to_compare", rf.reconcile(confirmed, None)["result"])
