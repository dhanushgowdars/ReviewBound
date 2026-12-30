"""Private visitor sessions for the synthetic demo. Runs in public CI: no private file."""

from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
import json
import os
import secrets
import socket
import subprocess
import sys
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from uuid import UUID, uuid4

import psycopg
from psycopg.conninfo import conninfo_to_dict

from api.config import DemoSettings
from api.db import apply_migrations, connect
from api.main import create_app
from api.services.period_completion import CompletionConflict, PeriodCompletionService
from pipeline.demo_fixture import DEMO_LABELLED_IDS
from pipeline.prepare_demo import setup_demo_database
from test_phase3_integration import assert_ordinary_label_free


DEMO_DSN = os.environ.get("REVIEWBOUND_T2B_DEMO_TEST_DATABASE_URL")
HISTORICAL_DSN = os.environ.get("REVIEWBOUND_T2B_HISTORICAL_TEST_DATABASE_URL")
ORIGIN = "http://127.0.0.1:4173"


class Browser:
    """One visitor: keeps cookies and sends the headers a real browser would."""

    def __init__(self, app, origin=ORIGIN, host="127.0.0.1:4173"):
        self.app, self.origin, self.host = app, origin, host
        self.cookies: dict[str, str] = {}
        self.headers: dict[str, str] = {}
        self.set_cookie: list[str] = []

    def send(self, method, path, payload=None, headers=None, body=None):
        raw = body if body is not None else (
            b"" if payload is None else json.dumps(payload).encode())
        sent = {"host": self.host, "content-length": str(len(raw)),
                "content-type": "application/json"}
        if method != "GET" and self.origin:
            sent["origin"] = self.origin
        if self.cookies:
            sent["cookie"] = "; ".join(f"{k}={v}" for k, v in self.cookies.items())
        sent.update(headers or {})
        sent = {name: value for name, value in sent.items() if value is not None}
        messages, delivered = [], False

        async def receive():
            nonlocal delivered
            if delivered:
                return {"type": "http.disconnect"}
            delivered = True
            return {"type": "http.request", "body": raw, "more_body": False}

        async def reply(message):
            messages.append(message)

        path, _, query = path.partition("?")
        asyncio.run(self.app({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "scheme": "http",
            "method": method, "path": path, "raw_path": path.encode(),
            "query_string": query.encode(), "root_path": "", "client": ("127.0.0.1", 1),
            "server": ("127.0.0.1", 80),
            "headers": [(k.lower().encode(), v.encode()) for k, v in sent.items()],
        }, receive, reply))
        start = next(m for m in messages if m["type"] == "http.response.start")
        self.headers = {k.decode(): v.decode() for k, v in start["headers"]}
        self.set_cookie = [v.decode() for k, v in start["headers"] if k == b"set-cookie"]
        for cookie in self.set_cookie:
            name, _, value = cookie.split(";")[0].partition("=")
            self.cookies[name] = value
        text = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
        return start["status"], json.loads(text or b"null")

    def start(self, key=None):
        return self.send("POST", "/demo/start", {}, {"Start-Key": key or new_key()})

    def decide(self, run, case, reason="Checked the evidence.", key=None, action="investigate"):
        return self.send("POST", f"/demo/runs/{run}/cases/{case}/decisions",
                         {"action": action, "reason": reason},
                         {"Idempotency-Key": key or new_key()})

    def reveal(self, run, case, key=None):
        return self.send("POST", f"/demo/runs/{run}/cases/{case}/reveal", {},
                         {"Idempotency-Key": key or new_key()})

    def complete(self, run, confirm=True):
        return self.send("POST", f"/demo/runs/{run}/complete",
                         {"confirm_end_active_review": confirm})

    def again(self, run, confirm=True):
        return self.send("POST", "/demo/start-again",
                         {"after_replay_id": run, "confirm_new_run": confirm})


def new_key():
    return secrets.token_urlsafe(32)


def cases_of(session):
    return [case["recommendation_id"] for case in session["current_run"]["cases"]]


def count(table, where="true"):
    with connect(DEMO_DSN) as connection:
        return connection.execute(f"SELECT count(*) FROM {table} WHERE {where}").fetchone()[0]


