"""Retrospective questions about saved scores. Nothing here feeds a model.

Label delays are assumptions. The dataset does not say when a fraud was reported, so "available
after 7 days" means: pretend each fraud became known exactly 7 days after the payment.
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Sequence
import math

import numpy as np

DAY = 86_400
GROUPS = ("U", "S0", "S1", "Missing")


def known_history(
    proxy: Sequence[str], times: np.ndarray, labels: np.ndarray, delay_days: int,
) -> tuple[np.ndarray, np.ndarray]:
    """Group every payment by what was known about its proxy just before it.

    U: no strictly earlier payment. S0: earlier payments, no available fraud label. S1: at least
    one available fraud label. Missing: no proxy. A label from time s is available at time t only
    if s + delay < t. Also returns the time of the latest available fraud, or -1.
    """
    if delay_days < 0:
        raise ValueError("a delay cannot be negative")
    first: dict[str, int] = {}
    frauds: dict[str, list[int]] = {}
    for i in np.argsort(times, kind="stable"):
        key = proxy[i]
        if key:
            first.setdefault(key, int(times[i]))
            if labels[i]:
                frauds.setdefault(key, []).append(int(times[i]))
    group = np.empty(len(times), dtype=object)
    latest = np.full(len(times), -1, np.int64)
    for i, key in enumerate(proxy):
        when = int(times[i])
        if not key:
            group[i] = "Missing"
            continue
        known = frauds.get(key, ())
        n = bisect_left(known, when - delay_days * DAY)
        if n:
            latest[i] = known[n - 1]
        group[i] = "S1" if n else "S0" if first[key] < when else "U"
    return group, latest


def daily_slots(days: np.ndarray, share: tuple[int, int] = (1, 100)) -> dict[int, int]:
    return {int(day): int(n) * share[0] // share[1]
            for day, n in zip(*np.unique(days, return_counts=True))}


def top_per_day(days: np.ndarray, times: np.ndarray, ids: np.ndarray, slots: dict[int, int],
                *best_first: np.ndarray, allowed: np.ndarray | None = None) -> np.ndarray:
    """Fill each day's slots. Larger keys win, then the earlier time, then the smaller ID."""
    order = np.lexsort((ids, times, *(-np.asarray(key, float) for key in reversed(best_first)), days))
    if allowed is not None:
        order = order[allowed[order]]
    chosen = np.zeros(len(ids), bool)
    ordered_days = days[order]
    for day, count in slots.items():
        start, end = np.searchsorted(ordered_days, (day, day + 1))
        chosen[order[start:min(end, start + count)]] = True
    return chosen


def rule_queue(days, times, ids, slots, latest, fallback) -> np.ndarray:
    """R: payments whose proxy has an available fraud, most recent first, then A0's order."""
    known = latest >= 0
    recency = np.where(known, latest - times, 0)  # Closer to zero is more recent.
    return top_per_day(days, times, ids, slots, known, recency, np.where(known, 0, fallback))


def known_first_queue(days, times, ids, slots, latest, fallback) -> np.ndarray:
    """R2: the same payments first, but ordered by A0's score instead of recency."""
    return top_per_day(days, times, ids, slots, latest >= 0, fallback)


def by_day(mask: np.ndarray, days: np.ndarray, all_days: Sequence[int]) -> np.ndarray:
    counts = dict(zip(*np.unique(days[mask], return_counts=True)))
    return np.array([int(counts.get(day, 0)) for day in all_days])


def block_bootstrap(
    windows: Sequence[Sequence[int]], length: int, *, draws: int = 2_000, seed: int = 20_261_126,
) -> dict[str, float]:
    """Resample runs of neighbouring days inside each window, never across two windows.

    Each entry is one day's difference between two setups, so both always use the same days.
    """
    if length < 1 or any(length > len(window) for window in windows):
        raise ValueError("blocks must fit inside every window")
    rng = np.random.default_rng(seed)
    totals = np.zeros(draws)
    for window in windows:
        values = np.asarray(window)
        blocks = math.ceil(len(values) / length)
        starts = rng.integers(0, len(values) - length + 1, size=(draws, blocks))
        picked = (starts[:, :, None] + np.arange(length)).reshape(draws, -1)[:, :len(values)]
        totals += values[picked].sum(axis=1)
    low, high = np.percentile(totals, (2.5, 97.5))
    return {"point": float(sum(map(sum, windows))), "mean": float(totals.mean()), "low": float(low),
            "high": float(high), "at_or_below_zero": float((totals <= 0).mean())}
