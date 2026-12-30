"""Stage 5 review desk storage: value cutoffs, case locks, overrides and decisions, in one merchant scope.

Opening, renewing and deciding a case take the same per-order lock as order registration, so a new
order version cannot land between reading the facts and saving a lock or decision on them.
"""

from __future__ import annotations

from uuid import UUID, uuid4

from api.config import DatabaseSettings
from api.db import connect, merchant_connect
from api.repositories.test_mode import TestModeRepository
from core.review_queue import LOCK_LONGEST_MINUTES, LOCK_MINUTES


class ReviewDeskRepository:
    def __init__(self, dsn: str | None = None, *, environment: str, account_fingerprint: str):
        if environment != "test":
            raise ValueError("the review desk uses Test Mode integration data only")
        self.dsn = dsn
        self.scope = (environment, account_fingerprint)

    def connect(self):
        return merchant_connect(self.dsn or DatabaseSettings.from_environment().url)

    def lock_order(self, connection, order_id: str) -> None:
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (
            TestModeRepository._advisory_key((*self.scope, "order", order_id)),))

    # ---- what the queue is built from --------------------------------------------------------

    def snapshot(self, connection) -> dict:
        now = connection.execute("SELECT clock_timestamp()").fetchone()[0]
        orders = connection.execute(
            """SELECT o.order_id, o.current_version, o.registered_at, v.payload
                 FROM merchant_orders o
                 JOIN merchant_order_versions v
                   ON (v.environment, v.account_fingerprint, v.order_id, v.version)
                    = (o.environment, o.account_fingerprint, o.order_id, o.current_version)
                WHERE (o.environment, o.account_fingerprint) = (%s, %s)
                ORDER BY o.order_id""", self.scope).fetchall()
        payments = connection.execute(
            """SELECT order_id, payment_id, status, amount, currency, coalesce(source_time, updated_at)
                 FROM test_mode_entity_states
                WHERE (environment, account_fingerprint) = (%s, %s) AND order_id IS NOT NULL""",
            self.scope).fetchall()
        cutoffs = connection.execute(
            """SELECT currency, medium_from, high_from FROM merchant_value_cutoffs
                WHERE (environment, account_fingerprint) = (%s, %s)""", self.scope).fetchall()
        reviews = connection.execute(
            """SELECT extract(epoch FROM decided_at - opened_at)::float8 / 60
                 FROM merchant_review_decisions
                WHERE (environment, account_fingerprint) = (%s, %s)""", self.scope).fetchall()
        locks = connection.execute(
            """SELECT order_id, reviewer, expires_at FROM merchant_case_locks
                WHERE (environment, account_fingerprint) = (%s, %s) AND expires_at > %s""",
            (*self.scope, now)).fetchall()
        extra = connection.execute(
            """SELECT count(*) FROM merchant_review_overrides
                WHERE (environment, account_fingerprint) = (%s, %s)
                  AND recorded_at > %s - interval '24 hours'""", (*self.scope, now)).fetchone()[0]
        return {"now": now, "orders": orders, "payments": payments,
                "cutoffs": {row[0].strip(): (int(row[1]), int(row[2])) for row in cutoffs},
                "review_minutes": [row[0] for row in reviews],
                "locks": {row[0]: (row[1], row[2]) for row in locks}, "extra_reviews_24h": extra}

    # ---- settings -----------------------------------------------------------------------------

    def set_cutoffs(self, currency: str, medium_from: int, high_from: int) -> None:
        with self.connect() as connection, connection.transaction():
            connection.execute(
                """INSERT INTO merchant_value_cutoffs
                       (environment, account_fingerprint, currency, medium_from, high_from)
                   VALUES (%s, %s, %s, %s, %s)
                   ON CONFLICT (environment, account_fingerprint, currency)
                   DO UPDATE SET medium_from = EXCLUDED.medium_from, high_from = EXCLUDED.high_from,
                                 updated_at = clock_timestamp()""",
                (*self.scope, currency, medium_from, high_from))

    # ---- locks --------------------------------------------------------------------------------

    def current_lock(self, connection, order_id: str):
        return connection.execute(
            """SELECT lock_token, reviewer, order_version, payment_id, payment_status, opened_at,
                      expires_at, longest_until, expires_at > clock_timestamp()
                 FROM merchant_case_locks
                WHERE (environment, account_fingerprint, order_id) = (%s, %s, %s)
                FOR UPDATE""", (*self.scope, order_id)).fetchone()

    def drop_lock(self, connection, order_id: str) -> None:
        connection.execute(
            """DELETE FROM merchant_case_locks
                WHERE (environment, account_fingerprint, order_id) = (%s, %s, %s)""",
            (*self.scope, order_id))

    def add_lock(self, connection, order_id: str, reviewer: str, version: int, payment_id: str | None,
                 payment_status: str | None):
        return connection.execute(
            """INSERT INTO merchant_case_locks
                   (environment, account_fingerprint, order_id, lock_token, reviewer, order_version,
                    payment_id, payment_status, opened_at, expires_at, longest_until)
               SELECT %s, %s, %s, %s, %s, %s, %s, %s, t, t + make_interval(mins => %s),
                      t + make_interval(mins => %s)
                 FROM clock_timestamp() AS t
               RETURNING lock_token, opened_at, expires_at, longest_until""",
            (*self.scope, order_id, uuid4(), reviewer, version, payment_id, payment_status,
             LOCK_MINUTES, LOCK_LONGEST_MINUTES)).fetchone()

    def renew_lock(self, connection, order_id: str):
        return connection.execute(
            """UPDATE merchant_case_locks
                  SET expires_at = least(clock_timestamp() + make_interval(mins => %s), longest_until)
                WHERE (environment, account_fingerprint, order_id) = (%s, %s, %s)
               RETURNING expires_at, longest_until""",
            (LOCK_MINUTES, *self.scope, order_id)).fetchone()

    def add_override(self, connection, order_id: str, version: int, reviewer: str, reason: str,
                     minutes: float) -> None:
        connection.execute(
            """INSERT INTO merchant_review_overrides
                   (environment, account_fingerprint, order_id, order_version, reviewer, reason,
                    minutes_available)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (*self.scope, order_id, version, reviewer, reason, minutes))

    def add_decision(self, connection, *, order_id: str, version: int, payment_id: str | None,
                     payment_status: str, fulfilment_state: str | None, action: str, reason: str,
                     reviewer: str, lock_token: UUID, band: str, rules_version: str,
                     critical_problems: list[str], opened_at):
        return connection.execute(
            """INSERT INTO merchant_review_decisions
                   (environment, account_fingerprint, order_id, order_version, payment_id, payment_status,
                    fulfilment_state, action, reason, reviewer, lock_token, band, rules_version,
                    critical_problems, opened_at)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
               RETURNING decision_id, decided_at""",
            (*self.scope, order_id, version, payment_id, payment_status, fulfilment_state, action, reason,
             reviewer, lock_token, band, rules_version, critical_problems, opened_at)).fetchone()

    # ---- case file and outcomes --------------------------------------------------------------

    def outcomes(self, connection) -> dict[str, str]:
        """The current outcome of every payment in scope that has one. Others are unknown."""
        rows = connection.execute(
            """SELECT DISTINCT ON (payment_id) payment_id, outcome FROM merchant_payment_outcomes
                WHERE (environment, account_fingerprint) = (%s, %s)
                ORDER BY payment_id, outcome_id DESC""", self.scope).fetchall()
        return dict(rows)

    def decisions(self, connection, order_id: str) -> list:
        return connection.execute(
            """SELECT decision_id, order_version, action, reason, reviewer, band, decided_at
                 FROM merchant_review_decisions
                WHERE (environment, account_fingerprint, order_id) = (%s, %s, %s)
                ORDER BY decision_id""", (*self.scope, order_id)).fetchall()

    def last_decisions(self, connection) -> dict[str, str]:
        rows = connection.execute(
            """SELECT DISTINCT ON (order_id) order_id, action FROM merchant_review_decisions
                WHERE (environment, account_fingerprint) = (%s, %s)
                ORDER BY order_id, decision_id DESC""", self.scope).fetchall()
        return dict(rows)

    def lock_payment(self, connection, payment_id: str):
        connection.execute("SELECT pg_advisory_xact_lock(%s)", (
            TestModeRepository._advisory_key((*self.scope, "outcome", payment_id)),))
        return connection.execute(
            """SELECT coalesce(source_time, updated_at), extract(epoch FROM clock_timestamp()
                      - coalesce(source_time, updated_at))::float8 / 86400
                 FROM test_mode_entity_states
                WHERE (environment, account_fingerprint, payment_id) = (%s, %s, %s)""",
            (*self.scope, payment_id)).fetchone()

    def current_outcome(self, connection, payment_id: str) -> str:
        row = connection.execute(
            """SELECT outcome FROM merchant_payment_outcomes
                WHERE (environment, account_fingerprint, payment_id) = (%s, %s, %s)
                ORDER BY outcome_id DESC LIMIT 1""", (*self.scope, payment_id)).fetchone()
        return row[0] if row else "unknown"

    def add_outcome(self, connection, payment_id: str, outcome: str, previous: str, source: str,
                    reason_code: str | None, recorded_by: str):
        return connection.execute(
            """INSERT INTO merchant_payment_outcomes
                   (environment, account_fingerprint, payment_id, outcome, previous_outcome, source,
                    reason_code, recorded_by)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
               RETURNING outcome_id, recorded_at""",
            (*self.scope, payment_id, outcome, previous, source, reason_code, recorded_by)).fetchone()

    def outcome_history(self, connection, payment_ids: list[str]) -> list:
        """Every outcome record of these payments, oldest first. Nothing is ever replaced."""
        return connection.execute(
            """SELECT payment_id, previous_outcome, outcome, source, reason_code, recorded_at
                 FROM merchant_payment_outcomes
                WHERE (environment, account_fingerprint) = (%s, %s) AND payment_id = ANY(%s)
                ORDER BY outcome_id""", (*self.scope, payment_ids)).fetchall()
