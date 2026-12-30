"""docs/DEMO_API.md: every demo response has `Cache-Control: no-store`, the refusals the framework
makes included. Owner's local finding of 28 December 2026: a demo 422 had no such header.

Invented demo data only, as in test_demo_sessions. Runs in public CI.
"""

from __future__ import annotations

import asyncio
import unittest
from unittest.mock import patch
from uuid import uuid4

from api.services.demo_sessions import DemoSessionService
from test_demo_sessions import Browser, DemoSessionCase, new_key
from test_policy_lab_api import request


VALIDATION = {"detail": "request validation failed"}
# Read by test_demo_sessions. Named here so that scripts/run_tests.py makes these databases for this module.
DATABASES = ("REVIEWBOUND_T2B_DEMO_TEST_DATABASE_URL", "REVIEWBOUND_T2B_HISTORICAL_TEST_DATABASE_URL")


class DemoNoStoreTests(DemoSessionCase):
    def assert_no_store(self, browser, status, body, expected_status, expected_body=None):
        self.assertEqual(expected_status, status, body)
        if expected_body is not None:
            self.assertEqual(expected_body, body)
        self.assertEqual("no-store", browser.headers.get("cache-control"), (status, body))

    def test_badly_formed_demo_requests_are_422_with_no_store(self):
        browser, _session, run, cases = self.visitor()
        case = cases[0]
        badly_formed = (
            ("POST", "/demo/start", {}, {}),  # no Start-Key
            ("POST", "/demo/start", {"extra": 1}, {"Start-Key": new_key()}),
            ("POST", "/demo/start-again", {"after_replay_id": "not-a-run"}, {}),
            ("GET", "/demo/runs/not-a-uuid", None, {}),
            ("GET", f"/demo/runs/{run}/cases?limit=many", None, {}),
            ("GET", f"/demo/runs/{run}/next-case?after=not-a-uuid", None, {}),
            ("GET", f"/demo/runs/{run}/cases/not-a-uuid/investigation", None, {}),
            ("POST", f"/demo/runs/{run}/cases/{case}/decisions", {"action": "approve", "reason": "x"},
             {"Idempotency-Key": new_key()}),
            ("POST", f"/demo/runs/{run}/cases/{case}/decisions", {"action": "investigate", "reason": "x"}, {}),
            ("POST", f"/demo/runs/{run}/cases/{case}/reveal", {"x": 1}, {"Idempotency-Key": new_key()}),
            ("POST", f"/demo/runs/{run}/complete", {"confirm_end_active_review": "maybe"}, {}),
        )
        for method, path, payload, headers in badly_formed:
            with self.subTest(method=method, path=path):
                status, body = browser.send(method, path, payload, headers)
                self.assert_no_store(browser, status, body, 422, VALIDATION)
        status, body = browser.send("POST", f"/demo/runs/{run}/complete", body=b"{not json")
        self.assert_no_store(browser, status, body, 422, VALIDATION)

    def test_a_demo_refusal_and_an_answer_keep_no_store(self):
        browser, _session, run, _cases = self.visitor()
        self.assert_no_store(browser, *browser.send("GET", f"/demo/runs/{run}"), 200)
        self.assert_no_store(browser, *browser.send("GET", f"/demo/runs/{uuid4()}"), 404)
        self.assert_no_store(browser, *Browser(self.app).send("GET", f"/demo/runs/{run}"), 401)

    def test_a_wrong_method_on_a_demo_path_has_no_store(self):
        browser = Browser(self.app)
        status, body = browser.send("DELETE", "/demo/session")
        self.assertEqual(405, status, body)
        self.assertEqual({"detail": "Method Not Allowed"}, body)
        self.assertEqual("no-store", browser.headers.get("cache-control"))

    def test_a_failed_demo_request_has_no_store(self):
        messages = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        # demo_errors() turns a failure inside the service into demo_unavailable. An answer that does not
        # match its schema fails after that, in the framework, and reaches the 500 handler.
        with patch.object(DemoSessionService, "session", return_value={"not": "a session"}):
            try:
                asyncio.run(self.app({
                    "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "scheme": "http",
                    "method": "GET", "path": "/demo/session", "raw_path": b"/demo/session",
                    "query_string": b"", "root_path": "", "client": ("127.0.0.1", 1),
                    "server": ("127.0.0.1", 80), "headers": [(b"host", b"127.0.0.1:4173")],
                }, receive, send))
            except Exception:
                pass  # Starlette sends the handler's answer, then raises the error again for the server log.
        start = next(m for m in messages if m["type"] == "http.response.start")
        self.assertEqual(500, start["status"])
        self.assertIn((b"cache-control", b"no-store"), start["headers"])
        body = b"".join(m.get("body", b"") for m in messages if m["type"] == "http.response.body")
        self.assertEqual(b'{"detail":"request failed"}', body)

    def test_lab_validation_answers_are_unchanged(self):
        """Outside /demo the 422 answer is as before: same status and body."""
        status, body = request(self.app, "POST", "/policies/review-economics", payload={"assumptions": 1})
        self.assertEqual((422, VALIDATION), (status, body))


if __name__ == "__main__":
    unittest.main()
