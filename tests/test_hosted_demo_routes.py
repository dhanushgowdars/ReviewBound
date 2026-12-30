"""Step 6 of D-028 (WP-9 item 2, FA-49): what a hosted synthetic demo must not serve.

The application is started as the demo command starts it (`scripts/local_app.py demo`: one
database, `reviewbound_demo`, behind both of the API's database settings), served over HTTPS at a
public host name, so the demo cookie stays `Secure`. A host may also leave out the local Test Mode
values, so both environments are checked.

Every route is read from the application's own route table and put in one group by the module
that defines it. A route in a module that is in neither group fails the table test, so a new route
cannot be left unchecked. Historical runs (`/replays`, `/cases`) and the merchant desk must be
absent or refused, and refusing them must store nothing. The demo and the Policy Lab answer.

Reviewer sign-in, Test Mode and the documentation routes are refused too (TB-9, TB-10, TB-11).
They were served on private main 79a8572 and 938cac5; the checks below were written first and
failed there. Behind a proxy that mounts the API under a path prefix (an ASGI root path), the
merchant desk and reviewer sign-in stay refused.

Uses the T2b demo and historical databases (REVIEWBOUND_T2B_DEMO_TEST_DATABASE_URL and
REVIEWBOUND_T2B_HISTORICAL_TEST_DATABASE_URL), as tests/test_demo_sessions.py does. Invented
data only: the demo's own 200 invented payments.
"""

from __future__ import annotations

import asyncio
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

from api.db import connect
from pipeline.build_policy_lab import RELEASE_ID
from private_artifacts import requires_private
from test_demo_sessions import DEMO_DSN, Browser, DemoSessionCase, cases_of, new_key

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import local_app  # noqa: E402

HOST = "demo.example"
ORIGIN = f"https://{HOST}"

# Answer on the hosted demo: the synthetic demo, the Policy Lab and the committed evidence.
ANSWERING_MODULES = {
    "api.routes.demo": "synthetic demo",
    "api.routes.policies": "Policy Lab",
    "api.routes.research_evidence": "committed evidence",
}
# Absent or refused on the hosted demo.
HISTORICAL_MODULES = {"api.routes.replays", "api.routes.cases"}
MERCHANT_DESK_MODULES = {"api.routes.merchant", "api.routes.review_desk"}
REVIEWER_SIGN_IN_MODULES = {"api.routes.reviewer_auth"}
TEST_MODE_MODULES = {"api.routes.webhooks"}
DOCUMENTATION_MODULES = {"fastapi.applications"}
REFUSED_MODULES = (HISTORICAL_MODULES | MERCHANT_DESK_MODULES | REVIEWER_SIGN_IN_MODULES
                   | TEST_MODE_MODULES | DOCUMENTATION_MODULES)
# Path families that only refused modules may use.
REFUSED_PATHS = re.compile(
    r"^/(?:merchant|test-mode|replays|cases|webhooks|docs|redoc|openapi\.json)(?:/|$)")
# Absent (404, 405) or refused without doing anything (401, 403, 503).
REFUSED_STATUSES = {401, 403, 404, 405, 503}
FORBIDDEN_WORDS = re.compile(r"ieee|lightgbm|fraud|probability", re.IGNORECASE)


def hosted_environment(dsn: str, name: str, *, test_mode: bool) -> dict[str, str]:
    """The demo command's own environment, with this test's database, served over HTTPS."""
    with patch.object(local_app, "local_dsn", lambda _settings, _database: dsn), \
            patch.object(local_app, "database_exists", lambda _admin, _database: True):
        environment = local_app.child_environment(
            {"REVIEWBOUND_LOCAL_WEBHOOK_SECRET": "hosted-demo-test-secret-0123456789"},
            local_app.DEMO_DATABASE, 8000)
    environment["REVIEWBOUND_DEMO_DATABASE_NAME"] = name
    # Local plain HTTP only. A hosted demo is HTTPS, so its cookie stays Secure.
    environment.pop("REVIEWBOUND_DEMO_COOKIE_SECURE")
    environment.pop("REVIEWBOUND_API_TARGET")  # The website's, not the API's.
    if not test_mode:
        environment = {key: value for key, value in environment.items()
                       if not key.startswith(("REVIEWBOUND_TEST_MODE_", "REVIEWBOUND_RAZORPAY_"))}
    return environment


