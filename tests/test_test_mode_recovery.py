from __future__ import annotations

import hashlib
import hmac
import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

from api.config import TestModeSettings
from api.db import apply_migrations, connect
from api.services.test_mode import TestModeService
from api.providers.razorpay import ProviderUnsafeResponse, RazorpayPaymentClient
from api.repositories.test_mode import StaleLease


DSN = os.environ.get("REVIEWBOUND_P4_T2_TEST_DATABASE_URL")
SECRET = "fixture-webhook-secret-32-bytes"
FINGERPRINT = "b" * 64


class FakeClient:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def fetch_payment(self, payment_id):
        self.calls.append(payment_id)
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return response


class FakeHttpResponse:
    def __init__(self, value, url):
        self.body = BytesIO(json.dumps(value).encode())
        self.url = url
    def __enter__(self): return self
    def __exit__(self, *_args): return False
    def geturl(self): return self.url
    def read(self, size): return self.body.read(size)


class FakeOpener:
    def __init__(self, response): self.response = response
    def open(self, _request, timeout):
        if timeout != 2.0: raise AssertionError("timeout contract changed")
        return self.response


class ProviderClientTests(unittest.TestCase):
    def test_redirected_response_is_rejected_without_following(self):
        response = FakeHttpResponse({}, "https://attacker.invalid/payment")
        client = RazorpayPaymentClient(
            "rzp_test_fixture", "fixture-secret", FINGERPRINT,
            opener=FakeOpener(response),
        )
        with self.assertRaises(ProviderUnsafeResponse):
            client.fetch_payment("pay_fixture")


