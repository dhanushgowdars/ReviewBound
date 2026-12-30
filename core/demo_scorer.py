"""Published points formula for the synthetic demo. It is not a trained model.

A score is BASE_POINTS plus one whole number of points for each question below, so the
listed reasons always add up to the score exactly. It is a ranking total, not a chance of
anything. docs/SYNTHETIC_DEMO.md repeats these tables for readers.

Every "earlier" question looks only at payments with a strictly earlier time. Payments in
the same second cannot see each other. A missing input adds 0 points and is reported as
missing; it is never treated as zero, as small or as suspicious.
"""

from __future__ import annotations

from bisect import bisect_left
from collections import defaultdict
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from fractions import Fraction
from hashlib import sha256
import json
import math

from core.explanations import GroupContribution, ModelExplanation


DEMO_MODEL_VERSION = "demo-points-v1"
DEMO_EXPLANATION_VERSION = "demo-points-explanation-v1"
INTERPRETATION = (
    "Synthetic demo. A published points formula, not a trained model. "
    "The base points plus every listed part equal the score exactly."
)
BASE_POINTS = 40
RECENT_SECONDS = 3600
SECONDS_PER_DAY = 86400

# (lowest value that qualifies, points). The first match from the top applies.
AMOUNT_VS_USUAL = ((8, 35), (4, 25), (2, 12), (0, -8))
AMOUNT_SIZE = ((50_000, 15), (20_000, 10), (5_000, 5), (0, 0))
CARD_HISTORY = ((20, -15), (5, -5), (1, 6), (0, 15))
RECENT_PAYMENTS = ((5, 22), (3, 16), (2, 9), (0, 0))
NEW_REGION, KNOWN_REGION = 12, -6
DIFFERENT_EMAIL, SAME_EMAIL = 6, -4
NIGHT_POINTS, NIGHT_ENDS_AT_HOUR = 8, 5


@dataclass(frozen=True)
class DemoPayment:
    """Everything the scorer is given. There is deliberately no field for an answer."""

    transaction_id: int
    transaction_dt: int
    amount: float | None
    product: str | None
    card: str | None
    card_type: str | None
    region: str | None
    payer_email: str | None
    receiver_email: str | None


@dataclass(frozen=True)
class ScorePart:
    group: str
    display_name: str
    points: int
    value: str | int | float | None

    @property
    def missing(self) -> bool:
        return self.value is None


@dataclass(frozen=True)
class ScoredPayment:
    payment: DemoPayment
    score: int
    parts: tuple[ScorePart, ...]


@dataclass
class _Card:
    times: list[int] = field(default_factory=list)
    amounts: list[Fraction] = field(default_factory=list)
    regions: set[str] = field(default_factory=set)


def _tier(value: Fraction | int, table: tuple[tuple[int, int], ...]) -> int:
    return next(points for lowest, points in table if value >= lowest)