def route_table(app) -> set[tuple[str, str, str]]:
    """(method, path template, defining module) for every route the application serves."""
    found: set[tuple[str, str, str]] = set()

    def walk(routes):
        for route in routes:
            methods = getattr(route, "methods", None)
            if methods and hasattr(route, "path") and hasattr(route, "endpoint"):
                for method in methods - {"HEAD"}:
                    found.add((method, route.path, route.endpoint.__module__))
            contexts = getattr(route, "effective_route_contexts", None)
            if callable(contexts):
                walk(contexts())
            walk(getattr(route, "routes", ()) or ())

    walk(app.router.routes)
    return found


def fill(template: str, values: dict[str, str]) -> str:
    return re.sub(r"\{(\w+)(?::\w+)?\}", lambda match: values.get(match.group(1), "x"), template)


def table_counts() -> dict[str, int]:
    with connect(DEMO_DSN) as connection:
        tables = [row[0] for row in connection.execute(
            "SELECT tablename FROM pg_tables WHERE schemaname='public' ORDER BY tablename")]
        return {table: connection.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
                for table in tables}


class HostedDemoCase(DemoSessionCase):
    """An application built exactly as `uvicorn api.main:app` would build it on the host."""

    @contextmanager
    def hosted_app(self, *, test_mode: bool):
        """The environment stays in place while the app serves: some settings are read late."""
        environment = hosted_environment(DEMO_DSN, self.name, test_mode=test_mode)
        with patch.dict(os.environ, environment, clear=True):
            from api.main import create_app
            yield create_app()

    def visitor_on(self, app):
        browser = Browser(app, origin=ORIGIN, host=HOST)
        status, session = browser.start()
        self.assertEqual(200, status, session)
        return browser, session, session["current_run"]["replay_id"], cases_of(session)

    def each_environment(self, check):
        """With the demo command's local Test Mode values, and without them."""
        for test_mode in (True, False):
            with self.subTest(test_mode_values=test_mode), \
                    self.hosted_app(test_mode=test_mode) as app:
                check(app)

    def refused_sweep(self, app, modules: set[str], values: dict[str, str]):
        """Call every route of these modules as a stranger would. Return what was not refused."""
        stranger = Stranger(app, origin=ORIGIN, host=HOST)
        served = []
        for method, template, module in sorted(route_table(app)):
            if module not in modules:
                continue
            path = fill(template, values)
            status, body = stranger.call(method, path)
            if status not in REFUSED_STATUSES:
                served.append((method, path, status, body))
        return served


class RouteTableTests(HostedDemoCase):
    def test_every_route_is_in_exactly_one_group(self):
        def check(app):
            table = route_table(app)
            openapi = {(method.upper(), path) for path, methods in app.openapi()["paths"].items()
                       for method in methods}
            self.assertLessEqual(openapi, {(method, path) for method, path, _ in table},
                                 "the walk missed a route the schema lists")
            unknown = sorted(route for route in table
                             if route[2] not in REFUSED_MODULES | set(ANSWERING_MODULES))
            self.assertEqual([], unknown, "put each new route's module in one group above")
            for method, path, module in table:
                if module in ANSWERING_MODULES:
                    self.assertIsNone(REFUSED_PATHS.match(path), (method, path, module))
            # Each refused family is really in the table, so the sweeps below test something.
            for family in ("/replays", "/cases", "/merchant", "/test-mode", "/docs", "/redoc",
                           "/openapi.json"):
                self.assertTrue(any(path == family or path.startswith(family + "/")
                                    for _, path, _ in table), family)
            self.assertTrue(any(path.startswith("/demo/") for _, path, _ in table))
        self.each_environment(check)


