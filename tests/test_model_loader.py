"""S2 part 2: the A0 and N3 loader and its compatibility check. Invented models and payments only.

The A0 stand-in is a 626-iteration LightGBM classifier fitted here on invented payments, with its
own manifests in a temporary repository root, so `FrozenModelRuntime` checks it exactly as it
checks A0. The N3 stand-in is the N3 package tests' synthetic package. Neither is a real model.
"""

from __future__ import annotations

from contextlib import ExitStack, redirect_stdout
from dataclasses import replace
import hashlib
import io
import json
from pathlib import Path
import random
import re
import shutil
import sys
import tempfile
from unittest import TestCase
from unittest.mock import patch

import joblib
import lightgbm
import numpy as np
from sklearn.feature_extraction import DictVectorizer

from api import model_loader
from api.model_loader import load_model
from api.model_runtime import FEATURE_VERSION as A0_RUNTIME_FEATURE_VERSION, MODEL_VERSION, FrozenModelRuntime
from core import model_catalog as catalog
from core import n3_package as pkg
from core.model_catalog import A0_FEATURE_VERSION, HISTORICAL, N3_FEATURE_VERSION, ModelRefused
from core.n3_features import FEATURE_VERSION as N3_FEATURES_VERSION, N3_INPUTS, batch_n3_features
from experiments import m4b, source
from experiments.table import build_table
from tests.test_n3_package import FIRST, LAST, SyntheticFits, expect_for

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import n3_parity  # noqa: E402


class StandInPreprocessor:
    """Turns A0's released input dictionaries into a matrix, ignoring missing values."""

    def __init__(self):
        self.vectorizer = DictVectorizer(sparse=False)

    def fit(self, vectors):
        self.vectorizer.fit([self._clean(v) for v in vectors])
        return self

    def transform(self, vectors):
        return self.vectorizer.transform([self._clean(v) for v in vectors])

    @staticmethod
    def _clean(vector):
        return {k: v for k, v in vector.items() if v is not None and k != "TransactionID"}


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def make_a0_stand_in(home: Path, vectors) -> tuple[Path, Path]:
    """A 626-iteration classifier with the files and manifests FrozenModelRuntime requires."""
    root, folder = home / "root", home / "a0"
    for relative in ("core/features.py", "core/review_policy.py", "pipeline/preprocess.py"):
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / relative, root / relative)
    folder.mkdir()
    preprocessor = StandInPreprocessor().fit(vectors)
    rng = random.Random(7)
    labels = [int(rng.random() < .3) for _ in vectors]
    model = lightgbm.LGBMClassifier(n_estimators=626, num_leaves=4, min_child_samples=5, learning_rate=0.05,
                                    verbose=-1, random_state=1, deterministic=True, force_row_wise=True)
    model.fit(preprocessor.transform(vectors), labels)
    joblib.dump(model, folder / "lightgbm_selected.joblib")
    joblib.dump(preprocessor, folder / "full_preprocessor.joblib")
    files = {name: sha(folder / name) for name in ("lightgbm_selected.joblib", "full_preprocessor.joblib")}
    (folder / "training_manifest.json").write_text(json.dumps(
        {"artifact_files_sha256": files, "dependencies": {"lightgbm": "4.6.0"}}), encoding="utf-8")
    selection = root / "artifacts/p2_t4_selection"
    selection.mkdir(parents=True)
    (selection / "run_manifest.json").write_text(json.dumps({
        "artifact_sha256": {"lightgbm_selected_626": files["lightgbm_selected.joblib"],
                            "lightgbm_preprocessor": files["full_preprocessor.joblib"]},
        "provenance": {"files_sha256": {r: sha(root / r) for r in
                                        ("core/features.py", "core/review_policy.py", "pipeline/preprocess.py")}},
    }), encoding="utf-8")
    return root, folder


def a0(**kwargs):
    return load_model("A0", data_source=HISTORICAL, feature_version=A0_FEATURE_VERSION, **kwargs)


def n3(**kwargs):
    return load_model("N3", data_source=HISTORICAL, feature_version=N3_FEATURE_VERSION, **kwargs)


