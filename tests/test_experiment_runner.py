"""The runner follows the written plan and cannot train, overwrite or reach later data.

No model is fitted here. Scores come from a stand-in, or from fakes written in the test.
Real fits on invented rows are in test_experiment_m3a.py.
"""

from dataclasses import replace
import io
from contextlib import redirect_stdout
import json
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from experiments import __main__ as cli, plan, runner, source
from experiments.encoding import Encoded
from experiments.plan import BASELINE, LAST_COMPLETE_TRAINING_DAY, REVISED, WINDOWS, Setup, Window
from experiments.runner import RunRefused, execute, run_setup, window_rows
from experiments.scoring import compare, family_rule, promotion_rules, required_extra, score_window
from experiments.trainers import LightGBMTrainer, StandInTrainer, TrainingNotAuthorised
from pipeline.evaluate_stability import (
    LIGHTGBM_CONFIGURATION, LIGHTGBM_ITERATIONS, ROLLING_FOLDS, fold_indices,
)
from pipeline.metrics import evaluate_capacity_ceiling
from pipeline.train_lightgbm import _classifier
from tests.experiment_run_fixtures import Fixture

DAY = 86_400


class PlanTests(TestCase):
    def test_windows_match_the_released_checks_and_stay_in_training(self):
        self.assertEqual(ROLLING_FOLDS, tuple(
            (w.fit_first, w.fit_last, w.score_first, w.score_last) for w in WINDOWS))
        self.assertEqual(100, LAST_COMPLETE_TRAINING_DAY)
        for bad in ((1, 80, 81, 101), (1, 100, 102, 140), (1, 50, 50, 60)):
            with self.assertRaises(ValueError):
                Window("bad", *bad, 0, 0)

    def test_every_stage_is_written_down(self):
        arms = plan.matrix()
        self.assertEqual(list("ABCDEFGHIJ"), sorted({arm.stage for arm in arms}))
        self.assertEqual(len(arms), len({arm.id for arm in arms}))
        for arm in arms:
            for field in ("hypothesis", "features", "model", "compared_with", "accept", "stop"):
                self.assertTrue(getattr(arm, field), (arm.id, field))
        self.assertTrue(next(a for a in arms if a.stage == "J").status.startswith("locked"))

    def test_plan_hash_moves_with_the_plan(self):
        before = plan.plan_sha256()
        self.assertEqual(before, plan.plan_sha256())
        with patch.object(plan, "PATIENCE", 50):
            self.assertNotEqual(before, plan.plan_sha256())

    def test_dry_run_opens_no_data_and_trains_nothing(self):
        with patch.object(source, "verify_training_source", side_effect=AssertionError), \
                patch.object(LightGBMTrainer, "_model", side_effect=AssertionError), \
                patch("sys.argv", ["experiments", "plan", "--json"]), \
                redirect_stdout(io.StringIO()) as printed:
            cli.main()
        value = json.loads(printed.getvalue())
        self.assertEqual(["A", "B", "C", "M3b", "M3b2", "M3c1"], value["approved_stages"])
        self.assertEqual(len(plan.matrix()), len(value["arms"]))


