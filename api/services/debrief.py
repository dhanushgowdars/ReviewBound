"""The debrief of a completed run, for both sources (step 4 of D-028; T4 and FA-29).

Reads only, in one repeatable-read snapshot. The run's state is read first: before completion
the answer is refused and no outcome is read. After it, the payments read are reconciled with
what the run records (its declared counts and each saved row counted on its own); a partial or
duplicated read is refused, never served as complete. The caller has already checked who may
read the run: the historical lab routes are the owner's own lab behind `historical_only`; a demo
run is checked against the visitor's session first.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from uuid import UUID

from api.db import connect
from api.evidence_source import context_of, is_synthetic, release_of, score_of
from api.repositories.replay import ReplayRepository
from api.services.case_queries import PERMITTED_FACT_FIELDS
from core import debrief as core


class DebriefNotFound(Exception):
    pass


class DebriefNotReady(Exception):
    """The run is not completed, so nothing of its debrief may be shown."""


class DebriefUnreconciled(Exception):
    """The rows read do not reconcile with what the run records, so nothing is served."""


PAYMENTS_SQL = """
    SELECT rt.transaction_id, rt.transaction_dt, sr.risk_score, ro.historical_outcome,
           cr.daily_rank, ad.action
      FROM replay_transactions rt
      JOIN score_records sr
        ON sr.replay_id = rt.replay_id AND sr.transaction_id = rt.transaction_id
      JOIN restricted_transaction_outcomes ro
        ON ro.replay_id = rt.replay_id AND ro.transaction_id = rt.transaction_id
      LEFT JOIN case_recommendations cr
        ON cr.replay_id = rt.replay_id AND cr.transaction_id = rt.transaction_id
      LEFT JOIN analyst_decisions ad
        ON ad.replay_id = cr.replay_id AND ad.recommendation_id = cr.recommendation_id
     WHERE rt.replay_id = %s AND rt.relative_day BETWEEN %s AND %s
     ORDER BY rt.event_ordinal
"""

EXAMPLES_SQL = """
    SELECT rt.transaction_id, rt.event_ordinal, rt.transaction_dt, rt.relative_day,
           rt.permitted_facts, rt.missing_fields, sr.risk_score, cr.recommendation_id,
           cr.daily_rank, ad.action
      FROM replay_transactions rt
      JOIN score_records sr
        ON sr.replay_id = rt.replay_id AND sr.transaction_id = rt.transaction_id
      LEFT JOIN case_recommendations cr
        ON cr.replay_id = rt.replay_id AND cr.transaction_id = rt.transaction_id
      LEFT JOIN analyst_decisions ad
        ON ad.replay_id = cr.replay_id AND ad.recommendation_id = cr.recommendation_id
     WHERE rt.replay_id = %s AND rt.transaction_id = ANY(%s)
"""

SAVED_COUNTS_SQL = """
    SELECT r.expected_day_count, r.expected_event_count, r.expected_scored_row_count,
           (SELECT count(*) FROM replay_transactions WHERE replay_id = r.replay_id),
           (SELECT count(*) FROM score_records WHERE replay_id = r.replay_id),
           (SELECT count(*) FROM restricted_transaction_outcomes WHERE replay_id = r.replay_id),
           (SELECT count(*) FROM case_recommendations WHERE replay_id = r.replay_id),
           (SELECT count(*) FROM analyst_decisions WHERE replay_id = r.replay_id),
           (SELECT count(*) FROM policy_versions WHERE replay_id = r.replay_id),
           (SELECT min(capacity_share)::text FROM policy_versions WHERE replay_id = r.replay_id)
      FROM replay_runs r
     WHERE r.replay_id = %s
"""

PROVENANCE_SQL = """
    SELECT sr.source_hash, sr.feature_version, sr.feature_hash, sr.preprocessor_version,
           sr.preprocessor_hash, sr.model_version, sr.model_hash, pv.policy_name, pv.policy_hash
      FROM score_records sr JOIN policy_versions pv ON pv.replay_id = sr.replay_id
     WHERE sr.replay_id = %s
     ORDER BY sr.transaction_id LIMIT 1
