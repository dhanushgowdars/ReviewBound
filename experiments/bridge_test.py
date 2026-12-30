"""Stage 4 bridge test (FA-20): the frozen behaviour rules on historical days 102 to 140, once.

Method approved by the owner on 26 December 2026 (docs/phases/s3-behaviour-rules.md, table E). The
same rule code, through `core.behaviour_rules.bridge_points`, scores each payment from **earlier
payments of its `card1` group only**. Labels are never read to compute points. No payment after
day 140 is read, so the final test stays untouched. Nothing is tuned here: the rules are frozen.

  python -m experiments.bridge_test run    on the owner's computer only. Reads M4B's saved payments,
                                           labels and scores, writes docs/results/bridge-test/ once

Development evidence only. Never a final-test result, and historical proxy results never establish
real merchant effectiveness. Published whatever it shows.
"""

from __future__ import annotations

from collections import defaultdict, deque
from collections.abc import Callable, Mapping, Sequence
import hashlib
import heapq
import json
import math
from pathlib import Path
import sys

import numpy as np

from core import behaviour_rules as rules
from experiments import m4b
from pipeline.bootstrap import bootstrap_paired_day_metrics

SECONDS = m4b.SECONDS
FIRST_DAY, LAST_DAY = m4b.REAL.first_day, m4b.REAL.last_day   # 102 and 140.
CAPACITIES, PRIMARY = m4b.CAPACITIES, m4b.PRIMARY             # 0.5%, 1%, 2%, 5%; 1% decides the wording.
DRAWS, SEED = 2_000, 20_261_126
COMPARISONS = ("amount_rule", "a0", "n3")
TESTED = {"BR-2": "payments of the same card1 group within 24 hours",
          "BR-3": "amount against the card1 group's earlier payments",
          "BR-5": "a new addr1 or payer email domain for the card1 group, a weak stand-in for a country change"}
UNTESTABLE = {"BR-1": "no failed attempts in the historical data",
              "BR-4": "no dispute history apart from the labels themselves",
              "BR-6": "no order totals in the historical data"}
SENTENCE = "The testable part of our rules was measured on real labels. The rest was not."
LIMITS = ("Development evidence only, never a final-test result. Historical proxy results do not "
          "establish real merchant effectiveness.")
PUBLIC = m4b.ROOT / "docs/results/bridge-test"
RESULT = "bridge_result.json"


class _RunningMedian:
    """Median of a growing list in O(log n) per value."""

    def __init__(self):
        self.low: list[float] = []   # Max-heap, stored negated.
        self.high: list[float] = []

    def add(self, value: float) -> None:
        if self.low and value > -self.low[0]:
            heapq.heappush(self.high, value)
        else:
            heapq.heappush(self.low, -value)
        if len(self.low) > len(self.high) + 1:
            heapq.heappush(self.high, -heapq.heappop(self.low))
        elif len(self.high) > len(self.low):
            heapq.heappush(self.low, -heapq.heappop(self.high))

    def __len__(self) -> int:
        return len(self.low) + len(self.high)

    def median(self) -> float | None:
        if not self:
            return None
        if len(self.low) > len(self.high):
            return -self.low[0]
        return (-self.low[0] + self.high[0]) / 2


def _amount(text: str) -> int | None:
    try:
        value = float(text)
    except (TypeError, ValueError):
        return None
    return round(value * 100) if math.isfinite(value) and value >= 0 else None


def rule_points(payments: Sequence[Mapping[str, str]]) -> np.ndarray:
    """Points for every payment, in file order, from earlier payments of its card1 group only."""
    window: dict[str, deque] = defaultdict(deque)
    medians: dict[str, _RunningMedian] = defaultdict(_RunningMedian)
    regions: dict[str, set] = defaultdict(set)
    emails: dict[str, set] = defaultdict(set)
    points, previous = np.zeros(len(payments), np.int64), -1
    for position, row in enumerate(payments):
        when = int(row["TransactionDT"])
        if when < previous:
            raise rules.RulesRefused("payments must be in time order")
        if when >= (LAST_DAY + 1) * SECONDS:
            raise rules.RulesRefused("the bridge test reads no payment after day 140")
        previous = when
        group, amount = row.get("card1") or None, _amount(row.get("TransactionAmt"))
        region, email = row.get("addr1") or None, row.get("P_emaildomain") or None
        if group is None:
            facts = rules.Facts(scope="historical_bridge", amount=amount or 0, currency="USD")
        else:
            recent = window[group]
            while recent and recent[0] <= when - SECONDS:
                recent.popleft()
            new_place = (region is not None and regions[group] and region not in regions[group]) or \
                        (email is not None and emails[group] and email not in emails[group])
            facts = rules.Facts(
                scope="historical_bridge", amount=amount or 0, currency="USD", customer_ref=group,
                earlier_count=len(medians[group]), earlier_median=medians[group].median(),
                orders_last_24h=len(recent) + 1,
                billing_country="earlier", shipping_country="new" if new_place else "earlier")
            recent.append(when)
            if amount is not None:
                medians[group].add(amount)
            if region is not None:
                regions[group].add(region)
            if email is not None:
                emails[group].add(email)
        points[position] = rules.bridge_points(facts)
    return points


def _daily(days, fraud, chosen):
    return m4b.daily_counts(days, fraud, chosen)


