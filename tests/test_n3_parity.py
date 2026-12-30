"""S2 part 1: the LC-1 parity script. Invented payments and invented models only.

The fixtures are the N3 package tests' own: M4B's stages run on invented payments with a 12-tree
setup. That the real payments pass is the owner's local check (docs/phases/s2-n3-local-checks.md).
"""

from __future__ import annotations

from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from unittest import TestCase
from unittest.mock import patch

from core import n3_package as pkg
from core.n3_features import CATEGORY_INPUTS, NUMERIC_INPUTS, N3FeatureReplay
from experiments import m4b, source
from tests.test_n3_package import FIRST, LAST, SyntheticFits, expect_for

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import n3_parity  # noqa: E402

LINE = re.compile(
    r"^(PASS SYNTHETIC-[\w.-]+ \(.*\)"
    r"|PASS N3 [\w.-]+"
    r"|(PASS|FAIL) A values: \d+ payments, 38 inputs \(28 numeric byte for byte, 10 categories as text\)"
    r"|     first differing column \w+"
    r"|     \w+ +\d+ payments differ"
    r"|(PASS|FAIL) B scores: \d+ scored payments"
    r"|     (scores_digest|scores_sha256|raw_sha256) +[0-9a-f]{64}  wanted [0-9a-f]{64}"
    r"|REFUSED [^\d]*)$")


def altered(change, *, second):
    """A product replay that changes its own output in one second, on purpose."""

    class Altered(N3FeatureReplay):
        calls = 0

        def process_timestamp(self, rows):
            vectors = super().process_timestamp(rows)
            Altered.calls += 1
            if Altered.calls == second:
                change(vectors[0])
            return vectors

    return Altered


