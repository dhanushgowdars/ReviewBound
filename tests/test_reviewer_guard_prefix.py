"""TB-9 on this application: the reviewer guard holds behind a path prefix (an ASGI root path).

Before the fix the guard compared `request.url.path` with `/merchant`. A proxy that mounts the API
under a prefix sends `/api/merchant/...` with root path `/api`; the router still matched the merchant
route, but the guard did not, so reading routes ran their handlers without a reviewer and
`/merchant/auth/me` failed with a 500. These checks failed on private main 938cac5.

Also: every merchant route refuses on its own when no guard named a reviewer (a second check), and
the rule that picks the synthetic demo's isolation is read from settings alone. The local lab and
the merchant desk keep their documentation pages and routes.

Uses REVIEWBOUND_REVIEWER_AUTH_TEST_DATABASE_URL, as tests/test_reviewer_auth.py does. Invented data
only: one invented reviewer account.
"""

from __future__ import annotations

import asyncio
import json
import os
import unittest
from unittest import mock

from fastapi import FastAPI

from api.config import DemoSettings
from api.db import apply_migrations, connect
from api.main import create_app, serves_synthetic_demo_only
from api.routes.merchant import router as merchant_router
from api.routes.review_desk import router as review_desk_router
from api.routes.reviewer_auth import COOKIE, OPEN, router as reviewer_auth_router
from api.services.reviewer_auth import ReviewerAuthService
from tests.test_reviewer_auth import PASSWORD, TABLES
from tests.test_review_desk import settings

DSN = os.environ.get("REVIEWBOUND_REVIEWER_AUTH_TEST_DATABASE_URL")
READY = unittest.skipUnless(DSN, "set the reviewer auth database")
ROOT_PATHS = ("/api", "/reviewbound/api")
VALUES = {"{intent_id}": "1", "{currency}": "INR", "{order_id}": "order_A", "{payment_id}": "pay_A"}


async def call(app, method, path, *, root_path="", token=None):
    """One request as a server behind a prefix sends it: the full path, and the prefix apart."""
    raw = b"" if method == "GET" else b"{}"
    sent = []

    async def receive():
        return {"type": "http.request", "body": raw, "more_body": False}

    async def send(message):
        sent.append(message)

    headers = [(b"host", b"test"), (b"content-type", b"application/json"),
               (b"content-length", str(len(raw)).encode())]
    if token:
        headers.append((b"cookie", f"{COOKIE}={token}".encode()))
    full = root_path + path
    try:
        await app({"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
                   "method": method, "scheme": "https", "path": full, "raw_path": full.encode(),
                   "query_string": b"", "root_path": root_path, "headers": headers,
                   "client": ("127.0.0.1", 1), "server": ("test", 443)}, receive, send)
    except Exception:  # The error middleware sends its 500 first, then raises again.
        pass
    start = next(m for m in sent if m["type"] == "http.response.start")
    text = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body")
    try:
        return start["status"], json.loads(text or b"null")
    except ValueError:
        return start["status"], text[:80]


def merchant_routes(app) -> list[tuple[str, str]]:
    """(method, filled path) for every merchant route that needs a reviewer, from the schema."""
    found = []
    for template, methods in app.openapi()["paths"].items():
        if not template.startswith("/merchant") or template in OPEN:
            continue
        path = template
        for name, value in VALUES.items():
            path = path.replace(name, value)
        found.extend((method.upper(), path) for method in methods)
    return sorted(found)


def counts() -> dict[str, int]:
    with connect(DSN) as connection:
        return {table: connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                for table in TABLES}


