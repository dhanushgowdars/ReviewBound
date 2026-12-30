import json
import copy
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

from pipeline.build_policy_lab import (
    CHECKPOINT_SEMANTIC_EXCLUSIONS,
    RECONSTRUCTION_CHECKPOINT_SEMANTIC_SHA256,
    RECONSTRUCTION_HASHES,
    RECONSTRUCTION_SCORE_SHA256,
    PUBLIC_TOP_LEVEL_FIELDS,
    add_artifact_digest,
    atomic_publish,
    build_release,
    checkpoint_semantic_digest,
    derive_adjacent_marginals,
    validate_public_release,
    verify_artifact_digest,
    _verify_inputs,
)
from pipeline.bootstrap import bootstrap_paired_day_metrics
from pipeline.metrics import evaluate_amount_coverage
from private_artifacts import requires_private

ARTIFACTS = Path(__file__).resolve().parents[1] / "artifacts"
requires_checkpoint = requires_private(ARTIFACTS / "p2_t4_selection/daily_checkpoint.json")
requires_frozen_inputs = requires_private(
    ARTIFACTS / "p1_t5_full/run-1/evaluation_report.json",
    ARTIFACTS / "p2_t4_selection/daily_checkpoint.json",
)


class PolicyLabAmountTests(unittest.TestCase):
    def test_known_missing_amounts_reconcile_without_zero_imputation(self) -> None:
        rows = [
            {"TransactionID": 1, "TransactionAmt": 10.0},
            {"TransactionID": 2, "TransactionAmt": None},
            {"TransactionID": 3, "TransactionAmt": 0.0},
            {"TransactionID": 4, "TransactionAmt": 7.5},
        ]
        labels = [
            {"TransactionID": 1, "isFraud": 1},
            {"TransactionID": 2, "isFraud": 1},
            {"TransactionID": 3, "isFraud": 0},
            {"TransactionID": 4, "isFraud": 0},
        ]
        coverage = evaluate_amount_coverage([1, 3], rows, labels)
        self.assertEqual(
            {"known_count": 1, "missing_count": 1, "known_amount_sum_dataset_usd": 10.0},
            coverage["cohort_positives"],
        )
        self.assertEqual(coverage["cohort_positives"], {
            key: coverage["found_positives"][key] + coverage["missed_positives"][key]
            for key in ("known_count", "missing_count", "known_amount_sum_dataset_usd")
        })
        self.assertEqual(1, coverage["unnecessary_reviews"]["known_count"])
        self.assertEqual(0.0, coverage["unnecessary_reviews"]["known_amount_sum_dataset_usd"])

    def test_nonfinite_amount_fails_closed(self) -> None:
        with self.assertRaisesRegex(ValueError, "finite or missing"):
            evaluate_amount_coverage(
                [1], [{"TransactionID": 1, "TransactionAmt": float("nan")}],
                [{"TransactionID": 1, "isFraud": 1}],
            )

    def test_amount_coverage_rejects_boundary_membership_mismatch(self) -> None:
        with self.assertRaisesRegex(ValueError, "outside the evaluation cohort"):
            evaluate_amount_coverage(
                [2], [{"TransactionID": 1, "TransactionAmt": 10.0}],
                [{"TransactionID": 1, "isFraud": 1}],
            )


