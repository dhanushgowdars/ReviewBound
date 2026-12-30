"""The M3b list: old results keep their names, controls are fair, card1 is really gone."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from experiments import m3b, plan, runner
from experiments.encoding import fit_encoder
from experiments.features import NAMES
from experiments.plan import REVISED, WINDOWS, Setup
from experiments.rehearsal import synthetic_data
from experiments.trainers import StandInTrainer


class ListTests(TestCase):
    def test_m3a_results_keep_their_names(self):
        self.assertEqual(
            {"3252b80ab6507bc1", "33d05f16f4a690dd", "6d9eccd4fd357fde", "8dffb76b38772ee0",
             "9c1c16a226e10a85", "c8ebbe321a10dbe9"},
            {Setup(e, t).sha256()[:16] for e in ("one_hot", "native", "native_grouped")
             for t in (plan.ORIGINAL, REVISED)})

    def test_the_list_is_fixed_and_unique(self):
        listed = m3b.setups()
        self.assertEqual(17, len({s.sha256() for s in listed.values()}))
        self.assertFalse({s.sha256() for s in m3b.FROM_M3A.values()}
                         & {s.sha256() for s in listed.values()})
        self.assertTrue(all(s.training == plan.ORIGINAL and s.seed == plan.SEEDS[0]
                            for s in listed.values()))
        self.assertEqual({"A", "B", "C", "M3b", "M3b2", "M3c1"}, plan.AUTHORISED_STAGES)

    def test_one_hot_cannot_drop_an_input(self):
        with self.assertRaises(ValueError):
            Setup(without_inputs=("card1",))
        with self.assertRaises(ValueError):
            Setup("native", fit_choice="newest")


class FittingRowTests(TestCase):
    def test_controls_match_rows_or_days_and_never_reach_scoring_days(self):
        days = np.sort(np.random.default_rng(1).integers(1, 102, 20_000))
        for window in WINDOWS:
            rows = {c: runner.fitting_rows(days, window, Setup(gap_days=28, fit_choice=c))
                    for c in plan.FIT_CHOICES}
            self.assertEqual(window.fit_last - 28, days[rows["before_gap"]].max())
            self.assertEqual(len(rows["before_gap"]), len(rows["random_rows"]))
            self.assertEqual(len(rows["random_rows"]), len(set(rows["random_rows"])))
            self.assertEqual((29, window.fit_last),
                             (days[rows["recent_days"]].min(), days[rows["recent_days"]].max()))
            for chosen in rows.values():
                self.assertTrue((np.diff(chosen) > 0).all())
                self.assertLess(days[chosen].max(), window.score_first)


class RunTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        (Path(cls.folder.name) / "data").mkdir()
        cls.data = synthetic_data(Path(cls.folder.name) / "data")

    def test_card1_is_gone_but_its_history_stays(self):
        rows = np.arange(500)
        names = {n: set(fit_encoder(s.encoding, self.data.table, rows, s.families,
                                    released_history=s.released_history,
                                    without_inputs=s.without_inputs).names)
                 for n, s in (("A2", m3b.A2), ("N1", m3b.N1), ("N2", m3b.N2), ("N3", m3b.N3),
                              ("N4", m3b.N4))}
        history = {"card1_prior_count", "card1_prior_mean_amount", "proxy_prior_count",
                   "proxy_prior_mean_amount"}
        self.assertEqual(names["A2"] - {"card1"}, names["N1"])
        self.assertEqual(names["A2"] | set(NAMES), names["N2"])
        self.assertEqual(names["N2"] - {"card1"}, names["N3"])
        self.assertTrue(history <= names["N3"])
        self.assertEqual(names["N1"] - history, names["N4"])

    def test_the_whole_list_runs_and_resumes(self):
        target = Path(self.folder.name) / "run"
        first = m3b.execute(self.data, StandInTrainer(), target)
        self.assertEqual(list(m3b.setups()), list(first))
        gap = first["A2 gap 28"]["windows"][0]
        self.assertEqual(12, gap["fit_days"][1])
        self.assertEqual(gap["fit_rows"], first["A2 random_rows 28"]["windows"][0]["fit_rows"])
        self.assertGreaterEqual(gap["fit_rows"], gap["fit_positives"])
        lines = []
        self.assertEqual(first, m3b.execute(self.data, StandInTrainer(), target, lines.append))
        with self.assertRaises(runner.RunRefused):
            m3b.execute(replace(self.data, kind="training_only"), StandInTrainer(), target)