class ParityTests(TestCase):
    @classmethod
    def setUpClass(cls):
        fits = SyntheticFits.get()
        cls.plan, cls.fit = fits.plan_a, fits.plan_a.work / "fit-1"
        cls.folder = tempfile.TemporaryDirectory()
        cls.verified = pkg.build_package(cls.fit, Path(cls.folder.name) / "package", expect_for(cls.fit))
        meta = json.loads((cls.plan.work / "score-n3-1/meta.json").read_text(encoding="utf-8"))
        cls.wanted = {"scores_digest": meta["score_sha256"], "scores_sha256": meta["files_sha256"]["scores.f8"],
                      "raw_sha256": meta["files_sha256"]["raw.f8"]}
        cls.training = list(source.stream_payments(cls.plan.training_directory, cls.plan.training))
        cls.payments = [*cls.training, *m4b._payments(cls.plan)]
        cls.seconds = [int(row["TransactionDT"]) for row in cls.payments]
        # The number of the first second that falls on a scored day, for changes that reach check B.
        distinct = sorted(set(cls.seconds))
        cls.first_scored_second = next(i for i, t in enumerate(distinct, 1) if t // 86_400 >= FIRST)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def compare(self, **kwargs):
        return n3_parity.compare_features(self.payments, self.verified, FIRST, LAST, self.wanted, **kwargs)

    def test_the_product_equals_the_research_values_and_m4b_scores(self):
        result = self.compare()
        self.assertTrue(result.values_equal, result.differing)
        self.assertTrue(result.scores_equal, result)
        self.assertEqual(len(self.payments), result.payments)
        self.assertEqual(self.plan.scored_rows, result.scored)
        self.assertEqual(len(self.training) + self.plan.history_rows + self.plan.scored_rows, result.payments)
        self.assertIsNone(result.first_column)

    def test_one_changed_number_fails_and_names_its_column(self):
        def change(vector):
            vector["card1_prior_count"] = (vector["card1_prior_count"] or 0) + 1

        result = self.compare(replay=altered(change, second=self.first_scored_second))
        self.assertFalse(result.values_equal)
        self.assertEqual("card1_prior_count", result.first_column)
        self.assertEqual({"card1_prior_count": 1}, result.differing)
        self.assertIn("     first differing column card1_prior_count", n3_parity.report(result))

    def test_one_changed_category_fails_and_names_its_column(self):
        def change(vector):
            vector["addr1"] = "never-seen-region"

        result = self.compare(replay=altered(change, second=3))
        self.assertEqual(("addr1", {"addr1": 1}), (result.first_column, result.differing))
        self.assertTrue(result.scores_equal)  # A change before day 102 cannot reach the scores.

    def test_a_missing_value_is_not_equal_to_zero(self):
        name = NUMERIC_INPUTS[-1]

        def change(vector):
            vector[name] = 0.0 if vector[name] is None else None

        result = self.compare(replay=altered(change, second=2))
        self.assertEqual({name: 1}, result.differing)

    def test_category_text_is_compared_as_the_encoder_reads_it(self):
        # Surrounding spaces read as the same text, so they are not a difference.
        def change(vector):
            vector["ProductCD"] = f"  {vector['ProductCD']} " if vector["ProductCD"] else vector["ProductCD"]

        result = self.compare(replay=altered(change, second=self.first_scored_second))
        self.assertTrue(result.values_equal, result.differing)
        self.assertTrue(result.scores_equal)

    def test_the_first_differing_column_is_the_first_met_in_time(self):
        class Twice(N3FeatureReplay):
            calls = 0

            def process_timestamp(self, rows):
                vectors = super().process_timestamp(rows)
                Twice.calls += 1
                if Twice.calls == 4:
                    vectors[0]["P_emaildomain"] = "changed.test"
                    vectors[0]["TransactionAmt"] = (vectors[0]["TransactionAmt"] or 0) + 1.0
                elif Twice.calls == 9:
                    vectors[0]["card5"] = "changed"
                return vectors

        result = self.compare(replay=Twice)
        self.assertEqual("TransactionAmt", result.first_column)  # Within a second, numbers come before text.
        self.assertEqual({"TransactionAmt": 1, "P_emaildomain": 1, "card5": 1}, result.differing)

    def test_a_score_hash_that_differs_fails_check_b_only(self):
        result = n3_parity.compare_features(self.payments, self.verified, FIRST, LAST,
                                            {**self.wanted, "raw_sha256": "0" * 64})
        self.assertTrue(result.values_equal)
        self.assertFalse(result.scores_equal)
        fewer = n3_parity.compare_features(self.payments, self.verified, FIRST + 1, LAST, self.wanted)
        self.assertTrue(fewer.values_equal)
        self.assertFalse(fewer.scores_equal)

    def test_check_b_scores_the_products_own_values(self):
        first_scored = FIRST * 86_400

        class Shifted(N3FeatureReplay):
            def process_timestamp(self, rows):
                vectors = super().process_timestamp(rows)
                if int(rows[0]["TransactionDT"]) >= first_scored:
                    for vector in vectors:
                        vector.update((name, 1e6) for name in NUMERIC_INPUTS)
                return vectors

        result = self.compare(replay=Shifted)
        self.assertFalse(result.values_equal)
        self.assertFalse(result.scores_equal, "check B must score the product's values, not the research table")
        self.assertNotEqual(self.wanted["scores_digest"], result.found["scores_digest"])

    def test_nothing_after_day_140_and_no_label_is_accepted(self):
        with self.assertRaisesRegex(ValueError, "only days up to 140"):
            n3_parity.compare_features(self.payments, self.verified, FIRST, 141, self.wanted)
        with self.assertRaisesRegex(ValueError, f"a payment after day {LAST - 1}"):
            n3_parity.compare_features(self.payments, self.verified, FIRST, LAST - 1, self.wanted)
        labelled = [dict(row, isFraud="0") for row in self.payments]
        with self.assertRaisesRegex(ValueError, "labels"):
            n3_parity.compare_features(labelled, self.verified, FIRST, LAST, self.wanted)

    def test_the_printed_lines_hold_no_payment_value(self):
        def change(vector):
            vector["card2"] = "changed"
            vector["TransactionAmt"] = (vector["TransactionAmt"] or 0) + 1.0

        for replay in (N3FeatureReplay, altered(change, second=self.first_scored_second)):
            output = self.run_features(replay)
            for line in output.splitlines():
                self.assertRegex(line, LINE)
            ids = {row["TransactionID"] for row in self.payments}
            amounts = {row["TransactionAmt"] for row in self.payments if row["TransactionAmt"]}
            counts = {str(n) for n in (len(self.payments), self.plan.scored_rows, 1, 10, 28, 38)}
            words = set(re.findall(r"[\w.]+", output))
            self.assertFalse(words & ids, "a payment ID was printed")
            self.assertFalse(words & amounts - counts, "an amount was printed")

    def run_features(self, replay=N3FeatureReplay):
        inputs = (self.payments, FIRST, LAST, self.wanted)
        compare = n3_parity.compare_features
        with patch.object(n3_parity, "_approved_package", return_value=self.verified), \
                patch.object(n3_parity, "_real_inputs", return_value=inputs), \
                patch.object(n3_parity, "compare_features",
                             side_effect=lambda *a, **k: compare(*a, replay=replay, **k)):
            output = io.StringIO()
            with redirect_stdout(output):
                code = n3_parity.main(["features", "--package", str(Path(self.folder.name) / "package")])
        self.assertEqual(0 if replay is N3FeatureReplay else 1, code, output.getvalue())
        return output.getvalue()

    def test_the_command_passes_and_fails_with_exit_codes(self):
        output = self.run_features()
        self.assertIn(f"PASS A values: {len(self.payments)} payments", output)
        self.assertIn(f"PASS B scores: {self.plan.scored_rows} scored payments", output)
        self.assertNotIn("FAIL", output)

    def test_the_synthetic_package_is_never_accepted_as_n3(self):
        output = io.StringIO()
        with redirect_stdout(output):
            code = n3_parity.main(["features", "--package", str(Path(self.folder.name) / "package")])
        self.assertEqual(1, code)
        self.assertTrue(output.getvalue().startswith("REFUSED"), output.getvalue())
        self.assertNotIn("PASS", output.getvalue())
        with patch.object(n3_parity.pkg, "approved_n3", return_value=expect_for(self.fit)), \
                patch.object(n3_parity, "_real_inputs", side_effect=AssertionError("must not read payments")):
            with redirect_stdout(io.StringIO()) as printed:
                code = n3_parity.main(["features", "--package", str(Path(self.folder.name) / "package")])
        self.assertEqual((1, "REFUSED only the approved package is compared with M4B's saved scores\n"),
                         (code, printed.getvalue()))

    def test_the_command_line_runs_from_a_clean_process(self):
        with tempfile.TemporaryDirectory() as folder:
            run = subprocess.run([sys.executable, str(ROOT / "scripts/n3_parity.py"), "features", "--package",
                                  str(Path(folder) / "missing")], capture_output=True, text=True, cwd=folder,
                                 timeout=120)
        self.assertEqual(1, run.returncode, run.stderr)
        self.assertEqual("REFUSED missing does not exist\n", run.stdout)

    def test_inputs_cover_every_n3_column(self):
        self.assertEqual(38, len(NUMERIC_INPUTS) + len(CATEGORY_INPUTS))
        self.assertEqual(28, len(NUMERIC_INPUTS))
