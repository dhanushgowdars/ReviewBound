"""Time-safety tests on invented rows. Run with the CatBoost environment:

  ReviewBound-catboost-env/Scripts/python.exe -I experiments/catboost_lab/safety.py

How the exact tests work: labels are coin flips, and the only way to predict them is the forbidden
information. A clean setup must then stay at the loss of a coin flip, ln 2 = 0.693. Any use of the
forbidden information makes the loss fall. Negative controls break the rule on purpose and must be
caught, or the test proves nothing.
"""

from __future__ import annotations

import math
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import worker  # noqa: E402
from catboost import CatBoostClassifier, CatBoostError, Pool  # noqa: E402

COIN, CLEAN, LEAK = math.log(2), 0.01, 0.10  # Written before the first run of this file.
PAIRS = 4_000
SEEN: list[tuple[str, str]] = []


def note(what: str, value: object) -> None:
    SEEN.append((what, f"{value:.4f}" if isinstance(value, float) else str(value)))


def table(categories, labels=None, weight=None, **extra):
    codes = np.column_stack(categories).astype(np.int32)
    part = {"numbers": np.empty((len(codes), 0), np.float32), "categories": codes}
    made = worker.pool(part, labels)
    if weight is not None:
        made.set_weight(weight)
    for name, value in extra.items():
        getattr(made, f"set_{name}")(value)
    return made


def fitted(data: Pool, trees: int = 30, sampled: bool = False, **changes):
    chosen = {k: v for k, v in (worker.settings(trees, 7, sampled) | changes).items() if v is not None}
    return CatBoostClassifier(**chosen, thread_count=4, allow_writing_files=False, verbose=0).fit(data)


def loss(*args, trees: int = 30, changes=None, **named) -> float:
    model = fitted(table(*args, **named), trees, **(changes or {}))
    return float(model.get_evals_result()["learn"]["Logloss"][-1])


def world(rows: int = 6_000, seed: int = 3, start: int = 1_000):
    """An ordinary learnable job, in the worker's own format."""
    rng = np.random.default_rng(seed)
    total = rows + 1_500
    codes = np.column_stack([rng.integers(1, 400, total), rng.integers(1, 40, total),
                             rng.integers(1, 5, total)]).astype(np.int32)
    numbers = rng.normal(size=(total, 3)).astype(np.float32)
    numbers[rng.random((total, 3)) < .05] = np.nan
    risk = np.random.default_rng(99).normal(size=400)[codes[:, 0]] + np.nan_to_num(numbers[:, 0])
    labels = (risk + rng.normal(size=total) > 1.5).astype(np.int8)
    times = start + np.arange(total) * 10
    whole = {"numbers": numbers, "categories": codes, "times": times, "ids": np.arange(total) + 50_000}
    fit = {k: v[:rows] for k, v in whole.items()} | {"labels": labels[:rows]}
    score = {k: v[rows:] for k, v in whole.items()}
    job = {"kind": "synthetic", "trees": 60, "seed": 7, "sampled": False, "staged": [],
           "last_fit_time": int(times[rows - 1]), "memory_bytes": 5 * 10**9}
    return job, fit, score, labels[rows:]


def go(job, fit, score):
    with tempfile.TemporaryDirectory() as folder:
        return worker.run(job, fit, score, Path(folder))


