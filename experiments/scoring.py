"""Fixed-workload results, paired comparisons and the written promotion rules."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
import math

import numpy as np

from pipeline.bootstrap import percentile_interval, sampled_day_indices
from pipeline.evaluate_stability import freeze_scores_and_queues
from pipeline.evaluate_validation import CAPACITIES


PRIMARY = "0.01"
DRAWS, BOOTSTRAP_SEED = 2_000, 20_261_126
MINIMUM_GAIN_POINTS, MAXIMUM_WINDOW_LOSS_POINTS, MAXIMUM_AP_LOSS = 3, 2, 0.01


def score_window(ids: Sequence[int], times: Sequence[int], labels: Sequence[int],
                 scores: np.ndarray) -> dict[str, object]:
    """Freeze the queues with the released code, then add day-by-day counts and both ceilings."""
    ids, times, labels = [int(v) for v in ids], [int(v) for v in times], [int(v) for v in labels]
    frozen = freeze_scores_and_queues(ids, times, labels, np.asarray(scores, float))
    chosen_by_capacity = frozen.pop("_selected_ids")
    days = sorted({t // 86_400 for t in times})
    positives = sum(labels)
    for capacity in map(str, CAPACITIES):
        chosen = set(chosen_by_capacity[capacity])
        daily = {day: dict(day=day, volume=0, positives=0, reviews=0, found=0) for day in days}
        for identifier, when, label in zip(ids, times, labels):
            row = daily[when // 86_400]
            row["volume"] += 1
            row["positives"] += label
            row["reviews"] += identifier in chosen
            row["found"] += label and identifier in chosen
        result = frozen["capacities"][capacity]
        result["daily"] = list(daily.values())
        # Pooling days ignores that a quiet day's unused room cannot help a busy day.
        result["pooled_ceiling_recall"] = (
            min(positives, result["reviewed"]) / positives if positives else None)
        result["daily_ceiling_recall"] = result.pop("ceiling_recall")
    return frozen


def found(report: Mapping, capacity: str = PRIMARY) -> list[int]:
    return [window["score"]["capacities"][capacity]["tp"] for window in report["windows"]]


def _days(report: Mapping, capacity: str) -> list[dict[str, int]]:
    return [day for window in report["windows"]
            for day in window["score"]["capacities"][capacity]["daily"]]


def compare(challenger: Mapping, reference: Mapping, capacity: str = PRIMARY) -> dict[str, object]:
    """Pair two results day by day. Both must have reviewed the same number each day."""
    new, old = _days(challenger, capacity), _days(reference, capacity)
    same = ("day", "volume", "positives", "reviews")
    if [[d[k] for k in same] for d in new] != [[d[k] for k in same] for d in old]:
        raise ValueError("paired results must cover the same days, payments and workload")
    extra = np.array([a["found"] - b["found"] for a, b in zip(new, old)])
    samples = np.array(sampled_day_indices(len(extra), draws=DRAWS, seed=BOOTSTRAP_SEED))
    windows = [a - b for a, b in zip(found(challenger, capacity), found(reference, capacity))]
    reviews = [w["score"]["capacities"][capacity]["reviewed"] for w in challenger["windows"]]
    ap = [np.mean([w["score"]["average_precision"] for w in r["windows"]])
          for r in (challenger, reference)]
    return {
        "capacity": capacity,
        "reviews": sum(reviews),
        "found": sum(found(challenger, capacity)),
        "reference_found": sum(found(reference, capacity)),
        "extra_found": int(extra.sum()),
        "extra_by_window": windows,
        "reviews_by_window": reviews,
        "extra_interval_95": percentile_interval(extra[samples].sum(axis=1).tolist()),
        "days_won": int((extra > 0).sum()),
        "days_lost": int((extra < 0).sum()),
        "days_tied": int((extra == 0).sum()),
        "mean_average_precision_change": float(ap[0] - ap[1]),
    }


def family_rule(comparison: Mapping) -> bool:
    return (comparison["extra_found"] > 0
            and sum(extra >= 0 for extra in comparison["extra_by_window"]) >= 2)


def no_large_window_loss(comparison: Mapping) -> bool:
    return all(extra >= -MAXIMUM_WINDOW_LOSS_POINTS * reviews / 100 for extra, reviews in zip(
        comparison["extra_by_window"], comparison["reviews_by_window"]))


def choose_anchor(reports: Mapping[str, Mapping]) -> dict[str, object]:
    """Pick the M3b starting point by a rule fixed before M3a ran.

    A configuration qualifies if it passes the family rule and has no large window loss against
    both A0 and A1. The most frauds found wins, then average precision, then the earlier name.
    If none qualifies, A0 stays.
    """
    def qualifies(name: str) -> bool:
        return all(family_rule(c) and no_large_window_loss(c) for c in (
            compare(reports[name], reports[other]) for other in ("A0", "A1") if other != name))

    def rank(name: str) -> tuple:
        ap = np.mean([w["score"]["average_precision"] for w in reports[name]["windows"]])
        return -sum(found(reports[name])), -ap, name

    passing = sorted((name for name in reports if name != "A0" and qualifies(name)), key=rank)
    return {"qualifying": passing, "anchor": passing[0] if passing else "A0"}


def required_extra(reviews: int, points: int = MINIMUM_GAIN_POINTS) -> int:
    """Fewest extra frauds that raise precision by `points` at the same workload."""
    return math.ceil(points * reviews / 100)


def promotion_rules(
    main: Mapping, seeds: Sequence[Mapping], late_labels: Mapping | None,
) -> dict[str, object]:
    """All six must hold. Every comparison is with A0, the released settings, treated the same way."""
    interval = main["extra_interval_95"]
    needed = required_extra(main["reviews"])
    rules = {
        "1_size": main["extra_found"] >= needed,
        "2_interval_above_zero": bool(interval and interval["lower"] > 0),
        "3_no_window_loses_over_2_points": no_large_window_loss(main),
        "4_every_seed_gains": len(seeds) == 5 and all(s["extra_found"] > 0 for s in seeds),
        "5_gain_with_late_labels": late_labels is not None and late_labels["extra_found"] > 0,
        "6_average_precision_holds": main["mean_average_precision_change"] >= -MAXIMUM_AP_LOSS,
    }
    return {"needed_extra": needed, "rules": rules, "promote": all(rules.values())}
