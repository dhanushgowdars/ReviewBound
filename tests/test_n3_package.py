"""B1.2: the N3 package. Invented payments and invented models only.

The model and category-code files here come from M4B's own fit and score stages, run on invented
payments with a 12-tree setup, so the package is tested against the exact files and scores M4B
writes. They are synthetic fixtures and are never the approved N3 model. That the real N3 files
pass and give M4B's saved scores is a separate local check (scripts/n3_package.py).
"""

from __future__ import annotations

from contextlib import redirect_stdout
from dataclasses import replace
import hashlib
import io
import json
import os
from pathlib import Path
import re
import sys
import shutil
import subprocess
import tempfile
from unittest import TestCase
from unittest.mock import patch

import numpy as np

from core import n3_package as pkg
from core.n3_features import CATEGORY_INPUTS, FEATURE_VERSION, N3_INPUTS, batch_n3_features
from experiments import m3b, m4b, source
from experiments.encoding import _text
from experiments.table import build_table
from tests import test_experiment_m4b as m4b_tests
from tests.experiment_fixtures import DAY, payment
from tests.private_artifacts import requires_private

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import n3_package as n3_script  # noqa: E402
M4 = ROOT / "docs/research/m4-model-selection"
FIRST, LAST = m4b_tests.FIRST, m4b_tests.LAST
REAL_FIT = ROOT / "data/processed/m4b/fit-1"


def synthetic_fit(home, seed, merge_regions=False):
    """M4B's own stages on M4B's own invented payments: payments, fit 1, score n3 1.

    With `merge_regions`, region "310" becomes "300", so the codes learned for regions differ.
    """
    rows, labels = m4b_tests.invented(seed)
    if merge_regions:
        rows = [{**row, "addr1": "300" if row["addr1"] == "310" else row["addr1"]} for row in rows]
    maker = m4b_tests.M4BTests("test_whole_run_and_every_refusal_on_the_way")
    maker.folder = home
    plan = maker.make(rows, labels, name=f"seed-{seed}")
    m4b.extract_payments(plan)
    m4b.fit(plan, 1)
    m4b.score(plan, "n3", 1)
    return plan


def expect_for(fit, **changes):
    """A synthetic expectation computed independently from the fit folder's bytes."""
    meta = json.loads((fit / "meta.json").read_text(encoding="utf-8"))
    values = dict(
        model_sha256=sha(fit / "model.txt"), encoder_sha256=sha(fit / "encoder.json"),
        encoder_content_sha256=meta["encoder_sha256"], trees=12,
        setup_sha256=meta["identity"]["setup_sha256"], fit_meta_sha256=sha(fit / "meta.json"))
    return pkg.synthetic_expectation(**{**values, **changes})


def make_link(link, target, folder=False):
    """A symbolic link, where the system lets this user make one. Windows often does not."""
    try:
        link.symlink_to(target, target_is_directory=folder)
    except OSError:
        if os.name != "nt":
            raise
        return False
    return True


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


class SyntheticFits:
    """Two invented fits, made once: A as the main fixture, B with fewer region codes."""

    folder = plan_a = plan_b = None

    @classmethod
    def get(cls):
        if cls.folder is None:
            cls.folder = tempfile.TemporaryDirectory()
            home = Path(cls.folder.name)
            cls.plan_a = synthetic_fit(home, seed=3)
            cls.plan_b = synthetic_fit(home, seed=5, merge_regions=True)
        return cls


class PackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        fits = SyntheticFits.get()
        cls.plan, cls.fit = fits.plan_a, fits.plan_a.work / "fit-1"
        cls.fit_b = fits.plan_b.work / "fit-1"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        self.expected = expect_for(self.fit)

    def build(self, name="package", fit=None, expected=None):
        return pkg.build_package(fit or self.fit, self.home / name, expected or self.expected)

    def copy_fit(self, name="fit"):
        target = self.home / name
        shutil.copytree(self.fit, target)
        return target

    def restamp(self, directory, expected):
        """Rewrite a package's manifest for `expected`, as someone holding the folder could."""
        (Path(directory) / pkg.MANIFEST_FILE).write_bytes(pkg.canonical_json(expected.manifest()))
        return expected

    def refused(self, pattern, directory, expected=None, **kwargs):
        with self.assertRaisesRegex(pkg.PackageRefused, pattern):
            pkg.verify_package(directory, expected or self.expected, **kwargs)

    # ---- the approved values -------------------------------------------------------------

    def test_approved_hashes_match_every_repository_record(self):
        amendments = (M4 / "N3_AMENDMENTS.md").read_text(encoding="utf-8")
        for label, value in (("Setup", pkg.N3_SETUP_SHA256), ("Model file", pkg.N3_MODEL_SHA256),
                             ("Category codes", pkg.N3_ENCODER_SHA256)):
            self.assertIn(f"| **{label}** | `{value}` |", amendments)
        self.assertIn(f"| **Setup hash** | `{pkg.N3_SETUP_SHA256}` |",
                      (M4 / "M4B_PROTOCOL.md").read_text(encoding="utf-8"))
        self.assertEqual(pkg.N3_SETUP_SHA256, m4b.SETUP_SHA256)
        self.assertEqual(pkg.N3_SETUP_SHA256, m3b.N3.sha256())
        self.assertEqual(pkg.PROTOCOL_SHA256, m4b.APPROVED_PROTOCOL_SHA256)
        frozen = json.loads((M4 / "m4b_frozen.json").read_text(encoding="utf-8"))
        for fit in ("fit-1", "fit-2"):
            self.assertEqual(pkg.N3_MODEL_SHA256, frozen["artifacts"][f"{fit}/model.txt"])
            self.assertEqual(pkg.N3_ENCODER_SHA256, frozen["artifacts"][f"{fit}/encoder.json"])
            self.assertEqual(pkg.N3_FIT_META_SHA256[fit], frozen["artifacts"][f"{fit}/meta.json"])
        self.assertEqual(pkg.N3_ENCODER_CONTENT_SHA256, frozen["n3"]["encoder"])
        self.assertEqual(N3_INPUTS, tuple(frozen["n3"]["inputs"]))
        inventory = json.loads((ROOT / "docs/research/evidence/inventory.json").read_text(encoding="utf-8"))
        self.assertEqual(pkg.FROZEN_RECORD_SHA256, inventory["m4b"]["frozen_sha256"])
        self.assertEqual(pkg.FROZEN_RECORD_SHA256, sha(M4 / "m4b_frozen.json"))
        self.assertEqual(pkg.FEATURE_CONTRACT["sha256"], sha(ROOT / pkg.FEATURE_CONTRACT["document"]))
        for name, value in pkg.ENCODING_SOURCES_SHA256.items():
            self.assertEqual(value, sha(ROOT / name))
            self.assertEqual(value, frozen["identity"]["code_sha256"][name])
        self.assertEqual({name: frozen["identity"]["software"][name] for name in ("lightgbm", "numpy")},
                         {name: pkg.RUNTIME[name] for name in ("lightgbm", "numpy")})
        pkg.check_approved_record()

    def test_a_changed_frozen_record_is_refused(self):
        root = self.home / "root"
        target = root / pkg.FROZEN_RECORD
        target.parent.mkdir(parents=True)
        frozen = json.loads((ROOT / pkg.FROZEN_RECORD).read_text(encoding="utf-8"))
        frozen["artifacts"]["fit-1/model.txt"] = "0" * 64
        target.write_bytes(pkg.canonical_json(frozen))
        with self.assertRaisesRegex(pkg.PackageRefused, "frozen M4B record changed"):
            pkg.check_approved_record(root)

    def test_an_approved_package_is_checked_against_the_frozen_record(self):
        self.build()
        package = self.restamp(self.home / "package", pkg.APPROVED_N3) and self.home / "package"
        root = self.home / "root"
        for name in ("experiments/encoding.py", "pipeline/preprocess.py", "docs/FEATURE_CONTRACT_V2.md",
                     "core/features.py", "experiments/features.py", pkg.FROZEN_RECORD):
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(ROOT / name, root / name)
        with (root / pkg.FROZEN_RECORD).open("ab") as handle:
            handle.write(b" ")
        # Pretend the file hashes passed, to reach the later checks the approved model gets.
        with patch.object(pkg, "_check_file_hashes"):
            self.refused("frozen M4B record changed", package, pkg.APPROVED_N3, root=root)
            self.refused("category codes are not the approved ones", package, pkg.APPROVED_N3)

    def test_the_approved_expectation_cannot_be_altered_or_imitated(self):
        self.assertEqual(pkg.APPROVED, pkg.APPROVED_N3.kind)
        self.assertEqual(pkg.N3_FIT_META_SHA256["fit-2"], pkg.approved_n3("fit-2").fit_meta_sha256)
        for change in (dict(model_sha256="1" * 64), dict(trees=625), dict(name="N3b"),
                       dict(provenance={}), dict(setup_sha256="2" * 64)):
            with self.assertRaises(ValueError, msg=change):
                replace(pkg.APPROVED_N3, **change)
        with self.assertRaises(ValueError):
            pkg.approved_n3("fit-3")
        good = dict(model_sha256="a" * 64, encoder_sha256="b" * 64, encoder_content_sha256="c" * 64,
                    trees=12, setup_sha256="d" * 64, fit_meta_sha256="e" * 64)
        for change in (dict(name="N3"), dict(version="n3-lightgbm-4.6.0-626"),
                       dict(model_sha256=pkg.N3_MODEL_SHA256), dict(encoder_sha256=pkg.N3_ENCODER_SHA256),
                       dict(encoder_content_sha256=pkg.N3_ENCODER_CONTENT_SHA256), dict(trees=True),
                       dict(model_sha256="A" * 64)):
            with self.assertRaises(ValueError, msg=change):
                pkg.synthetic_expectation(**{**good, **change})
        with self.assertRaises(ValueError):
            replace(pkg.synthetic_expectation(**good), provenance={"m4b_commit": pkg.M4B_COMMIT})
        with self.assertRaises(ValueError):
            replace(pkg.synthetic_expectation(**good), kind="real")

    def test_synthetic_files_are_never_packaged_as_the_approved_model(self):
        with self.assertRaisesRegex(pkg.PackageRefused, "model file is not the expected one"):
            self.build(expected=pkg.APPROVED_N3)
        self.assertFalse((self.home / "package").exists())
        self.build()
        self.refused("not the approved N3 model", self.home / "package", pkg.APPROVED_N3)
        # Even a manifest rewritten to say "approved" cannot pass: the files are not N3's.
        manifest = json.loads((self.home / "package/manifest.json").read_text())
        manifest["kind"] = "approved"
        (self.home / "package/manifest.json").write_bytes(pkg.canonical_json(manifest))
        self.refused("is not the one the approved expectation allows", self.home / "package", pkg.APPROVED_N3)
        self.refused("only a synthetic package", self.home / "package")

    # ---- packaging -----------------------------------------------------------------------

    def test_packaging_is_deterministic_and_copies_the_files_exactly(self):
        first, second = self.build("one"), self.build("two")
        for name in pkg.PACKAGE_FILES:
            self.assertEqual((self.home / "one" / name).read_bytes(), (self.home / "two" / name).read_bytes())
        for name in (pkg.MODEL_FILE, pkg.ENCODER_FILE):
            self.assertEqual((self.fit / name).read_bytes(), (self.home / "one" / name).read_bytes())
        self.assertEqual(sorted(pkg.PACKAGE_FILES), sorted(os.listdir(self.home / "one")))
        self.assertEqual(first.manifest_sha256, second.manifest_sha256)
        self.assertEqual(first.manifest_sha256, sha(self.home / "one/manifest.json"))
        self.assertFalse(first.approved)
        self.assertIn("not the approved N3 model", first.label)
        self.assertEqual([], [p for p in self.home.iterdir() if p.name.startswith(".n3-package-")])
        again = pkg.verify_package(self.home / "one", self.expected)
        self.assertEqual(first.manifest_sha256, again.manifest_sha256)

    def test_the_manifest_binds_every_required_fact(self):
        self.build()
        data = (self.home / "package/manifest.json").read_bytes()
        manifest = json.loads(data)
        self.assertEqual(data, pkg.canonical_json(manifest))
        self.assertEqual({"format", "manifest_version", "kind", "model", "feature_contract", "inputs",
                          "categorical_inputs", "files", "runtime", "semantics", "provenance", "notice"},
                         set(manifest))
        self.assertEqual((pkg.PACKAGE_FORMAT, 1, "synthetic"),
                         (manifest["format"], manifest["manifest_version"], manifest["kind"]))
        self.assertTrue(manifest["model"]["name"].startswith("SYNTHETIC-"))
        self.assertEqual(list(N3_INPUTS), manifest["inputs"])
        self.assertEqual(38, len(manifest["inputs"]))
        self.assertNotIn("card1", manifest["inputs"])
        self.assertEqual(list(CATEGORY_INPUTS), manifest["categorical_inputs"])
        self.assertEqual(FEATURE_VERSION, manifest["feature_contract"]["version"])
        self.assertEqual({"model.txt": self.expected.model_sha256, "encoder.json": self.expected.encoder_sha256},
                         manifest["files"])
        self.assertEqual("4.6.0", manifest["runtime"]["lightgbm"])
        self.assertEqual(0, manifest["semantics"]["category_missing_code"])
        self.assertIn("n + 1", manifest["semantics"]["category_unseen_code"])
        self.assertEqual(self.expected.setup_sha256, manifest["provenance"]["setup_sha256"])
        self.assertNotIn("frozen_record", manifest["provenance"])
        approved = pkg.APPROVED_N3.manifest()
        self.assertEqual("approved", approved["kind"])
        self.assertNotIn("notice", approved)
        self.assertEqual({"fit": "fit-1", "fit_meta_sha256": pkg.N3_FIT_META_SHA256["fit-1"],
                          "setup_sha256": pkg.N3_SETUP_SHA256, "frozen_record": pkg.FROZEN_RECORD,
                          "frozen_record_sha256": pkg.FROZEN_RECORD_SHA256,
                          "protocol_sha256": pkg.PROTOCOL_SHA256, "m4b_commit": "4945350"},
                         approved["provenance"])
        self.assertEqual({"model.txt": pkg.N3_MODEL_SHA256, "encoder.json": pkg.N3_ENCODER_SHA256},
                         approved["files"])

    def test_the_encoder_format_is_the_one_m4b_writes_and_reads(self):
        data = (self.fit / "encoder.json").read_bytes()
        ours, theirs = pkg.decode_encoder(data), m4b._load_encoder(self.fit / "encoder.json")
        self.assertEqual(theirs, ours)
        self.assertEqual(data, m4b._save_encoder(ours))
        self.assertEqual(m4b._json({"b": 1, "a": [1]}), pkg.canonical_json({"b": 1, "a": [1]}))

    def test_scores_from_the_package_equal_m4b_scores(self):
        verified = self.build()
        later = m4b._payments(self.plan)
        training = list(source.stream_payments(self.plan.training_directory, self.plan.training))
        table = build_table([*training, *later])
        rows = np.flatnonzero((table.days >= FIRST) & (table.days <= LAST))
        research = m4b._load_encoder(self.fit / "encoder.json").transform(table, rows).values
        saved = (self.plan.work / "score-n3-1/scores.f8").read_bytes()
        # The research matrix through the packaged model gives M4B's saved bytes.
        self.assertEqual(saved, np.asarray(verified.predict(research), "<f8").tobytes())
        # The product path (B1.1 vectors, then the packaged codes) gives the same matrix and scores.
        vectors = dict(zip((int(r["TransactionID"]) for r in [*training, *later]),
                           batch_n3_features([*training, *later])))
        product = verified.encode([vectors[int(i)] for i in table.ids[rows]])
        self.assertEqual(research.tobytes(), product.tobytes())
        self.assertEqual(saved, np.asarray(verified.score([vectors[int(i)] for i in table.ids[rows]]),
                                           "<f8").tobytes())
        raw = verified.predict(research, raw_score=True)
        self.assertEqual((self.plan.work / "score-n3-1/raw.f8").read_bytes(), np.asarray(raw, "<f8").tobytes())

    def test_an_interrupted_packaging_leaves_nothing(self):
        real_write = pkg._write
        calls = []

        def broken(path, data):
            calls.append(path.name)
            if len(calls) == 2:
                raise OSError("disk full")
            real_write(path, data)

        with patch.object(pkg, "_write", broken), self.assertRaisesRegex(OSError, "disk full"):
            self.build()
        with patch.object(pkg.os, "rename", side_effect=OSError("power cut")), \
                self.assertRaisesRegex(OSError, "power cut"):
            self.build()
        with patch.object(pkg, "verify_package", side_effect=pkg.PackageRefused("late check")), \
                self.assertRaisesRegex(pkg.PackageRefused, "late check"):
            self.build()
        self.assertEqual([], list(self.home.iterdir()))

    def test_a_partial_package_is_refused(self):
        self.build()
        for name in sorted(pkg.PACKAGE_FILES):
            partial = self.home / f"without-{name}"
            shutil.copytree(self.home / "package", partial)
            (partial / name).unlink()
            self.refused(f"missing files: {re.escape(name)}", partial)
        empty = self.home / "empty"
        empty.mkdir()
        self.refused("missing files", empty)
        self.refused("does not exist", self.home / "nowhere")

    def test_existing_destinations_are_never_overwritten(self):
        self.build()
        before = {p.name: p.read_bytes() for p in (self.home / "package").iterdir()}
        # Refused before the fit folder is even read.
        with patch.object(pkg, "_read_folder", side_effect=AssertionError("read too early")), \
                self.assertRaisesRegex(pkg.PackageRefused, "already exists"):
            self.build()
        (self.home / "empty").mkdir()
        with self.assertRaisesRegex(pkg.PackageRefused, "already exists"):
            self.build("empty")
        (self.home / "file").write_text("keep")
        with self.assertRaisesRegex(pkg.PackageRefused, "already exists"):
            self.build("file")
        self.assertEqual(before, {p.name: p.read_bytes() for p in (self.home / "package").iterdir()})
        self.assertEqual("keep", (self.home / "file").read_text())

    def test_a_destination_that_appears_during_packaging_is_not_overwritten(self):
        real = pkg.verify_package

        def meanwhile(directory, expected, **kwargs):
            result = real(directory, expected, **kwargs)
            (self.home / "package").mkdir()
            (self.home / "package/kept.txt").write_text("someone else's")
            return result

        with patch.object(pkg, "verify_package", meanwhile), \
                self.assertRaisesRegex(pkg.PackageRefused, "already exists"):
            self.build()
        self.assertEqual(["kept.txt"], os.listdir(self.home / "package"))
        self.assertEqual([], [p for p in self.home.iterdir() if p.name.startswith(".n3-package-")])

    def test_unsafe_destinations_are_refused(self):
        inside = ROOT / "core" / "n3-package-should-not-exist"
        for bad in (inside, ROOT / "artifacts" / ".." / "docs" / "x", self.home / "missing" / "package"):
            with self.assertRaises(pkg.PackageRefused, msg=bad):
                pkg.build_package(self.fit, bad, self.expected)
            self.assertFalse(bad.exists())
        with self.assertRaisesRegex(pkg.PackageRefused, "plain folder name"):
            pkg.build_package(self.fit, Path("/"), self.expected)

    def test_the_fit_folder_must_be_m4b_shaped_and_self_consistent(self):
        fit = self.copy_fit()
        (fit / "notes.txt").write_text("x")
        with self.assertRaisesRegex(pkg.PackageRefused, "unexpected files: notes.txt"):
            pkg.build_package(fit, self.home / "p1", self.expected)
        (fit / "notes.txt").unlink()
        meta = json.loads((fit / "meta.json").read_text())
        meta["inputs"] = meta["inputs"][::-1]
        (fit / "meta.json").write_text(json.dumps(meta))
        with self.assertRaisesRegex(pkg.PackageRefused, "fit record is not the expected one"):
            pkg.build_package(fit, self.home / "p2", self.expected)
        with self.assertRaisesRegex(pkg.PackageRefused, "fit record does not describe these files"):
            pkg.build_package(fit, self.home / "p3", replace(self.expected, fit_meta_sha256=sha(fit / "meta.json")))
        self.assertFalse(any(self.home.glob("p*")))

    # ---- refusals: files -----------------------------------------------------------------

    def test_changed_model_bytes_are_refused(self):
        self.build()
        model = self.home / "package/model.txt"
        original = model.read_bytes()
        for changed in (original + b"\n", original.replace(b"leaf_value=", b"leaf_value=1", 1),
                        original.replace(b"\n", b"\r\n"), b""):
            model.write_bytes(changed)
            self.refused("model file is not the expected one", self.home / "package")

    def test_changed_category_codes_are_refused(self):
        self.build()
        path = self.home / "package/encoder.json"
        saved = json.loads(path.read_text())
        codes = saved["vocabularies"]["ProductCD"]["codes"]
        a, b = sorted(codes)
        codes[a], codes[b] = codes[b], codes[a]
        path.write_bytes(pkg.canonical_json(saved))
        self.refused("category code file is not the expected one", self.home / "package")
        # Even if someone also changed the expectation to the changed file, the swap is caught.
        tampered = self.restamp(self.home / "package", replace(self.expected, encoder_sha256=sha(path)))
        self.refused("sorted order", self.home / "package", tampered)

    def test_codes_that_are_well_formed_but_not_approved_are_refused(self):
        fit = self.copy_fit()
        saved = json.loads((fit / "encoder.json").read_text())
        saved["vocabularies"]["ProductCD"]["counts"]["W"] += 1
        saved["vocabularies"]["ProductCD"]["known_rows"] += 1
        (fit / "encoder.json").write_bytes(pkg.canonical_json(saved))
        package = self.home / "package"
        shutil.copytree(self.fit, self.home / "src")
        self.build()
        shutil.copy(fit / "encoder.json", package / "encoder.json")
        tampered = self.restamp(package, replace(self.expected, encoder_sha256=sha(fit / "encoder.json")))
        self.refused("category codes are not the approved ones", package, tampered)

    def test_changed_manifests_are_refused(self):
        self.build()
        path = self.home / "package/manifest.json"
        original = json.loads(path.read_text())

        def check(pattern, change, raw=None):
            manifest = json.loads(json.dumps(original))
            change(manifest)
            path.write_bytes(raw if raw is not None else pkg.canonical_json(manifest))
            self.refused(pattern, self.home / "package")

        swap = lambda m: m["inputs"].__setitem__(slice(0, 2), m["inputs"][1::-1])
        check("inputs is not the approved one", swap)
        check("inputs is not the approved one", lambda m: m["inputs"].append("card1"))
        check("inputs is not the approved one", lambda m: m["inputs"].remove("relative_hour"))
        check("categorical inputs", lambda m: m["categorical_inputs"].pop())
        check("feature contract", lambda m: m["feature_contract"].update(version="n3-feature-contract-v1"))
        check("feature contract", lambda m: m["feature_contract"].update(sha256="0" * 64))
        check("runtime", lambda m: m["runtime"].update(lightgbm="4.5.0"))
        check("runtime", lambda m: m["runtime"].update(python="3.13"))
        check("semantics", lambda m: m["semantics"].update(category_unseen_code=0))
        check("allows", lambda m: m["files"].update({"model.txt": "0" * 64}))
        check("allows", lambda m: m["model"].update(trees=13))
        check("allows", lambda m: m["model"].update(name="SYNTHETIC-OTHER"))
        check("allows", lambda m: m["provenance"].update(setup_sha256="0" * 64))
        check("allows", lambda m: m.update(extra=True))
        check("allows", lambda m: m.pop("notice"))
        check("unsupported manifest version: 2", lambda m: m.update(manifest_version=2))
        check("unsupported manifest version: True", lambda m: m.update(manifest_version=True))
        check("not a ReviewBound model package", lambda m: m.update(format="other"))
        check("unsafe file path", lambda m: m["files"].update({"../model.txt": "0" * 64}))
        check("unsafe file path", lambda m: m["files"].update({"/etc/passwd": "0" * 64}))
        check("canonical form", lambda m: None, raw=json.dumps(original).encode())
        check("canonical form", lambda m: None, raw=pkg.canonical_json(original) + b"\n")
        repeated = pkg.canonical_json(original).replace(
            b'{\n  "categorical_inputs"', b'{\n  "kind": "synthetic",\n  "categorical_inputs"', 1)
        check("appears twice", lambda m: None, raw=repeated)
        check("not valid JSON", lambda m: None, raw=b"\xff\xfe")
        check("must be a JSON object", lambda m: None, raw=b"[]\n")
        check("value is not allowed", lambda m: None, raw=b'{"format": NaN}')

    def test_self_consistent_substitutes_are_refused(self):
        # B is a complete, internally consistent package of other files.
        other = pkg.build_package(self.fit_b, self.home / "other", expect_for(self.fit_b))
        self.assertFalse(other.approved)
        self.refused("allows", self.home / "other")
        # With this package's manifest copied in, the files themselves are refused.
        self.restamp(self.home / "other", self.expected)
        self.refused("model file is not the expected one", self.home / "other")
        # A package built under another synthetic name is not this one either.
        renamed = expect_for(self.fit, name="SYNTHETIC-OTHER")
        pkg.build_package(self.fit, self.home / "renamed", renamed)
        self.refused("allows", self.home / "renamed")

    def test_a_model_and_codes_that_do_not_belong_together_are_refused(self):
        mixed = self.home / "mixed"
        shutil.copytree(self.fit, mixed)
        shutil.copy(self.fit_b / "encoder.json", mixed / "encoder.json")
        meta_b = json.loads((self.fit_b / "meta.json").read_text())
        pair = replace(self.expected, encoder_sha256=sha(mixed / "encoder.json"),
                       encoder_content_sha256=meta_b["encoder_sha256"])
        # M4B's fit record names the original pair, so packaging refuses.
        with self.assertRaisesRegex(pkg.PackageRefused, "does not describe these files"):
            pkg.build_package(mixed, self.home / "p", pair)
        # A package folder holding the pair is refused by the code check, before LightGBM reads it.
        self.build()
        shutil.copy(self.fit_b / "encoder.json", self.home / "package/encoder.json")
        self.restamp(self.home / "package", pair)
        with patch("lightgbm.Booster") as booster:
            self.refused("region|addr1 code", self.home / "package", pair)
            booster.assert_not_called()

    def test_model_text_that_disagrees_with_the_codes_is_refused(self):
        text = (self.fit / "model.txt").read_text()
        encoder = pkg.decode_encoder((self.fit / "encoder.json").read_bytes())
        pkg.check_model_matches_encoder(text, encoder, 12)
        cases = {
            "which inputs are categories": text.replace("[categorical_feature: 5,6,7,8,9,10,11,12,13,14]",
                                                        "[categorical_feature: 5,6,7,8,9,10,11,12,13]"),
            "number of inputs": text.replace("max_feature_idx=37", "max_feature_idx=36"),
            "number of trees": text.replace("[num_iterations: 12]", "[num_iterations: 13]"),
            "binary model": text.replace("objective=binary", "objective=regression", 1),
            "LightGBM 4": text.replace("version=v4", "version=v3", 1),
        }
        for pattern, changed in cases.items():
            with self.assertRaisesRegex(pkg.PackageRefused, pattern):
                pkg.check_model_matches_encoder(changed, encoder, 12)
        with self.assertRaisesRegex(pkg.PackageRefused, "number of trees"):
            pkg.check_model_matches_encoder(text, encoder, 626)
        infos = re.search(r"^feature_infos=(.*)$", text, re.M).group(1).split(" ")
        for column, value in ((5, "1:2:9"), (5, "1:x"), (0, "1:2")):
            changed = list(infos)
            changed[column] = value
            with self.assertRaises(pkg.PackageRefused, msg=(column, value)):
                pkg.check_model_matches_encoder(text.replace(" ".join(infos), " ".join(changed)), encoder, 12)
        with self.assertRaisesRegex(pkg.PackageRefused, "UTF-8"):
            pkg._model_text(b"tree\n\xff")

    def test_links_folders_and_oversized_files_are_refused(self):
        self.build()
        package = self.home / "package"
        linked = self.home / "linked"
        shutil.copytree(package, linked)
        (linked / "model.txt").unlink()
        if make_link(linked / "model.txt", package / "model.txt"):
            self.refused("not a regular file", linked)
        folder = self.home / "folder"
        shutil.copytree(package, folder)
        (folder / "model.txt").unlink()
        (folder / "model.txt").mkdir()
        self.refused("not a regular file", folder)
        if make_link(self.home / "alias", package, folder=True):
            self.refused("not a plain folder", self.home / "alias")
        (package / ".tmp-model.txt").write_text("x")
        self.refused("unexpected files: .tmp-model.txt", package)
        (package / ".tmp-model.txt").unlink()
        with patch.dict(pkg.MAX_BYTES, {"model.txt": 10}):
            self.refused("larger than allowed", package)

    # ---- refusals: runtime and sources ---------------------------------------------------

    def test_an_unsupported_runtime_is_refused(self):
        self.build()
        for installed in ({"lightgbm": "4.5.0"}, {"numpy": "2.5.4"}, {"python": "3.13.18"}, {"python": "3.140.1"}):
            runtime = {"python": "3.14.7", "lightgbm": "4.6.0", "numpy": "2.5.5", **installed}
            with patch.object(pkg, "_installed_runtime", return_value=runtime):
                self.refused("N3 needs", self.home / "package")

    def test_changed_sources_that_define_inputs_or_codes_are_refused(self):
        self.build()
        for relative in ("experiments/encoding.py", "pipeline/preprocess.py", "docs/FEATURE_CONTRACT_V2.md",
                         "core/features.py", "experiments/features.py"):
            root = self.home / f"root-{relative.replace('/', '-')}"
            for name in ("experiments/encoding.py", "pipeline/preprocess.py", "docs/FEATURE_CONTRACT_V2.md",
                         "core/features.py", "experiments/features.py", pkg.FROZEN_RECORD):
                (root / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ROOT / name, root / name)
            with (root / relative).open("ab") as handle:
                handle.write(b"\n")
            self.refused("changed", self.home / "package", root=root)

    # ---- category semantics --------------------------------------------------------------

    def test_unknown_and_missing_categories_keep_their_training_meaning(self):
        verified = self.build()
        vocabulary = verified.encoder.vocabularies["ProductCD"]
        learned = sorted(vocabulary.codes)
        self.assertEqual(list(range(1, len(learned) + 1)), [vocabulary.codes[v] for v in learned])
        rows = batch_n3_features([payment(1, DAY, "10"), payment(2, DAY + 1, "10")])
        column = N3_INPUTS.index("ProductCD")
        cases = {None: 0, "": 0, "   ": 0, learned[0]: 1, f"  {learned[0]} ": 1,
                 "NEVER-SEEN": len(learned) + 1, "w": len(learned) + 1}
        vectors = [{**rows[0], "ProductCD": value} for value in cases]
        matrix = verified.encode(vectors)
        self.assertEqual(list(cases.values()), matrix[:, column].astype(int).tolist())
        self.assertEqual([vocabulary.code(_text(v)) for v in cases], matrix[:, column].astype(int).tolist())
        for name in CATEGORY_INPUTS:
            self.assertEqual(0, verified.encode([{**rows[0], name: None}])[0, N3_INPUTS.index(name)])
        numeric = N3_INPUTS.index("TransactionAmt")
        self.assertTrue(np.isnan(verified.encode([{**rows[0], "TransactionAmt": None}])[0, numeric]))
        self.assertEqual(np.float32, matrix.dtype)
        self.assertEqual((len(cases), 38), matrix.shape)
        with self.assertRaisesRegex(ValueError, "38 inputs in order"):
            verified.encode([{**rows[0], "card1": "1001"}])
        with self.assertRaisesRegex(ValueError, "38 columns"):
            verified.predict(np.zeros((1, 37), np.float32))

    def test_duplicate_or_malformed_codes_are_refused(self):
        base = json.loads((self.fit / "encoder.json").read_text())

        def vocab(m, name="ProductCD"):
            return m["vocabularies"][name]

        def add(m, text, code, count=1):
            vocab(m)["codes"][text] = code
            vocab(m)["counts"][text] = count
            vocab(m)["known_rows"] += count

        cases = {
            "1 to n": lambda m: add(m, "Z", 1),
            "1 to n ": lambda m: add(m, "Z", 0),
            "1 to n  ": lambda m: add(m, "Z", 9),
            "whole number": lambda m: add(m, "Z", True),
            "whole number ": lambda m: add(m, "Z", "3"),
            "trimmed": lambda m: add(m, " Z", 3),
            "trimmed ": lambda m: add(m, "", 3),
            "count of at least 1": lambda m: add(m, "Z", 3, 0),
            "count of at least 1 ": lambda m: vocab(m)["counts"].update(EXTRA=1),
            "does not add up": lambda m: vocab(m).update(known_rows=vocab(m)["known_rows"] + 1),
            "never groups": lambda m: vocab(m).update(grouped=True),
            "missing or unexpected parts": lambda m: vocab(m).pop("counts"),
            "exactly the 10": lambda m: m["vocabularies"].pop("card4"),
            "exactly the 10 ": lambda m: m["vocabularies"].update(card1=vocab(m)),
            "38 inputs in order": lambda m: m["names"].reverse(),
            "38 inputs in order ": lambda m: m["categorical"].pop(),
            "38 inputs in order  ": lambda m: m["released_fields"].insert(0, "card1"),
            "unexpected parts": lambda m: m.update(preprocessor=None),
            "must be tables": lambda m: vocab(m).update(codes=[]),
        }
        for pattern, change in cases.items():
            saved = json.loads(json.dumps(base))
            change(saved)
            with self.assertRaisesRegex(pkg.PackageRefused, pattern.strip(), msg=pattern):
                pkg.decode_encoder(pkg.canonical_json(saved))
        raw = pkg.canonical_json(base).decode()
        for text in (raw.replace('"grouped": false', '"grouped": false,\n      "grouped": false', 1),
                     raw.replace('"known_rows": ', '"known_rows": 1.0, "x": ', 1), "{", "\ufeff" + raw):
            with self.assertRaises(pkg.PackageRefused, msg=text[:40]):
                pkg.decode_encoder(text.encode())
        # A malformed file is refused before any hash of its meaning is compared.
        package = self.home / "package"
        self.build()
        broken = json.loads(json.dumps(base))
        add(broken, "Z", 1)
        (package / "encoder.json").write_bytes(pkg.canonical_json(broken))
        tampered = self.restamp(package, replace(self.expected, encoder_sha256=sha(package / "encoder.json")))
        with patch.object(pkg.FittedEncoder, "describe", side_effect=AssertionError("compared too early")):
            self.refused("1 to n", package, tampered)

    # ---- closure checks: verified bytes are the loaded bytes -------------------------------

    def test_lightgbm_reads_exactly_the_bytes_that_were_verified(self):
        import lightgbm

        self.build()
        seen = []
        real = lightgbm.Booster

        def watching(*args, model_str=None, **kwargs):
            seen.append(model_str)
            return real(*args, model_str=model_str, **kwargs)

        with patch("lightgbm.Booster", watching):
            pkg.verify_package(self.home / "package", self.expected)
        self.assertEqual(1, len(seen))
        self.assertEqual(self.expected.model_sha256, hashlib.sha256(seen[0].encode("utf-8")).hexdigest())

    def test_files_swapped_during_verification_cannot_reach_the_loaded_model(self):
        self.build()
        package = self.home / "package"

        def swap():
            # Runs after the hashes passed and before LightGBM loads: replace both files on disk.
            shutil.copy(self.fit_b / "model.txt", package / "model.txt")
            shutil.copy(self.fit_b / "encoder.json", package / "encoder.json")

        with patch.object(pkg, "_check_runtime", side_effect=swap):
            verified = pkg.verify_package(package, self.expected)
        self.assertEqual(sha(self.fit_b / "model.txt"), sha(package / "model.txt"))  # The disk did change.
        original = pkg.decode_encoder((self.fit / "encoder.json").read_bytes())
        self.assertEqual(original, verified.encoder)
        import lightgbm

        reference = lightgbm.Booster(model_str=(self.fit / "model.txt").read_text(encoding="utf-8"))
        matrix = np.random.default_rng(1).normal(size=(50, 38)).astype(np.float32)
        matrix[:, list(original.categorical)] = 1
        self.assertEqual(reference.predict(matrix).tobytes(), verified.booster.predict(matrix).tobytes())
        # Checking the folder again now refuses it.
        self.refused("is not the expected one", package)

    # ---- closure checks: order and category meaning against the research encoder -----------

    def test_order_and_category_meaning_equal_the_research_encoder(self):
        from experiments.encoding import fit_encoder
        from experiments.features import FAMILIES

        verified = self.build()
        training = list(source.stream_payments(self.plan.training_directory, self.plan.training))
        research = fit_encoder("native", build_table(training), np.arange(len(training)), tuple(FAMILIES),
                               without_inputs=("card1",))
        self.assertEqual(N3_INPUTS, research.names)
        self.assertEqual(research.names, verified.encoder.names)
        self.assertEqual(research.categorical, verified.encoder.categorical)
        self.assertEqual(research.released_fields, verified.encoder.released_fields)
        self.assertEqual(research.recent_names, verified.encoder.recent_names)
        self.assertEqual(research.vocabularies, verified.encoder.vocabularies)
        # Later payments with unseen, blank, padded and missing values, through both paths.
        last = int(training[-1]["TransactionDT"])
        odd = [payment(99_001, last + 10, "12", ProductCD="Z", addr1="999", P_emaildomain=""),
               payment(99_002, last + 10, "", ProductCD=" W ", card4="", addr2="  "),
               payment(99_003, last + 20, "7.5", card2="never", R_emaildomain="new.test")]
        everything = [*training, *odd]
        table = build_table(everything)
        rows = np.arange(len(training), len(everything))
        expected = research.transform(table, rows).values
        vectors = dict(zip((int(r["TransactionID"]) for r in everything), batch_n3_features(everything)))
        product = verified.encode([vectors[int(i)] for i in table.ids[rows]])
        self.assertEqual(expected.tobytes(), product.tobytes())
        product_code = product[:, N3_INPUTS.index("ProductCD")].astype(int).tolist()
        known = verified.encoder.vocabularies["ProductCD"]
        self.assertEqual([len(known.codes) + 1, known.codes["W"], known.codes["W"]], product_code)
        self.assertEqual(0, product[1, N3_INPUTS.index("card4")])
        self.assertTrue(np.isnan(product[1, N3_INPUTS.index("TransactionAmt")]))

    # ---- A0 ------------------------------------------------------------------------------

    def test_a0_files_and_loading_are_untouched(self):
        from api.model_runtime import FrozenModelRuntime

        frozen = json.loads((M4 / "m4b_frozen.json").read_text(encoding="utf-8"))["identity"]["code_sha256"]
        for name in ("core/features.py", "core/review_policy.py", "core/rules.py", "core/demo_scorer.py",
                     "core/explanations.py", "pipeline/preprocess.py", "pipeline/train_lightgbm.py"):
            self.assertEqual(frozen[name], sha(ROOT / name), name)
        self.build()
        with self.assertRaises(FileNotFoundError):
            FrozenModelRuntime(self.home / "package", repository_root=ROOT)
        a0 = self.home / "a0"
        a0.mkdir()
        for name in ("lightgbm_selected.joblib", "full_preprocessor.joblib", "training_manifest.json"):
            (a0 / name).write_bytes(b"not a model")
        self.refused("missing files", a0)
        self.refused("missing files", a0, pkg.APPROVED_N3)


