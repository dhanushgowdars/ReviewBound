from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor

from api.config import TestModeSettings
from api.db import apply_migrations, connect
from api.webhook_app import create_webhook_app
from api.services.test_mode import ReceiptDeadline, TestModeService


DSN = os.environ.get("REVIEWBOUND_P4_T2_TEST_DATABASE_URL")
SECRET = "fixture-webhook-secret-32-bytes"
FINGERPRINT = "a" * 64


def payload(event_id="evt_fixture_1", status="authorized", *, payment_id="pay_fixture_1"):
    return {
        "event": f"payment.{status}",
        "created_at": 1_796_000_000,
        "payload": {"payment": {"entity": {
            "id": payment_id, "order_id": "order_fixture_1", "status": status,
            "amount": 1234, "currency": "INR", "created_at": 1_795_999_990,
        }}},
    }


def signed(raw: bytes) -> str:
    return hmac.new(SECRET.encode(), raw, hashlib.sha256).hexdigest()


def request(app, path, raw=b"", *, signature=None, event_id=None, method="POST"):
    async def invoke():
        messages = []
        delivered = False
        async def receive():
            nonlocal delivered
            if delivered:
                return {"type": "http.disconnect"}
            delivered = True
            return {"type": "http.request", "body": raw, "more_body": False}
        async def send(message):
            messages.append(message)
        headers = [(b"host", b"testserver"), (b"content-type", b"application/json")]
        if signature is not None:
            headers.append((b"x-razorpay-signature", signature.encode()))
        if event_id is not None:
            headers.append((b"x-razorpay-event-id", event_id.encode()))
        await app({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": method, "scheme": "http", "path": path,
            "raw_path": path.encode(), "query_string": b"", "headers": headers,
            "client": ("127.0.0.1", 1), "server": ("testserver", 80), "root_path": "",
        }, receive, send)
        status = next(m["status"] for m in messages if m["type"] == "http.response.start")
        body = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
        return status, json.loads(body or b"null")
    return asyncio.run(invoke())


@unittest.skipUnless(DSN, "set REVIEWBOUND_P4_T2_TEST_DATABASE_URL")
class TestModeWebhookTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        apply_migrations(DSN)

    def setUp(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute("TRUNCATE test_mode_receipts, test_mode_entity_states, test_mode_audit_events CASCADE")
        self.settings = TestModeSettings(
            evidence_source="local_fixture", account_fingerprint=FINGERPRINT,
            webhook_secret=SECRET,
        )
        self.app = create_webhook_app(DSN, settings=self.settings)

    def post(self, value, *, event_id="evt_fixture_1", signature=None):
        raw = json.dumps(value, separators=(",", ":")).encode()
        return request(self.app, "/webhooks/razorpay", raw,
                       signature=signature or signed(raw), event_id=event_id)

    def test_signature_raw_bytes_and_failures_precede_persistence(self):
        value = payload()
        raw = json.dumps(value, separators=(",", ":")).encode()
        self.assertEqual(201, request(self.app, "/webhooks/razorpay", raw,
                                     signature=signed(raw), event_id="evt_fixture_1")[0])
        altered = raw + b" "
        self.assertNotEqual(raw, altered)
        self.assertEqual(401, request(self.app, "/webhooks/razorpay", altered,
                                     signature=signed(raw), event_id="evt_fixture_2")[0])
        for signature in (None, "0" * 64, "wrong", "zz" * 32):
            self.assertEqual(401, request(self.app, "/webhooks/razorpay", raw,
                                         signature=signature, event_id="evt_bad")[0])
        with connect(DSN) as connection:
            self.assertEqual(1, connection.execute("SELECT count(*) FROM test_mode_receipts").fetchone()[0])

    def test_exact_duplicate_is_idempotent_and_conflict_fails_closed(self):
        value = payload()
        first = self.post(value)
        duplicate = self.post(value)
        self.assertEqual((201, "new"), (first[0], first[1]["duplicate_disposition"]))
        self.assertEqual((200, "exact_duplicate"), (duplicate[0], duplicate[1]["duplicate_disposition"]))
        conflict = self.post(payload(status="captured"))
        self.assertEqual(409, conflict[0])
        with connect(DSN) as connection:
            self.assertEqual(1, connection.execute("SELECT count(*) FROM test_mode_receipts").fetchone()[0])

    def test_concurrent_duplicates_create_one_receipt(self):
        value = payload()
        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(lambda _index: self.post(value), range(2)))
        self.assertEqual([200, 201], sorted(response[0] for response in responses))
        with connect(DSN) as connection:
            self.assertEqual(1, connection.execute("SELECT count(*) FROM test_mode_receipts").fetchone()[0])

    def test_receipt_and_audit_rollback_together(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute("""
                CREATE FUNCTION p4_t2_fail_audit() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN RAISE EXCEPTION 'injected audit failure'; END $$
            """)
            connection.execute("""
                CREATE TRIGGER p4_t2_fail_audit BEFORE INSERT ON test_mode_audit_events
                FOR EACH ROW EXECUTE FUNCTION p4_t2_fail_audit()
            """)
        try:
            self.assertEqual(503, self.post(payload(), event_id="evt_rollback")[0])
            with connect(DSN) as connection:
                self.assertEqual(0, connection.execute("SELECT count(*) FROM test_mode_receipts").fetchone()[0])
        finally:
            with connect(DSN, autocommit=True) as connection:
                connection.execute("DROP TRIGGER p4_t2_fail_audit ON test_mode_audit_events")
                connection.execute("DROP FUNCTION p4_t2_fail_audit()")

    def test_lost_ack_deadline_and_recreation_recover_exact_receipt(self):
        ticks = iter((0.0, 4.1))
        service = TestModeService(DSN, self.settings, clock=lambda: next(ticks))
        value = payload()
        raw = json.dumps(value, separators=(",", ":")).encode()
        with self.assertRaises(ReceiptDeadline):
            service.receive(raw, signed(raw), "evt_lost_ack")
        recreated = create_webhook_app(DSN, settings=self.settings)
        status, body = request(recreated, "/webhooks/razorpay", raw,
                               signature=signed(raw), event_id="evt_lost_ack")
        self.assertEqual((200, "exact_duplicate"),
                         (status, body["duplicate_disposition"]))

    def test_server_controls_classification_and_dedicated_surface(self):
        value = payload()
        value["evidence_source"] = "provider_test_mode"
        status, receipt = self.post(value)
        self.assertEqual(201, status)
        self.assertEqual("local_fixture", receipt["evidence_source"])
        for path in ("/replays", "/cases", "/policies/simulate", "/openapi.json", "/docs", "/redoc"):
            self.assertEqual(404, request(self.app, path, method="GET")[0], path)
