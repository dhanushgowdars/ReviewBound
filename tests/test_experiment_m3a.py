"""M3a: six configurations, compared fairly. LightGBM is fitted here on invented rows only."""

from dataclasses import replace
import time
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from experiments import plan, trainers
from experiments.encoding import Encoded, fit_encoder
from experiments.measure import MemoryWatch
from experiments.plan import BASELINE, ORIGINAL, REVISED, WINDOWS, Setup
from experiments.runner import RunRefused, _read, execute, private_folder, read_private, run_setup
from experiments.scoring import choose_anchor
from experiments.trainers import LightGBMTrainer, StandInTrainer
from tests.experiment_run_fixtures import Fixture
from tests import test_experiment_runner as runner_tests



class InventedRowsLightGBM(LightGBMTrainer):
    data_kind = "synthetic"


class RealFitTests(Fixture):
    def setUp(self):
        super().setUp()
        for name, value in (("MAX_TREES", 40), ("PATIENCE", 5)):
            change = patch.object(trainers, name, value)
            change.start()
            self.addCleanup(change.stop)

    def fit(self, data, encoding, training):
        return run_setup(data, Setup(encoding, training), "C", InventedRowsLightGBM())

    def test_scoring_labels_and_payments_cannot_change_a_model(self):
        """Flip every label after the first window's fitting days, and alter those payments too."""
        later = self.data.table.days > WINDOWS[0].fit_last
        labels = np.where(later, 1 - self.data.labels, self.data.labels)
        released = [dict(row, card1="new", ProductCD="new") if late else row
                    for row, late in zip(self.data.table.released, later)]
        changed_labels = replace(self.data, labels=labels)
        changed_rows = replace(self.data, table=replace(self.data.table, released=released))
        for encoding in ("one_hot", "native", "native_grouped"):
            result, files = self.fit(self.data, encoding, REVISED)
            _, relabelled = self.fit(changed_labels, encoding, REVISED)
            rebuilt, altered = self.fit(changed_rows, encoding, REVISED)
            self.assertEqual(files["W1.model.txt"], relabelled["W1.model.txt"], encoding)
            self.assertEqual(files["W1.scores"], relabelled["W1.scores"], encoding)
            self.assertEqual(files["W1.model.txt"], altered["W1.model.txt"], encoding)
            self.assertEqual(result["windows"][0]["encoder"], rebuilt["windows"][0]["encoder"])
            self.assertNotEqual(files["W2.model.txt"], relabelled["W2.model.txt"], encoding)

    def test_the_tree_count_comes_from_the_inner_days_and_repeats(self):
        first, files = self.fit(self.data, "native", REVISED)
        second, again = self.fit(self.data, "native", REVISED)
        self.assertEqual(files, again)
        self.assertEqual([w["trees"] for w in first["windows"]], [w["trees"] for w in second["windows"]])
        for window, planned in zip(first["windows"], WINDOWS):
            inner = window["early_stopping"]
            self.assertEqual(window["fit_rows"], inner["fit_rows"] + inner["stop_rows"])
            self.assertLessEqual(inner["stop_days"][1], planned.fit_last)
            self.assertTrue(1 <= window["trees"] <= 40)
        # The released tree count is used as it is, with no inner split.
        fixed, _ = self.fit(self.data, "native", replace(ORIGINAL, trees=7))
        self.assertEqual([(7, None)] * 3, [(w["trees"], w["early_stopping"]) for w in fixed["windows"]])

    def test_lightgbm_really_treats_codes_as_categories(self):
        rows = np.arange(4_000)
        encoded = fit_encoder("native", self.data.table, rows).transform(self.data.table, rows)
        labels = self.data.labels[rows]
        fitted = LightGBMTrainer().fit_predict("B", replace(ORIGINAL, trees=5), 5, plan.SEEDS[0],
                                              encoded, labels, encoded)
        self.assertIn("card1", fitted.facts["categories_kept_by_lightgbm"])
        self.assertNotIn("TransactionAmt", fitted.facts["categories_kept_by_lightgbm"])
        import lightgbm

        booster = lightgbm.Booster(model_str=fitted.model_text)
        for wrong in ((), (0, *encoded.categorical)):
            with self.assertRaisesRegex(RuntimeError, "wrong kind"):
                LightGBMTrainer._inspect(booster, Encoded(encoded.values, encoded.names, wrong))


