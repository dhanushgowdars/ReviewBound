"""Dataset-label metrics only; evaluation labels never enter review allocation."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from core.review_policy import _integer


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