@READY
class GuardBehindAPrefix(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        apply_migrations(DSN)

    def setUp(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute(f"TRUNCATE {', '.join(TABLES)} CASCADE")
        self.accounts = ReviewerAuthService(DSN, settings())
        self.accounts.create("asha", "Asha", PASSWORD)
        self.app = create_app(DSN, test_mode_settings=settings())

    def run_call(self, *args, **kwargs):
        return asyncio.run(call(self.app, *args, **kwargs))

    def test_every_merchant_route_needs_a_reviewer_under_any_root_path(self):
        routes = merchant_routes(self.app)
        self.assertGreater(len(routes), 10)
        before = counts()
        for root_path in ("", *ROOT_PATHS):
            for method, path in routes:
                for token in (None, "not-a-session"):
                    with self.subTest(root_path=root_path, method=method, path=path, token=token):
                        status, body = self.run_call(method, path, root_path=root_path, token=token)
                        self.assertEqual((401, "sign_in_required"), (status, body["code"]), body)
        self.assertEqual(before, counts(), "a refused request stored something")

    def test_a_signed_in_reviewer_is_named_under_a_root_path(self):
        token = self.accounts.sign_in({"username": "asha", "password": PASSWORD})[1]
        for root_path in ("", *ROOT_PATHS):
            with self.subTest(root_path=root_path):
                status, body = self.run_call("GET", "/merchant/auth/me", root_path=root_path,
                                             token=token)
                self.assertEqual((200, "asha"), (status, body["reviewer"]["username"]))

    def test_the_lab_keeps_its_documentation_and_test_mode_routes(self):
        """Only the synthetic demo is isolated. The lab on the owner's computer is unchanged."""
        for path in ("/openapi.json", "/docs", "/redoc"):
            self.assertEqual(200, self.run_call("GET", path)[0], path)
        status, body = self.run_call("GET", "/test-mode/events")
        self.assertEqual((200, 0), (status, body["total"]))


class SecondCheck(unittest.TestCase):
    def test_no_merchant_handler_runs_without_a_reviewer_even_without_the_guard(self):
        """The merchant routers alone, with no guard in front: each route still refuses, and no
        service is made, so nothing reads or writes a database."""
        app = FastAPI()
        for router in (merchant_router, review_desk_router, reviewer_auth_router):
            app.include_router(router)

        def never():
            raise AssertionError("a merchant service was made without a reviewer")

        for name in ("merchant_order", "review_desk", "refund", "reviewer_auth"):
            setattr(app.state, f"{name}_service_factory", never)
        routes = merchant_routes(app)
        self.assertIn(("GET", "/merchant/auth/me"), routes)
        self.assertIn(("GET", "/merchant/queue"), routes)
        for method, path in routes:
            with self.subTest(method=method, path=path):
                status, body = asyncio.run(call(app, method, path))
                self.assertEqual((401, {"detail": "sign in first"}), (status, body))


class DemoIsolationSwitch(unittest.TestCase):
    """The synthetic demo is isolated when its database is also the main one. Read from settings."""

    def test_the_demo_database_as_the_main_one_is_the_demo_only(self):
        demo = DemoSettings(url="host=db dbname=reviewbound_demo")
        self.assertTrue(serves_synthetic_demo_only("host=db dbname=reviewbound_demo", demo))
        self.assertTrue(serves_synthetic_demo_only(
            "postgresql://u@db:5432/reviewbound_demo", demo))
        named = DemoSettings(url="postgresql://u@db/demo_copy", expected_database="demo_copy")
        self.assertTrue(serves_synthetic_demo_only("dbname=demo_copy", named))

    def test_a_missing_or_unreadable_main_database_is_the_safe_answer(self):
        demo = DemoSettings(url="dbname=reviewbound_demo")
        with mock.patch.dict(os.environ):
            os.environ.pop("REVIEWBOUND_DATABASE_URL", None)
            self.assertTrue(serves_synthetic_demo_only(None, demo))
        self.assertTrue(serves_synthetic_demo_only("not a = valid 'conninfo", demo))
        self.assertTrue(serves_synthetic_demo_only("host=db", demo))

    def test_the_lab_and_the_desk_are_not_the_demo(self):
        demo = DemoSettings(url="dbname=reviewbound_demo")
        self.assertFalse(serves_synthetic_demo_only("dbname=reviewbound_app", demo))
        self.assertFalse(serves_synthetic_demo_only("dbname=reviewbound_app", None))
        self.assertFalse(serves_synthetic_demo_only("dbname=reviewbound_demo", None))
        with mock.patch.dict(os.environ, {"REVIEWBOUND_DATABASE_URL":
                                                   "dbname=reviewbound_acceptance"}):
            self.assertFalse(serves_synthetic_demo_only(None, demo))


if __name__ == "__main__":
    unittest.main()