class PolicyLabReleaseTests(unittest.TestCase):
    def _release(self) -> dict[str, object]:
        release = {
            "schema_version": 1,
            "release_id": "p4-t6-development-validation-v1",
            "result_kind": "development_validation_analysis",
            "analysis_release_choice": "D-009-choice-A",
            "cohort": {"first_day": 102, "last_day": 140, "day_count": 39,
                       "eligible_rows": 115790, "positive_labels": 4551,
                       "negative_labels": 111239},
            "capacities": ["0.005", "0.01", "0.02", "0.05"],
            "rankers": [], "cells": [], "ranker_comparisons": [],
            "adjacent_capacity_marginals": [],
            "cohort_positive_amount_coverage": {
                "known_count": 1, "missing_count": 0,
                "known_amount_sum_dataset_usd": 1.0,
            },
            "provenance": {}, "bootstrap": {}, "limitations": [],
        }
        return add_artifact_digest(release)

    def test_schema_rejects_unaccepted_fields_at_any_depth(self) -> None:
        release = self._release()
        validate_public_release(release)
        self.assertEqual(PUBLIC_TOP_LEVEL_FIELDS, frozenset(release))
        release["row_ids"] = [1]
        with self.assertRaisesRegex(ValueError, "unaccepted public field"):
            validate_public_release(release)
        release.pop("row_ids")
        release["cells"] = [{"selected_ids_sha256": "forbidden"}]
        with self.assertRaisesRegex(ValueError, "prohibited public field"):
            validate_public_release(release)

    def test_digest_detects_mutation(self) -> None:
        release = self._release()
        self.assertTrue(verify_artifact_digest(release))
        release["release_id"] = "changed"
        self.assertFalse(verify_artifact_digest(release))

    def test_atomic_publish_is_immutable_and_leaves_no_partial_file(self) -> None:
        release = self._release()
        directory = Path("data/processed/p4-t6-test-temp") / uuid.uuid4().hex
        directory.mkdir(parents=True)
        try:
            target = directory / "release.json"
            atomic_publish(target, release)
            self.assertEqual(release, json.loads(target.read_text(encoding="utf-8")))
            atomic_publish(target, release)
            changed = add_artifact_digest(dict(release, release_id="other"))
            with self.assertRaisesRegex(FileExistsError, "immutable"):
                atomic_publish(target, changed)
            self.assertEqual(release, json.loads(target.read_text(encoding="utf-8")))
            self.assertEqual([], list(target.parent.glob("*.tmp")))
        finally:
            for child in directory.iterdir():
                child.unlink()
            directory.rmdir()

    def test_atomic_replace_failure_leaves_no_release_or_temporary_file(self) -> None:
        release = self._release()
        directory = Path("data/processed/p4-t6-test-temp") / uuid.uuid4().hex
        directory.mkdir(parents=True)
        try:
            target = directory / "release.json"
            with patch("pipeline.build_policy_lab.os.replace", side_effect=OSError("injected")):
                with self.assertRaisesRegex(OSError, "injected"):
                    atomic_publish(target, release)
            self.assertFalse(target.exists())
            self.assertEqual([], list(directory.iterdir()))
        finally:
            directory.rmdir()

    def test_frozen_input_failure_precedes_label_streaming(self) -> None:
        with (
            patch("pipeline.build_policy_lab._verify_inputs", side_effect=ValueError("hash mismatch")),
            patch("pipeline.build_policy_lab.stream_run_data") as stream,
        ):
            with self.assertRaisesRegex(ValueError, "hash mismatch"):
                build_release(Path("."))
            stream.assert_not_called()

    def test_adjacent_marginals_preserve_observed_yield(self) -> None:
        cells = {
            "0.005": {"reviewed": 5, "tp": 2, "fp": 3,
                      "amount_coverage": {"found_positives": {
                          "known_count": 2, "missing_count": 0,
                          "known_amount_sum_dataset_usd": 12.0}}},
            "0.01": {"reviewed": 10, "tp": 3, "fp": 7,
                     "amount_coverage": {"found_positives": {
                         "known_count": 3, "missing_count": 1,
                         "known_amount_sum_dataset_usd": 20.0}}},
        }
        marginal = derive_adjacent_marginals("ranker", cells, ["0.005", "0.01"])[0]
        self.assertEqual(5, marginal["incremental_reviews"])
        self.assertEqual(1, marginal["incremental_tp"])
        self.assertEqual(4, marginal["incremental_fp"])
        self.assertEqual(0.2, marginal["marginal_precision"])
        self.assertEqual(8.0, marginal["incremental_known_found_positive_amount_dataset_usd"])
        self.assertEqual(1, marginal["incremental_missing_found_positive_amount_count"])

    def test_paired_bootstrap_uses_one_shared_day_matrix(self) -> None:
        daily = {
            "historical_amount_rule": [
                {"day": 102, "tp": 0, "fp": 1, "fn": 1, "tn": 8},
                {"day": 103, "tp": 1, "fp": 0, "fn": 0, "tn": 9},
            ],
            "lightgbm_selected_626": [
                {"day": 102, "tp": 1, "fp": 0, "fn": 0, "tn": 9},
                {"day": 103, "tp": 1, "fp": 0, "fn": 0, "tn": 9},
            ],
        }
        result = bootstrap_paired_day_metrics(
            daily, challenger="lightgbm_selected_626", draws=20, seed=20261126,
        )
        self.assertEqual(20, result["draws"])
        self.assertEqual(2, result["unique_days"])
        comparison = result["paired_differences"][
            "lightgbm_selected_626_minus_historical_amount_rule"
        ]
        self.assertGreater(comparison["recall"]["point_estimate"], 0)
        self.assertEqual(20, comparison["recall"]["defined_replicates"])


