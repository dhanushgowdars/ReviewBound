"""S1 part A: TB-1 to TB-4 for the synthetic demo backend. Runs in public CI: no private file.

Uses the T2b demo and historical databases (REVIEWBOUND_T2B_DEMO_TEST_DATABASE_URL and
REVIEWBOUND_T2B_HISTORICAL_TEST_DATABASE_URL), as tests/test_demo_sessions.py does.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
import logging
import threading
import time
import unittest
from unittest.mock import patch
from uuid import uuid4

from api.db import connect
from api.routes.cases import router as cases_router
from api.routes.replays import router as replays_router
from api.services import demo_sessions
from api.services.demo_sessions import AddressLimiter, DemoSessionService
from test_demo_sessions import DEMO_DSN, Browser, DemoSessionCase, count, new_key


class FromAddress(Browser):
    """A visitor whose direct connection comes from one address, whatever headers it sends."""

    def __init__(self, app, address, **kwargs):
        super().__init__(app, **kwargs)
        self.address = address

    def send(self, method, path, payload=None, headers=None, body=None):
        real = self.app

        async def from_address(scope, receive, send):
            await real({**scope, "client": (self.address, 5_000)}, receive, send)

        self.app = from_address
        try:
            return super().send(method, path, payload, headers, body)
        finally:
            self.app = real


class AddressLimitTests(DemoSessionCase):
    """TB-1: a limit per address beside the global ones."""

    def test_one_address_over_its_limit_is_refused_while_another_can_start(self):
        app = self.make_app(max_starts_per_address_per_minute=2, max_starts_per_address_per_hour=20)
        self.assertEqual([200, 200], [FromAddress(app, "10.0.0.1").start()[0] for _ in range(2)])
        refused = FromAddress(app, "10.0.0.1")
        status, body = refused.start()
        self.assertEqual((429, "too_many_starts", "60"), (status, body["code"], refused.headers["retry-after"]))
        self.assertEqual({}, refused.cookies)
        self.assertEqual(200, FromAddress(app, "10.0.0.2").start()[0])
        self.assertEqual(3, count("demo_sessions"))

    def test_the_hourly_limit_holds_too(self):
        app = self.make_app(max_starts_per_address_per_minute=100, max_starts_per_address_per_hour=3)
        results = [FromAddress(app, "10.0.0.3").start()[0] for _ in range(4)]
        self.assertEqual([200, 200, 200, 429], results)

    def test_forwarded_headers_are_not_trusted(self):
        app = self.make_app(max_starts_per_address_per_minute=1, max_starts_per_address_per_hour=20)
        self.assertEqual(200, FromAddress(app, "10.0.0.4").start()[0])
        status, body = FromAddress(app, "10.0.0.4").send(
            "POST", "/demo/start", {}, {"Start-Key": new_key(), "X-Forwarded-For": "10.9.9.9"})
        self.assertEqual((429, "too_many_starts"), (status, body["code"]))

    def test_simultaneous_starts_from_one_address_cannot_pass_its_limit(self):
        app = self.make_app(max_starts_per_address_per_minute=3, max_starts_per_address_per_hour=20)
        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(lambda _: FromAddress(app, "10.0.0.5").start()[0], range(8)))
        self.assertEqual([200] * 3 + [429] * 5, sorted(results))
        self.assertEqual(3, count("demo_sessions"))

    def test_repeating_the_same_start_is_not_a_new_start(self):
        app = self.make_app(max_starts_per_address_per_minute=1, max_starts_per_address_per_hour=20)
        key = new_key()
        self.assertEqual([200, 200, 200], [FromAddress(app, "10.0.0.6").start(key)[0] for _ in range(3)])

    def test_start_again_counts_against_the_address(self):
        app = self.make_app(max_starts_per_address_per_minute=1, max_starts_per_address_per_hour=20)
        browser = FromAddress(app, "10.0.0.7")
        status, session = browser.start()
        run = session["current_run"]["replay_id"]
        self.finish(browser, run, [case["recommendation_id"] for case in session["current_run"]["cases"]])
        status, body = browser.again(run)
        self.assertEqual((429, "too_many_starts"), (status, body["code"]))

    def test_addresses_are_never_saved_and_memory_is_bounded(self):
        app = self.make_app(max_starts_per_address_per_minute=100, max_starts_per_address_per_hour=100)
        FromAddress(app, "10.0.0.8").start()
        with connect(DEMO_DSN) as connection:
            for table in ("demo_sessions", "demo_session_tokens", "demo_runs", "audit_events"):
                self.assertEqual(0, connection.execute(
                    f"SELECT count(*) FROM {table} t WHERE strpos(t::text, '10.0.0.8') > 0").fetchone()[0], table)
        limiter = AddressLimiter(per_minute=5, per_hour=10, max_addresses=50)
        clock = [0.0]
        with patch.object(demo_sessions, "monotonic", lambda: clock[0]):
            for number in range(500):
                limiter.check(f"10.1.{number // 250}.{number % 250}")
                limiter.record(f"10.1.{number // 250}.{number % 250}")
            self.assertLessEqual(len(limiter), 50)
            clock[0] = 3_601
            limiter.check("10.2.0.1")
            self.assertLessEqual(len(limiter), 1)


class UnusedSessionTests(DemoSessionCase):
    """TB-1: a session with no saved decision gives up its place well before 24 hours."""

    def test_an_unused_session_frees_its_place_and_a_decided_one_keeps_the_day(self):
        # Two apps on one database: the session end is worked out when read, from the reading
        # app's setting. The decided visitor is made under a long limit, so preparing a run on a
        # slow runner can never end its session before it decides.
        short = self.make_app(max_active_sessions=1, unused_session_seconds=1)
        long = self.make_app(max_active_sessions=2, unused_session_seconds=3_600)
        idle, *_ = self.visitor(short)
        time.sleep(1.1)
        self.assertEqual("expired", idle.send("GET", "/demo/session")[1]["status"])
        busy, _, run, cases = self.visitor(long)
        self.assertEqual(200, busy.decide(run, cases[0])[0])
        time.sleep(1.1)
        busy.app = short
        self.assertEqual("active", busy.send("GET", "/demo/session")[1]["status"])  # Decided: keeps the day.
        status, body = Browser(short).start()
        self.assertEqual((503, "demo_full"), (status, body["code"]))  # Its place is still taken.
        status, _ = Browser(self.make_app(max_active_sessions=2, unused_session_seconds=1)).start()
        self.assertEqual(200, status)  # The idle session's place was given up.

    def test_the_session_shows_its_earlier_end_until_a_decision(self):
        app = self.make_app(unused_session_seconds=3_600)
        browser, session, run, cases = self.visitor(app)
        self.assertLess(_seconds_left(session), 3_700)
        browser.decide(run, cases[0])
        self.assertGreater(_seconds_left(browser.send("GET", "/demo/session")[1]), 80_000)

    def test_the_default_is_one_hour(self):
        self.assertEqual(3_600, self.settings().unused_session_seconds)


def _wait_until(condition, seconds=20.0):
    """Poll, so a slow runner only makes the test slower, never wrong."""
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(0.05)
    return condition()


def _seconds_left(session):
    from datetime import datetime, timezone
    return (datetime.fromisoformat(session["expires_at"]) - datetime.now(timezone.utc)).total_seconds()


class PreparationSlotTests(DemoSessionCase):
    """TB-2: the visitor's row lock first, without waiting; then a slot; and time limits."""

    def test_ten_clicks_by_one_visitor_use_at_most_one_slot_and_another_visitor_still_prepares(self):
        app = self.make_app(max_parallel_starts=2)
        service = app.state.demo_sessions
        real = demo_sessions.prepare_demo_run
        holders, most, gate = [], [0], threading.Lock()
        release = threading.Event()

        def slow(dsn, key, **kwargs):
            with gate:
                holders.append(key)
                most[0] = max(most[0], len(holders))
            release.wait(10)
            try:
                return real(dsn, key, **kwargs)
            finally:
                with gate:
                    holders.remove(key)

        key, browsers = new_key(), [Browser(app) for _ in range(10)]
        with patch.object(demo_sessions, "prepare_demo_run", slow), ThreadPoolExecutor(12) as pool:
            clicks = [pool.submit(browser.start, key) for browser in browsers]
            _wait_until(lambda: len(holders) == 1)
            done_early = _wait_until(lambda: sum(click.done() for click in clicks) == 9)
            other = pool.submit(Browser(app).start)  # Another visitor, while the first is stuck.
            _wait_until(lambda: len(holders) == 2)
            self.assertTrue(done_early)  # The nine other clicks answered without a slot.
            self.assertEqual(2, len(holders))  # One for the first visitor, one for the other.
            release.set()
            statuses = [click.result()[0] for click in clicks] + [other.result()[0]]
        self.assertEqual({200}, set(statuses))
        self.assertEqual(2, most[0])
        self.assertEqual(2, count("demo_runs"))
        self.assertEqual(service.settings.max_parallel_starts, service._preparing._value)
        self.assertEqual("in_review", browsers[0].send("GET", "/demo/session")[1]["current_run"]["state"])

    def test_a_second_click_while_preparing_answers_preparing_with_200(self):
        app = self.make_app()
        real = demo_sessions.prepare_demo_run
        started, release = threading.Event(), threading.Event()

        def slow(dsn, key, **kwargs):
            started.set()
            release.wait(10)
            return real(dsn, key, **kwargs)

        key = new_key()
        with patch.object(demo_sessions, "prepare_demo_run", slow), ThreadPoolExecutor(2) as pool:
            first = pool.submit(Browser(app).start, key)
            started.wait(10)
            status, body = Browser(app).start(key)
            release.set()
            self.assertEqual(200, first.result()[0])
        self.assertEqual((200, "preparing"), (status, body["current_run"]["state"]))

    def test_no_free_slot_is_refused_quickly(self):
        app = self.make_app(max_parallel_starts=1, preparation_slot_wait_seconds=0.2)
        service = app.state.demo_sessions
        service._preparing.acquire()
        try:
            started = time.monotonic()
            status, body = Browser(app).start()
            self.assertLess(time.monotonic() - started, 3)
        finally:
            service._preparing.release()
        self.assertEqual((429, "too_many_starts"), (status, body["code"]))

    def test_a_stuck_preparation_ends_with_demo_unavailable_and_the_next_start_finishes_it(self):
        app = self.make_app(preparation_seconds=1)

        def stuck(dsn, key, **kwargs):
            with connect(dsn) as connection:
                connection.execute("SELECT pg_sleep(5)")

        key, browser = new_key(), Browser(app)
        started = time.monotonic()
        with patch.object(demo_sessions, "prepare_demo_run", stuck):
            status, body = browser.start(key)
        self.assertLess(time.monotonic() - started, 4)
        self.assertEqual((503, "demo_unavailable"), (status, body["code"]))
        self.assertEqual(200, browser.start(key)[0])
        session = browser.send("GET", "/demo/session")[1]
        self.assertEqual(("in_review", 2), (session["current_run"]["state"], session["current_run"]["released_cases"]))
        self.assertEqual(app.state.demo_sessions.settings.max_parallel_starts,
                         app.state.demo_sessions._preparing._value)