def evaluate(ids: np.ndarray, times: np.ndarray, fraud: np.ndarray, points: np.ndarray,
             comparisons: Mapping[str, np.ndarray],
             groups: Callable[[Mapping[str, np.ndarray]], dict] | None = None) -> dict[str, object]:
    """Every budget: the rules against chance, the amount rule, A0 and N3, on the same days and reviews."""
    days = times // SECONDS
    if int(days.min()) < FIRST_DAY or int(days.max()) > LAST_DAY:
        raise rules.RulesRefused("only days 102 to 140 are compared")
    if set(comparisons) != set(COMPARISONS) or any(len(v) != len(ids) for v in comparisons.values()):
        raise rules.RulesRefused("the comparisons are not the frozen ones")
    rate = float(fraud.mean())
    rankers = {"rules": points.astype("<f8"), **comparisons}
    budgets, chosen_at_primary = {}, {}
    for capacity in CAPACITIES:
        chosen = {name: np.isin(ids, m4b.queue(days, times, ids, value, capacity)) for name, value in rankers.items()}
        daily = {name: _daily(days, fraud, mask) for name, mask in chosen.items()}
        paired = bootstrap_paired_day_metrics(daily, challenger="rules", draws=DRAWS, seed=SEED)
        reviews = sum(d["tp"] + d["fp"] for d in daily["rules"])
        budgets[capacity] = {
            "reviews": reviews, "chance_found": round(reviews * rate, 2),
            "found": {name: sum(d["tp"] for d in value) for name, value in daily.items()},
            "candidates": paired["candidates"], "paired_differences": paired["paired_differences"]}
        if capacity == PRIMARY:
            chosen_at_primary = chosen
            precision = paired["candidates"]["rules"]["precision"]
    lower = m4b_bound(precision)
    result = {
        "days": [FIRST_DAY, LAST_DAY], "payments": int(len(ids)), "fraud_rate": rate,
        "definitions": rules.DEFINITIONS_VERSION, "tested": TESTED, "untestable": UNTESTABLE,
        "distinct_point_totals": sorted({int(p) for p in points}),
        "budgets": budgets,
        "shows_signal": bool(lower > rate),
        "success_wording": "The testable rules show signal if, at the 1% budget, the lower end of their "
                           "precision interval is above the fraud rate of these days.",
        "sentence": SENTENCE, "limits": LIMITS}
    if groups is not None:
        result["groups"] = groups(chosen_at_primary)
    return result


def m4b_bound(value: Mapping[str, object]) -> float:
    """The lower end, or not a number unless every draw is defined."""
    if value["interval"] is None or value["undefined_replicates"] or value["defined_replicates"] != DRAWS:
        return math.nan
    return value["interval"]["lower"]


def publish(result: Mapping[str, object], folder: Path = PUBLIC) -> Path:
    """Write the result once. Never overwrite."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / RESULT
    data = (json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()
    with path.open("xb") as handle:  # Fails if the file exists.
        handle.write(data)
    return path


def run() -> int:
    """The single run, on the owner's computer, from M4B's frozen files."""
    from core.rules import rank_rule
    from experiments import source
    from experiments.table import build_table

    if (PUBLIC / RESULT).exists():
        print("REFUSED the bridge test already ran: its result exists")
        return 1
    plan = m4b.REAL
    frozen = m4b._read(m4b.PROTOCOL.parent / "m4b_frozen.json")
    for name in ("payments/payments.csv", "score-n3-1/scores.f8", "score-a0-1/scores.f8"):
        if source.file_sha256(plan.work / name) != frozen["artifacts"][name]:
            print(f"REFUSED {name} is not the file in M4B's frozen record")
            return 1
    payments = [*source.stream_payments(plan.training_directory, plan.training), *m4b._payments(plan)]
    rows, ids, times = m4b._scored_payments(plan)
    first = len(payments) - len(rows)
    if [int(r["TransactionID"]) for r in payments[first:]] != ids.tolist():
        print("REFUSED the scored payments are not the last saved ones")
        return 1
    points = rule_points(payments)[first:]
    released = build_table(payments).released[first:]
    comparisons = {"amount_rule": np.array([rank_rule(v).score for v in released]),
                   "a0": m4b._numbers(plan, "a0-1"), "n3": m4b._numbers(plan, "n3-1")}
    fraud = m4b._labels(plan, frozen, ids)
    groups = lambda chosen: m4b.subgroups(plan, rows, ids, times, fraud, chosen, None)
    result = evaluate(ids, times, fraud, points, comparisons, groups)
    result["inputs_sha256"] = {name: frozen["artifacts"][name] for name in
                               ("payments/payments.csv", "score-n3-1/scores.f8", "score-a0-1/scores.f8")}
    path = publish(result)
    primary = result["budgets"][PRIMARY]
    print(f"DONE bridge test, days {FIRST_DAY} to {LAST_DAY}, {result['payments']} payments")
    print(f"     at 1%: rules found {primary['found']['rules']}, amount rule {primary['found']['amount_rule']}, "
          f"A0 {primary['found']['a0']}, N3 {primary['found']['n3']}, chance {primary['chance_found']}")
    print(f"     shows signal: {result['shows_signal']}")
    print(f"     {SENTENCE}")
    print(f"     written to {path.relative_to(m4b.ROOT).as_posix()}, sha256 {hashlib.sha256(path.read_bytes()).hexdigest()}")
    return 0


if __name__ == "__main__":
    if sys.argv[1:] != ["run"]:
        raise SystemExit(__doc__)
    sys.exit(run())
