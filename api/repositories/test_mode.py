"""PostgreSQL primitives for the bounded Test Mode inbox and reducer."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
import json
from math import ceil
from uuid import UUID, uuid4

from psycopg.conninfo import make_conninfo

from api.config import DatabaseSettings
from api.db import connect


@dataclass(frozen=True)
class Receipt:
    receipt_id: UUID
    event_id: str
    event_type: str
    evidence_source: str
    environment: str
    processing_state: str
    received_at: datetime
    created: bool


@dataclass(frozen=True)
class Claim:
    receipt_id: UUID
    environment: str
    account_fingerprint: str
    evidence_source: str
    payment_id: str
    order_id: str | None
    entity_status: str
    amount: int | None
    currency: str | None
    provider_entity_created_at: datetime | None
    attempt_count: int
    lease_token: UUID
    row_version: int


class ReceiptConflict(Exception):
    pass


class StaleLease(Exception):
    pass


class EvidenceNotFound(Exception):
    pass


class NoteConflict(Exception):
    pass


@dataclass(frozen=True)
class NoteReceipt:
    note_id: UUID
    note_text: str
    created_at: datetime
    audit_event_id: int
    audit_recorded_at: datetime
    exact_retry: bool


class TestModeRepository:
    def __init__(
        self,
        dsn: str | None = None,
        *,
        environment: str,
        account_fingerprint: str,
        evidence_source: str,
        connection_timeout_seconds: int = 2,
    ):
        self.dsn = dsn
        self.environment = environment
        self.account_fingerprint = account_fingerprint
        self.evidence_source = evidence_source
        self.connection_timeout_seconds = connection_timeout_seconds

    @property
    def scope(self) -> tuple[str, str, str]:
        return self.environment, self.account_fingerprint, self.evidence_source

    def _connect(self, timeout_seconds: float | None = None):
        dsn = self.dsn or DatabaseSettings.from_environment().url
        timeout = self.connection_timeout_seconds
        if timeout_seconds is not None:
            timeout = max(1, min(timeout, ceil(timeout_seconds)))
        return connect(make_conninfo(dsn, connect_timeout=timeout))

    def _claim_in_scope(self, claim: Claim) -> bool:
        return (
            claim.environment,
            claim.account_fingerprint,
            claim.evidence_source,
        ) == self.scope

    @staticmethod
    def _digest(value: str) -> str:
        return sha256(value.encode()).hexdigest()

    @classmethod
    def _public_receipt(cls, row) -> dict:
        state = row[5]
        verified = state in ("applied", "evaluated_no_change")
        evidence_status = {
            "applied": "verified_applied",
            "evaluated_no_change": "verified_no_change",
            "received": "pending",
            "processing": "pending",
            "unresolved_retryable": "unresolved",
            "unresolved_terminal": "unresolved",
        }[state]
        return {
            "receipt_id": row[0],
            "environment": row[1],
            "evidence_source": row[2],
            "event_type": row[3],
            "event_id_digest": cls._digest(row[4]),
            "provider_reference": f"payment:{cls._digest(row[6])[:16]}",
            "provider_state": row[7] if verified else None,
            "provider_state_source_time": row[8] if verified else None,
            "receipt_time": row[9],
            "processing_state": state,
            "evidence_status": evidence_status,
            "duplicate_disposition": (
                "exact_duplicate_observed" if row[10] else "new_only"
            ),
            "latest_audit": None if row[11] is None else {
                "audit_event_id": row[11], "event_type": row[12],
                "reason_code": row[13], "recorded_at": row[14],
            },
        }

    def list_evidence(self, *, limit: int, offset: int) -> tuple[int, list[dict]]:
        bounded_limit = max(1, min(limit, 100))
        bounded_offset = max(0, offset)
        with self._connect() as connection:
            total = connection.execute(
                "SELECT count(*) FROM test_mode_receipts WHERE environment=%s "
                "AND account_fingerprint=%s AND evidence_source=%s", self.scope,
            ).fetchone()[0]
            rows = connection.execute(
                """
                SELECT r.receipt_id, r.environment, r.evidence_source, r.event_type,
                       r.event_id, r.processing_state, r.payment_id, r.entity_status,
                       COALESCE(r.provider_entity_created_at, r.provider_event_created_at),
                       r.received_at,
                       EXISTS (SELECT 1 FROM test_mode_audit_events d
                                WHERE d.receipt_id=r.receipt_id
                                  AND d.event_type='receipt_duplicate'),
                       a.audit_event_id, a.event_type, a.reason_code, a.recorded_at
                  FROM test_mode_receipts r
                  LEFT JOIN LATERAL (
                       SELECT audit_event_id, event_type, reason_code, recorded_at
                         FROM test_mode_audit_events
                        WHERE receipt_id=r.receipt_id
                        ORDER BY audit_event_id DESC LIMIT 1
                  ) a ON true
                 WHERE r.environment=%s AND r.account_fingerprint=%s
                   AND r.evidence_source=%s
                 ORDER BY r.received_at DESC, r.receipt_id DESC
                 LIMIT %s OFFSET %s
                """, (*self.scope, bounded_limit, bounded_offset),
            ).fetchall()
        return total, [self._public_receipt(row) for row in rows]

    def get_evidence(self, receipt_id: UUID) -> dict:
        with self._connect() as connection:
            row = connection.execute(
                """
                SELECT r.receipt_id, r.environment, r.evidence_source, r.event_type,
                       r.event_id, r.processing_state, r.payment_id, r.entity_status,
                       COALESCE(r.provider_entity_created_at, r.provider_event_created_at),
                       r.received_at,
                       EXISTS (SELECT 1 FROM test_mode_audit_events d
                                WHERE d.receipt_id=r.receipt_id
                                  AND d.event_type='receipt_duplicate'),
                       a.audit_event_id, a.event_type, a.reason_code, a.recorded_at
                  FROM test_mode_receipts r
                  LEFT JOIN LATERAL (
                       SELECT audit_event_id, event_type, reason_code, recorded_at
                         FROM test_mode_audit_events
                        WHERE receipt_id=r.receipt_id
                        ORDER BY audit_event_id DESC LIMIT 1
                  ) a ON true
                 WHERE r.receipt_id=%s AND r.environment=%s
                   AND r.account_fingerprint=%s AND r.evidence_source=%s
                """, (receipt_id, *self.scope),
            ).fetchone()
            if row is None:
                raise EvidenceNotFound
            audits = connection.execute(
                """SELECT audit_event_id, event_type, reason_code, recorded_at
                     FROM test_mode_audit_events WHERE receipt_id=%s
                     ORDER BY audit_event_id""", (receipt_id,),
            ).fetchall()
            notes = connection.execute(
                """
                SELECT n.note_id, n.note_text, n.created_at,
                       a.audit_event_id, a.recorded_at
                  FROM test_mode_notes n
                  JOIN test_mode_audit_events a ON a.receipt_id=%s
                   AND a.event_type='human_note_added'
                   AND a.reason_code=('note_' || replace(n.note_id::text, '-', ''))
                 WHERE n.environment=%s AND n.account_fingerprint=%s
                   AND n.payment_id=%s
                 ORDER BY n.created_at, n.note_id
                """, (receipt_id, self.environment, self.account_fingerprint, row[6]),
            ).fetchall()
        result = self._public_receipt(row)
        result["audit_provenance"] = [
            {"audit_event_id": item[0], "event_type": item[1],
             "reason_code": item[2], "recorded_at": item[3]} for item in audits
        ]
        result["human_notes"] = [
            {"note_id": item[0], "note_text": item[1], "created_at": item[2],
             "audit_event_id": item[3], "audit_recorded_at": item[4]}
            for item in notes
        ]
        return result

    def append_note(
        self, receipt_id: UUID, note_text: str, idempotency_key: str
    ) -> NoteReceipt:
        namespaced_key = f"{self.evidence_source}:{idempotency_key}"
        payload = json.dumps(
            {"receipt_id": str(receipt_id), "note_text": note_text},
            sort_keys=True, separators=(",", ":"), ensure_ascii=False,
        )
        payload_digest = sha256(payload.encode()).hexdigest()
        with self._connect() as connection:
            with connection.transaction():
                connection.execute(
                    "SELECT pg_advisory_xact_lock(%s)",
                    (self._advisory_key((self.environment, self.account_fingerprint,
                                         namespaced_key)),),
                )
                existing = connection.execute(
                    """
                    SELECT i.payload_sha256, n.note_id, n.note_text, n.created_at,
                           a.audit_event_id, a.recorded_at
                      FROM test_mode_note_idempotency i
                      JOIN test_mode_notes n ON n.note_id=i.note_id
                      JOIN test_mode_audit_events a
                        ON a.event_type='human_note_added'
                       AND a.reason_code=('note_' || replace(n.note_id::text, '-', ''))
                     WHERE i.environment=%s AND i.account_fingerprint=%s
                       AND i.idempotency_key=%s
                    """, (self.environment, self.account_fingerprint, namespaced_key),
                ).fetchone()
                if existing is not None:
                    if existing[0] != payload_digest:
                        raise NoteConflict
                    return NoteReceipt(*existing[1:], exact_retry=True)
                target = connection.execute(
                    """SELECT payment_id FROM test_mode_receipts
                        WHERE receipt_id=%s AND environment=%s
                          AND account_fingerprint=%s AND evidence_source=%s
                        FOR SHARE""", (receipt_id, *self.scope),
                ).fetchone()
                if target is None:
                    raise EvidenceNotFound
                note_id, idempotency_id = uuid4(), uuid4()
                created_at = connection.execute("SELECT clock_timestamp()").fetchone()[0]
                connection.execute(
                    """INSERT INTO test_mode_notes
                       (note_id, environment, account_fingerprint, payment_id,
                        note_text, created_at) VALUES (%s,%s,%s,%s,%s,%s)""",
                    (note_id, self.environment, self.account_fingerprint, target[0],
                     note_text, created_at),
                )
                connection.execute(
                    """INSERT INTO test_mode_note_idempotency
                       (idempotency_id, environment, account_fingerprint,
                        idempotency_key, payload_sha256, note_id, created_at)
                       VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (idempotency_id, self.environment, self.account_fingerprint,
                     namespaced_key, payload_digest, note_id, created_at),
                )
                audit = connection.execute(
                    """INSERT INTO test_mode_audit_events
                       (receipt_id, event_type, reason_code, recorded_at)
                       VALUES (%s, 'human_note_added', %s, %s)
                       RETURNING audit_event_id, recorded_at""",
                    (receipt_id, f"note_{note_id.hex}", created_at),
                ).fetchone()
                return NoteReceipt(
                    note_id, note_text, created_at, audit[0], audit[1], False
                )

    @staticmethod
    def _receipt(row, *, created: bool) -> Receipt:
        return Receipt(
            receipt_id=row[0], event_id=row[1], event_type=row[2],
            evidence_source=row[3], environment=row[4],
            processing_state=row[5], received_at=row[6],
            created=created,
        )

    def store_receipt(
        self, normalized: dict, *, timeout_seconds: float | None = None
    ) -> tuple[Receipt, bool]:
        receipt_id = uuid4()
        if (
            normalized["environment"],
            normalized["account_fingerprint"],
            normalized["evidence_source"],
        ) != self.scope:
            raise ValueError("receipt scope does not match server configuration")
        with self._connect(timeout_seconds) as connection:
            with connection.transaction():
                bounded = 3.5 if timeout_seconds is None else min(3.5, timeout_seconds)
                timeout_ms = max(1, int(bounded * 1000))
                connection.execute(
                    "SELECT set_config('statement_timeout', %s, true)",
                    (f"{timeout_ms}ms",),
                )
                connection.execute(
                    "SELECT set_config('lock_timeout', %s, true)",
                    (f"{timeout_ms}ms",),
                )
                inserted = connection.execute(
                    """
                    INSERT INTO test_mode_receipts (
                        receipt_id, environment, evidence_source, account_fingerprint,
                        event_id, raw_body_sha256, event_type, order_id, payment_id,
                        entity_status, amount, currency, provider_event_created_at,
                        provider_entity_created_at
                    ) VALUES (
                        %(receipt_id)s, %(environment)s, %(evidence_source)s,
                        %(account_fingerprint)s, %(event_id)s, %(raw_body_sha256)s,
                        %(event_type)s, %(order_id)s, %(payment_id)s, %(entity_status)s,
                        %(amount)s, %(currency)s, %(provider_event_created_at)s,
                        %(provider_entity_created_at)s
                    )
                    ON CONFLICT (environment, account_fingerprint, event_id) DO NOTHING
                    RETURNING receipt_id, event_id, event_type, evidence_source,
                              environment, processing_state, received_at
                    """,
                    {"receipt_id": receipt_id, **normalized},
                ).fetchone()
                if inserted is not None:
                    connection.execute(
                        """INSERT INTO test_mode_audit_events
                               (receipt_id, event_type, reason_code)
                               VALUES (%s, 'receipt_received', 'signature_valid')""",
                        (receipt_id,),
                    )
                    return self._receipt(inserted, created=True), True

                existing = connection.execute(
                    """
                    SELECT receipt_id, event_id, event_type, evidence_source,
                           environment, processing_state, received_at, raw_body_sha256
                      FROM test_mode_receipts
                     WHERE environment=%s AND account_fingerprint=%s AND event_id=%s
                     FOR UPDATE
                    """,
                    (normalized["environment"], normalized["account_fingerprint"],
                     normalized["event_id"]),
                ).fetchone()
                if existing is None or existing[7] != normalized["raw_body_sha256"]:
                    raise ReceiptConflict
                connection.execute(
                    """INSERT INTO test_mode_audit_events
                           (receipt_id, event_type, reason_code)
                           VALUES (%s, 'receipt_duplicate', 'exact_duplicate')""",
                    (existing[0],),
                )
                return self._receipt(existing[:7], created=False), False

    def claim_due(self, *, limit: int = 100) -> list[Claim]:
        bounded = max(1, min(limit, 100))
        lease_token = uuid4()
        with self._connect() as connection:
            with connection.transaction():
                exhausted = connection.execute(
                    """
                    UPDATE test_mode_receipts
                       SET processing_state='unresolved_terminal', lease_token=NULL,
                           lease_expires_at=NULL, next_attempt_at=clock_timestamp(),
                           last_error_code='retry_exhausted', row_version=row_version+1
                     WHERE processing_state='processing' AND attempt_count >= 5
                       AND lease_expires_at <= clock_timestamp()
                       AND environment=%s AND account_fingerprint=%s
                       AND evidence_source=%s
                    RETURNING receipt_id
                    """,
                    self.scope,
                ).fetchall()
                for row in exhausted:
                    connection.execute(
                        """INSERT INTO test_mode_audit_events
                               (receipt_id, event_type, reason_code)
                               VALUES (%s, 'receipt_unresolved', 'retry_exhausted')""",
                        (row[0],),
                    )
                rows = connection.execute(
                    """
                    SELECT receipt_id
                      FROM test_mode_receipts
                     WHERE attempt_count < 5
                       AND environment=%s AND account_fingerprint=%s
                       AND evidence_source=%s
                       AND (
                           (processing_state IN ('received', 'unresolved_retryable')
                            AND next_attempt_at <= clock_timestamp())
                           OR (processing_state='processing'
                               AND lease_expires_at <= clock_timestamp())
                       )
                     ORDER BY next_attempt_at, received_at, receipt_id
                     FOR UPDATE SKIP LOCKED
                     LIMIT %s
                    """,
                    (*self.scope, bounded),
                ).fetchall()
                if not rows:
                    return []
                ids = [row[0] for row in rows]
                claimed = connection.execute(
                    """
                    UPDATE test_mode_receipts
                       SET processing_state='processing', attempt_count=attempt_count+1,
                           lease_token=%s,
                           lease_expires_at=clock_timestamp()+interval '60 seconds',
                           row_version=row_version+1, last_error_code=NULL
                     WHERE receipt_id = ANY(%s)
                       AND environment=%s AND account_fingerprint=%s
                       AND evidence_source=%s
                    RETURNING receipt_id, environment, account_fingerprint,
                              evidence_source, payment_id,
                              order_id, entity_status, amount, currency,
                              provider_entity_created_at, attempt_count, lease_token,
                              row_version
                    """,
                    (lease_token, ids, *self.scope),
                ).fetchall()
                return [Claim(*row) for row in claimed]

    @staticmethod
    def _advisory_key(parts: tuple[str, ...]) -> int:
        digest = sha256("\x1f".join(parts).encode()).digest()[:8]
        return int.from_bytes(digest, "big", signed=True)

    @staticmethod
    def _is_no_change(existing_status: str, incoming_status: str) -> bool:
        precedence = {"authorized": 1, "failed": 2, "captured": 3}
        return precedence[incoming_status] <= precedence[existing_status]

    def apply_snapshot(self, claim: Claim, snapshot: dict) -> str:
        if not self._claim_in_scope(claim):
            raise StaleLease
        with self._connect() as connection:
            with connection.transaction():
                for kind, identity in (("order", claim.order_id), ("payment", claim.payment_id)):
                    if identity:
                        connection.execute(
                            "SELECT pg_advisory_xact_lock(%s)",
                            (self._advisory_key((claim.environment,
                                                claim.account_fingerprint,
                                                kind, identity)),),
                        )
                receipt = connection.execute(
                    """SELECT processing_state, lease_token, row_version,
                               lease_expires_at > clock_timestamp()
                         FROM test_mode_receipts
                        WHERE receipt_id=%s AND environment=%s
                          AND account_fingerprint=%s AND evidence_source=%s
                        FOR UPDATE""",
                    (claim.receipt_id, *self.scope),
                ).fetchone()
                if receipt != (
                    "processing", claim.lease_token, claim.row_version, True
                ):
                    raise StaleLease
                existing = connection.execute(
                    """SELECT status FROM test_mode_entity_states
                         WHERE environment=%s AND account_fingerprint=%s AND payment_id=%s
                         FOR UPDATE""",
                    (claim.environment, claim.account_fingerprint, claim.payment_id),
                ).fetchone()
                no_change = existing is not None and self._is_no_change(existing[0], snapshot["status"])
                if not no_change:
                    connection.execute(
                        """
                        INSERT INTO test_mode_entity_states (
                            environment, account_fingerprint, payment_id, order_id,
                            status, amount, currency, source_event_id, source_time
                        ) SELECT environment, account_fingerprint, payment_id, order_id,
                                 %s, %s, %s, event_id, %s
                            FROM test_mode_receipts
                           WHERE receipt_id=%s AND environment=%s
                             AND account_fingerprint=%s AND evidence_source=%s
                        ON CONFLICT (environment, account_fingerprint, payment_id)
                        DO UPDATE SET order_id=EXCLUDED.order_id, status=EXCLUDED.status,
                                      amount=EXCLUDED.amount, currency=EXCLUDED.currency,
                                      source_event_id=EXCLUDED.source_event_id,
                                      source_time=EXCLUDED.source_time,
                                      updated_at=clock_timestamp(),
                                      row_version=test_mode_entity_states.row_version+1
                        """,
                        (snapshot["status"], snapshot.get("amount"), snapshot.get("currency"),
                         snapshot.get("created_at"), claim.receipt_id, *self.scope),
                    )
                state = "evaluated_no_change" if no_change else "applied"
                reason = "non_regressing_state" if no_change else "provider_snapshot_applied"
                updated = connection.execute(
                    """UPDATE test_mode_receipts
                          SET processing_state=%s, lease_token=NULL, lease_expires_at=NULL,
                              next_attempt_at=clock_timestamp(), last_error_code=NULL,
                              row_version=row_version+1
                        WHERE receipt_id=%s AND environment=%s
                          AND account_fingerprint=%s AND evidence_source=%s
                          AND processing_state='processing' AND lease_token=%s
                          AND row_version=%s
                          AND lease_expires_at > clock_timestamp()""",
                    (state, claim.receipt_id, *self.scope,
                     claim.lease_token, claim.row_version),
                )
                if updated.rowcount != 1:
                    raise StaleLease
                connection.execute(
                    """INSERT INTO test_mode_audit_events
                           (receipt_id, event_type, reason_code)
                           VALUES (%s, 'receipt_evaluated', %s)""",
                    (claim.receipt_id, reason),
                )
                return state

    def mark_failure(self, claim: Claim, code: str, *, terminal: bool = False) -> None:
        if not self._claim_in_scope(claim):
            raise StaleLease
        delays = {1: 30, 2: 120, 3: 600, 4: 1800}
        final = terminal or claim.attempt_count >= 5
        state = "unresolved_terminal" if final else "unresolved_retryable"
        delay = delays.get(claim.attempt_count, 0)
        with self._connect() as connection:
            with connection.transaction():
                updated = connection.execute(
                    """
                    UPDATE test_mode_receipts
                       SET processing_state=%s, next_attempt_at=clock_timestamp()+(%s*interval '1 second'),
                           lease_token=NULL, lease_expires_at=NULL, last_error_code=%s,
                           row_version=row_version+1
                     WHERE receipt_id=%s AND processing_state='processing'
                       AND lease_token=%s AND row_version=%s
                       AND lease_expires_at > clock_timestamp()
                       AND environment=%s AND account_fingerprint=%s
                       AND evidence_source=%s
                    """,
                    (state, delay, code, claim.receipt_id,
                     claim.lease_token, claim.row_version, *self.scope),
                )
                if updated.rowcount != 1:
                    raise StaleLease
                connection.execute(
                    """INSERT INTO test_mode_audit_events
                           (receipt_id, event_type, reason_code)
                           VALUES (%s, 'receipt_unresolved', %s)""",
                    (claim.receipt_id, code),
                )
