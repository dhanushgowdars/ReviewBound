"""S4: the final-test command, on invented payments only. No real file is opened here.

Rehearsal steps 1, 3 and 4 (docs/phases/s4-final-test-rehearsal.md). Step 2 runs on the laptop (LC-6).
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from core.features import ALLOWED_CURRENT_FIELDS
from experiments import final_test as ft
from experiments import m4b
from experiments.rehearsal import synthetic_rows
from experiments.source import SourceRejected, file_sha256

HEADER = ("TransactionID", "isFraud", "TransactionDT", *ALLOWED_CURRENT_FIELDS)


class StandIn:
    """A fixed scorer with the loader's small interface. Not a model of anything."""

    def __init__(self, name: str, weight: float):
        self.name, self.weight = name, weight
        self.hashes = {"model": f"{name}-model-hash", "codes": f"{name}-codes-hash"}

    def check_amounts(self, amounts):
        for _ in amounts:
            pass

    def score(self, vectors):
        return np.array([float(v.get("TransactionAmt") or 0) * self.weight
                         + float(v.get("card1_prior_count") or v.get("k_count_24h") or 0) for v in vectors])


def write_raw(path: Path, days: int, per_day: int, seed: int = 3) -> list[list[str]]:
    rows = list(synthetic_rows(seed=seed, days=days, per_day=per_day))
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(HEADER)
        writer.writerows(rows)
    return rows


