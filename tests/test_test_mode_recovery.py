from __future__ import annotations

import hashlib
import hmac
import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from threading import Event
from time import monotonic, sleep

from api.config import TestModeSettings
from api.db import apply_migrations, connect
from api.services.test_mode import TestModeService
from api.providers.razorpay import (
    ProviderError, ProviderUnsafeResponse, RazorpayPaymentClient,
)
from api.repositories.test_mode import StaleLease


DSN = os.environ.get("REVIEWBOUND_P4_T2_TEST_DATABASE_URL")
SECRET = "fixture-webhook-secret-32-bytes"
FINGERPRINT = "b" * 64
OTHER_FINGERPRINT = "c" * 64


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


class MappingClient:
    def __init__(self, records, *, before_fetch=None):
        self.records = records
        self.before_fetch = before_fetch
        self.calls = []

    def fetch_payment(self, payment_id):
        self.calls.append(payment_id)
        if self.before_fetch:
            self.before_fetch(payment_id)
        return dict(self.records[payment_id])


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
        return self.ingest_with(
            self.service, event_id, status, payment_id=payment_id, order_id=order_id
        )

    def ingest_with(
        self, service, event_id, status, payment_id="pay_same", order_id="order_same"
    ):
        body = {"event": f"payment.{status}", "created_at": 1_796_000_000,
                "payload": {"payment": {"entity": {"id": payment_id,
                "order_id": order_id, "status": status, "amount": 500,
                "currency": "INR", "created_at": 1_795_999_990}}}}
        raw = json.dumps(body, separators=(",", ":")).encode()
        signature = hmac.new(SECRET.encode(), raw, hashlib.sha256).hexdigest()
        return service.receive(raw, signature, event_id)

    @staticmethod
    def provider_settings(fingerprint=FINGERPRINT):
        return TestModeSettings(
            evidence_source="provider_test_mode",
            account_fingerprint=fingerprint,
            webhook_secret=SECRET,
            razorpay_key_id="rzp_test_fixture",
            razorpay_key_secret="fixture-provider-secret",
        )

    @staticmethod
    def receipt_snapshot(receipt_id):
        with connect(DSN) as connection:
            return connection.execute(
                """
                SELECT processing_state, attempt_count, lease_token, lease_expires_at,
                       next_attempt_at, last_error_code, row_version,
                       (SELECT count(*) FROM test_mode_audit_events
                         WHERE receipt_id=test_mode_receipts.receipt_id)
                  FROM test_mode_receipts WHERE receipt_id=%s
                """,
                (receipt_id,),
            ).fetchone()

    @staticmethod
    def provider_record(payment_id, order_id, fingerprint, status="authorized"):
        return {
            "id": payment_id, "order_id": order_id, "status": status,
            "amount": 500, "currency": "INR", "created_at": 1_795_999_990,
            "account_fingerprint": fingerprint,
        }

    def test_recovery_is_scoped_to_server_environment_account_and_source(self):
        fixture_service = self.service
        intended = TestModeService(DSN, self.provider_settings())
        other_account = TestModeService(
            DSN, self.provider_settings(OTHER_FINGERPRINT)
        )
        fixture = self.ingest_with(
            fixture_service, "evt_fixture_scope", "authorized",
            payment_id="pay_fixture_scope", order_id="order_fixture_scope",
        )
        foreign = self.ingest_with(
            other_account, "evt_foreign_scope", "authorized",
            payment_id="pay_foreign_scope", order_id="order_foreign_scope",
        )
        target = self.ingest_with(
            intended, "evt_provider_scope", "authorized",
            payment_id="pay_provider_scope", order_id="order_provider_scope",
        )
        fixture_before = self.receipt_snapshot(fixture.receipt_id)
        foreign_before = self.receipt_snapshot(foreign.receipt_id)
        client = MappingClient({
            "pay_fixture_scope": self.provider_record(
                "pay_fixture_scope", "order_fixture_scope", FINGERPRINT
            ),
            "pay_foreign_scope": self.provider_record(
                "pay_foreign_scope", "order_foreign_scope", OTHER_FINGERPRINT
            ),
            "pay_provider_scope": self.provider_record(
                "pay_provider_scope", "order_provider_scope", FINGERPRINT
            ),
        })
        counts = intended.reconcile(client, limit=100)
        self.assertEqual(["pay_provider_scope"], client.calls)
        self.assertEqual(1, counts["claimed"])
        self.assertEqual(fixture_before, self.receipt_snapshot(fixture.receipt_id))
        self.assertEqual(foreign_before, self.receipt_snapshot(foreign.receipt_id))
        self.assertEqual("applied", self.receipt_snapshot(target.receipt_id)[0])

    def test_scoped_exhaustion_sweep_leaves_mixed_expired_receipts_untouched(self):
        intended = TestModeService(DSN, self.provider_settings())
        foreign_service = TestModeService(
            DSN, self.provider_settings(OTHER_FINGERPRINT)
        )
        fixture = self.ingest(
            "evt_fixture_expired", "authorized", payment_id="pay_fixture_expired"
        )
        foreign = self.ingest_with(
            foreign_service, "evt_foreign_expired", "authorized",
            payment_id="pay_foreign_expired", order_id="order_same",
        )
        target = self.ingest_with(
            intended, "evt_target_expired", "authorized",
            payment_id="pay_target_expired", order_id="order_same",
        )
        with connect(DSN, autocommit=True) as connection:
            connection.execute(
                """
                UPDATE test_mode_receipts
                   SET processing_state='processing', attempt_count=5,
                       lease_token=gen_random_uuid(),
                       lease_expires_at=clock_timestamp()-interval '1 second',
                       row_version=row_version+1
                 WHERE receipt_id=ANY(%s)
                """,
                ([fixture.receipt_id, foreign.receipt_id, target.receipt_id],),
            )
        fixture_before = self.receipt_snapshot(fixture.receipt_id)
        foreign_before = self.receipt_snapshot(foreign.receipt_id)
        self.assertEqual([], intended.repository.claim_due(limit=1))
        self.assertEqual(fixture_before, self.receipt_snapshot(fixture.receipt_id))
        self.assertEqual(foreign_before, self.receipt_snapshot(foreign.receipt_id))
        self.assertEqual(
            ("unresolved_terminal", "retry_exhausted"),
            (self.receipt_snapshot(target.receipt_id)[0],
             self.receipt_snapshot(target.receipt_id)[5]),
        )

    def test_late_batch_item_is_claimed_only_when_fetch_is_ready(self):
        service = TestModeService(DSN, self.provider_settings())
        first = self.ingest_with(
            service, "evt_jit_first", "authorized",
            payment_id="pay_jit_first", order_id="order_jit",
        )
        second = self.ingest_with(
            service, "evt_jit_second", "authorized",
            payment_id="pay_jit_second", order_id="order_jit",
        )
        observed = []

        def before_fetch(payment_id):
            if payment_id == "pay_jit_first":
                observed.append(self.receipt_snapshot(second.receipt_id)[0:4])
                with connect(DSN, autocommit=True) as connection:
                    connection.execute(
                        """UPDATE test_mode_receipts
                              SET lease_expires_at=clock_timestamp()-interval '1 second'
                            WHERE receipt_id=%s AND processing_state='processing'""",
                        (second.receipt_id,),
                    )

        client = MappingClient({
            "pay_jit_first": self.provider_record(
                "pay_jit_first", "order_jit", FINGERPRINT
            ),
            "pay_jit_second": self.provider_record(
                "pay_jit_second", "order_jit", FINGERPRINT
            ),
        }, before_fetch=before_fetch)
        counts = service.reconcile(client, limit=2)
        self.assertEqual([("received", 0, None, None)], observed)
        self.assertEqual(2, counts["applied"])
        self.assertEqual("applied", self.receipt_snapshot(first.receipt_id)[0])
        self.assertEqual("applied", self.receipt_snapshot(second.receipt_id)[0])

    def test_expired_claim_cannot_write_success_failure_or_audit(self):
        receipt = self.ingest("evt_expired_write", "authorized",
                              payment_id="pay_expired_write")
        claim = self.service.repository.claim_due(limit=1)[0]
        with connect(DSN, autocommit=True) as connection:
            connection.execute(
                "UPDATE test_mode_receipts SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE receipt_id=%s",
                (receipt.receipt_id,),
            )
        before = self.receipt_snapshot(receipt.receipt_id)
        with self.assertRaises(StaleLease):
            self.service.repository.apply_snapshot(claim, {
                "status": "authorized", "amount": 500, "currency": "INR",
                "created_at": None,
            })
        self.assertEqual(before, self.receipt_snapshot(receipt.receipt_id))
        with self.assertRaises(StaleLease):
            self.service.repository.mark_failure(claim, "provider_timeout")
        self.assertEqual(before, self.receipt_snapshot(receipt.receipt_id))
        with connect(DSN) as connection:
            self.assertEqual(0, connection.execute(
                "SELECT count(*) FROM test_mode_entity_states WHERE payment_id='pay_expired_write'"
            ).fetchone()[0])

    def test_lease_loss_during_failure_finalization_does_not_abort_remaining_work(self):
        for provider_error in (TimeoutError("timeout"), ProviderError("unavailable")):
            with self.subTest(error=type(provider_error).__name__):
                with connect(DSN, autocommit=True) as connection:
                    connection.execute(
                        "TRUNCATE test_mode_receipts, test_mode_entity_states, test_mode_audit_events CASCADE"
                    )
                service = TestModeService(DSN, self.provider_settings())
                first = self.ingest_with(
                    service, "evt_lost_failure_first", "authorized",
                    payment_id="pay_lost_failure_first", order_id="order_failure",
                )
                second = self.ingest_with(
                    service, "evt_lost_failure_second", "authorized",
                    payment_id="pay_lost_failure_second", order_id="order_failure",
                )

                def before_fetch(payment_id):
                    if payment_id != "pay_lost_failure_first":
                        return
                    with connect(DSN, autocommit=True) as connection:
                        connection.execute(
                            "UPDATE test_mode_receipts SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE receipt_id=%s",
                            (first.receipt_id,),
                        )
                    replacement = service.repository.claim_due(limit=1)
                    self.assertEqual(1, len(replacement))
                    raise provider_error

                class FailureThenSuccessClient(MappingClient):
                    def fetch_payment(inner_self, payment_id):
                        inner_self.calls.append(payment_id)
                        if payment_id == "pay_lost_failure_first":
                            before_fetch(payment_id)
                        return dict(inner_self.records[payment_id])

                client = FailureThenSuccessClient({
                    "pay_lost_failure_first": self.provider_record(
                        "pay_lost_failure_first", "order_failure", FINGERPRINT
                    ),
                    "pay_lost_failure_second": self.provider_record(
                        "pay_lost_failure_second", "order_failure", FINGERPRINT
                    ),
                })
                counts = service.reconcile(client, limit=2)
                self.assertEqual(
                    ["pay_lost_failure_first", "pay_lost_failure_second"],
                    client.calls,
                )
                self.assertEqual(1, counts["stale"])
                self.assertEqual(1, counts["applied"])
                first_state = self.receipt_snapshot(first.receipt_id)
                self.assertEqual(("processing", 2, None, 1),
                                 (first_state[0], first_state[1],
                                  first_state[5], first_state[7]))
                self.assertEqual("applied", self.receipt_snapshot(second.receipt_id)[0])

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
        order_key = self.service.repository._advisory_key(
            ("test", FINGERPRINT, "order", "order_same")
        )
        started = [Event(), Event()]
        holder = connect(DSN, autocommit=True)
        holder.execute("SELECT pg_advisory_lock(%s)", (order_key,))
        try:
            def apply(index, claim):
                started[index].set()
                return self.service.repository.apply_snapshot(
                    claim, snapshots[claim.entity_status]
                )

            with ThreadPoolExecutor(max_workers=2) as pool:
                futures = [pool.submit(apply, index, claim)
                           for index, claim in enumerate(claims)]
                self.assertTrue(all(event.wait(timeout=1) for event in started))
                deadline = monotonic() + 2
                blocked = 0
                with connect(DSN, autocommit=True) as observer:
                    while monotonic() < deadline:
                        blocked = observer.execute(
                            """
                            SELECT count(*) FROM pg_stat_activity
                             WHERE datname=current_database()
                               AND wait_event_type='Lock' AND wait_event='advisory'
                            """
                        ).fetchone()[0]
                        if blocked >= 2:
                            break
                        sleep(0.01)
                self.assertGreaterEqual(blocked, 2)
                self.assertTrue(all(not future.done() for future in futures))
                holder.execute("SELECT pg_advisory_unlock(%s)", (order_key,))
                [future.result(timeout=5) for future in futures]
        finally:
            holder.execute("SELECT pg_advisory_unlock_all()")
            holder.close()
        with connect(DSN) as connection:
            state = connection.execute("SELECT status FROM test_mode_entity_states WHERE payment_id='pay_race'").fetchone()[0]
        self.assertEqual("captured", state)
