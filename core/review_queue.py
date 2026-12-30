"""Stage 5 core: action eligibility, the live review queue in minutes, and decision checks.

Pure functions, no database and no route yet (docs/phases/s5-live-queue.md, part 1). D-018: the
merchant enters the minutes available; the queue never exceeds them silently; orders that do not fit
are listed as not checked; an extra review needs an explicit, recorded override. Order: something can
still be done, then evidence band, value group, dispatch deadline, payment time and ID. Urgency and
value never change a band (FA-12). No money moves here: refunds are stage 7 (D-021).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from math import floor
from statistics import median

BAND_ORDER = {"strong": 0, "some": 1, "none_found": 2}
VALUE_ORDER = {"high": 0, "medium": 1, "low": 2, "unknown": 3}
PLANNING_MINUTES, OWN_MEDIAN_AFTER = 4.0, 20   # Owner, 26 December 2026: 4 minutes until 20 valid reviews.
LONGEST_VALID_REVIEW_MINUTES = 60.0          # A longer review was left open, so it does not count.
LOCK_MINUTES, LOCK_LONGEST_MINUTES = 10, 60   # Owner, 26 December 2026: ten-minute case locks, renewable.
CRITICAL_DATA_PROBLEMS = ("payment_amount_differs", "items_total_differs")  # Release waits until resolved.
DECISIONS = ("release", "verify", "hold", "hold_dispatch", "cancel", "record_evidence", "contact_customer")


class QueueRefused(ValueError):
    """A fixed reason, never a value from an order."""


@dataclass(frozen=True)
class Eligibility:
    actions: tuple[str, ...]
    can_still_act: bool       # Something can still prevent a loss before dispatch.
    note: str


def eligibility(payment_status: str | None, fulfilment_state: str | None) -> Eligibility:
    """FA-13: what the merchant may do, from the payment and fulfilment states alone."""
    if payment_status not in (None, "authorized", "captured", "failed"):
        raise QueueRefused("unknown payment status")
    if fulfilment_state not in (None, "not_dispatched", "dispatched", "delivered", "cancelled"):
        raise QueueRefused("unknown fulfilment state")
    if payment_status in (None, "failed"):
        return Eligibility((), False, "No successful payment is linked to this order.")
    if fulfilment_state == "cancelled":
        return Eligibility((), False, "The order is cancelled.")
    if fulfilment_state in ("dispatched", "delivered"):
        return Eligibility(("record_evidence", "contact_customer"), False, "Already dispatched.")
    if payment_status == "authorized":
        note = "Authorised, not captured. No money action in this release."
        if fulfilment_state is None:
            note += " Dispatch state unknown."
        return Eligibility(("release", "verify", "hold"), True, note)
    if fulfilment_state is None:
        return Eligibility(("release", "verify", "hold"), True, "Captured. Dispatch state unknown.")
    return Eligibility(("release", "verify", "hold_dispatch", "cancel"), True, "Captured, not dispatched.")


Cutoffs = Mapping[str, tuple[int, int]]   # Currency code to (medium from, high from), in minor units.


def value_group(amount: int | None, currency: str | None, cutoffs: Cutoffs | None) -> str:
    """High, medium or low by the merchant's cutoffs for this currency. Never changes a band.

    Amounts in different currencies are never compared: a currency without cutoffs is "unknown".
    """
    if amount is None or currency is None or not cutoffs or currency not in cutoffs:
        return "unknown"
    low, high = cutoffs[currency]
    if not 0 <= low <= high:
        raise QueueRefused("value cutoffs must be ordered and not negative")
    return "high" if amount >= high else "medium" if amount >= low else "low"


def valid_review_minutes(own_review_minutes: Sequence[float]) -> list[float]:
    """Completed reviews that count: more than zero and at most an hour from opening to decision."""
    return [float(m) for m in own_review_minutes
            if not isinstance(m, bool) and isinstance(m, (int, float)) and 0 < m <= LONGEST_VALID_REVIEW_MINUTES]


def planning_minutes(own_review_minutes: Sequence[float]) -> float:
    """4 minutes, replaced by the median of the merchant's own valid reviews once there are 20."""
    valid = valid_review_minutes(own_review_minutes)
    return float(median(valid)) if len(valid) >= OWN_MEDIAN_AFTER else PLANNING_MINUTES


