"""Transactional persistence primitives for decisions, reveals and audits."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any
from uuid import UUID

from psycopg.types.json import Jsonb


class CaseRepository:
    def __init__(self, query_observer: Callable[[str], None] | None = None):
        self.query_observer = query_observer

    def execute(self, connection, sql: str, parameters=()):
        if self.query_observer:
            self.query_observer(sql)
        return connection.execute(sql, parameters)

    def lock_replay(self, connection, replay_id: UUID):
        return self.execute(connection, """
            SELECT replay_id, replay_state, intake_sealed, playback_cursor, replay_kind
              FROM replay_runs WHERE replay_id=%s FOR UPDATE
        """, (replay_id,)).fetchone()

    def lock_visible_case(self, connection, replay_id: UUID, recommendation_id: UUID):
        row = self.execute(connection, """
            SELECT cr.replay_id, cr.recommendation_id, cr.transaction_id, cr.score_id,
                   cr.policy_version_id, sr.source_hash, sr.feature_version, sr.feature_hash,
                   sr.preprocessor_version, sr.preprocessor_hash, sr.model_version,
                   sr.model_hash, pv.policy_name, pv.policy_hash
              FROM case_recommendations cr
              JOIN replay_transactions rt
                ON rt.replay_id=cr.replay_id AND rt.transaction_id=cr.transaction_id
              JOIN score_records sr
                ON sr.replay_id=cr.replay_id AND sr.score_id=cr.score_id
               AND sr.transaction_id=cr.transaction_id
              JOIN policy_versions pv
                ON pv.replay_id=cr.replay_id
               AND pv.policy_version_id=cr.policy_version_id
              JOIN replay_runs rr ON rr.replay_id=cr.replay_id
             WHERE cr.replay_id=%s AND cr.recommendation_id=%s
               AND (SELECT max(day_events.event_ordinal)
                      FROM replay_transactions day_events
                     WHERE day_events.replay_id=cr.replay_id
                       AND day_events.relative_day=rt.relative_day) <= rr.playback_cursor
             FOR UPDATE OF cr
        """, (replay_id, recommendation_id)).fetchone()
        if row is None:
            return None
        return {
            "replay_id": row[0], "recommendation_id": row[1], "transaction_id": row[2],
            "score_id": row[3], "policy_version_id": row[4], "source_hash": row[5],
            "feature_version": row[6], "feature_hash": row[7],
            "preprocessor_version": row[8], "preprocessor_hash": row[9],
            "model_version": row[10], "model_hash": row[11],
            "policy_version": row[12], "policy_hash": row[13],
        }

    def get_idempotency(self, connection, replay_id, operation, key):
        return self.execute(connection, """
            SELECT recommendation_id, request_hash, request_state, response_payload
              FROM idempotency_requests
             WHERE replay_id=%s AND operation=%s AND idempotency_key=%s
             FOR UPDATE
        """, (replay_id, operation, key)).fetchone()

    def insert_idempotency(
        self, connection, request_id, replay_id, recommendation_id, operation,
        key, request_hash, request_payload,
    ):
        self.execute(connection, """
            INSERT INTO idempotency_requests
                (replay_id,idempotency_request_id,recommendation_id,operation,
                 idempotency_key,request_hash,request_payload)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
        """, (
            replay_id, request_id, recommendation_id, operation, key,
            request_hash, Jsonb(request_payload),
        ))

    def complete_idempotency(self, connection, replay_id, request_id, response_payload):
        self.execute(connection, """
            UPDATE idempotency_requests
               SET request_state='completed', response_status=200,
                   response_payload=%s, completed_at=clock_timestamp()
             WHERE replay_id=%s AND idempotency_request_id=%s
        """, (Jsonb(response_payload), replay_id, request_id))

    def get_decision(self, connection, replay_id, recommendation_id):
        return self.execute(connection, """
            SELECT decision_id, action, reason, decided_at
              FROM analyst_decisions
             WHERE replay_id=%s AND recommendation_id=%s
             FOR UPDATE
        """, (replay_id, recommendation_id)).fetchone()

    def insert_decision(
        self, connection, replay_id, decision_id, recommendation_id, action, reason,
    ):
        return self.execute(connection, """
            INSERT INTO analyst_decisions
                (replay_id,decision_id,recommendation_id,action,reason)
            VALUES (%s,%s,%s,%s,%s)
            RETURNING decided_at
        """, (replay_id, decision_id, recommendation_id, action, reason)).fetchone()[0]

    def get_reveal(self, connection, replay_id, recommendation_id):
        return self.execute(connection, """
            SELECT reveal_id, decision_id, transaction_id, revealed_at
              FROM outcome_reveals
             WHERE replay_id=%s AND recommendation_id=%s
             FOR UPDATE
        """, (replay_id, recommendation_id)).fetchone()

    def get_restricted_outcome(self, connection, replay_id, transaction_id):
        return self.execute(connection, """
            SELECT historical_outcome
              FROM restricted_transaction_outcomes
             WHERE replay_id=%s AND transaction_id=%s
        """, (replay_id, transaction_id)).fetchone()

    def insert_reveal(
        self, connection, replay_id, reveal_id, recommendation_id, decision_id,
        transaction_id,
    ):
        return self.execute(connection, """
            INSERT INTO outcome_reveals
                (replay_id,reveal_id,recommendation_id,decision_id,transaction_id)
            VALUES (%s,%s,%s,%s,%s)
            RETURNING revealed_at
        """, (
            replay_id, reveal_id, recommendation_id, decision_id, transaction_id,
        )).fetchone()[0]

    def insert_audit(
        self, connection, replay_id, event_key, event_type, recommendation_id,
        decision_id, reveal_id, payload,
    ):
        return self.execute(connection, """
            INSERT INTO audit_events
                (replay_id,event_key,event_type,recommendation_id,decision_id,reveal_id,payload)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            RETURNING audit_event_id, recorded_at
        """, (
            replay_id, event_key, event_type, recommendation_id,
            decision_id, reveal_id, Jsonb(payload),
        )).fetchone()

    def get_reveal_audit(self, connection, replay_id, reveal_id):
        return self.execute(connection, """
            SELECT audit_event_id, recorded_at
              FROM audit_events
             WHERE replay_id=%s AND reveal_id=%s AND event_type='outcome_revealed'
        """, (replay_id, reveal_id)).fetchone()

    def get_visible_case(self, connection, replay_id, recommendation_id):
        return self.execute(connection, """
            SELECT cr.transaction_id, rr.replay_kind
              FROM case_recommendations cr
              JOIN replay_transactions rt
                ON rt.replay_id=cr.replay_id AND rt.transaction_id=cr.transaction_id
              JOIN replay_runs rr ON rr.replay_id=cr.replay_id
             WHERE cr.replay_id=%s AND cr.recommendation_id=%s
               AND rr.intake_sealed
               AND (SELECT max(day_events.event_ordinal)
                      FROM replay_transactions day_events
                     WHERE day_events.replay_id=cr.replay_id
                       AND day_events.relative_day=rt.relative_day) <= rr.playback_cursor
        """, (replay_id, recommendation_id)).fetchone()

    def get_decision_receipt(self, connection, replay_id, recommendation_id):
        return self.execute(connection, """
            SELECT d.decision_id, d.action, d.reason, d.decided_at,
                   a.audit_event_id, a.recorded_at
              FROM analyst_decisions d
              JOIN audit_events a
                ON a.replay_id=d.replay_id
               AND a.recommendation_id=d.recommendation_id
               AND a.decision_id=d.decision_id
               AND a.event_type='decision_saved'
             WHERE d.replay_id=%s AND d.recommendation_id=%s
             ORDER BY a.audit_event_id
             LIMIT 1
        """, (replay_id, recommendation_id)).fetchone()

    def get_reveal_receipt(self, connection, replay_id, recommendation_id):
        return self.execute(connection, """
            SELECT r.reveal_id, r.decision_id, r.revealed_at,
                   a.audit_event_id, a.recorded_at
              FROM outcome_reveals r
              JOIN analyst_decisions d
                ON d.replay_id=r.replay_id
               AND d.recommendation_id=r.recommendation_id
               AND d.decision_id=r.decision_id
              JOIN audit_events a
                ON a.replay_id=r.replay_id
               AND a.recommendation_id=r.recommendation_id
               AND a.decision_id=r.decision_id
               AND a.reveal_id=r.reveal_id
               AND a.event_type='outcome_revealed'
             WHERE r.replay_id=%s AND r.recommendation_id=%s
             ORDER BY a.audit_event_id
             LIMIT 1
        """, (replay_id, recommendation_id)).fetchone()

    def read_restricted_outcome(self, connection, replay_id, transaction_id):
        return self.execute(connection, """
            SELECT historical_outcome
              FROM restricted_transaction_outcomes
             WHERE replay_id=%s AND transaction_id=%s
        """, (replay_id, transaction_id)).fetchone()
