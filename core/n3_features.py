"""The 38 N3 model inputs, under feature contract version 2 (D-014).

N3 reads 15 released inputs without the raw `card1` value, then the 23 recent-behaviour
inputs, in exactly the order the frozen M4B record lists. This module does not compute any
input itself. It runs the two calculators that produced N3's training and scoring rows:

- `core.features.FeatureReplay`, the released calculator that A0 uses today, and
- `experiments.features.RecentBehaviour`, the research calculator for the 23 inputs.

Reusing them, rather than copying them, keeps product, replay and research values identical
by construction (contract rule 7). Both files are pinned by hash: A0's runtime already checks
`core/features.py`, and `verify_sources` checks both against the hashes in the frozen M4B
record. The raw `card1` value still groups earlier payments, but it is never returned as an
input (rule 4). Only payments from strictly earlier seconds count (rule 3).

Categories are returned as cleaned text. Turning them into N3's category codes needs the
saved code table, which B1.2 delivers. N3 is not active, and nothing here scores a payment.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from hashlib import sha256
from itertools import groupby
import math
from pathlib import Path

import numpy as np

from core.features import ALLOWED_CURRENT_FIELDS, FeatureReplay, _id, _time
from experiments.features import NAMES as BEHAVIOUR_INPUTS, RecentBehaviour


FEATURE_VERSION = "n3-feature-contract-v2"
RELEASED_NUMERIC_INPUTS = (
    "TransactionAmt", "card1_prior_count", "card1_prior_mean_amount",
    "proxy_prior_count", "proxy_prior_mean_amount",
)
RELEASED_CATEGORY_INPUTS = (
    "ProductCD", "card2", "card3", "card4", "card5", "card6",
    "addr1", "addr2", "P_emaildomain", "R_emaildomain",
)
N3_INPUTS = RELEASED_NUMERIC_INPUTS + RELEASED_CATEGORY_INPUTS + BEHAVIOUR_INPUTS
CATEGORY_INPUTS = RELEASED_CATEGORY_INPUTS
NUMERIC_INPUTS = RELEASED_NUMERIC_INPUTS + BEHAVIOUR_INPUTS
EXCLUDED_INPUTS = ("card1",)  # Groups history only. Never a model input, never a reason.
# Source fields the 38 inputs may read. Nothing else in a row is looked at.
SOURCE_FIELDS = ("TransactionID", "TransactionDT") + ALLOWED_CURRENT_FIELDS
# The dataset label. Refused, as the research table refused it, so it cannot reach N3 by mistake.
LABEL_FIELDS = ("isFraud",)
# The calculators N3 was trained and confirmed with, as recorded in m4b_frozen.json.
SOURCE_SHA256 = {
    "core/features.py": "a0b3f45c0d457dfe0c32ace3e49180e7a885c73f55a7abe81feee733be0b4a08",
    "experiments/features.py": "1e46dc7dec1717bfd292e47014cf2f403be8ca253e80a308ae915908a4bb4972",
}

assert len(N3_INPUTS) == 38 and len(set(N3_INPUTS)) == 38
assert not set(EXCLUDED_INPUTS) & set(N3_INPUTS)


def verify_sources(root: Path | None = None) -> None:
    """Refuse to go on if either calculator differs from the one N3 was confirmed with."""
    root = Path(root) if root is not None else Path(__file__).resolve().parents[1]
    for relative, wanted in SOURCE_SHA256.items():
        if sha256((root / relative).read_bytes()).hexdigest() != wanted:
            raise ValueError(f"N3 feature source changed: {relative}")


def _refuse_labels(rows: Sequence[Mapping[str, object]]) -> None:
    if any(name in row for row in rows for name in LABEL_FIELDS):
        raise ValueError("payments must not carry labels")


class N3FeatureReplay:
    """Step-by-step calculator. Give it one complete second of payments at a time.

    All payments of one second are scored against the same earlier history, then added to it,
    so their order and IDs change nothing. A rejected second leaves the replay unusable, because
    one of the two calculators may already have moved on: start a new replay from the beginning.
    """

    def __init__(self) -> None:
        self._released = FeatureReplay()
        self._behaviour = RecentBehaviour()
        self._broken = False

    def process_timestamp(self, rows: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
        if self._broken:
            raise RuntimeError("this replay rejected an earlier second; start a new replay")
        _refuse_labels(rows)
        try:
            # The research calculator checks more (amount precision, duplicate IDs), and checks
            # everything before it changes any history, so it runs first.
            behaviour = self._behaviour.process_timestamp(rows)
            released = self._released.process_timestamp(rows)
        except Exception:
            self._broken = True
            raise
        return [_vector(old, new) for old, new in zip(released, behaviour, strict=True)]


def _vector(released: Mapping[str, object], behaviour: Mapping[str, object]) -> dict[str, object]:
    vector = {name: released[name] for name in RELEASED_NUMERIC_INPUTS + RELEASED_CATEGORY_INPUTS}
    vector.update((name, behaviour[name]) for name in BEHAVIOUR_INPUTS)
    return vector


def batch_n3_features(rows: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
    """Return the 38 inputs in input order, using the same timeline as step-by-step replay.

    Payments are ordered by time and then numeric ID, as A0's batch calculator orders them.
    The ID order inside a second cannot change any value.
    """
    _refuse_labels(rows)
    ordered = sorted(range(len(rows)), key=lambda i: (_time(rows[i]), _id(rows[i])))
    replay, result = N3FeatureReplay(), [None] * len(rows)
    for _, group in groupby(ordered, key=lambda i: _time(rows[i])):
        positions = list(group)
        for i, vector in zip(positions, replay.process_timestamp([rows[i] for i in positions])):
            result[i] = vector
    return result


def numeric_matrix(vectors: Sequence[Mapping[str, object]]) -> np.ndarray:
    """The 28 numeric inputs, in N3 order, as the research encoder gave them to the model.

    `float32`, missing as `NaN`. Category columns are not included: their codes come from the
    saved code table (B1.2).
    """
    values = np.empty((len(vectors), len(NUMERIC_INPUTS)), dtype=np.float32)
    for row, vector in enumerate(vectors):
        if tuple(vector) != N3_INPUTS:
            raise ValueError("an N3 vector must have exactly the 38 inputs in order")
        for column, name in enumerate(NUMERIC_INPUTS):
            value = vector[name]
            if value is None:
                values[row, column] = np.nan
            elif isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{name} must be a number or missing")
            elif not math.isfinite(value):
                raise ValueError(f"{name} must be finite or missing")
            else:
                values[row, column] = value
    return values
