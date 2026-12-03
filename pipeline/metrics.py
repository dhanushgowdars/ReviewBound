"""Dataset-label metrics only; evaluation labels never enter review allocation."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import math

from core.review_policy import _integer


def _amount_values(amounts: Iterable[object]) -> tuple[int, int, Decimal]:
    known_count = 0
    missing_count = 0
    known_sum = Decimal(0)
    for value in amounts:
        if value is None or value == "":
            missing_count += 1
            continue
        if isinstance(value, bool):
            raise ValueError("TransactionAmt must be finite or missing")
        try:
            number = float(value)
        except (TypeError, ValueError) as exc:
            raise ValueError("TransactionAmt must be finite or missing") from exc
        if not math.isfinite(number):
            raise ValueError("TransactionAmt must be finite or missing")
        known_count += 1
        known_sum += Decimal(str(value))
    return known_count, missing_count, known_sum


def _amount_summary(amounts: Iterable[object]) -> dict[str, int | float]:
    known_count, missing_count, known_sum = _amount_values(amounts)
    return {
        "known_count": known_count,
        "missing_count": missing_count,
        "known_amount_sum_dataset_usd": float(known_sum),
    }


def evaluate_amount_coverage(
    selected_ids: Iterable[object],
    cohort_rows: Iterable[Mapping[str, object]],
    evaluation_labels: Iterable[Mapping[str, object]],
) -> dict[str, dict[str, int | float]]:
    """Aggregate authorized dataset-USD coverage without exposing membership."""
    rows = list(cohort_rows)
    labels_input = list(evaluation_labels)
    selected = _unique_ids(selected_ids, "selected_ids")
    amounts: dict[int, object] = {}
    for row in rows:
        if not isinstance(row, Mapping) or not {"TransactionID", "TransactionAmt"} <= row.keys():
            raise ValueError("cohort rows require TransactionID and TransactionAmt")
        identifier = _integer(row["TransactionID"], "TransactionID")
        if identifier in amounts:
            raise ValueError("TransactionID must be unique across the cohort")
        amounts[identifier] = row["TransactionAmt"]
    metrics = evaluate_selection(selected, amounts, labels_input)
    label_map = {
        _integer(row["TransactionID"], "label TransactionID"): int(row["isFraud"])
        for row in labels_input
    }
    positives = {identifier for identifier, label in label_map.items() if label == 1}
    found = selected & positives
    missed = positives - selected
    unnecessary = selected - positives
    category_ids = {
        "cohort_positives": positives, "found_positives": found,
        "missed_positives": missed, "unnecessary_reviews": unnecessary,
    }
    exact = {
        category: _amount_values(amounts[i] for i in identifiers)
        for category, identifiers in category_ids.items()
    }
    result = {
        category: {
            "known_count": values[0], "missing_count": values[1],
            "known_amount_sum_dataset_usd": float(values[2]),
        }
        for category, values in exact.items()
    }
    for index in range(3):
        expected = exact["found_positives"][index] + exact["missed_positives"][index]
        if exact["cohort_positives"][index] != expected:
            raise ValueError("positive amount coverage does not reconcile")
    if metrics.tp != result["found_positives"]["known_count"] + result["found_positives"]["missing_count"]:
        raise ValueError("found-positive amount counts do not reconcile")
    if metrics.fn != result["missed_positives"]["known_count"] + result["missed_positives"]["missing_count"]:
        raise ValueError("missed-positive amount counts do not reconcile")
    if metrics.fp != result["unnecessary_reviews"]["known_count"] + result["unnecessary_reviews"]["missing_count"]:
        raise ValueError("unnecessary-review amount counts do not reconcile")
    return result


@dataclass(frozen=True)
class SelectionMetrics:
    total: int
    reviewed: int
    tp: int
    fp: int
    fn: int
    tn: int
    precision: float | None
    recall: float | None
    false_positives_per_1000: float | None
    found_labeled_ids: tuple[int, ...]
    missed_labeled_ids: tuple[int, ...]


@dataclass(frozen=True)
class DailyCapacityCeiling:
    day: int
    volume: int
    positive_labels: int
    slots: int
    maximum_found: int


@dataclass(frozen=True)
class CapacityCeiling:
    total_positive_labels: int
    maximum_found: int
    ceiling_recall: float | None
    actual_found: int
    actual_to_maximum: float | None
    days: tuple[DailyCapacityCeiling, ...]


def _unique_ids(values: Iterable[object], name: str) -> set[int]:
    result = set()
    for value in values:
        identifier = _integer(value, name)
        if identifier in result:
            raise ValueError(f"{name} contains duplicate IDs")
        result.add(identifier)
    return result


def evaluate_selection(
    selected_ids: Iterable[object],
    cohort_ids: Iterable[object],
    evaluation_labels: Iterable[Mapping[str, object]],
) -> SelectionMetrics:
    """Join a selection to separate TransactionID/isFraud evaluation rows.

    Cohort IDs and label IDs must match exactly and be unique after numeric ID
    normalization. Labels must be numeric binary values (0/1). Undefined ratios
    are None, including false positives per 1,000 for an empty cohort. Found and
    missed dataset-positive IDs are returned in numeric order; their lengths are
    TP and FN. No analyst judgments, savings or payment outcomes are inferred.
    """
    cohort = _unique_ids(cohort_ids, "cohort_ids")
    selected = _unique_ids(selected_ids, "selected_ids")
    if not selected <= cohort:
        raise ValueError("selected_ids contains IDs outside the evaluation cohort")
    labels = {}
    for row in evaluation_labels:
        if not isinstance(row, Mapping) or not {"TransactionID", "isFraud"} <= row.keys():
            raise ValueError("evaluation labels require TransactionID and isFraud")
        identifier = _integer(row["TransactionID"], "label TransactionID")
        if identifier in labels:
            raise ValueError("evaluation labels contain duplicate IDs")
        label = row["isFraud"]
        if not isinstance(label, (int, float)) or label not in (0, 1):
            raise ValueError("isFraud must be numeric binary 0 or 1")
        labels[identifier] = label
    if labels.keys() != cohort:
        raise ValueError("label IDs must match the evaluation cohort exactly")

    positives = {identifier for identifier, label in labels.items() if label == 1}
    found = tuple(sorted(selected & positives))
    missed = tuple(sorted(positives - selected))
    total, reviewed = len(cohort), len(selected)
    tp, fn = len(found), len(missed)
    fp = reviewed - tp
    tn = total - tp - fp - fn
    return SelectionMetrics(
        total, reviewed, tp, fp, fn, tn,
        tp / reviewed if reviewed else None,
        tp / len(positives) if positives else None,
        fp * 1000 / total if total else None,
        found, missed,
    )


def evaluate_capacity_ceiling(
    selected_ids: Iterable[object],
    cohort_rows: Iterable[Mapping[str, object]],
    evaluation_labels: Iterable[Mapping[str, object]],
    capacity: int | float | Decimal | str,
) -> CapacityCeiling:
    """Calculate the label-aware daily oracle only after a queue is fixed.

    The ceiling assumes perfect ranking within each day but cannot exceed that
    day's exact floor(capacity * volume) slots. The supplied actual selection
    must contain exactly that many IDs per day, proving the comparison uses the
    same daily allocation budget. Undefined ratios remain None.
    """
    rows = list(cohort_rows)
    labels_input = list(evaluation_labels)
    selected_input = list(selected_ids)
    if isinstance(capacity, bool) or not isinstance(capacity, (int, float, Decimal, str)):
        raise ValueError("capacity must be a finite share between 0 and 1")
    try:
        share = Decimal(str(capacity))
    except InvalidOperation as exc:
        raise ValueError("capacity must be a finite share between 0 and 1") from exc
    if not share.is_finite() or not 0 <= share <= 1:
        raise ValueError("capacity must be a finite share between 0 and 1")

    id_to_day = {}
    volumes = Counter()
    for row in rows:
        if not isinstance(row, Mapping) or not {"TransactionID", "TransactionDT"} <= row.keys():
            raise ValueError("cohort rows require TransactionID and TransactionDT")
        identifier = _integer(row["TransactionID"], "TransactionID")
        relative_time = _integer(row["TransactionDT"], "TransactionDT")
        if identifier in id_to_day:
            raise ValueError("TransactionID must be unique across the cohort")
        if relative_time < 0:
            raise ValueError("TransactionDT must be nonnegative")
        day = relative_time // 86_400
        id_to_day[identifier] = day
        volumes[day] += 1

    metrics = evaluate_selection(
        selected_input, id_to_day.keys(), labels_input
    )
    label_map = {}
    for row in labels_input:
        identifier = _integer(row["TransactionID"], "label TransactionID")
        label_map[identifier] = int(row["isFraud"])

    positives = Counter()
    for identifier, label in label_map.items():
        if label == 1:
            positives[id_to_day[identifier]] += 1
    selected_by_day = Counter(id_to_day[_integer(value, "selected_ids")]
                              for value in selected_input)
    rational_share = Fraction(share)
    daily = []
    for day in sorted(volumes):
        slots = rational_share.numerator * volumes[day] // rational_share.denominator
        if selected_by_day[day] != slots:
            raise ValueError("actual selection must match exact daily capacity slots")
        daily.append(DailyCapacityCeiling(
            day=day,
            volume=volumes[day],
            positive_labels=positives[day],
            slots=slots,
            maximum_found=min(positives[day], slots),
        ))
    maximum = sum(item.maximum_found for item in daily)
    total_positives = sum(positives.values())
    if metrics.tp > maximum:
        raise ValueError("actual found labels cannot exceed the oracle ceiling")
    return CapacityCeiling(
        total_positive_labels=total_positives,
        maximum_found=maximum,
        ceiling_recall=maximum / total_positives if total_positives else None,
        actual_found=metrics.tp,
        actual_to_maximum=metrics.tp / maximum if maximum else None,
        days=tuple(daily),
    )
