"""Deterministic paired day-block bootstrap from frozen daily confusion totals."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence

import numpy as np


METRICS = ("precision", "recall", "false_positives_per_1000")
COUNT_FIELDS = ("tp", "fp", "fn", "tn")


def aggregate_counts(
    daily: Sequence[Mapping[str, int]],
    indices: Sequence[int],
) -> dict[str, int]:
    result = dict.fromkeys(COUNT_FIELDS, 0)
    for index in indices:
        if isinstance(index, bool) or not isinstance(index, (int, np.integer)):
            raise ValueError("bootstrap indices must be integers")
        if not 0 <= int(index) < len(daily):
            raise ValueError("bootstrap index is outside the day sequence")
        row = daily[int(index)]
        for field in COUNT_FIELDS:
            value = row.get(field)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"daily {field} must be a nonnegative integer")
            result[field] += value
    return result


def metric_values(counts: Mapping[str, int]) -> dict[str, float | None]:
    if any(field not in counts for field in COUNT_FIELDS):
        raise ValueError("counts require tp, fp, fn and tn")
    tp, fp, fn, tn = (counts[field] for field in COUNT_FIELDS)
    if any(isinstance(value, bool) or not isinstance(value, int) or value < 0
           for value in (tp, fp, fn, tn)):
        raise ValueError("confusion counts must be nonnegative integers")
    reviewed = tp + fp
    positives = tp + fn
    total = tp + fp + fn + tn
    return {
        "precision": tp / reviewed if reviewed else None,
        "recall": tp / positives if positives else None,
        "false_positives_per_1000": fp * 1000 / total if total else None,
    }


def sampled_day_indices(
    day_count: int,
    *,
    draws: int,
    seed: int,
) -> tuple[tuple[int, ...], ...]:
    if isinstance(day_count, bool) or not isinstance(day_count, int) or day_count <= 0:
        raise ValueError("day_count must be a positive integer")
    if isinstance(draws, bool) or not isinstance(draws, int) or draws <= 0:
        raise ValueError("draws must be a positive integer")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise ValueError("seed must be an integer")
    generated = np.random.default_rng(seed).integers(
        0, day_count, size=(draws, day_count), endpoint=False,
    )
    return tuple(tuple(int(value) for value in row) for row in generated)


def percentile_interval(
    values: Sequence[float],
    lower_percentile: float = 2.5,
    upper_percentile: float = 97.5,
) -> dict[str, float] | None:
    if not values:
        return None
    array = np.asarray(values, dtype=float)
    if not np.isfinite(array).all():
        raise ValueError("percentile values must be finite")
    if not 0 <= lower_percentile <= upper_percentile <= 100:
        raise ValueError("percentiles must be ordered within 0..100")
    lower, upper = np.percentile(
        array, [lower_percentile, upper_percentile], method="linear"
    )
    return {"lower": float(lower), "upper": float(upper)}


def _metric_summary(
    point: float | None,
    replicates: Sequence[float | None],
) -> dict[str, object]:
    defined = [value for value in replicates if value is not None]
    return {
        "point_estimate": point,
        "interval": percentile_interval(defined),
        "defined_replicates": len(defined),
        "undefined_replicates": len(replicates) - len(defined),
    }


def bootstrap_paired_day_metrics(
    daily_by_candidate: Mapping[str, Sequence[Mapping[str, int]]],
    *,
    challenger: str,
    draws: int = 2_000,
    seed: int = 20_261_126,
) -> dict[str, object]:
    """Resample one shared day-index matrix and compare frozen daily totals."""
    if challenger not in daily_by_candidate:
        raise ValueError("challenger must be present in daily_by_candidate")
    if len(daily_by_candidate) < 2:
        raise ValueError("paired bootstrap requires at least two candidates")
    names = tuple(daily_by_candidate)
    day_count = len(daily_by_candidate[challenger])
    if day_count <= 0:
        raise ValueError("paired bootstrap requires at least one day")
    expected_days = tuple(row.get("day") for row in daily_by_candidate[challenger])
    if len(set(expected_days)) != day_count:
        raise ValueError("candidate day values must be unique")
    for name, daily in daily_by_candidate.items():
        if len(daily) != day_count or tuple(row.get("day") for row in daily) != expected_days:
            raise ValueError(f"candidate {name} does not share the paired day sequence")
        aggregate_counts(daily, tuple(range(day_count)))

    samples = sampled_day_indices(day_count, draws=draws, seed=seed)
    sample_hash = hashlib.sha256(
        json.dumps(samples, separators=(",", ":")).encode("ascii")
    ).hexdigest()
    points = {
        name: metric_values(aggregate_counts(daily, tuple(range(day_count))))
        for name, daily in daily_by_candidate.items()
    }
    replicate_metrics: dict[str, dict[str, list[float | None]]] = {
        name: {metric: [] for metric in METRICS} for name in names
    }
    for indices in samples:
        for name, daily in daily_by_candidate.items():
            metrics = metric_values(aggregate_counts(daily, indices))
            for metric in METRICS:
                replicate_metrics[name][metric].append(metrics[metric])

    candidates = {
        name: {
            metric: _metric_summary(points[name][metric], replicate_metrics[name][metric])
            for metric in METRICS
        }
        for name in names
    }
    paired = {}
    for reference in names:
        if reference == challenger:
            continue
        comparison = {}
        for metric in METRICS:
            differences = []
            undefined = 0
            for left, right in zip(
                replicate_metrics[challenger][metric],
                replicate_metrics[reference][metric],
            ):
                if left is None or right is None:
                    differences.append(None)
                    undefined += 1
                else:
                    differences.append(left - right)
            point_left, point_right = points[challenger][metric], points[reference][metric]
            point = (
                point_left - point_right
                if point_left is not None and point_right is not None else None
            )
            defined = [value for value in differences if value is not None]
            comparison[metric] = {
                "point_estimate": point,
                "interval": percentile_interval(defined),
                "defined_replicates": len(defined),
                "undefined_replicates": undefined,
            }
        paired[f"{challenger}_minus_{reference}"] = comparison
    return {
        "seed": seed,
        "draws": draws,
        "unique_days": day_count,
        "day_values": list(expected_days),
        "sample_indices_sha256": sample_hash,
        "candidates": candidates,
        "paired_differences": paired,
    }
