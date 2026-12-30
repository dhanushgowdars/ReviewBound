"""M4B on invented payments: what it may read, in which order, and when it must refuse."""

from contextlib import redirect_stdout
from dataclasses import replace
import hashlib
import io
import json
import os
from pathlib import Path
import random
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from experiments import m3b, m4b, supervisor
from experiments.features import FAMILIES
from experiments.plan import Training
from experiments.source import SourceRejected, extract_training_source
from pipeline.evaluate_stability import _digest_ids, _digest_scores
from tests.experiment_fixtures import DAY, contract_for, payment, raw_source
from tests.platform_skips import windows_only
from tests.private_artifacts import requires_private

TRAIN_DAYS, FIRST, LAST, PER_DAY = range(1, 7), 8, 11, 220
FINAL = b"FINAL-PERIOD ROW AND LABEL," * 4_000  # Unreadable on purpose.


def invented(seed=3):
    """Six training days, one part-day of history, four scored days."""
    rng, rows, labels = random.Random(seed), [], []
    for day in (*TRAIN_DAYS, 7, *range(FIRST, LAST + 1)):
        for when in sorted(rng.sample(range(DAY), 40 if day == 7 else PER_DAY)):
            card = str(rng.randrange(1_000, 1_030))
            rows.append(payment(9_000 + len(rows), day * DAY + when, str(rng.randrange(5, 400)), card1=card,
                                ProductCD=rng.choice("WWC"), addr1=rng.choice(("300", "310", ""))))
            labels.append(int(rng.random() < (.5 if int(card) % 5 == 0 else .03)))
    return rows, labels


def simple_scores(released):
    return np.array([float(row["TransactionAmt"] or 0) / 1_000 for row in released])