@unittest.skipUnless(DEMO_DSN and HISTORICAL_DSN, "set the T2b databases")
class DemoSessionCase(unittest.TestCase):
    def setUp(self):
        for dsn in (DEMO_DSN, HISTORICAL_DSN):
            with connect(dsn, autocommit=True) as connection:
                connection.execute("DROP SCHEMA public CASCADE")
                connection.execute("CREATE SCHEMA public")
        self.name = conninfo_to_dict(DEMO_DSN)["dbname"]
        self.base = setup_demo_database(DEMO_DSN, expected_database=self.name)
        apply_migrations(HISTORICAL_DSN)
        self.app = self.make_app()

    def settings(self, **changes):
        return DemoSettings(**{
            "url": DEMO_DSN, "expected_database": self.name, "cookie_secure": False,
            "max_starts_per_minute": 1000, **changes})

    def make_app(self, **changes):
        return create_app(HISTORICAL_DSN, demo_settings=self.settings(**changes))

    def visitor(self, app=None):
        browser = Browser(app or self.app)
        status, session = browser.start()
        self.assertEqual(200, status, session)
        return browser, session, session["current_run"]["replay_id"], cases_of(session)

    def finish(self, browser, run, cases):
        for case in cases:
            self.assertEqual(200, browser.decide(run, case)[0])
            self.assertEqual(200, browser.reveal(run, case)[0])
        status, body = browser.complete(run)
        self.assertEqual(200, status, body)
        return body