class LocalProcedureTests(TestCase):
    """scripts/n3_package.py, on invented files. Its real run belongs to the owner's computer."""

    @classmethod
    def setUpClass(cls):
        fits = SyntheticFits.get()
        cls.plan, cls.fit = fits.plan_a, fits.plan_a.work / "fit-1"

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)

    def run_script(self, *arguments):
        output = io.StringIO()
        with redirect_stdout(output):
            code = n3_script.main(arguments)
        return code, output.getvalue()

    def test_the_score_check_reproduces_m4b_scores_and_notices_a_difference(self):
        verified = pkg.build_package(self.fit, self.home / "package", expect_for(self.fit))
        meta = json.loads((self.plan.work / "score-n3-1/meta.json").read_text())
        training = list(source.stream_payments(self.plan.training_directory, self.plan.training))
        later = m4b._payments(self.plan)
        wanted = dict(scores_digest=meta["score_sha256"], scores_sha256=meta["files_sha256"]["scores.f8"],
                      raw_sha256=meta["files_sha256"]["raw.f8"])
        result = n3_script.check_scores(verified, training, later, FIRST, LAST, **wanted)
        self.assertTrue(result["same"], result)
        self.assertEqual(self.plan.scored_rows, result["rows"])
        wrong = n3_script.check_scores(verified, training, later, FIRST, LAST - 1, **wanted)
        self.assertFalse(wrong["same"])

    def test_the_script_refuses_anything_but_the_approved_files(self):
        code, output = self.run_script("package", "--fit", str(self.fit), "--package", str(self.home / "n3"))
        self.assertEqual((1, False), (code, (self.home / "n3").exists()))
        self.assertIn("REFUSED the model file is not the expected one", output)
        pkg.build_package(self.fit, self.home / "synthetic", expect_for(self.fit))
        for step in ("verify", "check-scores"):
            code, output = self.run_script(step, "--package", str(self.home / "synthetic"))
            self.assertEqual(1, code)
            self.assertIn("REFUSED", output)
            self.assertNotIn("PASS", output)
        code, output = self.run_script("verify", "--package", str(self.home / "nowhere"))
        self.assertEqual((1, "REFUSED nowhere does not exist\n"), (code, output))
        code, output = self.run_script("verify", "--fit", "fit-9")
        self.assertEqual(1, code)


