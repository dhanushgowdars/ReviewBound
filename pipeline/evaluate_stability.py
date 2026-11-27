"""Run the frozen P2-T3 rolling-origin, ablation, and identity-slice checks."""

from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.metadata
import json
import platform
import subprocess
import sys
import time
import warnings
from collections import Counter
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Sequence

import numpy as np
from lightgbm import LGBMClassifier
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.tree import DecisionTreeClassifier

from core.features import ALLOWED_CURRENT_FIELDS, FeatureReplay
from core.review_policy import allocate_daily
from pipeline.cohort import APPROVED_RULES
from pipeline.evaluate_tree import TREE_CONFIGURATIONS, TREE_SEED
from pipeline.evaluate_validation import CAPACITIES
from pipeline.metrics import evaluate_capacity_ceiling, evaluate_selection
from pipeline.preprocess import FEATURE_VARIANTS, FittedPreprocessor, fit_preprocessor
from pipeline.split import FROZEN_CONTRACT, period_for_time
from pipeline.train_baseline import DEFAULT_SETTINGS, memory_snapshot, read_permitted_label
from pipeline.train_lightgbm import (
    LIGHTGBM_SEED,
    LIGHTGBM_THREADS,
    LightGBMConfiguration,
    _classifier,
)
from scripts.inspect_dataset import sha256_file


IDENTITY_SOURCE_SHA256 = "b63c725d8377be90a995268d97f347c17d456b95db45807adcf9f59cd603c37c"
ROLLING_FOLDS = ((1, 40, 41, 60), (1, 60, 61, 80), (1, 80, 81, 100))
SMOKE_FOLD = (1, 8, 9, 10)
LIGHTGBM_CONFIGURATION = LightGBMConfiguration(31, 8, 0.07, 100)
LIGHTGBM_ITERATIONS = 626
PROVENANCE_FILES = (
    "core/features.py",
    "core/review_policy.py",
    "pipeline/cohort.py",
    "pipeline/evaluate_stability.py",
    "pipeline/evaluate_tree.py",
    "pipeline/evaluate_validation.py",
    "pipeline/metrics.py",
    "pipeline/preprocess.py",
    "pipeline/split.py",
    "pipeline/train_baseline.py",
    "pipeline/train_lightgbm.py",
    "requirements.txt",
    "docs/FEATURE_CONTRACT.md",
    "docs/EVALUATION_CONTRACT.md",
    "docs/phases/phase-2.md",
)
VALIDATION_RULE = next(rule for rule in APPROVED_RULES if rule.period == "validation")


@dataclass(frozen=True)
class StabilityData:
    source_sha256: str
    features: list[dict[str, object]]
    ids: list[int]
    times: list[int]
    labels: list[int]
    train_indices: tuple[int, ...]
    validation_indices: tuple[int, ...]
    rows_read: int
    stream_seconds: float
    memory: dict[str, int | None]


@dataclass(frozen=True)
class FrozenModel:
    name: str
    kind: str
    model: object
    settings: dict[str, object]
    fit_seconds: float
    convergence_warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class FrozenSuite:
    preprocessor: FittedPreprocessor
    models: tuple[FrozenModel, ...]
    training_rows: int
    class_counts: dict[int, int]
    transformed_shape: tuple[int, int]
    fit_seconds: float
    memory: dict[str, int | None]


def _digest_ids(values: Sequence[int]) -> str:
    return hashlib.sha256(",".join(str(value) for value in values).encode("ascii")).hexdigest()


def _digest_scores(ids: Sequence[int], scores: np.ndarray) -> str:
    digest = hashlib.sha256()
    digest.update(np.asarray(ids, dtype="<i8").tobytes())
    digest.update(np.asarray(scores, dtype="<f8").tobytes())
    return digest.hexdigest()


def _metric(value: int, denominator: int) -> float | None:
    return value / denominator if denominator else None


def fold_indices(days: Sequence[int], fold: tuple[int, int, int, int]) -> tuple[tuple[int, ...], tuple[int, ...]]:
    train_first, train_last, evaluation_first, evaluation_last = fold
    if train_first > train_last or evaluation_first > evaluation_last or train_last >= evaluation_first:
        raise ValueError("fold must have a strictly earlier training-day interval")
    training = tuple(index for index, day in enumerate(days) if train_first <= day <= train_last)
    evaluation = tuple(index for index, day in enumerate(days) if evaluation_first <= day <= evaluation_last)
    if not training or not evaluation:
        raise ValueError("fold training and evaluation intervals must both contain rows")
    if max(days[index] for index in training) >= min(days[index] for index in evaluation):
        raise ValueError("fold training rows must precede evaluation rows")
    return training, evaluation