"""

PROVENANCE_FIELDS = ("source_hash", "feature_version", "feature_hash", "preprocessor_version",
                     "preprocessor_hash", "model_version", "model_hash", "policy_version",
                     "policy_hash")


class DebriefService:
    def __init__(self, dsn: str | None = None, *,
                 query_observer: Callable[[str], None] | None = None):
        self.dsn = dsn
        self.query_observer = query_observer
        self.repository = ReplayRepository(query_observer)

    def _execute(self, connection, sql: str, parameters=()):
        if self.query_observer:
            self.query_observer(sql)
        return connection.execute(sql, parameters)

    def debrief(self, replay_id: UUID) -> dict[str, Any]:
        with connect(self.dsn) as connection:
            connection.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
            state = self.repository.read_release_state(connection, replay_id)
            if state is None:
                raise DebriefNotFound
            _, replay_state, start_day, end_day, completed_at, kind = state
            if replay_state != "completed" or completed_at is None:
                raise DebriefNotReady
            payments = [core.Payment(*row) for row in self._execute(
                connection, PAYMENTS_SQL, (replay_id, start_day, end_day)).fetchall()]
            saved = self._execute(connection, SAVED_COUNTS_SQL, (replay_id,)).fetchone()
            try:
                core.reconcile(payments, core.SavedCounts(*saved))
            except core.DebriefMismatch:
                raise DebriefUnreconciled from None
            comparison = core.compare_budgets(payments)
            wanted = core.example_ids(payments, comparison.day_rank)
            ids = [identifier for group in wanted.values() for identifier in group]
            details = {row[0]: row for row in self._execute(
                connection, EXAMPLES_SQL, (replay_id, ids)).fetchall()}
            provenance = self._execute(connection, PROVENANCE_SQL, (replay_id,)).fetchone()
            revealed = self.repository.review_progress(connection, replay_id)[2]
        synthetic = is_synthetic(kind)
        saved_queue = {p.transaction_id for p in payments if p.daily_rank is not None}
        active = set(comparison.chosen[core.ACTIVE_BUDGET])
        provenance = dict(zip(PROVENANCE_FIELDS, provenance))
        answer = {
            **context_of(kind), **release_of(kind), **score_of(kind),
            "replay_id": replay_id, "declared_start_day": start_day, "declared_end_day": end_day,
            "completed_at": completed_at, "active_budget": core.ACTIVE_BUDGET,
            "totals": {**core.queue_totals(payments), "revealed": revealed},
            "decisions": core.decision_counts(payments),
            "budgets": [vars(item) for item in comparison.budgets],
            "example_limit": core.EXAMPLE_LIMIT,
            "examples": {group: [self._example(details[i], comparison.day_rank[i]) for i in chosen]
                         for group, chosen in wanted.items()},
            "reconciliation": {"saved_queue": len(saved_queue),
                               "recomputed_active_queue": len(active),
                               "same_cases": saved_queue == active},
            "wording": core.wording(synthetic, provenance["model_version"]),
            "provenance": provenance,
        }
        if synthetic:
            answer["outcome_basis"] = "invented_for_demo"
        return answer

    @staticmethod
    def _example(row, day_rank: tuple[int, int, int]) -> dict[str, Any]:
        return {
            "transaction_id": row[0], "event_ordinal": row[1], "transaction_dt": row[2],
            "relative_day": row[3],
            "permitted_facts": {name: row[4].get(name) for name in PERMITTED_FACT_FIELDS},
            "missing_fields": row[5], "risk_score": row[6], "recommendation_id": row[7],
            "daily_rank": row[8], "decision_action": row[9],
            "day_rank": day_rank[0], "day_payments": day_rank[2],
        }