class M4BTests(TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.rows, self.labels = invented()
        self.plan = self.make(self.rows, self.labels)

    def make(self, rows, labels, name="a"):
        train = len(TRAIN_DAYS) * PER_DAY
        home = self.folder / name
        home.mkdir()
        self.end = raw_source(home / "raw.csv", rows, labels, tail=FINAL)
        contract = contract_for(rows[:train], [int(v == 1) for v in labels[:train]])
        clean = home / "training.csv"  # The training-only file is made from valid labels.
        raw_source(clean, rows[:train], [int(v == 1) for v in labels[:train]])
        extract_training_source(clean, home / "training", contract)
        scored = rows[train + 40:]
        days = np.array([int(r["TransactionDT"]) // DAY for r in scored])
        times, ids = (np.array([int(r[k]) for r in scored]) for k in ("TransactionDT", "TransactionID"))
        fraud = np.array([v == 1 for v in labels[train + 40:]])

        def recorded():
            daily, queues = {}, {}
            for model, scores in (("a0", simple_scores(scored)), ("simpler", -simple_scores(scored))):
                lists = {c: m4b.queue(days, times, ids, scores, c) for c in m4b.CAPACITIES}
                daily[model] = {c: m4b.daily_counts(days, fraud, np.isin(ids, v)) for c, v in lists.items()}
                queues[model] = {c: _digest_ids(v) for c, v in lists.items()}
            from sklearn.metrics import average_precision_score
            return m4b.Recorded(daily, float(average_precision_score(fraud, simple_scores(scored))),
                                _digest_scores(ids.tolist(), simple_scores(scored)), queues["a0"], None, None)

        return m4b.Plan(
            kind="synthetic", training=contract, training_directory=home / "training", raw=home / "raw.csv",
            identity=None, work=home / "work", public=home, history_rows=40, scored_rows=len(scored),
            first_time=int(rows[train]["TransactionDT"]), first_day=FIRST, last_day=LAST, second_half=10,
            positives=int(fraud.sum()), recorded=recorded, a0=simple_scores, simpler=frozenset({"simpler"}),
            setup=replace(m3b.N3, training=Training("tiny", trees=12, leaf_rows=20)))

    def up_to_freeze(self, plan):
        m4b.extract_payments(plan)
        for run in (1, 2):
            m4b.fit(plan, run)
            m4b.score(plan, "n3", run)
        m4b.score(plan, "a0", 1)
        return m4b.freeze(plan)

    # ---- the lock and the approved settings

    def test_real_data_is_locked_until_this_exact_protocol_is_approved(self):
        opened = []
        with patch.object(Path, "open", lambda path, *a, **k: opened.append(path)), \
                patch.object(m4b, "COMPLETED_RESULT_SHA256", None), \
                patch.object(m4b, "APPROVED_PROTOCOL_SHA256", None):
            for stage in (m4b.extract_payments, m4b.freeze, m4b.open_labels, m4b.evaluate,
                          lambda p: m4b.fit(p, 1), lambda p: m4b.score(p, "n3", 1)):
                with self.assertRaisesRegex(m4b.Refused, "locked"):
                    stage(m4b.REAL)
        self.assertEqual([], opened)
        with patch.object(m4b, "COMPLETED_RESULT_SHA256", None), \
                patch.object(m4b, "APPROVED_PROTOCOL_SHA256", "0" * 64), \
                self.assertRaisesRegex(m4b.Refused, "locked"):
            m4b.extract_payments(m4b.REAL)

    def test_the_finished_study_cannot_run_again_even_without_its_private_files(self):
        """Uses an invented plan marked real, with approval in place and no output yet."""
        real = replace(self.plan, kind="real", work=self.folder / "gone", public=self.folder / "public")
        words = [["extract-payments"], ["fit", "1"], ["fit", "2"], ["score", "n3", "1"], ["score", "n3", "2"],
                 ["score", "a0", "1"], ["freeze"], ["open-labels"], ["evaluate"]]
        started, opened = [], []
        with patch.object(m4b, "REAL", real), patch.object(m4b, "_supervised", False), \
                patch.object(m4b.supervisor, "supervise", lambda *a, **k: started.append(a)), \
                patch.object(m4b.supervisor, "wait_for_signal", lambda: None), \
                patch.object(Path, "open", lambda path, *a, **k: opened.append(path)):
            for command in words:
                for worker in ([], ["worker"]):
                    with self.subTest(command=command, worker=bool(worker)), \
                            self.assertRaisesRegex(m4b.Refused, "closed"):
                        m4b.main([*worker, *command])
        self.assertEqual(([], []), (started, opened))
        self.assertFalse(real.work.exists() or real.public.exists())

    def test_the_closed_study_names_its_committed_result(self):
        self.assertEqual(m4b.COMPLETED_RESULT_SHA256, m4b.file_sha256(m4b.REAL.public / "m4b_result.json"))

    def test_the_plan_is_n3_with_the_released_settings_and_frozen_counts(self):
        setup, plan = m4b.REAL.setup, m4b.REAL
        self.assertEqual("56489a0878386536", setup.sha256()[:16])
        self.assertEqual((("card1",), tuple(FAMILIES), "native", 20261126),
                         (setup.without_inputs, setup.families, setup.encoding, setup.seed))
        t = setup.training
        self.assertEqual((626, 31, 8, .07, 100, 1.0, 1.0, 0.0), (
            t.trees, t.leaves, t.depth, t.rate, t.leaf_rows, t.feature_share, t.row_share, t.l2))
        self.assertEqual((472_006, 12_182_400), (plan.rows, plan.end))
        self.assertLess(plan.end, 12_192_900)  # First final-period payment.

    # ---- data isolation

    def test_no_byte_after_the_last_scored_day_is_requested(self):
        asked, real_open = [], Path.open

        def watched(path, *args, **kwargs):
            handle = real_open(path, *args, **kwargs)
            if path != self.plan.raw:
                return handle
            read = handle.read

            class Watch:
                def __enter__(self): return self
                def __exit__(self, *a): handle.close()
                def read(self, size):
                    asked.append(handle.tell() + size)
                    return read(size)
            return Watch()

        with patch.object(Path, "open", watched):
            manifest = m4b.extract_payments(self.plan)
            self.assertLessEqual(max(asked), self.end)
        self.assertEqual(self.end, manifest["raw_bytes_read"])
        self.assertGreater(manifest["raw_bytes_total"], self.end)

    def test_labels_cannot_reach_the_payments_file(self):
        first = m4b.extract_payments(self.plan)["payments_sha256"]
        unreadable = [v if i < len(TRAIN_DAYS) * PER_DAY else "secret" for i, v in enumerate(self.labels)]
        other = self.make(self.rows, unreadable, "b")
        self.assertEqual(first, m4b.extract_payments(other)["payments_sha256"])
        self.assertNotIn(b"secret", (other.work / "payments/payments.csv").read_bytes())

    def test_rows_outside_their_period_are_rejected_and_nothing_is_kept(self):
        train = len(TRAIN_DAYS) * PER_DAY
        final = {"TransactionDT": str((LAST + 1) * DAY)}
        cases = {"final row in the last place": (-1, final),
                 "history row moved into a scored day": (train + 39, {"TransactionDT": str(FIRST * DAY)}),
                 "scored row in the part-day": (train + 40, {"TransactionDT": str(FIRST * DAY - 1)}),
                 "changed training row": (5, {"TransactionAmt": "77777"}),
                 "repeated ID": (-1, {"TransactionID": self.rows[0]["TransactionID"]})}
        for name, (place, change) in cases.items():
            with self.subTest(name):
                rows = list(self.rows)
                rows[place] = {**rows[place], **change}
                raw_source(self.plan.raw, rows, self.labels, tail=FINAL)
                with self.assertRaises(SourceRejected):
                    m4b.extract_payments(self.plan)
                self.assertFalse((self.plan.work / "payments").exists())

    def test_a_later_payment_cannot_change_an_earlier_score(self):
        rows = list(self.rows)
        rows[-1] = {**rows[-1], "TransactionAmt": "399", "card1": "1005", "ProductCD": "C"}
        other = self.make(rows, self.labels, "b")
        scores = []
        for plan in (self.plan, other):
            m4b.extract_payments(plan)
            m4b.fit(plan, 1)
            m4b.score(plan, "n3", 1)
            scores.append(m4b._numbers(plan, "n3-1"))
        self.assertEqual(scores[0][:-1].tobytes(), scores[1][:-1].tobytes())

    # ---- order of work

    def test_whole_run_and_every_refusal_on_the_way(self):
        plan = self.plan
        with self.assertRaisesRegex(m4b.Refused, "unfinished"):
            m4b.freeze(plan)
        with self.assertRaisesRegex(m4b.Refused, "nothing is frozen"):
            m4b.open_labels(plan)
        frozen = self.up_to_freeze(plan)
        self.assertEqual({True}, set(frozen["checks"].values()), frozen["checks"])
        self.assertEqual(38, len(frozen["n3"]["inputs"]))
        self.assertNotIn("card1", frozen["n3"]["inputs"])
        self.assertIn("card1_prior_count", frozen["n3"]["inputs"])
        self.assertFalse((plan.work / "labels").exists())
        with self.assertRaisesRegex(m4b.Refused, "open-labels first"):
            m4b.evaluate(plan)
        for repeat in (m4b.extract_payments, m4b.freeze, lambda p: m4b.fit(p, 1)):
            with self.assertRaisesRegex(m4b.Refused, "already exists"):
                repeat(plan)
        m4b.open_labels(plan)
        with self.assertRaisesRegex(m4b.Refused, "already opened"):
            m4b.open_labels(plan)
        result = m4b.evaluate(plan)
        self.assertEqual("N3 may go to the owner" if result["primary"]["passed"] else "A0 stays", result["decision"])
        groups = result["groups"]
        self.assertEqual(plan.positives, groups["first_observed_positive"]["frauds"]
                         + groups["card_with_earlier_fraud_0_days"]["frauds"])
        public = json.dumps(result) + (plan.public / "m4b_frozen.json").read_text()
        self.assertFalse([r["TransactionID"] for r in self.rows if f'"{r["TransactionID"]}"' in public])
        with self.assertRaisesRegex(m4b.Refused, "already exists"):
            m4b.evaluate(plan)

    def test_labels_outside_the_scored_days_are_never_looked_at(self):
        labels = list(self.labels)
        train = len(TRAIN_DAYS) * PER_DAY
        for i in (0, train - 1, train, train + 39):
            labels[i] = "unread"
        # The training-only file is built from 0 and 1, so make those labels 0 there too.
        plan = self.make(self.rows, labels, "b")
        self.up_to_freeze(plan)
        self.assertEqual(plan.scored_rows, m4b.open_labels(plan)["rows"])

    def test_a_failed_check_keeps_labels_closed(self):
        broken = replace(self.plan, a0=lambda rows: simple_scores(rows) + 1e-15)
        frozen = self.up_to_freeze(broken)
        self.assertFalse(frozen["checks"]["P4_released_model_reproduced"])
        with self.assertRaisesRegex(m4b.Refused, "labels stay closed"):
            m4b.open_labels(broken)
        self.assertFalse((broken.work / "labels").exists())

    def test_changed_scores_or_code_after_freezing_stop_the_run(self):
        self.up_to_freeze(self.plan)
        with patch.object(m4b, "_identity", lambda plan: {}), self.assertRaisesRegex(m4b.Refused, "changed after"):
            m4b.open_labels(self.plan)
        path = self.plan.work / "score-n3-1/scores.f8"
        path.write_bytes(path.read_bytes()[::-1])
        with self.assertRaisesRegex(m4b.Refused, "changed"):
            m4b.open_labels(self.plan)

    def test_any_changed_private_file_stops_label_opening(self):
        """Also when the stage's own record is rewritten to match the changed file."""
        self.up_to_freeze(self.plan)
        for stage, files in m4b.STAGES.items():
            record = self.plan.work / stage / ("manifest.json" if stage == "payments" else "meta.json")
            for file in sorted(files):
                path = self.plan.work / stage / file
                kept, kept_record = path.read_bytes(), record.read_bytes()
                changed = kept[:-1] + bytes([kept[-1] ^ 1])
                for hidden in ((False, True) if path != record else (False,)):
                    with self.subTest(stage=stage, file=file, hidden=hidden):
                        path.write_bytes(changed if path != record else kept + b" ")
                        if hidden:
                            old, new = (hashlib.sha256(v).hexdigest().encode() for v in (kept, changed))
                            record.write_bytes(kept_record.replace(old, new))
                        with self.assertRaises((m4b.Refused, SourceRejected, ValueError, KeyError)):
                            m4b.open_labels(self.plan)
                        self.assertFalse((self.plan.work / "labels").exists())
                        path.write_bytes(kept)
                        record.write_bytes(kept_record)
        extra = self.plan.work / "fit-1" / "extra.txt"
        extra.write_text("x")
        with self.assertRaisesRegex(m4b.Refused, "unexpected files"):
            m4b.open_labels(self.plan)
        extra.unlink()
        self.assertEqual(self.plan.scored_rows, m4b.open_labels(self.plan)["rows"])

    def test_tampering_before_the_freeze_is_refused(self):
        m4b.extract_payments(self.plan)
        for run in (1, 2):
            m4b.fit(self.plan, run)
            m4b.score(self.plan, "n3", run)
        m4b.score(self.plan, "a0", 1)
        model = self.plan.work / "fit-2" / "model.txt"
        kept = model.read_bytes()
        model.write_bytes(kept + b"\n")
        with self.assertRaisesRegex(m4b.Refused, "changed after it was saved"):
            m4b.freeze(self.plan)
        model.write_bytes(kept)
        meta = self.plan.work / "score-n3-2" / "meta.json"
        saved = json.loads(meta.read_text())
        meta.write_text(json.dumps({**saved, "fit_files_sha256": {"model.txt": "0" * 64}}))
        with self.assertRaisesRegex(m4b.Refused, "does not belong to fit-2"):
            m4b.freeze(self.plan)
        # The saved reasons are added up again. What the record claims about them is not trusted.
        path = meta.with_name("reasons.f8")
        values = np.frombuffer(path.read_bytes(), "<f8").copy()
        values[0] += 1e-6
        path.write_bytes(values.tobytes())
        saved["files_sha256"]["reasons.f8"] = hashlib.sha256(values.tobytes()).hexdigest()
        meta.write_text(json.dumps(saved))
        frozen = m4b.freeze(self.plan)
        self.assertFalse(frozen["checks"]["P6_reasons_add_up"] or frozen["checks"]["P3_scores_identical"])
        with self.assertRaisesRegex(m4b.Refused, "labels stay closed"):
            m4b.open_labels(self.plan)

    def test_changed_evidence_after_labels_gives_no_result(self):
        self.up_to_freeze(self.plan)
        m4b.open_labels(self.plan)
        labels, manifest = (self.plan.work / "labels" / n for n in ("labels.csv", "manifest.json"))
        public = self.plan.public / "m4b_frozen.json"
        kept = {path: path.read_bytes() for path in (labels, manifest, public)}

        def refused(reason):
            with self.assertRaisesRegex((m4b.Refused, SourceRejected), reason):
                m4b.evaluate(self.plan)
            self.assertFalse((self.plan.public / "m4b_result.json").exists())
            for path, data in kept.items():
                path.write_bytes(data)

        labels.write_bytes(kept[labels] + b"\n")
        refused("labels file changed")
        # Swap one fraud and one other payment, and make the manifest agree.
        lines = kept[labels].decode().splitlines()
        a, b = (next(i for i, line in enumerate(lines) if line.endswith(end)) for end in (",1", ",0"))
        lines[a], lines[b] = lines[a][:-1] + "0", lines[b][:-1] + "1"
        swapped = ("\n".join(lines) + "\n").encode()
        labels.write_bytes(swapped)
        manifest.write_text(json.dumps({**json.loads(kept[manifest]),
                                        "labels_sha256": hashlib.sha256(swapped).hexdigest()}))
        refused("not reproduced")
        frozen = json.loads(kept[public])
        public.write_text(json.dumps({**frozen, "seconds": {}}))
        refused("another frozen record")
        public.write_text(json.dumps({**frozen, "checks": {"P1_same_code_and_packages": True}}))
        refused("labels stay closed")
        with patch.object(m4b, "_identity", lambda plan: {}):
            refused("rules or protocol changed")
        m4b.evaluate(self.plan)

    def test_labels_are_not_taken_from_a_raw_file_that_changed(self):
        self.up_to_freeze(self.plan)
        rows = list(self.rows)
        rows[-1] = {**rows[-1], "TransactionAmt": "12345"}
        raw_source(self.plan.raw, rows, self.labels, tail=FINAL)
        with self.assertRaisesRegex(SourceRejected, "no longer holds"):
            m4b.open_labels(self.plan)
        self.assertFalse((self.plan.work / "labels").exists())

    # ---- boundary and approved settings

    def test_later_rows_are_not_requested_until_the_training_rows_match(self):
        rows = list(self.rows)
        rows[5] = {**rows[5], "TransactionAmt": "77777"}
        raw_source(self.plan.raw, rows, self.labels, tail=FINAL)
        real, asked = m4b.source.training_lines, []

        def watched(path, count, audit=None):
            asked.append(count)
            return real(path, count, audit)

        with patch.object(m4b.source, "training_lines", watched), \
                self.assertRaisesRegex(SourceRejected, "training rows differ"):
            m4b.extract_payments(self.plan)
        self.assertEqual([self.plan.training.rows], asked)

    def test_a_scored_row_on_the_wrong_scored_day_is_rejected(self):
        rows = list(self.rows)
        first = len(TRAIN_DAYS) * PER_DAY + 40
        rows[first + PER_DAY - 1] = {**rows[first + PER_DAY - 1], "TransactionDT": str((FIRST + 1) * DAY)}
        raw_source(self.plan.raw, rows, self.labels, tail=FINAL)
        with self.assertRaisesRegex(SourceRejected, "outside its period"):
            m4b.extract_payments(self.plan)

    def test_the_frozen_manifests_must_add_up(self):
        split = {"source_sha256": m4b.REAL.training.recorded_source_sha256,
                 "counts": {"train": 354_324, "validation": 118_108},
                 "boundaries": {"train_end_inclusive": 8_745_772},
                 "period_ranges": {"train": {"max": 8_745_772}, "final_test": {"min": 12_192_900},
                                   "validation": {"min": 8_745_798, "max": 12_192_842}}}
        cohort = {"source_sha256": split["source_sha256"], "periods": {"validation": {
            "excluded_by_boundary_day": {"101": 1_892, "141": 426}, "reconciliation": {"eligible_count": 115_790},
            "eligibility": {"transaction_dt_start_inclusive": 8_812_800, "transaction_dt_end_exclusive": 12_182_400}}}}
        m4b.reconcile(split, cohort, m4b.REAL)
        self.assertEqual(354_324 + 118_108 - 426, m4b.REAL.rows)
        for change in ({"scored_rows": 115_791}, {"history_rows": 1_891}, {"first_time": 8_745_799}, {"last_day": 141}):
            with self.subTest(change), self.assertRaisesRegex(SourceRejected, "do not justify"):
                m4b.reconcile(split, cohort, replace(m4b.REAL, **change))
        with self.assertRaisesRegex(SourceRejected, "do not justify"):
            m4b.reconcile({**split, "source_sha256": "0" * 64}, cohort, m4b.REAL)
        self.assertIs(m4b.real_boundary, m4b.REAL.boundary)
        self.assertIsNone(m4b.REAL.identity)

    def test_only_the_approved_plan_setup_and_packages_reach_real_data(self):
        clean = type("Done", (), {"returncode": 0, "stdout": b""})
        approve = patch.object(m4b, "APPROVED_PROTOCOL_SHA256", m4b.file_sha256(m4b.PROTOCOL))
        with approve, patch.object(m4b, "COMPLETED_RESULT_SHA256", None), patch.object(m4b.subprocess, "run", lambda *a, **k: clean), \
                patch.object(m4b, "_software", lambda: m4b.SOFTWARE):
            with self.assertRaisesRegex(m4b.Refused, "enforces the limits"):
                m4b._allow(m4b.REAL)
            with self.assertRaisesRegex(m4b.Refused, "only the approved plan"):
                m4b._allow(replace(m4b.REAL, simpler=frozenset({"one"})))
            with patch.object(m4b, "_software", lambda: {**m4b.SOFTWARE, "numpy": "2.5.4"}), \
                    self.assertRaisesRegex(m4b.Refused, "package version"):
                m4b._allow(m4b.REAL)
            clean.stdout = b" M experiments/m4b.py"
            with self.assertRaisesRegex(m4b.Refused, "commit the code"):
                m4b._allow(m4b.REAL)
        with self.assertRaisesRegex(m4b.Refused, "may not name the real data"):
            m4b._allow(replace(self.plan, raw=m4b.REAL.raw))

    def test_other_inputs_are_refused(self):
        names = sorted(m4b.INPUTS)
        coded = [names.index(name) for name in m4b.CATEGORIES]
        m4b._check_inputs(names, coded)
        for wrong in (names[1:], [*names, "card1"], ["card1", *names[1:]]):
            with self.subTest(len(wrong)), self.assertRaisesRegex(m4b.Refused, "approved 38"):
                m4b._check_inputs(wrong, coded)
        with self.assertRaisesRegex(m4b.Refused, "approved 38"):
            m4b._check_inputs(names, coded[1:])

    # ---- limits

    def test_interrupted_work_is_removed_counted_and_repeated_once(self):
        m4b.extract_payments(self.plan)

        def killed(arguments, **limits):
            (self.plan.work / ".m4b-half").mkdir()
            (self.plan.work / ".m4b-half" / "model.txt").write_text("half")
            limits["tick"](7.0)
            raise supervisor.Stopped("stopped at its limit")

        with patch.object(supervisor, "supervise", killed):
            for _ in range(2):
                with self.assertRaises(supervisor.Stopped):
                    m4b.supervised(self.plan, ["fit", "1"], [])
                self.assertEqual([], [p.name for p in self.plan.work.glob(".m4b-*")])
                self.assertFalse((self.plan.work / "fit-1").exists())
            with self.assertRaisesRegex(m4b.Refused, "tried twice"):
                m4b.supervised(self.plan, ["fit", "1"], [])
        with self.assertRaisesRegex(m4b.Refused, "already exists"):
            m4b.supervised(self.plan, ["extract-payments"], [])

    def test_a_fit_gets_five_minutes_and_everything_shares_thirty(self):
        given = []

        def ran(arguments, **limits):
            given.append((round(limits["seconds"]), limits["memory_bytes"]))

        history = self.plan.work / "time.json"
        with patch.object(supervisor, "supervise", ran):
            m4b.supervised(self.plan, ["fit", "1"], [])
            m4b.supervised(self.plan, ["freeze"], [])
            history.write_text(json.dumps([{"stage": "x", "seconds": 1_700, "finished": True}]))
            m4b.supervised(self.plan, ["fit", "2"], [])
            history.write_text(json.dumps([{"stage": "x", "seconds": 1_800, "finished": True}]))
            with self.assertRaisesRegex(m4b.Refused, "total time"):
                m4b.supervised(self.plan, ["fit", "2"], [])
        self.assertEqual([(300, 6 * 10**9), (1_800, 6 * 10**9), (100, 6 * 10**9)], given)

    # ---- identity file

    def test_identity_rows_after_the_last_scored_payment_are_not_requested(self):
        path = self.folder / "identity.csv"
        body = "TransactionID,x,y\n" + "".join(f"{i},,\n" for i in (1, 5, 10, 12, 14))
        path.write_text(body + "99,LATER,LATER\n" * 50, newline="\n")
        plan = replace(self.plan, identity=path)
        self.assertEqual({10, 12, 14}, m4b._identity_members(plan, np.array([10, 11, 12, 14, 15]), 3))
        with self.assertRaisesRegex(SourceRejected, "order"):
            m4b._identity_members(plan, np.array([10, 11, 12, 14, 15]), 4)
        for name, text in {"repeated": "10,,\n10,,\n12,,\n", "backwards": "12,,\n10,,\n14,,\n",
                           "malformed": "10\n12,,\n14,,\n", "ended": "10,,\n"}.items():
            path.write_text("TransactionID,x,y\n" + text, newline="\n")
            with self.subTest(name), self.assertRaises(SourceRejected):
                m4b._identity_members(plan, np.array([10, 11, 12, 14, 15]), 3)

    # ---- rules, at their edges

    def rules(self, n3, a0=(5, 5, 5, 5), simpler=(1, 1, 1, 1), reviews=10, volume=2_000, ap=(.3, .3)):
        days = lambda found: [{"day": d, "tp": f, "fp": reviews - f, "fn": 50 - f,
                               "tn": volume - 50 - reviews + f} for d, f in enumerate(found, 8)]
        return m4b.result_rules(days(n3), {"a0": days(a0), "simpler": days(simpler)}, *ap, 10,
                                frozenset({"simpler"}))["rules"]

    def test_each_rule_decides_alone(self):
        self.assertEqual({True}, set(self.rules((7, 7, 7, 7)).values()))
        failed = lambda **k: [name[:2] for name, ok in self.rules(**k).items() if not ok]
        self.assertEqual(["R1"], failed(n3=(5, 5, 5, 5)))                          # A tie is not a gain.
        self.assertEqual(["R2"], failed(n3=(3, 3, 3, 3), a0=(2, 2, 2, 2)))         # 30% precision.
        self.assertEqual([], failed(n3=(4, 4, 4, 4), a0=(2, 2, 2, 2)))             # Exactly 40% passes.
        self.assertEqual(["R3"], failed(n3=(7, 7, 7, 7), volume=499))              # 6.01 per 1,000.
        self.assertEqual([], failed(n3=(7, 7, 7, 7), volume=500))                  # Exactly 6 passes.
        self.assertEqual(["R4"], failed(n3=(7, 7, 7, 7), simpler=(7, 7, 7, 7)))
        self.assertIn("R5", failed(n3=(4, 5, 9, 9)))
        self.assertEqual([], failed(n3=(7, 7, 7, 7), ap=(.29, .3)))                # Exactly 0.01 lower.
        self.assertEqual(["R6"], failed(n3=(7, 7, 7, 7), ap=(.2899, .3)))

    def test_missing_unequal_or_invalid_evidence_gives_no_verdict(self):
        def days(found=2, **change):
            listed = [{"day": d, "tp": found, "fp": 10 - found, "fn": 50 - found, "tn": 940 + found} for d in range(8, 12)]
            listed[1].update(change)
            return listed

        good = {"a0": days(), **{name: days(1) for name in m4b.SIMPLER}}
        judge = lambda n3=days(6), record=good, ap=.3, names=m4b.SIMPLER: m4b.result_rules(
            n3, record, ap, .3, 10, names)
        self.assertEqual(7, len(m4b.SIMPLER))
        self.assertIs(m4b.SIMPLER, m4b.REAL.simpler)
        self.assertTrue(judge()["passed"])
        cases = {f"without {name}": {"record": {k: v for k, v in good.items() if k != name}} for name in good}
        cases |= {
            "renamed": {"record": {**{k: v for k, v in good.items() if k != "logistic_C=1"}, "other": days(1)}},
            "extra": {"record": {**good, "other": days(1)}}, "none expected": {"names": frozenset()},
            "other day": {"n3": days(6, day=20)}, "repeated day": {"n3": days(6, day=8)},
            "missing day": {"n3": days(6)[1:]}, "backwards": {"n3": days(6)[::-1]},
            "more payments": {"n3": days(6, tn=999)}, "more reviews": {"n3": days(6, fp=5, tn=945)},
            "more frauds": {"n3": days(6, fn=45, tn=945)}, "negative": {"n3": days(6, tp=-1, fn=57)},
            "not whole": {"n3": days(6, tp=6.0)}, "missing count": {"n3": [{"day": d} for d in range(8, 12)]},
            "ap nan": {"ap": float("nan")}, "ap missing": {"ap": None}, "ap infinite": {"ap": float("inf")}}
        for name, change in cases.items():
            with self.subTest(name), self.assertRaises(m4b.Refused):
                judge(**change)

    def test_an_undefined_draw_passes_no_rule(self):
        real = m4b.bootstrap_paired_day_metrics

        def undefined(*args, **kwargs):
            result = real(*args, **kwargs)
            for group in (*result["candidates"].values(), *result["paired_differences"].values()):
                for value in group.values():
                    value.update(defined_replicates=1_999, undefined_replicates=1)
            return result

        with patch.object(m4b, "bootstrap_paired_day_metrics", undefined):
            rules = self.rules((7, 7, 7, 7))
        self.assertEqual(["R1", "R2", "R3", "R4"], [name[:2] for name, ok in rules.items() if not ok])

    def test_the_record_must_be_complete(self):
        record = self.plan.recorded()
        missing = {k: v for k, v in record.daily.items() if k != "simpler"}
        shifted = {**record.daily, "a0": {**record.daily["a0"], "0.01": record.daily["a0"]["0.01"][::-1]}}
        for name, broken in {"model": replace(record, daily=missing), "order": replace(record, daily=shifted),
                             "nan": replace(record, average_precision=float("nan")),
                             "list": replace(record, queue_sha256={})}.items():
            with self.subTest(name), self.assertRaises(m4b.Refused):
                m4b._recorded(replace(self.plan, recorded=lambda value=broken: value))

    @requires_private(m4b.CHECKPOINT, m4b.ANALYSIS)
    def test_the_released_record_passes_the_same_checks(self):
        self.assertEqual(8, len(m4b._recorded(m4b.REAL).daily))


class UnsupervisedWorkerTests(TestCase):
    """Refusals that need no Windows feature, so every platform checks them."""

    def test_a_worker_without_a_supervisor_does_nothing(self):
        direct = subprocess.run([sys.executable, "-m", "experiments.m4b", "worker", "fit", "1"], cwd=m4b.ROOT,
                                stdin=subprocess.DEVNULL, capture_output=True, text=True)
        self.assertEqual(1, direct.returncode)
        self.assertIn("must be started by its supervisor", direct.stderr)

    def test_off_windows_the_supervisor_refuses_and_starts_nothing(self):
        with patch.object(supervisor.os, "name", "posix"), \
                patch.object(supervisor, "_limited_job") as limits, \
                patch.object(supervisor.subprocess, "Popen") as start:
            with self.assertRaisesRegex(supervisor.Stopped, "only enforced on Windows, so nothing was started"):
                supervisor.supervise(["-c", "pass"], seconds=60, memory_bytes=10**9, folder=m4b.ROOT)
        limits.assert_not_called()
        start.assert_not_called()


@windows_only
class SupervisorTests(TestCase):
    WAIT = "from experiments import supervisor; supervisor.wait_for_signal(); "

    def run_code(self, code, seconds=60.0, memory=6 * 10**9, **more):
        return supervisor.supervise(["-c", self.WAIT + code], seconds=seconds, memory_bytes=memory,
                                    folder=m4b.ROOT, **more)

    def running(self, pid):
        listed = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True)
        return str(pid) in listed.stdout

    def test_time_limit_ends_the_worker_and_what_it_started(self):
        with TemporaryDirectory() as folder:
            note = Path(folder) / "pids"
            code = ("import os, subprocess, sys, time; "
                    "c = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(120)']); "
                    f"open({str(note)!r}, 'w').write(f'{{os.getpid()}} {{c.pid}}'); time.sleep(120)")
            with self.assertRaisesRegex(supervisor.Stopped, "limit of 4 seconds"):
                self.run_code(code, seconds=4)
            time.sleep(.5)
            self.assertEqual([False, False], [self.running(pid) for pid in note.read_text().split()])

    def test_memory_limit_ends_the_worker(self):
        self.run_code("x = bytearray(100 * 10**6)", memory=10**9)
        with self.assertRaisesRegex(supervisor.Stopped, "memory limit"):
            self.run_code("x = bytearray(2 * 10**9)", memory=10**9)

    def test_no_worker_survives_a_killed_supervisor(self):
        with TemporaryDirectory() as folder:
            note = Path(folder) / "pid"
            inner = self.WAIT + f"import os, time; open({str(note)!r}, 'w').write(str(os.getpid())); time.sleep(120)"
            outer = (f"import os; from pathlib import Path; from experiments import supervisor; print(os.getpid(), flush=True); "
                     f"supervisor.supervise(['-c', {inner!r}], seconds=100, memory_bytes=10**9, folder=Path.cwd())")
            parent = subprocess.Popen([sys.executable, "-c", outer], cwd=m4b.ROOT, stdout=subprocess.PIPE, text=True)
            pid, started = int(parent.stdout.readline()), time.monotonic()
            while not (note.exists() and note.read_text()) and time.monotonic() - started < 30:
                time.sleep(.1)
            worker = note.read_text()
            self.assertTrue(self.running(worker))
            os.kill(pid, 9)
            parent.wait()
            parent.stdout.close()
            time.sleep(1)
            self.assertFalse(self.running(worker))

    def test_the_worker_has_the_approved_packages_and_marks_itself_supervised(self):
        self.run_code("import lightgbm, sklearn; from experiments import m4b; assert m4b._software()['lightgbm']")
        seen = []
        with patch.object(m4b, "_supervised", False), patch.object(sys, "stdin", io.StringIO("go\n")), \
                patch.object(m4b, "fit", lambda plan, run: seen.append((plan is m4b.REAL, run, m4b._supervised)) or {}), \
                redirect_stdout(io.StringIO()):
            m4b.main(["worker", "fit", "2"])
        self.assertEqual([(True, 2, True)], seen)
