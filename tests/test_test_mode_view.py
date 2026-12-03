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
from api.main import create_app
from api.repositories.test_mode import NoteConflict, TestModeRepository
from api.services.test_mode import TestModeService


DSN = os.environ.get("REVIEWBOUND_P4_T3_TEST_DATABASE_URL")
SECRET = "fixture-webhook-secret-32-bytes"
FINGERPRINT = "a" * 64


def normalized(event_id: str, payment_id: str, *, source="local_fixture"):
    return {
        "environment": "test", "evidence_source": source,
        "account_fingerprint": FINGERPRINT, "event_id": event_id,
        "raw_body_sha256": hashlib.sha256(event_id.encode()).hexdigest(),
        "event_type": "payment.authorized", "order_id": "order_hidden",
        "payment_id": payment_id, "entity_status": "authorized",
        "amount": 1234, "currency": "INR", "provider_event_created_at": None,
        "provider_entity_created_at": None,
    }


class Response:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self._body = body

    def json(self):
        return json.loads(self._body or b"null")


async def call(app, method, path, *, headers=None, json_body=None):
    raw_path, _, query = path.partition("?")
    body = b"" if json_body is None else json.dumps(json_body).encode()
    sent = []
    delivered = False

    async def receive():
        nonlocal delivered
        if delivered:
            return {"type": "http.disconnect"}
        delivered = True
        return {"type": "http.request", "body": body, "more_body": False}

    async def send(message):
        sent.append(message)

    encoded_headers = [(b"host", b"test"), (b"content-type", b"application/json")]
    encoded_headers.extend(
        (name.lower().encode(), value.encode()) for name, value in (headers or {}).items()
    )
    await app({
        "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
        "method": method, "scheme": "http", "path": raw_path,
        "raw_path": raw_path.encode(), "query_string": query.encode(),
        "headers": encoded_headers, "client": ("127.0.0.1", 1),
        "server": ("test", 80), "root_path": "",
    }, receive, send)
    status = next(item["status"] for item in sent if item["type"] == "http.response.start")
    response_body = b"".join(
        item.get("body", b"") for item in sent if item["type"] == "http.response.body"
    )
    return Response(status, response_body)