class StartTests(DemoSessionCase):
    def test_new_visitor_gets_a_ready_private_run(self):
        browser = Browser(self.app)
        status, before = browser.send("GET", "/demo/session")
        self.assertEqual((200, "not_started", None, []), (
            status, before["status"], before["current_run"], browser.set_cookie))
        status, session = browser.start()
        self.assertEqual((200, "active"), (status, session["status"]))
        run = session["current_run"]
        self.assertEqual(
            ("synthetic", "in_review", 200, 2, 0, 0, "0.01", 1),
            tuple(run[k] for k in (
                "evidence_source", "state", "payments", "released_cases", "decisions_recorded",
                "outcomes_revealed", "active_budget", "run_number")))
        self.assertEqual([1, 2], [case["daily_rank"] for case in run["cases"]])
        self.assertNotEqual(str(self.base.replay_id), run["replay_id"])
        assert_ordinary_label_free(self, session)
        self.assertEqual("no-store", browser.headers["cache-control"])

    def test_token_is_only_in_a_protected_cookie_and_only_its_hash_is_stored(self):
        browser, session, *_ = self.visitor()
        (cookie,) = browser.set_cookie
        for part in ("HttpOnly", "SameSite=strict", "Path=/", "Max-Age="):
            self.assertIn(part, cookie)
        self.assertNotIn("Domain", cookie)
        (token,) = browser.cookies.values()
        self.assertGreaterEqual(len(token), 43)
        self.assertNotIn(token, json.dumps(session) + json.dumps(
            {k: v for k, v in browser.headers.items() if k != "set-cookie"}))
        with connect(DEMO_DSN) as connection:
            for table in ("demo_sessions", "demo_session_tokens", "demo_runs", "replay_runs",
                          "audit_events"):
                self.assertEqual((0,), connection.execute(
                    f"SELECT count(*) FROM {table} t WHERE strpos(t::text, %s) > 0", (token,)
                ).fetchone(), table)

    def test_deployed_cookie_is_secure_by_default(self):
        settings = DemoSettings(url=DEMO_DSN, expected_database=self.name)
        browser = Browser(create_app(HISTORICAL_DSN, demo_settings=settings),
                          origin="https://demo.example", host="demo.example")
        self.assertEqual(200, browser.start()[0])
        self.assertIn("; Secure", browser.set_cookie[0])
        self.assertTrue(browser.set_cookie[0].startswith("__Host-"))
        self.assertEqual("active", browser.send("GET", "/demo/session")[1]["status"])

    def test_plain_http_cookies_work_only_on_this_computer(self):
        browser = Browser(self.app, origin="http://demo.example", host="demo.example")
        status, body = browser.start()
        self.assertEqual((503, "demo_unavailable"), (status, body["code"]))
        self.assertEqual(0, count("demo_sessions"))

    def test_refresh_and_second_tab_resume_the_same_run(self):
        browser, first, run, cases = self.visitor()
        browser.decide(run, cases[0], reason="Region is new.")
        self.assertEqual(first["current_run"]["replay_id"],
                         browser.start()[1]["current_run"]["replay_id"])
        tab = Browser(self.app)
        tab.cookies = dict(browser.cookies)
        status, resumed = tab.send("GET", "/demo/session")
        self.assertEqual(200, status)
        saved = resumed["current_run"]["cases"][0]["decision"]
        self.assertEqual(("Region is new.", "investigate"), (saved["reason"], saved["action"]))
        self.assertEqual(1, count("demo_runs"))

    def test_first_clicks_at_the_same_moment_make_one_run(self):
        key = new_key()
        browsers = [Browser(self.app) for _ in range(6)]
        with ThreadPoolExecutor(6) as pool:
            results = list(pool.map(lambda browser: browser.start(key), browsers))
        self.assertEqual({200}, {status for status, _ in results})
        self.assertEqual(1, len({body["current_run"]["replay_id"] for _, body in results}))
        self.assertEqual((1, 1), (count("demo_sessions"), count("demo_runs")))
        self.assertEqual(2, count("replay_runs"))  # this run and the unowned base run
        # Whichever response the browser keeps, its cookie works.
        for browser in browsers:
            self.assertEqual("active", browser.send("GET", "/demo/session")[1]["status"])

    def test_retry_after_a_lost_response_recovers_the_same_run(self):
        key, lost = new_key(), Browser(self.app)
        first = lost.start(key)[1]
        retry = Browser(self.app)  # The browser never received the first cookie.
        self.assertEqual(first["current_run"]["replay_id"],
                         retry.start(key)[1]["current_run"]["replay_id"])
        self.assertEqual(1, count("demo_runs"))

    def test_start_key_must_be_strong_and_stops_working(self):
        for key in ("", "short", "a" * 31, "a" * 200, "bad key with spaces and more length"):
            self.assertEqual(422, Browser(self.app).start(key or " ")[0])
        app = self.make_app(start_key_seconds=1)
        key = new_key()
        Browser(app).start(key)
        time.sleep(1.1)
        status, body = Browser(app).start(key)
        self.assertEqual((409, "start_key_used"), (status, body["code"]))
        self.assertEqual(1, count("demo_sessions"))

    def test_start_key_cannot_collect_endless_tokens(self):
        key = new_key()
        results = [Browser(self.app).start(key)[0] for _ in range(12)]
        self.assertEqual([200] * 10 + [429] * 2, results)
        self.assertEqual(10, count("demo_session_tokens"))

    def test_interrupted_preparation_is_finished_by_the_next_start(self):
        for target in ("pipeline.prepare_demo.persist_snapshot",
                       "pipeline.prepare_demo.ExplanationRepository.persist",
                       "api.services.demo_sessions.DemoSessionService._release_day"):
            with self.subTest(target):
                self.setUp()
                key, browser = new_key(), Browser(self.app)
                with patch(target, side_effect=RuntimeError("stopped")):
                    status, body = browser.start(key)
                self.assertEqual((503, "demo_unavailable"), (status, body["code"]))
                self.assertNotIn("stopped", json.dumps(body))
                self.assertEqual(200, browser.start(key)[0])
                session = browser.send("GET", "/demo/session")[1]
                self.assertEqual(("in_review", 2), (
                    session["current_run"]["state"], session["current_run"]["released_cases"]))
                self.assertEqual((1, 2), (count("demo_runs"), count("replay_runs")))
                self.assertEqual(4, count("model_explanations"))

    def test_unfinished_preparation_is_visible_but_not_usable(self):
        browser, _, run, cases = self.visitor()
        with connect(DEMO_DSN, autocommit=True) as connection:
            connection.execute("ALTER TABLE demo_runs DISABLE TRIGGER USER")
            connection.execute("UPDATE demo_runs SET ready_at=NULL")
        self.assertEqual(
            "preparing", browser.send("GET", "/demo/session")[1]["current_run"]["state"])
        status, body = browser.decide(run, cases[0])
        self.assertEqual((409, "run_preparing"), (status, body["code"]))


