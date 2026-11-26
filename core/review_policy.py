"""Shared after-close daily allocator for any frozen, label-free score source."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction


POLICY_VERSION = "daily-top-share-v1"
SECONDS_PER_DAY = 86400


def _integer(value: object, name: str) -> int:
    """Accept integer IDs/times, including integer text from CSV; never truncate."""
    if isinstance(value, bool) or not isinstance(value, (int, str)):
        raise ValueError(f"{name} must be an integer or integer text")
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be an integer or integer text") from exc


@dataclass(frozen=True)
class Selection:
    transaction_id: int
    transaction_dt: int
    score: int | float | Decimal
    day: int
    rank: int  # One-based rank within this day's queue.
    policy_version: str
    capacity: Decimal
    reason: str


def allocate_daily(
    rows: Iterable[Mapping[str, object]],
    capacity: int | float | Decimal | str,
    *,
    closed_before: int,
) -> list[Selection]:
    """Select floor(capacity * day volume), returning day/rank ordered records.

    Rows require TransactionID, TransactionDT and a finite numeric score. Extra
    fields (including labels) are never read. Scores are retained unchanged.
    Capacity floats mean their decimal spelling, e.g. 0.29 means exactly 29/100;
    pass Decimal or decimal text when specifying more precise shares.

    The caller supplies the complete cohort for every included day and attests
    that all events before closed_before (relative seconds) have arrived. Every
    included day must end at or before that watermark, otherwise the entire call
    fails. A watermark cannot itself detect missing source rows. This is a batch
    allocator, not an incremental queue; never pass an incomplete day or a split
    fragment as a complete day. Retain source/model/feature provenance alongside
    these records via transaction_id; no score is recomputed here.
    """
    if isinstance(capacity, bool) or not isinstance(capacity, (int, float, Decimal, str)):
        raise ValueError("capacity must be a finite share between 0 and 1")
    try:
        share = Decimal(str(capacity))
    except InvalidOperation as exc:
        raise ValueError("capacity must be a finite share between 0 and 1") from exc
    if not share.is_finite() or not 0 <= share <= 1:
        raise ValueError("capacity must be a finite share between 0 and 1")
    watermark = _integer(closed_before, "closed_before")
    if watermark < 0:
        raise ValueError("closed_before must be nonnegative")

    days = defaultdict(list)
    seen = set()
    # Validate the entire input, even unselected rows and zero-capacity days.
    for row in rows:
        if not isinstance(row, Mapping) or not {"TransactionID", "TransactionDT", "score"} <= row.keys():
            raise ValueError("rows require TransactionID, TransactionDT and score")
        identifier = _integer(row["TransactionID"], "TransactionID")
        time = _integer(row["TransactionDT"], "TransactionDT")
        if identifier in seen:
            raise ValueError("TransactionID must be unique across the cohort")
        seen.add(identifier)
        if time < 0:
            raise ValueError("TransactionDT must be nonnegative")
        day = time // SECONDS_PER_DAY
        if (day + 1) * SECONDS_PER_DAY > watermark:
            raise ValueError("allocation requires a complete, closed day")
        score = row["score"]
        if isinstance(score, bool) or not isinstance(score, (int, float, Decimal)):
            raise ValueError("score must be finite and numeric")
        if not Decimal(str(score)).is_finite():
            raise ValueError("score must be finite and numeric")
        # Exact comparison avoids Decimal context rounding when negating scores.
        days[day].append((Fraction(score), time, identifier, score))

    rational_share = Fraction(share)
    selected = []
    for day, entries in sorted(days.items()):
        slots = rational_share.numerator * len(entries) // rational_share.denominator
        ranked = sorted(entries, key=lambda item: (-item[0], item[1], item[2]))
        for rank, (_, time, identifier, score) in enumerate(ranked[:slots], start=1):
            selected.append(Selection(
                identifier, time, score, day, rank, POLICY_VERSION, share,
                f"Relative day {day}: rank {rank} within {slots} slots from "
                f"{len(entries)} transactions at capacity {share}; descending score, "
                "then ascending TransactionDT and numeric TransactionID",
            ))
    return selected
