"""Typed answers of the merchant order routes. Merchant data contract version 1, a draft."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class _Answer(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class OrderRegistration(_Answer):
    data_label: str
    contract_version: Literal["merchant-order-v1"]
    order_id: str
    version: int
    current_version: int
    disposition: Literal["registered", "version_added", "late_version", "exact_duplicate"]
    received_at: datetime


class PaymentFacts(_Answer):
    payment_id: str
    status: Literal["authorized", "captured", "failed"]
    amount: int | None
    currency: str | None
    source: Literal["razorpay_test_mode_webhook"]
    as_of: datetime
    age_seconds: int
    matches_order: bool | None


class CurrentOrder(_Answer):
    version: int
    facts_updated_at: datetime
    received_at: datetime
    source: Literal["merchant_order_api"]
    age_seconds: int
    order: dict[str, Any]


class OrderVersion(_Answer):
    version: int
    facts_updated_at: datetime
    received_at: datetime
    current: bool


class OrderEvidence(_Answer):
    missing: list[str]
    notices: list[Literal["no_payment_received", "items_total_differs", "payment_amount_differs",
                          "late_version_kept"]]
    items_total_matches: bool | None


class OrderView(_Answer):
    data_label: str
    contract_version: Literal["merchant-order-v1"]
    order_id: str
    current: CurrentOrder
    versions: list[OrderVersion]
    payments: list[PaymentFacts]
    evidence: OrderEvidence
    read_at: datetime


class LinkedOrder(_Answer):
    order_id: str
    current_version: int
    facts_updated_at: datetime
    age_seconds: int
    source: Literal["merchant_order_api"]


class PaymentView(_Answer):
    data_label: str
    payment: PaymentFacts
    order: LinkedOrder | None
    notices: list[Literal["order_details_not_received", "payment_amount_differs"]]
    read_at: datetime


class MerchantError(_Answer):
    detail: str
    code: str
    field: str | None = None