class NoTrainingTests(Fixture):
    def test_only_m3a_and_the_later_lists_are_approved_and_every_other_way_in_refuses(self):
        self.assertEqual(frozenset({"A", "B", "C", "M3b", "M3b2", "M3c1"}), plan.AUTHORISED_STAGES)
        empty = Encoded(np.zeros((2, 1), np.float32), ("x",), ())
        with patch("lightgbm.LGBMClassifier.fit", side_effect=AssertionError("trained")):
            for stage in "DEFGHIJ":
                with self.assertRaises(TrainingNotAuthorised):
                    LightGBMTrainer().fit_predict(stage, plan.ORIGINAL, 5, 1, empty, [0, 1], empty)
                with self.assertRaises(TrainingNotAuthorised):
                    LightGBMTrainer().choose_trees(stage, REVISED, 1, empty, [0, 1], empty, [0, 1])
            for confirmation, through in (("wrong", "C"), (plan.plan_sha256(), "H")):
                with patch("sys.argv", ["experiments", "run", "--name", "x", "--through", through,
                                        "--confirm-plan", confirmation]), \
                        patch.object(runner, "load_training_data", side_effect=AssertionError), \
                        self.assertRaisesRegex(SystemExit, "Refused"):
                    cli.main()

    def test_trainers_and_data_cannot_be_mixed(self):
        with self.assertRaises(RunRefused):
            execute(self.data, LightGBMTrainer(), self.root / "a")
        with self.assertRaises(RunRefused):
            execute(replace(self.data, kind="training_only"), StandInTrainer(), self.root / "b")
        self.assertEqual([], list(self.root.iterdir()))

    def test_no_command_accepts_a_data_path_or_later_period(self):
        for extra in (["--source", "x"], ["--data", "x"], ["--final"], ["--period", "validation"]):
            with patch("sys.argv", ["experiments", "run", "--name", "x", "--through", "C",
                                    "--confirm-plan", "y", *extra]), \
                    patch("sys.stderr", io.StringIO()), self.assertRaises(SystemExit) as stop:
                cli.main()
            self.assertEqual(2, stop.exception.code)

    def test_approved_baseline_would_use_exactly_the_released_settings(self):
        with patch.object(plan, "AUTHORISED_STAGES", frozenset("A")):
            mine = LightGBMTrainer._model("A", plan.ORIGINAL, plan.ORIGINAL.trees, plan.SEEDS[0])
            tuned = LightGBMTrainer._model("A", plan.tuning_draws()[0], 7, 99).get_params()
        released = _classifier(LIGHTGBM_CONFIGURATION, n_estimators=LIGHTGBM_ITERATIONS)
        self.assertEqual(released.get_params(), mine.get_params())
        self.assertEqual((1, 99, 99, 7), (tuned["subsample_freq"], tuned["random_state"],
                                          tuned["bagging_seed"], tuned["n_estimators"]))


class WindowTests(Fixture):
    def test_rows_match_the_released_windows(self):
        days = self.data.table.days
        for window, fold in zip(WINDOWS, ROLLING_FOLDS):
            for mine, theirs in zip(window_rows(days, window, 0), fold_indices(days.tolist(), fold)):
                np.testing.assert_array_equal(theirs, mine)
        fit, _ = window_rows(days, WINDOWS[0], 28)
        self.assertEqual(12, days[fit].max())

    def test_trainer_never_sees_scoring_labels_or_stops_on_scoring_days(self):
        seen = []

        class Watch(StandInTrainer):
            def choose_trees(self, stage, training, seed, fit, fit_labels, stop, stop_labels):
                seen.append(("choose", len(fit_labels), len(stop_labels)))
                return 9

            def fit_predict(self, stage, training, trees, seed, fit, fit_labels, score):
                seen.append(("fit", len(fit_labels), trees))
                return super().fit_predict(stage, training, trees, seed, fit, fit_labels, score)

        report = run_setup(self.data, replace(BASELINE, training=REVISED), "C", Watch())[0]
        for i, (window, result) in enumerate(zip(WINDOWS, report["windows"])):
            fit, _ = window_rows(self.data.table.days, window, 0)
            choose, final = seen[2 * i:2 * i + 2]
            self.assertEqual(len(fit), choose[1] + choose[2])
            self.assertEqual(("fit", len(fit), 9), final)
            self.assertLessEqual(result["early_stopping"]["stop_days"][1], window.fit_last)

    def test_changing_scoring_labels_cannot_change_scores(self):
        days = self.data.table.days
        flipped = self.data.labels.copy()
        flipped[days >= 81] = 1 - flipped[days >= 81]
        digests = [run_setup(replace(self.data, labels=labels), Setup("native", REVISED), "C",
                             StandInTrainer())[0]["windows"][2]["score"]["score_sha256"]
                   for labels in (self.data.labels, flipped)]
        self.assertEqual(*digests)