def _score(payment: DemoPayment, amount: Fraction | None, card: _Card | None) -> ScoredPayment:
    """`card` is what was known about this card before this second, or None without a card."""
    ratio = region = email = None
    if amount is not None and card and card.amounts and sum(card.amounts):
        ratio = amount * len(card.amounts) / sum(card.amounts)
    if payment.region is not None and card and card.regions:
        region = "used before" if payment.region in card.regions else "first time"
    if payment.payer_email is not None and payment.receiver_email is not None:
        email = "same" if payment.payer_email == payment.receiver_email else "different"
    earlier = recent = None
    if card is not None:
        earlier = len(card.times)
        recent = earlier - bisect_left(card.times, payment.transaction_dt - RECENT_SECONDS)
    minute = payment.transaction_dt % SECONDS_PER_DAY // 60
    night = minute // 60 < NIGHT_ENDS_AT_HOUR
    parts = (
        ScorePart("amount_vs_usual", "Times this card's usual amount",
                  0 if ratio is None else _tier(ratio, AMOUNT_VS_USUAL),
                  None if ratio is None else round(float(ratio), 1)),
        ScorePart("amount_size", "Payment amount",
                  0 if amount is None else _tier(amount, AMOUNT_SIZE), payment.amount),
        ScorePart("card_history", "Earlier payments on this card",
                  0 if earlier is None else _tier(earlier, CARD_HISTORY), earlier),
        ScorePart("recent_payments", "Payments on this card in the last hour",
                  0 if recent is None else _tier(recent, RECENT_PAYMENTS), recent),
        ScorePart("region", "Billing region for this card",
                  {None: 0, "first time": NEW_REGION, "used before": KNOWN_REGION}[region], region),
        ScorePart("email_match", "Payer and receiver email providers",
                  {None: 0, "different": DIFFERENT_EMAIL, "same": SAME_EMAIL}[email], email),
        ScorePart("time_of_day", "Time of day",
                  NIGHT_POINTS if night else 0, f"{minute // 60:02d}:{minute % 60:02d}"),
    )
    return ScoredPayment(payment, BASE_POINTS + sum(part.points for part in parts), parts)


def score_payments(
    history: Sequence[DemoPayment], day: Sequence[DemoPayment]
) -> list[ScoredPayment]:
    """Score one day in time order. `history` is context only and is not scored."""
    if history and day and (
        max(p.transaction_dt for p in history) >= min(p.transaction_dt for p in day)
    ):
        raise ValueError("history must be strictly earlier than the scored day")
    everything = sorted((*history, *day), key=lambda p: (p.transaction_dt, p.transaction_id))
    if len({p.transaction_id for p in everything}) != len(everything):
        raise ValueError("transaction IDs must be unique")
    amounts: dict[int, Fraction | None] = {}
    groups: dict[int, list[DemoPayment]] = defaultdict(list)
    for payment in everything:
        if payment.amount is not None and (
            not math.isfinite(payment.amount) or payment.amount < 0
        ):
            raise ValueError("amount must be missing, or a finite number of at least 0")
        amounts[payment.transaction_id] = (
            None if payment.amount is None else Fraction(str(payment.amount))
        )
        groups[payment.transaction_dt].append(payment)

    scored_ids = {p.transaction_id for p in day}
    cards: dict[str, _Card] = defaultdict(_Card)
    result = []
    for group in groups.values():
        # Score the whole second first, and only then let it become history.
        result.extend(
            _score(p, amounts[p.transaction_id], None if p.card is None else cards[p.card])
            for p in group if p.transaction_id in scored_ids
        )
        for payment in group:
            if payment.card is None:
                continue
            card = cards[payment.card]
            card.times.append(payment.transaction_dt)
            if amounts[payment.transaction_id] is not None:
                card.amounts.append(amounts[payment.transaction_id])
            if payment.region is not None:
                card.regions.add(payment.region)
    return result


def explain_payment(item: ScoredPayment) -> ModelExplanation:
    """Express the parts in the stored explanation format, under a demo-only version."""
    groups = tuple(
        GroupContribution(p.group, p.display_name, float(p.points), p.value, p.missing)
        for p in item.parts
    )
    ordered = sorted(groups, key=lambda g: (-abs(g.contribution), g.group))
    payload = {
        "explanation_version": DEMO_EXPLANATION_VERSION,
        "base_value": float(BASE_POINTS),
        "raw_margin": float(item.score),
        "reconciliation_error": abs(
            BASE_POINTS + sum(g.contribution for g in groups) - item.score
        ),
        "groups": groups,
        "top_positive": tuple(g for g in ordered if g.contribution > 0),
        "top_negative": tuple(g for g in ordered if g.contribution < 0),
        "interpretation": INTERPRETATION,
    }
    digest = sha256(json.dumps(
        payload, sort_keys=True, separators=(",", ":"), allow_nan=False, default=asdict,
    ).encode()).hexdigest()
    return ModelExplanation(**payload, content_digest=digest)
