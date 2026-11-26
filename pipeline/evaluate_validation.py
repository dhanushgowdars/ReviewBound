"""Run and compare P1-T5 risk rankings on the approved validation cohort."""

from __future__ import annotations

import argparse
import gc
import hashlib
import json
import math
import time
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss

from core.review_policy import allocate_daily
from core.rules import RULE_VERSION, rank_rule
from pipeline.metrics import evaluate_selection
from pipeline.train_baseline import (
    DEFAULT_SETTINGS,
    RunData,
    TrainingResult,
    memory_snapshot,
    save_training_artifacts,
    stream_run_data,
    train_logistic_candidates,
)


CAPACITIES = ("0.005", "0.01", "0.02", "0.05")
REPRODUCIBILITY_TOLERANCE = 1e-12


def _selected_digest(identifiers: list[int]) -> str:
    payload = ",".join(str(identifier) for identifier in identifiers).encode("ascii")
    return hashlib.sha256(payload).hexdigest()


def _amount_score(vector: dict[str, object]) -> float:
    value = vector.get("TransactionAmt")
    if value is None or value == "":
        return 0.0
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("TransactionAmt must be finite or missing")
    return max(number, 0.0)


def _coefficient_audit(
    result: TrainingResult,
    candidate_index: int,
    limit: int = 10,
) -> dict[str, object]:
    candidate = result.candidates[candidate_index]
    coefficients = candidate.model.coef_[0]
    pairs = list(zip(result.preprocessor.feature_names, coefficients))
    positive = sorted(pairs, key=lambda item: (-item[1], item[0]))[:limit]
    negative = sorted(pairs, key=lambda item: (item[1], item[0]))[:limit]
    forbidden = ("TransactionID", "TransactionDT", "isFraud", "DeviceType", "DeviceInfo")
    suspicious = sorted({name for name, _ in pairs if any(token in name for token in forbidden)})
    return {
        "largest_positive": [
            {"feature": name, "coefficient": float(value)} for name, value in positive
        ],
        "largest_negative": [
            {"feature": name, "coefficient": float(value)} for name, value in negative
        ],
        "excluded_field_matches": suspicious,
        "interpretation": "associations in the fitted retrospective benchmark; not causal effects",
    }


def _evaluate_scores(
    name: str,
    scores: np.ndarray,
    data: RunData,
    *,
    probabilities: np.ndarray | None,
    metadata: dict[str, object],
    coefficient_audit: dict[str, object] | None = None,
) -> dict[str, object]:
    labels = np.asarray(data.validation_labels, dtype=np.int8)
    if scores.shape != labels.shape:
        raise ValueError("validation scores and labels must align")
    score_rows = [
        {"TransactionID": identifier, "TransactionDT": relative_time, "score": float(score)}
        for identifier, relative_time, score
        in zip(data.validation_ids, data.validation_times, scores)
    ]
    label_rows = [
        {"TransactionID": identifier, "isFraud": int(label)}
        for identifier, label in zip(data.validation_ids, labels)
    ]
    capacities = {}
    for capacity in CAPACITIES:
        queue = allocate_daily(
            score_rows, capacity, closed_before=data.validation_closed_before
        )
        selected_ids = [selection.transaction_id for selection in queue]
        metrics = evaluate_selection(selected_ids, data.validation_ids, label_rows)
        capacities[capacity] = {
            "reviewed": metrics.reviewed,
            "tp": metrics.tp,
            "fp": metrics.fp,
            "fn": metrics.fn,
            "tn": metrics.tn,
            "precision": metrics.precision,
            "recall": metrics.recall,
            "false_positives_per_1000": metrics.false_positives_per_1000,
            "selected_ids_sha256": _selected_digest(selected_ids),
        }
    report = {
        "name": name,
        "metadata": metadata,
        "average_precision": float(average_precision_score(labels, scores)),
        "brier_score_uncalibrated": (
            float(brier_score_loss(labels, probabilities)) if probabilities is not None else None
        ),
        "capacities": capacities,
    }
    if coefficient_audit is not None:
        report["coefficient_audit"] = coefficient_audit
    return report


def evaluate_validation(data: RunData, result: TrainingResult) -> dict[str, object]:
    """Evaluate all predefined rankers through the same daily allocator."""
    started = time.perf_counter()
    transformed = result.preprocessor.transform(data.validation_features)
    rankers = []
    for index, candidate in enumerate(result.candidates):
        scores = candidate.model.decision_function(transformed)
        probabilities = candidate.model.predict_proba(transformed)[:, 1]
        rankers.append(_evaluate_scores(
            f"logistic_C={candidate.c:g}",
            np.asarray(scores, dtype=float),
            data,
            probabilities=np.asarray(probabilities, dtype=float),
            metadata={
                "kind": "uncalibrated_logistic_risk_score",
                "C": candidate.c,
                "converged": candidate.converged,
                "iterations": candidate.iterations,
                "convergence_warnings": list(candidate.convergence_warnings),
            },
            coefficient_audit=_coefficient_audit(result, index),
        ))

    rule_scores = np.asarray(
        [rank_rule(vector).score for vector in data.validation_features], dtype=float
    )
    rankers.append(_evaluate_scores(
        "historical_amount_rule", rule_scores, data, probabilities=None,
        metadata={"kind": "fixed_rule_risk_score", "rule_version": RULE_VERSION},
    ))
    amount_scores = np.asarray(
        [_amount_score(vector) for vector in data.validation_features], dtype=float
    )
    rankers.append(_evaluate_scores(
        "amount_only", amount_scores, data, probabilities=None,
        metadata={"kind": "amount_only_risk_score", "currency": "dataset USD"},
    ))

    positives = int(sum(data.validation_labels))
    prevalence = positives / len(data.validation_ids)
    return {
        "schema_version": 1,
        "result_kind": "smoke" if data.mode == "smoke" else "validation",
        "result_label": (
            "SMOKE RESULT — development subset, not a validation estimate"
            if data.mode == "smoke"
            else "P1-T5 VALIDATION RESULT — complete relative days 102–140"
        ),
        "score_interpretation": (
            "All outputs are risk scores. Logistic probabilities are uncalibrated; "
            "Brier scores are assessment evidence, not a calibration claim."
        ),
        "cohort": {
            "rows": len(data.validation_ids),
            "positive_labels": positives,
            "negative_labels": len(data.validation_ids) - positives,
            "prevalence": prevalence,
            "prevalence_only_brier_reference": prevalence * (1.0 - prevalence),
            "first_day": data.validation_first_day,
            "last_day": data.validation_last_day,
        },
        "capacities": list(CAPACITIES),
        "rankers": rankers,
        "evaluation_seconds": time.perf_counter() - started,
        "memory_after_evaluation": memory_snapshot(),
        "limitations": [
            "retrospective dataset-label evaluation",
            "no operating capacity selected",
            "no financial savings calculated",
            "no final-test label accessed",
        ],
    }


