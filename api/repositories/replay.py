"""Atomic persistence for prepared replay snapshots."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid5, NAMESPACE_URL

from psycopg.types.json import Jsonb

from api.db import connect


@dataclass(frozen=True)
class PersistedReplay:
    replay_id: UUID
    intake_sealed: bool
    playback_cursor: int
    existing: bool


class ReplayRepository:
    """Explicit completion/release SQL, kept separate from intake persistence."""

    def __init__(self, query_observer: Callable[[str], None] | None = None):
        self.query_observer = query_observer

    def execute(self, connection, sql: str, parameters=()):
        if self.query_observer:
            self.query_observer(sql)
        return connection.execute(sql, parameters)

    def lock_for_completion(self, connection, replay_id: UUID):
        return self.execute(connection, """
            SELECT replay_id,replay_key,replay_kind,declared_start_day,declared_end_day,
                   expected_day_count,expected_event_count,expected_scored_row_count,
                   intake_sealed,playback_cursor,replay_state,completed_at
              FROM replay_runs WHERE replay_id=%s FOR UPDATE
        """, (replay_id,)).fetchone()

    def completion_reconciliation(self, connection, replay_id: UUID):
        return self.execute(connection, """
            SELECT count(*) AS event_count, count(DISTINCT rt.relative_day) AS day_count,
                   min(rt.relative_day) AS first_day, max(rt.relative_day) AS last_day,
                   min(rt.event_ordinal) AS first_ordinal, max(rt.event_ordinal) AS last_ordinal,
                   count(sr.score_id) AS score_count,
                   count(DISTINCT ROW(sr.source_hash,sr.feature_version,sr.feature_hash,
                     sr.preprocessor_version,sr.preprocessor_hash,sr.model_version,sr.model_hash))
                     AS score_provenance_count,
                   count(DISTINCT ROW(pv.policy_name,pv.policy_hash)) AS policy_provenance_count
              FROM replay_transactions rt
              LEFT JOIN score_records sr
                ON sr.replay_id=rt.replay_id AND sr.transaction_id=rt.transaction_id
              LEFT JOIN policy_versions pv ON pv.replay_id=rt.replay_id
             WHERE rt.replay_id=%s
        """, (replay_id,)).fetchone()

    def review_progress(self, connection, replay_id: UUID):
        """Selected cases, saved decisions and saved reveals."""
        return self.execute(connection, """
            SELECT (SELECT count(*) FROM case_recommendations WHERE replay_id=%(id)s),
                   (SELECT count(*) FROM analyst_decisions WHERE replay_id=%(id)s),
                   (SELECT count(*) FROM outcome_reveals WHERE replay_id=%(id)s)
        """, {"id": replay_id}).fetchone()

    def get_completion_audit(self, connection, replay_id: UUID):
        return self.execute(connection, """
            SELECT audit_event_id,recorded_at,payload
              FROM audit_events
             WHERE replay_id=%s AND event_type='replay_completed'
             ORDER BY audit_event_id LIMIT 1
        """, (replay_id,)).fetchone()

    def insert_completion_request(self, connection, replay_id, request_id, key, request_hash):
        self.execute(connection, """
            INSERT INTO idempotency_requests
                (replay_id,idempotency_request_id,operation,idempotency_key,
                 request_hash,request_payload)
            VALUES (%s,%s,'complete',%s,%s,%s)
        """, (replay_id, request_id, key, request_hash,
                Jsonb({"confirm_end_active_review": True})))

    def mark_completed(self, connection, replay_id: UUID):
        return self.execute(connection, """
            UPDATE replay_runs SET replay_state='completed'
             WHERE replay_id=%s
             RETURNING completed_at
        """, (replay_id,)).fetchone()[0]

    def insert_completion_audit(self, connection, replay_id, event_key, payload):
        return self.execute(connection, """
            INSERT INTO audit_events (replay_id,event_key,event_type,payload)
            VALUES (%s,%s,'replay_completed',%s)
            RETURNING audit_event_id,recorded_at
        """, (replay_id, event_key, Jsonb(payload))).fetchone()

    def finish_completion_request(self, connection, replay_id, request_id, response):
        self.execute(connection, """
            UPDATE idempotency_requests
               SET request_state='completed',response_status=200,response_payload=%s,
                   completed_at=clock_timestamp()
             WHERE replay_id=%s AND idempotency_request_id=%s
        """, (Jsonb(response), replay_id, request_id))

    def read_release_state(self, connection, replay_id: UUID):
        return self.execute(connection, """
            SELECT replay_id,replay_state,declared_start_day,declared_end_day,completed_at,
                   replay_kind
              FROM replay_runs WHERE replay_id=%s
        """, (replay_id,)).fetchone()

    def missed_reconciliation(self, connection, replay_id: UUID, start_day: int, end_day: int):
        return self.execute(connection, """
            WITH public_counts AS (
                SELECT count(*) AS eligible_scored_rows,
                       count(cr.recommendation_id) AS selected_rows,
                       count(ad.decision_id) AS decided_selected_rows
                  FROM replay_transactions rt
                  JOIN score_records sr
                    ON sr.replay_id=rt.replay_id AND sr.transaction_id=rt.transaction_id
                  LEFT JOIN case_recommendations cr
                    ON cr.replay_id=rt.replay_id AND cr.transaction_id=rt.transaction_id
                  LEFT JOIN analyst_decisions ad
                    ON ad.replay_id=cr.replay_id
                   AND ad.recommendation_id=cr.recommendation_id
                 WHERE rt.replay_id=%s AND rt.relative_day BETWEEN %s AND %s
            ), missed_count AS (
                SELECT count(*) AS missed_positive_rows
                  FROM replay_transactions rt
                  JOIN restricted_transaction_outcomes ro
                    ON ro.replay_id=rt.replay_id AND ro.transaction_id=rt.transaction_id
                  LEFT JOIN case_recommendations cr
                    ON cr.replay_id=rt.replay_id AND cr.transaction_id=rt.transaction_id
                 WHERE rt.replay_id=%s AND rt.relative_day BETWEEN %s AND %s
                   AND cr.recommendation_id IS NULL AND ro.historical_outcome=1
            )
            SELECT public_counts.eligible_scored_rows,public_counts.selected_rows,
                   public_counts.decided_selected_rows,missed_count.missed_positive_rows
              FROM public_counts CROSS JOIN missed_count
        """, (
            replay_id, start_day, end_day, replay_id, start_day, end_day,
        )).fetchone()

    def list_missed(self, connection, replay_id, start_day, end_day, limit, offset):
        return self.execute(connection, """
            SELECT rt.replay_id,rt.transaction_id,rt.event_ordinal,rt.transaction_dt,
                   rt.relative_day,rt.permitted_facts,rt.missing_fields,sr.risk_score,
                   ro.historical_outcome,sr.source_hash,sr.feature_version,sr.feature_hash,
                   sr.preprocessor_version,sr.preprocessor_hash,sr.model_version,sr.model_hash,
                   pv.policy_name,pv.policy_hash
              FROM replay_transactions rt
              JOIN score_records sr
                ON sr.replay_id=rt.replay_id AND sr.transaction_id=rt.transaction_id
              JOIN restricted_transaction_outcomes ro
                ON ro.replay_id=rt.replay_id AND ro.transaction_id=rt.transaction_id
              JOIN policy_versions pv ON pv.replay_id=rt.replay_id
              LEFT JOIN case_recommendations cr
                ON cr.replay_id=rt.replay_id AND cr.transaction_id=rt.transaction_id
             WHERE rt.replay_id=%s AND rt.relative_day BETWEEN %s AND %s
               AND ro.historical_outcome=1 AND cr.recommendation_id IS NULL
             ORDER BY rt.relative_day,rt.event_ordinal
             LIMIT %s OFFSET %s
        """, (replay_id, start_day, end_day, limit, offset)).fetchall()


def stable_uuid(kind: str, replay_key: str, value: object = "") -> UUID:
    return uuid5(NAMESPACE_URL, f"reviewbound:{kind}:{replay_key}:{value}")


def persist_snapshot(
    dsn: str,
    declaration: Any,
    source_run_id: str,
    events: Sequence[Any],
    selections: Sequence[Any],
    provenance: Any,
    *,
    failure_hook: Callable[[str], None] | None = None,
) -> PersistedReplay:
    replay_id = stable_uuid("replay", declaration.replay_key)
    with connect(dsn) as connection, connection.transaction():
        existing = connection.execute(
            """SELECT replay_id, replay_kind, declared_start_day, declared_end_day,
                      expected_day_count, expected_event_count, expected_scored_row_count,
                      source_run_id, intake_sealed, playback_cursor
                 FROM replay_runs WHERE replay_key=%s FOR UPDATE""",
            (declaration.replay_key,),
        ).fetchone()
        identity = (
            replay_id, declaration.kind, declaration.start_day, declaration.end_day,
            declaration.expected_day_count, declaration.expected_event_count,
            declaration.expected_scored_row_count, source_run_id,
        )
        if existing is not None:
            if tuple(existing[:8]) != identity:
                raise ValueError("replay key already exists with conflicting declaration or provenance")
            if not existing[8]:
                raise RuntimeError("an incomplete replay already exists for this replay key")
            return PersistedReplay(existing[0], True, existing[9], True)

        connection.execute(
            """INSERT INTO replay_runs
               (replay_id,replay_key,replay_kind,declared_start_day,declared_end_day,
                expected_day_count,expected_event_count,expected_scored_row_count,source_run_id)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            (replay_id, declaration.replay_key, declaration.kind, declaration.start_day,
             declaration.end_day, declaration.expected_day_count,
             declaration.expected_event_count, declaration.expected_scored_row_count,
             source_run_id),
        )
        transaction_rows = [
            (replay_id, event.transaction_id, event.ordinal, event.transaction_dt,
             event.relative_day, Jsonb(event.permitted_facts), list(event.missing_fields))
            for event in events
        ]
        with connection.cursor() as cursor:
            cursor.executemany(
                """INSERT INTO replay_transactions
               (replay_id,transaction_id,event_ordinal,transaction_dt,relative_day,
                permitted_facts,missing_fields) VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                transaction_rows,
            )
        scored_at = datetime.now(timezone.utc)
        score_rows = []
        score_ids = {}
        for event in events:
            score_id = stable_uuid("score", declaration.replay_key, event.transaction_id)
            score_ids[event.transaction_id] = score_id
            score_rows.append((
                replay_id, score_id, event.transaction_id, event.risk_score, scored_at,
                provenance.transaction_hash, provenance.feature_version, provenance.feature_hash,
                provenance.preprocessor_version, provenance.preprocessor_hash,
                provenance.model_version, provenance.model_hash,
            ))
        with connection.cursor() as cursor:
            cursor.executemany(
                """INSERT INTO score_records
               (replay_id,score_id,transaction_id,risk_score,scored_at,source_hash,
                feature_version,feature_hash,preprocessor_version,preprocessor_hash,
                model_version,model_hash) VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                score_rows,
            )
        if failure_hook:
            failure_hook("after_scores")
        policy_id = stable_uuid("policy", declaration.replay_key, provenance.policy_hash)
        connection.execute(
            """INSERT INTO policy_versions
               (replay_id,policy_version_id,policy_name,capacity_share,policy_hash)
               VALUES (%s,%s,'daily-top-share-v1',0.01,%s)""",
            (replay_id, policy_id, provenance.policy_hash),
        )
        capacities = {}
        for selection in selections:
            capacities[selection.day] = capacities.get(selection.day, 0) + 1
        with connection.cursor() as cursor:
            cursor.executemany(
                """INSERT INTO case_recommendations
               (replay_id,recommendation_id,transaction_id,score_id,policy_version_id,
                daily_rank,daily_capacity,selection_reason,explanation_version)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,'pending-p3-t5')""",
                [(
                    replay_id, stable_uuid("recommendation", declaration.replay_key, item.transaction_id),
                    item.transaction_id, score_ids[item.transaction_id], policy_id, item.rank,
                    capacities[item.day], item.reason,
                ) for item in selections],
            )
        with connection.cursor() as cursor:
            cursor.executemany(
                """INSERT INTO restricted_transaction_outcomes
               (replay_id,transaction_id,historical_outcome) VALUES (%s,%s,%s)""",
                [(replay_id, event.transaction_id, event.outcome) for event in events],
            )
        connection.execute(
            """INSERT INTO audit_events (replay_id,event_key,event_type,payload)
               VALUES (%s,%s,'replay_intake_sealed',%s)""",
            (replay_id, stable_uuid("audit", declaration.replay_key, "intake"), Jsonb({
                "kind": declaration.kind, "start_day": declaration.start_day,
                "end_day": declaration.end_day, "event_count": len(events),
            })),
        )
        if failure_hook:
            failure_hook("before_seal")
        connection.execute(
            """UPDATE replay_runs SET intake_sealed=true, replay_state='active',
                      sealed_at=clock_timestamp()
                 WHERE replay_id=%s""",
            (replay_id,),
        )
    return PersistedReplay(replay_id, True, 0, False)