class FinalTestRun(TestCase):
    FIRST, LAST, DAYS = 10, 12, 14

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.raw = self.folder / "invented_payments.csv"
        self.rows = write_raw(self.raw, self.DAYS, 100)
        self.scored_ids = [int(r[0]) for r in self.rows if self.FIRST <= int(r[2]) // 86_400 <= self.LAST]
        self.identity = self.folder / "invented_identity.csv"
        self.identity.write_text("TransactionID,id_01\n" + "".join(f"{i},1\n" for i in self.scored_ids[::3]))
        self.models = {"n3": StandIn("n3", 0.01), "a0": StandIn("a0", 0.002)}
        self.plan = self.make()

    def make(self, **change) -> ft.Plan:
        values = dict(kind="invented", raw=self.raw, identity=self.identity, work=self.folder / "work",
                      public=self.folder / "public", models=lambda: self.models,
                      pinned_models={n: dict(m.hashes) for n, m in self.models.items()},
                      pinned_sources={"raw": file_sha256(self.raw), "identity": file_sha256(self.identity)},
                      payments=len(self.scored_ids), days=self.LAST - self.FIRST + 1,
                      first_day=self.FIRST, last_day=self.LAST)
        values.update(change)
        return ft.Plan(**values)

    def run_all(self, plan=None):
        plan = plan or self.plan
        for stage in (ft.check, ft.extract, ft.score, ft.freeze, ft.open_labels, ft.evaluate, ft.receipt):
            stage(plan)
        return json.loads((plan.public / ft.RESULT).read_text())

    # ---- step 1: the whole command ----

    def test_whole_command_publishes_one_result_and_a_receipt(self):
        result = self.run_all()
        self.assertEqual(self.LAST - self.FIRST + 1, result["days"])
        self.assertEqual(set(ft.MODELS), set(result["found"]))
        self.assertIn(result["passed"], (True, False))
        self.assertEqual(set(result["limits"]), {"precision_lower_at_least_40_percent",
                                                  "false_positives_upper_at_most_6"})
        receipt = json.loads((self.plan.public / ft.RECEIPT).read_text())
        self.assertEqual(file_sha256(self.plan.public / ft.RESULT), receipt["files_sha256"][ft.RESULT])
        self.assertEqual(result["passed"], receipt["passed"])
        groups = result["identity_groups"]
        self.assertEqual(len(self.scored_ids), groups["identity_present"]["payments"]
                         + groups["identity_missing"]["payments"])
        self.assertEqual(len(self.scored_ids[::3]), groups["identity_present"]["payments"])

    def test_every_stage_refuses_once_the_result_exists(self):
        self.run_all()
        for stage in (ft.check, ft.extract, ft.score, ft.freeze, ft.open_labels, ft.evaluate):
            with self.subTest(stage=stage.__name__), self.assertRaisesRegex(ft.Refused, "runs once"):
                stage(self.plan)
        with self.assertRaisesRegex(ft.Refused, "receipt already exists"):
            ft.receipt(self.plan)

    def test_the_three_lists_spend_the_same_reviews_each_day_with_m4b_s_rule(self):
        for stage in (ft.check, ft.extract, ft.score):
            stage(self.plan)
        ids, times, scores, queues = ft._scored(self.plan)
        for name in ft.MODELS:
            self.assertEqual(m4b.queue(times // 86_400, times, ids, scores[name], "0.01"), queues[name])
        frozen = ft.freeze(self.plan)
        days, counts = np.unique(times // 86_400, return_counts=True)
        self.assertEqual({str(d): int(n) // 100 for d, n in zip(days, counts) if n // 100},
                         frozen["reviews_per_day"]["n3"])

    def test_stages_run_in_order_and_never_twice(self):
        with self.assertRaisesRegex(ft.Refused, "run check first"):
            ft.extract(self.plan)
        ft.check(self.plan)
        with self.assertRaisesRegex(ft.Refused, "check already finished"):
            ft.check(self.plan)
        with self.assertRaisesRegex(ft.Refused, "run extract first"):
            ft.score(self.plan)
        ft.extract(self.plan)
        ft.score(self.plan)
        with self.assertRaisesRegex(ft.Refused, "nothing is frozen yet"):
            ft.open_labels(self.plan)
        ft.freeze(self.plan)
        ft.open_labels(self.plan)
        with self.assertRaisesRegex(ft.Refused, "already opened"):
            ft.open_labels(self.plan)

    def test_scores_are_the_same_in_a_second_run(self):
        ft.check(self.plan), ft.extract(self.plan), ft.score(self.plan)
        other = self.make(work=self.folder / "again", public=self.folder / "again-public")
        ft.check(other), ft.extract(other), ft.score(other)
        self.assertEqual((self.plan.work / "score/scores.f8").read_bytes(), (other.work / "score/scores.f8").read_bytes())

    # ---- failed checks stop before data ----

    def test_a_wrong_model_hash_stops_before_any_source_is_opened(self):
        plan = self.make(pinned_models={"n3": {"model": "another"}}, raw=self.folder / "missing.csv")
        with patch("pathlib.Path.open", side_effect=AssertionError("a file was opened")):
            with self.assertRaisesRegex(ft.Refused, "n3 is not the exact model named in D-019"):
                ft.check(plan)
        self.assertFalse((plan.work / "check").exists())

    def test_a_changed_source_file_is_refused_at_the_check(self):
        plan = self.make(pinned_sources={"raw": "0" * 64})
        with self.assertRaisesRegex(ft.Refused, "source file is not the recorded one"):
            ft.check(plan)

    def test_published_counts_must_match_or_nothing_is_saved(self):
        for change, message in (({"payments": len(self.scored_ids) + 1}, "published count"),
                                ({"days": 4}, "expected ones")):
            plan = self.make(work=self.folder / "-".join(change), **change)  # Windows refuses ":" in a name.
            ft.check(plan)
            with self.subTest(change=change), self.assertRaisesRegex(SourceRejected, message):
                ft.extract(plan)
            self.assertFalse((plan.work / "extract").exists())

    def test_code_or_files_changed_after_the_check_or_freeze_are_refused(self):
        ft.check(self.plan), ft.extract(self.plan)
        with patch.object(ft, "_code", return_value={"x": "y"}), \
                self.assertRaisesRegex(ft.Refused, "code or packages changed"):
            ft.score(self.plan)
        ft.score(self.plan), ft.freeze(self.plan)
        scores = self.plan.work / "score/scores.f8"
        data = bytearray(scores.read_bytes())
        data[0] ^= 1
        scores.write_bytes(bytes(data))
        with self.assertRaisesRegex(ft.Refused, "changed"):
            ft.open_labels(self.plan)
        self.assertFalse((self.plan.work / "labels").exists())

    def test_another_model_at_scoring_is_refused(self):
        ft.check(self.plan), ft.extract(self.plan)
        self.models["n3"] = StandIn("swapped", 0.5)
        with self.assertRaisesRegex(ft.Refused, "differs from the one the check saw"):
            ft.score(self.plan)

    def test_amounts_n3_cannot_accept_stop_scoring(self):
        ft.check(self.plan), ft.extract(self.plan)
        from core.model_catalog import ModelRefused

        def refuse(amounts):
            raise ModelRefused("amount_not_accepted", 1)

        with patch.object(self.models["n3"], "check_amounts", side_effect=refuse), \
                self.assertRaises(ModelRefused):
            ft.score(self.plan)
        self.assertFalse((self.plan.work / "score").exists())

    # ---- step 3: invented final days ----

    def test_fake_final_days_keep_day_141_as_history_and_never_keep_day_182(self):
        raw = self.folder / "invented_final_days.csv"
        rows = write_raw(raw, 183, 100, seed=5)
        scored = [int(r[0]) for r in rows if 142 <= int(r[2]) // 86_400 <= 181]
        plan = self.make(raw=raw, identity=None, work=self.folder / "final-work", public=self.folder / "final-public",
                         pinned_sources={"raw": file_sha256(raw)}, payments=len(scored), days=40,
                         first_day=ft.FIRST_DAY, last_day=ft.LAST_DAY)
        ft.check(plan)
        manifest = ft.extract(plan)
        payments = (plan.work / "extract/payments.csv").read_text().splitlines()
        self.assertNotIn("isFraud", payments[0])
        days = {int(line.split(",")[1]) // 86_400 for line in payments[1:]}
        self.assertIn(141, days)                  # History only.
        self.assertFalse({182, 183} & days)       # Never kept.
        self.assertEqual([str(d) for d in range(142, 182)], list(manifest["scored_per_day"]))
        with self.assertRaisesRegex(ft.Refused, "run score first"):
            ft.freeze(plan)
        ft.score(plan)
        with self.assertRaisesRegex(ft.Refused, "nothing is frozen yet"):
            ft.open_labels(plan)
        ft.freeze(plan)
        ft.open_labels(plan)
        labels = (plan.work / "labels/labels.csv").read_text().splitlines()[1:]
        self.assertEqual(scored, [int(line.split(",")[0]) for line in labels])

    def test_the_label_column_never_reaches_the_saved_payments(self):
        ft.check(self.plan)
        ft.extract(self.plan)
        header = (self.plan.work / "extract/payments.csv").read_text().splitlines()[0].split(",")
        self.assertEqual(list(ft.PAYMENT_COLUMNS), header)
        self.assertNotIn("isFraud", header)

    # ---- step 4: published counts, no final row read ----

    def test_the_real_plan_carries_the_published_counts(self):
        self.assertEqual((142, 181, 112_780, 40), (ft.FIRST_DAY, ft.LAST_DAY, ft.PAYMENTS, ft.DAYS))
        self.assertEqual((12_268_800, 15_724_800), (ft.FIRST_DAY * 86_400, (ft.LAST_DAY + 1) * 86_400))
        contract = (ft.ROOT / "docs/EVALUATION_CONTRACT.md").read_text(encoding="utf-8")
        self.assertIn("| Final test | Days 142–181; `12,268,800 <= TransactionDT < 15,724,800` | 112,780 |", contract)
        self.assertEqual(("0.01", 0.40, 6.0, 2_000, 20_261_126),
                         (ft.CAPACITY, ft.PRECISION_FLOOR, ft.FALSE_POSITIVE_CEILING, ft.DRAWS, ft.SEED))

    def test_the_real_plan_is_locked_and_opens_nothing(self):
        with patch.object(ft, "APPROVED_PROTOCOL_SHA256", None), patch.object(ft, "COMPLETED_RESULT_SHA256", None), \
                patch("pathlib.Path.open", side_effect=AssertionError("a file was opened")), \
                patch.object(ft, "file_sha256", side_effect=AssertionError("a file was hashed")):
            for name in ft.STAGES:
                with self.subTest(stage=name), self.assertRaisesRegex(ft.Refused, "locked"):
                    ft.main([name])

    def test_the_final_test_is_closed_and_opens_nothing(self):
        with patch("pathlib.Path.open", side_effect=AssertionError("a file was opened")), \
                patch.object(ft, "file_sha256", side_effect=AssertionError("a file was hashed")):
            for name in ft.STAGES:
                with self.subTest(stage=name), self.assertRaisesRegex(ft.Refused, "closed"):
                    ft.main([name])

    def test_the_closed_test_names_its_committed_result(self):
        self.assertEqual(ft.COMPLETED_RESULT_SHA256, ft.file_sha256(ft.ROOT / "docs/results/final-test" / ft.RESULT))
        result = json.loads((ft.ROOT / "docs/results/final-test" / ft.RESULT).read_text(encoding="utf-8"))
        receipt = json.loads((ft.ROOT / "docs/results/final-test" / ft.RECEIPT).read_text(encoding="utf-8"))
        self.assertEqual((False, False), (result["passed"], receipt["passed"]))
        self.assertEqual({"false_positives_upper_at_most_6": False, "precision_lower_at_least_40_percent": False},
                         result["limits"])
        self.assertEqual(ft.COMPLETED_RESULT_SHA256, receipt["files_sha256"][ft.RESULT])
        self.assertEqual({k: v for k, v in ft.judge(result["daily"]).items()},
                         {k: result[k] for k in ft.judge(result["daily"])})

    def test_the_approval_is_the_owner_s_hash_of_the_committed_protocol(self):
        self.assertEqual("cdf20350b2e6c31fa154ba0c89b37a62f1662a4415c552ec2efe3ad679638e0e", ft.APPROVED_PROTOCOL_SHA256)
        self.assertEqual(ft.APPROVED_PROTOCOL_SHA256, ft.file_sha256(ft.PROTOCOL))

    def test_an_edited_protocol_locks_the_real_plan_again(self):
        with patch.object(ft, "file_sha256", return_value="0" * 64):
            for name in ft.STAGES:
                with self.subTest(stage=name), self.assertRaisesRegex(ft.Refused, "locked|closed"):
                    ft.main([name])

    def test_real_stages_need_the_supervisor_even_once_approved(self):
        with patch.object(ft, "_approved", return_value=None), \
                self.assertRaisesRegex(ft.Refused, "enforces the limits"):
            ft.check(ft.REAL)

    def test_an_invented_plan_may_not_name_the_real_files(self):
        for change in ({"raw": self.folder / "train_transaction.csv"},
                       {"identity": self.folder / "train_identity.csv"}):
            with self.subTest(change=change), self.assertRaisesRegex(ft.Refused, "may not name the real data"):
                ft.check(self.make(**change))

    def test_the_d019_pins_are_the_recorded_hashes(self):
        pins = ft._pinned_models()
        self.assertEqual("fdfd59994809679aba41e87d6b249b9b2aa117027ec7914782957e192ce9ce53", pins["n3"]["model"])
        self.assertEqual("0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234", pins["a0"]["model"])
        self.assertEqual("e093cf2bd4ca0fdbac256d83928f58660438836e9ad94b9e81f7a3dbbbb92cce", pins["a0"]["preprocessor"])
        self.assertEqual("d4d10855b756e84e4d16114fc77fb3c41cdd8bc11b07072f876eda99ffed53a2", pins["n3"]["codes"])


class Interruption(TestCase):
    """A stopped stage leaves nothing half-written, may be tried once more, then stops."""

    def setUp(self):
        run = FinalTestRun("test_whole_command_publishes_one_result_and_a_receipt")
        run.setUp()
        self.addCleanup(run.doCleanups)
        self.plan = run.plan

    def test_interrupted_stage_is_cleared_retried_once_then_refused(self):
        def interrupted(plan, name, seconds, memory, note):
            (plan.work / ".m4b-half").mkdir()
            (plan.work / ".m4b-half/partial.csv").write_text("half")
            raise KeyboardInterrupt

        with self.assertRaises(KeyboardInterrupt):
            ft.run_stage(self.plan, "check", interrupted)
        self.assertEqual([], list(self.plan.work.glob(".m4b-*")))
        self.assertFalse((self.plan.work / "check").exists())
        history = json.loads((self.plan.work / "time.json").read_text())
        self.assertEqual([{"stage": "check", "finished": False}],
                         [{k: e[k] for k in ("stage", "finished")} for e in history])
        ft.run_stage(self.plan, "check", lambda plan, name, *rest: ft.STAGES[name](plan))
        self.assertTrue((self.plan.work / "check").is_dir())
        with self.assertRaisesRegex(ft.Refused, "already exists"):
            ft.run_stage(self.plan, "check", interrupted)
        for _ in range(2):
            with self.assertRaises(KeyboardInterrupt):
                ft.run_stage(self.plan, "extract", interrupted)
        with self.assertRaisesRegex(ft.Refused, "tried 2 times"):
            ft.run_stage(self.plan, "extract", lambda plan, name, *rest: ft.STAGES[name](plan))

    def test_the_time_budget_is_shared_by_all_stages(self):
        with self.assertRaisesRegex(ft.Refused, "total time is used up"):
            ft.run_stage(self.plan, "check", lambda *a: None, total=0)


class Judge(TestCase):
    """D-008 from day totals. The bounds come from 2,000 day draws with seed 20261126."""

    @staticmethod
    def days(tp, reviews=28, frauds=60, total=2_768, count=40):
        """Every model sees the same payments, frauds and reviews each day; only what it finds differs."""
        return [{"day": 142 + d, "tp": tp, "fp": reviews - tp, "fn": frauds - tp, "tn": total - reviews - frauds + tp}
                for d in range(count)]

    def daily(self, n3, count=40):
        other = self.days(10, count=count)
        return {"n3": n3, "a0": other, "amount_rule": other}

    def test_within_both_limits_passes_and_names_the_outcome(self):
        result = ft.judge(self.daily(self.days(20)))
        self.assertEqual({"precision_lower_at_least_40_percent": True, "false_positives_upper_at_most_6": True},
                         result["limits"])
        self.assertTrue(result["passed"])
        self.assertIn("at least as many frauds as A0", result["outcome"])

    def test_too_many_false_positives_fails_and_is_published_as_failure(self):
        result = ft.judge(self.daily(self.days(10)))  # 18 false positives a day in 2,768: 6.5 per 1,000.
        self.assertFalse(result["limits"]["false_positives_upper_at_most_6"])
        self.assertFalse(result["passed"])
        self.assertIn("N3 failed", result["outcome"])

    def test_precision_below_forty_percent_fails(self):
        other = self.days(5, total=20_000)
        result = ft.judge({"n3": self.days(10, total=20_000), "a0": other, "amount_rule": other})  # 36%, few false positives.
        self.assertTrue(result["limits"]["false_positives_upper_at_most_6"])
        self.assertFalse(result["limits"]["precision_lower_at_least_40_percent"])
        self.assertFalse(result["passed"])

    def test_passing_but_finding_fewer_frauds_keeps_a0(self):
        strong = self.days(25)
        result = ft.judge({"n3": self.days(20), "a0": strong, "amount_rule": strong})
        self.assertTrue(result["passed"])
        self.assertIn("A0 stays", result["outcome"])

    def test_an_undefined_draw_passes_no_limit(self):
        empty = self.days(0, reviews=0)
        result = ft.judge({"n3": empty, "a0": empty, "amount_rule": empty})
        self.assertFalse(result["passed"])

    def test_the_day_draws_are_m4b_s(self):
        result = ft.judge(self.daily(self.days(20, count=39), count=39))  # M4B had 39 days.
        self.assertEqual(m4b.BOOTSTRAP_SHA256, result["sample_indices_sha256"])

    def test_exactly_n3_a0_and_the_amount_rule(self):
        with self.assertRaisesRegex(ft.Refused, "exactly N3, A0 and the amount rule"):
            ft.judge({"n3": self.days(20), "a0": self.days(20)})


class ReplayM4B(TestCase):
    """Rehearsal step 2's counting, on invented scores. The real run is LC-6 on the laptop."""

    def test_day_totals_equal_m4b_s_own_counting(self):
        rng = np.random.default_rng(1)
        times = np.sort(rng.integers(102 * 86_400, 141 * 86_400, 6_000))
        ids = np.arange(1, 6_001)
        labels = rng.random(6_000) < 0.04
        scores = {"n3": rng.random(6_000), "a0": rng.random(6_000)}
        daily = ft.replay_m4b_daily(labels, ids, times, scores)
        days = times // 86_400
        for name in ("n3", "a0"):
            chosen = np.isin(ids, m4b.queue(days, times, ids, scores[name], "0.01"))
            self.assertEqual(m4b.daily_counts(days, labels, chosen), daily[name])

    def test_it_stops_at_day_140(self):
        times = np.array([140 * 86_400, 141 * 86_400])
        with self.assertRaisesRegex(ft.Refused, "stops at day 140"):
            ft.replay_m4b_daily(np.array([False, True]), np.array([1, 2]), times,
                                {"n3": np.array([.1, .2]), "a0": np.array([.2, .1])})
