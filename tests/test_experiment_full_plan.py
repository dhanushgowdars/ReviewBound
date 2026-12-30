"""Every stage of the plan, with one feature family that really does help."""

from collections import Counter
from dataclasses import replace
from unittest.mock import patch

from experiments import plan
from experiments.runner import RunRefused, execute
from tests.experiment_run_fixtures import Fixture, Planted


class FullPlanTests(Fixture):
    def test_a_helpful_family_is_found_kept_and_checked(self):
        trainer = Planted(self.data, "k_same_amount_24h")
        summary = execute(self.data, trainer, self.root / "run")
        arms = summary["arms"]
        self.assertEqual({arm.id for arm in plan.matrix()}, set(arms))
        self.assertEqual("leader", arms["E1"]["decision"])
        for rejected in ("B1", "B2", "C1", "C2", "C3", "D1", "F1", "G1", "H0"):
            self.assertEqual("rejected", arms[rejected]["decision"], rejected)
        self.assertEqual("kept amount", arms["H2"]["decision"])
        self.assertTrue(arms["H1"]["decision"].startswith("skipped"))
        self.assertEqual("dropped released_history", arms["H6"]["decision"])
        self.assertEqual(["amount"], summary["finalist"]["setup"]["families"])
        self.assertTrue(summary["finalist"]["promotion"]["promote"])
        self.assertEqual({"one_hot", "native", "native_grouped"},
                         {k.split(" / ")[0] for k in summary["encoding_by_training"]})
        self.assertEqual(6, len(summary["encoding_by_training"]))
        self.assertEqual(set("ABCDEFGH"), {stage for stage, *_ in trainer.calls})
        self.assertGreaterEqual(min(Counter(c[3] for c in trainer.calls)[s] for s in plan.SEEDS), 6)

        # Finished work is reused, and the answer is the same.
        again = execute(self.data, Planted(self.data, "k_same_amount_24h"), self.root / "run")
        self.assertEqual(0, again["setups_run_now"])
        self.assertEqual(summary["finalist"], again["finalist"])

        # A changed result, or different code, data or plan, is refused.
        stored = next((self.root / "run").glob("setup-*.json"))
        original = stored.read_text(encoding="utf-8")
        stored.write_text(original.replace('"found": 1', '"found": 2', 1), encoding="utf-8")
        with self.assertRaisesRegex(RunRefused, "changed after"):
            execute(self.data, trainer, self.root / "run")
        stored.write_text(original[:50], encoding="utf-8")
        with self.assertRaisesRegex(RunRefused, "damaged"):
            execute(self.data, trainer, self.root / "run")
        stored.write_text(original, encoding="utf-8")
        with patch.object(plan, "PATIENCE", 50), self.assertRaisesRegex(RunRefused, "different"):
            execute(self.data, trainer, self.root / "run")
        with self.assertRaisesRegex(RunRefused, "different"):
            execute(replace(self.data, identity={}), trainer, self.root / "run")