class IsolationTests(DemoSessionCase):
    def test_another_visitors_run_looks_exactly_like_no_run(self):
        owner, _, run, cases = self.visitor()
        owner.decide(run, cases[0], reason="Private words.")
        owner.reveal(run, cases[0])
        stranger, _, own_run, own_cases = self.visitor()
        self.assertNotEqual(run, own_run)
        self.assertFalse(set(cases) & set(own_cases))
        paths = [("GET", ""), ("GET", "/cases"), ("GET", "/missed-cases"),
                 ("POST", "/complete"),
                 *((method, f"/cases/{cases[0]}{end}") for method, end in (
                     ("GET", ""), ("GET", "/workflow-state"), ("GET", "/revealed-outcome"),
                     ("POST", "/decisions"), ("POST", "/reveal")))]
        payloads = {"/complete": {"confirm_end_active_review": True}}
        for method, path in paths:
            payload = None if method == "GET" else payloads.get(
                path, {"action": "dismiss", "reason": "x"} if path.endswith("decisions") else {})
            answers = {
                json.dumps(stranger.send(method, f"/demo/runs/{target}{path}", payload,
                                         {"Idempotency-Key": "k"}))
                for target in (run, str(self.base.replay_id), str(uuid4()))
            }
            self.assertEqual(1, len(answers), path)
            self.assertIn("[404", answers.pop(), path)
        # Another visitor's case under your own run is also not found.
        self.assertEqual(404, stranger.decide(own_run, cases[1])[0])
        self.assertEqual(404, stranger.reveal(own_run, cases[0])[0])
        self.assertEqual(404, stranger.again(run)[0])
        self.assertEqual((1, 1), (count("analyst_decisions"), count("outcome_reveals")))
        self.assertNotIn("Private words", json.dumps(stranger.send("GET", "/demo/session")[1]))

    def test_no_or_invalid_session_is_refused(self):
        _, _, run, cases = self.visitor()
        for cookies in ({}, {"reviewbound_demo": "x"}, {"reviewbound_demo": new_key()},
                        {"__Host-reviewbound_demo": new_key()}):
            browser = Browser(self.app)
            browser.cookies = cookies
            self.assertEqual("not_started", browser.send("GET", "/demo/session")[1]["status"])
            for status, body in (browser.decide(run, cases[0]), browser.again(run),
                                 browser.send("GET", f"/demo/runs/{run}")):
                self.assertEqual((401, "session_required"), (status, body["code"]))

    def test_expired_session_is_refused_and_can_start_fresh(self):
        app = self.make_app(session_seconds=2)
        browser, _, run, cases = self.visitor(app)
        browser.decide(run, cases[0])
        time.sleep(2.1)
        self.assertEqual("expired", browser.send("GET", "/demo/session")[1]["status"])
        for status, body in (browser.reveal(run, cases[0]), browser.again(run),
                             browser.send("GET", f"/demo/runs/{run}")):
            self.assertEqual((401, "session_expired"), (status, body["code"]))
        status, fresh = browser.start()
        self.assertEqual(200, status)
        self.assertNotEqual(run, fresh["current_run"]["replay_id"])
        self.assertEqual(1, count("analyst_decisions"))  # The old record is kept.

    def test_writes_from_other_sites_are_refused(self):
        browser, _, run, cases = self.visitor()
        for origin in ("https://evil.example", "null", None, "http://127.0.0.1:9999",
                       "https://127.0.0.1:4173.evil.example"):
            browser.origin = origin
            for status, body in (browser.decide(run, cases[0]), browser.start(),
                                 browser.again(run), browser.complete(run)):
                self.assertEqual((403, "wrong_origin"), (status, body["code"]), origin)
        self.assertEqual(0, count("analyst_decisions"))
        app = self.make_app(allowed_origins=("https://shop.example",))
        split = Browser(app, origin="https://shop.example")
        self.assertEqual(200, split.start()[0])

    def test_oversized_requests_and_reasons_are_refused(self):
        browser, _, run, cases = self.visitor()
        self.assertEqual(422, browser.decide(run, cases[0], reason="x" * 2001)[0])
        self.assertEqual(413, browser.decide(run, cases[0], reason="x" * 20000)[0])
        self.assertEqual(411, browser.send(
            "POST", "/demo/start", {}, {"Start-Key": new_key(), "content-length": None})[0])
        self.assertEqual(200, browser.decide(run, cases[0], reason="x" * 2000)[0])

    def test_historical_routes_never_reach_a_demo_run(self):
        _, _, run, cases = self.visitor()
        # The second app is misconfigured on purpose: its main database is the demo one.
        for app in (self.app, create_app(DEMO_DSN, demo_settings=self.settings())):
            browser = Browser(app)
            for method, path, payload in (
                ("POST", "/replays", {"replay_id": run}),
                ("GET", f"/replays/{run}/summary", None),
                ("GET", f"/replays/{run}/events", None),
                ("POST", f"/replays/{run}/advance", {"expected_cursor": 199, "target_cursor": 200}),
                ("POST", f"/replays/{run}/complete", {"confirm_end_active_review": True}),
                ("GET", f"/replays/{run}/missed-cases", None),
                ("GET", f"/cases?replay_id={run}", None),
                ("GET", f"/cases/{cases[0]}?replay_id={run}", None),
                ("GET", f"/cases/{cases[0]}/workflow-state?replay_id={run}", None),
                ("GET", f"/cases/{cases[0]}/revealed-outcome?replay_id={run}", None),
                ("POST", f"/cases/{cases[0]}/decisions",
                 {"replay_id": run, "action": "dismiss", "reason": "x"}),
                ("POST", f"/cases/{cases[0]}/reveal", {"replay_id": run}),
            ):
                status, _ = browser.send(method, path, payload, {"Idempotency-Key": "k"})
                self.assertEqual(404, status, path)
        self.assertEqual(0, count("analyst_decisions"))

    def test_demo_is_unavailable_without_its_own_healthy_database(self):
        with patch.dict(os.environ):
            os.environ.pop("REVIEWBOUND_DEMO_DATABASE_URL", None)
            absent = create_app(HISTORICAL_DSN)
        wrong_name = self.make_app(expected_database="reviewbound_demo")
        historical = create_app(HISTORICAL_DSN, demo_settings=self.settings(
            url=HISTORICAL_DSN, expected_database="another"))
        down = self.make_app(url="host=127.0.0.1 port=1 dbname=x connect_timeout=1")
        for app in (absent, wrong_name, historical, down):
            for status, body in (Browser(app).start(), Browser(app).send("GET", "/demo/session")):
                self.assertEqual((503, "demo_unavailable"), (status, body["code"]))
                self.assertNotIn("127.0.0.1", json.dumps(body))