class IsolationTests(Fixture):
    def test_configurations_differ_only_where_they_should(self):
        settings = {name: LightGBMTrainer._model("A", training, 9, plan.SEEDS[0]).get_params()
                    for name, training in (("original", ORIGINAL), ("revised", REVISED))}
        self.assertEqual(settings["original"], settings["revised"])
        self.assertEqual({"A0", "A1", "A2", "A3", "A4", "A5"}, set(plan.M3A))
        arms = {arm.id: arm for arm in plan.matrix()}
        for owner_name, arm in plan.M3A.items():
            self.assertIn(arms[arm].stage, "ABC", owner_name)
            self.assertIn("16 released inputs", arms[arm].features)

    def test_m3a_stops_after_the_grid_and_resumes(self):
        folder, lines = self.root / "run", []
        summary = execute(self.data, StandInTrainer(), folder, through="C", log=lines.append)
        self.assertEqual(set(plan.M3A.values()), set(summary["arms"]))
        self.assertEqual("complete through stage C", summary["status"])
        self.assertIn("27 fits done, at most 0 left", lines[-1])
        self.assertEqual(6, len(list(folder.glob("setup-*.json"))))
        again = execute(self.data, StandInTrainer(), folder, through="C")
        self.assertEqual((0, summary["arms"]), (again["setups_run_now"], again["arms"]))

        # The saved scores are the ones that were measured, and tampering is noticed.
        result = _read(next(folder.glob("setup-*.json")))
        self.assertEqual(result["windows"][0]["score"]["cohort"]["rows"],
                         len(read_private(folder, result, "W1")))
        self.assertIn("code_commit", result)
        self.assertGreater(result["peak_memory_bytes"], 10**7)
        path = private_folder(folder, result["setup_sha256"]) / "W1.scores"
        original = path.read_bytes()
        path.write_bytes(original[::-1])
        with self.assertRaisesRegex(RunRefused, "missing or was changed"):
            execute(self.data, StandInTrainer(), folder, through="C")
        path.write_bytes(original)
        with self.assertRaises(ValueError):
            execute(self.data, StandInTrainer(), folder, through="D")

    def test_memory_watch_sees_a_short_peak(self):
        with MemoryWatch() as watch:
            before = watch.peak
            block = np.ones(60 * 2**20, np.uint8)
            time.sleep(.2)  # The watch samples every 50 ms.
            del block
        self.assertGreater(watch.peak - before, 40 * 2**20)


class AnchorTests(TestCase):
    report = staticmethod(runner_tests.ScoringTests.report)

    def test_anchor_rule(self):
        def flat(*totals, ap=.3):
            return self.report([[n // 20] * 20 for n in totals], reviews=50, ap=ap)

        base = {"A0": flat(200, 200, 200), "A1": flat(220, 200, 200)}
        self.assertEqual("A1", choose_anchor(base)["anchor"])
        # More in total than A1, but it loses over 2 points (20 of 1,000) in one window.
        spiky = {**base, "A2": flat(400, 400, 160)}
        self.assertEqual("A1", choose_anchor(spiky)["anchor"])
        better = {**base, "A2": flat(240, 220, 200), "A3": flat(260, 220, 200)}
        self.assertEqual({"qualifying": ["A3", "A2", "A1"], "anchor": "A3"}, choose_anchor(better))
        # Beats A0 only: not enough. And if nothing beats A0, A0 stays.
        self.assertEqual("A1", choose_anchor({**base, "A2": flat(200, 220, 180)})["anchor"])
        self.assertEqual("A0", choose_anchor({"A0": flat(200, 200, 200), "A1": flat(200, 200, 180)})["anchor"])
        tie = {**base, "A2": flat(240, 220, 200), "A3": flat(240, 220, 200, ap=.31)}
        self.assertEqual("A3", choose_anchor(tie)["anchor"])
