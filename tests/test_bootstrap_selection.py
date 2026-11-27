from unittest import TestCase

from pipeline.bootstrap import (
    aggregate_counts,
    bootstrap_paired_day_metrics,
    metric_values,
    percentile_interval,
    sampled_day_indices,
)
from pipeline.select_policy import evaluate_complexity_gate


class BootstrapSelectionTests(TestCase):
    def test_hand_calculated_metric_aggregation(self):
        daily = [
            {"day": 1, "tp": 2, "fp": 1, "fn": 3, "tn": 4},
            {"day": 2, "tp": 1, "fp": 2, "fn": 1, "tn": 6},
        ]
        counts = aggregate_counts(daily, (0, 1, 1))
        self.assertEqual(counts, {"tp": 4, "fp": 5, "fn": 5, "tn": 16})
        metrics = metric_values(counts)
        self.assertEqual(metrics["precision"], 4 / 9)
        self.assertEqual(metrics["recall"], 4 / 9)
        self.assertEqual(metrics["false_positives_per_1000"], 5_000 / 30)

    def test_seeded_day_samples_are_deterministic_and_shared(self):
        first = sampled_day_indices(3, draws=5, seed=20261126)
        second = sampled_day_indices(3, draws=5, seed=20261126)
        self.assertEqual(first, second)
        self.assertEqual(len(first), 5)
        self.assertTrue(all(len(draw) == 3 for draw in first))

        daily = {
            "lightgbm": [
                {"day": 1, "tp": 1, "fp": 0, "fn": 0, "tn": 9},
                {"day": 2, "tp": 0, "fp": 1, "fn": 1, "tn": 8},
                {"day": 3, "tp": 1, "fp": 1, "fn": 1, "tn": 7},
            ],
            "logistic": [
                {"day": 1, "tp": 0, "fp": 1, "fn": 1, "tn": 8},
                {"day": 2, "tp": 0, "fp": 1, "fn": 1, "tn": 8},
                {"day": 3, "tp": 1, "fp": 1, "fn": 1, "tn": 7},
            ],
        }
        result = bootstrap_paired_day_metrics(
            daily, challenger="lightgbm", draws=5, seed=20261126,
        )
        self.assertEqual(result["sample_indices_sha256"],
                         bootstrap_paired_day_metrics(
                             daily, challenger="lightgbm", draws=5, seed=20261126,
                         )["sample_indices_sha256"])
        # The same sampled day tuple drives challenger and reference before subtraction.
        self.assertEqual(result["draws"], 5)
        self.assertIn("lightgbm_minus_logistic", result["paired_differences"])

    def test_percentiles_and_undefined_replicates_are_explicit(self):
        self.assertEqual(percentile_interval([1.0, 2.0, 3.0, 4.0], 25, 75),
                         {"lower": 1.75, "upper": 3.25})
        no_reviews = {
            "lightgbm": [
                {"day": 1, "tp": 0, "fp": 0, "fn": 1, "tn": 9},
                {"day": 2, "tp": 0, "fp": 0, "fn": 0, "tn": 10},
            ],
            "logistic": [
                {"day": 1, "tp": 0, "fp": 0, "fn": 1, "tn": 9},
                {"day": 2, "tp": 0, "fp": 0, "fn": 0, "tn": 10},
            ],
        }
        result = bootstrap_paired_day_metrics(
            no_reviews, challenger="lightgbm", draws=20, seed=20261126,
        )
        precision = result["candidates"]["lightgbm"]["precision"]
        self.assertIsNone(precision["interval"])
        self.assertEqual(precision["undefined_replicates"], 20)
        self.assertIsNone(metric_values({"tp": 0, "fp": 0, "fn": 0, "tn": 0})["recall"])

    def gate_arguments(self):
        return {
            "budget_assumption": "Post-validation demonstration assumption",
            "budget_capacity": "0.01",
            "recall_difference_intervals": {
                "logistic_C=0.1": {"lower": 0.02, "upper": 0.05},
                "logistic_C=1": {"lower": 0.02, "upper": 0.05},
                "logistic_C=10": {"lower": 0.02, "upper": 0.05},
                "decision_tree_depth=3_leaf=100": {"lower": 0.01, "upper": 0.04},
                "decision_tree_depth=3_leaf=500": {"lower": 0.01, "upper": 0.04},
                "decision_tree_depth=4_leaf=100": {"lower": 0.01, "upper": 0.04},
                "decision_tree_depth=4_leaf=500": {"lower": 0.01, "upper": 0.04},
            },
            "precision_interval": {"lower": 0.43, "upper": 0.52},
            "false_positives_per_1000_interval": {"lower": 4.7, "upper": 5.7},
            "minimum_precision": 0.40,
            "maximum_false_positives_per_1000": 6.0,
            "stability_resolved": True,
            "stability_justification": "Relative advantage persists across all rolling windows.",
            "errors_reviewable": True,
        }

    def test_complexity_gate_rejects_missing_assumption(self):
        arguments = self.gate_arguments()
        arguments.update(budget_assumption=None, budget_capacity=None)
        pending = evaluate_complexity_gate(
            **arguments,
        )
        self.assertEqual(pending["status"], "pending_budget")
        self.assertIsNone(pending["selected_model"])
        self.assertIsNone(pending["selected_capacity"])

    def test_guardrails_use_conservative_interval_bounds(self):
        precision_failure = self.gate_arguments()
        precision_failure["precision_interval"] = {"lower": 0.399, "upper": 0.52}
        rejected = evaluate_complexity_gate(**precision_failure)
        self.assertEqual(rejected["status"], "selection_blocked")
        self.assertIn("precision_guardrail", rejected["failed_conditions"])
        self.assertIsNone(rejected["selected_model"])

        false_positive_failure = self.gate_arguments()
        false_positive_failure["false_positives_per_1000_interval"] = {
            "lower": 4.7, "upper": 6.001,
        }
        rejected = evaluate_complexity_gate(**false_positive_failure)
        self.assertEqual(rejected["status"], "selection_blocked")
        self.assertIn("false_positive_guardrail", rejected["failed_conditions"])

    def test_complexity_condition_failure_blocks_without_fallback(self):
        unstable = self.gate_arguments()
        unstable["stability_resolved"] = False
        unstable["stability_justification"] = "Rolling instability remains unresolved."
        rejected = evaluate_complexity_gate(**unstable)
        self.assertEqual(rejected["status"], "selection_blocked")
        self.assertIn("stability", rejected["failed_conditions"])
        self.assertIsNone(rejected["selected_model"])
        self.assertIsNone(rejected["selected_capacity"])

        inconclusive = self.gate_arguments()
        inconclusive["recall_difference_intervals"]["logistic_C=0.1"] = {
            "lower": 0.0, "upper": 0.05,
        }
        rejected = evaluate_complexity_gate(**inconclusive)
        self.assertIn("paired_recall_improvement", rejected["failed_conditions"])

    def test_gate_retains_complex_candidate_only_when_every_condition_passes(self):
        retained = evaluate_complexity_gate(**self.gate_arguments())
        self.assertEqual(retained["status"], "retain_complex")
        self.assertEqual(retained["selected_model"], "lightgbm_selected_626")
        self.assertEqual(retained["selected_capacity"], "0.01")
        self.assertEqual(retained["failed_conditions"], [])
