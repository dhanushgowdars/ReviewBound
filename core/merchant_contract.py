"""Merchant data contract, version 1 (FA-07, stage 3). A draft until the owner accepts it.

One table says, for every fact the merchant desk may use, where it comes from (class A to E, as
in the direction reconciliation, section 6.2), which system supplies it and how its freshness is
shown. `validate_order` checks one merchant order against the contract and returns its canonical
form. Nothing here scores, ranks or judges a payment: the behaviour rules are stage 4, and A0 and
N3 never see merchant data (D-016).

Errors carry a fixed code and the path of the field, never the value that was sent.
See docs/MERCHANT_DATA_CONTRACT.md.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
import hashlib
import json
import re
from typing import Any

CONTRACT_VERSION = "merchant-order-v1"

# Classes, from the direction reconciliation, section 6.2.
CLASSES = {
    "A": "in the Razorpay payment",
    "B": "another Razorpay API",
    "C": "the merchant's own system",
    "D": "derived by ReviewBound from records already received",
    "E": "not available",
}
# How freshness is shown. Ages are shown, never hidden. No fact is called fresh or stale by a
# threshold in version 1: a threshold would be a new rule for the owner to set.
FRESHNESS = {
    "payment_event": "age since the provider's payment time, else since the event was applied",
    "order_update": "age since the merchant's own updated_at for this order version",
    "at_read": "computed when read, from the records held at that moment",
    "not_collected": "not collected in this version; always listed as missing",
    "never": "not available; never filled in",
}


@dataclass(frozen=True)
class Field:
    path: str
    klass: str
    source: str
    freshness: str
    required: bool = False
    note: str = ""


FIELDS: tuple[Field, ...] = (
    # A: the Razorpay payment, received as a Test Mode webhook and kept by the existing adapter.
    Field("payment.payment_id", "A", "razorpay_test_mode_webhook", "payment_event", True),
    Field("payment.order_id", "A", "razorpay_test_mode_webhook", "payment_event",
          note="Links the payment to a registered order"),
    Field("payment.status", "A", "razorpay_test_mode_webhook", "payment_event", True,
          "authorized, captured or failed"),
    Field("payment.amount", "A", "razorpay_test_mode_webhook", "payment_event", note="Minor units"),
    Field("payment.currency", "A", "razorpay_test_mode_webhook", "payment_event"),
    Field("payment.method", "A", "razorpay_payment", "not_collected",
          note="In the payment record. Not kept by the adapter in this version"),
    Field("payment.card", "A", "razorpay_payment", "not_collected",
          note="Network, type, issuer, last 4, international. Card payments only"),
    Field("payment.failure", "A", "razorpay_payment", "not_collected", note="Failed payments"),
    Field("payment.contact", "A", "razorpay_payment", "not_collected",
          note="Email and phone can be shared, mistyped or changed"),
    # B: other Razorpay APIs. Not fetched in this version.
    Field("razorpay.order_attempts", "B", "razorpay_orders_api", "not_collected",
          note="Authorised and failed attempts on the order"),
    Field("razorpay.refunds", "B", "razorpay_refunds_api", "not_collected"),
    Field("razorpay.disputes", "B", "razorpay_disputes_api", "not_collected"),
    # Set by the server, never by a request.
    Field("merchant.scope", "D", "server_configuration", "at_read", True,
          "The Test Mode account the server is configured for. A request cannot name one"),
    # C: the merchant's order, sent to POST /merchant/orders.
    Field("order.contract_version", "C", "merchant_order_api", "order_update", True),
    Field("order.order_id", "C", "merchant_order_api", "order_update", True,
          "The Razorpay order_id of this order"),
    Field("order.updated_at", "C", "merchant_order_api", "order_update", True,
          "When the merchant's system last changed this order"),
    Field("order.amount", "C", "merchant_order_api", "order_update", True, "Minor units"),
    Field("order.currency", "C", "merchant_order_api", "order_update", True),
    Field("order.customer.customer_ref", "C", "merchant_order_api", "order_update",
          note="The merchant's own customer reference. Razorpay does not guarantee one"),
    Field("order.customer.has_account", "C", "merchant_order_api", "order_update"),
    Field("order.customer.order_count", "C", "merchant_order_api", "order_update",
          note="Earlier orders, as the merchant counts them"),
    Field("order.customer.chargeback_count", "C", "merchant_order_api", "order_update"),
    Field("order.items", "C", "merchant_order_api", "order_update"),
    Field("order.billing_address", "C", "merchant_order_api", "order_update",
          note="Country, postal code and city only"),
    Field("order.shipping_address", "C", "merchant_order_api", "order_update",
          note="Country, postal code and city only"),
    Field("order.fulfilment.state", "C", "merchant_order_api", "order_update"),
    Field("order.fulfilment.dispatch_by", "C", "merchant_order_api", "order_update"),
    Field("order.notes", "C", "merchant_order_api", "order_update",
          note="Order notes and customer messages, for the case assistant"),
    # D: derived from records already received.
    Field("derived.order_payment_link", "D", "reviewbound", "at_read",
          note="Payments whose order_id equals the order's"),
    Field("derived.items_total_matches", "D", "reviewbound", "at_read",
          note="Sum of quantity times unit amount against the order amount. A data problem, not a risk"),
    Field("derived.payment_amount_matches", "D", "reviewbound", "at_read",
          note="Order amount and currency against each linked payment. A data problem first"),
    Field("derived.missing_fields", "D", "reviewbound", "at_read"),
    # E: not available.
    Field("unavailable.device_ip_3ds", "E", "none", "never",
          note="Not in the standard payment record"),
    Field("unavailable.stable_card_identity", "E", "none", "never",
          note="card_id or last 4 is not assumed to identify a card"),
)

assert len({field.path for field in FIELDS}) == len(FIELDS)
assert all(field.klass in CLASSES and field.freshness in FRESHNESS for field in FIELDS)

# Optional order facts, reported as missing when absent. Required ones are never missing.
OPTIONAL_ORDER_FACTS = tuple(
    field.path.removeprefix("order.") for field in FIELDS
    if field.path.startswith("order.") and not field.required)
NOT_COLLECTED = tuple(field.path for field in FIELDS if field.freshness == "not_collected")

# ---- limits --------------------------------------------------------------------------------

ORDER_ID = re.compile(r"order_[A-Za-z0-9]{1,64}")
REFERENCE = re.compile(r"[A-Za-z0-9._:-]{1,64}")
CURRENCY = re.compile(r"[A-Z]{3}")
COUNTRY = re.compile(r"[A-Z]{2}")
FULFILMENT_STATES = ("not_dispatched", "dispatched", "delivered", "cancelled")
MAX_AMOUNT = 10**12            # Minor units. Far above any single order.
MAX_COUNT = 10**6
MAX_ITEMS = 100
MAX_QUANTITY = 10_000
MAX_NOTES = 2_000
MAX_NAME = 200
MAX_CITY = 100
MAX_POSTAL = 16
MAX_FUTURE = timedelta(minutes=5)  # A later updated_at would block every honest update.
MAX_BODY_BYTES = 65_536
KEY = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")
CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")

ORDER_KEYS = {"contract_version", "order_id", "updated_at", "amount", "currency", "customer",
              "items", "billing_address", "shipping_address", "fulfilment", "notes"}
REQUIRED_KEYS = {"contract_version", "order_id", "updated_at", "amount", "currency"}
CUSTOMER_KEYS = {"customer_ref", "has_account", "order_count", "chargeback_count"}
ITEM_KEYS = {"sku", "name", "quantity", "unit_amount"}
REQUIRED_ITEM_KEYS = {"name", "quantity", "unit_amount"}
ADDRESS_KEYS = {"country", "postal_code", "city"}
FULFILMENT_KEYS = {"state", "dispatch_by"}


class ContractError(ValueError):
    """A fixed code and a field path. The sent value is never repeated."""

    def __init__(self, code: str, field: str):
        super().__init__(f"{code}: {field}")
        self.code, self.field = code, field


def _object(value: object, path: str, allowed: set[str], required: set[str] = frozenset()) -> dict:
    if not isinstance(value, dict):
        raise ContractError("wrong_type", path)
    for key in value:
        if key not in allowed:
            name = key if isinstance(key, str) and KEY.fullmatch(key) else "(unnamed)"
            raise ContractError("unknown_field", f"{path}.{name}" if path else name)
    for key in sorted(required):
        if key not in value or value[key] is None:
            raise ContractError("missing_field", f"{path}.{key}" if path else key)
    return value


def _text(value: object, path: str, limit: int, pattern: re.Pattern | None = None) -> str:
    if not isinstance(value, str):
        raise ContractError("wrong_type", path)
    if CONTROL.search(value) or value != value.strip() or not value:
        raise ContractError("invalid_text", path)
    if len(value) > limit:
        raise ContractError("too_long", path)
    if pattern is not None and not pattern.fullmatch(value):
        raise ContractError("invalid_format", path)
    return value


def _whole(value: object, path: str, low: int, high: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ContractError("wrong_type", path)
    if not low <= value <= high:
        raise ContractError("out_of_range", path)
    return value


def _time(value: object, path: str, now: datetime) -> str:
    if not isinstance(value, str) or len(value) > 40:
        raise ContractError("wrong_type", path)
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        raise ContractError("invalid_time", path) from None
    if moment.tzinfo is None:
        raise ContractError("time_without_offset", path)
    if moment - now > MAX_FUTURE:
        raise ContractError("time_in_future", path)
    return moment.isoformat()


def _optional(source: Mapping[str, Any], key: str) -> bool:
    return key in source and source[key] is not None


def _address(value: object, path: str) -> dict:
    data = _object(value, path, ADDRESS_KEYS, {"country"})
    address = {"country": _text(data["country"], f"{path}.country", 2, COUNTRY)}
    if _optional(data, "postal_code"):
        address["postal_code"] = _text(data["postal_code"], f"{path}.postal_code", MAX_POSTAL)
    if _optional(data, "city"):
        address["city"] = _text(data["city"], f"{path}.city", MAX_CITY)
    return address


def validate_order(body: object, now: datetime) -> dict[str, Any]:
    """Check one order against version 1 and return its canonical form.

    `now` is the server's own clock, with a time zone. Missing optional facts stay missing:
    nothing is filled in or guessed. Absent and null mean the same.
    """
    if now.tzinfo is None:
        raise ValueError("now needs a time zone")
    data = _object(body, "", ORDER_KEYS, REQUIRED_KEYS)
    if data["contract_version"] != CONTRACT_VERSION:
        raise ContractError("unsupported_contract_version", "contract_version")
    order: dict[str, Any] = {
        "contract_version": CONTRACT_VERSION,
        "order_id": _text(data["order_id"], "order_id", 70, ORDER_ID),
        "updated_at": _time(data["updated_at"], "updated_at", now),
        "amount": _whole(data["amount"], "amount", 0, MAX_AMOUNT),
        "currency": _text(data["currency"], "currency", 3, CURRENCY),
    }
    if _optional(data, "customer"):
        raw = _object(data["customer"], "customer", CUSTOMER_KEYS)
        customer: dict[str, Any] = {}
        if _optional(raw, "customer_ref"):
            customer["customer_ref"] = _text(raw["customer_ref"], "customer.customer_ref", 64, REFERENCE)
        if _optional(raw, "has_account"):
            if not isinstance(raw["has_account"], bool):
                raise ContractError("wrong_type", "customer.has_account")
            customer["has_account"] = raw["has_account"]
        for key in ("order_count", "chargeback_count"):
            if _optional(raw, key):
                customer[key] = _whole(raw[key], f"customer.{key}", 0, MAX_COUNT)
        if customer:
            order["customer"] = customer
    if _optional(data, "items"):
        if not isinstance(data["items"], list):
            raise ContractError("wrong_type", "items")
        if not 1 <= len(data["items"]) <= MAX_ITEMS:
            raise ContractError("out_of_range", "items")
        items = []
        for i, raw in enumerate(data["items"]):
            path = f"items[{i}]"
            raw = _object(raw, path, ITEM_KEYS, REQUIRED_ITEM_KEYS)
            item = {"name": _text(raw["name"], f"{path}.name", MAX_NAME),
                    "quantity": _whole(raw["quantity"], f"{path}.quantity", 1, MAX_QUANTITY),
                    "unit_amount": _whole(raw["unit_amount"], f"{path}.unit_amount", 0, MAX_AMOUNT)}
            if _optional(raw, "sku"):
                item["sku"] = _text(raw["sku"], f"{path}.sku", 64, REFERENCE)
            items.append(item)
        order["items"] = items
    for key in ("billing_address", "shipping_address"):
        if _optional(data, key):
            order[key] = _address(data[key], key)
    if _optional(data, "fulfilment"):
        raw = _object(data["fulfilment"], "fulfilment", FULFILMENT_KEYS, {"state"})
        if raw["state"] not in FULFILMENT_STATES:
            raise ContractError("invalid_value", "fulfilment.state")
        fulfilment = {"state": raw["state"]}
        if _optional(raw, "dispatch_by"):
            # A deadline may be in the future, so only its format is checked.
            fulfilment["dispatch_by"] = _time(raw["dispatch_by"], "fulfilment.dispatch_by",
                                              datetime.max.replace(tzinfo=now.tzinfo))
        order["fulfilment"] = fulfilment
    if _optional(data, "notes"):
        notes = data["notes"]
        if not isinstance(notes, str):
            raise ContractError("wrong_type", "notes")
        if CONTROL.search(notes) or not notes.strip():
            raise ContractError("invalid_text", "notes")
        if len(notes) > MAX_NOTES:
            raise ContractError("too_long", "notes")
        order["notes"] = notes
    return order


def canonical_bytes(order: Mapping[str, Any]) -> bytes:
    return json.dumps(order, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def payload_sha256(order: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_bytes(order)).hexdigest()


# ---- evidence: missing facts, data problems and ages --------------------------------------------

def missing_facts(order: Mapping[str, Any]) -> list[str]:
    """Optional order facts the merchant did not send, then facts this version does not collect."""
    missing = []
    for path in OPTIONAL_ORDER_FACTS:
        node: Any = order
        for part in path.split("."):
            node = node.get(part) if isinstance(node, Mapping) else None
        if node is None:
            missing.append(f"order.{path}")
    return missing + list(NOT_COLLECTED)


def items_total_matches(order: Mapping[str, Any]) -> bool | None:
    """None when no items were sent. A difference is a data problem, never a risk point."""
    items = order.get("items")
    if not items:
        return None
    return sum(item["quantity"] * item["unit_amount"] for item in items) == order["amount"]


def payment_matches_order(order: Mapping[str, Any], amount: int | None, currency: str | None) -> bool | None:
    """None when the payment has no amount or currency to compare."""
    if amount is None or currency is None:
        return None
    return amount == order["amount"] and currency == order["currency"]


def age_seconds(as_of: datetime | None, now: datetime) -> int | None:
    """Whole seconds, never negative. A time slightly ahead of the server clock reads as 0."""
    if as_of is None:
        return None
    return max(0, int((now - as_of).total_seconds()))
