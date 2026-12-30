"""Stage 8: reviewer accounts and server-side sessions for the merchant desk.

One merchant scope (the server's configured Test Mode account). Accounts are made on the server with
scripts/reviewer_accounts.py; the API has no sign-up. Passwords are kept as scrypt hashes and compared
in constant time. A session is a random token in an HttpOnly cookie; the server keeps only its SHA-256,
and the session ends on sign-out, after 30 minutes without use, or 12 hours after sign-in. Five failed
sign-ins for one username in 15 minutes pause that username for 15 minutes. The reviewer named on every
decision, outcome and refund is the signed-in account, never a name the client sends.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from hashlib import scrypt, sha256
import hmac
import re
import secrets

from api.config import TestModeSettings
from api.db import merchant_connect
from api.services.review_desk import DeskRefused

USERNAME = re.compile(r"[a-z][a-z0-9_.-]{2,39}")
MIN_PASSWORD, MAX_PASSWORD = 12, 256
SCRYPT = {"n": 2 ** 14, "r": 8, "p": 1}
IDLE, ABSOLUTE = timedelta(minutes=30), timedelta(hours=12)
FAILURES_ALLOWED, FAILURE_WINDOW = 5, timedelta(minutes=15)
COOKIE = "rb_reviewer"


def _check_password(password: str) -> None:
    if not isinstance(password, str) or not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
        raise ValueError(f"a password has {MIN_PASSWORD} to {MAX_PASSWORD} characters")


def hash_password(password: str, *, salt: bytes | None = None, n=SCRYPT["n"], r=SCRYPT["r"], p=SCRYPT["p"]) -> str:
    _check_password(password)
    salt = salt or secrets.token_bytes(16)
    digest = scrypt(password.encode(), salt=salt, n=n, r=r, p=p, dklen=64, maxmem=64 * 1024 * 1024)
    return f"scrypt${n}${r}${p}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        _, n, r, p, salt, digest = stored.split("$")
        if not MIN_PASSWORD <= len(password) <= MAX_PASSWORD:
            return False
        candidate = scrypt(password.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p), dklen=64,
                           maxmem=64 * 1024 * 1024)
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(candidate.hex(), digest)


# A real hash to compare against when the username is unknown, so a wrong username takes as long as a
# wrong password and does not reveal which usernames exist.
_DUMMY = hash_password("not-a-real-password", salt=b"\0" * 16)


def _token_hash(token: str) -> str:
    return sha256(token.encode()).hexdigest()


@dataclass(frozen=True)
class Reviewer:
    reviewer_id: int
    username: str
    display_name: str


class ReviewerAuthService:
    def __init__(self, dsn: str | None, settings: TestModeSettings):
        if settings.environment != "test":
            raise ValueError("reviewer accounts use Test Mode integration data only")
        self.dsn = dsn
        self.scope = (settings.environment, settings.account_fingerprint)

    def _connect(self):
        return merchant_connect(self.dsn)

    # ---- accounts, on the server only ----------------------------------------------------------

    def create(self, username: str, display_name: str, password: str) -> Reviewer:
        if not USERNAME.fullmatch(username or ""):
            raise ValueError("a username is 3 to 40 lower-case letters, digits, dots, dashes or underscores")
        if not isinstance(display_name, str) or not 1 <= len(display_name.strip()) <= 80:
            raise ValueError("a display name has 1 to 80 characters")
        stored = hash_password(password)
        with self._connect() as connection:
            row = connection.execute(
                """INSERT INTO merchant_reviewers (environment, account_fingerprint, username, display_name,
                       password_hash) VALUES (%s, %s, %s, %s, %s) RETURNING reviewer_id""",
                (*self.scope, username, display_name.strip(), stored)).fetchone()
        return Reviewer(row[0], username, display_name.strip())

    def set_password(self, username: str, password: str) -> None:
        stored = hash_password(password)
        with self._connect() as connection, connection.transaction():
            row = connection.execute(
                """UPDATE merchant_reviewers SET password_hash = %s, password_changed_at = clock_timestamp()
                    WHERE environment = %s AND account_fingerprint = %s AND username = %s AND disabled_at IS NULL
                    RETURNING reviewer_id""", (stored, *self.scope, username)).fetchone()
            if row is None:
                raise ValueError("no active reviewer has that username")
            self._revoke_all(connection, row[0])  # A new password signs every session out.

    def disable(self, username: str) -> None:
        with self._connect() as connection, connection.transaction():
            row = connection.execute(
                """UPDATE merchant_reviewers SET disabled_at = clock_timestamp()
                    WHERE environment = %s AND account_fingerprint = %s AND username = %s AND disabled_at IS NULL
                    RETURNING reviewer_id""", (*self.scope, username)).fetchone()
            if row is None:
                raise ValueError("no active reviewer has that username")
            self._revoke_all(connection, row[0])

    @staticmethod
    def _revoke_all(connection, reviewer_id: int) -> None:
        connection.execute("""UPDATE merchant_reviewer_sessions SET revoked_at = clock_timestamp()
                               WHERE reviewer_id = %s AND revoked_at IS NULL""", (reviewer_id,))

    # ---- signing in and out -----------------------------------------------------------------

    def sign_in(self, body: object) -> tuple[dict, str]:
        if not isinstance(body, dict) or set(body) != {"username", "password"}:
            raise DeskRefused(422, "invalid_body", "give username and password")
        username, password = body["username"], body["password"]
        if not isinstance(username, str) or not isinstance(password, str) or len(username) > 40 \
                or len(password) > MAX_PASSWORD:
            raise DeskRefused(401, "sign_in_failed", "the username or password is wrong")
        username = username.strip().lower()
        with self._connect() as connection, connection.transaction():
            connection.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))",
                               ("reviewer-sign-in|" + "|".join(self.scope) + "|" + username,))
            failures = connection.execute(
                """SELECT count(*) FROM merchant_reviewer_sign_in_attempts
                    WHERE environment = %s AND account_fingerprint = %s AND username = %s AND NOT succeeded
                      AND attempted_at > clock_timestamp() - %s""",
                (*self.scope, username, FAILURE_WINDOW)).fetchone()[0]
            if failures >= FAILURES_ALLOWED:
                raise DeskRefused(429, "too_many_attempts", "too many failed sign-ins. Try again in 15 minutes")
            row = connection.execute(
                """SELECT reviewer_id, display_name, password_hash FROM merchant_reviewers
                    WHERE environment = %s AND account_fingerprint = %s AND username = %s AND disabled_at IS NULL""",
                (*self.scope, username)).fetchone()
            ok = verify_password(password, row[2] if row else _DUMMY) and row is not None
            connection.execute(
                """INSERT INTO merchant_reviewer_sign_in_attempts (environment, account_fingerprint, username,
                       succeeded) VALUES (%s, %s, %s, %s)""", (*self.scope, username, ok))
            if not ok:
                failed = True
            else:
                failed = False
                token = secrets.token_urlsafe(32)
                expires = connection.execute(
                    """INSERT INTO merchant_reviewer_sessions (token_hash, reviewer_id, idle_expires_at,
                           absolute_expires_at)
                       VALUES (%s, %s, clock_timestamp() + %s, clock_timestamp() + %s)
                       RETURNING idle_expires_at, absolute_expires_at""",
                    (_token_hash(token), row[0], IDLE, ABSOLUTE)).fetchone()
        if failed:  # The failed attempt is saved before the refusal.
            raise DeskRefused(401, "sign_in_failed", "the username or password is wrong")
        return ({"reviewer": {"username": username, "display_name": row[1]}, "expires_at": expires[0],
                 "signed_in_until_at_most": expires[1]}, token)

    def reviewer_for(self, token: str | None) -> Reviewer | None:
        """The signed-in reviewer, or None. Each use moves the idle limit on, never past the absolute one."""
        if not token or len(token) > 100:
            return None
        with self._connect() as connection, connection.transaction():
            row = connection.execute(
                """UPDATE merchant_reviewer_sessions s
                      SET last_seen_at = clock_timestamp(),
                          idle_expires_at = LEAST(clock_timestamp() + %s, s.absolute_expires_at)
                     FROM merchant_reviewers r
                    WHERE s.token_hash = %s AND r.reviewer_id = s.reviewer_id
                      AND r.environment = %s AND r.account_fingerprint = %s AND r.disabled_at IS NULL
                      AND s.revoked_at IS NULL AND s.idle_expires_at > clock_timestamp()
                      AND s.absolute_expires_at > clock_timestamp()
                RETURNING r.reviewer_id, r.username, r.display_name""",
                (IDLE, _token_hash(token), *self.scope)).fetchone()
        return Reviewer(*row) if row else None

    def sign_out(self, token: str | None) -> None:
        if not token or len(token) > 100:
            return
        with self._connect() as connection:
            connection.execute("""UPDATE merchant_reviewer_sessions SET revoked_at = clock_timestamp()
                                   WHERE token_hash = %s AND revoked_at IS NULL""", (_token_hash(token),))