def _subset(values: Sequence, indices: Sequence[int]) -> list:
    return [values[index] for index in indices]


def preflight_sources(root: Path) -> dict[str, str]:
    transaction = root / "data" / "raw" / "train_transaction.csv"
    identity = root / "data" / "raw" / "train_identity.csv"
    for path in (transaction, identity):
        if not path.is_file():
            raise FileNotFoundError(f"required local source is missing: {path}")
    hashes = {
        "transaction": sha256_file(transaction),
        "identity": sha256_file(identity),
    }
    if hashes["transaction"] != FROZEN_CONTRACT.source_sha256:
        raise ValueError("transaction source SHA-256 disagrees with the frozen contract")
    if hashes["identity"] != IDENTITY_SOURCE_SHA256:
        raise ValueError("identity source SHA-256 disagrees with the frozen inventory")
    return hashes


def read_identity_membership(path: Path, expected_sha256: str) -> set[int]:
    if sha256_file(path) != expected_sha256:
        raise ValueError("identity source SHA-256 disagrees with the frozen inventory")
    identifiers: set[int] = set()
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if not header or header.count("TransactionID") != 1:
            raise ValueError("identity CSV requires one TransactionID column")
        index = header.index("TransactionID")
        for row in reader:
            identifier = int(row[index])
            if identifier in identifiers:
                raise ValueError("identity CSV contains duplicate TransactionID values")
            identifiers.add(identifier)
    if sha256_file(path) != expected_sha256:
        raise ValueError("identity source SHA-256 changed during membership scan")
    return identifiers


def stream_stability_data(source: Path) -> StabilityData:
    digest = sha256_file(source)
    if digest != FROZEN_CONTRACT.source_sha256:
        raise ValueError("transaction source SHA-256 disagrees with the frozen contract")
    started = time.perf_counter()
    replay = FeatureReplay()
    features: list[dict[str, object]] = []
    ids: list[int] = []
    times: list[int] = []
    labels: list[int] = []
    train_indices: list[int] = []
    validation_indices: list[int] = []
    rows_read = 0

    with source.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        required = ("TransactionID", "TransactionDT", "isFraud") + ALLOWED_CURRENT_FIELDS
        if not header or any(header.count(name) != 1 for name in required):
            raise ValueError("transaction CSV is missing a unique required stability column")
        indices = {name: header.index(name) for name in required}
        group_time: int | None = None
        group: list[tuple[list[str], dict[str, object]]] = []
        last_time: int | None = None
        stop = False

        def process_group() -> None:
            nonlocal stop
            if not group:
                return
            assert group_time is not None
            period = period_for_time(group_time, FROZEN_CONTRACT)
            if period == "final_test":
                stop = True
                return
            vectors = replay.process_timestamp([row for _, row in group])
            eligible = period == "train" or VALIDATION_RULE.includes(group_time)
            if not eligible:
                return
            for (raw, row), vector in zip(group, vectors):
                label = read_permitted_label(
                    period,
                    period == "validation",
                    lambda raw=raw: raw[indices["isFraud"]],
                )
                position = len(features)
                features.append(vector)
                ids.append(int(row["TransactionID"]))
                times.append(group_time)
                labels.append(label)
                if period == "train":
                    train_indices.append(position)
                else:
                    validation_indices.append(position)

        for raw in reader:
            relative_time = int(raw[indices["TransactionDT"]])
            if last_time is not None and relative_time < last_time:
                raise ValueError("transaction source must be chronological")
            last_time = relative_time
            if group_time is not None and relative_time != group_time:
                process_group()
                group.clear()
                if stop:
                    break
            if group_time != relative_time:
                group_time = relative_time
            row = {name: raw[index] for name, index in indices.items() if name != "isFraud"}
            group.append((raw, row))
            rows_read += 1
        if not stop:
            process_group()

    if sha256_file(source) != digest:
        raise ValueError("transaction source SHA-256 changed during stability stream")
    if len(train_indices) != FROZEN_CONTRACT.expected_counts[0]:
        raise ValueError("stability stream did not reproduce the frozen training count")
    if len(validation_indices) != VALIDATION_RULE.expected_eligible_count:
        raise ValueError("stability stream did not reproduce the approved validation cohort")
    return StabilityData(
        digest, features, ids, times, labels,
        tuple(train_indices), tuple(validation_indices), rows_read,
        time.perf_counter() - started, memory_snapshot(),
    )