class HistoricalGuardTests(DemoSessionCase):
    """TB-3: when the guard's own check fails, no historical run route returns data."""

    def test_every_guarded_route_answers_503_when_the_check_fails(self):
        app = self.app
        routes = [(method, route.path) for router in (replays_router, cases_router) for route in router.routes
                  for method in route.methods - {"HEAD"}]
        self.assertGreaterEqual(len(routes), 12)
        values = {"replay_id": str(uuid4()), "recommendation_id": str(uuid4())}
        with patch("api.main.connect", side_effect=RuntimeError("database name and password")):
            for method, path in routes:
                with self.subTest(method=method, path=path):
                    filled = path.format(**values)
                    status, body = Browser(app).send(method, filled, {} if method == "POST" else None,
                                                     {"Idempotency-Key": new_key()})
                    self.assertEqual(503, status, body)
                    self.assertEqual({"detail": "historical runs are unavailable"}, body)
        self.assertIsNone(getattr(app.state, "main_is_synthetic", None))  # A failure is not remembered.


class DemoErrorLogTests(DemoSessionCase):
    """TB-4: an unexpected demo error logs where it happened, without any value."""

    def test_the_log_names_type_file_line_and_function_and_nothing_else(self):
        browser, session, run, cases = self.visitor()
        token = next(iter(browser.cookies.values()))
        secret = f"token {token} key {new_key()} reason private words address 10.3.4.5 id {run}"

        def broken(*_args, **_kwargs):
            raise RuntimeError(secret)

        with patch.object(DemoSessionService, "run", broken), \
                self.assertLogs("reviewbound.demo", logging.WARNING) as logs:
            status, body = browser.send("GET", f"/demo/runs/{run}")
        self.assertEqual((503, "demo_unavailable"), (status, body["code"]))
        line = "\n".join(logs.output)
        for expected in ("RuntimeError", "test_demo_hardening.py", "broken", "line "):
            self.assertIn(expected, line)
        for value in (token, "private words", "10.3.4.5", run, "key "):
            self.assertNotIn(value, line)
        self.assertNotIn(secret, json.dumps(body))


if __name__ == "__main__":
    unittest.main()
