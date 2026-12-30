"""Stage 7: review economics, intervention costs and break-even (FA-19, reconciliation 6.7).

Pure arithmetic on the merchant's own assumptions. It shows the break-even first, as a range, and
never claims savings. Dataset dollars are never converted to rupees, and no fraud rate is pre-filled
from the historical data. Every figure carries one of the four labels, never mixed.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from itertools import product
import math

LABELS = {"history": "Measured on history", "simulated": "Simulated", "assumptions": "Your assumptions",
          "results": "Your results"}
INPUTS = {
    "net_loss_per_fraud": "Unrecovered goods, shipping and fees for one fraud you could not stop, in rupees",
    "catch_rate": "Share of real frauds your reviewer recognises",
    "stoppable_rate": "Share of those you can still stop before dispatch",
    "review_cost": "Reviewer time for one order, in rupees",
    "good_order_cost": "Average cost a review adds to a good order: contact, delay or a lost sale, in rupees",
}


class EconomicsRefused(ValueError):
    """A fixed reason, never a value."""


@dataclass(frozen=True)
class Range:
    low: float
    high: float


def _range(value: object, name: str, *, share: bool) -> Range:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        value = {"low": value, "high": value}
    if not isinstance(value, Mapping) or set(value) != {"low", "high"}:
        raise EconomicsRefused(f"{name} must be a number or a low and high pair")
    low, high = value["low"], value["high"]
    for v in (low, high):
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
            raise EconomicsRefused(f"{name} must be zero or more")
        if share and v > 1:
            raise EconomicsRefused(f"{name} is a share between 0 and 1")
    if low > high:
        raise EconomicsRefused(f"{name}: low may not be above high")
    return Range(float(low), float(high))


def _break_even(loss: float, catch: float, stop: float, review: float, good: float) -> float | None:
    """The fraud share among reviewed orders where review pays for itself: f·A = R + (1 − f)·G."""
    avoided = catch * stop * loss
    if avoided + good <= 0:
        return None
    share = (review + good) / (avoided + good)
    return share if share <= 1 else None


def _net(share: float, loss: float, catch: float, stop: float, review: float, good: float) -> float:
    return share * catch * stop * loss - review - (1 - share) * good


def break_even(assumptions: Mapping[str, object], fraud_share: object | None = None) -> dict[str, object]:
    """Break-even fraud share as a range over every corner of the assumptions, and optionally the net."""
    if set(assumptions) != set(INPUTS):
        raise EconomicsRefused("give exactly the five assumptions")
    r = {name: _range(assumptions[name], name, share=name in ("catch_rate", "stoppable_rate"))
         for name in INPUTS}
    corners = list(product(*[(r[n].low, r[n].high) for n in INPUTS]))
    shares = [_break_even(*corner) for corner in corners]
    reachable = [s for s in shares if s is not None]
    result: dict[str, object] = {
        "label": LABELS["assumptions"],
        "break_even_share": None if not reachable else {"low": min(reachable), "high": max(reachable)},
        "never_pays_for_some_assumptions": len(reachable) < len(shares),
        "sentence": sentence(reachable, len(reachable) < len(shares)),
        "note": "Arithmetic on your assumptions. Not a forecast and not a saving.",
    }
    if fraud_share is not None:
        f = _range(fraud_share, "fraud_share", share=True)
        nets = [_net(s, *corner) for corner in corners for s in (f.low, f.high)]
        result["net_per_review"] = {"low": min(nets), "high": max(nets), "label": LABELS["assumptions"]}
    return result


def sentence(shares: list[float], some_never: bool) -> str:
    if not shares:
        return "With your numbers, review does not pay for itself at any fraud share."
    one_in = lambda s: max(1, math.floor(1 / s)) if s > 0 else None
    low, high = min(shares), max(shares)
    if low == high:
        text = (f"With your numbers, review pays for itself if at least 1 in {one_in(low)} checked orders "
                "is a real fraud.") if low > 0 else "With your numbers, review costs nothing to run."
    else:
        text = (f"With your numbers, review pays for itself if between 1 in {one_in(high)} and "
                f"1 in {one_in(low) if low > 0 else 'any'} checked orders is a real fraud.")
    return text + (" For some of your assumptions it never does." if some_never else "")