class AnsweringRouteTests(HostedDemoCase):
    def test_the_synthetic_journey_answers_on_the_hosted_app(self):
        def check(app):
            browser, session, run, cases = self.visitor_on(app)
            self.assertIn("; Secure", browser.set_cookie[0])
            self.assertTrue(browser.set_cookie[0].startswith("__Host-"))
            self.assertEqual("synthetic", session["evidence_source"])
            shown = [session]
            base = f"/demo/runs/{run}"
            for path in (f"{base}/next-case", f"{base}/cases", f"{base}/cases/{cases[0]}",
                         f"{base}/cases/{cases[0]}/investigation",
                         f"{base}/cases/{cases[0]}/workflow-state"):
                status, body = browser.send("GET", path)
                self.assertEqual(200, status, (path, body))
                shown.append(body)
            for case in cases:
                status, body = browser.decide(run, case)
                self.assertEqual(200, status, body)
                status, body = browser.reveal(run, case)
                self.assertEqual(200, status, body)
                shown.append(body)
                self.assertEqual(200, browser.send(
                    "GET", f"{base}/cases/{case}/revealed-outcome")[0])
            status, body = browser.complete(run)
            self.assertEqual((200, "completed"), (status, body["state"]))
            for path in (base, f"{base}/missed-cases", "/demo/session"):
                status, body = browser.send("GET", path)
                self.assertEqual(200, status, (path, body))
                shown.append(body)
            status, body = browser.again(run)
            self.assertEqual((200, 2), (status, body["current_run"]["run_number"]))
            for body in shown:
                self.assertIsNone(FORBIDDEN_WORDS.search(json.dumps(body)), body)
        self.each_environment(check)

    def test_every_answering_route_answers(self):
        """Read from the route table, so a new demo or lab route is called here too."""
        def check(app):
            browser, _, run, cases = self.visitor_on(app)
            values = {"replay_id": run, "recommendation_id": cases[0], "release_id": RELEASE_ID}
            called = 0
            for method, template, module in sorted(route_table(app)):
                if module not in ANSWERING_MODULES:
                    continue
                path = fill(template, values)
                status, body = browser.send(
                    method, path, None if method == "GET" else {},
                    {"Idempotency-Key": new_key(), "Start-Key": new_key()})
                called += 1
                # Answered by the route itself: not missing, not a refused method, no failure.
                # The Policy Lab may say its release file is not on this computer.
                lab_without_release = (module == "api.routes.policies" and status == 503
                                       and body == {"detail": "policy lab release unavailable"})
                self.assertFalse(status == 404 and body == {"detail": "Not Found"}, path)
                self.assertNotEqual(405, status, path)
                self.assertTrue(status < 500 or lab_without_release, (method, path, status, body))
            self.assertGreater(called, 10)
        self.each_environment(check)

    def test_the_demo_command_readiness_path_answers(self):
        """`scripts/local_app.py` waits on this path before it opens the website. The demo serves
        no documentation route, so it may not wait on /openapi.json."""
        def check(app):
            stranger = Stranger(app, origin=ORIGIN, host=HOST)
            for root_path in ("", "/api"):
                status, body = stranger.call("GET", local_app.READY_PATH, root_path=root_path)
                self.assertEqual(200, status, body)
        self.each_environment(check)

    @requires_private(local_app.RELEASE)
    def test_the_policy_lab_release_answers_labelled_historical(self):
        def check(app):
            browser = Browser(app, origin=ORIGIN, host=HOST)
            status, body = browser.send("GET", f"/evaluations/{RELEASE_ID}")
            self.assertEqual(200, status, body)
            self.assertIn("historical", json.dumps(body).lower())
        self.each_environment(check)


