"""Step 6 of D-028 (WP-9 item 3, FA-49): the API is stopped and started during the synthetic
journey. No decision, reveal or completion is lost or doubled, and a request repeated after the
restart doubles nothing.

The application is configured as the demo command configures it (`scripts/local_app.py demo`):
both of the API's database settings name the one demo database. A restart is a new application
on the same database: in this process for the step-by-step checks, and once as a real `uvicorn`
process stopped with SIGTERM and with SIGKILL. A stop in the middle of preparing a visitor's run
is a failure raised inside that preparation.

Uses the T2b demo and historical databases (REVIEWBOUND_T2B_DEMO_TEST_DATABASE_URL and
REVIEWBOUND_T2B_HISTORICAL_TEST_DATABASE_URL), as tests/test_demo_sessions.py does. Invented
data only: the demo's own 200 invented payments.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
import signal
import socket
import subprocess
import sys
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from api.db import connect
from api.main import create_app
from api.services import demo_sessions
from test_demo_sessions import DEMO_DSN, Browser, DemoSessionCase, cases_of, new_key

# Windows has no SIGKILL. There, sending SIGTERM ends a process at once with TerminateProcess, which
# no handler can catch or delay: the same sudden stop. Elsewhere this is SIGKILL itself.
SUDDEN_STOP = getattr(signal, "SIGKILL", signal.SIGTERM)


def table_counts() -> dict[str, int]:
    """Rows in every table of the demo database, so a doubled row anywhere is seen."""
    with connect(DEMO_DSN) as connection:
        tables = [row[0] for row in connection.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")]
        return {table: connection.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
                for table in tables}


def journey_rows(replay_id: str) -> tuple[int, int, int]:
    """Decisions, reveals and completions saved for one run."""
    with connect(DEMO_DSN) as connection:
        return connection.execute(
            """SELECT (SELECT count(*) FROM analyst_decisions WHERE replay_id=%(r)s),
                      (SELECT count(*) FROM outcome_reveals WHERE replay_id=%(r)s),
                      (SELECT count(*) FROM audit_events
                        WHERE replay_id=%(r)s AND event_type='replay_completed')""",
            {"r": replay_id}).fetchone()


class RestartCase(DemoSessionCase):
    def demo_app(self):
        """One API process, as the demo command starts it: the demo database for both."""
        return create_app(DEMO_DSN, demo_settings=self.settings())

    def restart(self, browser: Browser) -> Browser:
        """Stop the API and start a new one on the same database. The visitor keeps its cookie."""
        again = Browser(self.demo_app())
        again.cookies = dict(browser.cookies)
        return again

    def assert_same_after_restart(self, browser: Browser) -> Browser:
        """A refresh right after a restart returns to the same place."""
        status, before = browser.send("GET", "/demo/session")
        self.assertEqual(200, status, before)
        browser = self.restart(browser)
        self.assertEqual((200, before), browser.send("GET", "/demo/session"))
        return browser

    def assert_repeat_doubles_nothing(self, send, expected):
        """Repeat a request on a restarted API: the same answer, and no new row anywhere."""
        before = table_counts()
        self.assertEqual(expected, send())
        self.assertEqual(before, table_counts())


class StepByStepRestartTests(RestartCase):
    def test_start_decide_reveal_complete_each_survive_a_restart(self):
        start_key = new_key()
        browser = Browser(self.demo_app())
        started = browser.start(start_key)
        self.assertEqual(200, started[0], started)
        session = started[1]
        run, (first, second) = session["current_run"]["replay_id"], cases_of(session)

        # Start, then restart: the same visitor, the same run, nothing new.
        browser = self.assert_same_after_restart(browser)
        self.assert_repeat_doubles_nothing(lambda: browser.start(start_key), (200, session))
        self.assertEqual((1, 1), (self.count_rows("demo_sessions"), self.count_rows("demo_runs")))

        # Decide, then restart.
        decided = browser.decide(run, first, "Checked the evidence.", key="decide-1")
        self.assertEqual(200, decided[0], decided)
        browser = self.assert_same_after_restart(browser)
        self.assertEqual((1, 0, 0), journey_rows(run))
        self.assert_repeat_doubles_nothing(
            lambda: browser.decide(run, first, "Checked the evidence.", key="decide-1"), decided)
        before = table_counts()
        status, body = browser.decide(run, first, "A second decision.", key="decide-1-again")
        self.assertGreaterEqual(status, 400, body)
        self.assertEqual(before, table_counts())
        # Decide before reveal still holds after the restart.
        status, body = browser.reveal(run, second, key="early-reveal")
        self.assertGreaterEqual(status, 400, body)
        status, body = browser.send(
            "GET", f"/demo/runs/{run}/cases/{first}/revealed-outcome")
        self.assertGreaterEqual(status, 400, body)
        self.assertEqual((1, 0, 0), journey_rows(run))

        # Reveal, then restart.
        revealed = browser.reveal(run, first, key="reveal-1")
        self.assertEqual(200, revealed[0], revealed)
        browser = self.assert_same_after_restart(browser)
        self.assertEqual((1, 1, 0), journey_rows(run))
        self.assert_repeat_doubles_nothing(
            lambda: browser.reveal(run, first, key="reveal-1"), revealed)
        # A new key for the same reveal shows the saved outcome. Only the new key is recorded.
        before = table_counts()
        self.assertEqual(revealed, browser.reveal(run, first, key="reveal-1-again"))
        after = table_counts()
        self.assertEqual(before["idempotency_requests"] + 1, after.pop("idempotency_requests"))
        before.pop("idempotency_requests")
        self.assertEqual(before, after)
        status, shown = browser.send("GET", f"/demo/runs/{run}/cases/{first}/revealed-outcome")
        self.assertEqual(200, status, shown)
        status, body = browser.send("GET", f"/demo/runs/{run}/cases/{second}/revealed-outcome")
        self.assertGreaterEqual(status, 400, body)

        # The second case across two restarts, sent twice at once each time.
        browser = self.restart(browser)
        self.assert_simultaneous_repeats_agree(
            lambda: browser.decide(run, second, "Usual pattern.", key="decide-2"))
        browser = self.restart(browser)
        self.assert_simultaneous_repeats_agree(lambda: browser.reveal(run, second, key="reveal-2"))
        self.assertEqual((2, 2, 0), journey_rows(run))

        # Complete, then restart.
        completed = browser.complete(run)
        self.assertEqual((200, "completed"), (completed[0], completed[1]["state"]))
        browser = self.assert_same_after_restart(browser)
        self.assertEqual((2, 2, 1), journey_rows(run))
        self.assert_repeat_doubles_nothing(lambda: browser.complete(run), completed)
        before = table_counts()
        status, body = browser.decide(run, first, "After the end.", key="late-decision")
        self.assertGreaterEqual(status, 400, body)
        self.assertEqual(before, table_counts())
        self.assertEqual((200, completed[1]), browser.send("GET", f"/demo/runs/{run}"))

        # Start again, then restart.
        again = browser.again(run)
        self.assertEqual((200, 2), (again[0], again[1]["current_run"]["run_number"]))
        browser = self.assert_same_after_restart(browser)
        self.assert_repeat_doubles_nothing(lambda: browser.again(run), again)
        self.assertEqual((1, 2), (self.count_rows("demo_sessions"), self.count_rows("demo_runs")))
        self.assertEqual((2, 2, 1), journey_rows(run))

    def assert_simultaneous_repeats_agree(self, send):
        with ThreadPoolExecutor(4) as pool:
            answers = list(pool.map(lambda _: send(), range(4)))
        self.assertEqual(200, answers[0][0], answers[0])
        self.assertEqual([answers[0]] * 4, answers)

    def count_rows(self, table):
        return table_counts()[table]


class StopDuringStartTests(RestartCase):
    def check_resumes_after_a_stop(self, target: str):
        """The API stops inside the preparation. A new API resumes it: one session, one run."""
        start_key = new_key()
        stopped = Browser(self.demo_app())
        with patch.object(demo_sessions, target, side_effect=RuntimeError("stopped")):
            status, _ = stopped.start(start_key)
        self.assertEqual(503, status)  # The demo's own answer to a failure it did not expect.
        self.assertEqual({}, stopped.cookies)  # The answer never reached the visitor.

        # The visitor presses Start again, with the same start key, on the restarted API.
        browser = Browser(self.demo_app())
        status, session = browser.start(start_key)
        self.assertEqual((200, "active", "in_review"),
                         (status, session["status"], session["current_run"]["state"]))
        self.assertEqual(2, len(cases_of(session)))
        counts = table_counts()
        self.assertEqual((1, 1), (counts["demo_sessions"], counts["demo_runs"]))
        run = session["current_run"]["replay_id"]
        with connect(DEMO_DSN) as connection:
            self.assertEqual((1, 2), connection.execute(
                """SELECT (SELECT count(*) FROM replay_runs WHERE replay_id=%(r)s),
                          (SELECT count(*) FROM case_recommendations WHERE replay_id=%(r)s)""",
                {"r": run}).fetchone())
        # A refresh and a repeat after that change nothing.
        browser = self.assert_same_after_restart(browser)
        self.assert_repeat_doubles_nothing(lambda: browser.start(start_key), (200, session))
        self.finish(browser, run, cases_of(session))

    def test_a_stop_before_the_run_is_prepared(self):
        self.check_resumes_after_a_stop("prepare_demo_run")

    def test_a_stop_after_the_run_is_prepared_before_its_day_is_released(self):
        original = demo_sessions.prepare_demo_run

        def prepared_then_stopped(*args, **kwargs):
            original(*args, **kwargs)
            raise RuntimeError("stopped")

        start_key = new_key()
        with patch.object(demo_sessions, "prepare_demo_run", prepared_then_stopped):
            self.assertEqual(503, Browser(self.demo_app()).start(start_key)[0])
        browser = Browser(self.demo_app())
        status, session = browser.start(start_key)
        self.assertEqual((200, "in_review"), (status, session["current_run"]["state"]))
        self.assertEqual(2, len(cases_of(session)))
        counts = table_counts()
        self.assertEqual((1, 1), (counts["demo_sessions"], counts["demo_runs"]))
        self.finish(browser, session["current_run"]["replay_id"], cases_of(session))


class ProcessRestartTests(RestartCase):
    """A real API process, stopped with SIGTERM (a host redeploys) and with SIGKILL (it fails)."""

    def serve(self, port: int) -> subprocess.Popen:
        environment = {
            **{key: value for key, value in os.environ.items()
               if not key.startswith("REVIEWBOUND_")},
            "REVIEWBOUND_DATABASE_URL": DEMO_DSN,
            "REVIEWBOUND_DEMO_DATABASE_URL": DEMO_DSN,
            "REVIEWBOUND_DEMO_DATABASE_NAME": self.name,
            "REVIEWBOUND_DEMO_COOKIE_SECURE": "false",  # Local HTTP, as the demo command.
        }
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1",
             "--port", str(port), "--no-access-log"], env=environment,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        def stop():
            if process.poll() is None:
                process.kill()
            process.communicate()
        self.addCleanup(stop)
        for _ in range(200):
            if process.poll() is not None:
                self.fail("API stopped while starting: " + process.communicate()[0][-2000:])
            try:
                urlopen(f"http://127.0.0.1:{port}/demo/session", timeout=1).close()
                return process
            except OSError:
                time.sleep(.1)
        self.fail("API did not start")

    def test_sigterm_and_sigkill_between_steps_lose_and_double_nothing(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        cookie = None

        def call(method, path, payload=None, **headers):
            nonlocal cookie
            request = Request(
                f"http://127.0.0.1:{port}{path}", method=method,
                data=None if payload is None else json.dumps(payload).encode(),
                headers={"Content-Type": "application/json",
                         "Origin": f"http://127.0.0.1:{port}",
                         **({"Cookie": cookie} if cookie else {}),
                         **{k.replace("_", "-"): v for k, v in headers.items()}})
            try:
                with urlopen(request, timeout=30) as response:
                    if response.headers["Set-Cookie"]:
                        cookie = response.headers["Set-Cookie"].split(";")[0]
                    return response.status, json.loads(response.read())
            except HTTPError as error:
                return error.code, json.loads(error.read())

        def restart(process, how):
            process.send_signal(how)
            process.communicate(timeout=20)
            return self.serve(port)

        process = self.serve(port)
        key = new_key()
        session = call("POST", "/demo/start", {}, Start_Key=key)[1]
        run, cases = session["current_run"]["replay_id"], cases_of(session)
        base = f"/demo/runs/{run}/cases"
        steps = [
            ("POST", f"{base}/{cases[0]}/decisions",
             {"action": "investigate", "reason": "New device."}, {"Idempotency_Key": "d1"}),
            ("POST", f"{base}/{cases[0]}/reveal", {}, {"Idempotency_Key": "r1"}),
            ("POST", f"{base}/{cases[1]}/decisions",
             {"action": "dismiss", "reason": "Usual pattern."}, {"Idempotency_Key": "d2"}),
            ("POST", f"{base}/{cases[1]}/reveal", {}, {"Idempotency_Key": "r2"}),
            ("POST", f"/demo/runs/{run}/complete", {"confirm_end_active_review": True}, {}),
        ]
        signals = [signal.SIGTERM, SUDDEN_STOP] * 3
        for (method, path, payload, headers), how in zip(steps, signals):
            answer = call(method, path, payload, **headers)
            self.assertEqual(200, answer[0], (path, answer))
            view = call("GET", "/demo/session")
            process = restart(process, how)
            self.assertEqual(view, call("GET", "/demo/session"), how)
            before = table_counts()
            self.assertEqual(answer, call(method, path, payload, **headers), (path, how))
            self.assertEqual(before, table_counts(), (path, how))
        self.assertEqual((2, 2, 1), journey_rows(run))
        self.assertEqual("completed", call("GET", "/demo/session")[1]["current_run"]["state"])
        process = restart(process, signal.SIGTERM)
        self.assertEqual(session["current_run"]["replay_id"],
                         call("POST", "/demo/start", {}, Start_Key=key)[1]["current_run"]["replay_id"])
        self.assertEqual((2, 2, 1), journey_rows(run))


if __name__ == "__main__":
    unittest.main()
