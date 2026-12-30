"""Stage 8: merchant data isolation, time limits and safe errors, in PostgreSQL. Invented data only."""

from __future__ import annotations

import asyncio
import json
from datetime import datetime, timezone
import os
import time
import unittest
from unittest.mock import patch

import psycopg

from api import db
from api.db import apply_migrations, connect, is_busy, merchant_connect
from api.main import create_app
from api.repositories.test_mode import TestModeRepository
from api.services.merchant_orders import MerchantOrderService
from api.services.review_desk import ReviewDeskService
from tests.merchant_sign_in import as_reviewer
from tests.test_review_desk import order, settings

DSN = os.environ.get("REVIEWBOUND_MERCHANT_SAFETY_TEST_DATABASE_URL")
READY = unittest.skipUnless(DSN, "set the merchant safety database")
MINE, THEIRS = "c" * 64, "d" * 64
NOW = datetime(2026, 12, 26, 12, tzinfo=timezone.utc)
TABLES = ("merchant_refund_events", "merchant_refund_intents", "merchant_payment_outcomes",
          "merchant_review_decisions", "merchant_review_overrides", "merchant_case_locks", "merchant_value_cutoffs",
          "merchant_order_audit_events", "merchant_order_versions", "merchant_orders", "test_mode_entity_states")


class Answer:
    def __init__(self, status_code, headers, body):
        self.status_code, self.headers, self.text = status_code, headers, body.decode()

    def json(self):
        return json.loads(self.text or "null")


