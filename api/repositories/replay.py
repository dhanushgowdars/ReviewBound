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