class ScoringTests(TestCase):
    def test_hand_worked_queue_ceilings_and_empty_days(self):
        # Day 1: 200 payments, 3 frauds, 2 slots. Day 2: 50 payments, 1 fraud, no slot.
        ids = list(range(1, 251))
        times = [DAY] * 200 + [2 * DAY] * 50
        labels = [int(i in (1, 2, 3, 201)) for i in ids]
        scores = np.array([.9 if i in (3, 50, 60) else 0. for i in ids])
        result = score_window(ids, times, labels, scores)["capacities"]["0.01"]
        self.assertEqual((2, 1, 1, 3), tuple(result[k] for k in ("reviewed", "tp", "fp", "fn")))
        self.assertEqual([2, 0], [day["reviews"] for day in result["daily"]])
        self.assertEqual([1, 0], [day["found"] for day in result["daily"]])
        self.assertEqual((.5, .5), (result["pooled_ceiling_recall"], result["daily_ceiling_recall"]))
        labels = [int(i == 1 or i > 240) for i in ids]
        result = score_window(ids, times, labels, scores)["capacities"]["0.01"]
        self.assertEqual((2 / 11, 1 / 11), (  # The two ceilings are different questions.
            result["pooled_ceiling_recall"], result["daily_ceiling_recall"]))
        self.assertEqual(1, evaluate_capacity_ceiling(
            [3, 50], [{"TransactionID": i, "TransactionDT": t} for i, t in zip(ids, times)],
            [{"TransactionID": i, "isFraud": y} for i, y in zip(ids, labels)], .01).maximum_found)

    @staticmethod
    def report(found_by_day, reviews=10, ap=.3):
        windows = []
        for w, days in enumerate(found_by_day):
            daily = [dict(day=w * 20 + d, volume=1_000, positives=30, reviews=reviews, found=n)
                     for d, n in enumerate(days)]
            windows.append({"score": {"average_precision": ap, "capacities": {"0.01": {
                "tp": sum(days), "reviewed": reviews * len(days), "daily": daily}}}})
        return {"windows": windows}

    def test_paired_comparison(self):
        old = self.report([[5] * 20] * 3)
        new = self.report([[6] * 20, [6] * 10 + [5] * 10, [4] * 5 + [5] * 15])
        result = compare(new, old)
        self.assertEqual((600, 25, [20, 10, -5]), (
            result["reviews"], result["extra_found"], result["extra_by_window"]))
        self.assertEqual((30, 5, 25), tuple(result[f"days_{k}"] for k in ("won", "lost", "tied")))
        self.assertLess(result["extra_interval_95"]["lower"], 25)
        self.assertGreater(result["extra_interval_95"]["upper"], 25)
        self.assertTrue(family_rule(result))
        with self.assertRaises(ValueError):
            compare(self.report([[5] * 20] * 3, reviews=11), old)

    def test_family_rule_edges(self):
        for windows, expected in (([5, 0, -4], True), ([9, -1, -1], False), ([0, 0, 0], False),
                                  ([1, 1, -2], False)):
            self.assertEqual(expected, family_rule(
                {"extra_found": sum(windows), "extra_by_window": windows}), windows)

    def test_three_points_at_the_recorded_workload(self):
        self.assertEqual((35, 56), (required_extra(1_143), required_extra(1_848)))
        self.assertEqual(577, 542 + required_extra(1_143))

    def test_each_promotion_rule_can_fail_alone(self):
        good = {"reviews": 1_848, "extra_found": 56, "extra_by_window": [20, 20, 16],
                "reviews_by_window": [564, 609, 675], "mean_average_precision_change": -.01,
                "extra_interval_95": {"lower": 1, "upper": 90}}
        seeds, late = [{"extra_found": 1}] * 5, {"extra_found": 1}
        self.assertTrue(promotion_rules(good, seeds, late)["promote"])
        cases = {
            "1_size": (dict(good, extra_found=55), seeds, late),
            "2_interval_above_zero": (dict(good, extra_interval_95={"lower": 0, "upper": 9}), seeds, late),
            "3_no_window_loses_over_2_points": (dict(good, extra_by_window=[40, 30, -14]), seeds, late),
            "4_every_seed_gains": (good, seeds[:4] + [{"extra_found": 0}], late),
            "5_gain_with_late_labels": (good, seeds, {"extra_found": 0}),
            "6_average_precision_holds": (dict(good, mean_average_precision_change=-.0101), seeds, late),
        }
        for rule, arguments in cases.items():
            result = promotion_rules(*arguments)
            self.assertFalse(result["promote"])
            self.assertEqual([rule], [name for name, ok in result["rules"].items() if not ok])
        self.assertFalse(promotion_rules(good, seeds[:4], late)["promote"])
