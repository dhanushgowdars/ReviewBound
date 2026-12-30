"""Label-isolated replay queries and transactional cursor advancement."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any
from uuid import UUID

from api.db import connect
from api.evidence_source import context_of, score_of, source_of
from core.investigation import KNOWN_EXPLANATION_VERSIONS


PERMITTED_FACT_FIELDS = (
    "TransactionAmt", "ProductCD", "card1", "card2", "card3", "card4",
    "card5", "card6", "addr1", "addr2", "P_emaildomain", "R_emaildomain",
)


class ReplayNotFound(Exception):
    pass


class PlaybackConflict(Exception):
    pass


@dataclass(frozen=True)
class Page:
    replay_id: UUID
    playback_cursor: int
    total: int
    limit: int
    offset: int
    items: list[dict[str, Any]]
    evidence_source: str = "historical"


class CaseQueryService:
    def __init__(
        self,
        dsn: str | None = None,
        *,
        query_observer: Callable[[str], None] | None = None,
        advancement_hook: Callable[[str], None] | None = None,
    ):
        self.dsn = dsn
        self.query_observer = query_observer
        self.advancement_hook = advancement_hook

    def _execute(self, connection, sql: str, parameters=()):
        if self.query_observer:
            self.query_observer(sql)
        return connection.execute(sql, parameters)

    @staticmethod
    def _replay(row) -> dict[str, Any]:
        return {
            "replay_id": row[0], "replay_key": row[1], "replay_kind": row[2],
            "declared_start_day": row[3], "declared_end_day": row[4],
            "expected_day_count": row[5], "expected_event_count": row[6],
            "expected_scored_row_count": row[7], "intake_sealed": row[8],
            "playback_cursor": row[9], "replay_state": row[10],
            **context_of(row[2]),
        }

    def get_replay(self, replay_id: UUID, *, require_sealed: bool = True) -> dict[str, Any]:
        with connect(self.dsn) as connection:
            row = self._execute(connection, """
                SELECT replay_id, replay_key, replay_kind, declared_start_day,
                       declared_end_day, expected_day_count, expected_event_count,
                       expected_scored_row_count, intake_sealed, playback_cursor,
                       replay_state
                  FROM replay_runs
                 WHERE replay_id = %s
            """, (replay_id,)).fetchone()
        if row is None:
            raise ReplayNotFound
        replay = self._replay(row)
        if require_sealed and not replay["intake_sealed"]:
            raise PlaybackConflict
        return replay

    def run_summary(self, replay_id: UUID) -> dict[str, Any]:
        """One read-only snapshot of operational counts; no outcome labels are read."""
        with connect(self.dsn) as connection:
            connection.execute("SET TRANSACTION READ ONLY")
            row = self._execute(connection, """
                SELECT rr.replay_id, rr.replay_state, rr.playback_cursor,
                       rr.expected_event_count, rr.completed_at,
                       (SELECT count(*)
                          FROM case_recommendations cr
                          JOIN replay_transactions rt
                            ON rt.replay_id = cr.replay_id
                           AND rt.transaction_id = cr.transaction_id
                         WHERE cr.replay_id = rr.replay_id
                           AND (SELECT max(day_events.event_ordinal)
                                  FROM replay_transactions day_events
                                 WHERE day_events.replay_id = cr.replay_id
                                   AND day_events.relative_day = rt.relative_day)
                               <= rr.playback_cursor),
                       (SELECT count(*) FROM analyst_decisions ad
                         WHERE ad.replay_id = rr.replay_id),
                       (SELECT count(*) FROM outcome_reveals rev
                         WHERE rev.replay_id = rr.replay_id),
                       rr.replay_kind
                  FROM replay_runs rr
                 WHERE rr.replay_id = %s AND rr.intake_sealed
            """, (replay_id,)).fetchone()
        if row is None:
            raise ReplayNotFound
        return {
            "replay_id": row[0], "replay_state": row[1],
            "playback_cursor": row[2], "expected_event_count": row[3],
            "completed_at": row[4], "released_cases": row[5],
            "decisions_recorded": row[6], "outcomes_revealed": row[7],
            **source_of(row[8]),
        }

    @staticmethod
    def _facts(value: dict[str, Any]) -> dict[str, Any]:
        return {name: value.get(name) for name in PERMITTED_FACT_FIELDS}

    @classmethod
    def _event(cls, row) -> dict[str, Any]:
        return {
            "replay_id": row[0], "transaction_id": row[1], "event_ordinal": row[2],
            "transaction_dt": row[3], "relative_day": row[4],
            "permitted_facts": cls._facts(row[5]), "missing_fields": row[6],
            "risk_score": row[7],
            "provenance": {
                "source_hash": row[8], "feature_version": row[9], "feature_hash": row[10],
                "preprocessor_version": row[11], "preprocessor_hash": row[12],
                "model_version": row[13], "model_hash": row[14],
                "policy_version": row[15], "policy_hash": row[16],
            },
        }

    @classmethod
    def _case(cls, row) -> dict[str, Any]:
        event = cls._event((
            row[0], row[2], row[3], row[4], row[5], row[6], row[7], row[8],
            row[13], row[14], row[15], row[16], row[17], row[18], row[19], row[20], row[21],
        ))
        return {
            **event, "recommendation_id": row[1], "daily_rank": row[9],
            "daily_capacity": row[10], "selection_reason": row[11],
            "explanation_version": row[12],
            "attached_explanation_version": row[22],
            "decision_saved": row[31], "outcome_revealed": row[32],
            "explanation": None if row[22] is None else {
                "explanation_version": row[22], "base_value": row[23],
                "raw_margin": row[24], "reconciliation_error": row[25],
                "groups": row[26], "top_positive": row[27],
                "top_negative": row[28], "interpretation": row[29],
                "content_digest": row[30],
            },
        }

    @staticmethod
    def _case_source(replay: dict[str, Any]) -> dict[str, str]:
        return {**context_of(replay["replay_kind"]), **score_of(replay["replay_kind"])}

    def list_events(self, replay_id: UUID, limit: int, offset: int) -> Page:
        replay = self.get_replay(replay_id)
        with connect(self.dsn) as connection:
            total = self._execute(connection, """
                SELECT count(*) FROM replay_transactions WHERE replay_id = %s
            """, (replay_id,)).fetchone()[0]
            rows = self._execute(connection, """
                SELECT rt.replay_id, rt.transaction_id, rt.event_ordinal,
                       rt.transaction_dt, rt.relative_day, rt.permitted_facts,
                       rt.missing_fields, sr.risk_score, sr.source_hash,
                       sr.feature_version, sr.feature_hash, sr.preprocessor_version,
                       sr.preprocessor_hash, sr.model_version, sr.model_hash,
                       pv.policy_name, pv.policy_hash
                  FROM replay_transactions rt
                  JOIN score_records sr
                    ON sr.replay_id = rt.replay_id
                   AND sr.transaction_id = rt.transaction_id
                  JOIN policy_versions pv ON pv.replay_id = rt.replay_id
                 WHERE rt.replay_id = %s
                 ORDER BY rt.event_ordinal
                 LIMIT %s OFFSET %s
            """, (replay_id, limit, offset)).fetchall()
        return Page(replay_id, replay["playback_cursor"], total, limit, offset,
                    [{**self._event(row), **score_of(replay["replay_kind"])} for row in rows],
                    replay["evidence_source"])

    # The one explanation version each source saves (demo first, then historical). A case shows
    # only that one: a stale, unknown or later-added version is never shown in its place, and the
    # investigation's checks report any extra version saved for the case.
    _EXPLANATION_VERSIONS = (KNOWN_EXPLANATION_VERSIONS[True], KNOWN_EXPLANATION_VERSIONS[False])
    _CASE_SELECT = """
        SELECT cr.replay_id, cr.recommendation_id, cr.transaction_id,
               rt.event_ordinal, rt.transaction_dt, rt.relative_day,
               rt.permitted_facts, rt.missing_fields, sr.risk_score,
               cr.daily_rank, cr.daily_capacity, cr.selection_reason,
               cr.explanation_version, sr.source_hash, sr.feature_version,
               sr.feature_hash, sr.preprocessor_version, sr.preprocessor_hash,
               sr.model_version, sr.model_hash, pv.policy_name, pv.policy_hash,
               me.explanation_version, me.base_value, me.raw_margin,
               me.reconciliation_error, me.grouped_contributions,
               me.top_positive, me.top_negative, me.interpretation,
               me.content_digest,
               EXISTS (SELECT 1 FROM analyst_decisions ad
                        WHERE ad.replay_id = cr.replay_id
                          AND ad.recommendation_id = cr.recommendation_id),
               EXISTS (SELECT 1 FROM outcome_reveals rev
                        WHERE rev.replay_id = cr.replay_id
                          AND rev.recommendation_id = cr.recommendation_id)
          FROM case_recommendations cr
          JOIN replay_transactions rt
            ON rt.replay_id = cr.replay_id AND rt.transaction_id = cr.transaction_id
          JOIN score_records sr
            ON sr.replay_id = cr.replay_id AND sr.score_id = cr.score_id
           AND sr.transaction_id = cr.transaction_id
          JOIN policy_versions pv
            ON pv.replay_id = cr.replay_id
           AND pv.policy_version_id = cr.policy_version_id
          JOIN replay_runs rr ON rr.replay_id = cr.replay_id
          LEFT JOIN LATERAL (
              SELECT explanation_version, base_value, raw_margin,
                     reconciliation_error, grouped_contributions,
                     top_positive, top_negative, interpretation, content_digest,
                     created_at
                FROM model_explanations
               WHERE replay_id=cr.replay_id
                 AND recommendation_id=cr.recommendation_id
                 AND score_id=cr.score_id
                 AND explanation_version = CASE WHEN rr.replay_kind = 'synthetic_demo'
                                                THEN %s ELSE %s END
          ) me ON TRUE
         WHERE cr.replay_id = %s
           AND (SELECT max(day_events.event_ordinal)
                  FROM replay_transactions day_events
                 WHERE day_events.replay_id = cr.replay_id
                   AND day_events.relative_day = rt.relative_day) <= rr.playback_cursor
    """

    def list_cases(self, replay_id: UUID, limit: int, offset: int) -> Page:
        replay = self.get_replay(replay_id)
        with connect(self.dsn) as connection:
            total = self._execute(connection, """
                SELECT count(*)
                  FROM case_recommendations cr
                  JOIN replay_transactions rt
                    ON rt.replay_id = cr.replay_id AND rt.transaction_id = cr.transaction_id
                  JOIN replay_runs rr ON rr.replay_id = cr.replay_id
                 WHERE cr.replay_id = %s
                   AND (SELECT max(day_events.event_ordinal)
                          FROM replay_transactions day_events
                         WHERE day_events.replay_id = cr.replay_id
                           AND day_events.relative_day = rt.relative_day) <= rr.playback_cursor
            """, (replay_id,)).fetchone()[0]
            rows = self._execute(
                connection,
                self._CASE_SELECT + " ORDER BY rt.relative_day, cr.daily_rank LIMIT %s OFFSET %s",
                (*self._EXPLANATION_VERSIONS, replay_id, limit, offset),
            ).fetchall()
        return Page(replay_id, replay["playback_cursor"], total, limit, offset,
                    [{**self._case(row), **self._case_source(replay)} for row in rows],
                    replay["evidence_source"])

    def get_case(self, replay_id: UUID, recommendation_id: UUID) -> dict[str, Any]:
        replay = self.get_replay(replay_id)
        with connect(self.dsn) as connection:
            row = self._execute(
                connection,
                self._CASE_SELECT + " AND cr.recommendation_id = %s",
                (*self._EXPLANATION_VERSIONS, replay_id, recommendation_id),
            ).fetchone()
        if row is None:
            raise ReplayNotFound
        return {**self._case(row), **self._case_source(replay)}

    def advance(self, replay_id: UUID, expected: int, target: int) -> dict[str, Any]:
        with connect(self.dsn) as connection:
            with connection.transaction():
                row = self._execute(connection, """
                    SELECT replay_id, replay_key, replay_kind, declared_start_day,
                           declared_end_day, expected_day_count, expected_event_count,
                           expected_scored_row_count, intake_sealed, playback_cursor,
                           replay_state
                      FROM replay_runs
                     WHERE replay_id = %s
                     FOR UPDATE
                """, (replay_id,)).fetchone()
                if row is None:
                    raise ReplayNotFound
                replay = self._replay(row)
                current = replay["playback_cursor"]
                final = replay["expected_event_count"]
                if not replay["intake_sealed"] or replay["replay_state"] != "active":
                    raise PlaybackConflict
                exact_retry = target == current and expected == current - 1 and current > 0
                valid_next = (
                    expected == current and target == expected + 1 and target <= final
                )
                if not exact_retry and not valid_next:
                    raise PlaybackConflict
                if valid_next:
                    self._execute(connection, """
                        UPDATE replay_runs SET playback_cursor = %s WHERE replay_id = %s
                    """, (target, replay_id))
                    replay["playback_cursor"] = target
                    if self.advancement_hook:
                        self.advancement_hook("after_update")
        return replay
