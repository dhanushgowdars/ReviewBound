from __future__ import annotations

import asyncio
import hashlib
import hmac
import json
import os
import unittest
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from threading import Event, Lock
from time import monotonic, sleep
from types import SimpleNamespace
from unittest.mock import patch

import anyio

from api.config import TestModeSettings
from api.db import apply_migrations, connect
from api.webhook_app import create_webhook_app
from api.repositories.test_mode import Receipt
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


async def request_async(
    app, path, raw=b"", *, signature=None, event_id=None, method="POST",
    body_delay=0.0,
):
    messages = []
    delivered = False
    async def receive():
        nonlocal delivered
        if delivered:
            return {"type": "http.disconnect"}
        delivered = True
        if body_delay:
            await asyncio.sleep(body_delay)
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


def request(app, path, raw=b"", **kwargs):
    return asyncio.run(request_async(app, path, raw, **kwargs))


def fake_receipt(event_id):
    from datetime import datetime, timezone
    from uuid import uuid4
    return Receipt(
        receipt_id=uuid4(), event_id=event_id,
        event_type="payment.authorized", evidence_source="local_fixture",
        environment="test", processing_state="received",
        received_at=datetime.now(timezone.utc), created=True,
    )


class BlockingService:
    def __init__(self, *, budget, block_event_id=None, wait_seconds=0.3):
        self.settings = SimpleNamespace(ingress_budget_seconds=budget)
        self.block_event_id = block_event_id
        self.wait_seconds = wait_seconds
        self.started = Event()
        self.release = Event()
        self.finished = Event()

    def receive(self, _raw, _signature, event_id, *, deadline=None):
        if event_id == self.block_event_id:
            self.started.set()
            self.release.wait(timeout=self.wait_seconds)
            self.finished.set()
        return fake_receipt(event_id)


class ManualClockLoop(asyncio.SelectorEventLoop):
    """An event loop whose clock moves only when the test moves it.

    The route's deadline is an asyncio timer, so with this loop it cannot fire before the test
    has seen what it is waiting for, such as storage starting in its worker thread. Real time
    still passes, so threads, sockets and the database behave as usual.
    """

    def __init__(self):
        self._now = monotonic()
        super().__init__()

    def time(self):
        return self._now

    def advance(self, seconds):
        self._now += seconds


def run_with_manual_clock(scenario):
    """Run `scenario(loop)` on a ManualClockLoop and return its result."""
    async def main():
        return await scenario(asyncio.get_running_loop())
    return asyncio.run(main(), loop_factory=ManualClockLoop)


async def finish_within(task, seconds):
    """Wait for `task` for at most `seconds` of real time, whatever the manual clock says.

    Without this, a route that lost its deadline would leave the test waiting forever.
    """
    limit = monotonic() + seconds
    while not task.done() and monotonic() < limit:
        await asyncio.sleep(0)
    if not task.done():
        task.cancel()
        # Let the cancellation finish, also bounded in real time, so no request is left behind.
        stop = monotonic() + 1
        while not task.done() and monotonic() < stop:
            await asyncio.sleep(0)
        raise AssertionError(f"no response within {seconds} s of real time after the deadline")
    return task.result()


def release_on_cleanup(test, release, finished, seconds=5):
    """Free a held worker when the test ends, even after a failed assertion, and wait a bounded
    time for it to finish, so it cannot touch the database during the next test."""
    def free():
        release.set()
        finished.wait(timeout=seconds)
    test.addCleanup(free)


async def wait_in_thread(event, timeout):
    """Wait for a threading.Event without blocking the event loop."""
    return await asyncio.get_running_loop().run_in_executor(None, event.wait, timeout)


def receipt_count(event_id):
    with connect(DSN) as connection:
        return connection.execute(
            "SELECT count(*) FROM test_mode_receipts WHERE event_id = %s", (event_id,)
        ).fetchone()[0]