@dataclass(frozen=True)
class Case:
    order_id: str
    band: str
    amount: int | None
    currency: str | None
    payment_status: str | None
    fulfilment_state: str | None
    dispatch_by: datetime | None
    paid_at: datetime | None
    payment_id: str | None = None


@dataclass(frozen=True)
class Queue:
    to_review: tuple[str, ...]            # Fits in the minutes given, in order.
    not_enough_time: tuple[str, ...]      # Actionable but below the line. "Not checked".
    overrides: tuple[tuple[str, str], ...]  # Extra reviews, each with its reason. Counted apart.
    nothing_to_do: tuple[str, ...]        # Nothing can still be done. A separate list.
    minutes_each: float
    capacity: int


def _key(case: Case, cutoffs):
    if case.band not in BAND_ORDER:
        raise QueueRefused("unknown band")
    for moment in (case.dispatch_by, case.paid_at):
        if moment is not None and moment.tzinfo is None:
            raise QueueRefused("times need a time zone offset")
    return (BAND_ORDER[case.band], VALUE_ORDER[value_group(case.amount, case.currency, cutoffs)],
            case.dispatch_by is None, case.dispatch_by.timestamp() if case.dispatch_by else 0.0,
            case.paid_at is None, case.paid_at.timestamp() if case.paid_at else 0.0, case.order_id)


def build_queue(cases: Sequence[Case], minutes_available: float, *, cutoffs: Cutoffs | None = None,
                own_review_minutes: Sequence[float] = (), overrides: Mapping[str, str] | None = None) -> Queue:
    """FA-10 and FA-11: the same input always gives the same order. Each order appears once."""
    if isinstance(minutes_available, bool) or not isinstance(minutes_available, (int, float)) \
            or not 0 <= minutes_available <= 24 * 60:
        raise QueueRefused("minutes available must be between 0 and 1,440")
    ids = [case.order_id for case in cases]
    if len(set(ids)) != len(ids):
        raise QueueRefused("an order appears twice")
    each = planning_minutes(own_review_minutes)
    capacity = floor(minutes_available / each + 1e-9)
    actionable, idle = [], []
    for case in cases:
        (actionable if eligibility(case.payment_status, case.fulfilment_state).can_still_act else idle).append(case)
    ordered = sorted(actionable, key=lambda case: _key(case, cutoffs))
    fits, below = ordered[:capacity], ordered[capacity:]
    extra = dict(overrides or {})
    below_ids = {case.order_id for case in below}
    for order_id, reason in extra.items():
        if order_id not in below_ids:
            raise QueueRefused("an override is only for an order below the line")
        if not isinstance(reason, str) or not reason.strip():
            raise QueueRefused("an override needs a reason")
    return Queue(tuple(c.order_id for c in fits),
                 tuple(c.order_id for c in below if c.order_id not in extra),
                 tuple((c.order_id, extra[c.order_id]) for c in below if c.order_id in extra),
                 tuple(sorted(c.order_id for c in idle)), each, capacity)


def check_decision(action: str, reason: str | None, *, seen_version: int, current_version: int,
                   seen_payment_status: str | None, current_payment_status: str | None,
                   fulfilment_state: str | None, critical_problems: Sequence[str] = ()) -> None:
    """FA-15: a reason is required, the action must be allowed, and a decision on old facts is refused.

    Release waits until every critical data problem is resolved by corrected facts. There is no
    way to confirm past one (owner, 26 December 2026). Verify, hold and cancel stay open.
    """
    unknown = set(critical_problems) - set(CRITICAL_DATA_PROBLEMS)
    if unknown:
        raise QueueRefused("unknown data problem")
    if action not in DECISIONS:
        raise QueueRefused("unknown decision")
    if not isinstance(reason, str) or not reason.strip():
        raise QueueRefused("a decision needs a reason")
    if seen_version != current_version or seen_payment_status != current_payment_status:
        raise QueueRefused("this case has changed. Open it again")
    if action not in eligibility(current_payment_status, fulfilment_state).actions:
        raise QueueRefused("this decision is not allowed for the order's current state")
    if action == "release" and critical_problems:
        raise QueueRefused("resolve the data problem before release")