class LocalCommandTests(TestCase):
    """The three documented commands, end to end, with invented files standing in for N3."""

    @classmethod
    def setUpClass(cls):
        fits = SyntheticFits.get()
        cls.plan, cls.fit = fits.plan_a, fits.plan_a.work / "fit-1"

    def test_package_verify_and_check_scores_run_end_to_end(self):
        stand_in = expect_for(self.fit)
        meta = json.loads((self.plan.work / "score-n3-1/meta.json").read_text())

        def scores(verified):
            training = list(source.stream_payments(self.plan.training_directory, self.plan.training))
            return n3_script.check_scores(
                verified, training, m4b._payments(self.plan), FIRST, LAST,
                scores_digest=meta["score_sha256"], scores_sha256=meta["files_sha256"]["scores.f8"],
                raw_sha256=meta["files_sha256"]["raw.f8"])

        with tempfile.TemporaryDirectory() as folder, \
                patch.object(n3_script.pkg, "approved_n3", return_value=stand_in), \
                patch.object(n3_script, "_real_scores", side_effect=scores):
            package = str(Path(folder) / "n3")
            for step in ("package", "verify", "check-scores"):
                output = io.StringIO()
                with redirect_stdout(output):
                    code = n3_script.main([step, "--fit", str(self.fit), "--package", package])
                self.assertEqual(0, code, output.getvalue())
                self.assertTrue(output.getvalue().startswith("PASS"), output.getvalue())
            self.assertIn(f"PASS {self.plan.scored_rows} scored payments", output.getvalue())

    def test_the_command_line_runs_from_a_clean_process(self):
        with tempfile.TemporaryDirectory() as folder:
            run = subprocess.run([sys.executable, str(ROOT / "scripts/n3_package.py"), "verify", "--package",
                                  str(Path(folder) / "missing")], capture_output=True, text=True, cwd=folder,
                                 timeout=120)
        self.assertEqual(1, run.returncode, run.stderr)
        self.assertEqual("REFUSED missing does not exist\n", run.stdout)


class ApprovedPackageTests(TestCase):
    """Runs only where the owner's private M4B files exist. Never in the cloud."""

    @requires_private(REAL_FIT / "model.txt", REAL_FIT / "encoder.json", REAL_FIT / "meta.json")
    def test_the_real_n3_files_package_and_verify_as_the_approved_model(self):
        with tempfile.TemporaryDirectory() as folder:
            verified = pkg.build_package(REAL_FIT, Path(folder) / "n3", pkg.APPROVED_N3)
            self.assertTrue(verified.approved)
            self.assertEqual(pkg.N3_MODEL_SHA256, sha(Path(folder) / "n3/model.txt"))
            self.assertEqual(pkg.N3_ENCODER_SHA256, sha(Path(folder) / "n3/encoder.json"))
            self.assertEqual(verified.manifest_sha256, pkg.verify_package(
                Path(folder) / "n3", pkg.APPROVED_N3).manifest_sha256)
            self.assertEqual(pkg.N3_TREES, verified.booster.num_trees())
