"""Test helper: an app whose every request carries a signed-in reviewer's session cookie."""

from __future__ import annotations

import psycopg

from api.services.reviewer_auth import COOKIE, ReviewerAuthService

PASSWORD = "invented-test-password-1"


def sign_in(dsn, settings, username: str = "asha") -> str:
    """Make the reviewer if needed, sign in, and return the session token."""
    service = ReviewerAuthService(dsn, settings)
    try:
        service.create(username, username.title(), PASSWORD)
    except psycopg.errors.UniqueViolation:
        pass
    return service.sign_in({"username": username, "password": PASSWORD})[1]


def as_reviewer(app, dsn, settings, username: str = "asha"):
    """The same app, with the reviewer's cookie added to every request."""
    cookie = f"{COOKIE}={sign_in(dsn, settings, username)}".encode()

    async def signed_in(scope, receive, send):
        if scope["type"] == "http":
            scope = {**scope, "headers": [*scope["headers"], (b"cookie", cookie)]}
        await app(scope, receive, send)

    signed_in.state = app.state
    return signed_in
