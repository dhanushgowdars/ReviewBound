"""Train and evaluate the four prespecified P2-T1 shallow tree references."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import time
from collections import Counter
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import joblib
import numpy as np
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.tree import DecisionTreeClassifier

from core.review_policy import allocate_daily
from pipeline.evaluate_validation import CAPACITIES
from pipeline.metrics import evaluate_capacity_ceiling, evaluate_selection
from pipeline.preprocess import FittedPreprocessor, fit_preprocessor
from pipeline.train_baseline import (
    DEFAULT_SETTINGS,
    RunData,
    dependency_versions,
    memory_snapshot,
    python_runtime,
    stream_run_data,
)


TREE_SEED = 20_261_126
TREE_CONFIGURATIONS = ((3, 100), (3, 500), (4, 100), (4, 500))
PHASE1_REPORT = Path("artifacts/p1_t5_full/run-1/evaluation_report.json")
PROVENANCE_FILES = (
    "core/features.py",
    "core/review_policy.py",
    "pipeline/cohort.py",
    "pipeline/evaluate_tree.py",
    "pipeline/metrics.py",
    "pipeline/preprocess.py",
    "pipeline/split.py",
    "pipeline/train_baseline.py",
    "docs/FEATURE_CONTRACT.md",
    "docs/EVALUATION_CONTRACT.md",
    "docs/PHASE_1_RESULTS.md",
    "docs/phases/phase-2.md",
    "requirements.txt",
)


@dataclass(frozen=True)
class TreeCandidate:
    max_depth: int
    min_samples_leaf: int
    model: DecisionTreeClassifier
    fit_seconds: float


@dataclass(frozen=True)
class TreeTrainingResult:
    preprocessor: FittedPreprocessor
    candidates: tuple[TreeCandidate, ...]
    training_rows: int
    class_counts: dict[int, int]
    transform_shape: tuple[int, int]
    fit_seconds: float
    memory: dict[str, int | None]


def train_tree_candidates(
    train_features: Sequence[dict[str, object]],
    train_labels: Sequence[int],
) -> TreeTrainingResult:
    """Fit one training-only sparse preprocessor and exactly four fixed trees."""
    if len(train_features) != len(train_labels) or not train_features:
        raise ValueError("training features and labels must be nonempty and aligned")
    labels = np.asarray(train_labels, dtype=np.int8)
    class_counts = Counter(int(value) for value in labels)
    if set(class_counts) != {0, 1}:
        raise ValueError("tree training requires both binary classes")

    started = time.perf_counter()
    preprocessor = fit_preprocessor(train_features)
    transformed = preprocessor.transform(train_features)
    candidates = []
    for max_depth, min_samples_leaf in TREE_CONFIGURATIONS:
        model = DecisionTreeClassifier(
            max_depth=max_depth,
            min_samples_leaf=min_samples_leaf,
            random_state=TREE_SEED,
            class_weight=None,
        )
        candidate_started = time.perf_counter()
        model.fit(transformed, labels)
        candidates.append(TreeCandidate(
            max_depth=max_depth,
            min_samples_leaf=min_samples_leaf,
            model=model,
            fit_seconds=time.perf_counter() - candidate_started,
        ))
    return TreeTrainingResult(
        preprocessor=preprocessor,
        candidates=tuple(candidates),
        training_rows=len(train_features),
        class_counts=dict(sorted(class_counts.items())),
        transform_shape=transformed.shape,
        fit_seconds=time.perf_counter() - started,
        memory=memory_snapshot(),
    )


def _selected_digest(identifiers: list[int]) -> str:
    payload = ",".join(str(identifier) for identifier in identifiers).encode("ascii")
    return hashlib.sha256(payload).hexdigest()


def evaluate_tree_candidates(
    data: RunData,
    result: TreeTrainingResult,
) -> dict[str, object]:
    """Freeze tree scores, allocate label-free queues, then reveal labels."""
    started = time.perf_counter()
    transformed = result.preprocessor.transform(data.validation_features)
    labels = np.asarray(data.validation_labels, dtype=np.int8)
    cohort_rows = [
        {"TransactionID": identifier, "TransactionDT": relative_time}
        for identifier, relative_time in zip(data.validation_ids, data.validation_times)
    ]
    label_rows = [
        {"TransactionID": identifier, "isFraud": int(label)}
        for identifier, label in zip(data.validation_ids, labels)
    ]
    rankers = []
    for candidate in result.candidates:
        scores = np.asarray(candidate.model.predict_proba(transformed)[:, 1], dtype=float)
        score_rows = [
            {"TransactionID": row["TransactionID"],
             "TransactionDT": row["TransactionDT"], "score": float(score)}
            for row, score in zip(cohort_rows, scores)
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
        rankers.append({
            "name": (
                f"decision_tree_depth={candidate.max_depth}_leaf={candidate.min_samples_leaf}"
            ),
            "metadata": {
                "kind": "uncalibrated_decision_tree_risk_score",
                "max_depth": candidate.max_depth,
                "min_samples_leaf": candidate.min_samples_leaf,
                "criterion": "gini",
                "seed": TREE_SEED,
                "class_weight": None,
                "fit_seconds": candidate.fit_seconds,
            },
            "average_precision": float(average_precision_score(labels, scores)),
            "brier_score_uncalibrated": float(brier_score_loss(labels, scores)),
            "capacities": capacities,
        })
    positives = int(labels.sum())
    prevalence = positives / len(labels)
    return {
        "schema_version": 1,
        "result_kind": "smoke" if data.mode == "smoke" else "validation",
        "result_label": (
            "SMOKE RESULT — development subset, not a validation estimate"
            if data.mode == "smoke"
            else "P2-T1 VALIDATION RESULT — complete relative days 102–140"
        ),
        "score_interpretation": (
            "Decision-tree outputs are uncalibrated risk scores, not fraud probabilities."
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
        "capacities": list(CAPACITIES),
        "rankers": rankers,
        "evaluation_seconds": time.perf_counter() - started,
        "memory_after_evaluation": memory_snapshot(),
        "limitations": [
            "retrospective dataset-label validation",
            "oracle ceiling uses labels only after actual queues are frozen",
            "no final model or operating capacity selected",
            "no final-test label accessed",
        ],
    }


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


def _phase1_reference(root: Path) -> dict[str, object]:
    path = root / PHASE1_REPORT
    if not path.is_file():
        return {
            "status": "missing local ignored artifact",
            "required_path": str(PHASE1_REPORT),
        }
    report = json.loads(path.read_text(encoding="utf-8"))
    if report.get("result_kind") != "validation" or report.get("cohort", {}).get("rows") != 115_790:
        raise ValueError("local Phase 1 reference is not the frozen validation report")
    return {
        "status": "loaded",
        "artifact_sha256": _file_hash(path),
        "cohort": report["cohort"],
        "rankers": report["rankers"],
    }


def save_tree_artifacts(
    result: TreeTrainingResult,
    data: RunData,
    report: dict[str, object],
    directory: Path,
    root: Path,
) -> None:
    directory.mkdir(parents=True, exist_ok=True)
    joblib.dump(result.preprocessor, directory / "preprocessor.joblib")
    model_paths = []
    for candidate in result.candidates:
        path = directory / (
            f"tree_depth_{candidate.max_depth}_leaf_{candidate.min_samples_leaf}.joblib"
        )
        joblib.dump(candidate.model, path)
        model_paths.append(path)
    manifest = {
        "schema_version": 1,
        "task": "P2-T1",
        "result_kind": report["result_kind"],
        "source_sha256": data.source_sha256,
        "python": python_runtime(),
        "dependencies": dependency_versions(),
        "provenance": _provenance(root),
        "parameters": {
            "configurations": [
                {"max_depth": depth, "min_samples_leaf": leaf}
                for depth, leaf in TREE_CONFIGURATIONS
            ],
            "seed": TREE_SEED,
            "class_weight": None,
            "criterion": "gini",
        },
        "training": {
            "rows": result.training_rows,
            "class_counts": {str(key): value for key, value in result.class_counts.items()},
            "transformed_shape": list(result.transform_shape),
            "fit_seconds": result.fit_seconds,
            "memory_after_training": result.memory,
        },
        "stream": {
            "rows_read": data.rows_read,
            "seconds": data.stream_seconds,
            "memory_after_stream": data.memory,
        },
        "feature_names": list(result.preprocessor.feature_names),
        "artifact_files_sha256": {
            path.name: _file_hash(path)
            for path in [directory / "preprocessor.joblib", *model_paths]
        },
    }
    (directory / "training_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (directory / "evaluation_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def run_once(root: Path, mode: str) -> dict[str, object]:
    source = root / "data" / "raw" / "train_transaction.csv"
    data = stream_run_data(source, mode, settings=DEFAULT_SETTINGS)
    result = train_tree_candidates(data.train_features, data.train_labels)
    report = evaluate_tree_candidates(data, result)
    report["phase1_reference"] = _phase1_reference(root)
    directory = root / "artifacts" / (
        "p2_t1_tree_smoke" if mode == "smoke" else "p2_t1_tree_full"
    )
    save_tree_artifacts(result, data, report, directory, root)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=("smoke", "full"), required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    report = run_once(root, args.mode)
    print(json.dumps({
        "mode": args.mode,
        "cohort": report["cohort"],
        "rankers": [
            {
                "name": ranker["name"],
                "average_precision": ranker["average_precision"],
                "brier_score_uncalibrated": ranker["brier_score_uncalibrated"],
            }
            for ranker in report["rankers"]
        ],
        "phase1_reference_status": report["phase1_reference"]["status"],
    }, sort_keys=True))


if __name__ == "__main__":
    main()
