"""Irreversible replay completion and completed-period outcome release."""

from __future__ import annotations

from collections.abc import Callable
from hashlib import sha256
from uuid import UUID

from api.db import connect
from api.evidence_source import context_of, is_synthetic, release_of, score_of
from api.repositories.replay import ReplayRepository, stable_uuid
from api.services.case_queries import PERMITTED_FACT_FIELDS


class CompletionNotFound(Exception):
    pass


class CompletionConflict(Exception):
    pass


class PeriodCompletionService:
    def __init__(self, dsn=None, *, query_observer=None, completion_hook: Callable[[str], None] | None = None):
        self.dsn = dsn
        self.repository = ReplayRepository(query_observer)
        self.completion_hook = completion_hook

    @staticmethod
    def _replay(row):
        return {
            "replay_id": row[0], "replay_key": row[1], "replay_kind": row[2],
            "declared_start_day": row[3], "declared_end_day": row[4],
            "expected_day_count": row[5], "expected_event_count": row[6],
            "expected_scored_row_count": row[7], "intake_sealed": row[8],
            "playback_cursor": row[9], "replay_state": row[10],
        }

    @staticmethod
    def _response(replay, completed_at, audit):
        return {
            **replay, **context_of(replay["replay_kind"]),
            "replay_id": str(replay["replay_id"]),
            "completed_at": completed_at.isoformat(),
            "audit_event_id": audit[0], "audit_recorded_at": audit[1].isoformat(),
        }

    def complete(self, replay_id: UUID, confirmed: bool):
        if not confirmed:
            raise CompletionConflict
        with connect(self.dsn) as connection, connection.transaction():
            row = self.repository.lock_for_completion(connection, replay_id)
            if row is None:
                raise CompletionNotFound
            replay = self._replay(row)
            if replay["replay_state"] == "completed":
                audit = self.repository.get_completion_audit(connection, replay_id)
                if row[11] is None or audit is None:
                    raise CompletionConflict
                return self._response(replay, row[11], audit)
            if (replay["replay_state"] != "active" or not replay["intake_sealed"]
                    or replay["playback_cursor"] != replay["expected_event_count"]):
                raise CompletionConflict
            if replay["replay_kind"] == "full" and (
                replay["declared_start_day"], replay["declared_end_day"],
                replay["expected_day_count"], replay["expected_event_count"],
                replay["expected_scored_row_count"],
            ) != (102, 140, 39, 115790, 115790):
                raise CompletionConflict
            counts = self.repository.completion_reconciliation(connection, replay_id)
            expected = (
                replay["expected_event_count"], replay["expected_day_count"],
                replay["declared_start_day"], replay["declared_end_day"], 1,
                replay["expected_event_count"], replay["expected_scored_row_count"],
                1, 1,
            )
            if tuple(counts) != expected:
                raise CompletionConflict
            if is_synthetic(replay["replay_kind"]):
                selected, decided, revealed = self.repository.review_progress(
                    connection, replay_id)
                if not selected or not selected == decided == revealed:
                    raise CompletionConflict
            request_key = "replay-completion-v1"
            request_hash = sha256(
                b"complete\0" + replay_id.bytes + b"\0confirm_end_active_review=true"
            ).hexdigest()
            request_id = stable_uuid("completion-request", str(replay_id))
            self.repository.insert_completion_request(
                connection, replay_id, request_id, request_key, request_hash
            )
            completed_at = self.repository.mark_completed(connection, replay_id)
            replay["replay_state"] = "completed"
            if self.completion_hook:
                self.completion_hook("after_state_update")
            payload = {
                "replay_id": str(replay_id), "replay_kind": replay["replay_kind"],
                "declared_start_day": replay["declared_start_day"],
                "declared_end_day": replay["declared_end_day"],
                "expected_day_count": replay["expected_day_count"],
                "expected_event_count": replay["expected_event_count"],
                "expected_scored_row_count": replay["expected_scored_row_count"],
                "playback_cursor": replay["playback_cursor"],
                "reviewer_confirmed_end": True,
            }
            audit = self.repository.insert_completion_audit(
                connection, replay_id, stable_uuid("completion-audit", str(replay_id)), payload
            )
            response = self._response(replay, completed_at, audit)
            self.repository.finish_completion_request(connection, replay_id, request_id, response)
            return response

    @staticmethod
    def _facts(value):
        return {name: value.get(name) for name in PERMITTED_FACT_FIELDS}

    def missed_cases(self, replay_id: UUID, limit: int, offset: int):
        with connect(self.dsn) as connection, connection.transaction():
            state = self.repository.read_release_state(connection, replay_id)
            if state is None:
                raise CompletionNotFound
            if state[1] != "completed" or state[4] is None:
                raise CompletionConflict
            start_day, end_day = state[2], state[3]
            counts = self.repository.missed_reconciliation(
                connection, replay_id, start_day, end_day
            )
            rows = self.repository.list_missed(
                connection, replay_id, start_day, end_day, limit, offset
            )
        reconciliation = {
            "eligible_scored_rows": counts[0], "selected_rows": counts[1],
            "missed_positive_rows": counts[3], "decided_selected_rows": counts[2],
            "undecided_selected_rows": counts[1] - counts[2],
        }
        items = [{
            "replay_id": row[0], "transaction_id": row[1], "event_ordinal": row[2],
            "transaction_dt": row[3], "relative_day": row[4],
            "permitted_facts": self._facts(row[5]), "missing_fields": row[6],
            "risk_score": row[7], "historical_outcome": row[8], **score_of(state[5]),
            "provenance": {
                "source_hash": row[9], "feature_version": row[10], "feature_hash": row[11],
                "preprocessor_version": row[12], "preprocessor_hash": row[13],
                "model_version": row[14], "model_hash": row[15],
                "policy_version": row[16], "policy_hash": row[17],
            },
        } for row in rows]
        return {
            **context_of(state[5]), **release_of(state[5]),
            "replay_id": replay_id, "total": counts[3], "limit": limit, "offset": offset,
            "declared_start_day": start_day, "declared_end_day": end_day,
            "completed_at": state[4], "reconciliation": reconciliation, "items": items,
        }
