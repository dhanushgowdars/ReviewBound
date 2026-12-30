"""M3c-2 launcher rules: fit and time limits, no hidden retries, and label-free row choice.

These run without CatBoost. Its own tests are in experiments/catboost_lab/safety.py.
"""

from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys
from unittest import TestCase

import numpy as np

from experiments.catboost_lab import bridge, worker
from experiments.catboost_lab.bridge import FitFailed, Ledger, LimitReached, Limits
from experiments.encoding import Encoded

SMALL = Limits(fits=3, seconds=100, fit_seconds=10, worker_bytes=10**9)


def job_parts(fit_rows=40, score_rows=10):
    make = lambda n, start: {
        "numbers": np.zeros((n, 1), np.float32), "categories": np.ones((n, 1), np.int32),
        "times": np.arange(start, start + n), "ids": np.arange(start, start + n)}
    return make(fit_rows, 100) | {"labels": np.arange(fit_rows) % 2}, make(score_rows, 500)


class LedgerTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "ledger.json"

    def test_every_start_counts_and_the_limit_holds(self):
        ledger = Ledger(self.path, SMALL)
        for name in "abc":
            ledger.finish(ledger.start(name), "failed", 1)
        with self.assertRaisesRegex(LimitReached, "no fits left"):
            ledger.start("d")
        self.assertEqual(3, len(json.loads(self.path.read_text())))

    def test_one_retry_only_and_never_after_success(self):
        ledger = Ledger(self.path, SMALL)
        ledger.finish(ledger.start("a"), "failed", 1)
        ledger.finish(ledger.start("a"), "too slow", 1)
        with self.assertRaisesRegex(LimitReached, "failed twice"):
            ledger.start("a")
        ledger.finish(ledger.start("b"), "done", 1)
        with self.assertRaisesRegex(LimitReached, "already done"):
            ledger.start("b")

    def test_a_fit_starts_only_if_a_full_length_one_would_fit(self):
        ledger = Ledger(self.path, SMALL)
        ledger.finish(ledger.start("a"), "done", 90)
        ledger.finish(ledger.start("b"), "done", 0.5)
        with self.assertRaisesRegex(LimitReached, "total time"):
            ledger.start("c")

    def test_a_crash_is_charged_in_full(self):
        Ledger(self.path, SMALL).start("a")  # Never finished: the computer stopped.
        ledger = Ledger(self.path, SMALL)
        self.assertEqual(("interrupted", 10), (ledger.entries[0]["state"], ledger.seconds))

    def test_the_agreed_limits(self):
        self.assertEqual((86, 14_400, 900), (Limits().fits, Limits().seconds, Limits().fit_seconds))
        self.assertLessEqual(Limits().worker_bytes + 10**9, 6 * 10**9)


class LaunchTests(TestCase):
    def launch(self, code: str, limits=SMALL):
        fit, score = job_parts()
        with TemporaryDirectory() as folder:
            script = Path(folder) / "stub.py"
            script.write_text(code, encoding="utf-8")
            ledger = Ledger(Path(folder) / "ledger.json", limits)
            try:
                return bridge.fit_and_score(
                    Path(folder) / "job", "a", ledger, kind="synthetic", fit=fit, score=score,
                    last_fit_time=139, trees=5, seed=1, sampled=False, python=Path(sys.executable),
                    worker=script), ledger.entries
            except FitFailed as error:
                return str(error), ledger.entries

    def test_a_slow_fit_is_stopped_and_recorded(self):
        message, entries = self.launch("import time; time.sleep(60)", Limits(3, 100, 1, 10**9))
        self.assertIn("too slow", message)
        self.assertEqual("too slow", entries[0]["state"])
        self.assertLess(entries[0]["seconds"], 15)

    def test_a_crash_is_recorded_with_its_reason(self):
        message, entries = self.launch("raise ValueError('broken on purpose')")
        self.assertIn("broken on purpose", message)
        self.assertEqual("failed", entries[0]["state"])

    def test_the_job_on_disk_has_no_scoring_label(self):
        code = ("import sys,json,numpy as np,pathlib\n"
                "f=pathlib.Path(sys.argv[1])\n"
                "s=np.load(f/'score.npz')\n"
                "assert sorted(s.files)==['categories','ids','numbers','times'], s.files\n"
                "np.save(f/'scores.npy',np.zeros((10,1)))\n"
                "(f/'facts.json').write_text('{}')\n")
        (scores, _), entries = self.launch(code)
        self.assertEqual((10, 1), scores.shape)
        self.assertEqual("done", entries[0]["state"])


class RuleTests(TestCase):
    def test_project_data_is_locked(self):
        fit, score = job_parts()
        job = {"kind": "training_only", "trees": 5, "seed": 1, "sampled": False, "last_fit_time": 139,
               "staged": [], "memory_bytes": 1}
        with self.assertRaisesRegex(worker.JobRefused, "not approved"):
            worker.check_job(job, fit, score)
        worker.check_job(job | {"kind": "synthetic"}, fit, score)
        self.assertEqual(frozenset({"synthetic"}), worker.AUTHORISED_KINDS)

    def test_one_row_per_second_keeps_the_smallest_id(self):
        times, ids = np.array([5, 5, 7, 9, 9, 9]), np.array([12, 11, 30, 42, 40, 41])
        kept = bridge.one_row_per_second(times, ids)
        self.assertEqual([11, 30, 40], ids[kept].tolist())
        shuffled = np.array([3, 0, 5, 2, 4, 1])
        self.assertEqual([11, 30, 40], ids[shuffled][bridge.one_row_per_second(times[shuffled], ids[shuffled])].tolist())
        self.assertNotIn("labels", bridge.one_row_per_second.__code__.co_varnames)

    def test_a_tie_takes_fewer_trees(self):
        labels = np.array([0, 1, 0, 1])
        bad, good = np.array([4., 1, 3, 2]), np.array([1., 4, 2, 3])
        self.assertEqual(400, bridge.choose_trees(np.column_stack([bad, good, good, bad, good]), labels))
        with self.assertRaises(ValueError):
            bridge.choose_trees(np.zeros((4, 2)), labels)

    def test_categories_stay_whole_codes(self):
        encoded = Encoded(np.array([[1.5, 3], [np.nan, 0]], np.float32), ("amount", "card2"), (1,))
        parts = bridge.split(encoded)
        self.assertEqual([[3], [0]], parts["categories"].tolist())
        self.assertEqual((2, 1), parts["numbers"].shape)
        with self.assertRaises(ValueError):
            bridge.split(Encoded(np.array([[1.5]], np.float32), ("card2",), (0,)))
