"""Raw-byte webhook intake and bounded explicit Test Mode recovery."""

from __future__ import annotations

from datetime import datetime, timezone
import hashlib
import hmac
import json
import re
from time import monotonic

from api.config import TestModeSettings
from api.providers.razorpay import ProviderError, ProviderTimeout, ProviderUnsafeResponse
from api.repositories.test_mode import Claim, Receipt, StaleLease, TestModeRepository


class InvalidSignature(Exception):
    pass


class InvalidWebhook(Exception):
    pass


class ReceiptDeadline(Exception):
    pass


class TestModeService:
    MAX_BODY_BYTES = 262_144
    EVENT_STATUS = {
        "payment.authorized": "authorized",
        "payment.captured": "captured",
        "payment.failed": "failed",
    }

    def __init__(self, dsn: str | None, settings: TestModeSettings, *, clock=monotonic):
        self.settings = settings
        self.repository = TestModeRepository(
            dsn,
            environment=settings.environment,
            account_fingerprint=settings.account_fingerprint,
            evidence_source=settings.evidence_source,
            connection_timeout_seconds=settings.connection_timeout_seconds,
        )
        self.clock = clock

    def list_evidence(self, *, limit: int, offset: int):
        return self.repository.list_evidence(limit=limit, offset=offset)

    def get_evidence(self, receipt_id):
        return self.repository.get_evidence(receipt_id)

    def append_note(self, receipt_id, note_text: str, idempotency_key: str):
        return self.repository.append_note(receipt_id, note_text, idempotency_key)

    def _verify(self, raw: bytes, signature: str | None) -> None:
        if not signature or not re.fullmatch(r"[0-9a-fA-F]{64}", signature):
            raise InvalidSignature
        expected = hmac.new(
            self.settings.webhook_secret.encode(), raw, hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(expected, signature.lower()):
            raise InvalidSignature

    @staticmethod
    def _timestamp(value) -> datetime | None:
        if value is None:
            return None
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise InvalidWebhook
        try:
            return datetime.fromtimestamp(value, timezone.utc)
        except (OverflowError, OSError, ValueError):
            raise InvalidWebhook from None

    def _normalize(self, raw: bytes, event_id: str | None) -> dict:
        if not event_id or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,255}", event_id):
            raise InvalidWebhook
        if not raw or len(raw) > self.MAX_BODY_BYTES:
            raise InvalidWebhook
        try:
            value = json.loads(raw)
            event_type = value["event"]
            entity = value["payload"]["payment"]["entity"]
        except (UnicodeDecodeError, json.JSONDecodeError, KeyError, TypeError):
            raise InvalidWebhook from None
        expected_status = self.EVENT_STATUS.get(event_type)
        if expected_status is None or not isinstance(entity, dict):
            raise InvalidWebhook
        payment_id = entity.get("id")
        order_id = entity.get("order_id")
        status = entity.get("status")
        amount = entity.get("amount")
        currency = entity.get("currency")
        if not isinstance(payment_id, str) or not re.fullmatch(r"pay_[A-Za-z0-9_.:-]{1,250}", payment_id):
            raise InvalidWebhook
        if order_id is not None and (not isinstance(order_id, str) or
                                     not re.fullmatch(r"order_[A-Za-z0-9_.:-]{1,248}", order_id)):
            raise InvalidWebhook
        if status != expected_status:
            raise InvalidWebhook
        if amount is not None and (isinstance(amount, bool) or not isinstance(amount, int) or amount < 0):
            raise InvalidWebhook
        if currency is not None and (not isinstance(currency, str) or
                                     not re.fullmatch(r"[A-Z]{3}", currency)):
            raise InvalidWebhook
        return {
            "environment": self.settings.environment,
            "evidence_source": self.settings.evidence_source,
            "account_fingerprint": self.settings.account_fingerprint,
            "event_id": event_id,
            "raw_body_sha256": hashlib.sha256(raw).hexdigest(),
            "event_type": event_type,
            "order_id": order_id,
            "payment_id": payment_id,
            "entity_status": status,
            "amount": amount,
            "currency": currency,
            "provider_event_created_at": self._timestamp(value.get("created_at")),
            "provider_entity_created_at": self._timestamp(entity.get("created_at")),
        }

    def receive(
        self,
        raw: bytes,
        signature: str | None,
        event_id: str | None,
        *,
        deadline: float | None = None,
    ) -> Receipt:
        started = self.clock()
        request_deadline = deadline or (
            started + self.settings.ingress_budget_seconds
        )
        self._verify(raw, signature)
        normalized = self._normalize(raw, event_id)
        remaining = request_deadline - self.clock()
        if remaining <= 0:
            raise ReceiptDeadline
        receipt, _created = self.repository.store_receipt(
            normalized, timeout_seconds=remaining
        )
        if self.clock() >= request_deadline:
            raise ReceiptDeadline
        return receipt

    @staticmethod
    def _validate_snapshot(claim: Claim, snapshot: dict) -> dict:
        required = {"id", "status", "account_fingerprint"}
        if not isinstance(snapshot, dict) or not required <= snapshot.keys():
            raise ProviderUnsafeResponse
        if snapshot["account_fingerprint"] != claim.account_fingerprint:
            raise ProviderUnsafeResponse
        if snapshot["id"] != claim.payment_id or snapshot.get("order_id") != claim.order_id:
            error = ProviderUnsafeResponse()
            error.code = "provider_identity_mismatch"
            raise error
        if snapshot["status"] not in {"authorized", "captured", "failed"}:
            raise ProviderUnsafeResponse
        if snapshot.get("amount") != claim.amount or snapshot.get("currency") != claim.currency:
            error = ProviderUnsafeResponse()
            error.code = "provider_entity_mismatch"
            raise error
        normalized = dict(snapshot)
        try:
            normalized["created_at"] = TestModeService._timestamp(snapshot.get("created_at"))
        except InvalidWebhook as error:
            raise ProviderUnsafeResponse from error
        return normalized

    def reconcile(self, client, *, limit: int = 100) -> dict[str, int]:
        counts = {"claimed": 0, "applied": 0, "evaluated_no_change": 0,
                  "retryable": 0, "terminal": 0, "stale": 0}
        bounded = max(1, min(limit, 100))

        def finalize_failure(claim, code, *, terminal=False):
            try:
                self.repository.mark_failure(claim, code, terminal=terminal)
            except StaleLease:
                counts["stale"] += 1
                return
            counts[
                "terminal" if terminal or claim.attempt_count >= 5 else "retryable"
            ] += 1

        for _index in range(bounded):
            claims = self.repository.claim_due(limit=1)
            if not claims:
                break
            claim = claims[0]
            counts["claimed"] += 1
            try:
                snapshot = client.fetch_payment(claim.payment_id)
                normalized = self._validate_snapshot(claim, snapshot)
                state = self.repository.apply_snapshot(claim, normalized)
                counts[state] += 1
            except StaleLease:
                counts["stale"] += 1
            except ProviderError as error:
                finalize_failure(
                    claim,
                    getattr(error, "code", "provider_unavailable"),
                    terminal=getattr(error, "terminal", False),
                )
            except TimeoutError:
                finalize_failure(claim, "provider_timeout")
            except Exception:
                finalize_failure(claim, "provider_unavailable")
        return counts