@unittest.skipUnless(DSN, "set REVIEWBOUND_P4_T3_TEST_DATABASE_URL")
class TestModeEvidenceViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        apply_migrations(DSN)

    def setUp(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute(
                "TRUNCATE test_mode_receipts, test_mode_entity_states, "
                "test_mode_audit_events, test_mode_note_idempotency, "
                "test_mode_notes CASCADE"
            )
        self.settings = TestModeSettings(
            evidence_source="local_fixture", account_fingerprint=FINGERPRINT,
            webhook_secret=SECRET,
        )
        self.repository = TestModeRepository(
            DSN, environment="test", account_fingerprint=FINGERPRINT,
            evidence_source="local_fixture",
        )
        self.app = create_app(DSN, test_mode_settings=self.settings)

    def test_list_is_scoped_minimized_deterministic_and_unresolved_is_not_verified(self):
        visible, _ = self.repository.store_receipt(normalized("evt_visible", "pay_secret"))
        second, _ = self.repository.store_receipt(normalized("evt_second", "pay_second"))
        other_source = TestModeRepository(
            DSN, environment="test", account_fingerprint=FINGERPRINT,
            evidence_source="provider_test_mode",
        )
        other_source.store_receipt(
            normalized("evt_other_source", "pay_other", source="provider_test_mode")
        )
        with connect(DSN) as connection:
            connection.execute(
                "UPDATE test_mode_receipts SET processing_state='unresolved_terminal' "
                "WHERE receipt_id=%s", (visible.receipt_id,),
            )
            connection.execute(
                "UPDATE test_mode_receipts SET received_at='2026-11-30 12:00:00+00' "
                "WHERE receipt_id=ANY(%s)", ([visible.receipt_id, second.receipt_id],),
            )
        response = asyncio.run(call(
            self.app, "GET",
            "/test-mode/events?limit=10&offset=0&evidence_source=provider_test_mode"
        ))
        self.assertEqual(200, response.status_code)
        body = response.json()
        self.assertEqual(2, body["total"])
        self.assertEqual(
            sorted([str(visible.receipt_id), str(second.receipt_id)], reverse=True),
            [item["receipt_id"] for item in body["items"]],
        )
        unresolved = next(item for item in body["items"]
                          if item["receipt_id"] == str(visible.receipt_id))
        self.assertEqual("unresolved", unresolved["evidence_status"])
        self.assertIsNone(unresolved["provider_state"])
        serialized = json.dumps(body)
        self.assertNotIn("evt_visible", serialized)
        self.assertNotIn("pay_secret", serialized)
        self.assertNotIn("order_hidden", serialized)
        self.assertNotIn("1234", serialized)

    def test_timeline_exposes_duplicate_and_nonregressing_audit_without_raw_ids(self):
        receipt, _ = self.repository.store_receipt(normalized("evt_timeline", "pay_timeline"))
        self.repository.store_receipt(normalized("evt_timeline", "pay_timeline"))
        with connect(DSN) as connection:
            connection.execute(
                "UPDATE test_mode_receipts SET processing_state='evaluated_no_change' "
                "WHERE receipt_id=%s", (receipt.receipt_id,),
            )
            connection.execute(
                "INSERT INTO test_mode_audit_events (receipt_id,event_type,reason_code) "
                "VALUES (%s,'receipt_evaluated','non_regressing_state')",
                (receipt.receipt_id,),
            )
        response = asyncio.run(call(
            self.app, "GET", f"/test-mode/events/{receipt.receipt_id}"
        ))
        self.assertEqual(200, response.status_code)
        body = response.json()
        self.assertEqual("verified_no_change", body["evidence_status"])
        self.assertEqual("exact_duplicate_observed", body["duplicate_disposition"])
        self.assertIn("non_regressing_state", [
            event["reason_code"] for event in body["audit_provenance"]
        ])
        self.assertNotIn("evt_timeline", json.dumps(body))

    def test_backend_failures_are_sanitized(self):
        class BrokenService:
            def list_evidence(self, **_kwargs):
                raise RuntimeError("private-secret-and-payload")
        self.app.state.test_mode_service = BrokenService()
        response = asyncio.run(call(self.app, "GET", "/test-mode/events"))
        self.assertEqual(503, response.status_code)
        self.assertEqual({"detail": "evidence unavailable"}, response.json())

    def test_detail_rejects_receipt_outside_trusted_source(self):
        other = TestModeRepository(
            DSN, environment="test", account_fingerprint=FINGERPRINT,
            evidence_source="provider_test_mode",
        )
        receipt, _ = other.store_receipt(
            normalized("evt_other", "pay_other", source="provider_test_mode")
        )
        response = asyncio.run(call(self.app, "GET", f"/test-mode/events/{receipt.receipt_id}"))
        self.assertEqual(404, response.status_code)
        self.assertEqual({"detail": "evidence not found"}, response.json())

    def test_note_exact_retry_conflict_concurrency_and_provider_truth_unchanged(self):
        receipt, _ = self.repository.store_receipt(normalized("evt_note", "pay_note"))
        path = f"/test-mode/events/{receipt.receipt_id}/notes"
        headers = {"Idempotency-Key": "attempt-1"}
        first = asyncio.run(call(self.app, "POST", path, headers=headers,
                                 json_body={"note_text": "reviewed fixture"}))
        retry = asyncio.run(call(self.app, "POST", path, headers=headers,
                                 json_body={"note_text": "reviewed fixture"}))
        self.assertEqual(201, first.status_code)
        self.assertEqual(200, retry.status_code)
        self.assertEqual(first.json()["note_id"], retry.json()["note_id"])
        self.assertTrue(retry.json()["exact_retry"])
        conflict = asyncio.run(call(self.app, "POST", path, headers=headers,
                                    json_body={"note_text": "different"}))
        self.assertEqual(409, conflict.status_code)

        def add_same():
            return self.repository.append_note(
                receipt.receipt_id, "concurrent", "same-key"
            )
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _i: add_same(), range(2)))
        self.assertEqual(results[0].note_id, results[1].note_id)
        self.assertEqual(1, sum(not result.exact_retry for result in results))
        with connect(DSN) as connection:
            row = connection.execute(
                "SELECT processing_state, attempt_count FROM test_mode_receipts "
                "WHERE receipt_id=%s", (receipt.receipt_id,),
            ).fetchone()
            self.assertEqual(("received", 0), row)

    def test_note_write_rolls_back_if_audit_insert_fails(self):
        receipt, _ = self.repository.store_receipt(normalized("evt_rollback", "pay_rollback"))
        with connect(DSN) as connection:
            connection.execute(
                "CREATE OR REPLACE FUNCTION p4t3_fail_note_audit() RETURNS trigger "
                "LANGUAGE plpgsql AS $$ BEGIN IF NEW.event_type='human_note_added' "
                "THEN RAISE EXCEPTION 'forced'; END IF; RETURN NEW; END $$"
            )
            connection.execute(
                "CREATE TRIGGER p4t3_fail_note_audit BEFORE INSERT ON test_mode_audit_events "
                "FOR EACH ROW EXECUTE FUNCTION p4t3_fail_note_audit()"
            )
        try:
            with self.assertRaises(Exception):
                self.repository.append_note(receipt.receipt_id, "must rollback", "rollback-key")
            with connect(DSN) as connection:
                self.assertEqual(0, connection.execute(
                    "SELECT count(*) FROM test_mode_notes WHERE note_text='must rollback'"
                ).fetchone()[0])
        finally:
            with connect(DSN) as connection:
                connection.execute("DROP TRIGGER p4t3_fail_note_audit ON test_mode_audit_events")
                connection.execute("DROP FUNCTION p4t3_fail_note_audit()")
