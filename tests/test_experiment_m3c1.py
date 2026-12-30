"""M3c-1: sampling really happens and is matched, seeds are averaged fairly, rules stay as agreed."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np
from scipy.sparse import csr_matrix

from experiments import m3b, m3c1, plan, runner
from experiments.encoding import Encoded
from experiments.features import FAMILIES
from experiments.rehearsal import synthetic_data
from experiments.trainers import LightGBMTrainer, StandInTrainer

LATE, key = m3c1.LATE, m3c1.key


def report(found, ap=.3, reviews=20):
    """A result with 3 windows of 20 days. `found` is per window per day."""
    windows = []
    for w, days in enumerate(np.broadcast_to(found, (3, 20)).tolist()):
        daily = [{"day": 100 * w + d, "volume": 100 * reviews, "positives": 50, "reviews": reviews,
                  "found": n} for d, n in enumerate(days)]
        windows.append({"score": {"average_precision": ap, "capacities": {
            "0.01": {"tp": sum(days), "reviewed": 20 * reviews, "daily": daily}}}})
    return {"windows": windows}


class ListTests(TestCase):
    def test_seventy_setups_differ_only_as_planned(self):
        listed = m3c1.setups()
        self.assertEqual(70, len({s.sha256() for s in listed.values()}))
        self.assertEqual(["A0", "A2", "N2", "N3", "L5", "B4", "P1"], list(m3c1.CANDIDATES))
        for name, original in m3c1.CANDIDATES.items():
            for seed in range(20_261_126, 20_261_131):
                for late, gap in (("", 0), (LATE, 28)):
                    setup = listed[key(name, seed, late)]
                    self.assertEqual(replace(original, seed=seed, gap_days=gap,
                                             training=setup.training), setup)
                    self.assertEqual(replace(plan.ORIGINAL, name="original-sampled", row_share=.9),
                                     setup.training)

    def test_candidates_are_the_committed_ones(self):
        c = m3c1.CANDIDATES
        everything = tuple(FAMILIES)
        self.assertEqual(
            {"A0": ("one_hot", (), ()), "A2": ("native", (), ()), "N2": ("native", everything, ()),
             "N3": ("native", everything, ("card1",)), "L5": ("native", everything[:4], ()),
             "B4": ("native", ("sharing",), ()), "P1": ("native", everything, ("card1", "card2"))},
            {n: (s.encoding, s.families, s.without_inputs) for n, s in c.items()})


class SamplingTests(TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(4)
        x = rng.normal(size=(9_000, 6)).astype(np.float32)
        y = (x[:, 0] + rng.normal(size=9_000) > 1.5).astype(int)
        wide = Encoded(x, tuple("abcdef"), ())
        codes = Encoded(np.column_stack([rng.integers(1, 9, 9_000), x[:, 0]]).astype(np.float32),
                        ("card", "a"), (0,))
        sparse = Encoded(csr_matrix(np.where(x > 0, x, 0).astype(float)), tuple("abcdef"), ())
        fit = lambda data, seed, training=m3c1.SAMPLED: LightGBMTrainer().fit_predict(
            "M3c1", training, 626, seed, data, y, data).model_text
        cls.first = {n: fit(d, plan.SEEDS[1]) for n, d in
                     (("wide", wide), ("codes", codes), ("sparse", sparse))}
        cls.other = fit(wide, plan.SEEDS[2])
        cls.unsampled = fit(wide, plan.SEEDS[1], plan.ORIGINAL)

    def test_the_same_seed_samples_the_same_rows_for_different_inputs(self):
        samples = {m3c1.audit_model(text, plan.SEEDS[1])["sample"] for text in self.first.values()}
        self.assertEqual(1, len(samples))
        self.assertNotIn(m3c1.audit_model(self.other, plan.SEEDS[2])["sample"], samples)
        low, high = m3c1.audit_model(self.other, plan.SEEDS[2])["rows_per_tree"]
        self.assertTrue(.88 * 9_000 < low < high < .92 * 9_000)

    def test_a_model_without_sampling_or_with_the_wrong_seed_is_refused(self):
        with self.assertRaisesRegex(runner.RunRefused, "bagging_fraction"):
            m3c1.audit_model(self.unsampled, plan.SEEDS[1])
        with self.assertRaisesRegex(runner.RunRefused, "bagging_seed"):
            m3c1.audit_model(self.other, plan.SEEDS[1])
        silent = self.other.replace("[bagging_freq: 1]", "[bagging_freq: 0]")
        with self.assertRaisesRegex(runner.RunRefused, "bagging_freq"):
            m3c1.audit_model(silent, plan.SEEDS[2])


class ArithmeticTests(TestCase):
    def test_seeds_are_averaged_before_days_are_counted(self):
        new, old = [report(5), report(7)], [report(4), report(4)]
        self.assertTrue((m3c1.mean_daily_difference(new, old) == 2).all())
        self.assertEqual((3, 20), m3c1.mean_daily_difference(new, old).shape)
        with self.assertRaises(ValueError):
            m3c1.mean_daily_difference(new, old[:1])
        self.assertEqual({"mean": 3, "sd": 1, "min": 2, "max": 4, "median": 3}, m3c1.spread([2, 3, 4]))

    def rules(self, name="N2", seeds=(5,) * 5, main=6, late=5, ap=.3):
        original = {"A0": report(4), "A0" + LATE: report(4), name: report(main, ap), name + LATE: report(late)}
        sampled = {key("A0", s): report(4) for s in plan.SEEDS}
        sampled |= {key(name, s): report(n) for s, n in zip(plan.SEEDS, seeds)}
        return m3c1.eligibility(name, original, sampled)

    def test_all_six_rules_and_the_reference(self):
        self.assertTrue(self.rules()["eligible"])
        self.assertEqual([60] * 5, self.rules()["seed_gains"])
        self.assertTrue(self.rules("P1")["passes"])
        self.assertFalse(self.rules("P1")["eligible"])
        failed = lambda **k: [r[0] for r, ok in self.rules(**k)["rules"].items() if not ok]
        self.assertEqual(["4"], failed(seeds=(9, 9, 9, 9, 4)))  # One tie is not a gain.
        self.assertEqual(["5"], failed(late=4))
        self.assertEqual(["6"], failed(ap=.28))
        self.assertEqual(["1", "2"], failed(main=4))
        window = np.full((3, 20), 9)
        window[0] = 3
        self.assertEqual(["3"], failed(main=window))


class RunTests(TestCase):
    def test_the_list_runs_resumes_and_spots_a_changed_file(self):
        with TemporaryDirectory() as folder:
            (Path(folder) / "data").mkdir()
            data = synthetic_data(Path(folder) / "data")
            target = Path(folder) / "run"
            few = {k: v for k, v in m3c1.setups().items() if key("A2", plan.SEEDS[0]) in k or "B4 seed 20261130" in k}
            original, m3c1.setups = m3c1.setups, lambda: few
            try:
                first = m3c1.execute(data, StandInTrainer(), target)
                self.assertEqual(4, len(first["setups"]))
                self.assertEqual(first, m3c1.execute(data, StandInTrainer(), target))
                next(target.glob("private-*/W2.scores")).write_bytes(b"changed")
                with self.assertRaises(runner.RunRefused):
                    m3c1.execute(data, StandInTrainer(), target)
            finally:
                m3c1.setups = original
