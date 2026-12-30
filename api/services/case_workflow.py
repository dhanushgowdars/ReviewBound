"""Replay-locked, idempotent decision and restricted reveal workflow."""

from __future__ import annotations

from collections.abc import Callable
from hashlib import sha256
from typing import Any
from uuid import UUID, uuid4

from api.db import connect
from api.evidence_source import source_of
from api.repositories.cases import CaseRepository


class MutationNotFound(Exception):
    pass


class MutationConflict(Exception):
    pass


class CaseWorkflow:
    def __init__(
        self,
        dsn: str | None = None,
        *,
        query_observer: Callable[[str], None] | None = None,
        mutation_hook: Callable[[str], None] | None = None,
    ):
        self.dsn = dsn
        self.repository = CaseRepository(query_observer)
        self.mutation_hook = mutation_hook

    @staticmethod
    def _hash(
        operation: str, replay_id: UUID, recommendation_id: UUID, request_body: bytes,
    ) -> str:
        digest = sha256()
        for part in (
            operation.encode("utf-8"), replay_id.bytes, recommendation_id.bytes,
            request_body,
        ):
            digest.update(len(part).to_bytes(8, "big"))
            digest.update(part)
        return digest.hexdigest()

    @staticmethod
    def _audit_payload(case: dict[str, Any]) -> dict[str, Any]:
        return {
            "replay_id": str(case["replay_id"]),
            "recommendation_id": str(case["recommendation_id"]),
            "transaction_id": case["transaction_id"], "score_id": str(case["score_id"]),
            "source_hash": case["source_hash"],
            "feature_version": case["feature_version"], "feature_hash": case["feature_hash"],
            "preprocessor_version": case["preprocessor_version"],
            "preprocessor_hash": case["preprocessor_hash"],
            "model_version": case["model_version"], "model_hash": case["model_hash"],
            "policy_version": case["policy_version"], "policy_hash": case["policy_hash"],
        }

    def _lock_active_visible(self, connection, replay_id, recommendation_id):
        replay = self.repository.lock_replay(connection, replay_id)
        if replay is None:
            raise MutationNotFound
        if replay[1] != "active" or not replay[2]:
            raise MutationConflict
        case = self.repository.lock_visible_case(connection, replay_id, recommendation_id)
        if case is None:
            raise MutationNotFound
        return {**case, "replay_kind": replay[4]}

    @staticmethod
    def _check_idempotency(existing, recommendation_id, request_hash):
        if existing is None:
            return None
        if existing[0] != recommendation_id or existing[1] != request_hash:
            raise MutationConflict
        if existing[2] != "completed":
            raise MutationConflict
        return existing[3]

    def decide(
        self, replay_id: UUID, recommendation_id: UUID, action: str, reason: str,
        key: str, request_body: bytes,
    ) -> dict[str, Any]:
        payload = {"action": action, "reason": reason}
        request_hash = self._hash(
            "decision", replay_id, recommendation_id, request_body
        )
        with connect(self.dsn) as connection:
            with connection.transaction():
                case = self._lock_active_visible(connection, replay_id, recommendation_id)
                existing_key = self.repository.get_idempotency(
                    connection, replay_id, "decision", key
                )
                prior_response = self._check_idempotency(
                    existing_key, recommendation_id, request_hash
                )
                if prior_response is not None:
                    return prior_response
                if self.repository.get_decision(connection, replay_id, recommendation_id):
                    raise MutationConflict

                request_id, decision_id = uuid4(), uuid4()
                self.repository.insert_idempotency(
                    connection, request_id, replay_id, recommendation_id, "decision",
                    key, request_hash, payload,
                )
                decided_at = self.repository.insert_decision(
                    connection, replay_id, decision_id, recommendation_id, action, reason
                )
                if self.mutation_hook:
                    self.mutation_hook("after_decision")
                audit_payload = {
                    **self._audit_payload(case), "decision_id": str(decision_id),
                    "action": action, "reason": reason,
                }
                audit_id, recorded_at = self.repository.insert_audit(
                    connection, replay_id, uuid4(), "decision_saved", recommendation_id,
                    decision_id, None, audit_payload,
                )
                response = {
                    "replay_id": str(replay_id),
                    "recommendation_id": str(recommendation_id),
                    "decision_id": str(decision_id), "action": action, "reason": reason,
                    "decided_at": decided_at.isoformat(), "audit_event_id": audit_id,
                    "audit_recorded_at": recorded_at.isoformat(),
                }
                self.repository.complete_idempotency(
                    connection, replay_id, request_id, response
                )
        return response

    def _reveal_response(self, connection, replay_id, recommendation_id, case, reveal):
        outcome = self.repository.get_restricted_outcome(
            connection, replay_id, case["transaction_id"]
        )
        if outcome is None:
            raise MutationConflict
        audit = self.repository.get_reveal_audit(connection, replay_id, reveal[0])
        if audit is None:
            raise MutationConflict
        return {
            "replay_id": str(replay_id), "recommendation_id": str(recommendation_id),
            "reveal_id": str(reveal[0]), "decision_id": str(reveal[1]),
            "historical_outcome": outcome[0], "revealed_at": reveal[3].isoformat(),
            "audit_event_id": audit[0], "audit_recorded_at": audit[1].isoformat(),
        }

    def reveal(
        self, replay_id: UUID, recommendation_id: UUID, key: str,
        request_body: bytes,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        request_hash = self._hash(
            "reveal", replay_id, recommendation_id, request_body
        )
        with connect(self.dsn) as connection:
            with connection.transaction():
                case = self._lock_active_visible(connection, replay_id, recommendation_id)
                existing_key = self.repository.get_idempotency(
                    connection, replay_id, "reveal", key
                )
                prior_safe = self._check_idempotency(
                    existing_key, recommendation_id, request_hash
                )
                decision = self.repository.get_decision(
                    connection, replay_id, recommendation_id
                )
                if decision is None:
                    raise MutationConflict
                reveal = self.repository.get_reveal(
                    connection, replay_id, recommendation_id
                )
                if prior_safe is not None:
                    if reveal is None:
                        raise MutationConflict
                    return {**self._reveal_response(
                        connection, replay_id, recommendation_id, case, reveal
                    ), **source_of(case["replay_kind"])}
                if reveal is not None:
                    response = self._reveal_response(
                        connection, replay_id, recommendation_id, case, reveal
                    )
                    request_id = uuid4()
                    self.repository.insert_idempotency(
                        connection, request_id, replay_id, recommendation_id, "reveal",
                        key, request_hash, payload,
                    )
                    safe_response = {name: value for name, value in response.items()
                                     if name != "historical_outcome"}
                    self.repository.complete_idempotency(
                        connection, replay_id, request_id, safe_response
                    )
                    return {**response, **source_of(case["replay_kind"])}

                request_id, reveal_id = uuid4(), uuid4()
                self.repository.insert_idempotency(
                    connection, request_id, replay_id, recommendation_id, "reveal",
                    key, request_hash, payload,
                )
                outcome = self.repository.get_restricted_outcome(
                    connection, replay_id, case["transaction_id"]
                )
                if outcome is None:
                    raise MutationConflict
                revealed_at = self.repository.insert_reveal(
                    connection, replay_id, reveal_id, recommendation_id,
                    decision[0], case["transaction_id"],
                )
                if self.mutation_hook:
                    self.mutation_hook("after_reveal")
                audit_payload = {
                    **self._audit_payload(case), "decision_id": str(decision[0]),
                    "reveal_id": str(reveal_id),
                }
                audit_id, recorded_at = self.repository.insert_audit(
                    connection, replay_id, uuid4(), "outcome_revealed",
                    recommendation_id, decision[0], reveal_id, audit_payload,
                )
                response = {
                    "replay_id": str(replay_id),
                    "recommendation_id": str(recommendation_id),
                    "reveal_id": str(reveal_id), "decision_id": str(decision[0]),
                    "historical_outcome": outcome[0],
                    "revealed_at": revealed_at.isoformat(), "audit_event_id": audit_id,
                    "audit_recorded_at": recorded_at.isoformat(),
                }
                safe_response = {name: value for name, value in response.items()
                                 if name != "historical_outcome"}
                self.repository.complete_idempotency(
                    connection, replay_id, request_id, safe_response
                )
        return {**response, **source_of(case["replay_kind"])}

    @staticmethod
    def _decision_receipt(replay_id, recommendation_id, decision):
        if decision is None:
            return None
        return {
            "replay_id": str(replay_id),
            "recommendation_id": str(recommendation_id),
            "decision_id": str(decision[0]), "action": decision[1],
            "reason": decision[2], "decided_at": decision[3].isoformat(),
            "audit_event_id": decision[4],
            "audit_recorded_at": decision[5].isoformat(),
        }

    @staticmethod
    def _reveal_receipt(replay_id, recommendation_id, reveal):
        if reveal is None:
            return None
        return {
            "replay_id": str(replay_id),
            "recommendation_id": str(recommendation_id),
            "reveal_id": str(reveal[0]), "decision_id": str(reveal[1]),
            "revealed_at": reveal[2].isoformat(), "audit_event_id": reveal[3],
            "audit_recorded_at": reveal[4].isoformat(),
        }

    def workflow_state(self, replay_id: UUID, recommendation_id: UUID):
        with connect(self.dsn) as connection:
            visible = self.repository.get_visible_case(
                connection, replay_id, recommendation_id
            )
            if visible is None:
                raise MutationNotFound
            decision = self.repository.get_decision_receipt(
                connection, replay_id, recommendation_id
            )
            reveal = self.repository.get_reveal_receipt(
                connection, replay_id, recommendation_id
            )
        return {
            "replay_id": str(replay_id),
            "recommendation_id": str(recommendation_id),
            "decision": self._decision_receipt(
                replay_id, recommendation_id, decision
            ),
            "reveal": self._reveal_receipt(replay_id, recommendation_id, reveal),
        }

    def revealed_outcome(self, replay_id: UUID, recommendation_id: UUID):
        with connect(self.dsn) as connection:
            visible = self.repository.get_visible_case(
                connection, replay_id, recommendation_id
            )
            if visible is None:
                raise MutationNotFound
            decision = self.repository.get_decision_receipt(
                connection, replay_id, recommendation_id
            )
            reveal = self.repository.get_reveal_receipt(
                connection, replay_id, recommendation_id
            )
            if decision is None or reveal is None or reveal[1] != decision[0]:
                raise MutationConflict
            outcome = self.repository.read_restricted_outcome(
                connection, replay_id, visible[0]
            )
            if outcome is None:
                raise MutationConflict
        receipt = self._reveal_receipt(replay_id, recommendation_id, reveal)
        return {**receipt, "historical_outcome": outcome[0], **source_of(visible[1])}