class RefusedRouteTests(HostedDemoCase):
    def check_refused(self, modules: set[str]):
        def check(app):
            _, _, run, cases = self.visitor_on(app)
            values = {"replay_id": run, "recommendation_id": cases[0], "order_id": "order_1",
                      "payment_id": "pay_1", "currency": "INR", "release_id": RELEASE_ID,
                      "intent_id": "00000000-0000-0000-0000-000000000001",
                      "receipt_id": "00000000-0000-0000-0000-000000000002"}
            before = table_counts()
            self.assertEqual([], self.refused_sweep(app, modules, values))
            self.assertEqual(before, table_counts(), "a refused request stored something")
        self.each_environment(check)

    def test_historical_run_routes_are_refused(self):
        """Even with a real demo run's ID, the historical routes do not show it."""
        self.check_refused(HISTORICAL_MODULES)

    def test_merchant_desk_routes_are_refused(self):
        self.check_refused(MERCHANT_DESK_MODULES)

    def test_reviewer_sign_in_routes_are_refused(self):
        """TB-9, TB-10: no sign-in or sign-out answers, and a sign-in try stores nothing."""
        self.check_refused(REVIEWER_SIGN_IN_MODULES)

        def try_sign_in(app):
            before = table_counts()
            status, body = Browser(app, origin=ORIGIN, host=HOST).send(
                "POST", "/merchant/auth/sign-in",
                {"username": "visitor", "password": "invented-not-a-real-login"})
            self.assertIn(status, REFUSED_STATUSES, body)
            self.assertEqual(before, table_counts(), "a sign-in try stored something")
        self.each_environment(try_sign_in)

    def test_test_mode_routes_are_refused(self):
        """TB-11: no Test Mode evidence is listed, shown or noted."""
        self.check_refused(TEST_MODE_MODULES)

    def test_documentation_routes_are_refused(self):
        """TB-11: /docs, /redoc, /docs/oauth2-redirect and /openapi.json."""
        self.check_refused(DOCUMENTATION_MODULES)

    def test_refused_routes_stay_refused_behind_a_path_prefix(self):
        """TB-9: under an ASGI root path every refused route is still refused, and nothing is
        stored. The demo still answers there."""
        def check(app):
            _, _, run, cases = self.visitor_on(app)
            values = {"replay_id": run, "recommendation_id": cases[0], "order_id": "order_1",
                      "payment_id": "pay_1", "currency": "INR", "release_id": RELEASE_ID,
                      "intent_id": "00000000-0000-0000-0000-000000000001",
                      "receipt_id": "00000000-0000-0000-0000-000000000002"}
            stranger = Stranger(app, origin=ORIGIN, host=HOST)
            before, served = table_counts(), []
            for method, template, module in sorted(route_table(app)):
                if module not in REFUSED_MODULES:
                    continue
                path = fill(template, values)
                for root_path in ("/api", "/reviewbound/api"):
                    status, body = stranger.call(method, path, root_path=root_path)
                    if status not in REFUSED_STATUSES:
                        served.append((root_path, method, path, status, body))
            self.assertEqual([], served)
            self.assertEqual(before, table_counts(), "a refused request stored something")
            self.assertEqual(200, stranger.call("GET", "/demo/session", root_path="/api")[0])
        self.each_environment(check)


class Stranger(Browser):
    """A visitor with no cookie. Reads any answer, JSON or not, and can send under a path prefix,
    as a request arrives behind a proxy that mounts the API there."""

    def call(self, method, path, root_path=""):
        raw = b"" if method == "GET" else b"{}"
        headers = [(b"host", self.host.encode()), (b"content-type", b"application/json"),
                   (b"content-length", str(len(raw)).encode()), (b"origin", self.origin.encode()),
                   (b"idempotency-key", new_key().encode()), (b"start-key", new_key().encode())]
        messages, delivered = [], False

        async def receive():
            nonlocal delivered
            if delivered:
                return {"type": "http.disconnect"}
            delivered = True
            return {"type": "http.request", "body": raw, "more_body": False}

        async def reply(message):
            messages.append(message)

        full = root_path + path
        try:
            asyncio.run(self.app({
                "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "scheme": "https",
                "method": method, "path": full, "raw_path": full.encode(), "query_string": b"",
                "root_path": root_path, "client": ("127.0.0.1", 1), "server": (self.host, 443),
                "headers": headers}, receive, reply))
        except Exception:  # The error middleware sends its 500 first, then raises again.
            pass
        start = next(m for m in messages if m["type"] == "http.response.start")
        text = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
        try:
            return start["status"], json.loads(text or b"null")
        except ValueError:
            return start["status"], text[:80]


if __name__ == "__main__":
    unittest.main()
