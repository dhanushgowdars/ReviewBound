"""Stage 3: merchant data contract, version 1. Invented orders only. No database."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
from unittest import TestCase

from core import merchant_contract as contract
from core.merchant_contract import ContractError, validate_order

ROOT = Path(__file__).resolve().parents[1]
NOW = datetime(2026, 12, 25, 12, 0, tzinfo=timezone.utc)


def order(**changes):
    body = {
        "contract_version": "merchant-order-v1", "order_id": "order_Demo001",
        "updated_at": "2026-12-25T17:00:00+05:30", "amount": 249_900, "currency": "INR",
        "customer": {"customer_ref": "cust-42", "has_account": True, "order_count": 3,
                     "chargeback_count": 0},
        "items": [{"sku": "TEA-1", "name": "Assam tea, 500 g", "quantity": 2, "unit_amount": 124_950}],
        "billing_address": {"country": "IN", "postal_code": "570001", "city": "Mysuru"},
        "shipping_address": {"country": "AE", "postal_code": "00000", "city": "Dubai"},
        "fulfilment": {"state": "not_dispatched", "dispatch_by": "2026-12-27T18:00:00+05:30"},
        "notes": "Gift wrap, please.",
    }
    body.update(changes)
    return {key: value for key, value in body.items() if value is not ...}


class ContractTableTests(TestCase):
    def test_every_field_has_a_class_source_and_freshness_rule(self):
        for field in contract.FIELDS:
            with self.subTest(field=field.path):
                self.assertIn(field.klass, contract.CLASSES)
                self.assertIn(field.freshness, contract.FRESHNESS)
                self.assertRegex(field.source, r"^[a-z_]+$")
        self.assertEqual(set("ABCDE"), {field.klass for field in contract.FIELDS})

    def test_the_document_lists_exactly_the_fields_in_code(self):
        text = (ROOT / "docs/MERCHANT_DATA_CONTRACT.md").read_text(encoding="utf-8")
        rows = re.findall(r"^\| `([a-z0-9_.]+)` \| ([A-E]) \| `([a-z_]+)` \| `([a-z_]+)` \| (yes|no) \|",
                          text, re.MULTILINE)
        self.assertEqual(
            [(f.path, f.klass, f.source, f.freshness, "yes" if f.required else "no") for f in contract.FIELDS],
            rows)

    def test_the_order_body_keys_are_the_order_fields_of_the_table(self):
        top = {f.path.split(".")[1] for f in contract.FIELDS if f.path.startswith("order.")}
        self.assertEqual(top, contract.ORDER_KEYS)
        required = {f.path.split(".")[1] for f in contract.FIELDS if f.path.startswith("order.") and f.required}
        self.assertEqual(required, contract.REQUIRED_KEYS)

    def test_nothing_unavailable_or_merchant_scoped_can_be_sent(self):
        for field in contract.FIELDS:
            if field.klass in "ABE" or field.path.startswith(("merchant.", "derived.")):
                self.assertFalse(field.path.startswith("order."), field.path)


class ValidationTests(TestCase):
    def refused(self, code, field, body, now=NOW):
        with self.assertRaises(ContractError) as caught:
            validate_order(body, now)
        self.assertEqual((code, field), (caught.exception.code, caught.exception.field))
        return caught.exception

    def test_a_complete_order_is_kept_exactly(self):
        checked = validate_order(order(), NOW)
        self.assertEqual("2026-12-25T17:00:00+05:30", checked["updated_at"])
        self.assertEqual(order(), checked)
        self.assertEqual(contract.payload_sha256(checked), contract.payload_sha256(validate_order(order(), NOW)))

    def test_a_minimal_order_lists_what_is_missing_and_guesses_nothing(self):
        minimal = order(customer=..., items=..., billing_address=..., shipping_address=...,
                        fulfilment=..., notes=...)
        checked = validate_order(minimal, NOW)
        self.assertEqual({"contract_version", "order_id", "updated_at", "amount", "currency"}, set(checked))
        missing = contract.missing_facts(checked)
        for path in ("order.customer.customer_ref", "order.items", "order.billing_address",
                     "order.fulfilment.state", "order.notes", "razorpay.order_attempts", "payment.card"):
            self.assertIn(path, missing)
        self.assertNotIn("order.amount", missing)
        self.assertIsNone(contract.items_total_matches(checked))

    def test_null_means_absent(self):
        self.assertEqual(validate_order(order(notes=...), NOW), validate_order(order(notes=None), NOW))
        self.assertIn("order.notes", contract.missing_facts(validate_order(order(notes=None), NOW)))

    def test_required_fields(self):
        for key in sorted(contract.REQUIRED_KEYS):
            with self.subTest(key=key):
                self.refused("missing_field", key, order(**{key: ...}))
        self.refused("missing_field", "items[0].quantity",
                     order(items=[{"name": "Tea", "unit_amount": 1}]))
        self.refused("missing_field", "fulfilment.state", order(fulfilment={"dispatch_by": None}))

    def test_unknown_fields_and_merchant_ids_are_refused(self):
        self.refused("unknown_field", "merchant_id", order(merchant_id="someone-else"))
        self.refused("unknown_field", "customer.email", order(customer={"email": "a@b.test"}))
        self.refused("unknown_field", "shipping_address.line1",
                     order(shipping_address={"country": "IN", "line1": "12 Road"}))
        error = self.refused("unknown_field", "(unnamed)", order(**{"bad key; DROP": 1}))
        self.assertNotIn("DROP", str(error))

    def test_types_and_ranges(self):
        cases = [
            ("wrong_type", "amount", order(amount="2499")),
            ("wrong_type", "amount", order(amount=True)),
            ("wrong_type", "amount", order(amount=2499.0)),
            ("out_of_range", "amount", order(amount=-1)),
            ("out_of_range", "amount", order(amount=10**12 + 1)),
            ("invalid_format", "currency", order(currency="inr")),
            ("invalid_format", "order_id", order(order_id="pay_123")),
            ("invalid_format", "order_id", order(order_id="order_12-3")),
            ("wrong_type", "customer.has_account", order(customer={"has_account": 1})),
            ("out_of_range", "customer.order_count", order(customer={"order_count": -1})),
            ("out_of_range", "items", order(items=[])),
            ("out_of_range", "items", order(items=[{"name": "x", "quantity": 1, "unit_amount": 1}] * 101)),
            ("out_of_range", "items[0].quantity", order(items=[{"name": "x", "quantity": 0, "unit_amount": 1}])),
            ("invalid_format", "billing_address.country", order(billing_address={"country": "in"})),
            ("invalid_value", "fulfilment.state", order(fulfilment={"state": "lost"})),
            ("too_long", "notes", order(notes="x" * 2_001)),
            ("invalid_text", "notes", order(notes="   ")),
            ("invalid_text", "items[0].name", order(items=[{"name": " Tea", "quantity": 1, "unit_amount": 1}])),
            ("invalid_text", "customer.customer_ref", order(customer={"customer_ref": "a\x00b"})),
            ("unsupported_contract_version", "contract_version", order(contract_version="merchant-order-v2")),
            ("wrong_type", "", ["not", "an", "object"]),
        ]
        for code, field, body in cases:
            with self.subTest(code=code, field=field):
                self.refused(code, field, body)

    def test_times_need_an_offset_and_cannot_be_far_ahead(self):
        self.refused("time_without_offset", "updated_at", order(updated_at="2026-12-25T10:00:00"))
        self.refused("invalid_time", "updated_at", order(updated_at="yesterday"))
        ahead = (NOW + timedelta(minutes=6)).isoformat()
        self.refused("time_in_future", "updated_at", order(updated_at=ahead))
        validate_order(order(updated_at=(NOW + timedelta(minutes=4)).isoformat()), NOW)
        # A dispatch deadline may be in the future, but needs an offset.
        validate_order(order(fulfilment={"state": "not_dispatched", "dispatch_by": "2027-03-01T00:00:00+00:00"}), NOW)
        self.refused("time_without_offset", "fulfilment.dispatch_by",
                     order(fulfilment={"state": "not_dispatched", "dispatch_by": "2027-03-01T00:00:00"}))
        with self.assertRaises(ValueError):
            validate_order(order(), NOW.replace(tzinfo=None))

    def test_errors_never_repeat_the_sent_value(self):
        secret = "4111111111111111"
        for body in (order(currency=secret), order(customer={"customer_ref": secret + "!"}),
                     order(notes=secret + "\x07"), order(amount=secret)):
            with self.assertRaises(ContractError) as caught:
                validate_order(body, NOW)
            self.assertNotIn(secret, str(caught.exception))
            self.assertNotIn(secret, caught.exception.field)


class EvidenceTests(TestCase):
    def test_items_total_is_a_data_check_not_a_risk(self):
        self.assertTrue(contract.items_total_matches(validate_order(order(), NOW)))
        self.assertFalse(contract.items_total_matches(validate_order(order(amount=249_901), NOW)))

    def test_payment_comparison(self):
        checked = validate_order(order(), NOW)
        self.assertTrue(contract.payment_matches_order(checked, 249_900, "INR"))
        self.assertFalse(contract.payment_matches_order(checked, 249_900, "USD"))
        self.assertFalse(contract.payment_matches_order(checked, 100, "INR"))
        self.assertIsNone(contract.payment_matches_order(checked, None, "INR"))

    def test_ages_are_whole_seconds_and_never_negative(self):
        self.assertEqual(90, contract.age_seconds(NOW - timedelta(seconds=90.7), NOW))
        self.assertEqual(0, contract.age_seconds(NOW + timedelta(seconds=30), NOW))
        self.assertIsNone(contract.age_seconds(None, NOW))