def fit_frozen_suite(
    train_features: Sequence[dict[str, object]],
    train_labels: Sequence[int],
    input_fields: Sequence[str],
) -> FrozenSuite:
    if not train_features or len(train_features) != len(train_labels):
        raise ValueError("training features and labels must be nonempty and aligned")
    labels = np.asarray(train_labels, dtype=np.int8)
    counts = Counter(int(value) for value in labels)
    if set(counts) != {0, 1}:
        raise ValueError("each stability training fold requires both classes")
    started = time.perf_counter()
    preprocessor = fit_preprocessor(train_features, input_fields=input_fields)
    matrix = preprocessor.transform(train_features)
    models: list[FrozenModel] = []

    for c_value in DEFAULT_SETTINGS.c_grid:
        model = LogisticRegression(
            C=c_value,
            solver=DEFAULT_SETTINGS.solver,
            penalty=DEFAULT_SETTINGS.penalty,
            random_state=DEFAULT_SETTINGS.seed,
            tol=DEFAULT_SETTINGS.tolerance,
            max_iter=DEFAULT_SETTINGS.max_iterations,
            class_weight=DEFAULT_SETTINGS.class_weight,
        )
        fit_started = time.perf_counter()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ConvergenceWarning)
            model.fit(matrix, labels)
        convergence = tuple(
            str(item.message) for item in caught
            if issubclass(item.category, ConvergenceWarning)
        )
        models.append(FrozenModel(
            f"logistic_C={c_value:g}", "logistic", model,
            {
                "C": c_value, "solver": DEFAULT_SETTINGS.solver,
                "penalty": DEFAULT_SETTINGS.penalty, "seed": DEFAULT_SETTINGS.seed,
                "tolerance": DEFAULT_SETTINGS.tolerance,
                "max_iterations": DEFAULT_SETTINGS.max_iterations,
                "class_weight": DEFAULT_SETTINGS.class_weight,
                "iterations": int(np.max(model.n_iter_)),
                "converged": not convergence,
            },
            time.perf_counter() - fit_started, convergence,
        ))

    for max_depth, min_samples_leaf in TREE_CONFIGURATIONS:
        model = DecisionTreeClassifier(
            max_depth=max_depth,
            min_samples_leaf=min_samples_leaf,
            random_state=TREE_SEED,
            class_weight=None,
        )
        fit_started = time.perf_counter()
        model.fit(matrix, labels)
        models.append(FrozenModel(
            f"decision_tree_depth={max_depth}_leaf={min_samples_leaf}",
            "decision_tree", model,
            {
                "max_depth": max_depth, "min_samples_leaf": min_samples_leaf,
                "criterion": "gini", "seed": TREE_SEED, "class_weight": None,
            },
            time.perf_counter() - fit_started,
        ))

    lightgbm: LGBMClassifier = _classifier(
        LIGHTGBM_CONFIGURATION, n_estimators=LIGHTGBM_ITERATIONS
    )
    fit_started = time.perf_counter()
    lightgbm.fit(matrix, labels)
    models.append(FrozenModel(
        "lightgbm_selected_626", "lightgbm", lightgbm,
        {
            **asdict(LIGHTGBM_CONFIGURATION),
            "iterations": LIGHTGBM_ITERATIONS,
            "seed": LIGHTGBM_SEED,
            "threads": LIGHTGBM_THREADS,
            "class_weight": None,
            "selection_source": "P2-T2 chronological training-tail AP",
        },
        time.perf_counter() - fit_started,
    ))
    return FrozenSuite(
        preprocessor, tuple(models), len(train_features), dict(sorted(counts.items())),
        matrix.shape, time.perf_counter() - started, memory_snapshot(),
    )


def _model_scores(model: FrozenModel, matrix) -> np.ndarray:
    if model.kind == "lightgbm":
        return np.asarray(model.model.booster_.predict(matrix), dtype=float)
    return np.asarray(model.model.predict_proba(matrix)[:, 1], dtype=float)


