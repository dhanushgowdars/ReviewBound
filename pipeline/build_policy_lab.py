"""Build the single D-009 development-validation Policy Lab release."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import tempfile
from decimal import Decimal
from pathlib import Path
from typing import Any

import joblib
import numpy as np

from core.review_policy import allocate_daily
from core.rules import RULE_VERSION, rank_rule
from pipeline.bootstrap import bootstrap_paired_day_metrics
from pipeline.metrics import evaluate_amount_coverage, evaluate_selection
from pipeline.train_baseline import stream_run_data
from scripts.inspect_dataset import sha256_file


CAPACITIES = ("0.005", "0.01", "0.02", "0.05")
RANKERS = ("historical_amount_rule", "lightgbm_selected_626")
RELEASE_ID = "p4-t6-development-validation-v1"
EXPECTED_HASHES = {
    "p1_rules_report": "12ea50e603a121c30a5b96ffc006c798db5decf68d4970881ca718905c5d8a65",
    "p2_lightgbm_report": "7f1eea1119b1221835cf6201cd0de28e5b2784ed6dbd775386f27a96c798ae71",
    "p2_analysis": "e9a7cf5e3a28a0abf62c4a5d83b8c5fa7c0219af0a6e991c357b6811d2acc810",
    "p2_checkpoint": "20d11d49b176448290fd4832ef030307883062af9841cf527332fa1bdb9c7d77",
    "p2_manifest": "d0fef32def26acbcd69c252b185f3190174183deffcb68803859d2e2a32e72de",
    "p2_configuration": "b6413462da8f933ef45c9f46e772be68de7cb15bc12eb29be5fa3486bbe1609f",
    "transaction_source": "3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642",
    "identity_source": "b63c725d8377be90a995268d97f347c17d456b95db45807adcf9f59cd603c37c",
    "model": "0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234",
    "preprocessor": "849525aaf44237bfc9dfb7045d182bb23d41d0540a6692b07cc553c2d3107e52",
    "stability_report": "09301f7d95e0fe5aac950a904ec26c74ab2c8b09b0846b6dfe2af27dcd92f671",
    "bootstrap_sample_identity": "77f494b2a146908ec1bf780df53b7574b9003dc4a1b2b763cee403132ee06014",
}
RECONSTRUCTION_HASHES = {
    "p1_rules_report": "f5842a00b722b1f12fd9af2300ffee905e350b108b3976c87ef8ca8b0bb3456e",
    "p2_lightgbm_report": "50d0fb9ad673f12d021402eccbb88b8208e2b7736f314f5ec89fade7ee76b3f6",
    "p2_analysis": "79c413794d221be9861167319a25dd480f7bfaeb544119a3a04d3e3e173f2952",
    "p2_checkpoint": "5df57c1b272e46e02a2e528107c25cf850982c04bcfe2a10eb26cb06eb8677b3",
    "p2_manifest": "e9a47d9eac0337814f9f4fbd38bfe1370e3e0509786737b4ed8c010bc756aaca",
    "stability_report": "7a624b99df8e3b1378628b64b9a7bc2a022bd8418c7ccd802660c3ec65d888d2",
    "preprocessor": "e093cf2bd4ca0fdbac256d83928f58660438836e9ad94b9e81f7a3dbbbb92cce",
    "p2_configuration": "32af9801cf3f2bc53a13b2f3317d1b5aa7cdb46d53ed99b6cd656b8df2a2e45f",
    "transaction_source": "3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642",
    "identity_source": "b63c725d8377be90a995268d97f347c17d456b95db45807adcf9f59cd603c37c",
    "model": "0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234",
}
RECONSTRUCTION_MODEL_SHA256 = "0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234"
RECONSTRUCTION_CHECKPOINT_SEMANTIC_SHA256 = "7b6dcfb934cf21865f897c4ce461bd5873217f6829bc0b09900c96e6b29e29d4"
RECONSTRUCTION_BOOTSTRAP_SAMPLE_SHA256 = "77f494b2a146908ec1bf780df53b7574b9003dc4a1b2b763cee403132ee06014"
RECONSTRUCTION_SCORE_SHA256 = "4f601332e2a68c024177ca064c0a5f19f58d1f1040189f35d422df9a22d10822"
RECONSTRUCTION_FEATURE_COUNT = 12_967
RECONSTRUCTION_VALIDATION_ROWS = 115_790
RECONSTRUCTION_VALIDATION_DAYS = (102, 140)
CHECKPOINT_SEMANTIC_EXCLUSIONS = frozenset({
    ("artifact_sha256", name) for name in (
        "lightgbm_preprocessor", "lightgbm_report", "logistic_preprocessor",
        "phase1_report", "stability_report", "tree_preprocessor", "tree_report",
    )
} | {
    ("configuration", "artifact_sha256", name) for name in (
        "lightgbm_preprocessor", "lightgbm_report", "logistic_preprocessor",
        "phase1_report", "stability_report", "tree_preprocessor", "tree_report",
    )
} | {("configuration_sha256",)})
INPUT_PATHS = {
    "p1_rules_report": "artifacts/p1_t5_full/run-1/evaluation_report.json",
    "p2_lightgbm_report": "artifacts/p2_t2_lightgbm_full/evaluation_report.json",
    "p2_analysis": "artifacts/p2_t4_selection/analysis.json",
    "p2_checkpoint": "artifacts/p2_t4_selection/daily_checkpoint.json",
    "p2_manifest": "artifacts/p2_t4_selection/run_manifest.json",
    "transaction_source": "data/raw/train_transaction.csv",
    "identity_source": "data/raw/train_identity.csv",
    "model": "artifacts/p2_t2_lightgbm_full/lightgbm_selected.joblib",
    "preprocessor": "artifacts/p2_t2_lightgbm_full/full_preprocessor.joblib",
    "stability_report": "artifacts/p2_t3_stability_full/evaluation_report.json",
}
PUBLIC_TOP_LEVEL_FIELDS = frozenset({
    "schema_version", "release_id", "result_kind", "analysis_release_choice",
    "cohort", "capacities", "rankers", "provenance", "bootstrap", "cells",
    "ranker_comparisons", "adjacent_capacity_marginals",
    "cohort_positive_amount_coverage", "limitations", "artifact_digest",
})
PROHIBITED_FIELDS = frozenset({
    "TransactionID", "row_id", "row_ids", "recommendation_id", "score", "scores",
    "threshold", "selected_ids", "selected_ids_sha256", "membership", "raw_rows",
    "raw_draws", "daily", "final_test", "provider_event_id", "payment_id", "order_id",
})
PUBLIC_NESTED_FIELDS = frozenset({
    "first_day", "last_day", "day_count", "eligible_rows", "positive_labels",
    "negative_labels", "ranker_id", "implementation", "version", "capacity",
    "reviewed", "tp", "fp", "fn", "tn", "precision", "recall",
    "false_positives_per_1000", "point", "lower", "upper", "defined_draws",
    "capacity_ceiling", "maximum_found", "ceiling_recall",
    "actual_found_divided_by_maximum", "amount_coverage", "cohort_positives",
    "found_positives", "missed_positives", "unnecessary_reviews", "known_count",
    "missing_count", "known_amount_sum_dataset_usd", "challenger", "reference",
    "difference", "from_capacity", "to_capacity", "incremental_reviews",
    "incremental_tp", "incremental_fp", "marginal_precision",
    "incremental_known_found_positive_amount_dataset_usd",
    "incremental_missing_found_positive_amount_count", "input_sha256",
    "configuration_sha256", "source_sha256", "model_sha256", "preprocessor_sha256",
    "policy_sha256", "code_sha256", "seed", "draws", "unique_days",
    "sample_indices_sha256", "method", "reused_lightgbm_intervals",
    "derived_rule_and_paired_intervals", "transaction", "identity",
    "p1_rules_report", "p2_lightgbm_report", "p2_analysis", "p2_checkpoint",
    "p2_manifest", "stability_report", "builder", "metrics",
})


def _json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object: {path}")
    return value


def _canonical(value: object) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def _digest_payload(release: dict[str, Any]) -> str:
    payload = {key: value for key, value in release.items() if key != "artifact_digest"}
    return hashlib.sha256(_canonical(payload)).hexdigest()


def checkpoint_semantic_digest(checkpoint: dict[str, Any]) -> str:
    value = copy.deepcopy(checkpoint)
    for pointer in CHECKPOINT_SEMANTIC_EXCLUSIONS:
        target = value
        for key in pointer[:-1]:
            target = target[key]
        target.pop(pointer[-1])
    return hashlib.sha256(_canonical(value)).hexdigest()


def add_artifact_digest(release: dict[str, Any]) -> dict[str, Any]:
    result = json.loads(json.dumps(release))
    result["artifact_digest"] = _digest_payload(result)
    return result


def verify_artifact_digest(release: dict[str, Any]) -> bool:
    return release.get("artifact_digest") == _digest_payload(release)


def _walk_fields(value: object) -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            if key in PROHIBITED_FIELDS:
                raise ValueError(f"prohibited public field: {key}")
            if key not in PUBLIC_TOP_LEVEL_FIELDS and key not in PUBLIC_NESTED_FIELDS:
                raise ValueError(f"unaccepted public field: {key}")
            _walk_fields(child)
    elif isinstance(value, list):
        for child in value:
            _walk_fields(child)


def validate_public_release(release: dict[str, Any]) -> None:
    if frozenset(release) != PUBLIC_TOP_LEVEL_FIELDS:
        unexpected = sorted(set(release) - PUBLIC_TOP_LEVEL_FIELDS)
        missing = sorted(PUBLIC_TOP_LEVEL_FIELDS - set(release))
        raise ValueError(f"unaccepted public field or missing field: unexpected={unexpected}, missing={missing}")
    _walk_fields(release)
    if release["result_kind"] != "development_validation_analysis":
        raise ValueError("result_kind must be development_validation_analysis")
    if release["capacities"] != list(CAPACITIES):
        raise ValueError("capacities disagree with D-009")
    if not verify_artifact_digest(release):
        raise ValueError("artifact digest does not match canonical release")


def atomic_publish(path: Path, release: dict[str, Any]) -> None:
    validate_public_release(release)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    encoded = json.dumps(release, indent=2, sort_keys=True, allow_nan=False) + "\n"
    if path.exists():
        if path.read_text(encoding="utf-8") == encoded:
            return
        raise FileExistsError("immutable release already exists with different content")
    temporary: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", encoding="utf-8", newline="\n", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as handle:
            temporary = Path(handle.name)
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()


def derive_adjacent_marginals(
    ranker_id: str, cells: dict[str, dict[str, Any]], capacities: list[str] | tuple[str, ...],
) -> list[dict[str, Any]]:
    result = []
    for lower, upper in zip(capacities, capacities[1:]):
        left, right = cells[lower], cells[upper]
        reviews = right["reviewed"] - left["reviewed"]
        tp = right["tp"] - left["tp"]
        fp = right["fp"] - left["fp"]
        left_amount = left["amount_coverage"]["found_positives"]
        right_amount = right["amount_coverage"]["found_positives"]
        result.append({
            "ranker_id": ranker_id, "from_capacity": lower, "to_capacity": upper,
            "incremental_reviews": reviews, "incremental_tp": tp, "incremental_fp": fp,
            "marginal_precision": tp / reviews if reviews else None,
            "incremental_known_found_positive_amount_dataset_usd":
                float(Decimal(str(right_amount["known_amount_sum_dataset_usd"]))
                      - Decimal(str(left_amount["known_amount_sum_dataset_usd"]))),
            "incremental_missing_found_positive_amount_count":
                right_amount["missing_count"] - left_amount["missing_count"],
        })
    return result


def _verify_inputs(root: Path, *, reconstruction: bool = False) -> tuple[dict[str, Any], dict[str, str]]:
    decision = (root / "docs/DECISIONS.md").read_text(encoding="utf-8")
    if "## D-009" not in decision or "The owner accepts P4-T5 Choice A." not in decision:
        raise RuntimeError("D-009 Choice A is absent or ambiguous")
    expected_hashes = dict(RECONSTRUCTION_HASHES) if reconstruction else EXPECTED_HASHES
    for name, relative in INPUT_PATHS.items():
        path = root / relative
        if not path.is_file():
            raise FileNotFoundError(f"required frozen input missing: {relative}")
        observed = sha256_file(path)
        expected = expected_hashes[name]
        if observed != expected:
            raise ValueError(f"frozen input hash mismatch: {name}")
    manifest = _json(root / INPUT_PATHS["p2_manifest"])
    if manifest.get("configuration_sha256") != expected_hashes["p2_configuration"]:
        raise ValueError("P2 configuration hash mismatch")
    configuration = manifest.get("configuration", {})
    if hashlib.sha256(_canonical(configuration)).hexdigest() != expected_hashes["p2_configuration"]:
        raise ValueError("P2 configuration content does not match its frozen hash")
    if configuration.get("no_training") is not True or configuration.get("no_bootstrap_reallocation") is not True:
        raise ValueError("P2 manifest does not preserve inference-only bootstrap")
    if configuration.get("capacities") != list(CAPACITIES):
        raise ValueError("P2 capacities mismatch")
    observed_hashes = {
        name: sha256_file(root / relative) for name, relative in INPUT_PATHS.items()
    }
    observed_hashes["p2_configuration"] = manifest["configuration_sha256"]
    if reconstruction:
        checkpoint = _json(root / INPUT_PATHS["p2_checkpoint"])
        if checkpoint_semantic_digest(checkpoint) != RECONSTRUCTION_CHECKPOINT_SEMANTIC_SHA256:
            raise ValueError("reconstructed checkpoint semantic digest mismatch")
        if observed_hashes["model"] != RECONSTRUCTION_MODEL_SHA256:
            raise ValueError("reconstructed model hash mismatch")
    return manifest, observed_hashes


def _ranker(report: dict[str, Any], name: str) -> dict[str, Any]:
    matches = [item for item in report.get("rankers", []) if item.get("name") == name]
    if len(matches) != 1:
        raise ValueError(f"expected exactly one frozen ranker: {name}")
    return matches[0]


def _digest_ids(values: list[int]) -> str:
    return hashlib.sha256(",".join(map(str, values)).encode("ascii")).hexdigest()


def _digest_scores(ids: list[int], scores: np.ndarray) -> str:
    digest = hashlib.sha256()
    digest.update(np.asarray(ids, dtype="<i8").tobytes())
    digest.update(np.asarray(scores, dtype="<f8").tobytes())
    return digest.hexdigest()


def _daily_counts(ids: list[int], times: list[int], labels: list[int], selected: set[int]) -> list[dict[str, int]]:
    by_day: dict[int, dict[str, int]] = {}
    for identifier, relative_time, label in zip(ids, times, labels):
        day = relative_time // 86_400
        row = by_day.setdefault(day, {"day": day, "tp": 0, "fp": 0, "fn": 0, "tn": 0})
        row[("tp" if label else "fp") if identifier in selected else ("fn" if label else "tn")] += 1
    return [by_day[day] for day in sorted(by_day)]


def _interval(summary: dict[str, Any]) -> dict[str, Any]:
    interval = summary["interval"]
    return {
        "point": summary["point_estimate"], "lower": interval["lower"],
        "upper": interval["upper"], "defined_draws": summary["defined_replicates"],
    }


def build_release(root: Path, *, reconstruction: bool = False) -> dict[str, Any]:
    root = Path(root)
    manifest, observed_hashes = _verify_inputs(root, reconstruction=reconstruction)  # all gates precede label access
    expected_bootstrap = (RECONSTRUCTION_BOOTSTRAP_SAMPLE_SHA256 if reconstruction
                          else EXPECTED_HASHES["bootstrap_sample_identity"])
    p1 = _json(root / INPUT_PATHS["p1_rules_report"])
    p2 = _json(root / INPUT_PATHS["p2_lightgbm_report"])
    analysis = _json(root / INPUT_PATHS["p2_analysis"])
    cohort_fields = (
        "first_day", "last_day", "rows", "positive_labels", "negative_labels", "prevalence",
    )
    if any(p1.get("cohort", {}).get(field) != p2.get("cohort", {}).get(field)
           for field in cohort_fields) or p1["cohort"].get("rows") != 115_790:
        raise ValueError("frozen cohort report fields do not match D-009")
    if [p1["cohort"].get("first_day"), p1["cohort"].get("last_day")] != [102, 140]:
        raise ValueError("frozen cohort days do not match D-009")
    if p1["cohort"].get("positive_labels") != 4_551:
        raise ValueError("frozen positive count does not match D-009")

    data = stream_run_data(root / INPUT_PATHS["transaction_source"], "full")
    if (len(data.validation_ids), sum(data.validation_labels)) != (115_790, 4_551):
        raise ValueError("streamed validation cohort does not match D-009")
    preprocessor = joblib.load(root / INPUT_PATHS["preprocessor"])
    model = joblib.load(root / INPUT_PATHS["model"])
    transformed = preprocessor.transform(data.validation_features)
    scores = {
        "historical_amount_rule": np.asarray([rank_rule(row).score for row in data.validation_features]),
        "lightgbm_selected_626": np.asarray(model.booster_.predict(transformed), dtype=float),
    }
    if reconstruction:
        transformed = preprocessor.transform(data.validation_features)
        if transformed.shape[1] != RECONSTRUCTION_FEATURE_COUNT:
            raise ValueError("reconstructed transformed feature count mismatch")
        if (len(data.validation_ids), data.validation_first_day, data.validation_last_day) != (
            RECONSTRUCTION_VALIDATION_ROWS, *RECONSTRUCTION_VALIDATION_DAYS
        ):
            raise ValueError("reconstructed validation cohort mismatch")
        score_digest = _digest_scores(data.validation_ids, scores["lightgbm_selected_626"])
        if score_digest != RECONSTRUCTION_SCORE_SHA256:
            raise ValueError("reconstructed selected-score digest mismatch")
    score_rows_base = list(zip(data.validation_ids, data.validation_times))
    label_rows = [
        {"TransactionID": identifier, "isFraud": int(label)}
        for identifier, label in zip(data.validation_ids, data.validation_labels)
    ]
    amount_rows = [
        {"TransactionID": identifier, "TransactionAmt": feature.get("TransactionAmt")}
        for identifier, feature in zip(data.validation_ids, data.validation_features)
    ]
    frozen = {
        "historical_amount_rule": _ranker(p1, "historical_amount_rule")["capacities"],
        "lightgbm_selected_626": p2["capacities"],
    }
    daily_by_ranker: dict[str, dict[str, list[dict[str, int]]]] = {name: {} for name in RANKERS}
    cell_maps: dict[str, dict[str, dict[str, Any]]] = {name: {} for name in RANKERS}
    cells: list[dict[str, Any]] = []
    for name in RANKERS:
        for capacity in CAPACITIES:
            queue = allocate_daily(
                [{"TransactionID": i, "TransactionDT": t, "score": float(s)}
                 for (i, t), s in zip(score_rows_base, scores[name])],
                capacity, closed_before=data.validation_closed_before,
            )
            selected = [item.transaction_id for item in queue]
            expected = frozen[name][capacity]
            if _digest_ids(selected) != expected["selected_ids_sha256"]:
                raise ValueError(f"queue digest mismatch: {name} {capacity}")
            metrics = evaluate_selection(selected, data.validation_ids, label_rows)
            for field in ("reviewed", "tp", "fp", "fn", "tn"):
                if getattr(metrics, field) != expected[field]:
                    raise ValueError(f"frozen count mismatch: {name} {capacity} {field}")
            daily_by_ranker[name][capacity] = _daily_counts(
                data.validation_ids, data.validation_times, data.validation_labels, set(selected)
            )
            coverage = evaluate_amount_coverage(selected, amount_rows, label_rows)
            existing_lgbm = analysis["bootstrap"][capacity]["candidates"]["lightgbm_selected_626"]
            ceiling_max = p2["capacities"][capacity]["maximum_found"]
            cell = {
                "ranker_id": name, "capacity": capacity, "eligible_rows": metrics.total,
                "reviewed": metrics.reviewed, "tp": metrics.tp, "fp": metrics.fp,
                "fn": metrics.fn, "tn": metrics.tn,
                "precision": None, "recall": None, "false_positives_per_1000": None,
                "capacity_ceiling": {
                    "maximum_found": ceiling_max,
                    "ceiling_recall": ceiling_max / 4_551,
                    "actual_found_divided_by_maximum": metrics.tp / ceiling_max if ceiling_max else None,
                },
                "amount_coverage": coverage,
            }
            if name == "lightgbm_selected_626":
                for metric in ("precision", "recall", "false_positives_per_1000"):
                    cell[metric] = _interval(existing_lgbm[metric])
            cell_maps[name][capacity] = cell
            cells.append(cell)

    comparisons = []
    for capacity in CAPACITIES:
        paired = bootstrap_paired_day_metrics(
            {name: daily_by_ranker[name][capacity] for name in RANKERS},
            challenger="lightgbm_selected_626", draws=2_000, seed=20_261_126,
        )
        if paired["sample_indices_sha256"] != expected_bootstrap:
            raise ValueError("bootstrap sample identity mismatch")
        for metric in ("precision", "recall", "false_positives_per_1000"):
            cell_maps["historical_amount_rule"][capacity][metric] = _interval(
                paired["candidates"]["historical_amount_rule"][metric]
            )
        differences = paired["paired_differences"][
            "lightgbm_selected_626_minus_historical_amount_rule"
        ]
        comparisons.append({
            "capacity": capacity, "challenger": "lightgbm_selected_626",
            "reference": "historical_amount_rule",
            "difference": {metric: _interval(differences[metric]) for metric in differences},
        })

    marginals = []
    for name in RANKERS:
        marginals.extend(derive_adjacent_marginals(name, cell_maps[name], CAPACITIES))
    cohort_amount = cell_maps[RANKERS[0]][CAPACITIES[0]]["amount_coverage"]["cohort_positives"]
    if any(cell["amount_coverage"]["cohort_positives"] != cohort_amount for cell in cells):
        raise ValueError("cohort positive amount coverage differs across cells")

    provenance_files = manifest["provenance"]["files_sha256"]
    release = {
        "schema_version": 1, "release_id": RELEASE_ID,
        "result_kind": "development_validation_analysis",
        "analysis_release_choice": "D-009-choice-A",
        "cohort": {"first_day": 102, "last_day": 140, "day_count": 39,
                   "eligible_rows": 115_790, "positive_labels": 4_551,
                   "negative_labels": 111_239},
        "capacities": list(CAPACITIES),
        "rankers": [
            {"ranker_id": "historical_amount_rule", "implementation": "core.rules.rank_rule", "version": RULE_VERSION},
            {"ranker_id": "lightgbm_selected_626", "implementation": "LightGBM 4.6.0", "version": "626 iterations"},
        ],
        "provenance": {
            "input_sha256": {name: observed_hashes[name] for name in (
                "p1_rules_report", "p2_lightgbm_report", "p2_analysis", "p2_checkpoint",
                "p2_manifest", "stability_report")},
            "configuration_sha256": observed_hashes.get("p2_configuration", EXPECTED_HASHES["p2_configuration"]),
            "source_sha256": {"transaction": observed_hashes["transaction_source"],
                              "identity": observed_hashes["identity_source"]},
            "model_sha256": observed_hashes["model"],
            "preprocessor_sha256": observed_hashes["preprocessor"],
            "policy_sha256": provenance_files["core/review_policy.py"],
            "code_sha256": {
                "builder": sha256_file(root / "pipeline/build_policy_lab.py"),
                "metrics": sha256_file(root / "pipeline/metrics.py"),
            },
        },
        "bootstrap": {
            "method": "paired 39-day block bootstrap over frozen daily confusion counts",
            "seed": 20_261_126, "draws": 2_000, "unique_days": 39,
            "sample_indices_sha256": expected_bootstrap,
            "reused_lightgbm_intervals": True,
            "derived_rule_and_paired_intervals": True,
        },
        "cells": cells, "ranker_comparisons": comparisons,
        "adjacent_capacity_marginals": marginals,
        "cohort_positive_amount_coverage": cohort_amount,
        "limitations": [
            "development-validation analysis; never final performance",
            "dataset USD associated amounts are not loss or savings",
            "missing amounts are counted and never imputed as zero",
            "fixed aggregates can permit inference when combined with outside knowledge",
            "no model fit, queue reallocation, policy mutation, or final-test access",
        ],
    }
    release = add_artifact_digest(release)
    validate_public_release(release)
    return release


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=Path("artifacts/p4_t6_policy_lab/release.json"))
    parser.add_argument("--reconstruction", action="store_true")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    release = build_release(root, reconstruction=args.reconstruction)
    atomic_publish(root / args.output, release)
    print(f"Wrote immutable development-validation release to {args.output}")
    print(f"artifact_digest={release['artifact_digest']}")


if __name__ == "__main__":
    main()
