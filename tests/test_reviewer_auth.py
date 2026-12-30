"""Stage 8: reviewer accounts, sessions and sign-in in front of every merchant route. Invented data only."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
import os
import unittest

import psycopg

from api.db import apply_migrations, connect
from api.main import create_app
from api.services.merchant_orders import MerchantOrderService
from api.services.reviewer_auth import COOKIE, FAILURES_ALLOWED, ReviewerAuthService, hash_password, verify_password
from tests.test_review_desk import order, settings

DSN = os.environ.get("REVIEWBOUND_REVIEWER_AUTH_TEST_DATABASE_URL")
READY = unittest.skipUnless(DSN, "set the reviewer auth database")
PASSWORD = "a-long-invented-password"
NOW = datetime(2026, 12, 26, 12, tzinfo=timezone.utc)
TABLES = ("merchant_reviewer_sessions", "merchant_reviewer_sign_in_attempts", "merchant_reviewers",
          "merchant_review_decisions", "merchant_review_overrides", "merchant_case_locks",
          "merchant_order_audit_events", "merchant_order_versions", "merchant_orders", "test_mode_entity_states")


class Passwords(unittest.TestCase):
    def test_scrypt_hashes_with_their_own_salt(self):
        first, second = hash_password(PASSWORD), hash_password(PASSWORD)
        self.assertNotEqual(first, second)
        self.assertTrue(first.startswith("scrypt$16384$8$1$"))
        self.assertNotIn(PASSWORD, first)
        self.assertTrue(verify_password(PASSWORD, first))
        self.assertFalse(verify_password(PASSWORD + "x", first))
        self.assertFalse(verify_password(PASSWORD, "not-a-hash"))

    def test_short_passwords_are_refused(self):
        with self.assertRaises(ValueError):
            hash_password("short")


async def call(app, method, path, body=None, *, token=None, kind="application/json"):
    raw = b"" if body is None else (body if isinstance(body, bytes) else json.dumps(body).encode())
    sent, route = [], path.partition("?")

    async def receive():
        return {"type": "http.request", "body": raw, "more_body": False}

    async def send(message):
        sent.append(message)

    headers = [(b"host", b"test"), (b"content-type", kind.encode())]
    if token:
        headers.append((b"cookie", f"{COOKIE}={token}".encode()))
    await app({"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1", "method": method, "scheme": "http",
               "path": route[0], "raw_path": route[0].encode(), "query_string": route[2].encode(), "root_path": "",
               "headers": headers, "client": ("127.0.0.1", 1), "server": ("test", 80)}, receive, send)
    start = next(m for m in sent if m["type"] == "http.response.start")
    text = b"".join(m.get("body", b"") for m in sent if m["type"] == "http.response.body").decode()
    cookies = [v.decode() for k, v in start["headers"] if k == b"set-cookie"]
    return start["status"], json.loads(text or "null"), cookies, text


@READY
class ReviewerAccounts(unittest.TestCase):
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

    def sign_in(self, username="asha", password=PASSWORD):
        return self.run_call("POST", "/merchant/auth/sign-in", {"username": username, "password": password})

    def token(self, username="asha"):
        return self.accounts.sign_in({"username": username, "password": PASSWORD})[1]

    def sql(self, statement, *args):
        with connect(DSN, autocommit=True) as connection:
            return connection.execute(statement, args)

    def test_sign_in_sets_a_safe_cookie_and_sends_no_secret(self):
        status, body, cookies, text = self.sign_in()
        self.assertEqual((200, {"username": "asha", "display_name": "Asha"}), (status, body["reviewer"]))
        cookie = cookies[0]
        for part in ("HttpOnly", "Secure", "SameSite=strict", "Path=/"):
            self.assertIn(part.lower(), cookie.lower())
        self.assertNotIn("scrypt", text)
        self.assertNotIn(PASSWORD, text)
        token = cookie.split(";")[0].split("=", 1)[1]
        self.assertEqual(64, len(self.sql("SELECT token_hash FROM merchant_reviewer_sessions").fetchone()[0]))
        self.assertEqual(0, self.sql("SELECT count(*) FROM merchant_reviewer_sessions WHERE token_hash = %s",
                                     token).fetchone()[0])
        status, me, _, _ = self.run_call("GET", "/merchant/auth/me", token=token)
        self.assertEqual((200, "asha"), (status, me["reviewer"]["username"]))

    def test_wrong_password_and_unknown_user_answer_the_same(self):
        wrong, unknown = self.sign_in(password="not-the-password!"), self.sign_in("nobody")
        self.assertEqual((401, "sign_in_failed"), (wrong[0], wrong[1]["code"]))
        self.assertEqual(wrong[1], unknown[1])
        self.assertEqual([], wrong[2])

    def test_repeated_failures_pause_the_username(self):
        for _ in range(FAILURES_ALLOWED):
            self.sign_in(password="not-the-password!")
        status, body, _, _ = self.sign_in()
        self.assertEqual((429, "too_many_attempts"), (status, body["code"]))
        self.assertEqual(FAILURES_ALLOWED, self.sql(
            "SELECT count(*) FROM merchant_reviewer_sign_in_attempts WHERE NOT succeeded").fetchone()[0])

    def test_every_merchant_route_needs_a_signed_in_reviewer(self):
        paths = self.app.openapi()["paths"]
        for template, methods in paths.items():
            if not template.startswith("/merchant") or template in ("/merchant/auth/sign-in", "/merchant/auth/sign-out"):
                continue
            path = template.replace("{intent_id}", "1").replace("{currency}", "INR")
            path = path.replace("{order_id}", "order_A").replace("{payment_id}", "pay_A")
            for method in methods:
                with self.subTest(method=method, path=path):
                    status, body, _, _ = self.run_call(method.upper(), path, {} if method != "get" else None,
                                                       token="not-a-session")
                    self.assertEqual((401, "sign_in_required"), (status, body["code"]))

    def test_the_reviewer_comes_from_the_session_never_the_request(self):
        MerchantOrderService(DSN, settings()).register(order("order_A1"), NOW)
        self.sql("""INSERT INTO test_mode_entity_states (environment, account_fingerprint, payment_id, order_id, status,
                        amount, currency, source_event_id, source_time)
                    VALUES ('test', %s, 'pay_A1', 'order_A1', 'captured', 1000, 'INR', 'evt_A1',
                            '2026-12-26 09:59:00+00')""", "c" * 64)
        token = self.token()
        status, opened, _, _ = self.run_call("POST", "/merchant/cases/order_A1/open", {"minutes_available": 30},
                                             token=token)
        self.assertEqual(201, status)
        status, body, _, _ = self.run_call("POST", "/merchant/cases/order_A1/decisions", {
            "reviewer": "ravi", "lock_token": opened["lock_token"], "action": "verify", "reason": "Called"},
            token=token)
        self.assertEqual((422, "reviewer_from_sign_in"), (status, body["code"]))
        status, body, _, _ = self.run_call("POST", "/merchant/cases/order_A1/decisions", {
            "lock_token": opened["lock_token"], "action": "verify", "reason": "Called the customer"}, token=token)
        self.assertEqual((201, "asha"), (status, body["decided_by"]))
        self.assertEqual("asha", self.sql("SELECT reviewer FROM merchant_review_decisions").fetchone()[0])

    def test_sign_out_ends_the_session(self):
        token = self.token()
        status, _, cookies, _ = self.run_call("POST", "/merchant/auth/sign-out", {}, token=token)
        self.assertEqual(200, status)
        self.assertIn("max-age=0", cookies[0].lower())
        self.assertEqual(401, self.run_call("GET", "/merchant/auth/me", token=token)[0])
        self.assertEqual(200, self.run_call("POST", "/merchant/auth/sign-out", {}, token=token)[0])

    def test_sessions_expire_when_idle_and_at_their_absolute_limit(self):
        idle, absolute = self.token(), self.token()
        self.sql("UPDATE merchant_reviewer_sessions SET idle_expires_at = clock_timestamp() - interval '1 second' "
                 "WHERE token_hash = encode(sha256(%s::bytea), 'hex')", idle)
        self.assertEqual(401, self.run_call("GET", "/merchant/auth/me", token=idle)[0])
        with connect(DSN, autocommit=True) as connection:
            connection.execute("ALTER TABLE merchant_reviewer_sessions DISABLE TRIGGER merchant_reviewer_sessions_protect")
            connection.execute("UPDATE merchant_reviewer_sessions SET absolute_expires_at = created_at + interval '1 ms',"
                               " idle_expires_at = created_at + interval '1 ms' WHERE token_hash = "
                               "encode(sha256(%s::bytea), 'hex')", (absolute,))
            connection.execute("ALTER TABLE merchant_reviewer_sessions ENABLE TRIGGER merchant_reviewer_sessions_protect")
        self.assertEqual(401, self.run_call("GET", "/merchant/auth/me", token=absolute)[0])

    def test_a_new_password_or_a_disabled_account_ends_every_session(self):
        token = self.token()
        self.accounts.set_password("asha", PASSWORD + "-new")
        self.assertEqual(401, self.run_call("GET", "/merchant/auth/me", token=token)[0])
        token = self.accounts.sign_in({"username": "asha", "password": PASSWORD + "-new"})[1]
        self.accounts.disable("asha")
        self.assertEqual(401, self.run_call("GET", "/merchant/auth/me", token=token)[0])
        self.assertEqual(401, self.sign_in(password=PASSWORD + "-new")[0])

    def test_another_merchant_s_reviewer_cannot_use_this_desk(self):
        theirs = ReviewerAuthService(DSN, settings("d" * 64))
        theirs.create("ravi", "Ravi", PASSWORD)
        token = theirs.sign_in({"username": "ravi", "password": PASSWORD})[1]
        self.assertEqual(401, self.run_call("GET", "/merchant/auth/me", token=token)[0])
        self.assertEqual(401, self.sign_in("ravi")[0])

    def test_changes_need_json_so_a_cross_site_form_cannot_send_them(self):
        token = self.token()
        status, body, _, _ = self.run_call("POST", "/merchant/payments/pay_A/refunds", b"x=1", token=token,
                                           kind="application/x-www-form-urlencoded")
        self.assertEqual((415, "json_required"), (status, body["code"]))

    def test_the_database_keeps_identities_and_never_deletes(self):
        with self.assertRaisesRegex(psycopg.Error, "never change"):
            self.sql("UPDATE merchant_reviewers SET username = 'someone'")
        with self.assertRaisesRegex(psycopg.Error, "never deleted"):
            self.sql("DELETE FROM merchant_reviewers")
        self.sign_in(password="not-the-password!")
        with self.assertRaisesRegex(psycopg.Error, "append-only"):
            self.sql("UPDATE merchant_reviewer_sign_in_attempts SET succeeded = true")