class WorkflowTests(DemoSessionCase):
    def test_full_journey_hides_answers_until_each_is_allowed(self):
        browser, session, run, cases = self.visitor()
        page = browser.send("GET", f"/demo/runs/{run}/cases")[1]
        self.assertEqual(cases, [item["recommendation_id"] for item in page["items"]])
        ordinary = [session, page]
        answers = []
        for case in cases:
            path = f"/demo/runs/{run}/cases/{case}"
            detail = browser.send("GET", path)[1]
            self.assertEqual("synthetic", detail["evidence_source"])
            self.assertEqual(detail["risk_score"], detail["explanation"]["base_value"] + sum(
                group["contribution"] for group in detail["explanation"]["groups"]))
            self.assertEqual(409, browser.reveal(run, case)[0])
            self.assertEqual(409, browser.send("GET", f"{path}/revealed-outcome")[0])
            for reason in ("", "   ", "\n\t"):
                self.assertEqual(422, browser.decide(run, case, reason=reason)[0])
            decision = browser.decide(run, case)[1]
            ordinary += [detail, decision, browser.send("GET", f"{path}/workflow-state")[1],
                         browser.send("GET", f"/demo/runs/{run}")[1]]
            status, shown = browser.reveal(run, case)
            self.assertEqual(200, status)
            self.assertNotIn("historical_outcome", shown)
            self.assertEqual(("synthetic", "invented_for_demo"),
                             (shown["evidence_source"], shown["outcome_basis"]))
            self.assertEqual(shown["synthetic_outcome"], browser.send(
                "GET", f"{path}/revealed-outcome")[1]["synthetic_outcome"])
            ordinary.append(browser.send("GET", "/demo/session")[1])
            answers.append(shown["synthetic_outcome"])
        self.assertEqual([1, 0], answers)
        self.assertEqual("ready_to_complete", ordinary[-1]["current_run"]["state"])
        self.assertEqual(409, browser.send("GET", f"/demo/runs/{run}/missed-cases")[0])
        done = browser.complete(run)[1]
        ordinary.append(done)
        self.assertEqual(("completed", 2, 2, 2), tuple(done[k] for k in (
            "state", "released_cases", "decisions_recorded", "outcomes_revealed")))
        self.assertIsNotNone(done["completion"]["audit_event_id"])
        for body in ordinary:
            assert_ordinary_label_free(self, body)
            self.assertNotIn("synthetic_outcome", json.dumps(body))
        missed = browser.send("GET", f"/demo/runs/{run}/missed-cases")[1]
        self.assertEqual((2, "synthetic"), (missed["total"], missed["evidence_source"]))
        self.assertLessEqual({i["transaction_id"] for i in missed["items"]}, DEMO_LABELLED_IDS)
        text = json.dumps([*ordinary, missed]).lower()
        for word in ("lightgbm", "ieee", "historical_outcome", "fraud", "uncalibrated"):
            self.assertNotIn(word, text)
        self.assertEqual(409, browser.decide(run, cases[0])[0])

    def test_decisions_and_reveals_happen_once(self):
        browser, _, run, cases = self.visitor()
        key = new_key()
        with ThreadPoolExecutor(5) as pool:
            tabs = [Browser(self.app) for _ in range(5)]
            for tab in tabs:
                tab.cookies = dict(browser.cookies)
            saved = list(pool.map(lambda t: t.decide(run, cases[0], key=key), tabs))
            self.assertEqual({200}, {status for status, _ in saved})
            self.assertEqual(1, len({body["decision_id"] for _, body in saved}))
            # A different answer from another tab loses, and the saved one stays.
            self.assertEqual(409, tabs[1].decide(run, cases[0], reason="Other", action="dismiss")[0])
            shown = list(pool.map(lambda t: t.reveal(run, cases[0]), tabs))
        self.assertEqual(1, len({json.dumps(item, sort_keys=True) for item in shown}))
        self.assertEqual((1, 1), (count("analyst_decisions"), count("outcome_reveals")))
        self.assertEqual((1, 1), (count("audit_events", "event_type='decision_saved'"),
                                  count("audit_events", "event_type='outcome_revealed'")))
        kept = browser.send("GET", f"/demo/runs/{run}/cases/{cases[0]}/workflow-state")[1]
        self.assertEqual("investigate", kept["decision"]["action"])

    def test_completion_needs_both_decisions_both_reveals_and_confirmation(self):
        browser, _, run, cases = self.visitor()
        service = PeriodCompletionService(DEMO_DSN)

        def refused():
            status, body = browser.complete(run)
            self.assertEqual((409, "run_not_finished"), (status, body["code"]))
            with self.assertRaises(CompletionConflict):
                service.complete(run_id, True)  # The shared service, without the demo route.
            with self.assertRaisesRegex(psycopg.Error, "both decisions and both reveals"), \
                    connect(DEMO_DSN) as connection:
                connection.execute("UPDATE replay_runs SET replay_state='completed' "
                                   "WHERE replay_id=%s", (run,))

        run_id = UUID(run)
        refused()
        browser.decide(run, cases[0]); refused()
        browser.decide(run, cases[1]); refused()
        browser.reveal(run, cases[0]); refused()
        browser.reveal(run, cases[1])
        status, body = browser.complete(run, confirm=False)
        self.assertEqual((409, "confirmation_required"), (status, body["code"]))
        with ThreadPoolExecutor(4) as pool:
            tabs = [Browser(self.app) for _ in range(4)]
            for tab in tabs:
                tab.cookies = dict(browser.cookies)
            done = list(pool.map(lambda t: t.complete(run), tabs))
        self.assertEqual({200}, {status for status, _ in done})
        self.assertEqual(1, len({json.dumps(item, sort_keys=True) for item in done}))
        self.assertEqual(1, count("audit_events", "event_type='replay_completed'"))

    def test_start_again_keeps_the_finished_run(self):
        browser, _, run, cases = self.visitor()
        self.assertEqual("run_not_finished", browser.again(run)[1]["code"])
        self.finish(browser, run, cases)
        self.assertEqual(run, browser.start()[1]["current_run"]["replay_id"])  # Start only resumes.
        self.assertEqual("confirmation_required", browser.again(run, confirm=False)[1]["code"])
        with connect(DEMO_DSN) as connection:
            before = connection.execute(
                "SELECT md5(string_agg(t::text,'' ORDER BY audit_event_id)) FROM audit_events t "
                "WHERE replay_id=%s", (run,)).fetchone()
        with ThreadPoolExecutor(4) as pool:
            tabs = [Browser(self.app) for _ in range(4)]
            for tab in tabs:
                tab.cookies = dict(browser.cookies)
            again = list(pool.map(lambda t: t.again(run), tabs))
        self.assertEqual({200}, {status for status, _ in again})
        (second,) = {body["current_run"]["replay_id"] for _, body in again}
        self.assertNotEqual(run, second)
        self.assertEqual(2, count("demo_runs"))
        session = browser.send("GET", "/demo/session")[1]
        self.assertEqual([(run, 1)], [(r["replay_id"], r["run_number"])
                                      for r in session["earlier_runs"]])
        old = browser.send("GET", f"/demo/runs/{run}")[1]
        self.assertEqual(("completed", 2), (old["state"], old["outcomes_revealed"]))
        with connect(DEMO_DSN) as connection:
            self.assertEqual(before, connection.execute(
                "SELECT md5(string_agg(t::text,'' ORDER BY audit_event_id)) FROM audit_events t "
                "WHERE replay_id=%s", (run,)).fetchone())


