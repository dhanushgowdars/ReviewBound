"""Private visitor sessions around the existing review workflow.

This module owns who may use which run, and how runs begin. Reading cases, deciding, revealing
and completing stay in the shared services; nothing here repeats their rules.
"""

from __future__ import annotations

from collections import OrderedDict, deque
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import logging
from pathlib import Path
import secrets
from threading import BoundedSemaphore, Lock
from time import monotonic
import traceback
from typing import Any
from uuid import UUID, uuid4

import psycopg
from psycopg.conninfo import make_conninfo

from api.config import DemoSettings
from api.db import connect
from api.repositories.replay import ReplayRepository, stable_uuid
from api.services.case_queries import CaseQueryService, PlaybackConflict, ReplayNotFound
from api.services.case_workflow import CaseWorkflow, MutationConflict, MutationNotFound
from api.services.debrief import (
    DebriefNotFound, DebriefNotReady, DebriefService, DebriefUnreconciled,
)
from api.services.investigation import InvestigationService
from api.services.period_completion import (
    CompletionConflict, CompletionNotFound, PeriodCompletionService,
)
from pipeline.demo_fixture import DAY_PAYMENTS
from pipeline.prepare_demo import check_demo_target, prepare_demo_run


logger = logging.getLogger("reviewbound.demo")
ROOT = Path(__file__).resolve().parents[2]
SESSION_LOCK = 7_265_429_933
MAX_TOKENS_PER_SESSION = 10
CASE_LIMIT = 100

PROBLEMS = {
    "demo_unavailable": (503, "The demo is not available right now."),
    "demo_full": (503, "The demo is full right now. Please try again later."),
    "too_many_starts": (429, "Too many demos are starting. Try again in a minute."),
    "start_key_used": (409, "That start request is too old to repeat. Start again with a new key."),
    "session_required": (401, "Start the demo first."),
    "session_expired": (401, "This demo session has ended. Start a new one."),
    "not_found": (404, "Not found."),
    "run_preparing": (409, "This demo is still being prepared."),
    "run_not_finished": (409, "Decide and reveal both cases, then complete the demo."),
    "debrief_not_ready": (409, "Complete the demo first. Its debrief opens after completion."),
    "run_superseded": (409, "A newer demo run already exists."),
    "run_limit_reached": (409, "This session has used all its demo runs."),
    "confirmation_required": (409, "This action needs an explicit confirmation."),
    "conflict": (409, "That is not allowed in the current state. Reload the saved progress."),
    "wrong_origin": (403, "Requests must come from the demo website."),
    "length_required": (411, "The request must state its length."),
    "too_large": (413, "The request is too large."),
}


class DemoError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code
        self.status, self.message = PROBLEMS[code]


@contextmanager
def demo_errors() -> Iterator[None]:
    """Turn shared-service failures into one small, safe set of answers."""
    try:
        yield
    except DemoError:
        raise
    except (ReplayNotFound, MutationNotFound, CompletionNotFound, DebriefNotFound):
        raise DemoError("not_found") from None
    except (PlaybackConflict, MutationConflict, CompletionConflict):
        raise DemoError("conflict") from None
    except Exception as error:
        # TB-4: where it happened, never what it said. The message can hold a token, a key,
        # a reason, an address or an ID, so only the type and the place are logged.
        frames = traceback.extract_tb(error.__traceback__)
        ours = [frame for frame in frames if _inside(frame.filename)]
        where = (ours or frames or [None])[-1]  # The deepest frame in ReviewBound's own code.
        logger.warning("demo request failed: %s at %s line %s in %s", type(error).__name__,
                       _where(where.filename) if where else "unknown",
                       where.lineno if where else 0, where.name if where else "unknown")
        raise DemoError("demo_unavailable") from None


def _inside(filename: str) -> bool:
    path = Path(filename).resolve()
    return path.is_relative_to(ROOT) and "site-packages" not in path.parts


def _where(filename: str) -> str:
    path = Path(filename)
    try:
        return path.resolve().relative_to(ROOT).as_posix()
    except ValueError:
        return path.name


class AddressLimiter:
    """TB-1: starts per address, in memory only. Addresses are never saved or logged.

    The address is the direct connection's. X-Forwarded-For is not trusted: which proxy to
    trust is decided at hosting. Old addresses are dropped, and at most `max_addresses` are kept.
    """

    def __init__(self, *, per_minute: int, per_hour: int, max_addresses: int):
        self.per_minute, self.per_hour, self.max_addresses = per_minute, per_hour, max_addresses
        self._starts: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = Lock()

    def __len__(self) -> int:
        return len(self._starts)

    def _prune(self, now: float) -> None:
        for address in list(self._starts):
            times = self._starts[address]
            while times and times[0] <= now - 3_600:
                times.popleft()
            if not times:
                del self._starts[address]
        while len(self._starts) > self.max_addresses:
            self._starts.popitem(last=False)  # The address seen longest ago goes first.

    def check(self, address: str | None) -> None:
        if not address:
            return
        with self._lock:
            now = monotonic()
            self._prune(now)
            times = self._starts.get(address, ())
            if len(times) >= self.per_hour or sum(t > now - 60 for t in times) >= self.per_minute:
                raise DemoError("too_many_starts")

    def record(self, address: str | None) -> None:
        if not address:
            return
        with self._lock:
            self._starts.setdefault(address, deque()).append(monotonic())
            self._starts.move_to_end(address)
            self._prune(monotonic())


