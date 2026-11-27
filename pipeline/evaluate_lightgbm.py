"""Execute and evaluate the bounded P2-T2 CPU LightGBM experiment."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import subprocess
import time
from dataclasses import asdict
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss

from core.review_policy import allocate_daily
from pipeline.evaluate_validation import CAPACITIES
from pipeline.metrics import evaluate_capacity_ceiling, evaluate_selection
from pipeline.train_baseline import (
    DEFAULT_SETTINGS,
    RunData,
    dependency_versions,
    memory_snapshot,
    python_runtime,
    stream_run_data,
)
from pipeline.train_lightgbm import (
    EARLY_STOPPING_ROUNDS,
    LIGHTGBM_CONFIGURATIONS,
    LIGHTGBM_SEED,
    LIGHTGBM_THREADS,
    MAX_ESTIMATORS,
    LightGBMTrainingResult,
    read_training_times,
    train_lightgbm,
)


ARTIFACT_RELOAD_TOLERANCE = 1e-12
PHASE1_REPORT = Path("artifacts/p1_t5_full/run-1/evaluation_report.json")
P2_T1_REPORT = Path("artifacts/p2_t1_tree_full/evaluation_report.json")
PROVENANCE_FILES = (
    "core/features.py",
    "core/review_policy.py",
    "pipeline/cohort.py",
    "pipeline/evaluate_lightgbm.py",
    "pipeline/evaluate_tree.py",
    "pipeline/metrics.py",
    "pipeline/preprocess.py",
    "pipeline/split.py",
    "pipeline/train_baseline.py",
    "pipeline/train_lightgbm.py",
    "docs/FEATURE_CONTRACT.md",
    "docs/EVALUATION_CONTRACT.md",
    "docs/phases/phase-2.md",
    "requirements.txt",
)


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _selected_digest(identifiers: list[int]) -> str:
    payload = ",".join(str(identifier) for identifier in identifiers).encode("ascii")
    return hashlib.sha256(payload).hexdigest()


def _dependencies() -> dict[str, str]:
    return {**dependency_versions(), "lightgbm": importlib.metadata.version("lightgbm")}


def _provenance(root: Path) -> dict[str, object]:
    files = {}
    for relative in PROVENANCE_FILES:
        path = root / relative
        if not path.is_file():
            raise FileNotFoundError(f"required provenance file is missing: {relative}")
        files[relative] = _file_hash(path)
    try:
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, check=True,
            capture_output=True, text=True,
        ).stdout.strip()
        dirty = bool(subprocess.run(
            ["git", "status", "--porcelain"], cwd=root, check=True,
            capture_output=True, text=True,
        ).stdout.strip())
    except (OSError, subprocess.CalledProcessError):
        head, dirty = "unavailable", None
    return {"git_head": head, "working_tree_dirty": dirty, "files_sha256": files}


def _reference_report(root: Path, relative: Path, expected_task: str) -> dict[str, object]:
    path = root / relative
    if not path.is_file():
        return {"status": "missing local ignored artifact", "required_path": str(relative)}
    report = json.loads(path.read_text(encoding="utf-8"))
    if report.get("result_kind") != "validation" or report.get("cohort", {}).get("rows") != 115_790:
        raise ValueError(f"local {expected_task} reference is not the frozen validation report")
    return {
        "status": "loaded",
        "artifact_sha256": _file_hash(path),
        "cohort": report["cohort"],
        "rankers": report["rankers"],
    }


def evaluate_refitted_lightgbm(
    data: RunData,
    training: LightGBMTrainingResult,
) -> tuple[dict[str, object], np.ndarray]:
    """Freeze refitted risk scores, allocate queues, then reveal labels."""
    started = time.perf_counter()
    transformed = training.refit.preprocessor.transform(data.validation_features)
    scores = np.asarray(training.refit.model.booster_.predict(transformed), dtype=float)
    labels = np.asarray(data.validation_labels, dtype=np.int8)
    cohort_rows = [
        {"TransactionID": identifier, "TransactionDT": relative_time}
        for identifier, relative_time in zip(data.validation_ids, data.validation_times)
    ]
    score_rows = [
        {"TransactionID": row["TransactionID"], "TransactionDT": row["TransactionDT"],
         "score": float(score)}
        for row, score in zip(cohort_rows, scores)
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
        ceiling = evaluate_capacity_ceiling(
            selected_ids, cohort_rows, label_rows, capacity
        )
        capacities[capacity] = {
            "reviewed": metrics.reviewed,
            "tp": metrics.tp,
            "fp": metrics.fp,
            "fn": metrics.fn,
            "tn": metrics.tn,
            "precision": metrics.precision,
            "recall": metrics.recall,
            "false_positives_per_1000": metrics.false_positives_per_1000,
            "maximum_found": ceiling.maximum_found,
            "ceiling_recall": ceiling.ceiling_recall,
            "actual_found_divided_by_maximum": ceiling.actual_to_maximum,
            "selected_ids_sha256": _selected_digest(selected_ids),
        }
    positives = int(labels.sum())
    prevalence = positives / len(labels)
    selected = training.search.selected
    return ({
        "schema_version": 1,
        "result_kind": "smoke" if data.mode == "smoke" else "validation",
        "result_label": (
            "SMOKE RESULT — development subset, not a validation estimate"
            if data.mode == "smoke"
            else "P2-T2 VALIDATION RESULT — complete relative days 102–140"
        ),
        "score_interpretation": (
            "LightGBM outputs are uncalibrated risk scores, not fraud probabilities."
        ),
        "cohort": {
            "rows": len(labels),
            "positive_labels": positives,
            "negative_labels": len(labels) - positives,
            "prevalence": prevalence,
            "prevalence_only_brier_reference": prevalence * (1.0 - prevalence),
            "first_day": data.validation_first_day,
            "last_day": data.validation_last_day,
        },
        "selected_training_tail_configuration": {
            **asdict(selected.configuration),
            "best_iteration": selected.best_iteration,
            "tail_average_precision": selected.tail_average_precision,
        },
        "average_precision": float(average_precision_score(labels, scores)),
        "brier_score_uncalibrated": float(brier_score_loss(labels, scores)),
        "capacities": capacities,
        "evaluation_seconds": time.perf_counter() - started,
        "memory_after_evaluation": memory_snapshot(),
        "limitations": [
            "retrospective dataset-label validation",
            "uncalibrated risk score",
            "no final model or operating capacity selected",
            "no final-test label accessed",
        ],
    }, scores)


def _trial_manifest(training: LightGBMTrainingResult) -> list[dict[str, object]]:
    return [
        {**asdict(trial), "configuration": asdict(trial.configuration)}
        for trial in training.search.trials
    ]


def save_artifacts(
    root: Path,
    directory: Path,
    data: RunData,
    training: LightGBMTrainingResult,
    report: dict[str, object],
    expected_scores: np.ndarray,
) -> dict[str, object]:
    directory.mkdir(parents=True, exist_ok=True)
    search_preprocessor_path = directory / "search_prefix_preprocessor.joblib"
    preprocessor_path = directory / "full_preprocessor.joblib"
    model_path = directory / "lightgbm_selected.joblib"
    joblib.dump(training.search.preprocessor, search_preprocessor_path)
    joblib.dump(training.refit.preprocessor, preprocessor_path)
    joblib.dump(training.refit.model, model_path)

    reloaded_preprocessor = joblib.load(preprocessor_path)
    reloaded_model = joblib.load(model_path)
    reloaded_matrix = reloaded_preprocessor.transform(data.validation_features)
    reloaded_scores = np.asarray(reloaded_model.booster_.predict(reloaded_matrix), dtype=float)
    maximum_difference = float(np.max(np.abs(expected_scores - reloaded_scores)))
    reload_ok = bool(np.allclose(
        expected_scores, reloaded_scores,
        rtol=0.0, atol=ARTIFACT_RELOAD_TOLERANCE,
    ))
    if not reload_ok:
        raise RuntimeError("reloaded LightGBM artifacts changed validation risk scores")

    selected = training.search.selected
    manifest = {
        "schema_version": 1,
        "task": "P2-T2",
        "result_kind": report["result_kind"],
        "source_sha256": data.source_sha256,
        "python": python_runtime(),
        "dependencies": _dependencies(),
        "provenance": _provenance(root),
        "fixed_settings": {
            "boosting_type": "gbdt",
            "objective": "binary",
            "early_stopping_metric": "average_precision",
            "maximum_estimators": MAX_ESTIMATORS,
            "early_stopping_rounds": EARLY_STOPPING_ROUNDS,
            "subsample": 1.0,
            "colsample_bytree": 1.0,
            "class_weight": None,
            "seed": LIGHTGBM_SEED,
            "deterministic": True,
            "force_col_wise": True,
            "cpu_threads": LIGHTGBM_THREADS,
            "search_configurations": [asdict(item) for item in LIGHTGBM_CONFIGURATIONS],
        },
        "chronological_search_split": {
            "prefix_rows": training.search.prefix_rows,
            "tail_rows": training.search.tail_rows,
            "prefix_last_time": training.search.prefix_last_time,
            "tail_first_time": training.search.tail_first_time,
            "prefix_class_counts": {
                str(key): value for key, value in training.search.prefix_class_counts.items()
            },
            "tail_class_counts": {
                str(key): value for key, value in training.search.tail_class_counts.items()
            },
            "transformed_prefix_shape": list(training.search.transformed_prefix_shape),
            "transformed_tail_shape": list(training.search.transformed_tail_shape),
            "preprocessing_fit": "chronological prefix only",
        },
        "search_results": _trial_manifest(training),
        "selected": {
            "configuration": asdict(selected.configuration),
            "best_iteration": selected.best_iteration,
            "tail_average_precision": selected.tail_average_precision,
            "tie_breakers": [
                "fewer boosting iterations", "fewer leaves", "shallower depth",
                "larger min_child_samples", "lower learning rate",
            ],
        },
        "full_refit": {
            "training_rows": training.refit.training_rows,
            "class_counts": {
                str(key): value for key, value in training.refit.class_counts.items()
            },
            "transformed_shape": list(training.refit.transformed_shape),
            "n_estimators": training.refit.model.n_estimators,
            "preprocessing_fit": "all frozen training rows",
        },
        "feature_names": list(training.refit.preprocessor.feature_names),
        "runtime_seconds": {
            "stream": data.stream_seconds,
            "search": training.search.search_seconds,
            "full_refit": training.refit.fit_seconds,
            "evaluation": report["evaluation_seconds"],
        },
        "memory": {
            "after_stream": data.memory,
            "after_search": training.search.memory,
            "after_full_refit": training.refit.memory,
            "after_evaluation": report["memory_after_evaluation"],
        },
        "artifact_reload_verification": {
            "rows_scored": len(expected_scores),
            "maximum_absolute_score_difference": maximum_difference,
            "relative_tolerance": 0.0,
            "absolute_tolerance": ARTIFACT_RELOAD_TOLERANCE,
            "within_tolerance": reload_ok,
        },
        "artifact_files_sha256": {
            path.name: _file_hash(path)
            for path in (search_preprocessor_path, preprocessor_path, model_path)
        },
    }
    (directory / "training_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (directory / "evaluation_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest


def run_once(root: Path, mode: str) -> tuple[dict[str, object], dict[str, object]]:
    source = root / "data" / "raw" / "train_transaction.csv"
    data = stream_run_data(source, mode, settings=DEFAULT_SETTINGS)
    times = read_training_times(source, len(data.train_features), data.source_sha256)
    training = train_lightgbm(data.train_features, data.train_labels, times)
    report, scores = evaluate_refitted_lightgbm(data, training)
    report["references"] = {
        "phase1": _reference_report(root, PHASE1_REPORT, "Phase 1"),
        "p2_t1": _reference_report(root, P2_T1_REPORT, "P2-T1"),
    }
    directory = root / "artifacts" / (
        "p2_t2_lightgbm_smoke" if mode == "smoke" else "p2_t2_lightgbm_full"
    )
    manifest = save_artifacts(root, directory, data, training, report, scores)
    return report, manifest


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("smoke", "full"), required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    report, manifest = run_once(root, args.mode)
    print(json.dumps({
        "mode": args.mode,
        "cohort": report["cohort"],
        "selected": report["selected_training_tail_configuration"],
        "average_precision": report["average_precision"],
        "brier_score_uncalibrated": report["brier_score_uncalibrated"],
        "successful_searches": sum(
            item["status"] == "ok" for item in manifest["search_results"]
        ),
        "failed_searches": sum(
            item["status"] == "failed" for item in manifest["search_results"]
        ),
        "references": {
            key: value["status"] for key, value in report["references"].items()
        },
        "artifact_reload": manifest["artifact_reload_verification"],
    }, sort_keys=True))


if __name__ == "__main__":
    main()
