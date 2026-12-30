"""Stage 4 behaviour rules for merchant orders (FA-09). Bands and reasons, never a probability.

**Frozen by the owner on 26 December 2026** (docs/phases/s3-behaviour-rules.md, tables A and B):
the six rules with 30, 20, 20, 25, 10 and 0 points, the shared 30-point cap for related signals,
and the bands 0 to 9, 10 to 34 and 35 or more. A change is a new version, never an edit here.
BR-1 (failed attempts) stays **off for merchant orders** until the Razorpay verification passes.
No route, queue or screen uses this module yet. The bridge test reads only `bridge_points`.

A0 and N3 never see these orders (D-016). Results are Test Mode or invented-order data, never
benchmark evidence (D-021). Missing facts add 0 points and lower evidence quality only. Being a new
customer adds 0 points. "None found" never means safe.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from statistics import median
from dataclasses import dataclass, field

DEFINITIONS_VERSION = "behaviour-rules-v1"
DEFINITIONS_FROZEN = True    # The owner froze tables A and B on 26 December 2026.
BR1_ENABLED_FOR_MERCHANTS = False  # Set only after the owner's Razorpay verification passes.
SCOPES = {"test_mode": "Test Mode data", "synthetic_demo": "Invented orders"}

# Table A: id -> (group, points). Table B: band thresholds.
RULES = {"BR-1": ("Burst", 30), "BR-2": ("Burst", 20), "BR-3": ("Amount", 20),
         "BR-4": ("History", 25), "BR-5": ("Place", 10), "BR-6": ("Data", 0)}
GROUP_CAPS = {"Burst": 30}
FAILED_ATTEMPTS, BURST_ORDERS, EARLIER_ORDERS, AMOUNT_MULTIPLE = 3, 3, 3, 3
STRONG, SOME = 35, 10
BANDS = {"strong": "Strong signals in the facts available. Check before dispatch.",
         "some": "Some signals in the facts available.",
         "none_found": "No signal found in the facts available. This does not mean the order is safe."}
KEY_FACTS = ("payment link", "customer reference", "merchant's order count", "billing country",
             "shipping country")


class RulesRefused(ValueError):
    """A fixed reason, never a value from the order."""


@dataclass(frozen=True)
class Facts:
    """What the rules may read, already taken from contract fields. None means missing."""

    scope: str
    amount: int
    currency: str
    customer_ref: str | None = None
    earlier_count: int | None = None                  # Held earlier orders of this customer, same currency.
    earlier_median: float | None = None               # Their median amount, in minor units.
    orders_last_24h: int | None = None                # Held orders of this customer, this one included.
    failed_attempts_before_paid: int | None = None    # Class B: None until provider calls are approved.
    merchant_chargebacks: int | None = None
    razorpay_disputes: int | None = None              # Class B.
    billing_country: str | None = None
    shipping_country: str | None = None
    merchant_order_count: int | None = None           # Context only. Never scored.
    payment_linked: bool = False
    payment_amount_matches: bool | None = None
    items_total_matches: bool | None = None
    ages: Mapping[str, int] = field(default_factory=dict)  # Seconds since each fact, by name.


@dataclass(frozen=True)
class Reason:
    rule: str
    group: str
    points: int
    sentence: str


@dataclass(frozen=True)
class Assessment:
    band: str
    band_wording: str
    total: int
    reasons: tuple[Reason, ...]
    data_problems: tuple[str, ...]
    evidence_quality: str
    not_checked: tuple[str, ...]
    scope_label: str
    definitions: str


def _age(facts: Facts, name: str) -> str:
    seconds = facts.ages.get(name)
    if seconds is None:
        return ""
    minutes = max(0, int(seconds)) // 60
    return f" ({minutes} minutes ago)" if minutes < 120 else f" ({minutes // 60} hours ago)"


def _fired(facts: Facts) -> list[Reason]:
    found = []

    def add(rule: str, sentence: str) -> None:
        group, points = RULES[rule]
        found.append(Reason(rule, group, points, sentence))

    if BR1_ENABLED_FOR_MERCHANTS and facts.failed_attempts_before_paid is not None \
            and facts.failed_attempts_before_paid >= FAILED_ATTEMPTS:
        add("BR-1", f"{facts.failed_attempts_before_paid} payment attempts failed before this one succeeded"
                    f"{_age(facts, 'attempts')}, Razorpay's records.")
    if facts.orders_last_24h is not None and facts.orders_last_24h >= BURST_ORDERS:
        add("BR-2", f"{facts.orders_last_24h} orders from this customer were registered within 24 hours"
                    f"{_age(facts, 'orders')}, merchant's records.")
    count, middle = facts.earlier_count, facts.earlier_median
    if count is not None and middle is not None and count >= EARLIER_ORDERS and middle > 0 \
            and facts.amount >= AMOUNT_MULTIPLE * middle:
        add("BR-3", f"This amount is at least {AMOUNT_MULTIPLE} times the median of this customer's "
                    f"{count} earlier orders.")
    sources = [f"{count} in the merchant's records" for count in [facts.merchant_chargebacks] if count]
    sources += [f"{count} in Razorpay's records" for count in [facts.razorpay_disputes] if count]
    if sources:
        add("BR-4", "This customer has an earlier dispute: " + " and ".join(sources) + ".")
    if facts.billing_country and facts.shipping_country and facts.billing_country != facts.shipping_country:
        add("BR-5", "The billing and delivery countries differ.")
    return found


def _missing(facts: Facts) -> list[str]:
    missing = [name for name, present in zip(KEY_FACTS, (
        facts.payment_linked, facts.customer_ref is not None, facts.merchant_order_count is not None,
        facts.billing_country is not None, facts.shipping_country is not None)) if not present]
    if not BR1_ENABLED_FOR_MERCHANTS:
        missing.append("payment attempts (rule off until the Razorpay check passes)")
    elif facts.failed_attempts_before_paid is None:
        missing.append("payment attempts (not collected)")
    if facts.razorpay_disputes is None:
        missing.append("Razorpay disputes (not collected)")
    return missing


def evidence_quality(facts: Facts) -> str:
    """Good, partial or poor. It never changes points or the band."""
    key_missing = sum(1 for name in _missing(facts) if name in KEY_FACTS)
    class_b_missing = (not BR1_ENABLED_FOR_MERCHANTS or facts.failed_attempts_before_paid is None
                       or facts.razorpay_disputes is None)
    if key_missing >= 3:
        return "poor"
    return "partial" if key_missing or class_b_missing else "good"


def band_for(total: int) -> str:
    if isinstance(total, bool) or not isinstance(total, int) or total < 0:
        raise RulesRefused("a total must be a whole number of points, not negative")
    return "strong" if total >= STRONG else "some" if total >= SOME else "none_found"


def total_points(reasons: Sequence[Reason]) -> int:
    """Points add up within each group, up to the group's cap."""
    by_group: dict[str, int] = {}
    for reason in reasons:
        by_group[reason.group] = by_group.get(reason.group, 0) + reason.points
    return sum(min(points, GROUP_CAPS.get(group, points)) for group, points in by_group.items())


