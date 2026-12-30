"""One row per payment: the 16 released inputs next to the 23 experimental ones."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import groupby
import sys

import numpy as np

from core.features import FeatureReplay
from experiments.features import NAMES, RecentBehaviour


@dataclass(frozen=True)
class FeatureTable:
    ids: np.ndarray
    times: np.ndarray
    released: list[dict[str, object]]  # Exactly what core.features returns today.
    recent: np.ndarray                 # Rows by experiments.features.NAMES; missing is NaN.

    @property
    def days(self) -> np.ndarray:
        return self.times // 86_400


def build_table(payments: Iterable[Mapping[str, object]]) -> FeatureTable:
    """Replay payments once, in time order, through both calculators. No label is accepted."""
    released_engine, recent_engine = FeatureReplay(), RecentBehaviour()
    ids: list[int] = []
    times: list[int] = []
    released: list[dict[str, object]] = []
    recent: list[np.ndarray] = []
    for when, group in groupby(payments, key=lambda row: int(row["TransactionDT"])):
        rows = [{name: sys.intern(value) if isinstance(value, str) else value
                 for name, value in row.items()} for row in group]
        if any("isFraud" in row for row in rows):
            raise ValueError("payments must not carry labels")
        old = released_engine.process_timestamp(rows)
        new = recent_engine.process_timestamp(rows)
        released.extend(old)
        recent.append(np.array(
            [[np.nan if vector[name] is None else vector[name] for name in NAMES]
             for vector in new], dtype=np.float32))
        ids.extend(int(row["TransactionID"]) for row in rows)
        times.extend([when] * len(rows))
    if not ids:
        raise ValueError("no payments")
    table = FeatureTable(np.array(ids, np.int64), np.array(times, np.int64), released,
                         np.concatenate(recent))
    if np.isinf(table.recent).any():
        raise ValueError("an experimental input is infinite")
    return table
