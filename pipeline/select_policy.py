"""P2-T4 paired uncertainty, error analysis, and fail-closed selection gate."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import json
import math
import os
import platform
import subprocess
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Mapping, Sequence

import joblib
import numpy as np

from core.review_policy import allocate_daily
from pipeline.bootstrap import bootstrap_paired_day_metrics
from pipeline.evaluate_stability import IDENTITY_SOURCE_SHA256, read_identity_membership
from pipeline.evaluate_validation import CAPACITIES
from pipeline.metrics import evaluate_capacity_ceiling, evaluate_selection
from pipeline.split import FROZEN_CONTRACT
from pipeline.train_baseline import DEFAULT_SETTINGS, memory_snapshot, stream_run_data
from scripts.inspect_dataset import sha256_file


BOOTSTRAP_SEED = 20_261_126
BOOTSTRAP_DRAWS = 2_000
CHALLENGER = "lightgbm_selected_626"
REFERENCES = (
    "logistic_C=0.1", "logistic_C=1", "logistic_C=10",
    "decision_tree_depth=3_leaf=100", "decision_tree_depth=3_leaf=500",
    "decision_tree_depth=4_leaf=100", "decision_tree_depth=4_leaf=500",
)
ARTIFACT_PATHS = {
    "logistic_preprocessor": Path("artifacts/p1_t5_full/run-1/preprocessor.joblib"),
    "logistic_C=0.1": Path("artifacts/p1_t5_full/run-1/logistic_c_0.1.joblib"),
    "logistic_C=1": Path("artifacts/p1_t5_full/run-1/logistic_c_1.joblib"),
    "logistic_C=10": Path("artifacts/p1_t5_full/run-1/logistic_c_10.joblib"),
    "tree_preprocessor": Path("artifacts/p2_t1_tree_full/preprocessor.joblib"),
    "decision_tree_depth=3_leaf=100": Path("artifacts/p2_t1_tree_full/tree_depth_3_leaf_100.joblib"),
    "decision_tree_depth=3_leaf=500": Path("artifacts/p2_t1_tree_full/tree_depth_3_leaf_500.joblib"),
    "decision_tree_depth=4_leaf=100": Path("artifacts/p2_t1_tree_full/tree_depth_4_leaf_100.joblib"),
    "decision_tree_depth=4_leaf=500": Path("artifacts/p2_t1_tree_full/tree_depth_4_leaf_500.joblib"),
    "lightgbm_preprocessor": Path("artifacts/p2_t2_lightgbm_full/full_preprocessor.joblib"),
    CHALLENGER: Path("artifacts/p2_t2_lightgbm_full/lightgbm_selected.joblib"),
    "phase1_report": Path("artifacts/p1_t5_full/run-1/evaluation_report.json"),
    "tree_report": Path("artifacts/p2_t1_tree_full/evaluation_report.json"),
    "lightgbm_report": Path("artifacts/p2_t2_lightgbm_full/evaluation_report.json"),
    "stability_report": Path("artifacts/p2_t3_stability_full/evaluation_report.json"),
}
PROVENANCE_FILES = (
    "core/features.py", "core/review_policy.py",
    "pipeline/bootstrap.py", "pipeline/cohort.py", "pipeline/evaluate_stability.py",
    "pipeline/metrics.py", "pipeline/preprocess.py", "pipeline/select_policy.py",
    "pipeline/split.py", "pipeline/train_baseline.py",
    "docs/EVALUATION_CONTRACT.md", "docs/FEATURE_CONTRACT.md",
    "docs/phases/phase-2.md", "requirements.txt",
)


def evaluate_complexity_gate(
    *,
    budget_assumption: str | None,
    budget_capacity: str | None,
    simpler_reference: str,
    recall_difference_interval: Mapping[str, float] | None,
    guardrails_acceptable: bool,
    stability_resolved: bool,
    errors_reviewable: bool,
) -> dict[str, object]:
    if budget_assumption is None or budget_capacity is None:
        return {
            "status": "pending_budget",
            "selected_model": None,
            "selected_capacity": None,
            "reason": "No owner-approved analyst budget or acceptable false-positive assumption exists.",
        }
    if budget_capacity not in CAPACITIES:
        raise ValueError("budget capacity must be one of the prespecified capacities")
    interval_positive = (
        recall_difference_interval is not None
        and recall_difference_interval.get("lower") is not None
        and recall_difference_interval["lower"] > 0
    )
    if not all((interval_positive, guardrails_acceptable, stability_resolved, errors_reviewable)):
        return {
            "status": "retain_simpler",
            "selected_model": simpler_reference,
            "selected_capacity": budget_capacity,
            "reason": "At least one prespecified complexity condition failed.",
        }
    return {
        "status": "retain_complex",
        "selected_model": CHALLENGER,
        "selected_capacity": budget_capacity,
        "reason": "All prespecified complexity conditions passed under the stated assumption.",
    }


def _file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _canonical_hash(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _atomic_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(value, indent=2, sort_keys=True) + "\n"
    handle = tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", newline="\n", dir=path.parent,
        prefix=f".{path.name}.", suffix=".tmp", delete=False,
    )
    temporary = Path(handle.name)
    try:
        with handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary.exists():
            temporary.unlink()


def _artifact_hashes(root: Path) -> dict[str, str]:
    hashes = {}
    for name, relative in ARTIFACT_PATHS.items():
        path = root / relative
        if not path.is_file():
            raise FileNotFoundError(f"required frozen artifact is missing: {relative}")
        hashes[name] = _file_hash(path)
    return hashes


def _configuration(artifact_hashes: Mapping[str, str]) -> dict[str, object]:
    return {
        "task": "P2-T4",
        "validation_days": [102, 140],
        "validation_rows": 115_790,
        "capacities": list(CAPACITIES),
        "challenger": CHALLENGER,
        "references": list(REFERENCES),
        "bootstrap_seed": BOOTSTRAP_SEED,
        "bootstrap_draws": BOOTSTRAP_DRAWS,
        "artifact_sha256": dict(sorted(artifact_hashes.items())),
        "no_training": True,
        "no_bootstrap_reallocation": True,
    }


def _selected_digest(values: Sequence[int]) -> str:
    return hashlib.sha256(",".join(str(value) for value in values).encode("ascii")).hexdigest()


def _expected_capacity_hashes(root: Path) -> dict[str, dict[str, str]]:
    phase1 = json.loads((root / ARTIFACT_PATHS["phase1_report"]).read_text(encoding="utf-8"))
    trees = json.loads((root / ARTIFACT_PATHS["tree_report"]).read_text(encoding="utf-8"))
    lightgbm = json.loads((root / ARTIFACT_PATHS["lightgbm_report"]).read_text(encoding="utf-8"))
    result = {}
    for ranker in phase1["rankers"][:3]:
        result[ranker["name"]] = {
            capacity: values["selected_ids_sha256"]
            for capacity, values in ranker["capacities"].items()
        }
    for ranker in trees["rankers"]:
        result[ranker["name"]] = {
            capacity: values["selected_ids_sha256"]
            for capacity, values in ranker["capacities"].items()
        }
    result[CHALLENGER] = {
        capacity: values["selected_ids_sha256"]
        for capacity, values in lightgbm["capacities"].items()
    }
    return result


def _score_models(root: Path, validation_features: Sequence[dict[str, object]]) -> dict[str, np.ndarray]:
    logistic_preprocessor = joblib.load(root / ARTIFACT_PATHS["logistic_preprocessor"])
    logistic_matrix = logistic_preprocessor.transform(validation_features)
    scores = {}
    for name in REFERENCES[:3]:
        model = joblib.load(root / ARTIFACT_PATHS[name])
        scores[name] = np.asarray(model.decision_function(logistic_matrix), dtype=float)

    tree_preprocessor = joblib.load(root / ARTIFACT_PATHS["tree_preprocessor"])
    tree_matrix = tree_preprocessor.transform(validation_features)
    for name in REFERENCES[3:]:
        model = joblib.load(root / ARTIFACT_PATHS[name])
        scores[name] = np.asarray(model.predict_proba(tree_matrix)[:, 1], dtype=float)

    lightgbm_preprocessor = joblib.load(root / ARTIFACT_PATHS["lightgbm_preprocessor"])
    lightgbm_matrix = lightgbm_preprocessor.transform(validation_features)
    lightgbm = joblib.load(root / ARTIFACT_PATHS[CHALLENGER])
    scores[CHALLENGER] = np.asarray(
        lightgbm.booster_.predict(lightgbm_matrix), dtype=float
    )
    if any(len(values) != len(validation_features) or not np.isfinite(values).all()
           for values in scores.values()):
        raise ValueError("reloaded frozen models produced invalid validation scores")
    return scores


def _daily_totals(
    days: Sequence[int], labels: np.ndarray, selected: set[int], ids: Sequence[int],
) -> list[dict[str, int]]:
    totals = {}
    for day in sorted(set(days)):
        positions = [index for index, value in enumerate(days) if value == day]
        tp = sum(labels[index] == 1 and ids[index] in selected for index in positions)
        fp = sum(labels[index] == 0 and ids[index] in selected for index in positions)
        fn = sum(labels[index] == 1 and ids[index] not in selected for index in positions)
        tn = sum(labels[index] == 0 and ids[index] not in selected for index in positions)
        totals[day] = {"day": day, "tp": int(tp), "fp": int(fp), "fn": int(fn), "tn": int(tn)}
    return [totals[day] for day in sorted(totals)]


def _amount_group(value: object) -> str:
    if value is None or value == "":
        return "missing"
    amount = float(value)
    if amount <= 25:
        return "<=25"
    if amount <= 75:
        return "25-75"
    if amount <= 200:
        return "75-200"
    return ">200"


def _history_group(feature: Mapping[str, object]) -> str:
    card = feature.get("card1_prior_count") is not None
    proxy = feature.get("proxy_prior_count") is not None
    if card and proxy:
        return "card_and_proxy_available"
    if card:
        return "card_only_available"
    if proxy:
        return "proxy_only_available"
    return "neither_available"


def _group_summary(
    group_values: Sequence[str], ids: Sequence[int], days: Sequence[int],
    labels: np.ndarray, selected_ids: Sequence[int],
) -> dict[str, object]:
    selected = set(selected_ids)
    parent_slots = Counter(days[index] for index, identifier in enumerate(ids) if identifier in selected)
    summaries = {}
    for group in sorted(set(group_values)):
        positions = [index for index, value in enumerate(group_values) if value == group]
        group_ids = {ids[index] for index in positions}
        reviewed = sum(identifier in selected for identifier in group_ids)
        positives = sum(labels[index] == 1 for index in positions)
        tp = sum(labels[index] == 1 and ids[index] in selected for index in positions)
        fp = reviewed - tp
        fn = positives - tp
        tn = len(positions) - tp - fp - fn
        positives_by_day = Counter(days[index] for index in positions if labels[index] == 1)
        maximum = sum(min(count, parent_slots[day]) for day, count in positives_by_day.items())
        summaries[group] = {
            "rows": len(positions), "positive_labels": int(positives),
            "prevalence": positives / len(positions) if positions else None,
            "reviewed": reviewed, "tp": int(tp), "fp": int(fp),
            "fn": int(fn), "tn": int(tn),
            "precision": tp / reviewed if reviewed else None,
            "recall": tp / positives if positives else None,
            "false_positives_per_1000": fp * 1000 / len(positions) if positions else None,
            "maximum_found_under_parent_day_slots": int(maximum),
            "ceiling_misses": int(maximum - tp),
            "ceiling_efficiency": tp / maximum if maximum else None,
        }
    return summaries


def _identity_summary(
    identity_ids: set[int], ids: Sequence[int], days: Sequence[int], labels: np.ndarray,
    selected_ids: Sequence[int],
) -> dict[str, object]:
    values = ["identity_present" if identifier in identity_ids else "identity_missing" for identifier in ids]
    return _group_summary(values, ids, days, labels, selected_ids)


def _queue_evidence(
    ids: Sequence[int], times: Sequence[int], labels: np.ndarray,
    features: Sequence[dict[str, object]], scores: Mapping[str, np.ndarray],
    identity_ids: set[int], expected_hashes: Mapping[str, Mapping[str, str]],
) -> dict[str, object]:
    days = [value // 86_400 for value in times]
    label_rows = [
        {"TransactionID": identifier, "isFraud": int(label)}
        for identifier, label in zip(ids, labels)
    ]
    cohort_rows = [
        {"TransactionID": identifier, "TransactionDT": relative_time}
        for identifier, relative_time in zip(ids, times)
    ]
    product_groups = [str(feature.get("ProductCD") or "<MISSING>") for feature in features]
    amount_groups = [_amount_group(feature.get("TransactionAmt")) for feature in features]
    history_groups = [_history_group(feature) for feature in features]
    candidates = {}
    for name, candidate_scores in scores.items():
        score_rows = [
            {"TransactionID": identifier, "TransactionDT": relative_time, "score": float(score)}
            for identifier, relative_time, score in zip(ids, times, candidate_scores)
        ]
        capacities = {}
        for capacity in CAPACITIES:
            queue = allocate_daily(score_rows, capacity, closed_before=12_182_400)
            selected_ids = [item.transaction_id for item in queue]
            digest = _selected_digest(selected_ids)
            if digest != expected_hashes[name][capacity]:
                raise ValueError(f"reloaded {name} queue differs from preserved {capacity} result")
            metrics = evaluate_selection(selected_ids, ids, label_rows)
            ceiling = evaluate_capacity_ceiling(selected_ids, cohort_rows, label_rows, capacity)
            capacities[capacity] = {
                "selected_ids_sha256": digest,
                "reviewed": metrics.reviewed,
                "tp": metrics.tp, "fp": metrics.fp, "fn": metrics.fn, "tn": metrics.tn,
                "precision": metrics.precision, "recall": metrics.recall,
                "false_positives_per_1000": metrics.false_positives_per_1000,
                "maximum_found": ceiling.maximum_found,
                "ceiling_misses": ceiling.maximum_found - metrics.tp,
                "ceiling_efficiency": ceiling.actual_to_maximum,
                "daily": _daily_totals(days, labels, set(selected_ids), ids),
                "identity_slices": _identity_summary(
                    identity_ids, ids, days, labels, selected_ids
                ) if name == CHALLENGER else None,
                "error_groups": {
                    "product": _group_summary(product_groups, ids, days, labels, selected_ids),
                    "amount": _group_summary(amount_groups, ids, days, labels, selected_ids),
                    "history_availability": _group_summary(
                        history_groups, ids, days, labels, selected_ids
                    ),
                } if name == CHALLENGER else None,
            }
        candidates[name] = {"capacities": capacities}
    return {
        "cohort": {
            "rows": len(ids), "positive_labels": int(labels.sum()),
            "negative_labels": int(len(labels) - labels.sum()),
            "days": sorted(set(days)),
        },
        "candidates": candidates,
    }


def _daily_comparisons(queue_evidence: Mapping[str, object], capacity: str) -> dict[str, object]:
    challenger_daily = {
        row["day"]: row for row in queue_evidence["candidates"][CHALLENGER]["capacities"][capacity]["daily"]
    }
    result = {}
    for reference in REFERENCES:
        reference_daily = {
            row["day"]: row for row in queue_evidence["candidates"][reference]["capacities"][capacity]["daily"]
        }
        differences = {
            day: challenger_daily[day]["tp"] - reference_daily[day]["tp"]
            for day in challenger_daily
        }
        result[reference] = {
            "improved_days": sum(value > 0 for value in differences.values()),
            "deteriorated_days": sum(value < 0 for value in differences.values()),
            "tied_days": sum(value == 0 for value in differences.values()),
            "total_tp_difference": sum(differences.values()),
            "minimum_daily_tp_difference": min(differences.values()),
            "maximum_daily_tp_difference": max(differences.values()),
        }
    return result


def _analysis_from_checkpoint(checkpoint: Mapping[str, object]) -> dict[str, object]:
    queue_evidence = checkpoint["queue_evidence"]
    bootstrap = {}
    daily_comparisons = {}
    for capacity in CAPACITIES:
        daily = {
            name: queue_evidence["candidates"][name]["capacities"][capacity]["daily"]
            for name in (*REFERENCES, CHALLENGER)
        }
        bootstrap[capacity] = bootstrap_paired_day_metrics(
            daily, challenger=CHALLENGER, draws=BOOTSTRAP_DRAWS, seed=BOOTSTRAP_SEED,
        )
        daily_comparisons[capacity] = _daily_comparisons(queue_evidence, capacity)
    review_distribution = {}
    for capacity in CAPACITIES:
        daily = queue_evidence["candidates"][CHALLENGER]["capacities"][capacity]["daily"]
        reviews = [row["tp"] + row["fp"] for row in daily]
        review_distribution[capacity] = {
            "minimum": min(reviews), "median": float(np.median(reviews)),
            "maximum": max(reviews), "mean": float(np.mean(reviews)),
            "total": sum(reviews),
        }
    selection = evaluate_complexity_gate(
        budget_assumption=None, budget_capacity=None,
        simpler_reference="logistic_C=0.1", recall_difference_interval=None,
        guardrails_acceptable=False, stability_resolved=False, errors_reviewable=True,
    )
    return {
        "schema_version": 1,
        "task": "P2-T4",
        "result_kind": "development_validation_evidence",
        "configuration_sha256": checkpoint["configuration_sha256"],
        "source_sha256": checkpoint["source_sha256"],
        "artifact_sha256": checkpoint["artifact_sha256"],
        "cohort": queue_evidence["cohort"],
        "bootstrap": bootstrap,
        "daily_comparisons": daily_comparisons,
        "lightgbm_identity_slices": {
            capacity: queue_evidence["candidates"][CHALLENGER]["capacities"][capacity]["identity_slices"]
            for capacity in CAPACITIES
        },
        "lightgbm_error_groups": {
            capacity: queue_evidence["candidates"][CHALLENGER]["capacities"][capacity]["error_groups"]
            for capacity in CAPACITIES
        },
        "aggregate_results": {
            name: {
                capacity: {
                    key: value for key, value in queue_evidence["candidates"][name]["capacities"][capacity].items()
                    if key not in {"daily", "identity_slices", "error_groups"}
                }
                for capacity in CAPACITIES
            }
            for name in (*REFERENCES, CHALLENGER)
        },
        "implied_daily_review_distribution": review_distribution,
        "selection_gate": selection,
        "interval_interpretation": (
            "Development-validation day-block intervals after candidate comparison; "
            "not independent final-test evidence or a production guarantee."
        ),
        "limitations": [
            "no owner-approved analyst budget or false-positive tolerance",
            "masked card fields are attributes/proxies, not verified identities",
            "rolling and ablation evidence shows unresolved instability",
            "risk scores remain uncalibrated",
            "no final-test label accessed",
        ],
    }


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


def run_analysis(root: Path) -> dict[str, object]:
    started = time.perf_counter()
    output = root / "artifacts" / "p2_t4_selection"
    checkpoint_path = output / "daily_checkpoint.json"
    analysis_path = output / "analysis.json"
    manifest_path = output / "run_manifest.json"
    artifact_hashes = _artifact_hashes(root)
    configuration = _configuration(artifact_hashes)
    configuration_hash = _canonical_hash(configuration)
    source_hashes = {
        "transaction": sha256_file(root / "data/raw/train_transaction.csv"),
        "identity": sha256_file(root / "data/raw/train_identity.csv"),
    }
    if source_hashes != {
        "transaction": FROZEN_CONTRACT.source_sha256,
        "identity": IDENTITY_SOURCE_SHA256,
    }:
        raise ValueError("local source hashes differ from the frozen contracts")

    checkpoint = None
    if checkpoint_path.is_file():
        candidate = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        if (
            candidate.get("configuration_sha256") == configuration_hash
            and candidate.get("source_sha256") == source_hashes
            and candidate.get("artifact_sha256") == artifact_hashes
        ):
            checkpoint = candidate
    scored = checkpoint is None
    if checkpoint is None:
        data = stream_run_data(
            root / "data/raw/train_transaction.csv", "full", settings=DEFAULT_SETTINGS
        )
        identity_ids = read_identity_membership(
            root / "data/raw/train_identity.csv", IDENTITY_SOURCE_SHA256
        )
        scores = _score_models(root, data.validation_features)
        queue_evidence = _queue_evidence(
            data.validation_ids, data.validation_times,
            np.asarray(data.validation_labels, dtype=np.int8),
            data.validation_features, scores, identity_ids,
            _expected_capacity_hashes(root),
        )
        checkpoint = {
            "schema_version": 1,
            "task": "P2-T4",
            "configuration_sha256": configuration_hash,
            "configuration": configuration,
            "source_sha256": source_hashes,
            "artifact_sha256": artifact_hashes,
            "queue_evidence": queue_evidence,
            "checkpoint_kind": "aggregate daily/group totals; no IDs or row scores",
        }
        _atomic_json(checkpoint_path, checkpoint)

    analysis = _analysis_from_checkpoint(checkpoint)
    analysis["runtime_seconds"] = time.perf_counter() - started
    analysis["resumed_from_checkpoint"] = not scored
    analysis["memory_at_completion"] = memory_snapshot()
    _atomic_json(analysis_path, analysis)
    manifest = {
        "schema_version": 1, "task": "P2-T4",
        "configuration": configuration,
        "configuration_sha256": configuration_hash,
        "source_sha256": source_hashes,
        "artifact_sha256": artifact_hashes,
        "checkpoint_sha256": _file_hash(checkpoint_path),
        "analysis_sha256": _file_hash(analysis_path),
        "provenance": _provenance(root),
        "python": {
            "version": platform.python_version(),
            "implementation": platform.python_implementation(),
            "executable": sys.executable,
        },
        "dependencies": {
            name: importlib.metadata.version(name)
            for name in ("joblib", "lightgbm", "numpy", "scikit-learn", "scipy")
        },
        "runtime_seconds": analysis["runtime_seconds"],
        "resumed_from_checkpoint": analysis["resumed_from_checkpoint"],
    }
    _atomic_json(manifest_path, manifest)
    return analysis


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    output = root / "artifacts" / "p2_t4_selection"
    print(json.dumps({
        "expected_workload": {
            "validation_score_passes": 1,
            "frozen_models": 8,
            "capacities": list(CAPACITIES),
            "validation_days": 39,
            "bootstrap_draws": BOOTSTRAP_DRAWS,
            "model_fits": 0,
            "bootstrap_reallocations": 0,
        },
        "output_paths": [
            str(output / "daily_checkpoint.json"),
            str(output / "analysis.json"),
            str(output / "run_manifest.json"),
        ],
    }, sort_keys=True), flush=True)
    result = run_analysis(root)
    print(json.dumps({
        "runtime_seconds": result["runtime_seconds"],
        "resumed_from_checkpoint": result["resumed_from_checkpoint"],
        "selection_gate": result["selection_gate"],
        "cohort": result["cohort"],
    }, sort_keys=True))


if __name__ == "__main__":
    main()