class LimitTests(DemoSessionCase):
    def test_full_demo_refuses_new_visitors_but_not_current_ones(self):
        for limit in ("max_active_sessions", "max_stored_runs"):
            with self.subTest(limit):
                self.setUp()
                app = self.make_app(**{limit: 2})
                first, _, run, cases = self.visitor(app)
                self.visitor(app)
                newcomer = Browser(app)
                status, body = newcomer.start()
                self.assertEqual((503, "demo_full"), (status, body["code"]))
                self.assertEqual({}, newcomer.cookies)
                self.assertEqual((2, 2), (count("demo_sessions"), count("demo_runs")))
                self.finish(first, run, cases)

    def test_simultaneous_visitors_cannot_pass_the_limit_together(self):
        app = self.make_app(max_active_sessions=3)
        with ThreadPoolExecutor(8) as pool:
            results = list(pool.map(lambda _: Browser(app).start()[0], range(8)))
        self.assertEqual([200] * 3 + [503] * 5, sorted(results))
        self.assertEqual(3, count("demo_runs"))

    def test_expired_sessions_free_an_active_place(self):
        app = self.make_app(max_active_sessions=1, session_seconds=1)
        self.visitor(app)
        time.sleep(1.1)
        self.visitor(app)

    def test_start_rate_and_runs_per_visitor_are_limited(self):
        app = self.make_app(max_starts_per_minute=2)
        self.visitor(app), self.visitor(app)
        browser = Browser(app)
        status, body = browser.start()
        self.assertEqual((429, "too_many_starts", "60"),
                         (status, body["code"], browser.headers["retry-after"]))
        app = self.make_app(max_runs_per_session=1)
        browser, _, run, cases = self.visitor(app)
        self.finish(browser, run, cases)
        self.assertFalse(browser.send("GET", "/demo/session")[1]["can_start_again"])
        status, body = browser.again(run)
        self.assertEqual((409, "run_limit_reached"), (status, body["code"]))

    def test_session_records_cannot_be_changed_or_deleted(self):
        _, _, run, _ = self.visitor()
        for statement in (
            "UPDATE demo_sessions SET expires_at=expires_at + interval '1 day'",
            "DELETE FROM demo_sessions", "DELETE FROM demo_session_tokens",
            "DELETE FROM demo_runs", "UPDATE demo_runs SET ready_at=NULL",
            "UPDATE demo_runs SET run_number=9",
        ):
            with self.subTest(statement), self.assertRaises(psycopg.Error), \
                    connect(DEMO_DSN) as connection:
                connection.execute(statement)

    def test_default_limits_are_finite(self):
        settings = DemoSettings(url="x")
        self.assertTrue(settings.cookie_secure)
        for name in ("max_active_sessions", "max_stored_runs", "max_runs_per_session",
                     "max_starts_per_minute", "session_seconds"):
            self.assertGreater(getattr(settings, name), 0)


