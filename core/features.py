"""Point-in-time transaction features for the frozen scoring contract.

The caller must pass complete, chronological timestamp groups to FeatureReplay.
The batch adapter sorts by relative time and numeric transaction ID, then uses
that same replay. Neither the ID nor the timestamp is a model feature.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import groupby
import math


ALLOWED_CURRENT_FIELDS = (
    "TransactionAmt", "ProductCD", "card1", "card2", "card3", "card4",
    "card5", "card6", "addr1", "addr2", "P_emaildomain", "R_emaildomain",
)


def _category(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    value = str(value).strip()
    return value or None


def _amount(value: object) -> float | None:
    if _category(value) is None:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("TransactionAmt must be numeric or missing") from exc
    if not math.isfinite(number):
        raise ValueError("TransactionAmt must be finite or missing")
    return number


def _time(row: Mapping[str, object]) -> int:
    value = row["TransactionDT"]
    if isinstance(value, bool):
        raise ValueError("TransactionDT must be a nonnegative integer")
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("TransactionDT must be a nonnegative integer") from exc
    if number < 0 or str(value).strip() != str(number):
        raise ValueError("TransactionDT must be a nonnegative integer")
    return number


def _id(row: Mapping[str, object]) -> int:
    try:
        return int(row["TransactionID"])
    except (KeyError, TypeError, ValueError, OverflowError) as exc:
        raise ValueError("TransactionID must be numeric for deterministic order") from exc


@dataclass
class _History:
    transactions: int = 0
    observed_amounts: int = 0
    amount_sum: float = 0.0

    def add(self, amount: float | None) -> None:
        self.transactions += 1
        if amount is not None:
            self.observed_amounts += 1
            self.amount_sum += amount

    def features(self) -> tuple[int, float | None]:
        mean = self.amount_sum / self.observed_amounts if self.observed_amounts else None
        return self.transactions, mean


class FeatureReplay:
    """Incremental replay over complete timestamp groups in increasing order."""

    def __init__(self) -> None:
        self._last_time: int | None = None
        self._card_history: dict[str, _History] = {}
        self._proxy_history: dict[tuple[str, str, str], _History] = {}

    def process_timestamp(self, rows: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
        if not rows:
            raise ValueError("timestamp group must not be empty")
        time = _time(rows[0])
        if self._last_time is not None and time <= self._last_time:
            raise ValueError("timestamp groups must be strictly increasing")
        if any(_time(row) != time for row in rows):
            raise ValueError("timestamp group contains different times")

        # Prepare every input before changing history, then score against one snapshot.
        prepared = []
        for row in rows:
            current = {
                name: _amount(row.get(name)) if name == "TransactionAmt" else _category(row.get(name))
                for name in ALLOWED_CURRENT_FIELDS
            }
            card = current["card1"]
            addr = current["addr1"]
            email = current["P_emaildomain"]
            proxy = (card, addr, email) if card is not None and addr is not None and email is not None else None
            prepared.append((_id(row), current, card, proxy))

        vectors = []
        for _, current, card, proxy in prepared:
            card_count, card_mean = self._card_history[card].features() if card in self._card_history else (0, None)
            proxy_count, proxy_mean = self._proxy_history[proxy].features() if proxy in self._proxy_history else (0, None)
            vectors.append({
                **current,
                "card1_prior_count": card_count if card is not None else None,
                "card1_prior_mean_amount": card_mean if card is not None else None,
                "proxy_prior_count": proxy_count if proxy is not None else None,
                "proxy_prior_mean_amount": proxy_mean if proxy is not None else None,
            })

        for _, current, card, proxy in sorted(prepared, key=lambda item: item[0]):
            if card is not None:
                self._card_history.setdefault(card, _History()).add(current["TransactionAmt"])
            if proxy is not None:
                self._proxy_history.setdefault(proxy, _History()).add(current["TransactionAmt"])
        self._last_time = time
        return vectors


def batch_features(rows: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
    """Return features in input order, using the same timeline as incremental replay."""
    ordered = sorted(enumerate(rows), key=lambda item: (_time(item[1]), _id(item[1])))
    result: list[dict[str, object] | None] = [None] * len(rows)
    replay = FeatureReplay()
    for _, group in groupby(ordered, key=lambda item: _time(item[1])):
        batch = list(group)
        vectors = replay.process_timestamp([row for _, row in batch])
        for (index, _), vector in zip(batch, vectors):
            result[index] = vector
    return result