class CountingStorage:
    """The real service, with every storage call counted. One event can be held at its start.

    A held call sets `started`, waits for `release`, then runs the real storage and records
    its outcome before setting `finished`.
    """

    def __init__(self, real, *, hold_event_id=None):
        self.real = real
        self.settings = real.settings
        self.hold_event_id = hold_event_id
        self.calls = []
        self.deadlines = []
        self.outcome = None
        self.started = Event()
        self.release = Event()
        self.finished = Event()
        self._lock = Lock()

    def receive(self, raw, signature, event_id, *, deadline=None):
        with self._lock:
            self.calls.append(event_id)
        if event_id != self.hold_event_id:
            return self.real.receive(raw, signature, event_id, deadline=deadline)
        self.deadlines.append(deadline)
        self.started.set()
        self.release.wait(timeout=10)
        try:
            receipt = self.real.receive(raw, signature, event_id, deadline=deadline)
            self.outcome = "stored"
            return receipt
        except BaseException as error:
            self.outcome = type(error).__name__
            raise
        finally:
            self.finished.set()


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
        ticks = iter((0.0, 0.0, 4.1))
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

    def test_stalled_storage_does_not_block_an_independent_request(self):
        service = BlockingService(
            budget=1.0, block_event_id="evt_stalled", wait_seconds=0.3
        )
        self.app.state.test_mode_service = service
        raw = json.dumps(payload(), separators=(",", ":")).encode()

        async def scenario():
            started_at = monotonic()
            stalled = asyncio.create_task(request_async(
                self.app, "/webhooks/razorpay", raw,
                signature=signed(raw), event_id="evt_stalled",
            ))
            await asyncio.sleep(0)
            fast = await request_async(
                self.app, "/webhooks/razorpay", raw,
                signature=signed(raw), event_id="evt_fast",
            )
            elapsed = monotonic() - started_at
            service.release.set()
            slow = await asyncio.wait_for(stalled, timeout=1)
            return fast, slow, elapsed

        fast, slow, elapsed = asyncio.run(scenario())
        self.assertEqual(201, fast[0])
        self.assertEqual(201, slow[0])
        self.assertLess(elapsed, 0.2)

    def test_body_and_synchronous_storage_delays_share_one_request_budget(self):
        raw = json.dumps(payload(), separators=(",", ":")).encode()
        fast_service = BlockingService(budget=0.05)
        self.app.state.test_mode_service = fast_service
        started = monotonic()
        body_status, body_error = request(
            self.app, "/webhooks/razorpay", raw,
            signature=signed(raw), event_id="evt_body_delay", body_delay=0.2,
        )
        self.assertLess(monotonic() - started, 0.15)
        self.assertEqual((503, {"detail": "receipt deadline exceeded"}),
                         (body_status, body_error))

        # Storage half. With a fresh worker thread per request, the deadline could fire before
        # the worker took the job; AnyIO then never runs it, and `finished` was never set (the
        # Linux CI failure of 25 December 2026). The manual clock holds the deadline until
        # storage has visibly started, so this half always checks the case it is named for.
        blocked = BlockingService(
            budget=0.05, block_event_id="evt_connection_delay", wait_seconds=10
        )
        release_on_cleanup(self, blocked.release, blocked.finished)
        self.app.state.test_mode_service = blocked

        async def storage_delay(loop):
            response = asyncio.create_task(request_async(
                self.app, "/webhooks/razorpay", raw,
                signature=signed(raw), event_id="evt_connection_delay",
            ))
            storage_began = await wait_in_thread(blocked.started, 5)
            pending_while_storing = not response.done()
            loop.advance(0.05)  # The request's whole budget passes while storage is blocked.
            deadline_passed = monotonic()
            result = await finish_within(response, 2)
            return storage_began, pending_while_storing, monotonic() - deadline_passed, result

        storage_began, pending_while_storing, answered_after, (storage_status, storage_error) = (
            run_with_manual_clock(storage_delay)
        )
        self.assertTrue(storage_began)
        self.assertTrue(pending_while_storing)
        self.assertLess(answered_after, 0.15)
        self.assertEqual((503, {"detail": "receipt deadline exceeded"}),
                         (storage_status, storage_error))
        self.assertFalse(blocked.finished.is_set())
        blocked.release.set()
        self.assertTrue(blocked.finished.wait(timeout=0.5))

    def test_deadline_before_storage_begins_stores_nothing_and_redelivery_recovers(self):
        settings = TestModeSettings(
            evidence_source="local_fixture", account_fingerprint=FINGERPRINT,
            webhook_secret=SECRET, ingress_budget_seconds=0.05,
        )
        storage = CountingStorage(TestModeService(DSN, settings))
        self.app.state.test_mode_service = storage
        raw = json.dumps(payload(), separators=(",", ":")).encode()
        real_run_sync = anyio.to_thread.run_sync
        dispatches = []
        late_worker = asyncio.Event()

        async def dispatch_held_back(function, *args, **kwargs):
            # Stands in for a worker thread that has not taken the job when the deadline fires.
            # The test lets the "worker" arrive only after the response, in the same event loop.
            if isinstance(function, partial) and function.func == storage.receive:
                dispatches.append("held")
                try:
                    await late_worker.wait()
                except asyncio.CancelledError:
                    dispatches.append("cancelled")
                    raise
                dispatches.append("dispatched")
            return await real_run_sync(function, *args, **kwargs)

        async def scenario():
            started = monotonic()
            result = await finish_within(asyncio.create_task(request_async(
                self.app, "/webhooks/razorpay", raw,
                signature=signed(raw), event_id="evt_before_storage",
            )), 2)
            elapsed = monotonic() - started
            late_worker.set()  # Anything the route left running could now reach storage.
            for _ in range(3):
                await asyncio.sleep(0)
            return elapsed, result

        with patch("api.routes.webhooks.anyio.to_thread.run_sync", dispatch_held_back):
            elapsed, (status, error) = asyncio.run(scenario())
        self.assertLess(elapsed, 0.15)
        self.assertEqual((503, {"detail": "receipt deadline exceeded"}), (status, error))
        self.assertEqual(["held", "cancelled"], dispatches)
        self.assertEqual([], storage.calls)
        self.assertEqual(0, receipt_count("evt_before_storage"))

        self.app.state.test_mode_service = TestModeService(DSN, self.settings)
        first = request(self.app, "/webhooks/razorpay", raw,
                        signature=signed(raw), event_id="evt_before_storage")
        again = request(self.app, "/webhooks/razorpay", raw,
                        signature=signed(raw), event_id="evt_before_storage")
        self.assertEqual((201, "new"), (first[0], first[1]["duplicate_disposition"]))
        self.assertEqual((200, "exact_duplicate"), (again[0], again[1]["duplicate_disposition"]))
        self.assertEqual([], storage.calls)
        self.assertEqual(1, receipt_count("evt_before_storage"))

    def test_deadline_after_storage_begins_answers_once_and_redelivery_recovers(self):
        settings = TestModeSettings(
            evidence_source="local_fixture", account_fingerprint=FINGERPRINT,
            webhook_secret=SECRET, ingress_budget_seconds=0.05,
        )
        storage = CountingStorage(TestModeService(DSN, settings), hold_event_id="evt_after_start")
        release_on_cleanup(self, storage.release, storage.finished)
        self.app.state.test_mode_service = storage
        raw = json.dumps(payload(), separators=(",", ":")).encode()

        async def scenario(loop):
            response = asyncio.create_task(request_async(
                self.app, "/webhooks/razorpay", raw,
                signature=signed(raw), event_id="evt_after_start",
            ))
            began = await wait_in_thread(storage.started, 5)
            pending = not response.done()
            loop.advance(0.05)
            deadline_passed = monotonic()
            result = await finish_within(response, 2)
            return began, pending, monotonic() - deadline_passed, result

        began, pending, answered_after, (status, error) = run_with_manual_clock(scenario)
        self.assertTrue(began)
        self.assertTrue(pending)
        self.assertLess(answered_after, 0.15)
        self.assertEqual((503, {"detail": "receipt deadline exceeded"}), (status, error))
        self.assertEqual(["evt_after_start"], storage.calls)
        self.assertFalse(storage.finished.is_set())

        # Release the abandoned worker only once the request's own deadline has passed in real
        # time, so the service's deadline check decides the outcome, not the order of threads.
        self.assertEqual(1, len(storage.deadlines))
        while (left := storage.deadlines[0] - monotonic()) > 0:
            sleep(left)
        storage.release.set()
        self.assertTrue(storage.finished.wait(timeout=5))
        self.assertEqual("ReceiptDeadline", storage.outcome)
        self.assertEqual(["evt_after_start"], storage.calls)
        self.assertEqual(0, receipt_count("evt_after_start"))

        self.app.state.test_mode_service = TestModeService(DSN, self.settings)
        first = request(self.app, "/webhooks/razorpay", raw,
                        signature=signed(raw), event_id="evt_after_start")
        again = request(self.app, "/webhooks/razorpay", raw,
                        signature=signed(raw), event_id="evt_after_start")
        self.assertEqual((201, "new"), (first[0], first[1]["duplicate_disposition"]))
        self.assertEqual((200, "exact_duplicate"), (again[0], again[1]["duplicate_disposition"]))
        self.assertEqual(["evt_after_start"], storage.calls)
        self.assertEqual(1, receipt_count("evt_after_start"))

    def test_lock_delay_is_bounded_and_exact_redelivery_recovers(self):
        # TB-6: only the locked delivery runs on the short 0.2-second budget, because that is the
        # bound under test. The first delivery and the redelivery use the default budget: on a slow
        # runner, opening a new connection alone could take longer than 0.2 seconds, which made
        # those two steps fail although nothing was locked.
        settings = TestModeSettings(
            evidence_source="local_fixture", account_fingerprint=FINGERPRINT,
            webhook_secret=SECRET, ingress_budget_seconds=0.2,
        )
        app = create_webhook_app(DSN, settings=settings)
        normal = create_webhook_app(DSN, settings=TestModeSettings(
            evidence_source="local_fixture", account_fingerprint=FINGERPRINT, webhook_secret=SECRET))
        value = payload()
        raw = json.dumps(value, separators=(",", ":")).encode()
        self.assertEqual(201, request(
            normal, "/webhooks/razorpay", raw,
            signature=signed(raw), event_id="evt_lock_budget",
        )[0])
        holder = connect(DSN)
        transaction = holder.transaction()
        transaction.__enter__()
        holder.execute(
            "SELECT 1 FROM test_mode_receipts WHERE event_id='evt_lock_budget' FOR UPDATE"
        )
        try:
            started = monotonic()
            status, error = request(
                app, "/webhooks/razorpay", raw,
                signature=signed(raw), event_id="evt_lock_budget",
            )
            elapsed = monotonic() - started
            self.assertLess(elapsed, 0.75)
            self.assertEqual((503, {"detail": "receipt deadline exceeded"}),
                             (status, error))
        finally:
            transaction.__exit__(None, None, None)
            holder.close()
        status, receipt = request(
            normal, "/webhooks/razorpay", raw,
            signature=signed(raw), event_id="evt_lock_budget",
        )
        self.assertEqual((200, "exact_duplicate"),
                         (status, receipt["duplicate_disposition"]))

    def test_committed_late_acknowledgement_recovers_exactly_on_redelivery(self):
        real_service = TestModeService(DSN, self.settings)
        committed = Event()
        release = Event()
        finished = Event()
        release_on_cleanup(self, release, finished)

        class CommitThenDelay:
            settings = SimpleNamespace(ingress_budget_seconds=0.05)
            def receive(inner_self, raw, signature, event_id, *, deadline=None):
                receipt = real_service.receive(raw, signature, event_id)
                committed.set()
                release.wait(timeout=10)
                finished.set()
                return receipt

        self.app.state.test_mode_service = CommitThenDelay()
        raw = json.dumps(payload(), separators=(",", ":")).encode()

        # The manual clock holds the 0.05 s deadline until the commit has happened, so the
        # deadline always falls between the commit and the acknowledgement. Without it, the
        # deadline could fire before the worker thread took the job, and nothing was committed.
        async def commit_then_deadline(loop):
            response = asyncio.create_task(request_async(
                self.app, "/webhooks/razorpay", raw,
                signature=signed(raw), event_id="evt_committed_late",
            ))
            was_committed = await wait_in_thread(committed, 5)
            pending_after_commit = not response.done()
            loop.advance(0.05)
            return was_committed, pending_after_commit, await finish_within(response, 2)

        was_committed, pending_after_commit, (status, error) = (
            run_with_manual_clock(commit_then_deadline)
        )
        self.assertTrue(was_committed)
        self.assertTrue(pending_after_commit)
        self.assertEqual((503, {"detail": "receipt deadline exceeded"}),
                         (status, error))
        release.set()
        self.assertTrue(finished.wait(timeout=0.5))
        self.app.state.test_mode_service = real_service
        status, receipt = request(
            self.app, "/webhooks/razorpay", raw,
            signature=signed(raw), event_id="evt_committed_late",
        )
        self.assertEqual((200, "exact_duplicate"),
                         (status, receipt["duplicate_disposition"]))
