"""The whole plan, followed end to end with invented payments and stand-in scores."""

from dataclasses import replace
from unittest.mock import patch

from experiments import plan, runner, source
from experiments.runner import RunRefused, execute, output_directory
from experiments.trainers import StandInTrainer
from tests.experiment_run_fixtures import Fixture, Planted


class ExecutionTests(Fixture):
    def test_no_gain_keeps_the_released_model(self):
        summary = execute(self.data, Planted(self.data, "nothing"), self.root / "run")
        self.assertIsNone(summary["finalist"])
        self.assertIn("keep it", summary["status"])
        self.assertEqual({arm.id for arm in plan.matrix()}, set(summary["arms"]))

    def test_failure_is_recorded_then_resumed(self):
        class Breaks(StandInTrainer):
            left = 4

            def fit_predict(self, *arguments):
                self.left -= 1
                if self.left < 0:
                    raise MemoryError("no room")
                return super().fit_predict(*arguments)

        folder = self.root / "run"
        with self.assertRaises(MemoryError):
            execute(self.data, Breaks(), folder)
        self.assertEqual((1, 1), (len(list(folder.glob("setup-*.json"))),
                                  len(list(folder.glob("failed-*.json")))))
        kept = {p.name: p.read_bytes() for p in folder.glob("setup-*.json")}
        summary = execute(self.data, StandInTrainer(), folder)
        self.assertTrue(summary["status"].startswith("complete"))
        self.assertEqual([], list(folder.glob("failed-*.json")))
        for name, content in kept.items():
            self.assertEqual(content, (folder / name).read_bytes())

    def test_time_limit_stops_and_can_continue(self):
        summary = execute(self.data, StandInTrainer(), self.root / "run", limit=0)
        self.assertIn("time limit before A0", summary["status"])
        self.assertEqual({}, summary["arms"])
        summary = execute(self.data, StandInTrainer(), self.root / "run", limit=1e-9)
        self.assertIn("time limit before B1", summary["status"])

    def test_real_data_must_reproduce_the_baseline_first(self):
        trainer = StandInTrainer()
        trainer.data_kind = "training_only"
        summary = execute(replace(self.data, kind="training_only"), trainer, self.root / "run")
        self.assertEqual("stopped: the baseline was not reproduced", summary["status"])
        self.assertEqual(["A0"], list(summary["arms"]))

    def test_released_artifacts_and_foreign_folders_are_refused(self):
        for name in ("../p2_t2_lightgbm_full", "P2", "", "a/b", "a" * 41):
            with self.assertRaises(RunRefused):
                output_directory(name)
        for root in ("artifacts", "artifacts/p2_t4_selection", "artifacts/p4_t6_policy_lab"):
            with self.assertRaises(RunRefused):
                output_directory("x", source.ROOT / root)
        (self.root / "run").mkdir()
        (self.root / "run" / "notes.txt").write_text("mine")
        with self.assertRaisesRegex(RunRefused, "not empty"):
            execute(self.data, StandInTrainer(), self.root / "run")

    def test_two_runs_cannot_share_a_folder(self):
        (self.root / "run").mkdir()
        with runner._single_run(self.root / "run"), self.assertRaisesRegex(RunRefused, "another run"):
            execute(self.data, StandInTrainer(), self.root / "run")
