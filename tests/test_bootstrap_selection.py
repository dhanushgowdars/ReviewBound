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

    def test_complexity_gate_fails_closed_without_budget_or_evidence(self):
        pending = evaluate_complexity_gate(
            budget_assumption=None,
            budget_capacity=None,
            simpler_reference="logistic_C=0.1",
            recall_difference_interval={"lower": 0.01, "upper": 0.03},
            guardrails_acceptable=True,
            stability_resolved=True,
            errors_reviewable=True,
        )
        self.assertEqual(pending["status"], "pending_budget")
        self.assertIsNone(pending["selected_model"])
        self.assertIsNone(pending["selected_capacity"])

        unstable = evaluate_complexity_gate(
            budget_assumption="synthetic 1% scenario",
            budget_capacity="0.01",
            simpler_reference="logistic_C=0.1",
            recall_difference_interval={"lower": 0.01, "upper": 0.03},
            guardrails_acceptable=True,
            stability_resolved=False,
            errors_reviewable=True,
        )
        self.assertEqual(unstable["status"], "retain_simpler")
        self.assertEqual(unstable["selected_model"], "logistic_C=0.1")
        self.assertNotEqual(unstable["selected_model"], "lightgbm_selected_626")
