"""Merchant order intake and the order and payment views, under merchant data contract version 1."""

from __future__ import annotations

from datetime import datetime, timezone

from api.config import TestModeSettings
from api.repositories.merchant_orders import MerchantOrderRepository
from core import merchant_contract as contract

DATA_LABEL = "Test Mode integration data. Never evidence of fraud-detection accuracy (D-021)"
PAYMENT_SOURCE = "razorpay_test_mode_webhook"
ORDER_SOURCE = "merchant_order_api"


class MerchantOrderService:
    """The merchant scope comes from the server's Test Mode settings, never from a request."""

    def __init__(self, dsn: str | None, settings: TestModeSettings):
        self.repository = MerchantOrderRepository(
            dsn, environment=settings.environment, account_fingerprint=settings.account_fingerprint)

    def register(self, body: object, now: datetime | None = None) -> dict:
        order = contract.validate_order(body, now or datetime.now(timezone.utc))
        saved = self.repository.register(order)
        return {"data_label": DATA_LABEL, "order_id": saved.order_id, "version": saved.version,
                "current_version": saved.current_version, "disposition": saved.disposition,
                "received_at": saved.received_at, "contract_version": contract.CONTRACT_VERSION}

    @staticmethod
    def _payment(row, now: datetime, order: dict | None) -> dict:
        payment_id, status, amount, currency, source_time, updated_at = row[:6]
        as_of = source_time or updated_at
        return {"payment_id": payment_id, "status": status, "amount": amount, "currency": currency,
                "source": PAYMENT_SOURCE, "as_of": as_of, "age_seconds": contract.age_seconds(as_of, now),
                "matches_order": None if order is None
                else contract.payment_matches_order(order, amount, currency)}

    def order_view(self, order_id: str) -> dict:
        found = self.repository.read_order(order_id)
        now, versions = found["now"], found["versions"]
        current = next(row for row in versions if row[4])
        order = current[3]
        payments = [self._payment(row, now, order) for row in found["payments"]]
        notices = []
        if not payments:
            notices.append("no_payment_received")  # Stays out of the queue (stage 5).
        if contract.items_total_matches(order) is False:
            notices.append("items_total_differs")
        if any(payment["matches_order"] is False for payment in payments):
            notices.append("payment_amount_differs")
        if any(not row[4] and row[1] < current[1] and row[0] > current[0] for row in versions):
            notices.append("late_version_kept")
        return {
            "data_label": DATA_LABEL, "contract_version": contract.CONTRACT_VERSION,
            "order_id": order_id,
            "current": {"version": current[0], "facts_updated_at": current[1], "received_at": current[2],
                        "source": ORDER_SOURCE, "age_seconds": contract.age_seconds(current[1], now),
                        "order": order},
            "versions": [{"version": row[0], "facts_updated_at": row[1], "received_at": row[2],
                          "current": row[4]} for row in versions],
            "payments": payments,
            "evidence": {"missing": contract.missing_facts(order), "notices": notices,
                         "items_total_matches": contract.items_total_matches(order)},
            "read_at": now,
        }

    def payment_view(self, payment_id: str) -> dict:
        found = self.repository.read_payment(payment_id)
        now, row, linked = found["now"], found["payment"], found["order"]
        order = linked[2] if linked else None
        notices = [] if linked else ["order_details_not_received"]
        payment = self._payment(row, now, order)
        if payment["matches_order"] is False:
            notices.append("payment_amount_differs")
        return {
            "data_label": DATA_LABEL, "payment": payment,
            "order": None if linked is None else {
                "order_id": order["order_id"], "current_version": linked[0],
                "facts_updated_at": linked[1], "age_seconds": contract.age_seconds(linked[1], now),
                "source": ORDER_SOURCE},
            "notices": notices, "read_at": now,
        }
