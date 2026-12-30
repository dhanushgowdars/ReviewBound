"""Stage 7: Test Mode refund checks, human confirmation and reconciliation (FA-16). Nothing is sent.

Reconciliation 6.5: proposed, then confirmed by a person, then sent, then processed, failed or
unknown. In this release a refund can be proposed and confirmed, never sent: sending waits for the
owner's Test Mode refund check (LC-7) and a separate approval, recorded by setting
`REFUND_SENDING_APPROVED`. Full refunds only. One refund per payment, with one retry-safe key.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import hashlib

REFUND_SENDING_APPROVED = False   # Set only after LC-7 passes and the owner approves, in its own commit.
STATES = ("proposed", "expired", "confirmed", "sent", "processed", "failed", "unknown")
MOVES = {
    "proposed": ("confirmed", "expired"),
    "confirmed": ("sent",),
    "sent": ("processed", "failed", "unknown"),
    "unknown": ("processed", "failed"),
    "expired": (), "processed": (), "failed": (),
}
OPEN_STATES = ("proposed", "confirmed", "sent", "unknown", "processed")   # Block a second refund.
CONFIRM_MINUTES = 10
FEE_WARNING = "Razorpay's fee and GST on this payment are not returned when it is refunded."
NOT_SENT = ("Confirmed and saved. Not sent: refunds stay locked until the Test Mode refund check (LC-7) "
            "and the owner's approval.")
UNREFUNDABLE_OUTCOMES = ("fraud_dispute", "other_dispute", "dispute_won", "dispute_lost", "dispute_closed")


class RefundRefused(ValueError):
    """A fixed reason, never a value from an order or a provider."""


@dataclass(frozen=True)
class Eligibility:
    eligible: bool
    reasons: tuple[str, ...]          # Fixed codes for every rule that fails.


def eligibility(*, environment: str, payment_status: str | None, payment_amount: int | None,
                order_amount: int | None, fulfilment_state: str | None, last_decision: str | None,
                outcome: str, open_refund: bool) -> Eligibility:
    """Every condition of reconciliation 6.5, step 1, checked on facts read just now."""
    reasons = []
    if environment != "test":
        reasons.append("not_test_mode")
    if payment_status != "captured":
        reasons.append("payment_not_captured")
    if payment_amount is None or payment_amount <= 0:
        reasons.append("payment_amount_unknown")
    elif order_amount is not None and payment_amount != order_amount:
        reasons.append("payment_amount_differs")     # A data problem first, as in stage 5.
    if fulfilment_state in ("dispatched", "delivered"):
        reasons.append("already_dispatched")
    if last_decision != "cancel":
        reasons.append("order_not_cancelled")
    if outcome in UNREFUNDABLE_OUTCOMES:
        reasons.append("disputed")
    if open_refund:
        reasons.append("refund_already_exists")
    return Eligibility(not reasons, tuple(reasons))


def idempotency_key(account_fingerprint: str, payment_id: str) -> str:
    """One key per payment, so a retry can never make a second refund (`X-Refund-Idempotency`)."""
    return hashlib.sha256(f"reviewbound-refund-v1|{account_fingerprint}|{payment_id}|full".encode()).hexdigest()[:40]


def check_move(current: str, new: str) -> None:
    if new not in MOVES.get(current, ()):
        raise RefundRefused("this refund cannot move to that state")
    if new == "sent" and not REFUND_SENDING_APPROVED:
        raise RefundRefused("refund sending is locked until LC-7 and the owner's approval")


def reconcile(intent: Mapping[str, object], observed: Mapping[str, object] | None) -> dict[str, object]:
    """Compare a saved refund with what the provider reports. Never invents a provider answer.

    `observed` is a provider refund record (status, amount, currency, payment_id), or None when
    none was found. A refund that was never sent cannot be processed, whatever is reported.
    """
    state = intent["state"]
    if observed is None:
        if state in ("sent", "unknown"):
            return {"result": "not_found_yet", "next_state": "unknown"}
        return {"result": "nothing_to_compare", "next_state": state}
    if state in ("proposed", "expired", "confirmed"):
        return {"result": "provider_refund_without_send", "next_state": state, "warning": True}
    same = (observed.get("payment_id") == intent["payment_id"] and observed.get("amount") == intent["amount"]
            and observed.get("currency") == intent["currency"])
    if not same:
        return {"result": "mismatch", "next_state": state, "warning": True}
    status = observed.get("status")
    if status == "processed":
        return {"result": "matched", "next_state": "processed"}
    if status == "failed":
        return {"result": "matched", "next_state": "failed"}
    return {"result": "pending", "next_state": "unknown" if state == "sent" else state}