def _deterministic_view(report: dict[str, object]) -> dict[str, object]:
    return {
        "result_kind": report["result_kind"],
        "cohort": report["cohort"],
        "capacities": report["capacities"],
        "rankers": report["rankers"],
    }


def _compare_values(first, second, path="root") -> tuple[bool, float, list[str]]:
    if isinstance(first, dict) and isinstance(second, dict):
        if first.keys() != second.keys():
            return False, math.inf, [f"{path}: keys differ"]
        exact, maximum, differences = True, 0.0, []
        for key in first:
            same, delta, found = _compare_values(first[key], second[key], f"{path}.{key}")
            exact = exact and same
            maximum = max(maximum, delta)
            differences.extend(found)
        return exact, maximum, differences
    if isinstance(first, list) and isinstance(second, list):
        if len(first) != len(second):
            return False, math.inf, [f"{path}: lengths differ"]
        exact, maximum, differences = True, 0.0, []
        for index, (left, right) in enumerate(zip(first, second)):
            same, delta, found = _compare_values(left, right, f"{path}[{index}]")
            exact = exact and same
            maximum = max(maximum, delta)
            differences.extend(found)
        return exact, maximum, differences
    if isinstance(first, float) and isinstance(second, float):
        delta = abs(first - second)
        return first == second, delta, [] if first == second else [path]
    return first == second, 0.0 if first == second else math.inf, [] if first == second else [path]


def compare_reports(first: dict[str, object], second: dict[str, object]) -> dict[str, object]:
    left, right = _deterministic_view(first), _deterministic_view(second)
    exact, maximum, differences = _compare_values(left, right)
    first_hashes = [
        capacity["selected_ids_sha256"]
        for ranker in first["rankers"] for capacity in ranker["capacities"].values()
    ]
    second_hashes = [
        capacity["selected_ids_sha256"]
        for ranker in second["rankers"] for capacity in ranker["capacities"].values()
    ]
    return {
        "exact_aggregate_equality": exact,
        "maximum_absolute_float_difference": maximum,
        "numerical_tolerance": REPRODUCIBILITY_TOLERANCE,
        "within_tolerance": maximum <= REPRODUCIBILITY_TOLERANCE,
        "selected_id_hashes_equal": first_hashes == second_hashes,
        "differing_paths": differences[:50],
    }


def run_once(root: Path, mode: str, directory: Path) -> tuple[dict[str, object], bool]:
    source = root / "data" / "raw" / "train_transaction.csv"
    data = stream_run_data(source, mode, settings=DEFAULT_SETTINGS)
    result = train_logistic_candidates(
        data.train_features, data.train_labels, settings=DEFAULT_SETTINGS
    )
    save_training_artifacts(result, data, directory, root)
    report = evaluate_validation(data, result)
    (directory / "evaluation_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    converged = all(candidate.converged for candidate in result.candidates)
    return report, converged


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("smoke", "full"), required=True)
    parser.add_argument("--repeat", type=int, default=1)
    args = parser.parse_args()
    if args.repeat <= 0:
        raise SystemExit("--repeat must be positive")
    if args.mode == "smoke" and args.repeat != 1:
        raise SystemExit("smoke mode must use --repeat 1")

    root = Path(__file__).resolve().parents[1]
    artifact_root = root / "artifacts" / (
        "p1_t5_smoke" if args.mode == "smoke" else "p1_t5_full"
    )
    reports = []
    convergence = []
    for index in range(1, args.repeat + 1):
        report, converged = run_once(root, args.mode, artifact_root / f"run-{index}")
        reports.append(report)
        convergence.append(converged)
        print(json.dumps({
            "mode": args.mode,
            "run": index,
            "cohort": report["cohort"],
            "all_candidates_converged": converged,
            "artifact_directory": str(artifact_root / f"run-{index}"),
        }, sort_keys=True))
        gc.collect()

    if len(reports) == 2:
        comparison = compare_reports(reports[0], reports[1])
        (artifact_root / "reproducibility.json").write_text(
            json.dumps(comparison, indent=2, sort_keys=True) + "\n", encoding="utf-8"
        )
        print(json.dumps({"reproducibility": comparison}, sort_keys=True))
        if not comparison["within_tolerance"] or not comparison["selected_id_hashes_equal"]:
            raise SystemExit("full repeats were not reproducible within the declared tolerance")
    if not all(convergence):
        raise SystemExit("one or more logistic candidates did not converge; see manifests")


if __name__ == "__main__":
    main()