class Safety(unittest.TestCase):
    def setUp(self):
        rng = np.random.default_rng(0)
        self.coin = rng.integers(0, 2, PAIRS)
        self.rng = rng

    def clean(self, what, value):
        note(what, value)
        self.assertGreater(value, COIN - CLEAN)

    def caught(self, what, value):
        note("CONTROL " + what, value)
        self.assertLess(value, COIN - LEAK)

    def test_01_a_later_label_never_describes_an_earlier_row(self):
        # Each category appears early and late with the same coin flip. Only early rows are judged.
        twice, labels = np.tile(np.arange(PAIRS), 2), np.tile(self.coin, 2)
        weight = np.r_[np.ones(PAIRS), np.full(PAIRS, 1e-9)]
        self.clean("early rows, time order", loss([twice], labels, weight))
        self.caught("early rows, random order", loss([twice], labels, weight, changes={"has_time": False}))

    def test_02_category_counts_never_use_later_rows(self):
        # A category returns later exactly when its early label is 1.
        back = np.arange(PAIRS)[self.coin == 1]
        codes = np.r_[np.arange(PAIRS), back]
        labels = np.r_[self.coin, self.rng.integers(0, 2, len(back))]
        weight = np.r_[np.ones(PAIRS), np.full(len(back), 1e-9)]
        self.clean("early rows, our statistic", loss([codes], labels, weight))
        self.caught("early rows, CatBoost's default statistics",
                    loss([codes], labels, weight, changes={"simple_ctr": None, "combinations_ctr": None}))

    def test_03_native_same_second_use(self):
        """The strict contract FAILS here. The test records that fact, and what does not repair it."""
        pair, labels = np.repeat(np.arange(PAIRS), 2), np.repeat(self.coin, 2)
        for name, changes, extra in (
            ("as proposed in P-021", {}, {}), ("Ordered boosting", {"boosting_type": "Ordered"}, {}),
            ("Buckets statistic", {"simple_ctr": ["Buckets"]}, {}),
            ("mean statistic", {"simple_ctr": ["BinarizedTargetMeanValue"]}, {}),
            ("the second as group ID", {}, {"group_id": pair}),
            ("the second as timestamp", {}, {"timestamp": pair}),
        ):
            value = loss([pair], labels, changes=changes, **extra)
            note("same second, " + name, value)
            self.assertLess(value, COIN - LEAK)
        with self.assertRaisesRegex(CatBoostError, "unimplemented for task type CPU"):
            loss([pair], labels, changes={"ctr_history_unit": "Group"}, group_id=pair)
        note("same second, whole-group history setting", "refused: GPU only")

    def test_04_one_payment_per_second_meets_the_contract(self):
        pair, labels = np.repeat(np.arange(PAIRS), 2), np.repeat(self.coin, 2)
        self.clean("one payment per second, single category", loss([pair[::2]], labels[::2]))
        # Two categories that say nothing alone. Together they name the second.
        a, b = np.divmod(np.random.default_rng(5).permutation(80 * 80)[:PAIRS], 80)
        both = [np.repeat(a, 2), np.repeat(b, 2)]
        self.clean("one payment per second, category pair", loss([a, b], self.coin))
        self.caught("shared second, category pair", loss(both, labels, trees=60))
        with self.assertRaisesRegex(worker.JobRefused, "one row per second"):
            job, fit, score, _ = world()
            fit["times"][10] = fit["times"][9]
            go(job, fit, score)

    def test_05_order_is_checked(self):
        job, fit, score, _ = world()
        for name, order in (("reversed", slice(None, None, -1)),
                            ("two rows swapped", np.r_[1, 0, 2:len(fit["ids"])])):
            with self.assertRaisesRegex(worker.JobRefused, "time order"):
                go(job, {k: v[order] for k, v in fit.items()}, score)
            note(f"{name} fitting rows", "refused")

    def test_06_scoring_labels_cannot_arrive(self):
        job, fit, score, truth = world()
        first, facts = go(job, fit, score)
        for part, name in ((score | {"labels": truth}, "an array named labels"),
                           (score | {"note": truth}, "any extra array")):
            with self.assertRaisesRegex(worker.JobRefused, "unexpected"):
                go(job, fit, part)
            note(f"scoring part with {name}", "refused")
        with self.assertRaisesRegex(worker.JobRefused, "unexpected"):
            go(job | {"scoring_labels": truth.tolist()}, fit, score)
        # Control: if scoring rows did reach fitting, scores would change and the count would show it.
        leaked = {k: np.concatenate([fit[k], (score | {"labels": truth})[k]]) for k in fit}
        with self.assertRaisesRegex(worker.JobRefused, "last allowed"):
            go(job, leaked, score)
        other = fitted(worker.pool(leaked, leaked["labels"]), 60).predict(
            worker.pool(score), prediction_type="RawFormulaVal")
        note("CONTROL scores moved by leaked labels, largest", float(np.abs(other - first[:, 0]).max()))
        self.assertGreater(np.abs(other - first[:, 0]).max(), .05)
        self.assertEqual([6_000], facts["rows_behind_statistics"])

    def test_07_removed_rows_never_arrive(self):
        job, fit, score, _ = world()
        cut = 4_000
        shorter = job | {"last_fit_time": int(fit["times"][cut - 1])}
        _, facts = go(shorter, {k: v[:cut] for k, v in fit.items()}, score)
        note("rows behind statistics after removing 2,000 of 6,000", facts["rows_behind_statistics"])
        self.assertEqual([cut], facts["rows_behind_statistics"])
        with self.assertRaisesRegex(worker.JobRefused, "last allowed"):
            go(shorter, {k: v[:cut + 1] for k, v in fit.items()}, score)
        note("CONTROL one removed row sent", "refused")
        with tempfile.TemporaryDirectory() as folder:
            wanted = worker.settings(60, 7, False)
            model = fitted(worker.pool(fit, fit["labels"]), 60)
            with self.assertRaisesRegex(worker.JobRefused, "statistics cover"):
                worker.check_model(model, wanted, fit["labels"][:cut], Path(folder))
        note("CONTROL model fitted on removed rows", "caught by its own row count")

    def test_08_an_evaluation_set_can_leak_counts(self):
        """Why no evaluation set is ever passed."""
        _, fit, score, truth = world()  # 6,000 fitting rows and 1,500 others.
        def rows_counted(statistic, method):
            chosen = worker.settings(60, 7, False) | {
                "simple_ctr": [statistic], "combinations_ctr": [statistic], "counter_calc_method": method}
            model = CatBoostClassifier(**chosen, thread_count=4, allow_writing_files=False, verbose=0)
            model.fit(worker.pool(fit, fit["labels"]), eval_set=worker.pool(score, truth), use_best_model=False)
            with tempfile.TemporaryDirectory() as folder:
                return sorted({rows for rows, _ in worker.table_totals(model, Path(folder))})
        ours, skipped = rows_counted(worker.STATISTIC, "SkipTest"), rows_counted("Counter", "SkipTest")
        full = rows_counted("Counter", "Full")
        note("rows counted with an evaluation set, our statistic", ours)
        note("rows counted with an evaluation set, counts with SkipTest", skipped)
        note("CONTROL rows counted with an evaluation set, counts with Full", full)
        self.assertEqual(([6_000], [6_000], [7_500]), (ours, skipped, full))

    def test_09_scores_do_not_depend_on_the_batch(self):
        """Tolerance, fixed beforehand: exactly equal."""
        job, fit, score, _ = world()
        with tempfile.TemporaryDirectory() as folder:
            worker.run(job, fit, score, Path(folder))
            model = CatBoostClassifier().load_model(str(Path(folder) / "model.cbm"))
        raw = lambda part: model.predict(worker.pool(part), prediction_type="RawFormulaVal")
        part = lambda rows: {k: v[rows] for k, v in score.items()}
        everything, target = raw(score), np.arange(200)
        shuffled = np.random.default_rng(1).permutation(len(everything))
        strange = {k: v.copy() for k, v in score.items()}
        strange["categories"][200:] = 900_000
        strange["numbers"][200:] = 1e6
        batches = {
            "200 rows without the rest": raw(part(target)),
            "one row at a time": np.concatenate([raw(part(slice(i, i + 1))) for i in range(200)]),
            "shuffled batch": raw(part(shuffled))[np.argsort(shuffled)][:200],
            "unrelated, extreme rows alongside": raw(strange)[:200],
        }
        for name, values in batches.items():
            gap = float(np.abs(values - everything[:200]).max())
            note(f"largest score change, {name}", gap)
            self.assertEqual(0.0, gap)
        relative = lambda values: values - values.mean()  # A scorer that looks at its batch.
        gap = float(np.abs(relative(raw(strange))[:200] - relative(everything)[:200]).max())
        note("CONTROL batch-dependent scorer", gap)
        self.assertGreater(gap, 0.0)

    def test_10_missing_and_unseen_values(self):
        job, fit, score, _ = world()
        fit["categories"][:600, 0] = 0  # 0 is the code for missing.
        fit["labels"][:600] = self.rng.random(600) < .9
        three = {k: np.repeat(v[:1], 3, axis=0) for k, v in score.items()} | {"ids": np.arange(3)}
        three["categories"][:, 0] = (0, 5_000, 6_000)
        three["numbers"][:] = np.nan
        scores = go(job, fit, three)[0][:, 0]
        note("score: missing, unseen, another unseen", scores.round(3).tolist())
        self.assertTrue(np.isfinite(scores).all())
        self.assertEqual(scores[1], scores[2])
        self.assertGreater(scores[0], scores[1] + .5)  # Missing keeps its own meaning.

    def test_11_a_noise_category_gives_no_skill(self):
        rows, rng = 20_000, np.random.default_rng(8)
        codes, labels = rng.integers(0, 6_000, 2 * rows), rng.integers(0, 2, 2 * rows)
        model = fitted(table([codes[:rows]], labels[:rows]), 100)
        judge = lambda values: float(
            (np.argsort(np.argsort(values, kind="stable"), kind="stable")[labels[rows:] == 1] + 1).mean() / rows)
        skill = judge(model.predict(table([codes[rows:]]), prediction_type="RawFormulaVal"))
        note("share of new rows ranked below a positive (0.5 is no skill)", skill)
        self.assertLess(abs(skill - .5), .015)
        # Control: an average that includes the row's own label looks brilliant while fitting.
        total = np.bincount(codes[:rows], labels[:rows], 6_000) / np.maximum(np.bincount(codes[:rows], minlength=6_000), 1)
        own = {"numbers": total[codes[:rows], None].astype(np.float32), "categories": np.empty((rows, 0), np.int32)}
        value = float(fitted(worker.pool(own, labels[:rows]), 100).get_evals_result()["learn"]["Logloss"][-1])
        ours = float(model.get_evals_result()["learn"]["Logloss"][-1])
        note("fitting loss, CatBoost statistic", ours)
        self.assertGreater(ours, COIN - .02)
        self.caught("fitting loss, average including own label", value)

    def test_12_settings_are_read_back(self):
        job, fit, score, _ = world()
        _, facts = go(job, fit, score)
        for name, value in worker.settings(60, 7, False).items():
            got = facts["parameters"][name]
            self.assertTrue(abs(got - value) < 1e-6 if isinstance(value, float) else got == value, name)
        with tempfile.TemporaryDirectory() as folder:
            model = fitted(worker.pool(fit, fit["labels"]), 60, depth=5)
            with self.assertRaisesRegex(worker.JobRefused, "depth"):
                worker.check_model(model, worker.settings(60, 7, False), fit["labels"], Path(folder))
        note("CONTROL depth 5 instead of 6", "caught")

    def test_13_what_row_sampling_changes(self):
        job, fit, score, _ = world()
        data = worker.pool(fit, fit["labels"])
        for name, sampled in (("no sampling", False), ("90% sampling", True)):
            model = fitted(data, 60, sampled)
            ends = np.cumsum(model.get_tree_leaf_counts())
            weights = np.array([part.sum() for part in np.split(np.array(model.get_leaf_weights()), ends[:-1])])
            note(f"rows behind leaf values per tree, {name}", f"{weights.min():.0f} to {weights.max():.0f} of 6000")
        job |= {"sampled": True}
        one, facts = go(job, fit, score)
        two, _ = go(job | {"seed": 8}, fit, score)
        note("rows behind category statistics, 90% sampling", facts["rows_behind_statistics"])
        self.assertEqual([6_000], facts["rows_behind_statistics"])
        self.assertGreater(np.abs(one - two).max(), 0)
        plain, _ = go(job | {"sampled": False}, fit, score)
        self.assertGreater(np.abs(one - plain).max(), 0)  # Sampling is really on.

    def test_14_repeats_are_identical(self):
        job, fit, score, _ = world()
        for sampled in (False, True):
            job |= {"sampled": sampled, "staged": [20, 40, 60]}
            (one, _), (two, _) = go(job, fit, score), go(job, fit, score)
            self.assertEqual(one.tobytes(), two.tobytes())
            last, _ = go(job | {"staged": []}, fit, score)
            self.assertEqual(one[:, 2].tobytes(), last[:, 0].tobytes())
        note("same job twice, with and without sampling", "identical bytes")
        with tempfile.TemporaryDirectory() as folder:
            before, _ = worker.run(job | {"staged": []}, fit, score, Path(folder))
            again = CatBoostClassifier().load_model(str(Path(folder) / "model.cbm")).predict(
                worker.pool(score), prediction_type="RawFormulaVal")
        self.assertEqual(before[:, 0].tobytes(), np.asarray(again).tobytes())
        note("after saving and loading", "identical bytes")
        chosen = worker.settings(60, 7, False)
        by_threads = [CatBoostClassifier(**chosen, thread_count=n, allow_writing_files=False, verbose=0).fit(
            worker.pool(fit, fit["labels"])).predict(worker.pool(score), prediction_type="RawFormulaVal")
            for n in (1, 4)]
        note("largest score change, 1 thread against 4", float(np.abs(by_threads[0] - by_threads[1]).max()))

    def test_15_project_data_is_locked(self):
        job, fit, score, _ = world()
        with self.assertRaisesRegex(worker.JobRefused, "not approved"):
            go(job | {"kind": "training_only"}, fit, score)
        note("a job marked as project data", "refused")

    def test_16_explanations_add_up(self):
        """Tolerance, fixed beforehand: 0.000001."""
        _, fit, score, _ = world()
        model, data = fitted(worker.pool(fit, fit["labels"]), 60), worker.pool(score)
        parts = model.get_feature_importance(data, type="ShapValues")
        gap = float(np.abs(parts.sum(axis=1) - model.predict(data, prediction_type="RawFormulaVal")).max())
        note("largest gap between a score and the sum of its input contributions", f"{gap:.1e}")
        self.assertEqual((1_500, 7), parts.shape)  # Six inputs and the base value.
        self.assertLess(gap, 1e-6)


if __name__ == "__main__":
    result = unittest.main(exit=False, verbosity=2).result
    print("\nMeasured\n")
    for what, value in SEEN:
        print(f"{what}: {value}")
    sys.exit(not result.wasSuccessful())
