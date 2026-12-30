"""Merchant orders: versioned storage and payment links, inside one server-set merchant scope."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from psycopg.types.json import Jsonb

from api.config import DatabaseSettings
from api.db import connect, merchant_connect
from api.repositories.test_mode import TestModeRepository
from core.merchant_contract import CONTRACT_VERSION, payload_sha256


class OrderVersionConflict(Exception):
    """Another version of this order already claims the same merchant updated_at."""


class OrderNotFound(Exception):
    pass


class PaymentNotFound(Exception):
    pass


@dataclass(frozen=True)
class Registration:
    order_id: str
    version: int
    current_version: int
    disposition: str  # registered, version_added, late_version or exact_duplicate
    received_at: datetime


class MerchantOrderRepository:
    def __init__(self, dsn: str | None = None, *, environment: str, account_fingerprint: str):
        if environment != "test":
            raise ValueError("merchant orders are Test Mode integration data only")
        self.dsn = dsn
        self.environment = environment
        self.account_fingerprint = account_fingerprint

    @property
    def scope(self) -> tuple[str, str]:
        return self.environment, self.account_fingerprint

    def _connect(self):
        return merchant_connect(self.dsn or DatabaseSettings.from_environment().url)

    def register(self, order: dict) -> Registration:
        """Save one validated order. Same content again changes nothing and says so."""
        order_id, digest = order["order_id"], payload_sha256(order)
        with self._connect() as connection, connection.transaction():
            # The same lock the Test Mode adapter takes for this order.
            connection.execute("SELECT pg_advisory_xact_lock(%s)", (
                TestModeRepository._advisory_key((*self.scope, "order", order_id)),))
            current = connection.execute(
                """SELECT o.current_version, v.facts_updated_at
                     FROM merchant_orders o
                     JOIN merchant_order_versions v
                       ON (v.environment, v.account_fingerprint, v.order_id, v.version)
                        = (o.environment, o.account_fingerprint, o.order_id, o.current_version)
                    WHERE (o.environment, o.account_fingerprint, o.order_id) = (%s, %s, %s)
                    FOR UPDATE OF o""",
                (*self.scope, order_id)).fetchone()
            if current is not None:
                same = connection.execute(
                    """SELECT version, received_at FROM merchant_order_versions
                        WHERE (environment, account_fingerprint, order_id, payload_sha256)
                            = (%s, %s, %s, %s)""",
                    (*self.scope, order_id, digest)).fetchone()
                if same is not None:
                    return Registration(order_id, same[0], current[0], "exact_duplicate", same[1])
                clash = connection.execute(
                    """SELECT 1 FROM merchant_order_versions
                        WHERE (environment, account_fingerprint, order_id) = (%s, %s, %s)
                          AND facts_updated_at = %s::timestamptz""",
                    (*self.scope, order_id, order["updated_at"])).fetchone()
                if clash is not None:
                    raise OrderVersionConflict
            else:
                connection.execute(
                    """INSERT INTO merchant_orders
                           (environment, account_fingerprint, order_id, current_version)
                       VALUES (%s, %s, %s, 1)""", (*self.scope, order_id))
            version = 1 if current is None else connection.execute(
                """SELECT max(version) + 1 FROM merchant_order_versions
                    WHERE (environment, account_fingerprint, order_id) = (%s, %s, %s)""",
                (*self.scope, order_id)).fetchone()[0]
            newer = current is None or datetime.fromisoformat(order["updated_at"]) > current[1]
            received_at = connection.execute(
                """INSERT INTO merchant_order_versions
                       (environment, account_fingerprint, order_id, version, contract_version,
                        facts_updated_at, payload, payload_sha256, became_current)
                   VALUES (%s, %s, %s, %s, %s, %s::timestamptz, %s, %s, %s)
                   RETURNING received_at""",
                (*self.scope, order_id, version, CONTRACT_VERSION, order["updated_at"], Jsonb(order),
                 digest, newer)).fetchone()[0]
            if current is not None and newer:
                connection.execute(
                    """UPDATE merchant_orders SET current_version = %s, row_version = row_version + 1
                        WHERE (environment, account_fingerprint, order_id) = (%s, %s, %s)""",
                    (version, *self.scope, order_id))
            disposition = ("registered" if current is None
                           else "version_added" if newer else "late_version")
            event = {"registered": "order_registered", "version_added": "order_version_added",
                     "late_version": "order_version_late"}[disposition]
            connection.execute(
                """INSERT INTO merchant_order_audit_events
                       (environment, account_fingerprint, order_id, version, event_type)
                   VALUES (%s, %s, %s, %s, %s)""", (*self.scope, order_id, version, event))
            return Registration(order_id, version, version if newer else current[0], disposition, received_at)

    def read_order(self, order_id: str) -> dict:
        with self._connect() as connection:
            now = connection.execute("SELECT clock_timestamp()").fetchone()[0]
            versions = connection.execute(
                """SELECT v.version, v.facts_updated_at, v.received_at, v.payload,
                          v.version = o.current_version
                     FROM merchant_order_versions v
                     JOIN merchant_orders o USING (environment, account_fingerprint, order_id)
                    WHERE (v.environment, v.account_fingerprint, v.order_id) = (%s, %s, %s)
                    ORDER BY v.version""", (*self.scope, order_id)).fetchall()
            if not versions:
                raise OrderNotFound
            payments = connection.execute(
                """SELECT payment_id, status, amount, currency, source_time, updated_at
                     FROM test_mode_entity_states
                    WHERE (environment, account_fingerprint, order_id) = (%s, %s, %s)
                    ORDER BY coalesce(source_time, updated_at), payment_id""",
                (*self.scope, order_id)).fetchall()
        return {"now": now, "versions": versions, "payments": payments}

    def read_payment(self, payment_id: str) -> dict:
        with self._connect() as connection:
            now = connection.execute("SELECT clock_timestamp()").fetchone()[0]
            payment = connection.execute(
                """SELECT payment_id, status, amount, currency, source_time, updated_at, order_id
                     FROM test_mode_entity_states
                    WHERE (environment, account_fingerprint, payment_id) = (%s, %s, %s)""",
                (*self.scope, payment_id)).fetchone()
            if payment is None:
                raise PaymentNotFound
            order = None
            if payment[6] is not None:
                order = connection.execute(
                    """SELECT o.current_version, v.facts_updated_at, v.payload
                         FROM merchant_orders o
                         JOIN merchant_order_versions v
                           ON (v.environment, v.account_fingerprint, v.order_id, v.version)
                            = (o.environment, o.account_fingerprint, o.order_id, o.current_version)
                        WHERE (o.environment, o.account_fingerprint, o.order_id) = (%s, %s, %s)""",
                    (*self.scope, payment[6])).fetchone()
        return {"now": now, "payment": payment, "order": order}