@dataclass(frozen=True)
class Visitor:
    session_id: UUID
    expires_at: datetime


def _hash(value: str) -> str:
    return sha256(value.encode()).hexdigest()


# TB-1: when a session ends, worked out when read, because session rows cannot be changed.
# A session with no saved decision ends after `unused_session_seconds`; one with a decision keeps
# its full time. Takes the unused limit as its one parameter, and the session as `s`.
SESSION_ENDS = """CASE WHEN EXISTS (
        SELECT 1 FROM demo_runs d JOIN analyst_decisions a ON a.replay_id = d.replay_id
         WHERE d.session_id = s.session_id)
    THEN s.expires_at
    ELSE LEAST(s.expires_at, s.created_at + make_interval(secs => %s)) END"""


class DemoSessionService:
    def __init__(self, settings: DemoSettings):
        self.settings = settings
        self.cases = CaseQueryService(settings.url)
        self.workflow = CaseWorkflow(settings.url)
        self.investigations = InvestigationService(self.cases)
        self.completion = PeriodCompletionService(settings.url)
        self.debriefs = DebriefService(settings.url)
        self._checked = False
        # Each preparation holds a few connections, so only a few may run together.
        self._preparing = BoundedSemaphore(settings.max_parallel_starts)
        self.addresses = AddressLimiter(
            per_minute=settings.max_starts_per_address_per_minute,
            per_hour=settings.max_starts_per_address_per_hour,
            max_addresses=settings.max_tracked_addresses)
        # TB-2: a preparation's connections end any statement or lock wait that runs too long.
        limit_ms = settings.preparation_seconds * 1000
        self._limited_url = make_conninfo(
            settings.url, options=f"-c statement_timeout={limit_ms} -c lock_timeout={limit_ms} "
                                  f"-c idle_in_transaction_session_timeout={limit_ms}")

    def _connect(self):
        if not self._checked:
            check_demo_target(self.settings.url, self.settings.expected_database)
            with connect(self.settings.url) as connection:
                if connection.execute("SELECT to_regclass('public.demo_runs')").fetchone()[0] is None:
                    raise DemoError("demo_unavailable")
            self._checked = True
        return connect(self.settings.url)

    # Who is asking

    def _find(self, connection, token: str | None):
        if not token:
            return None
        return connection.execute(
            f"""SELECT session_id, ends, ends <= clock_timestamp() FROM (
                    SELECT s.session_id, {SESSION_ENDS} AS ends
                      FROM demo_session_tokens t JOIN demo_sessions s USING (session_id)
                     WHERE t.token_hash=%s) found""",
            (self.settings.unused_session_seconds, _hash(token)),
        ).fetchone()

    def visitor(self, token: str | None) -> Visitor:
        with self._connect() as connection:
            found = self._find(connection, token)
        if found is None:
            raise DemoError("session_required")
        if found[2]:
            raise DemoError("session_expired")
        return Visitor(found[0], found[1])

    def require_run(self, visitor: Visitor, replay_id: UUID, *, ready: bool = True) -> None:
        """Another visitor's run, the base run and an unknown ID all get the same answer."""
        with self._connect() as connection:
            row = connection.execute(
                "SELECT ready_at FROM demo_runs WHERE session_id=%s AND replay_id=%s",
                (visitor.session_id, replay_id),
            ).fetchone()
        if row is None:
            raise DemoError("not_found")
        if ready and row[0] is None:
            raise DemoError("run_preparing")

    # Starting

    def start(self, token: str | None, start_key: str,
              address: str | None = None) -> tuple[Visitor, str | None]:
        """Resume the visitor's session or make one. Returns a token only when one is issued."""
        issued = None
        with self._connect() as connection:
            found = self._find(connection, token)
            if found is None or found[2]:
                connection.execute("SELECT pg_advisory_xact_lock(%s)", (SESSION_LOCK,))
                found, issued = self._open_session(connection, _hash(start_key), address)
        visitor = Visitor(found[0], found[1])
        self._prepare_current(visitor)
        return visitor, issued

    def _open_session(self, connection, key_hash: str, address: str | None = None):
        existing = connection.execute(
            f"""SELECT session_id, {SESSION_ENDS},
                      created_at + make_interval(secs => %s) <= clock_timestamp()
                      OR {SESSION_ENDS} <= clock_timestamp(),
                      (SELECT count(*) FROM demo_session_tokens t WHERE t.session_id=s.session_id)
                 FROM demo_sessions s WHERE start_key_hash=%s""",
            (self.settings.unused_session_seconds, self.settings.start_key_seconds,
             self.settings.unused_session_seconds, key_hash),
        ).fetchone()
        if existing:
            if existing[2]:
                raise DemoError("start_key_used")
            if existing[3] >= MAX_TOKENS_PER_SESSION:
                raise DemoError("too_many_starts")
            session = existing[:2]
        else:
            if connection.execute(
                f"SELECT count(*) FROM demo_sessions s WHERE {SESSION_ENDS} > clock_timestamp()",
                (self.settings.unused_session_seconds,),
            ).fetchone()[0] >= self.settings.max_active_sessions:
                raise DemoError("demo_full")
            self.addresses.check(address)  # SESSION_LOCK is held, so starts cannot pass it together.
            session = connection.execute(
                """INSERT INTO demo_sessions (session_id, start_key_hash, expires_at)
                   VALUES (%s, %s, clock_timestamp() + make_interval(secs => %s))
                   RETURNING session_id,
                             LEAST(expires_at, created_at + make_interval(secs => %s))""",
                (uuid4(), key_hash, self.settings.session_seconds, self.settings.unused_session_seconds),
            ).fetchone()
            self._reserve_run(connection, session[0], 1)
            self.addresses.record(address)
        token = secrets.token_urlsafe(32)
        connection.execute(
            "INSERT INTO demo_session_tokens (token_hash, session_id) VALUES (%s, %s)",
            (_hash(token), session[0]))
        return session, token

    def _reserve_run(self, connection, session_id: UUID, number: int) -> None:
        """Call with SESSION_LOCK held, so simultaneous starts cannot pass a limit together."""
        stored, recent = connection.execute(
            """SELECT count(*), count(*) FILTER (
                          WHERE created_at > clock_timestamp() - interval '1 minute')
                 FROM demo_runs"""
        ).fetchone()
        if stored >= self.settings.max_stored_runs:
            raise DemoError("demo_full")
        if recent >= self.settings.max_starts_per_minute:
            raise DemoError("too_many_starts")
        key = f"demo-{session_id}-{number}"
        connection.execute(
            """INSERT INTO demo_runs (session_id, run_number, replay_id, replay_key)
               VALUES (%s, %s, %s, %s)""",
            (session_id, number, stable_uuid("replay", key), key))

    def start_again(self, visitor: Visitor, after: UUID, confirmed: bool,
                    address: str | None = None) -> None:
        """Add a run after a finished one. Repeating the request returns the same new run."""
        if not confirmed:
            raise DemoError("confirmation_required")
        with self._connect() as connection:
            connection.execute("SELECT pg_advisory_xact_lock(%s)", (SESSION_LOCK,))
            runs = connection.execute(
                """SELECT d.replay_id, r.replay_state='completed'
                     FROM demo_runs d LEFT JOIN replay_runs r USING (replay_id)
                    WHERE d.session_id=%s ORDER BY d.run_number""", (visitor.session_id,)
            ).fetchall()
            ids = [run[0] for run in runs]
            if after not in ids:
                raise DemoError("not_found")
            newer = len(ids) - 1 - ids.index(after)
            if newer > 1:
                raise DemoError("run_superseded")
            if newer == 0:
                if not runs[-1][1]:
                    raise DemoError("run_not_finished")
                if len(runs) >= self.settings.max_runs_per_session:
                    raise DemoError("run_limit_reached")
                self.addresses.check(address)
                self._reserve_run(connection, visitor.session_id, len(runs) + 1)
                self.addresses.record(address)
        self._prepare_current(visitor)

    def _prepare_current(self, visitor: Visitor) -> None:
        """Finish the newest run if needed. Every step can be repeated after a stop."""
        query = """SELECT run_number, replay_id, replay_key, ready_at FROM demo_runs
                    WHERE session_id=%s ORDER BY run_number DESC LIMIT 1"""
        with self._connect() as connection:
            if connection.execute(query, (visitor.session_id,)).fetchone()[3]:
                return
        with self._connect() as connection:
            # TB-2: the visitor's row lock first, without waiting. If another request of this
            # visitor holds it, that request is preparing the run: this one answers at once and
            # the view says `preparing`. Only the holder then takes a preparation slot.
            try:
                number, replay_id, key, ready = connection.execute(
                    query + " FOR UPDATE NOWAIT", (visitor.session_id,)).fetchone()
            except psycopg.errors.LockNotAvailable:
                connection.rollback()
                return
            if ready:
                return
            if not self._preparing.acquire(timeout=self.settings.preparation_slot_wait_seconds):
                raise DemoError("too_many_starts")
            try:
                prepare_demo_run(
                    self._limited_url, key, expected_database=self.settings.expected_database)
                self._release_day(replay_id)
            finally:
                self._preparing.release()
            connection.execute(
                """UPDATE demo_runs SET ready_at=clock_timestamp()
                    WHERE session_id=%s AND run_number=%s""", (visitor.session_id, number))

    def _release_day(self, replay_id: UUID) -> None:
        """Play the day to its end, one payment at a time as the database requires."""
        with connect(self._limited_url) as connection, connection.cursor() as cursor:
            position = cursor.execute(
                "SELECT playback_cursor FROM replay_runs WHERE replay_id=%s FOR UPDATE",
                (replay_id,),
            ).fetchone()[0]
            cursor.executemany(
                "UPDATE replay_runs SET playback_cursor=%s WHERE replay_id=%s",
                [(step, replay_id) for step in range(position + 1, DAY_PAYMENTS + 1)])

    # What the visitor may see

    def session(self, token: str | None) -> dict[str, Any]:
        with self._connect() as connection:
            found = self._find(connection, token)
        if found is None:
            return {"status": "not_started"}
        if found[2]:
            return {"status": "expired", "expires_at": found[1]}
        return self.view(Visitor(found[0], found[1]))

    def view(self, visitor: Visitor) -> dict[str, Any]:
        with self._connect() as connection:
            runs = connection.execute(
                """SELECT replay_id, run_number, created_at FROM demo_runs
                    WHERE session_id=%s ORDER BY run_number DESC""", (visitor.session_id,)
            ).fetchall()
        current = self.run(visitor, runs[0][0])
        return {
            "status": "active", "expires_at": visitor.expires_at, "current_run": current,
            "can_start_again": current["state"] == "completed"
            and len(runs) < self.settings.max_runs_per_session,
            "earlier_runs": [
                {"replay_id": row[0], "run_number": row[1], "created_at": row[2]}
                for row in runs[1:]],
        }

    def run(self, visitor: Visitor, replay_id: UUID) -> dict[str, Any]:
        with self._connect() as connection:
            row = connection.execute(
                """SELECT run_number, ready_at IS NOT NULL FROM demo_runs
                    WHERE session_id=%s AND replay_id=%s""", (visitor.session_id, replay_id)
            ).fetchone()
            audit = ReplayRepository().get_completion_audit(connection, replay_id)
        if row is None:
            raise DemoError("not_found")
        number, ready = row
        cases = []
        if ready:
            for case in self.cases.list_cases(replay_id, CASE_LIMIT, 0).items:
                saved = self.workflow.workflow_state(replay_id, case["recommendation_id"])
                cases.append({
                    "recommendation_id": case["recommendation_id"],
                    "daily_rank": case["daily_rank"],
                    "decision": saved["decision"], "reveal": saved["reveal"]})
        summary = self.cases.run_summary(replay_id) if ready else {"completed_at": None}
        decided = sum(case["decision"] is not None for case in cases)
        revealed = sum(case["reveal"] is not None for case in cases)
        completion = None
        if summary["completed_at"] and audit:
            completion = {"completed_at": summary["completed_at"],
                          "audit_event_id": audit[0], "audit_recorded_at": audit[1]}
        state = (
            "preparing" if not ready else "completed" if completion
            else "ready_to_complete" if cases and revealed == len(cases) else "in_review")
        return {
            "replay_id": replay_id, "run_number": number, "state": state,
            "payments": DAY_PAYMENTS, "released_cases": len(cases),
            "decisions_recorded": decided, "outcomes_revealed": revealed,
            "cases": cases, "completion": completion,
        }

    def complete(self, visitor: Visitor, replay_id: UUID, confirmed: bool) -> dict[str, Any]:
        if not confirmed:
            raise DemoError("confirmation_required")
        try:
            self.completion.complete(replay_id, True)
        except CompletionConflict:
            raise DemoError("run_not_finished") from None
        return self.run(visitor, replay_id)

    def debrief(self, replay_id: UUID) -> dict[str, Any]:
        """The caller has checked that the run is the visitor's. Refused until it is completed,
        and refused as unavailable when its saved rows do not reconcile."""
        try:
            return self.debriefs.debrief(replay_id)
        except DebriefNotReady:
            raise DemoError("debrief_not_ready") from None
        except DebriefUnreconciled:
            # Finding 5 of 28 December 2026: a partial or duplicated read is never served.
            logger.warning("demo debrief refused: its saved rows do not reconcile")
            raise DemoError("demo_unavailable") from None