def freeze_scores_and_queues(
    ids: Sequence[int],
    times: Sequence[int],
    labels: Sequence[int],
    scores: np.ndarray,
    *,
    capacities: Sequence[float] = CAPACITIES,
) -> dict[str, object]:
    if not ids or not (len(ids) == len(times) == len(labels) == len(scores)):
        raise ValueError("evaluation IDs, times, labels and scores must be nonempty and aligned")
    label_array = np.asarray(labels, dtype=np.int8)
    if not set(int(value) for value in label_array) <= {0, 1}:
        raise ValueError("evaluation labels must be binary")
    if not np.isfinite(scores).all():
        raise ValueError("risk scores must be finite")
    rows = [
        {"TransactionID": identifier, "TransactionDT": relative_time, "score": float(score)}
        for identifier, relative_time, score in zip(ids, times, scores)
    ]
    label_rows = [
        {"TransactionID": identifier, "isFraud": int(label)}
        for identifier, label in zip(ids, label_array)
    ]
    closed_before = (max(relative_time // 86_400 for relative_time in times) + 1) * 86_400
    capacity_results = {}
    selected_private = {}
    for capacity in capacities:
        selected = allocate_daily(rows, capacity, closed_before=closed_before)
        selected_ids = [item.transaction_id for item in selected]
        metrics = evaluate_selection(selected_ids, ids, label_rows)
        ceiling = evaluate_capacity_ceiling(selected_ids, rows, label_rows, capacity)
        key = str(capacity)
        selected_private[key] = tuple(selected_ids)
        capacity_results[key] = {
            "reviewed": metrics.reviewed,
            "tp": metrics.tp, "fp": metrics.fp, "fn": metrics.fn, "tn": metrics.tn,
            "precision": metrics.precision, "recall": metrics.recall,
            "false_positives_per_1000": metrics.false_positives_per_1000,
            "maximum_found": ceiling.maximum_found,
            "ceiling_recall": ceiling.ceiling_recall,
            "ceiling_efficiency": ceiling.actual_to_maximum,
            "selected_ids_sha256": _digest_ids(selected_ids),
        }
    positives = int(label_array.sum())
    return {
        "cohort": {
            "rows": len(ids), "positive_labels": positives,
            "negative_labels": len(ids) - positives,
            "prevalence": positives / len(ids),
            "first_day": min(value // 86_400 for value in times),
            "last_day": max(value // 86_400 for value in times),
        },
        "average_precision": (
            float(average_precision_score(label_array, scores)) if positives else None
        ),
        "brier_score_uncalibrated": float(brier_score_loss(label_array, scores)),
        "score_sha256": _digest_scores(ids, scores),
        "capacities": capacity_results,
        "_selected_ids": selected_private,
    }


def evaluate_identity_slices(
    parent: dict[str, object],
    ids: Sequence[int],
    times: Sequence[int],
    labels: Sequence[int],
    scores: np.ndarray,
    identity_ids: set[int],
) -> dict[str, object]:
    label_array = np.asarray(labels, dtype=np.int8)
    days = [value // 86_400 for value in times]
    id_to_day = dict(zip(ids, days))
    parent_selected = parent["_selected_ids"]
    result = {}
    for name, present in (("identity_present", True), ("identity_missing", False)):
        positions = [index for index, identifier in enumerate(ids) if (identifier in identity_ids) is present]
        slice_ids = [ids[index] for index in positions]
        slice_times = [times[index] for index in positions]
        slice_labels = label_array[positions]
        slice_scores = np.asarray(scores)[positions]
        label_rows = [
            {"TransactionID": identifier, "isFraud": int(label)}
            for identifier, label in zip(slice_ids, slice_labels)
        ]
        capacities = {}
        for capacity_key, selected_parent in parent_selected.items():
            selected = [identifier for identifier in selected_parent if identifier in set(slice_ids)]
            metrics = evaluate_selection(selected, slice_ids, label_rows)
            selected_day_slots = Counter(
                id_to_day[identifier] for identifier in selected_parent
            )
            positives_by_day = Counter(
                slice_times[index] // 86_400
                for index, label in enumerate(slice_labels) if label == 1
            )
            maximum = sum(
                min(count, selected_day_slots[day])
                for day, count in positives_by_day.items()
            )
            capacities[capacity_key] = {
                "reviewed": metrics.reviewed,
                "tp": metrics.tp, "fp": metrics.fp, "fn": metrics.fn, "tn": metrics.tn,
                "precision": metrics.precision, "recall": metrics.recall,
                "false_positives_per_1000": metrics.false_positives_per_1000,
                "maximum_found_under_parent_day_slots": maximum,
                "ceiling_efficiency": _metric(metrics.tp, maximum),
            }
        positives = int(slice_labels.sum())
        result[name] = {
            "rows": len(slice_ids), "positive_labels": positives,
            "negative_labels": len(slice_ids) - positives,
            "prevalence": _metric(positives, len(slice_ids)),
            "average_precision": (
                float(average_precision_score(slice_labels, slice_scores))
                if positives and len(slice_ids) else None
            ),
            "brier_score_uncalibrated": (
                float(brier_score_loss(slice_labels, slice_scores)) if len(slice_ids) else None
            ),
            "capacities": capacities,
        }
    return result


def _public_parent(parent: dict[str, object]) -> dict[str, object]:
    return {key: value for key, value in parent.items() if not key.startswith("_")}


def _cohort_specifications(data: StabilityData, mode: str) -> list[tuple[str, tuple[int, ...], tuple[int, ...], str]]:
    days = [value // 86_400 for value in data.times]
    if mode == "smoke":
        training, evaluation = fold_indices(days, SMOKE_FOLD)
        return [("smoke_train_days_1_8_eval_9_10", training, evaluation,
                 "SMOKE RESULT — development subset, not a stability estimate")]
    specifications = []
    for fold in ROLLING_FOLDS:
        training, evaluation = fold_indices(days, fold)
        name = f"rolling_train_days_{fold[0]}_{fold[1]}_eval_{fold[2]}_{fold[3]}"
        specifications.append((
            name, training, evaluation,
            "retrospective stability check; later-established settings reused",
        ))
    specifications.append((
        "p006_validation",
        data.train_indices,
        data.validation_indices,
        "P-006 validation; preprocessing/model fit only on original training split",
    ))
    return specifications


def execute_experiment(
    root: Path,
    mode: str,
    source_hashes: dict[str, str],
) -> dict[str, object]:
    started = time.perf_counter()
    data = stream_stability_data(root / "data" / "raw" / "train_transaction.csv")
    identity_ids = read_identity_membership(
        root / "data" / "raw" / "train_identity.csv", source_hashes["identity"]
    )
    cohorts = []
    for name, training_indices, evaluation_indices, interpretation in _cohort_specifications(data, mode):
        train_features = _subset(data.features, training_indices)
        train_labels = _subset(data.labels, training_indices)
        evaluation_features = _subset(data.features, evaluation_indices)
        evaluation_ids = _subset(data.ids, evaluation_indices)
        evaluation_times = _subset(data.times, evaluation_indices)
        evaluation_labels = _subset(data.labels, evaluation_indices)
        variants = []
        for variant_name, input_fields in FEATURE_VARIANTS.items():
            variant_started = time.perf_counter()
            suite = fit_frozen_suite(train_features, train_labels, input_fields)
            evaluation_matrix = suite.preprocessor.transform(evaluation_features)
            rankers = []
            for frozen_model in suite.models:
                scores = _model_scores(frozen_model, evaluation_matrix)
                parent = freeze_scores_and_queues(
                    evaluation_ids, evaluation_times, evaluation_labels, scores
                )
                slices = evaluate_identity_slices(
                    parent, evaluation_ids, evaluation_times, evaluation_labels,
                    scores, identity_ids,
                )
                rankers.append({
                    "name": frozen_model.name,
                    "kind": frozen_model.kind,
                    "settings": frozen_model.settings,
                    "fit_seconds": frozen_model.fit_seconds,
                    "convergence_warnings": list(frozen_model.convergence_warnings),
                    "parent": _public_parent(parent),
                    "identity_slices": slices,
                })
            variants.append({
                "name": variant_name,
                "input_fields": list(input_fields),
                "training_rows": suite.training_rows,
                "training_class_counts": {str(key): value for key, value in suite.class_counts.items()},
                "transformed_training_shape": list(suite.transformed_shape),
                "feature_names": list(suite.preprocessor.feature_names),
                "fit_seconds": suite.fit_seconds,
                "total_seconds": time.perf_counter() - variant_started,
                "memory_after_fit": suite.memory,
                "rankers": rankers,
            })
        cohorts.append({
            "name": name,
            "interpretation": interpretation,
            "training_rows": len(training_indices),
            "training_first_day": min(data.times[index] // 86_400 for index in training_indices),
            "training_last_day": max(data.times[index] // 86_400 for index in training_indices),
            "evaluation_rows": len(evaluation_indices),
            "evaluation_first_day": min(data.times[index] // 86_400 for index in evaluation_indices),
            "evaluation_last_day": max(data.times[index] // 86_400 for index in evaluation_indices),
            "variants": variants,
        })
    report = {
        "schema_version": 1,
        "task": "P2-T3",
        "result_kind": mode,
        "score_interpretation": "All model outputs are uncalibrated risk scores.",
        "experiment_freeze": {
            "rolling_folds": [list(fold) for fold in ROLLING_FOLDS],
            "feature_variants": {name: list(fields) for name, fields in FEATURE_VARIANTS.items()},
            "logistic_C": list(DEFAULT_SETTINGS.c_grid),
            "tree_configurations": [list(value) for value in TREE_CONFIGURATIONS],
            "lightgbm_configuration": asdict(LIGHTGBM_CONFIGURATION),
            "lightgbm_iterations": LIGHTGBM_ITERATIONS,
            "capacities": list(CAPACITIES),
            "no_search_or_early_stopping": True,
        },
        "source_sha256": source_hashes,
        "stream": {
            "rows_read": data.rows_read,
            "seconds": data.stream_seconds,
            "memory": data.memory,
        },
        "identity_membership_rows": len(identity_ids),
        "cohorts": cohorts,
        "total_seconds": time.perf_counter() - started,
        "memory_at_completion": memory_snapshot(),
        "limitations": [
            "rolling folds are retrospective stability checks using later-established settings",
            "dataset labels have the documented 120-day delay limitation",
            "identity presence is evaluation-only and never affects scores or queues",
            "no calibration, model selection, capacity selection, or final-test label access",
        ],
    }
    return report


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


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


def _dependencies() -> dict[str, str]:
    names = (
        "cloudpickle", "joblib", "lightgbm", "narwhals", "numpy",
        "scikit-learn", "scipy", "threadpoolctl",
    )
    return {name: importlib.metadata.version(name) for name in names}


def _save(root: Path, mode: str, report: dict[str, object]) -> Path:
    directory = root / "artifacts" / f"p2_t3_stability_{mode}"
    directory.mkdir(parents=True, exist_ok=True)
    report_path = directory / "evaluation_report.json"
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    manifest = {
        "schema_version": 1,
        "task": "P2-T3",
        "result_kind": mode,
        "source_sha256": report["source_sha256"],
        "python": {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
            "executable": sys.executable,
            "version_detail": sys.version,
        },
        "dependencies": _dependencies(),
        "provenance": _provenance(root),
        "experiment_freeze": report["experiment_freeze"],
        "runtime_seconds": report["total_seconds"],
        "memory_at_completion": report["memory_at_completion"],
        "report_sha256": _file_hash(report_path),
    }
    (directory / "run_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return report_path


def run_once(root: Path, mode: str) -> dict[str, object]:
    if mode not in {"smoke", "full"}:
        raise ValueError("mode must be smoke or full")
    source_hashes = preflight_sources(root)
    report = execute_experiment(root, mode, source_hashes)
    _save(root, mode, report)
    return report


def _summary(report: dict[str, object]) -> dict[str, object]:
    return {
        "result_kind": report["result_kind"],
        "cohorts": [
            {
                "name": cohort["name"],
                "training_rows": cohort["training_rows"],
                "evaluation_rows": cohort["evaluation_rows"],
                "variants": [
                    {
                        "name": variant["name"],
                        "rankers": [
                            {
                                "name": ranker["name"],
                                "average_precision": ranker["parent"]["average_precision"],
                                "recall_at_1_percent": ranker["parent"]["capacities"]["0.01"]["recall"],
                            }
                            for ranker in variant["rankers"]
                        ],
                    }
                    for variant in cohort["variants"]
                ],
            }
            for cohort in report["cohorts"]
        ],
        "total_seconds": report["total_seconds"],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("smoke", "full"), required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    print(json.dumps(_summary(run_once(root, args.mode)), sort_keys=True))


if __name__ == "__main__":
    main()