def assess(facts: Facts) -> Assessment:
    if facts.scope not in SCOPES:
        raise RulesRefused("behaviour rules run only on Test Mode orders or invented demo orders")
    if isinstance(facts.amount, bool) or not isinstance(facts.amount, int) or facts.amount < 0:
        raise RulesRefused("the order amount must be whole minor units")
    reasons = tuple(_fired(facts))
    problems = []
    if facts.payment_amount_matches is False:
        problems.append("The order amount and the payment amount differ. Check the data first.")
    if facts.items_total_matches is False:
        problems.append("The items do not add up to the order amount. Check the data first.")
    total = total_points(reasons)
    band = band_for(total)
    return Assessment(band, BANDS[band], total, reasons, tuple(problems), evidence_quality(facts),
                      tuple(_missing(facts)), SCOPES[facts.scope],
                      DEFINITIONS_VERSION if DEFINITIONS_FROZEN else f"{DEFINITIONS_VERSION}, not frozen")


def bridge_points(facts: Facts) -> int:
    """The bridge test's only entry: total points from the same rule code, nothing else.

    Historical payments never get a band, wording or app record, and `assess` still refuses them.
    BR-1, BR-4 and BR-6 cannot be tested on history; the bridge passes those facts as missing.
    """
    if not DEFINITIONS_FROZEN:
        raise RulesRefused("the bridge test runs only on frozen rules")
    if facts.failed_attempts_before_paid is not None or facts.merchant_chargebacks is not None \
            or facts.razorpay_disputes is not None:
        raise RulesRefused("the bridge test cannot test attempts or disputes")
    return total_points(_fired(facts))


def earlier_summary(amounts: Sequence[int]) -> tuple[int, float | None]:
    """Count and median of a customer's earlier order amounts, for `Facts`."""
    return len(amounts), (float(median(amounts)) if amounts else None)