class RestartTests(DemoSessionCase):
    def serve(self, port):
        environment = {
            **os.environ, "REVIEWBOUND_DATABASE_URL": HISTORICAL_DSN,
            "REVIEWBOUND_DEMO_DATABASE_URL": DEMO_DSN,
            "REVIEWBOUND_DEMO_DATABASE_NAME": self.name,
            "REVIEWBOUND_DEMO_COOKIE_SECURE": "false",
        }
        process = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "api.main:app", "--host", "127.0.0.1",
             "--port", str(port)], env=environment,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.addCleanup(process.kill)
        for _ in range(150):
            try:
                urlopen(f"http://127.0.0.1:{port}/openapi.json", timeout=1).close()
                return process
            except OSError:
                time.sleep(.1)
        self.fail("API did not start")

    def test_killed_process_and_dropped_database_connections_lose_nothing(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            port = probe.getsockname()[1]
        cookie, logs = None, ""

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
                with urlopen(request, timeout=20) as response:
                    if response.headers["Set-Cookie"]:
                        cookie = response.headers["Set-Cookie"].split(";")[0]
                    return response.status, json.loads(response.read())
            except HTTPError as error:
                return error.code, json.loads(error.read())

        def restart(process):
            process.kill()
            nonlocal logs
            logs += process.communicate()[0]
            with connect(HISTORICAL_DSN, autocommit=True) as connection:
                connection.execute(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname=%s",
                    (self.name,))
            return self.serve(port)

        key = new_key()
        process = self.serve(port)
        session = call("POST", "/demo/start", {}, Start_Key=key)[1]
        run, cases = session["current_run"]["replay_id"], cases_of(session)
        process = restart(process)
        self.assertEqual(session, call("GET", "/demo/session")[1])
        path = f"/demo/runs/{run}/cases/{cases[0]}"
        decided = call("POST", f"{path}/decisions", {"action": "escalate", "reason": "New region."},
                       Idempotency_Key="d1")
        process = restart(process)
        self.assertEqual(decided, call(
            "POST", f"{path}/decisions", {"action": "escalate", "reason": "New region."},
            Idempotency_Key="d1"))
        shown = call("POST", f"{path}/reveal", {}, Idempotency_Key="r1")
        process = restart(process)
        self.assertEqual(shown, call("POST", f"{path}/reveal", {}, Idempotency_Key="r1"))
        other = f"/demo/runs/{run}/cases/{cases[1]}"
        call("POST", f"{other}/decisions", {"action": "dismiss", "reason": "Usual region."},
             Idempotency_Key="d2")
        call("POST", f"{other}/reveal", {}, Idempotency_Key="r2")
        done = call("POST", f"/demo/runs/{run}/complete", {"confirm_end_active_review": True})
        self.assertEqual(200, done[0])
        process = restart(process)
        self.assertEqual(done, call(
            "POST", f"/demo/runs/{run}/complete", {"confirm_end_active_review": True}))
        self.assertEqual((2, 2, 1), (
            count("analyst_decisions"), count("outcome_reveals"),
            count("audit_events", "event_type='replay_completed'")))
        process.kill()
        logs += process.communicate()[0]
        self.assertNotIn(cookie.partition("=")[2], logs)
        self.assertNotIn(key, logs)


if __name__ == "__main__":
    unittest.main()