class PolicyLabReconstructionCompatibilityTests(unittest.TestCase):
    ROOT = Path(__file__).resolve().parents[1]
    RECONSTRUCTED_CHECKPOINT = ROOT / "artifacts" / "p2_t4_selection" / "daily_checkpoint.json"

    @requires_checkpoint
    def test_reconstructed_checkpoint_semantic_digest_matches(self) -> None:
        reconstructed = json.loads(self.RECONSTRUCTED_CHECKPOINT.read_text(encoding="utf-8"))
        self.assertEqual(
            RECONSTRUCTION_CHECKPOINT_SEMANTIC_SHA256,
            checkpoint_semantic_digest(reconstructed),
        )

    def test_exactly_fifteen_identity_pointers_are_excluded(self) -> None:
        self.assertEqual(15, len(CHECKPOINT_SEMANTIC_EXCLUSIONS))
        self.assertIn(("configuration_sha256",), CHECKPOINT_SEMANTIC_EXCLUSIONS)
        self.assertNotIn(("configuration",), CHECKPOINT_SEMANTIC_EXCLUSIONS)
        self.assertNotIn(("artifact_sha256",), CHECKPOINT_SEMANTIC_EXCLUSIONS)

    @requires_checkpoint
    def test_nonapproved_configuration_mutation_changes_digest(self) -> None:
        checkpoint = json.loads(self.RECONSTRUCTED_CHECKPOINT.read_text(encoding="utf-8"))
        changed = copy.deepcopy(checkpoint)
        changed["configuration"]["bootstrap_draws"] += 1
        self.assertNotEqual(checkpoint_semantic_digest(checkpoint), checkpoint_semantic_digest(changed))

    @requires_checkpoint
    def test_approved_identity_mutation_is_the_only_ignored_change(self) -> None:
        checkpoint = json.loads(self.RECONSTRUCTED_CHECKPOINT.read_text(encoding="utf-8"))
        changed = copy.deepcopy(checkpoint)
        changed["artifact_sha256"]["phase1_report"] = "0" * 64
        changed["configuration"]["artifact_sha256"]["phase1_report"] = "1" * 64
        changed["configuration_sha256"] = "2" * 64
        self.assertEqual(checkpoint_semantic_digest(checkpoint), checkpoint_semantic_digest(changed))

    @requires_checkpoint
    def test_nonapproved_queue_mutation_changes_digest(self) -> None:
        checkpoint = json.loads(self.RECONSTRUCTED_CHECKPOINT.read_text(encoding="utf-8"))
        changed = copy.deepcopy(checkpoint)
        changed["queue_evidence"]["candidates"]["lightgbm_selected_626"]["capacities"]["0.01"]["reviewed"] += 1
        self.assertNotEqual(checkpoint_semantic_digest(checkpoint), checkpoint_semantic_digest(changed))

    @requires_frozen_inputs
    def test_reconstruction_mode_accepts_only_reconstructed_inputs(self) -> None:
        manifest, observed = _verify_inputs(self.ROOT, reconstruction=True)
        self.assertEqual(RECONSTRUCTION_HASHES["p2_configuration"], manifest["configuration_sha256"])
        self.assertEqual(RECONSTRUCTION_HASHES["p2_manifest"], observed["p2_manifest"])

    @requires_frozen_inputs
    def test_default_mode_rejects_reconstructed_inputs(self) -> None:
        with self.assertRaisesRegex(ValueError, "frozen input hash mismatch"):
            _verify_inputs(self.ROOT)

    @requires_frozen_inputs
    def test_wrong_configuration_hash_fails_closed(self) -> None:
        from pipeline import build_policy_lab

        original_json = build_policy_lab._json

        def changed_manifest(path):
            value = original_json(path)
            if path.name == "run_manifest.json":
                value = copy.deepcopy(value)
                value["configuration_sha256"] = "0" * 64
            return value

        with patch("pipeline.build_policy_lab._json", side_effect=changed_manifest):
            with self.assertRaisesRegex(ValueError, "P2 configuration hash mismatch"):
                _verify_inputs(self.ROOT, reconstruction=True)

    @requires_frozen_inputs
    def test_wrong_checkpoint_semantic_digest_fails_closed(self) -> None:
        with patch(
            "pipeline.build_policy_lab.checkpoint_semantic_digest",
            return_value="0" * 64,
        ):
            with self.assertRaisesRegex(ValueError, "checkpoint semantic digest mismatch"):
                _verify_inputs(self.ROOT, reconstruction=True)

    def test_reconstruction_score_identity_is_explicit(self) -> None:
        self.assertEqual(
            RECONSTRUCTION_SCORE_SHA256,
            "4f601332e2a68c024177ca064c0a5f19f58d1f1040189f35d422df9a22d10822",
        )


if __name__ == "__main__":
    unittest.main()
