"""Deterministic P4-T4 contract coverage; never contacts Razorpay."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
import unittest

from api.config import TestModeSettings
from api.db import apply_migrations, connect
from api.providers.razorpay import ProviderTimeout
from api.services.test_mode import TestModeService


DSN = os.environ.get("REVIEWBOUND_P4_T4_TEST_DATABASE_URL")
SECRET = "p4-t4-sanitized-fixture-secret"
PROVIDER_SECRET = "p4-t4-sanitized-provider-fixture"
FINGERPRINT = "d" * 64
OTHER_FINGERPRINT = "e" * 64


class FakeClient:
    def __init__(self, response):
        self.response = response
        self.calls: list[str] = []

    def fetch_payment(self, payment_id: str):
        self.calls.append(payment_id)
        if isinstance(self.response, BaseException):
            raise self.response
        return dict(self.response)


@unittest.skipUnless(DSN, "set REVIEWBOUND_P4_T4_TEST_DATABASE_URL")
class TestModeIntegrationContractTests(unittest.TestCase):
    """Local contract fixture, deliberately separate from live P4-T4 evidence."""

    @classmethod
    def setUpClass(cls):
        apply_migrations(DSN)

    def setUp(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute(
                "TRUNCATE test_mode_receipts, test_mode_entity_states, "
                "test_mode_audit_events CASCADE"
            )
        self.settings = self._settings(FINGERPRINT)
        self.service = TestModeService(DSN, self.settings)

    @staticmethod
    def _settings(fingerprint: str) -> TestModeSettings:
        return TestModeSettings(
            evidence_source="provider_test_mode",
            account_fingerprint=fingerprint,
            webhook_secret=SECRET,
            razorpay_key_id="rzp_test_sanitizedfixture",
            razorpay_key_secret=PROVIDER_SECRET,
        )

    @staticmethod
    def _receive(
        service: TestModeService, event_id: str, status: str,
        *, payment_id: str = "pay_sanitized", order_id: str = "order_sanitized",
    ):
        value = {
            "event": f"payment.{status}",
            "created_at": 1_796_000_000,
            "payload": {"payment": {"entity": {
                "id": payment_id,
                "order_id": order_id,
                "status": status,
                "amount": 100,
                "currency": "INR",
                "created_at": 1_795_999_990,
            }}},
        }
        raw = json.dumps(value, separators=(",", ":")).encode()
        signature = hmac.new(SECRET.encode(), raw, hashlib.sha256).hexdigest()
        return service.receive(raw, signature, event_id)

    @staticmethod
    def _captured_snapshot(fingerprint: str = FINGERPRINT):
        return {
            "id": "pay_sanitized",
            "order_id": "order_sanitized",
            "status": "captured",
            "amount": 100,
            "currency": "INR",
            "created_at": 1_795_999_990,
            "account_fingerprint": fingerprint,
        }

    def test_captured_before_authorized_recovers_once_without_regression(self):
        captured = self._receive(
            self.service, "evt_sanitized_captured", "captured"
        )
        duplicate = self._receive(
            self.service, "evt_sanitized_captured", "captured"
        )
        authorized = self._receive(
            self.service, "evt_sanitized_authorized", "authorized"
        )
        self.assertEqual(captured.receipt_id, duplicate.receipt_id)
        self.assertTrue(captured.created)
        self.assertFalse(duplicate.created)

        other_service = TestModeService(DSN, self._settings(OTHER_FINGERPRINT))
        foreign = self._receive(
            other_service,
            "evt_sanitized_foreign",
            "authorized",
            payment_id="pay_sanitized_foreign",
            order_id="order_sanitized_foreign",
        )
        fixture_service = TestModeService(
            DSN,
            TestModeSettings(
                evidence_source="local_fixture",
                account_fingerprint=FINGERPRINT,
                webhook_secret=SECRET,
            ),
        )
        fixture = self._receive(
            fixture_service,
            "evt_sanitized_local_fixture",
            "authorized",
            payment_id="pay_sanitized_local_fixture",
            order_id="order_sanitized_local_fixture",
        )

        timeout_client = FakeClient(ProviderTimeout())
        self.assertEqual(
            1, self.service.reconcile(timeout_client, limit=1)["retryable"]
        )
        self.assertEqual(["pay_sanitized"], timeout_client.calls)

        applied_client = FakeClient(self._captured_snapshot())
        self.assertEqual(
            1, self.service.reconcile(applied_client, limit=1)["applied"]
        )
        self.assertEqual(["pay_sanitized"], applied_client.calls)

        with connect(DSN, autocommit=True) as connection:
            connection.execute(
                "UPDATE test_mode_receipts SET next_attempt_at=clock_timestamp() "
                "WHERE receipt_id=%s",
                (captured.receipt_id,),
            )

        no_change_client = FakeClient(self._captured_snapshot())
        self.assertEqual(
            1,
            self.service.reconcile(no_change_client, limit=1)[
                "evaluated_no_change"
            ],
        )
        self.assertEqual(["pay_sanitized"], no_change_client.calls)

        with connect(DSN) as connection:
            states = dict(connection.execute(
                "SELECT event_type, processing_state FROM test_mode_receipts "
                "WHERE environment='test' AND account_fingerprint=%s "
                "AND evidence_source='provider_test_mode'",
                (FINGERPRINT,),
            ).fetchall())
            entity = connection.execute(
                "SELECT order_id, payment_id, status "
                "FROM test_mode_entity_states WHERE environment='test' "
                "AND account_fingerprint=%s",
                (FINGERPRINT,),
            ).fetchone()
            foreign_state = connection.execute(
                "SELECT processing_state, attempt_count "
                "FROM test_mode_receipts WHERE receipt_id=%s",
                (foreign.receipt_id,),
            ).fetchone()
            fixture_state = connection.execute(
                "SELECT processing_state, attempt_count "
                "FROM test_mode_receipts WHERE receipt_id=%s",
                (fixture.receipt_id,),
            ).fetchone()
            scoped_count = connection.execute(
                "SELECT count(*) FROM test_mode_receipts WHERE environment='test' "
                "AND account_fingerprint=%s AND evidence_source='provider_test_mode'",
                (FINGERPRINT,),
            ).fetchone()[0]

        self.assertEqual({
            "payment.authorized": "applied",
            "payment.captured": "evaluated_no_change",
        }, states)
        self.assertEqual(
            ("order_sanitized", "pay_sanitized", "captured"), entity
        )
        self.assertEqual(("received", 0), foreign_state)
        self.assertEqual(("received", 0), fixture_state)
        self.assertEqual(2, scoped_count)

        total, evidence = self.service.repository.list_evidence(
            limit=100, offset=0
        )
        by_event = {item["event_type"]: item for item in evidence}
        self.assertEqual(2, total)
        self.assertEqual(
            "verified_applied",
            by_event["payment.authorized"]["evidence_status"],
        )
        self.assertEqual(
            "verified_no_change",
            by_event["payment.captured"]["evidence_status"],
        )
        self.assertEqual(
            "exact_duplicate_observed",
            by_event["payment.captured"]["duplicate_disposition"],
        )


if __name__ == "__main__":
    unittest.main()
