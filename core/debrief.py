"""The debrief of a completed run (step 4 of D-028; T4 and FA-29). No database here.

What the saved review list found, the reviews that were not needed and the payments it missed,
and the same counts at the four budgets. Each budget's list is the shared daily allocator's:
`floor(budget x that day's payments)` from the run's own saved scores, ranked by descending
score, then earlier time, then lower ID (`core/review_policy.py`). No score is recomputed and no
label is read before the caller has checked that the run is completed.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from core.review_policy import SECONDS_PER_DAY, allocate_daily


BUDGETS = ("0.005", "0.01", "0.02", "0.05")
ACTIVE_BUDGET = "0.01"
EXAMPLE_LIMIT = 3
ACTIONS = ("dismiss", "investigate", "escalate")


@dataclass(frozen=True)
class Payment:
    """One payment of a completed run, as saved."""

    transaction_id: int
    transaction_dt: int
    score: float
    outcome: int  # Read only after completion.
    daily_rank: int | None  # Its place in the saved review list, or None when not selected.
    action: str | None  # The reviewer's saved decision, if any.


@dataclass(frozen=True)
class BudgetCounts:
    budget: str
    active: bool
    reviewed: int
    found: int
    unnecessary: int
    missed: int


@dataclass(frozen=True)
class Comparison:
    budgets: list[BudgetCounts]
    chosen: dict[str, tuple[int, ...]]  # Budget -> the IDs its daily lists hold.
    day_rank: dict[int, tuple[int, int, int]]  # ID -> (rank in its day, day, payments that day).


@dataclass(frozen=True)
class SavedCounts:
    """What the run itself records, read in the same snapshot as its payments.

    The declaration's three expected counts, every saved row counted on its own, and the
    policy's share of each day that its review list holds.
    """

    expected_day_count: int
    expected_event_count: int
    expected_scored_row_count: int
    events: int  # Saved payments of the run, any day.
    scores: int
    outcomes: int
    recommendations: int
    decisions: int
    policies: int
    capacity_share: str


class DebriefMismatch(Exception):
    """The rows read do not reconcile with what the run records. Nothing may be served."""


def reconcile(payments: Sequence[Payment], saved: SavedCounts) -> None:
    """Refuse a partial or duplicated read (finding 5 of 28 December 2026; T4, FA-29).

    Every declared payment read once, each with one score and one outcome; every saved
    recommendation and decision among them; and each day's review list the policy's
    `floor(share x that day's payments)` cases, ranked 1 to that number. The reason is for
    the log only, never for the answer.
    """
    ids = [p.transaction_id for p in payments]
    if len(set(ids)) != len(ids):
        raise DebriefMismatch("a payment was read more than once")
    read = len(payments)
    if not (read == saved.expected_event_count == saved.events == saved.outcomes
            and read == saved.expected_scored_row_count == saved.scores):
        raise DebriefMismatch("payments, scores or outcomes do not match the declaration")
    if len({p.transaction_dt // SECONDS_PER_DAY for p in payments}) != saved.expected_day_count:
        raise DebriefMismatch("days do not match the declaration")
    if saved.policies != 1:
        raise DebriefMismatch("the run does not have exactly one policy")
    if sum(p.daily_rank is not None for p in payments) != saved.recommendations:
        raise DebriefMismatch("a recommendation lies outside the payments read")
    if any(p.action is not None and p.daily_rank is None for p in payments) \
            or sum(p.action is not None for p in payments) != saved.decisions:
        raise DebriefMismatch("a decision lies outside the review list read")
    share = Fraction(Decimal(saved.capacity_share))
    volume: dict[int, int] = defaultdict(int)
    ranks: dict[int, list[int]] = defaultdict(list)
    for p in payments:
        day = p.transaction_dt // SECONDS_PER_DAY
        volume[day] += 1
        if p.daily_rank is not None:
            ranks[day].append(p.daily_rank)
    for day, size in volume.items():
        slots = share.numerator * size // share.denominator
        if sorted(ranks[day]) != list(range(1, slots + 1)):
            raise DebriefMismatch("a day's review list is not the policy's share")


def _counts(chosen: set[int], positives: set[int]) -> tuple[int, int, int, int]:
    return (len(chosen), len(chosen & positives), len(chosen - positives), len(positives - chosen))


def compare_budgets(payments: Sequence[Payment], budgets: Iterable[str] = BUDGETS) -> Comparison:
    """Each budget's review list and its counts.

    The allocator ranks every payment of every closed day once (capacity 1). A budget's list for
    a day is then the first `floor(budget x payments)` of that ranking, with the allocator's own
    slot arithmetic, so it is the list the allocator gives when called with that budget.
    """
    positives = {p.transaction_id for p in payments if p.outcome == 1}
    closed = ((max(p.transaction_dt for p in payments) // SECONDS_PER_DAY + 1) * SECONDS_PER_DAY
              if payments else 0)
    ranking = allocate_daily(
        ({"TransactionID": p.transaction_id, "TransactionDT": p.transaction_dt, "score": p.score}
         for p in payments), 1, closed_before=closed)
    days: dict[int, list[int]] = defaultdict(list)
    for selection in ranking:  # Day by day, in rank order.
        days[selection.day].append(selection.transaction_id)
    day_rank = {identifier: (rank, day, len(ids))
                for day, ids in days.items() for rank, identifier in enumerate(ids, start=1)}
    results, chosen_by_budget = [], {}
    for budget in budgets:
        share = Fraction(Decimal(budget))
        chosen = tuple(identifier for ids in (days[d] for d in sorted(days))
                       for identifier in ids[:share.numerator * len(ids) // share.denominator])
        chosen_by_budget[budget] = chosen
        results.append(BudgetCounts(budget, budget == ACTIVE_BUDGET, *_counts(set(chosen), positives)))
    return Comparison(results, chosen_by_budget, day_rank)


def queue_totals(payments: Sequence[Payment]) -> dict[str, int]:
    """The saved review list against the released outcomes."""
    positives = {p.transaction_id for p in payments if p.outcome == 1}
    queue = {p.transaction_id for p in payments if p.daily_rank is not None}
    decided = sum(p.daily_rank is not None and p.action is not None for p in payments)
    reviewed, found, unnecessary, missed = _counts(queue, positives)
    return {"payments": len(payments), "positives": len(positives), "reviewed": reviewed,
            "found": found, "unnecessary": unnecessary, "missed": missed,
            "decided": decided, "undecided": reviewed - decided}


def decision_counts(payments: Sequence[Payment]) -> list[dict[str, object]]:
    """For each action a reviewer can save: how many of those cases were positive, and how many not."""
    return [{"action": action,
             "found": sum(p.action == action and p.outcome == 1 for p in payments),
             "unnecessary": sum(p.action == action and p.outcome == 0 for p in payments)}
            for action in ACTIONS]


def example_ids(payments: Sequence[Payment], day_rank: dict[int, tuple[int, int, int]],
                limit: int = EXAMPLE_LIMIT) -> dict[str, list[int]]:
    """A few of each group. Found and unnecessary in review-list order; missed, the missed
    payments the ranking put highest, which came closest to the list."""
    def queue_order(p: Payment):
        return (day_rank[p.transaction_id][1], p.daily_rank)

    selected = sorted((p for p in payments if p.daily_rank is not None), key=queue_order)
    missed = sorted((p for p in payments if p.daily_rank is None and p.outcome == 1),
                    key=lambda p: (-Fraction(p.score), p.transaction_dt, p.transaction_id))
    return {
        "found": [p.transaction_id for p in selected if p.outcome == 1][:limit],
        "unnecessary": [p.transaction_id for p in selected if p.outcome == 0][:limit],
        "missed": [p.transaction_id for p in missed][:limit],
    }


def wording(synthetic: bool, model_version: str) -> dict[str, str]:
    """The words a screen shows for each source. The synthetic words never say fraud."""
    if synthetic:
        return {
            "found": "invented positives found",
            "unnecessary": "reviews where the invented outcome was not positive",
            "missed": "invented positives missed",
            "scorer": (f"The demo points formula ({model_version}): a published points formula, "
                       "not a trained model. A higher total means look sooner."),
            "note": ("Synthetic demo: 200 invented payments with outcomes placed by hand. "
                     "Teaching material about review budgets, not a measure of any model."),
        }
    return {
        "found": "frauds found",
        "unnecessary": "unnecessary reviews",
        "missed": "missed frauds",
        "scorer": (f"Saved scores of {model_version}: an uncalibrated ordering score, "
                   "not a chance of fraud."),
        "note": ("Counts of this replay from its saved scores and the outcomes released at "
                 "completion. They describe this period only. No savings are claimed."),
    }
