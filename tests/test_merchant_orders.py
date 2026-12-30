"""Stage 3: merchant orders in PostgreSQL and through the API. Invented orders and payments only."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json
import os
import unittest
from unittest import mock

import psycopg

from api.config import TestModeSettings
from api.db import apply_migration, apply_migrations, connect, discover_migrations
from api.main import create_app
from tests.merchant_sign_in import as_reviewer
from api.repositories.merchant_orders import MerchantOrderRepository, OrderVersionConflict
from api.repositories.replay import persist_snapshot
from api.services.merchant_orders import MerchantOrderService
from api.webhook_app import create_webhook_app
from core import merchant_contract as contract
from core.demo_scorer import DEMO_MODEL_VERSION
from core.review_policy import POLICY_VERSION, Selection
from pipeline.prepare_replay import Provenance, ReplayEvent
from tests.test_test_mode_view import call
from tests.test_test_mode_webhooks import SECRET, signed

DSN = os.environ.get("REVIEWBOUND_MERCHANT_TEST_DATABASE_URL")
UPGRADE_DSN = os.environ.get("REVIEWBOUND_MERCHANT_UPGRADE_TEST_DATABASE_URL")
READY = unittest.skipUnless(DSN and UPGRADE_DSN, "set the merchant databases")
FINGERPRINT, OTHER = "a" * 64, "b" * 64
TABLES = ("merchant_order_audit_events", "merchant_order_versions", "merchant_orders",
          "test_mode_entity_states", "test_mode_audit_events", "test_mode_receipts")


def settings(fingerprint=FINGERPRINT):
    return TestModeSettings(evidence_source="local_fixture", account_fingerprint=fingerprint,
                            webhook_secret=SECRET)


def order(order_id="order_Demo001", updated="2026-12-25T10:00:00+00:00", **changes):
    body = {"contract_version": "merchant-order-v1", "order_id": order_id, "updated_at": updated,
            "amount": 1234, "currency": "INR",
            "items": [{"name": "Tea", "quantity": 2, "unit_amount": 617}],
            "fulfilment": {"state": "not_dispatched"}}
    body.update(changes)
    return {key: value for key, value in body.items() if value is not ...}


def payment_state(payment_id, order_id, *, status="captured", amount=1234, currency="INR",
                  fingerprint=FINGERPRINT, when="2026-12-25 09:59:00+00"):
    with connect(DSN, autocommit=True) as connection:
        connection.execute(
            """INSERT INTO test_mode_entity_states
                   (environment, account_fingerprint, payment_id, order_id, status, amount, currency,
                    source_event_id, source_time)
               VALUES ('test', %s, %s, %s, %s, %s, %s, %s, %s)""",
            (fingerprint, payment_id, order_id, status, amount, currency, f"evt_{payment_id}", when))


def count(table, where="true"):
    with connect(DSN) as connection:
        return connection.execute(f"SELECT count(*) FROM {table} WHERE {where}").fetchone()[0]


@READY
class MerchantOrderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        apply_migrations(DSN)

    def setUp(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute(f"TRUNCATE {', '.join(TABLES)} CASCADE")
        self.app = as_reviewer(create_app(DSN, test_mode_settings=settings()), DSN, settings())

    def post(self, body, app=None):
        raw = body if isinstance(body, bytes) else json.dumps(body).encode()
        return asyncio.run(call_raw(app or self.app, "/merchant/orders", raw))

    def get(self, path, app=None):
        return asyncio.run(call(app or self.app, "GET", path))

    # ---- registration and versions ---------------------------------------------------------

    def test_register_then_repeat_then_newer_then_late(self):
        first = self.post(order())
        self.assertEqual((201, "registered", 1, 1), (first.status_code, first.json()["disposition"],
                                                      first.json()["version"], first.json()["current_version"]))
        self.assertIn("Test Mode integration data", first.json()["data_label"])
        again = self.post(order())
        self.assertEqual((200, "exact_duplicate", 1), (again.status_code, again.json()["disposition"],
                                                       again.json()["version"]))
        # The same facts with keys in another order are the same content.
        shuffled = dict(reversed(list(order().items())))
        self.assertEqual("exact_duplicate", self.post(shuffled).json()["disposition"])
        newer = self.post(order(updated="2026-12-25T11:00:00+00:00", fulfilment={"state": "dispatched"}))
        self.assertEqual((201, "version_added", 2, 2), (newer.status_code, newer.json()["disposition"],
                                                        newer.json()["version"], newer.json()["current_version"]))
        late = self.post(order(updated="2026-12-25T10:30:00+00:00", fulfilment={"state": "cancelled"}))
        self.assertEqual((201, "late_version", 3, 2), (late.status_code, late.json()["disposition"],
                                                       late.json()["version"], late.json()["current_version"]))
        view = self.get("/merchant/orders/order_Demo001").json()
        self.assertEqual(2, view["current"]["version"])
        self.assertEqual("dispatched", view["current"]["order"]["fulfilment"]["state"])
        self.assertEqual([1, 2, 3], [v["version"] for v in view["versions"]])
        self.assertEqual([False, True, False], [v["current"] for v in view["versions"]])
        self.assertIn("late_version_kept", view["evidence"]["notices"])
        self.assertEqual(3, count("merchant_order_versions"))
        self.assertEqual(["order_registered", "order_version_added", "order_version_late"], audit())

    def test_the_same_time_with_other_content_is_refused(self):
        self.post(order())
        clash = self.post(order(amount=999))
        self.assertEqual((409, "order_version_conflict"), (clash.status_code, clash.json()["code"]))
        # The same instant written with another offset is the same time.
        clash = self.post(order(updated="2026-12-25T15:30:00+05:30", amount=999))
        self.assertEqual(409, clash.status_code)
        self.assertEqual(1, count("merchant_order_versions"))

    def test_concurrent_repeats_save_one_version(self):
        body = order()
        with ThreadPoolExecutor(6) as pool:
            results = list(pool.map(lambda _: self.post(body), range(6)))
        self.assertEqual(1, sorted(r.status_code for r in results).count(201))
        self.assertEqual({"registered", "exact_duplicate"}, {r.json()["disposition"] for r in results})
        self.assertEqual((1, 1), (count("merchant_orders"), count("merchant_order_versions")))

    def test_reordered_updates_end_on_the_latest_facts(self):
        times = ["2026-12-25T10:00:00+00:00", "2026-12-25T10:05:00+00:00", "2026-12-25T10:10:00+00:00"]
        states = ["not_dispatched", "dispatched", "delivered"]
        for i in (2, 0, 1):
            self.post(order(updated=times[i], fulfilment={"state": states[i]}))
        view = self.get("/merchant/orders/order_Demo001").json()
        self.assertEqual("delivered", view["current"]["order"]["fulfilment"]["state"])
        self.assertEqual(1, view["current"]["version"])

    def test_contract_errors_name_the_field_and_never_the_value(self):
        cases = [
            (order(amount="1234"), 422, "wrong_type", "amount"),
            (order(merchant_id="m_other"), 422, "unknown_field", "merchant_id"),
            (order(shipping_address={"country": "IN", "line1": "secret street 9"}), 422, "unknown_field",
             "shipping_address.line1"),
            (b"{not json", 422, "invalid_json", None),
            (b'{"amount": NaN}', 422, "invalid_json", None),
            (b"\xff\xfe", 422, "invalid_json", None),
            (b"x" * (contract.MAX_BODY_BYTES + 1), 413, "order_too_large", None),
        ]
        for body, status, code, field in cases:
            with self.subTest(code=code, field=field):
                response = self.post(body)
                self.assertEqual((status, code), (response.status_code, response.json()["code"]))
                self.assertEqual(field, response.json().get("field"))
                self.assertNotIn("secret street", json.dumps(response.json()))
                self.assertNotIn("m_other", json.dumps(response.json()))
        self.assertEqual(0, count("merchant_order_versions"))

    def test_without_a_merchant_scope_nothing_is_read_or_written(self):
        kept = {k: v for k, v in os.environ.items()
                if not k.startswith(("REVIEWBOUND_TEST_MODE", "REVIEWBOUND_RAZORPAY"))}
        with mock.patch.dict(os.environ, kept, clear=True):
            app = create_app(DSN)
            for response in (self.post(order(), app), self.get("/merchant/orders/order_Demo001", app),
                             self.get("/merchant/payments/pay_1", app)):
                self.assertEqual((503, "merchant_scope_not_configured"),
                                 (response.status_code, response.json()["code"]))
        self.assertEqual(0, count("merchant_order_versions"))

    def test_one_merchant_never_sees_another(self):
        self.post(order())
        payment_state("pay_A1", "order_Demo001")
        other = as_reviewer(create_app(DSN, test_mode_settings=settings(OTHER)), DSN, settings(OTHER))
        self.assertEqual(404, self.get("/merchant/orders/order_Demo001", other).status_code)
        self.assertEqual(404, self.get("/merchant/payments/pay_A1", other).status_code)
        # The other merchant registering the same Razorpay order ID gets its own record.
        self.assertEqual("registered", self.post(order(amount=1), other).json()["disposition"])
        self.assertEqual(1234, self.get("/merchant/orders/order_Demo001").json()["current"]["order"]["amount"])
        payment_state("pay_B1", "order_Demo001", fingerprint=OTHER)
        self.assertEqual(["pay_A1"], [p["payment_id"] for p in
                                      self.get("/merchant/orders/order_Demo001").json()["payments"]])

    def test_unknown_and_malformed_ids_are_not_found(self):
        for path in ("/merchant/orders/order_Missing", "/merchant/orders/not-an-order",
                     "/merchant/payments/pay_missing", "/merchant/payments/pay%20x"):
            with self.subTest(path=path):
                self.assertEqual(404, self.get(path).status_code)

    # ---- links, evidence and freshness ------------------------------------------------------

    def test_payment_before_order_then_linked(self):
        payment_state("pay_1", "order_Demo001")
        before = self.get("/merchant/payments/pay_1").json()
        self.assertIsNone(before["order"])
        self.assertEqual(["order_details_not_received"], before["notices"])
        self.assertIsNone(before["payment"]["matches_order"])
        self.post(order())
        after = self.get("/merchant/payments/pay_1").json()
        self.assertEqual(("order_Demo001", 1, []), (after["order"]["order_id"], after["order"]["current_version"],
                                                    after["notices"]))
        self.assertTrue(after["payment"]["matches_order"])
        view = self.get("/merchant/orders/order_Demo001").json()
        self.assertEqual(["pay_1"], [p["payment_id"] for p in view["payments"]])
        self.assertEqual([], view["evidence"]["notices"])

    def test_order_without_payment_and_data_problems_are_notices_not_risks(self):
        self.post(order(amount=2000))
        view = self.get("/merchant/orders/order_Demo001").json()
        self.assertEqual(["no_payment_received", "items_total_differs"], view["evidence"]["notices"])
        self.assertFalse(view["evidence"]["items_total_matches"])
        payment_state("pay_2", "order_Demo001", amount=1234)
        payment_state("pay_3", "order_Demo001", amount=2000, currency="USD", when="2026-12-25 10:01:00+00")
        view = self.get("/merchant/orders/order_Demo001").json()
        self.assertEqual(["items_total_differs", "payment_amount_differs"], view["evidence"]["notices"])
        self.assertEqual([False, False], [p["matches_order"] for p in view["payments"]])
        text = json.dumps(view).lower()
        for word in ("risk", "score", "fraud", "probability", "safe"):
            self.assertNotIn(word, text.replace("never evidence of fraud-detection accuracy", ""))

    def test_missing_facts_are_listed_and_nothing_is_filled_in(self):
        self.post(order(items=..., fulfilment=...))
        view = self.get("/merchant/orders/order_Demo001").json()
        self.assertNotIn("items", view["current"]["order"])
        for path in ("order.items", "order.fulfilment.state", "order.customer.order_count",
                     "razorpay.disputes", "payment.method"):
            self.assertIn(path, view["evidence"]["missing"])
        self.assertIsNone(view["evidence"]["items_total_matches"])

    def test_ages_come_from_the_merchant_and_provider_times(self):
        with connect(DSN) as connection:
            now = connection.execute("SELECT clock_timestamp()").fetchone()[0]
        updated = (now - timedelta(hours=2)).isoformat()
        self.post(order(updated=updated))
        payment_state("pay_4", "order_Demo001", when=now - timedelta(hours=3))
        view = self.get("/merchant/orders/order_Demo001").json()
        self.assertAlmostEqual(7200, view["current"]["age_seconds"], delta=60)
        self.assertAlmostEqual(10800, view["payments"][0]["age_seconds"], delta=60)
        self.assertEqual("merchant_order_api", view["current"]["source"])
        self.assertEqual("razorpay_test_mode_webhook", view["payments"][0]["source"])

    def test_a_real_signed_webhook_links_and_repeats_are_safe(self):
        hook = create_webhook_app(DSN, settings=settings())
        body = {"event": "payment.captured", "created_at": 1_796_000_000,
                "payload": {"payment": {"entity": {
                    "id": "pay_hook1", "order_id": "order_Demo001", "status": "captured",
                    "amount": 1234, "currency": "INR", "created_at": 1_795_999_990}}}}
        raw = json.dumps(body).encode()
        for _ in range(2):  # Duplicate delivery.
            response = asyncio.run(call_raw(hook, "/webhooks/razorpay", raw, headers={
                "x-razorpay-signature": signed(raw), "x-razorpay-event-id": "evt_hook1"}))
            self.assertIn(response.status_code, (200, 201))
        self.assertEqual(1, count("test_mode_receipts"))

        class Client:
            def fetch_payment(self, payment_id):
                return {**body["payload"]["payment"]["entity"], "account_fingerprint": FINGERPRINT}

        from api.services.test_mode import TestModeService
        TestModeService(DSN, settings()).reconcile(Client())
        self.post(order())
        view = self.get("/merchant/orders/order_Demo001").json()
        self.assertEqual([("pay_hook1", "captured", True)],
                         [(p["payment_id"], p["status"], p["matches_order"]) for p in view["payments"]])

    # ---- the database itself --------------------------------------------------------------------

    def test_versions_and_audit_are_append_only_and_orders_cannot_be_deleted(self):
        self.post(order())
        with connect(DSN, autocommit=True) as connection:
            for statement in (
                "UPDATE merchant_order_versions SET became_current=false",
                "DELETE FROM merchant_order_versions",
                "UPDATE merchant_order_audit_events SET event_type='order_registered'",
                "DELETE FROM merchant_order_audit_events",
                "DELETE FROM merchant_orders",
            ):
                with self.subTest(statement=statement), self.assertRaisesRegex(psycopg.Error, "append-only"):
                    connection.execute(statement)

    def test_the_current_version_only_moves_to_later_facts(self):
        self.post(order(updated="2026-12-25T11:00:00+00:00"))
        self.post(order(updated="2026-12-25T10:00:00+00:00", amount=1))  # Late, version 2.
        with connect(DSN, autocommit=True) as connection:
            with self.assertRaisesRegex(psycopg.Error, "later merchant facts"):
                connection.execute("UPDATE merchant_orders SET current_version=2")
            with self.assertRaisesRegex(psycopg.Error, "later merchant facts|foreign key"):
                connection.execute("UPDATE merchant_orders SET current_version=9")
            with self.assertRaisesRegex(psycopg.Error, "identity is immutable"):
                connection.execute("UPDATE merchant_orders SET registered_at=now() - interval '1 day'")

    def test_the_database_refuses_what_the_contract_refuses(self):
        self.post(order("order_X1"))
        good = contract.validate_order(order("order_X1", updated="2026-12-25T11:00:00+00:00"),
                                       datetime(2026, 12, 25, 12, tzinfo=timezone.utc))
        insert = """INSERT INTO merchant_order_versions
                        (environment, account_fingerprint, order_id, version, contract_version,
                         facts_updated_at, payload, payload_sha256, became_current)
                    VALUES ('test', %s, 'order_X1', 2, %s, now(), %s, %s, false)"""
        for name, version, payload, digest in (
            ("other contract", "merchant-order-v2", good, "1" * 64),
            ("payload names another order", "merchant-order-v1", {**good, "order_id": "order_Y1"}, "2" * 64),
            ("payload is not an object", "merchant-order-v1", [good], "3" * 64),
            ("malformed digest", "merchant-order-v1", good, "Z" * 64),
            ("oversized payload", "merchant-order-v1", {**good, "notes": "x" * 70_000}, "4" * 64),
        ):
            with self.subTest(name), self.assertRaises(psycopg.errors.CheckViolation), \
                    connect(DSN) as connection:
                connection.execute(insert, (FINGERPRINT, version, json.dumps(payload), digest))
        for value in ("order_", "order_a-b", "pay_123"):
            with self.subTest(order_id=value), self.assertRaises(psycopg.errors.CheckViolation), \
                    connect(DSN) as connection:
                connection.execute("""INSERT INTO merchant_orders
                                          (environment, account_fingerprint, order_id, current_version)
                                      VALUES ('test', %s, %s, 1)""", (FINGERPRINT, value))
        with self.assertRaises(psycopg.errors.CheckViolation), connect(DSN) as connection:
            connection.execute("""INSERT INTO merchant_orders
                                      (environment, account_fingerprint, order_id, current_version)
                                  VALUES ('live', %s, 'order_Z1', 1)""", (FINGERPRINT,))

    def test_the_repository_refuses_live_mode(self):
        with self.assertRaises(ValueError):
            MerchantOrderRepository(DSN, environment="live", account_fingerprint=FINGERPRINT)

    def test_service_layer_conflict_is_typed(self):
        service = MerchantOrderService(DSN, settings())
        now = datetime(2026, 12, 25, 12, tzinfo=timezone.utc)
        service.register(order(), now)
        with self.assertRaises(OrderVersionConflict):
            service.register(order(amount=5), now)


def audit():
    with connect(DSN) as connection:
        return [row[0] for row in connection.execute(
            "SELECT event_type FROM merchant_order_audit_events ORDER BY audit_event_id").fetchall()]


async def call_raw(app, path, raw, headers=None):
    """POST raw bytes, so bodies that are not JSON can be sent too."""
    sent, delivered = [], False

    async def receive():
        nonlocal delivered
        if delivered:
            return {"type": "http.disconnect"}
        delivered = True
        return {"type": "http.request", "body": raw, "more_body": False}

    async def send(message):
        sent.append(message)

    encoded = [(b"host", b"test"), (b"content-type", b"application/json")]
    encoded += [(k.lower().encode(), v.encode()) for k, v in (headers or {}).items()]
    await app({"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": "POST",
               "scheme": "http", "path": path, "raw_path": path.encode(), "query_string": b"",
               "headers": encoded, "client": ("127.0.0.1", 1), "server": ("test", 80), "root_path": ""},
              receive, send)
    status = next(item["status"] for item in sent if item["type"] == "http.response.start")
    body = b"".join(item.get("body", b"") for item in sent if item["type"] == "http.response.body")

    class Answer:
        status_code = status

        @staticmethod
        def json():
            return json.loads(body or b"null")

    return Answer()


# ---- TB-5 and the migration on existing rows ---------------------------------------------------

def empty(dsn):
    with connect(dsn, autocommit=True) as connection:
        connection.execute("DROP SCHEMA public CASCADE")
        connection.execute("CREATE SCHEMA public")


def zero_case_demo_run(dsn, key="tb5-zero-cases", selections=()):
    """A synthetic run with no case, which only the database can now stop from completing."""

    class Declaration:
        replay_key, kind, start_day, end_day = key, "synthetic_demo", 120, 120
        expected_day_count, expected_event_count, expected_scored_row_count = 1, 200, 200

    events = [ReplayEvent(transaction_id=50_001 + i, transaction_dt=120 * 86_400 + i, relative_day=120,
                          permitted_facts={"TransactionAmt": 10}, missing_fields=(), features={},
                          outcome=0, ordinal=i + 1, risk_score=float(i)) for i in range(200)]
    provenance = Provenance("a" * 64, "b" * 64, "feature-v1", "c" * 64, "preprocessor-v1", "d" * 64,
                            DEMO_MODEL_VERSION, "e" * 64, "f" * 64)
    replay = persist_snapshot(dsn, Declaration, f"{key}-source", events, list(selections), provenance)
    with connect(dsn, autocommit=True) as connection:
        for cursor in range(1, 201):
            connection.execute("UPDATE replay_runs SET playback_cursor=%s WHERE replay_id=%s",
                               (cursor, replay.replay_id))
    return replay.replay_id


def complete(dsn, replay_id):
    with connect(dsn) as connection:
        connection.execute("UPDATE replay_runs SET replay_state='completed' WHERE replay_id=%s", (replay_id,))


@READY
class MigrationTests(unittest.TestCase):
    RULES = """SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid)
                 FROM pg_constraint WHERE connamespace='public'::regnamespace"""
    TRIGGERS = "SELECT tgrelid::regclass::text, tgname, pg_get_triggerdef(oid) FROM pg_trigger WHERE NOT tgisinternal"
    FUNCTIONS = "SELECT proname, md5(prosrc) FROM pg_proc WHERE pronamespace='public'::regnamespace"
    OLD_TABLES = ("replay_runs", "replay_transactions", "score_records", "case_recommendations",
                  "audit_events", "test_mode_receipts", "test_mode_entity_states", "demo_runs")

    def setUp(self):
        empty(UPGRADE_DSN)

    def contents(self):
        with connect(UPGRADE_DSN) as connection:
            return {table: connection.execute(
                f"SELECT count(*), md5(coalesce(string_agg(t::text, '' ORDER BY t::text), '')) FROM {table} t"
            ).fetchone() for table in self.OLD_TABLES}

    def test_0007_keeps_every_row_and_rule_and_closes_tb5(self):
        migrations = list(discover_migrations())
        self.assertEqual(["0001", "0002", "0003", "0004", "0005", "0006", "0007", "0008", "0009", "0010", "0011"],
                         [m.version for m in migrations])
        with connect(UPGRADE_DSN, autocommit=True) as connection:
            for migration in migrations[:6]:
                apply_migration(connection, migration)
        replay_id = zero_case_demo_run(UPGRADE_DSN)
        payment_state_in(UPGRADE_DSN, "pay_old", "order_Old1")
        # Before 0007 the database alone lets a run with no case complete. Shown, then undone.
        with connect(UPGRADE_DSN) as connection:
            connection.execute("UPDATE replay_runs SET replay_state='completed' WHERE replay_id=%s", (replay_id,))
            connection.rollback()
        with connect(UPGRADE_DSN) as connection:
            old = [set(connection.execute(q).fetchall()) for q in (self.RULES, self.TRIGGERS, self.FUNCTIONS)]
        before = self.contents()
        with connect(UPGRADE_DSN, autocommit=True) as connection:
            self.assertEqual("applied", apply_migration(connection, migrations[6]).status)
        self.assertEqual(before, self.contents())
        with connect(UPGRADE_DSN) as connection:
            new = [set(connection.execute(q).fetchall()) for q in (self.RULES, self.TRIGGERS, self.FUNCTIONS)]
        self.assertEqual([set(), set()], [old[0] - new[0], old[1] - new[1]])
        self.assertEqual({"require_finished_demo_review"}, {name for name, _ in old[2] - new[2]})
        with self.assertRaisesRegex(psycopg.Error, "at least one case"):
            complete(UPGRADE_DSN, replay_id)
        # Merchant orders link to payments that were saved before the migration.
        service = MerchantOrderService(UPGRADE_DSN, settings())
        service.register(order("order_Old1"), datetime(2026, 12, 25, 12, tzinfo=timezone.utc))
        self.assertEqual(["pay_old"], [p["payment_id"] for p in service.order_view("order_Old1")["payments"]])
        with connect(UPGRADE_DSN, autocommit=True) as connection:
            self.assertEqual("already_applied", apply_migration(connection, migrations[6]).status)

    def test_a_run_with_cases_still_needs_its_decisions_and_reveals(self):
        apply_migrations(UPGRADE_DSN)
        case = Selection(50_001, 120 * 86_400, 0.0, 120, 1, POLICY_VERSION, Decimal("0.01"), "rank 1")
        replay_id = zero_case_demo_run(UPGRADE_DSN, key="tb5-with-a-case", selections=[case])
        with self.assertRaisesRegex(psycopg.Error, "both decisions and both reveals"):
            complete(UPGRADE_DSN, replay_id)


def payment_state_in(dsn, payment_id, order_id):
    with connect(dsn, autocommit=True) as connection:
        connection.execute(
            """INSERT INTO test_mode_entity_states
                   (environment, account_fingerprint, payment_id, order_id, status, amount, currency,
                    source_event_id, source_time)
               VALUES ('test', %s, %s, %s, 'captured', 1234, 'INR', 'evt_old', now())""",
            (FINGERPRINT, payment_id, order_id))