class LoaderTests(TestCase):
    @classmethod
    def setUpClass(cls):
        fits = SyntheticFits.get()
        cls.plan, cls.fit = fits.plan_a, fits.plan_a.work / "fit-1"
        cls.folder = tempfile.TemporaryDirectory()
        home = Path(cls.folder.name)
        cls.payments = [*source.stream_payments(cls.plan.training_directory, cls.plan.training),
                        *m4b._payments(cls.plan)]
        cls.table = build_table(cls.payments)
        cls.root, cls.a0_folder = make_a0_stand_in(home, cls.table.released)
        cls.package = home / "n3"
        pkg.build_package(cls.fit, cls.package, expect_for(cls.fit))
        cls.expected = expect_for(cls.fit)

    @classmethod
    def tearDownClass(cls):
        cls.folder.cleanup()

    def refused(self, code, call, *args, **kwargs):
        with self.assertRaises(ModelRefused) as caught:
            call(*args, **kwargs)
        self.assertEqual(code, caught.exception.code)
        return caught.exception

    # ---- the table -------------------------------------------------------------------------

    def test_exactly_two_models_in_one_fixed_table(self):
        self.assertEqual(("A0", "N3"), tuple(catalog.CATALOG))
        with self.assertRaises(TypeError):
            catalog.CATALOG["N4"] = catalog.CATALOG["N3"]  # type: ignore[index]
        self.assertEqual(A0_RUNTIME_FEATURE_VERSION, catalog.CATALOG["A0"].feature_version)
        self.assertEqual(N3_FEATURES_VERSION, catalog.CATALOG["N3"].feature_version)
        self.assertEqual(MODEL_VERSION, catalog.CATALOG["A0"].version)
        self.assertEqual(pkg.N3_VERSION, catalog.CATALOG["N3"].version)
        for entry in catalog.CATALOG.values():
            self.assertEqual(HISTORICAL, entry.data_source)
            for value in (entry.currency_label, entry.amounts, entry.verified_by, entry.reasons):
                self.assertTrue(value)

    # ---- A0 ----------------------------------------------------------------------------------

    def test_a0_scores_are_identical_with_and_without_the_loader(self):
        vectors = self.table.released[-300:]
        direct = FrozenModelRuntime(self.a0_folder, repository_root=self.root).score(vectors)
        loaded = a0(a0_directory=self.a0_folder, root=self.root)
        through = loaded.score(vectors)
        self.assertEqual(np.asarray(direct, float).tobytes(), through.tobytes())
        self.assertEqual(("A0", MODEL_VERSION, A0_FEATURE_VERSION), (loaded.name, loaded.version,
                                                                    loaded.feature_version))
        self.assertEqual(sha(self.a0_folder / "lightgbm_selected.joblib"), loaded.hashes["model"])
        self.assertTrue(loaded.reasons_available)
        loaded.check_amounts(["-1", "nan", "1.1234567", "abc"])  # A0's behaviour is unchanged.

    def test_a0_through_the_loader_equals_m4b_s_way_of_scoring(self):
        # M4B scored A0 with booster_.predict on the preprocessed rows, 4 threads
        # (experiments/m4b.py, released_scores). The loader uses FrozenModelRuntime.score, which
        # calls predict_proba. Same model and rows must give the same bytes.
        vectors = self.table.released[-500:]
        preprocessor = joblib.load(self.a0_folder / "full_preprocessor.joblib")
        model = joblib.load(self.a0_folder / "lightgbm_selected.joblib")
        m4b_way = np.asarray(model.booster_.predict(preprocessor.transform(vectors), num_threads=m4b.THREADS),
                             dtype=float)
        through = a0(a0_directory=self.a0_folder, root=self.root).score(vectors)
        self.assertEqual(m4b_way.tobytes(), through.tobytes())

    def test_a0_file_is_unchanged(self):
        frozen = json.loads((ROOT / "docs/research/m4-model-selection/m4b_frozen.json").read_text())
        self.assertNotIn("api/model_runtime.py", frozen["identity"]["code_sha256"])  # Not M4B code.
        self.assertEqual(
            "Hash-verified, inference-only access to the frozen Phase 2 artifacts.",
            (ROOT / "api/model_runtime.py").read_text(encoding="utf-8").splitlines()[0].strip('"'))

    # ---- N3 ----------------------------------------------------------------------------------

    def test_n3_is_only_the_approved_package(self):
        # The synthetic package is refused as N3, whatever folder holds it.
        self.refused("model_files_refused", n3, n3_directory=self.package)
        # A test-only entry accepts it, and never under the name N3.
        loaded = n3(n3_directory=self.package, synthetic_n3_for_tests=self.expected)
        self.assertTrue(loaded.name.startswith(pkg.SYNTHETIC_PREFIX))
        self.assertNotEqual("N3", loaded.name)
        self.assertFalse(loaded.reasons_available)
        self.assertIn("B1.4", loaded.reasons)
        # The test-only entry cannot be used to pass off the approved expectation or load A0.
        self.refused("model_files_refused", n3, n3_directory=self.package, synthetic_n3_for_tests=pkg.APPROVED_N3)
        self.refused("model_files_refused", a0, a0_directory=self.a0_folder, root=self.root,
                     synthetic_n3_for_tests=self.expected)

    def test_n3_must_come_back_as_the_approved_kind(self):
        # Even if approved_n3() ever returned a non-approved expectation, the loader refuses it.
        with patch.object(pkg, "approved_n3", return_value=self.expected):
            self.refused("model_files_refused", n3, n3_directory=self.package)

    def test_n3_scores_equal_the_package_and_m4b_scores(self):
        loaded = n3(n3_directory=self.package, synthetic_n3_for_tests=self.expected)
        scored = np.flatnonzero((self.table.days >= FIRST) & (self.table.days <= LAST))
        vectors = dict(zip((int(r["TransactionID"]) for r in self.payments), batch_n3_features(self.payments)))
        chosen = [vectors[int(i)] for i in self.table.ids[scored]]
        meta = json.loads((self.plan.work / "score-n3-1/meta.json").read_text(encoding="utf-8"))
        scores = loaded.score(chosen)
        self.assertEqual(meta["files_sha256"]["scores.f8"],
                         hashlib.sha256(np.asarray(scores, "<f8").tobytes()).hexdigest())
        self.assertEqual(tuple(chosen[0]), N3_INPUTS)

    # ---- mixed parts and refusals before loading -----------------------------------------------

    def test_mixed_parts_are_refused(self):
        self.refused("feature_version_mismatch", load_model, "A0", data_source=HISTORICAL,
                     feature_version=N3_FEATURE_VERSION, a0_directory=self.a0_folder, root=self.root)
        self.refused("feature_version_mismatch", load_model, "N3", data_source=HISTORICAL,
                     feature_version=A0_FEATURE_VERSION, n3_directory=self.package)
        self.refused("model_files_refused", n3, n3_directory=self.a0_folder, synthetic_n3_for_tests=self.expected)
        self.refused("model_files_refused", a0, a0_directory=self.package, root=self.root)

    def test_wrong_name_source_or_version_opens_nothing(self):
        cases = [("N3", source_name, N3_FEATURE_VERSION) for source_name in
                 ("merchant", "synthetic", "test_mode", "IEEE-CIS-HISTORICAL", "", None)]
        cases += [("A0", source_name, A0_FEATURE_VERSION) for source_name in ("merchant", "synthetic", "test_mode")]
        cases += [("A0", HISTORICAL, "p1-t2"), ("N3", HISTORICAL, "n3-feature-contract-v1"),
                  ("n3", HISTORICAL, N3_FEATURE_VERSION), ("A1", HISTORICAL, A0_FEATURE_VERSION),
                  (None, HISTORICAL, A0_FEATURE_VERSION)]
        for model, data_source, version in cases:
            with self.subTest(model=model, source=data_source, version=version), ExitStack() as stack:
                watched = [stack.enter_context(patch(target)) for target in (
                    "api.model_runtime.FrozenModelRuntime", "core.n3_package.verify_package",
                    "joblib.load", "lightgbm.Booster", "core.n3_package._read_folder")]
                opened = stack.enter_context(patch("pathlib.Path.read_bytes"))
                with self.assertRaises(ModelRefused) as caught:
                    load_model(model, data_source=data_source, feature_version=version,
                               a0_directory=self.a0_folder, n3_directory=self.package, root=self.root)
                self.assertIn(caught.exception.code,
                              {"unknown_model", "unsuitable_data_source", "feature_version_mismatch"})
                for mock in (*watched, opened):
                    mock.assert_not_called()
        self.assertEqual("unsuitable_data_source", self.refused(
            "unsuitable_data_source", load_model, "A0", data_source="merchant",
            feature_version=A0_FEATURE_VERSION).code)

    # ---- no fallback --------------------------------------------------------------------------

    def test_a_refused_or_failing_n3_scores_nothing_and_never_falls_back_to_a0(self):
        with patch("api.model_runtime.FrozenModelRuntime") as a0_runtime:
            self.refused("model_files_refused", n3, n3_directory=Path(self.folder.name) / "missing")
            a0_runtime.assert_not_called()
        loaded = n3(n3_directory=self.package, synthetic_n3_for_tests=self.expected)
        vectors = batch_n3_features(self.payments)[-5:]
        with patch.object(pkg.VerifiedPackage, "score", side_effect=RuntimeError("broken")), \
                patch("api.model_runtime.FrozenModelRuntime") as a0_runtime:
            with self.assertRaises(RuntimeError):
                loaded.score(vectors)
            a0_runtime.assert_not_called()

    # ---- amounts (D-023) -----------------------------------------------------------------------

    def test_n3_amounts(self):
        loaded = n3(n3_directory=self.package, synthetic_n3_for_tests=self.expected)
        loaded.check_amounts([None, "", " ", "0", "12.5", "1.123456", "1e2"])
        error = self.refused("amount_not_accepted", loaded.check_amounts,
                             ["5", "-1", "nan", "inf", "1.1234567", "abc", "-0.0000001"])
        self.assertEqual(6, error.count)
        self.assertIn("Refused: 6.", str(error))
        for text in ("1.1234567", "-1", "abc"):
            self.assertNotIn(text, str(error))
        vectors = batch_n3_features(self.payments)[-4:]
        bad = [dict(v) for v in vectors]
        bad[0]["TransactionAmt"], bad[1]["TransactionAmt"] = -3.0, float("inf")
        error = self.refused("amount_not_accepted", loaded.score, bad)
        self.assertEqual(2, error.count)
        missing = [dict(v) for v in vectors]
        missing[0]["TransactionAmt"] = None
        self.assertEqual(4, len(loaded.score(missing)))

    # ---- not active, and plain messages ------------------------------------------------------

    def test_only_the_replay_and_the_checks_use_the_loader_and_the_replay_asks_for_a0(self):
        pattern = re.compile(r"^\s*(from|import)\s+(api\.model_loader|api import model_loader|core\.model_catalog"
                             r"|core import model_catalog)", re.MULTILINE)
        users = sorted(str(path.relative_to(ROOT)).replace("\\", "/") for path in ROOT.rglob("*.py")
                       if "tests" not in path.relative_to(ROOT).parts[:1]
                       and ".venv" not in path.parts and "node_modules" not in path.parts
                       and pattern.search(path.read_text(encoding="utf-8", errors="replace")))
        # The final-test command (S4) is an offline, locked evaluation run on the laptop. It is not a route,
        # replay or screen, so N3 stays inactive in the product.
        # Step 2 of D-028: a historical replay gets its model here, and only ever A0.
        self.assertEqual(["api/model_loader.py", "experiments/final_test.py", "pipeline/prepare_replay.py",
                          "scripts/a0_replay_check.py", "scripts/n3_parity.py"], users)
        replay = (ROOT / "pipeline/prepare_replay.py").read_text(encoding="utf-8")
        self.assertEqual(['"A0"'], re.findall(r"load_model\((\"\w+\"|\w+)", replay))
        self.assertNotIn("N3", replay)
        # The owner's replay check takes its model from the replay, so it can only get A0 too.
        self.assertNotRegex((ROOT / "scripts/a0_replay_check.py").read_text(encoding="utf-8"), r"\bload_model\b")
        self.assertNotIn("model_loader", (ROOT / "api/main.py").read_text(encoding="utf-8"))

    def test_messages_name_no_path_hash_id_or_amount(self):
        for code, message in catalog.MESSAGES.items():
            with self.subTest(code=code):
                plain = message.replace("A0", "").replace("N3", "")
                self.assertNotRegex(plain, r"[0-9/\\]|sha|\.py|\.json|\.txt")
        missing = Path(self.folder.name) / "secret-folder-name"
        error = self.refused("model_files_refused", a0, a0_directory=missing, root=self.root)
        self.assertNotIn("secret-folder-name", str(error))
        self.assertEqual(catalog.MESSAGES["model_files_refused"], str(error))


