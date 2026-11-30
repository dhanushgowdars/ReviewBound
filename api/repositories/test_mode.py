"""PostgreSQL primitives for the bounded Test Mode inbox and reducer."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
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
