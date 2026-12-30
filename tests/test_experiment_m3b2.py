"""M3b-2: families stay apart, late labels stay out, combinations follow the written rule."""

from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from experiments import m3b, m3b2, plan, runner
from experiments.encoding import fit_encoder
from experiments.features import FAMILIES
from experiments.plan import WINDOWS
from experiments.rehearsal import synthetic_data
from experiments.trainers import StandInTrainer

LATE = m3b2.LATE


def effect(**values):
    return {f: dict(zip(("total", "late", "first"), values.get(f, (0, 0, 0)))) for f in FAMILIES}


class ListTests(TestCase):
    def test_families_are_added_and_removed_one_at_a_time(self):
        self.assertEqual([10, 5, 4, 3, 1], [len(names) for names in FAMILIES.values()])
        for i, family in enumerate(FAMILIES, 1):
            self.assertEqual((family,), m3b2.ADDED[f"B{i}"].families)
            self.assertEqual(set(FAMILIES) - {family}, set(m3b2.REMOVED[f"L{i}"].families))
            self.assertEqual(m3b.A2, replace(m3b2.ADDED[f"B{i}"], families=()))
            self.assertEqual(m3b.N2, m3b2.REMOVED[f"L{i}"].with_families(family))

    def test_the_fixed_list_is_new_unique_and_only_the_gap_differs(self):
        listed = m3b2.setups()
        self.assertEqual(25, len({s.sha256() for s in listed.values()}))
        old = {s.sha256() for s in (m3b.setups() | m3b.FROM_M3A).values()}
        self.assertFalse(old & {s.sha256() for s in listed.values()})
        self.assertTrue({s.sha256() for _, s in m3b2.SAVED.values()} <= old)
        for name, setup in listed.items():
            self.assertEqual((plan.ORIGINAL, plan.SEEDS[0], "native", "before_gap"),
                             (setup.training, setup.seed, setup.encoding, setup.fit_choice))
            self.assertEqual(28 if name.endswith(LATE) else 0, setup.gap_days)
            if name + LATE in listed:
                self.assertEqual(replace(setup, gap_days=28), listed[name + LATE])

    def test_the_late_cutoff_removes_exactly_28_days(self):
        days = np.repeat(np.arange(1, 102), 5)
        for window in WINDOWS:
            fit = runner.fitting_rows(days, window, m3b2.setups()["B1" + LATE])
            self.assertEqual((1, window.fit_last - 28), (days[fit].min(), days[fit].max()))


class RuleTests(TestCase):
    def test_effects_add_both_directions(self):
        counts = {f"{n}{late}": (100, 10) for late in ("", LATE)
                  for n in ("A2", "N2", *(f"{k}{i}" for k in "BL" for i in range(1, 6)))}
        counts |= {"B1": (105, 11), "L1": (98, 10), "B1" + LATE: (97, 10), "L1" + LATE: (90, 7)}
        result = m3b2.effects(counts)
        self.assertEqual({"total": 5 + 2 - 3 + 10, "late": 7, "first": 4}, result["velocity"])
        self.assertEqual({"total": 0, "late": 0, "first": 0}, result["time"])

    def test_each_combination_follows_its_rule(self):
        chosen = m3b2.choose_combinations(effect(
            velocity=(5, -1, 2), amount=(9, 4, -1), sharing=(7, 3, 1), time=(-2, 6, 9)))
        self.assertEqual(("amount", "sharing"), chosen["C1"].families)
        self.assertEqual(("amount", "sharing", "time"), chosen["C2"].families)
        self.assertEqual((("velocity", "sharing"), ("card1",)),
                         (chosen["C3"].families, chosen["C3"].without_inputs))
        self.assertEqual({"C1": None, "C2": None, "C3": None}, m3b2.choose_combinations(effect()))


class RunTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.folder = TemporaryDirectory()
        cls.addClassCleanup(cls.folder.cleanup)
        cls.root = Path(cls.folder.name)
        (cls.root / "data").mkdir()
        cls.data = synthetic_data(cls.root / "data")
        trainer = StandInTrainer()
        for run in ("m3a", "m3b"):
            results = runner._Results(cls.root / run, cls.data, trainer, 1e9, lambda text: None, 9)
            for name, (where, setup) in m3b2.SAVED.items():
                if where == run:
                    results.get(name, "H", setup)

    def test_card_fields_leave_but_history_and_behaviour_stay(self):
        rows = np.arange(400)
        names = {n: set(fit_encoder(s.encoding, self.data.table, rows, s.families,
                                    without_inputs=s.without_inputs).names)
                 for n, s in ({"N2": m3b.N2} | m3b2.CARD).items()}
        self.assertEqual({"card1", "card2"}, names["N2"] - names["P1"])
        self.assertEqual({"card1", "card2", "card3", "card5"}, names["N2"] - names["P2"])
        self.assertLessEqual({"card1_prior_count", "k_count_7d", "card4", "card6"}, names["P2"])

    def test_the_list_runs_selects_and_resumes(self):
        saved = m3b2.load_saved(self.data, self.root)
        target = self.root / "run"
        lines = []
        first = m3b2.execute(self.data, StandInTrainer(), target, saved, lines.append)
        self.assertLessEqual(set(m3b2.setups()), set(first["setups"]))
        self.assertEqual({"C1", "C2", "C3"}, set(first["combinations"]))
        trained = sum(text.startswith("trained") for text in first["combinations"].values())
        self.assertEqual(25 + 2 * trained, len(first["setups"]))
        self.assertEqual(first, m3b2.execute(self.data, StandInTrainer(), target, saved))
        with self.assertRaises(runner.RunRefused):
            m3b2.load_saved(replace(self.data, identity={"payments.csv": "other"}), self.root)
