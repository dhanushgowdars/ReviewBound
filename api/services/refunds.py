"""Stage 7: propose and confirm a full Test Mode refund. Nothing is sent (FA-16, reconciliation 6.5).

Every check reads the facts again under the order's lock: captured, not dispatched, cancelled by a
recorded decision, not disputed, amounts agree, and no other refund for the payment. A person
proposes, then confirms by repeating the exact amount and currency with the one-time token within
ten minutes. The refund is saved with its retry-safe key before any sending, and sending stays
locked. Test Mode integration data only (D-021); never evidence of detection accuracy.
"""

from __future__ import annotations

from uuid import UUID, uuid4

from api.config import TestModeSettings
from api.repositories.merchant_orders import PaymentNotFound
from api.repositories.review_desk import ReviewDeskRepository
from api.services.review_desk import DATA_LABEL, REVIEWER, DeskRefused, _body, _text
from core import refunds as rf

INTENT_FIELDS = ("intent_id", "order_id", "payment_id", "amount", "currency", "state", "proposed_by",
                 "proposed_at", "confirm_by", "confirmed_by", "confirmed_at")


class RefundService:
    def __init__(self, dsn: str | None, settings: TestModeSettings):
        self.environment = settings.environment
        self.repository = ReviewDeskRepository(
            dsn, environment=settings.environment, account_fingerprint=settings.account_fingerprint)

    @property
    def scope(self):
        return self.repository.scope

    def _facts(self, connection, payment_id: str) -> dict:
        row = connection.execute(
            """SELECT p.order_id, p.status, p.amount, p.currency, v.payload
                 FROM test_mode_entity_states p
                 LEFT JOIN merchant_orders o USING (environment, account_fingerprint, order_id)
                 LEFT JOIN merchant_order_versions v
                   ON (v.environment, v.account_fingerprint, v.order_id, v.version)
                    = (o.environment, o.account_fingerprint, o.order_id, o.current_version)
                WHERE (p.environment, p.account_fingerprint, p.payment_id) = (%s, %s, %s)""",
            (*self.scope, payment_id)).fetchone()
        if row is None:
            raise PaymentNotFound
        order_id, status, amount, currency, order = row
        if order is None:
            raise DeskRefused(409, "order_not_registered", "this payment has no registered order")
        last = connection.execute(
            """SELECT action FROM merchant_review_decisions
                WHERE (environment, account_fingerprint, order_id) = (%s, %s, %s)
                ORDER BY decision_id DESC LIMIT 1""", (*self.scope, order_id)).fetchone()
        outcome = self.repository.current_outcome(connection, payment_id)
        open_refund = connection.execute(
            """SELECT 1 FROM merchant_refund_intents
                WHERE (environment, account_fingerprint, payment_id) = (%s, %s, %s)
                  AND state NOT IN ('expired', 'failed')""", (*self.scope, payment_id)).fetchone() is not None
        return {"order_id": order_id, "status": status, "amount": amount, "currency": currency,
                "order": order, "last_decision": last[0] if last else None, "outcome": outcome,
                "open_refund": open_refund}

    def _eligibility(self, facts: dict, *, ignore_open: bool = False) -> rf.Eligibility:
        order = facts["order"]
        return rf.eligibility(
            environment=self.environment, payment_status=facts["status"], payment_amount=facts["amount"],
            order_amount=order["amount"] if facts["currency"] == order["currency"] else None,
            fulfilment_state=(order.get("fulfilment") or {}).get("state"), last_decision=facts["last_decision"],
            outcome=facts["outcome"], open_refund=facts["open_refund"] and not ignore_open)

    def _lock(self, connection, order_id: str, payment_id: str) -> None:
        self.repository.lock_order(connection, order_id)
        self.repository.lock_payment(connection, payment_id)

    def _view(self, row) -> dict:
        intent = dict(zip(INTENT_FIELDS, row))
        return {"data_label": DATA_LABEL, **intent, "fee_warning": rf.FEE_WARNING,
                "sent": False, "note": rf.NOT_SENT if intent["state"] == "confirmed"
                else "Proposed only. Nothing is sent."}

    def _intent(self, connection, intent_id: int, *, lock: bool = False):
        return connection.execute(
            f"""SELECT {', '.join(INTENT_FIELDS)}, confirm_token, confirm_by > clock_timestamp()
                  FROM merchant_refund_intents
                 WHERE (environment, account_fingerprint, intent_id) = (%s, %s, %s)
                 {'FOR UPDATE' if lock else ''}""", (*self.scope, intent_id)).fetchone()

    # ---- the two steps -----------------------------------------------------------------------

    def propose(self, payment_id: str, body: object) -> dict:
        data = _body(body, {"reviewer"})
        reviewer = _text(data, "reviewer", 64, REVIEWER)
        with self.repository.connect() as connection, connection.transaction():
            facts = self._facts(connection, payment_id)
            self._lock(connection, facts["order_id"], payment_id)
            facts = self._facts(connection, payment_id)  # Read again under the locks.
            connection.execute(
                """UPDATE merchant_refund_intents SET state = 'expired'
                    WHERE (environment, account_fingerprint, payment_id) = (%s, %s, %s)
                      AND state = 'proposed' AND confirm_by <= clock_timestamp()""", (*self.scope, payment_id))
            facts["open_refund"] = connection.execute(
                """SELECT 1 FROM merchant_refund_intents
                    WHERE (environment, account_fingerprint, payment_id) = (%s, %s, %s)
                      AND state NOT IN ('expired', 'failed')""", (*self.scope, payment_id)).fetchone() is not None
            check = self._eligibility(facts)
            if not check.eligible:
                raise DeskRefused(409, "refund_not_allowed", "refund not allowed: " + ", ".join(check.reasons))
            row = connection.execute(
                f"""INSERT INTO merchant_refund_intents
                        (environment, account_fingerprint, order_id, payment_id, amount, currency,
                         idempotency_key, state, proposed_by, confirm_token, confirm_by)
                    SELECT %s, %s, %s, %s, %s, %s, %s, 'proposed', %s, %s,
                           clock_timestamp() + make_interval(mins => %s)
                    RETURNING {', '.join(INTENT_FIELDS)}, confirm_token""",
                (*self.scope, facts["order_id"], payment_id, facts["amount"], facts["currency"],
                 rf.idempotency_key(self.scope[1], payment_id), reviewer, uuid4(), rf.CONFIRM_MINUTES)).fetchone()
            connection.execute("INSERT INTO merchant_refund_events (intent_id, from_state, to_state, actor) "
                               "VALUES (%s, NULL, 'proposed', %s)", (row[0], reviewer))
            return {**self._view(row[:-1]), "confirm_token": str(row[-1]),
                    "to_confirm": "Repeat the amount and currency exactly, with this token, within 10 minutes."}

    def confirm(self, intent_id: int, body: object) -> dict:
        data = _body(body, {"reviewer", "confirm_token", "amount", "currency"})
        reviewer = _text(data, "reviewer", 64, REVIEWER)
        try:
            token = UUID(str(data.get("confirm_token")))
        except ValueError:
            raise DeskRefused(422, "invalid_confirm_token", "confirm_token is missing or not valid") from None
        with self.repository.connect() as connection:
            with connection.transaction():
                expired = self._confirm_or_expire(connection, intent_id, token, reviewer, data)
            if isinstance(expired, dict):
                return expired
        # The expiry is saved before the refusal, so a late confirmation leaves a clear record.
        raise DeskRefused(409, "confirmation_expired", "the 10 minutes to confirm have passed. Propose again")

    def _confirm_or_expire(self, connection, intent_id: int, token: UUID, reviewer: str, data: dict):
        row = self._intent(connection, intent_id)
        if row is None or row[-2] != token:
            raise DeskRefused(404, "refund_not_found", "refund not found")
        self._lock(connection, row[1], row[2])
        row = self._intent(connection, intent_id, lock=True)
        intent = dict(zip(INTENT_FIELDS, row))
        if intent["state"] == "confirmed" and intent["confirmed_by"] == reviewer:
            return self._view(row[:len(INTENT_FIELDS)])  # The same confirmation again changes nothing.
        if intent["state"] != "proposed":
            raise DeskRefused(409, "refund_not_proposed", "this refund is not waiting for confirmation")
        if not row[-1]:
            connection.execute("UPDATE merchant_refund_intents SET state = 'expired' WHERE intent_id = %s",
                               (intent_id,))
            connection.execute("INSERT INTO merchant_refund_events (intent_id, from_state, to_state, actor) "
                               "VALUES (%s, 'proposed', 'expired', 'reviewbound')", (intent_id,))
            return None
        if data.get("amount") != intent["amount"] or data.get("currency") != intent["currency"]:
            raise DeskRefused(409, "amount_not_repeated", "repeat the exact amount and currency to confirm")
        check = self._eligibility(self._facts(connection, intent["payment_id"]), ignore_open=True)
        if not check.eligible:
            raise DeskRefused(409, "refund_not_allowed", "refund not allowed: " + ", ".join(check.reasons))
        updated = connection.execute(
            f"""UPDATE merchant_refund_intents
                   SET state = 'confirmed', confirmed_by = %s, confirmed_at = clock_timestamp()
                 WHERE intent_id = %s RETURNING {', '.join(INTENT_FIELDS)}""", (reviewer, intent_id)).fetchone()
        connection.execute("INSERT INTO merchant_refund_events (intent_id, from_state, to_state, actor) "
                           "VALUES (%s, 'proposed', 'confirmed', %s)", (intent_id, reviewer))
        return self._view(updated)

    def read(self, intent_id: int) -> dict:
        with self.repository.connect() as connection:
            row = self._intent(connection, intent_id)
        if row is None:
            raise DeskRefused(404, "refund_not_found", "refund not found")
        return self._view(row[:len(INTENT_FIELDS)])

    def send(self, intent_id: int) -> None:
        """There is no sending in this release. The lock in core.refunds says why."""
        rf.check_move("confirmed", "sent")