@unittest.skipUnless(DSN, "set REVIEWBOUND_P4_T2_TEST_DATABASE_URL")
class TestModeRecoveryTests(unittest.TestCase):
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
        self.service = TestModeService(DSN, self.settings)

    def ingest(self, event_id, status, payment_id="pay_same", order_id="order_same"):
        body = {"event": f"payment.{status}", "created_at": 1_796_000_000,
                "payload": {"payment": {"entity": {"id": payment_id,
                "order_id": order_id, "status": status, "amount": 500,
                "currency": "INR", "created_at": 1_795_999_990}}}}
        raw = json.dumps(body, separators=(",", ":")).encode()
        signature = hmac.new(SECRET.encode(), raw, hashlib.sha256).hexdigest()
        return self.service.receive(raw, signature, event_id)

    def test_delayed_authorized_never_regresses_captured(self):
        self.ingest("evt_captured", "captured")
        self.service.reconcile(FakeClient([{
            "id": "pay_same", "order_id": "order_same", "status": "captured",
            "amount": 500, "currency": "INR", "created_at": 1_795_999_990,
            "account_fingerprint": FINGERPRINT,
        }]), limit=1)
        self.ingest("evt_authorized", "authorized")
        self.service.reconcile(FakeClient([{
            "id": "pay_same", "order_id": "order_same", "status": "authorized",
            "amount": 500, "currency": "INR", "created_at": 1_795_999_980,
            "account_fingerprint": FINGERPRINT,
        }]), limit=1)
        with connect(DSN) as connection:
            state = connection.execute("SELECT status FROM test_mode_entity_states WHERE payment_id='pay_same'").fetchone()[0]
            receipt = connection.execute("SELECT processing_state FROM test_mode_receipts WHERE event_id='evt_authorized'").fetchone()[0]
        self.assertEqual("captured", state)
        self.assertEqual("evaluated_no_change", receipt)

    def test_retry_exhaustion_expired_lease_and_stale_fencing(self):
        receipt = self.ingest("evt_retry", "authorized")
        for attempt in range(5):
            with connect(DSN, autocommit=True) as connection:
                connection.execute("UPDATE test_mode_receipts SET next_attempt_at=clock_timestamp()-interval '1 second' WHERE receipt_id=%s", (receipt.receipt_id,))
            self.service.reconcile(FakeClient([TimeoutError("secret raw payload")]), limit=1)
        with connect(DSN) as connection:
            row = connection.execute("SELECT processing_state,attempt_count,last_error_code FROM test_mode_receipts WHERE receipt_id=%s", (receipt.receipt_id,)).fetchone()
        self.assertEqual(("unresolved_terminal", 5, "provider_timeout"), row)

        stale_receipt = self.ingest("evt_stale", "authorized", payment_id="pay_stale")
        first = self.service.repository.claim_due(limit=1)[0]
        with connect(DSN, autocommit=True) as connection:
            connection.execute("UPDATE test_mode_receipts SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE receipt_id=%s", (stale_receipt.receipt_id,))
        second = self.service.repository.claim_due(limit=1)[0]
        with self.assertRaises(StaleLease):
            self.service.repository.apply_snapshot(first, {
                "status": "authorized", "amount": 500, "currency": "INR",
                "created_at": None,
            })
        self.service.repository.apply_snapshot(second, {
            "status": "authorized", "amount": 500, "currency": "INR",
            "created_at": None,
        })

        crashed = self.ingest("evt_fifth_crash", "authorized", payment_id="pay_fifth")
        with connect(DSN, autocommit=True) as connection:
            connection.execute(
                "UPDATE test_mode_receipts SET attempt_count=4 WHERE receipt_id=%s",
                (crashed.receipt_id,),
            )
        fifth = self.service.repository.claim_due(limit=1)[0]
        self.assertEqual(5, fifth.attempt_count)
        with connect(DSN, autocommit=True) as connection:
            connection.execute(
                "UPDATE test_mode_receipts SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE receipt_id=%s",
                (crashed.receipt_id,),
            )
        self.assertEqual([], self.service.repository.claim_due(limit=1))
        with connect(DSN) as connection:
            state = connection.execute(
                "SELECT processing_state,last_error_code FROM test_mode_receipts WHERE receipt_id=%s",
                (crashed.receipt_id,),
            ).fetchone()
        self.assertEqual(("unresolved_terminal", "retry_exhausted"), state)

    def test_provider_mismatch_is_terminal_and_sanitized(self):
        receipt = self.ingest("evt_mismatch", "authorized")
        client = FakeClient([{
            "id": "pay_other", "order_id": "order_same", "status": "authorized",
            "amount": 500, "currency": "INR", "created_at": 1_795_999_990,
            "account_fingerprint": FINGERPRINT,
        }])
        self.service.reconcile(client, limit=1)
        with connect(DSN) as connection:
            row = connection.execute("SELECT processing_state,last_error_code FROM test_mode_receipts WHERE receipt_id=%s", (receipt.receipt_id,)).fetchone()
        self.assertEqual(("unresolved_terminal", "provider_identity_mismatch"), row)
        self.assertNotIn("pay_other", row[1])

        account_receipt = self.ingest("evt_account_mismatch", "authorized",
                                      payment_id="pay_account")
        self.service.reconcile(FakeClient([{
            "id": "pay_account", "order_id": "order_same", "status": "authorized",
            "amount": 500, "currency": "INR", "created_at": 1_795_999_990,
            "account_fingerprint": "c" * 64,
        }]), limit=1)
        with connect(DSN) as connection:
            account_state = connection.execute(
                "SELECT processing_state,last_error_code FROM test_mode_receipts WHERE receipt_id=%s",
                (account_receipt.receipt_id,),
            ).fetchone()
        self.assertEqual(("unresolved_terminal", "provider_unsafe_response"), account_state)

    def test_state_and_audit_failure_roll_back_together(self):
        receipt = self.ingest("evt_state_rollback", "authorized",
                              payment_id="pay_rollback")
        claim = self.service.repository.claim_due(limit=1)[0]
        with connect(DSN, autocommit=True) as connection:
            connection.execute("""
                CREATE FUNCTION p4_t2_fail_state_audit() RETURNS trigger LANGUAGE plpgsql AS $$
                BEGIN
                    IF NEW.event_type='receipt_evaluated' THEN
                        RAISE EXCEPTION 'injected state audit failure';
                    END IF;
                    RETURN NEW;
                END $$
            """)
            connection.execute("""
                CREATE TRIGGER p4_t2_fail_state_audit BEFORE INSERT ON test_mode_audit_events
                FOR EACH ROW EXECUTE FUNCTION p4_t2_fail_state_audit()
            """)
        try:
            with self.assertRaises(Exception):
                self.service.repository.apply_snapshot(claim, {
                    "status": "authorized", "amount": 500, "currency": "INR",
                    "created_at": None,
                })
            with connect(DSN) as connection:
                entity_count = connection.execute(
                    "SELECT count(*) FROM test_mode_entity_states WHERE payment_id='pay_rollback'"
                ).fetchone()[0]
                state = connection.execute(
                    "SELECT processing_state,lease_token,row_version FROM test_mode_receipts WHERE receipt_id=%s",
                    (receipt.receipt_id,),
                ).fetchone()
            self.assertEqual(0, entity_count)
            self.assertEqual(("processing", claim.lease_token, claim.row_version), state)
        finally:
            with connect(DSN, autocommit=True) as connection:
                connection.execute("DROP TRIGGER p4_t2_fail_state_audit ON test_mode_audit_events")
                connection.execute("DROP FUNCTION p4_t2_fail_state_audit()")

    def test_distinct_event_same_entity_race_serializes(self):
        self.ingest("evt_race_authorized", "authorized", payment_id="pay_race")
        self.ingest("evt_race_captured", "captured", payment_id="pay_race")
        claims = self.service.repository.claim_due(limit=2)
        self.assertEqual(2, len(claims))
        snapshots = {
            "authorized": {"status": "authorized", "amount": 500,
                           "currency": "INR", "created_at": None},
            "captured": {"status": "captured", "amount": 500,
                         "currency": "INR", "created_at": None},
        }
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(self.service.repository.apply_snapshot,
                                   claim, snapshots[claim.entity_status])
                       for claim in claims]
            [future.result(timeout=5) for future in futures]
        with connect(DSN) as connection:
            state = connection.execute("SELECT status FROM test_mode_entity_states WHERE payment_id='pay_race'").fetchone()[0]
        self.assertEqual("captured", state)