async def call(app, method, path, *, json_body=None):
    body = b"" if json_body is None else json.dumps(json_body).encode()
    sent, raw_path = [], path.split("?")[0]
    query = path.split("?", 1)[1] if "?" in path else ""

    async def receive():
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message):
        sent.append(message)

    await app({"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method,
               "scheme": "http", "path": raw_path, "raw_path": raw_path.encode(), "query_string": query.encode(),
               "root_path": "", "headers": [(b"host", b"test"), (b"content-type", b"application/json")],
               "client": ("127.0.0.1", 1), "server": ("test", 80)}, receive, send)
    start = next(m for m in sent if m["type"] == "http.response.start")
    headers = {k.decode().lower(): v.decode() for k, v in start["headers"]}
    return Answer(start["status"], headers, b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body"))


@READY
class MerchantSafety(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        apply_migrations(DSN)

    def setUp(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute(f"TRUNCATE {', '.join(TABLES)} CASCADE")
        self.app = as_reviewer(create_app(DSN, test_mode_settings=settings(MINE)), DSN, settings(MINE))

    def call(self, method, path, body=None):
        return asyncio.run(call(self.app, method, path, json_body=body))

    def seed(self, fingerprint, name):
        MerchantOrderService(DSN, settings(fingerprint)).register(order(f"order_{name}"), NOW)
        with connect(DSN, autocommit=True) as connection:
            connection.execute(
                """INSERT INTO test_mode_entity_states (environment, account_fingerprint, payment_id, order_id, status,
                       amount, currency, source_event_id, source_time)
                   VALUES ('test', %s, %s, %s, 'captured', 1000, 'INR', %s, '2026-12-26 09:59:00+00')""",
                (fingerprint, f"pay_{name}", f"order_{name}", f"evt_{name}"))

    def test_another_account_s_orders_and_payments_are_never_seen_or_changed(self):
        self.seed(THEIRS, "T1")
        theirs = ReviewDeskService(DSN, settings(THEIRS))
        lock = theirs.open_case("order_T1", {"reviewer": "ravi", "minutes_available": 60})
        theirs.decide("order_T1", {"reviewer": "ravi", "lock_token": lock["lock_token"], "action": "cancel",
                                   "reason": "Customer asked to cancel"})
        for method, path, body in (
                ("GET", "/merchant/orders/order_T1", None), ("GET", "/merchant/payments/pay_T1", None),
                ("GET", "/merchant/cases/order_T1/file", None),
                ("POST", "/merchant/cases/order_T1/open", {"minutes_available": 60}),
                ("POST", "/merchant/payments/pay_T1/refunds", {}),
                ("POST", "/merchant/payments/pay_T1/outcomes",
                 {"outcome": "fraud_dispute", "source": "synthetic_demo"})):
            with self.subTest(path=path, method=method):
                self.assertEqual(404, self.call(method, path, body).status_code)
        queue = self.call("GET", "/merchant/queue?minutes=60").json()
        self.assertNotIn("order_T1", repr(queue))
        with connect(DSN) as connection:
            counts = connection.execute("""SELECT (SELECT count(*) FROM merchant_refund_intents),
                                                  (SELECT count(*) FROM merchant_payment_outcomes),
                                                  (SELECT count(*) FROM merchant_case_locks WHERE account_fingerprint = %s)""",
                                        (MINE,)).fetchone()
        self.assertEqual((0, 0, 0), counts)

    def test_merchant_connections_carry_the_limits(self):
        with merchant_connect(DSN) as connection:
            shown = [connection.execute(f"SHOW {name}").fetchone()[0] for name in db.MERCHANT_LIMITS_MS]
        self.assertEqual(["4s", "8s", "30s"], shown)

    def test_a_held_lock_gives_busy_quickly_instead_of_waiting(self):
        self.seed(MINE, "M1")
        key = TestModeRepository._advisory_key(("test", MINE, "order", "order_M1"))
        holder = psycopg.connect(DSN)
        try:
            holder.execute("SELECT pg_advisory_xact_lock(%s)", (key,))
            with patch.dict(db.MERCHANT_LIMITS_MS, {"lock_timeout": 200}):
                started = time.monotonic()
                answer = self.call("POST", "/merchant/cases/order_M1/open", {"minutes_available": 60})
                waited = time.monotonic() - started
        finally:
            holder.rollback()
            holder.close()
        self.assertEqual((503, "busy_try_again", "2"),
                         (answer.status_code, answer.json()["code"], answer.headers.get("retry-after")))
        self.assertLess(waited, 3)
        self.assertEqual(201, self.call("POST", "/merchant/cases/order_M1/open",
                                        {"minutes_available": 60}).status_code)

    def test_a_slow_statement_is_ended(self):
        with patch.dict(db.MERCHANT_LIMITS_MS, {"statement_timeout": 100}), merchant_connect(DSN) as connection:
            with self.assertRaises(psycopg.Error) as caught:
                connection.execute("SELECT pg_sleep(2)")
        self.assertTrue(is_busy(caught.exception))

    def test_unexpected_errors_log_the_type_only_and_answer_without_values(self):
        secret = "cust_secret_4242"
        with patch.object(ReviewDeskService, "case_file", side_effect=ValueError(secret)), \
                self.assertLogs("reviewbound.review_desk", "ERROR") as logs:
            answer = self.call("GET", "/merchant/cases/order_X/file")
        self.assertEqual((503, "review_desk_unavailable"), (answer.status_code, answer.json()["code"]))
        self.assertNotIn(secret, answer.text + " ".join(logs.output))
        self.assertIn("ValueError", " ".join(logs.output))
        with patch.object(MerchantOrderService, "order_view", side_effect=RuntimeError(secret)), \
                self.assertLogs("reviewbound.merchant", "ERROR") as logs:
            answer = self.call("GET", "/merchant/orders/order_X")
        self.assertEqual(503, answer.status_code)
        self.assertNotIn(secret, answer.text + " ".join(logs.output))

    def test_request_limits_on_every_writing_route(self):
        huge = {"reviewer": "x" * 70_000}
        for path in ("/merchant/cases/order_A/open", "/merchant/cases/order_A/decisions",
                     "/merchant/payments/pay_A/refunds", "/merchant/refunds/1/confirm",
                     "/merchant/payments/pay_A/outcomes", "/merchant/economics/break-even"):
            with self.subTest(path=path):
                self.assertEqual(413, self.call("POST", path, huge).status_code)
        self.assertEqual(413, self.call("POST", "/merchant/orders", huge).status_code)
        for bad in ("/merchant/orders/bad%20id", "/merchant/payments/pay-1", "/merchant/cases/a%2Fb/file"):
            with self.subTest(path=bad):
                self.assertIn(self.call("GET", bad).status_code, (404, 422))
