"""Append-only persistence for replay-scoped model explanations."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from psycopg.types.json import Jsonb

from api.db import connect
from core.explanations import ModelExplanation


@dataclass(frozen=True)
class ExplanationTarget:
    replay_id: UUID
    replay_key: str
    declared_start_day: int
    declared_end_day: int
    recommendation_id: UUID
    transaction_id: int
    transaction_dt: int
    event_ordinal: int
    score_id: UUID
    source_hash: str
    feature_version: str
    feature_hash: str
    preprocessor_version: str
    preprocessor_hash: str
    model_version: str
    model_hash: str


@dataclass(frozen=True)
class ExplanationRecord:
    replay_id: UUID
    explanation_id: UUID
    recommendation_id: UUID
    score_id: UUID
    explanation_version: str
    source_hash: str
    feature_version: str
    feature_hash: str
    preprocessor_version: str
    preprocessor_hash: str
    model_version: str
    model_hash: str
    base_value: float
    raw_margin: float
    reconciliation_error: float
    grouped_contributions: tuple[dict[str, Any], ...]
    top_positive: tuple[dict[str, Any], ...]
    top_negative: tuple[dict[str, Any], ...]
    interpretation: str
    content_digest: str

    @classmethod
    def from_explanation(
        cls,
        replay_id: UUID,
        recommendation_id: UUID,
        score_id: UUID,
        explanation: ModelExplanation,
        *,
        source_hash: str,
        feature_version: str,
        feature_hash: str,
        preprocessor_version: str,
        preprocessor_hash: str,
        model_version: str,
        model_hash: str,
        content_digest: str | None = None,
    ) -> "ExplanationRecord":
        explanation_id = uuid5(
            NAMESPACE_URL,
            f"reviewbound:explanation:{replay_id}:{recommendation_id}:"
            f"{explanation.explanation_version}",
        )
        return cls(
            replay_id, explanation_id, recommendation_id, score_id,
            explanation.explanation_version, source_hash, feature_version,
            feature_hash, preprocessor_version, preprocessor_hash, model_version,
            model_hash, explanation.base_value, explanation.raw_margin,
            explanation.reconciliation_error,
            tuple(item.__dict__ for item in explanation.groups),
            tuple(item.__dict__ for item in explanation.top_positive),
            tuple(item.__dict__ for item in explanation.top_negative),
            explanation.interpretation,
            content_digest or explanation.content_digest,
        )


class ExplanationRepository:
    def __init__(
        self, dsn: str | None = None,
        *, query_observer: Callable[[str], None] | None = None,
    ):
        self.dsn = dsn
        self.query_observer = query_observer

    def _execute(self, connection, sql: str, parameters=()):
        if self.query_observer:
            self.query_observer(sql)
        return connection.execute(sql, parameters)

    def targets(
        self, replay_id: UUID, *, offset: int = 0, limit: int | None = None,
    ) -> list[ExplanationTarget]:
        if offset < 0 or limit is not None and limit < 1:
            raise ValueError("explanation batch bounds are invalid")
        with connect(self.dsn) as connection:
            replay = self._execute(connection, """
                SELECT replay_key, declared_start_day, declared_end_day, intake_sealed
                  FROM replay_runs WHERE replay_id=%s
            """, (replay_id,)).fetchone()
            if replay is None:
                raise ValueError("replay does not exist")
            if not replay[3]:
                raise ValueError("explanations require a sealed replay")
            parameters: list[Any] = [replay_id, offset]
            suffix = " OFFSET %s"
            if limit is not None:
                suffix = " LIMIT %s OFFSET %s"
                parameters = [replay_id, limit, offset]
            rows = self._execute(connection, """
                SELECT cr.recommendation_id, cr.transaction_id, rt.transaction_dt,
                       rt.event_ordinal, cr.score_id, sr.source_hash,
                       sr.feature_version, sr.feature_hash, sr.preprocessor_version,
                       sr.preprocessor_hash, sr.model_version, sr.model_hash
                  FROM case_recommendations cr
                  JOIN replay_transactions rt
                    ON rt.replay_id=cr.replay_id
                   AND rt.transaction_id=cr.transaction_id
                  JOIN score_records sr
                    ON sr.replay_id=cr.replay_id AND sr.score_id=cr.score_id
                   AND sr.transaction_id=cr.transaction_id
                 WHERE cr.replay_id=%s
                 ORDER BY rt.event_ordinal
            """ + suffix, tuple(parameters)).fetchall()
        return [
            ExplanationTarget(
                replay_id, replay[0], replay[1], replay[2], row[0], row[1], row[2],
                row[3], row[4], row[5], row[6], row[7], row[8], row[9], row[10], row[11],
            )
            for row in rows
        ]

    def persist(self, records: Sequence[ExplanationRecord]) -> tuple[int, int]:
        inserted = existing = 0
        with connect(self.dsn) as connection, connection.transaction():
            for record in records:
                prior = self._execute(connection, """
                    SELECT explanation_id, score_id, source_hash,
                           feature_version, feature_hash, preprocessor_version,
                           preprocessor_hash, model_version, model_hash,
                           content_digest
                      FROM model_explanations
                     WHERE replay_id=%s AND recommendation_id=%s
                       AND explanation_version=%s
                     FOR UPDATE
                """, (
                    record.replay_id, record.recommendation_id,
                    record.explanation_version,
                )).fetchone()
                if prior is not None:
                    exact_identity = (
                        record.explanation_id, record.score_id, record.source_hash,
                        record.feature_version, record.feature_hash,
                        record.preprocessor_version, record.preprocessor_hash,
                        record.model_version, record.model_hash, record.content_digest,
                    )
                    if tuple(prior) != exact_identity:
                        raise ValueError("conflicting explanation content for identity/version")
                    existing += 1
                    continue
                self._execute(connection, """
                    INSERT INTO model_explanations
                        (replay_id,explanation_id,recommendation_id,score_id,
                         explanation_version,source_hash,feature_version,feature_hash,
                         preprocessor_version,preprocessor_hash,model_version,model_hash,
                         base_value,raw_margin,reconciliation_error,
                         grouped_contributions,top_positive,top_negative,interpretation,
                         content_digest)
                    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,
                            %s,%s,%s,%s,%s)
                """, (
                    record.replay_id, record.explanation_id,
                    record.recommendation_id, record.score_id,
                    record.explanation_version, record.source_hash,
                    record.feature_version, record.feature_hash,
                    record.preprocessor_version, record.preprocessor_hash,
                    record.model_version, record.model_hash, record.base_value,
                    record.raw_margin, record.reconciliation_error,
                    Jsonb(record.grouped_contributions), Jsonb(record.top_positive),
                    Jsonb(record.top_negative), record.interpretation,
                    record.content_digest,
                ))
                inserted += 1
        return inserted, existing

    def digests(
        self, replay_id: UUID, recommendation_ids: Sequence[UUID]
    ) -> list[str]:
        if not recommendation_ids:
            return []
        with connect(self.dsn) as connection:
            rows = self._execute(connection, """
                SELECT recommendation_id, content_digest
                  FROM model_explanations
                 WHERE replay_id=%s AND recommendation_id=ANY(%s)
                 ORDER BY recommendation_id
            """, (replay_id, list(recommendation_ids))).fetchall()
        found = {row[0]: row[1] for row in rows}
        return [found[item] for item in recommendation_ids if item in found]