class LoaderCommandTests(TestCase):
    """`n3_parity.py loader` on invented files. Its real run is LC-5, on the owner's computer."""

    @classmethod
    def setUpClass(cls):
        LoaderTests.setUpClass()
        cls.s = LoaderTests
        cls.models = {"A0": a0(a0_directory=cls.s.a0_folder, root=cls.s.root),
                      "N3": n3(n3_directory=cls.s.package, synthetic_n3_for_tests=cls.s.expected)}
        meta = json.loads((cls.s.plan.work / "score-n3-1/meta.json").read_text(encoding="utf-8"))
        scored = np.flatnonzero((cls.s.table.days >= FIRST) & (cls.s.table.days <= LAST))
        a0_scores = FrozenModelRuntime(cls.s.a0_folder, repository_root=cls.s.root).score(
            [cls.s.table.released[i] for i in scored])
        from pipeline.evaluate_stability import _digest_scores
        cls.wanted = {
            "A0": {"scores_digest": _digest_scores(cls.s.table.ids[scored].tolist(), np.asarray(a0_scores)),
                   "scores_sha256": hashlib.sha256(np.asarray(a0_scores, "<f8").tobytes()).hexdigest()},
            "N3": {"scores_digest": meta["score_sha256"], "scores_sha256": meta["files_sha256"]["scores.f8"]}}

    @classmethod
    def tearDownClass(cls):
        LoaderTests.tearDownClass()

    def test_both_models_through_the_loader_give_the_saved_scores(self):
        results = n3_parity.compare_loader(self.s.payments, self.models, FIRST, LAST, self.wanted)
        self.assertEqual({"A0": True, "N3": True}, {k: v["same"] for k, v in results.items()})
        self.assertEqual({self.s.plan.scored_rows}, {v["rows"] for v in results.values()})
        wrong = {**self.wanted, "A0": {**self.wanted["A0"], "scores_sha256": "0" * 64}}
        results = n3_parity.compare_loader(self.s.payments, self.models, FIRST, LAST, wrong)
        self.assertEqual({"A0": False, "N3": True}, {k: v["same"] for k, v in results.items()})

    def test_an_unaccepted_amount_stops_everything_before_any_score(self):
        payments = [dict(row) for row in self.s.payments]
        payments[3]["TransactionAmt"] = "1.1234567"
        calls = []
        spied = {name: replace(model, _score=lambda v, name=name: calls.append(name))
                 for name, model in self.models.items()}
        with self.assertRaises(ModelRefused) as caught:
            n3_parity.compare_loader(payments, spied, FIRST, LAST, self.wanted)
        self.assertEqual(("amount_not_accepted", 1), (caught.exception.code, caught.exception.count))
        self.assertEqual([], calls)

    def test_the_command_prints_only_counts_codes_and_hashes(self):
        inputs = (self.s.payments, FIRST, LAST, self.wanted)
        with patch.object(n3_parity, "_load_both", return_value=self.models), \
                patch.object(n3_parity, "_real_inputs", return_value=inputs):
            output = io.StringIO()
            with redirect_stdout(output):
                code = n3_parity.main(["loader"])
        self.assertEqual(0, code, output.getvalue())
        lines = output.getvalue().splitlines()
        self.assertIn(f"PASS A0 through the loader: {self.s.plan.scored_rows} scored payments", lines)
        self.assertIn(f"PASS N3 through the loader: {self.s.plan.scored_rows} scored payments", lines)
        allowed = re.compile(r"^(PASS loaded \S+ \S+|PASS (A0|N3) through the loader: \d+ scored payments"
                             r"|     (scores_digest|scores_sha256) +[0-9a-f]{64}  wanted [0-9a-f]{64})$")
        for line in lines:
            self.assertRegex(line, allowed)
        ids = {row["TransactionID"] for row in self.s.payments}
        self.assertFalse(set(re.findall(r"\w+", output.getvalue())) & ids)

    def test_a_refusal_prints_its_code_and_exits_one(self):
        with patch.object(n3_parity, "_load_both", side_effect=ModelRefused("model_files_refused")):
            output = io.StringIO()
            with redirect_stdout(output):
                code = n3_parity.main(["loader"])
        self.assertEqual(1, code)
        self.assertEqual(f"REFUSED model_files_refused: {catalog.MESSAGES['model_files_refused']}\n",
                         output.getvalue())

    def test_the_real_command_refuses_without_the_files(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch.object(model_loader, "A0_DIRECTORY", Path(folder) / "a0"), \
                patch.object(model_loader, "N3_DIRECTORY", Path(folder) / "n3"):
            output = io.StringIO()
            with redirect_stdout(output):
                code = n3_parity.main(["loader"])
        self.assertEqual((1, f"REFUSED model_files_refused: {catalog.MESSAGES['model_files_refused']}\n"),
                         (code, output.getvalue()))
