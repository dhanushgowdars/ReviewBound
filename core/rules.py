"""Fixed, label-free amount ranking for later equal-capacity comparison."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
import math


RULE_VERSION = "amount-relative-v1"


@dataclass(frozen=True)
class RuleResult:
    score: float
    reasons: tuple[str, ...]


def _number(value: object, name: str) -> float | None:
    if value is None or value == "":
        return None
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be numeric or missing") from exc
    if math.isnan(number):
        return None
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite or missing")
    return number


def rank_rule(vector: Mapping[str, object]) -> RuleResult:
    """Score = max(amount, 0) / (1 + max(reference mean, 0)).

    Prefer the complete proxy's earlier observed mean, then card1's earlier
    observed mean. Without either mean, use denominator 1. Missing current
    amount scores zero. No fitted threshold or payment action is involved.
    """
    amount = _number(vector.get("TransactionAmt"), "TransactionAmt")
    if amount is None:
        return RuleResult(0.0, ("TransactionAmt missing; rule score=0",))

    reference = _number(vector.get("proxy_prior_mean_amount"), "proxy_prior_mean_amount")
    source = "proxy"
    if reference is None:
        reference = _number(vector.get("card1_prior_mean_amount"), "card1_prior_mean_amount")
        source = "card1"
    if reference is None:
        denominator = 1.0
        history_reason = "no observed history; denominator=1"
    else:
        denominator = 1.0 + max(reference, 0.0)
        history_reason = f"{source} prior observed mean={reference:g} dataset USD; denominator={denominator:g}"

    score = max(amount, 0.0) / denominator
    return RuleResult(score, (f"TransactionAmt={amount:g} dataset USD", history_reason))
