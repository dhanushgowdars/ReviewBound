"""B1.2: a versioned, hash-checked package for the N3 model and its category codes.

A package is a folder with exactly three files:

  manifest.json   what the package claims to be, in one canonical JSON form
  model.txt       the LightGBM model as text, byte for byte as M4B saved it
  encoder.json    the category codes, byte for byte as M4B saved them

The manifest is never trusted on its own. `verify_package` rebuilds the only manifest the caller's
`Expected` allows and refuses any other bytes, then checks every file against hashes that come from
the caller, never from the package. For the approved N3 model those hashes are fixed in this file
and must also agree with the committed, hash-pinned M4B record. A synthetic test package carries
its own kind and name, so it can never pass as the approved model, and the approved model's hashes
can never be given to a synthetic expectation.

Category codes are read with the research classes M4B used (`experiments.encoding`), after a
strict check of their structure, so a code means exactly what it meant in training: missing is 0,
each value learned from training payments has the code of its place in sorted order, and any other
value has the next free code. The model text is checked against the codes before LightGBM reads
it, and LightGBM reads it last.

Nothing here activates N3, and nothing in the product loads a package yet (that is B1.3).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from hashlib import sha256
import importlib.metadata
import json
import os
from pathlib import Path
import platform
import stat
import tempfile

import numpy as np

from core.n3_features import (
    CATEGORY_INPUTS, FEATURE_VERSION, N3_INPUTS, NUMERIC_INPUTS, RELEASED_CATEGORY_INPUTS,
    RELEASED_NUMERIC_INPUTS, BEHAVIOUR_INPUTS, numeric_matrix, verify_sources,
)
from experiments.encoding import FittedEncoder, _text, _Vocabulary


PACKAGE_FORMAT = "reviewbound-model-package"
MANIFEST_VERSION = 1
SUPPORTED_MANIFEST_VERSIONS = (1,)
MANIFEST_FILE, MODEL_FILE, ENCODER_FILE, META_FILE = "manifest.json", "model.txt", "encoder.json", "meta.json"
PACKAGE_FILES = frozenset({MANIFEST_FILE, MODEL_FILE, ENCODER_FILE})
FIT_FILES = frozenset({MODEL_FILE, ENCODER_FILE, META_FILE})  # One M4B fit folder, as M4B wrote it.
APPROVED, SYNTHETIC = "approved", "synthetic"
SYNTHETIC_PREFIX = "SYNTHETIC-"
SYNTHETIC_NOTICE = "Synthetic test fixture. It is not the approved N3 model and must never score a payment."
MAX_BYTES = {MANIFEST_FILE: 1 << 20, MODEL_FILE: 128 << 20, ENCODER_FILE: 32 << 20, META_FILE: 1 << 20}
PREDICT_THREADS = 4  # M4B scored with 4 threads.

# What the model needs at run time. The scores were confirmed with exactly these versions.
RUNTIME = {"python": "3.14", "lightgbm": "4.6.0", "numpy": "2.5.5", "predict_threads": PREDICT_THREADS}

# How every input becomes a model column. Fixed by the research encoder M4B used, and repeated in
# every manifest so that a reader of the package does not need the code to know it.
SEMANTICS = {
    "column_order": "inputs, exactly as listed",
    "matrix_dtype": "float32",
    "numeric_missing": "NaN; a missing number is never zero",
    "category_text": "trimmed text; empty or missing text is missing",
    "category_missing_code": 0,
    "category_learned_codes": "1 to n, in sorted order of the values seen in training payments",
    "category_unseen_code": "n + 1, one shared code for every value not seen in training",
    "category_codes_learned_from": "training payments only, without labels",
    "raw_card1": "never an input; it only groups earlier payments",
}

FEATURE_CONTRACT = {
    "version": FEATURE_VERSION,
    "document": "docs/FEATURE_CONTRACT_V2.md",
    "sha256": "1b293cabc9be39f1a8057af822d255b2f753fa8dd782ed030c7472fe21781f4c",
}
# Research code that defines what a code means. Both equal the hashes in the frozen M4B record.
ENCODING_SOURCES_SHA256 = {
    "experiments/encoding.py": "71328a16856c0da558d799fd52e7185e010a378423f2010639ccc25ae9bd9fbe",
    "pipeline/preprocess.py": "98a22b5b0449c7354c4003e6f427ce621707e5e2396653527c3c2e0cee7c0387",
}

# ---- the approved N3 model, fixed here and never taken from a package -----------------------

FROZEN_RECORD = "docs/research/m4-model-selection/m4b_frozen.json"
FROZEN_RECORD_SHA256 = "d2b5af4e06e935998b8495201e1c0a3a181506448f8fdbe0b47f5d530ea59030"  # inventory.json
PROTOCOL_SHA256 = "da68c5d4598e4e40ad6340d805d999a365caf1f16d74c00b224504e21794d6c3"
M4B_COMMIT = "4945350"
N3_SETUP_SHA256 = "56489a0878386536395e92fbc3388ba2cc8d809a9945b02c5b1556bf0fe07b13"
N3_MODEL_SHA256 = "fdfd59994809679aba41e87d6b249b9b2aa117027ec7914782957e192ce9ce53"
N3_ENCODER_SHA256 = "d4d10855b756e84e4d16114fc77fb3c41cdd8bc11b07072f876eda99ffed53a2"
N3_ENCODER_CONTENT_SHA256 = "550d0c63701b374298670aab272e26e95b71a600acc690fa71172174239bfa7f"
N3_FIT_META_SHA256 = {
    "fit-1": "f5a3634ce82ba9cab5221134e41bf946295270e89e3e9cfe362802d589f7bb68",
    "fit-2": "5b3861e84922536f7d845725d82cc7c3efc2729b8627ad9001218bcc089e8a4b",
}
N3_NAME, N3_VERSION, N3_TREES = "N3", "n3-lightgbm-4.6.0-626", 626


class PackageRefused(ValueError):
    """The package, or the files offered for one, may not be used. Nothing was loaded."""


@dataclass(frozen=True)
class Expected:
    """What the caller independently approves. Every manifest field is derived from this."""

    kind: str
    name: str
    version: str
    model_sha256: str
    encoder_sha256: str
    encoder_content_sha256: str
    trees: int
    setup_sha256: str
    fit: str
    fit_meta_sha256: str
    provenance: Mapping[str, str] = field(default_factory=dict)

    def __post_init__(self) -> None:
        hashes = (self.model_sha256, self.encoder_sha256, self.encoder_content_sha256,
                  self.setup_sha256, self.fit_meta_sha256)
        if not all(_is_sha256(value) for value in hashes):
            raise ValueError("every expected hash must be 64 lower-case hex digits")
        if isinstance(self.trees, bool) or not isinstance(self.trees, int) or self.trees < 1:
            raise ValueError("trees must be a positive whole number")
        if self.kind == APPROVED:
            approved = _approved_fields(self.fit) if self.fit in N3_FIT_META_SHA256 else None
            if approved is None or {name: getattr(self, name) for name in approved} != approved:
                raise ValueError("an approved expectation must be exactly the approved N3 model")
        elif self.kind == SYNTHETIC:
            if not self.name.startswith(SYNTHETIC_PREFIX) or not self.version.startswith("synthetic-"):
                raise ValueError("a synthetic package needs a SYNTHETIC- name and a synthetic- version")
            if {self.model_sha256, self.encoder_sha256, self.encoder_content_sha256} & {
                    N3_MODEL_SHA256, N3_ENCODER_SHA256, N3_ENCODER_CONTENT_SHA256}:
                raise ValueError("the approved N3 files cannot be packaged as a synthetic fixture")
            if self.provenance:
                raise ValueError("a synthetic package claims no research provenance")
        else:
            raise ValueError(f"unknown package kind: {self.kind!r}")

    def manifest(self) -> dict[str, object]:
        """The one manifest this expectation allows."""
        provenance = {"fit": self.fit, "fit_meta_sha256": self.fit_meta_sha256,
                      "setup_sha256": self.setup_sha256, **self.provenance}
        manifest = {
            "format": PACKAGE_FORMAT,
            "manifest_version": MANIFEST_VERSION,
            "kind": self.kind,
            "model": {"name": self.name, "version": self.version, "library": "lightgbm",
                      "format": "lightgbm-text", "trees": self.trees,
                      "encoder_content_sha256": self.encoder_content_sha256},
            "feature_contract": dict(FEATURE_CONTRACT),
            "inputs": list(N3_INPUTS),
            "categorical_inputs": list(CATEGORY_INPUTS),
            "files": {MODEL_FILE: self.model_sha256, ENCODER_FILE: self.encoder_sha256},
            "runtime": dict(RUNTIME),
            "semantics": dict(SEMANTICS),
            "provenance": provenance,
        }
        if self.kind == SYNTHETIC:
            manifest["notice"] = SYNTHETIC_NOTICE
        return manifest


def _approved_fields(fit: str) -> dict[str, object]:
    return dict(kind=APPROVED, name=N3_NAME, version=N3_VERSION, model_sha256=N3_MODEL_SHA256,
                encoder_sha256=N3_ENCODER_SHA256, encoder_content_sha256=N3_ENCODER_CONTENT_SHA256,
                trees=N3_TREES, setup_sha256=N3_SETUP_SHA256, fit=fit,
                fit_meta_sha256=N3_FIT_META_SHA256[fit],
                provenance={"frozen_record": FROZEN_RECORD, "frozen_record_sha256": FROZEN_RECORD_SHA256,
                            "protocol_sha256": PROTOCOL_SHA256, "m4b_commit": M4B_COMMIT})


def approved_n3(fit: str = "fit-1") -> Expected:
    """The approved N3 model (D-012, N3_AMENDMENTS.md section 2). fit-1 and fit-2 hold the same files."""
    if fit not in N3_FIT_META_SHA256:
        raise ValueError("the approved N3 model comes from fit-1 or fit-2 of M4B")
    return Expected(**_approved_fields(fit))



def synthetic_expectation(*, model_sha256: str, encoder_sha256: str, encoder_content_sha256: str,
                          trees: int, setup_sha256: str, fit_meta_sha256: str, fit: str = "fit-1",
                          name: str = "SYNTHETIC-N3-FIXTURE", version: str = "synthetic-1") -> Expected:
    """An expectation for invented test files. It can never describe the approved model."""
    return Expected(SYNTHETIC, name, version, model_sha256, encoder_sha256, encoder_content_sha256,
                    trees, setup_sha256, fit, fit_meta_sha256)


# ---- verified package ------------------------------------------------------------------------

@dataclass(frozen=True)
class VerifiedPackage:
    """A package whose every byte passed. Only `verify_package` makes one."""

    kind: str
    name: str
    version: str
    manifest_sha256: str
    model_sha256: str
    encoder_sha256: str
    encoder: FittedEncoder
    booster: object  # lightgbm.Booster, created from the verified bytes

    @property
    def approved(self) -> bool:
        return self.kind == APPROVED

    @property
    def label(self) -> str:
        return f"{self.name} {self.version}" if self.approved else f"{self.name} ({SYNTHETIC_NOTICE})"

    def encode(self, vectors: Sequence[Mapping[str, object]]) -> np.ndarray:
        """The model matrix for B1.1 vectors: 38 float32 columns, codes from the saved table."""
        numbers = numeric_matrix(vectors)  # Also refuses a vector without the 38 inputs in order.
        values = np.empty((len(vectors), len(N3_INPUTS)), dtype=np.float32)
        position = {name: i for i, name in enumerate(N3_INPUTS)}
        for column, name in enumerate(NUMERIC_INPUTS):
            values[:, position[name]] = numbers[:, column]
        for name in CATEGORY_INPUTS:
            vocabulary = self.encoder.vocabularies[name]
            values[:, position[name]] = [vocabulary.code(_text(vector[name])) for vector in vectors]
        return values

    def predict(self, matrix: np.ndarray, *, raw_score: bool = False) -> np.ndarray:
        matrix = np.asarray(matrix)
        if matrix.ndim != 2 or matrix.shape[1] != len(N3_INPUTS):
            raise ValueError("an N3 matrix has exactly 38 columns")
        return np.asarray(self.booster.predict(matrix, raw_score=raw_score,
                                               num_threads=PREDICT_THREADS), dtype=float)

    def score(self, vectors: Sequence[Mapping[str, object]]) -> np.ndarray:
        return self.predict(self.encode(vectors))


def verify_package(directory: Path, expected: Expected, *, root: Path | None = None) -> VerifiedPackage:
    """Check everything, then load. Any failure raises PackageRefused before LightGBM reads a byte."""
    _check_expected(expected)
    root = _root(root)
    files = _read_folder(Path(directory), PACKAGE_FILES)
    manifest_bytes = files[MANIFEST_FILE]
    _check_manifest(manifest_bytes, expected)
    _check_file_hashes(files, expected)
    _check_runtime()
    _check_sources(root)
    if expected.kind == APPROVED:
        check_approved_record(root)
    encoder = decode_encoder(files[ENCODER_FILE])
    if encoder.describe()["sha256"] != expected.encoder_content_sha256:
        raise PackageRefused("the category codes are not the approved ones")
    text = _model_text(files[MODEL_FILE])
    check_model_matches_encoder(text, encoder, expected.trees)
    booster = _load_booster(text, expected.trees)  # Deserialization is deliberately last.
    return VerifiedPackage(expected.kind, expected.name, expected.version,
                           sha256(manifest_bytes).hexdigest(), expected.model_sha256,
                           expected.encoder_sha256, encoder, booster)


def build_package(fit_directory: Path, destination: Path, expected: Expected, *,
                  root: Path | None = None) -> VerifiedPackage:
    """Package one M4B fit folder. Writes the whole package or nothing, and never overwrites.

    The model and codes are copied byte for byte. The finished folder is verified completely
    before it is moved into place with one rename.
    """
    _check_expected(expected)
    root = _root(root)
    destination = _check_destination(Path(destination), root)
    files = _read_folder(Path(fit_directory), FIT_FILES)
    _check_file_hashes(files, expected)
    if sha256(files[META_FILE]).hexdigest() != expected.fit_meta_sha256:
        raise PackageRefused("the fit record is not the expected one")
    encoder = decode_encoder(files[ENCODER_FILE])
    _check_fit_record(files, encoder, expected)
    check_model_matches_encoder(_model_text(files[MODEL_FILE]), encoder, expected.trees)
    package = {MODEL_FILE: files[MODEL_FILE], ENCODER_FILE: files[ENCODER_FILE],
               MANIFEST_FILE: canonical_json(expected.manifest())}
    with tempfile.TemporaryDirectory(dir=destination.parent, prefix=".n3-package-") as temporary:
        building = Path(temporary) / "package"
        building.mkdir()
        for name in sorted(package):
            _write(building / name, package[name])
        verified = verify_package(building, expected, root=root)
        if os.path.lexists(destination):
            raise PackageRefused("the destination already exists; nothing was overwritten")
        os.rename(building, destination)
    _sync_directory(destination.parent)
    return verified


# ---- the approved record ---------------------------------------------------------------------

def check_approved_record(root: Path | None = None) -> None:
    """The constants above must agree with the committed, hash-pinned M4B record."""
    path = _root(root) / FROZEN_RECORD
    data = path.read_bytes()
    if sha256(data).hexdigest() != FROZEN_RECORD_SHA256:
        raise PackageRefused("the frozen M4B record changed")
    frozen = json.loads(data)
    artifacts, identity, n3 = frozen["artifacts"], frozen["identity"], frozen["n3"]
    agreed = (
        all(artifacts[f"{fit}/model.txt"] == N3_MODEL_SHA256 and artifacts[f"{fit}/encoder.json"]
            == N3_ENCODER_SHA256 and artifacts[f"{fit}/meta.json"] == N3_FIT_META_SHA256[fit]
            for fit in N3_FIT_META_SHA256)
        and identity["setup_sha256"] == N3_SETUP_SHA256
        and identity["protocol_sha256"] == PROTOCOL_SHA256
        and identity["software"]["lightgbm"] == RUNTIME["lightgbm"]
        and identity["software"]["numpy"] == RUNTIME["numpy"]
        and identity["software"]["python"].startswith(RUNTIME["python"] + ".")
        and all(identity["code_sha256"][name] == value for name, value in ENCODING_SOURCES_SHA256.items())
        and tuple(n3["inputs"]) == N3_INPUTS
        and n3["encoder"] == N3_ENCODER_CONTENT_SHA256
        and frozen["passed"] is True)
    if not agreed:
        raise PackageRefused("the approved N3 values disagree with the frozen M4B record")


# ---- category codes --------------------------------------------------------------------------

ENCODER_KEYS = {"released_fields", "recent_names", "names", "categorical", "vocabularies"}
VOCABULARY_KEYS = {"codes", "counts", "known_rows", "grouped"}


def canonical_json(value: object) -> bytes:
    """The one JSON form M4B wrote (experiments.m4b._json)."""
    return (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def decode_encoder(data: bytes) -> FittedEncoder:
    """Read N3 category codes, refusing anything M4B could not have written for N3."""
    saved = _strict_json(data, "the category codes")
    if not isinstance(saved, dict) or set(saved) != ENCODER_KEYS:
        raise PackageRefused("the category codes have missing or unexpected parts")
    released = RELEASED_NUMERIC_INPUTS + RELEASED_CATEGORY_INPUTS
    categorical = [N3_INPUTS.index(name) for name in CATEGORY_INPUTS]
    if (saved["names"] != list(N3_INPUTS) or saved["released_fields"] != list(released)
            or saved["recent_names"] != list(BEHAVIOUR_INPUTS) or saved["categorical"] != categorical):
        raise PackageRefused("the category codes do not have the exact 38 inputs in order")
    vocabularies = saved["vocabularies"]
    if not isinstance(vocabularies, dict) or set(vocabularies) != set(CATEGORY_INPUTS):
        raise PackageRefused("the category codes must cover exactly the 10 category inputs")
    learned = {name: _vocabulary(name, value) for name, value in vocabularies.items()}
    return FittedEncoder("native", tuple(saved["released_fields"]), tuple(saved["recent_names"]),
                         tuple(saved["names"]), tuple(saved["categorical"]), None, learned)


def _vocabulary(name: str, value: object) -> _Vocabulary:
    if not isinstance(value, dict) or set(value) != VOCABULARY_KEYS:
        raise PackageRefused(f"{name}: the code table has missing or unexpected parts")
    codes, counts, known, grouped = (value[key] for key in ("codes", "counts", "known_rows", "grouped"))
    if grouped is not False:
        raise PackageRefused(f"{name}: N3 never groups rare values")
    if not isinstance(codes, dict) or not isinstance(counts, dict):
        raise PackageRefused(f"{name}: codes and counts must be tables")
    if not all(isinstance(text, str) and text and text == text.strip() for text in codes):
        raise PackageRefused(f"{name}: a learned value must be non-empty trimmed text")
    if not all(_whole(code) for code in codes.values()):
        raise PackageRefused(f"{name}: every code must be a whole number")
    if sorted(codes.values()) != list(range(1, len(codes) + 1)):
        raise PackageRefused(f"{name}: codes must be 1 to n with none repeated or missing")
    if [codes[text] for text in sorted(codes)] != list(range(1, len(codes) + 1)):
        raise PackageRefused(f"{name}: codes are not in the sorted order training gave them")
    if set(counts) != set(codes) or not all(_whole(n) and n >= 1 for n in counts.values()):
        raise PackageRefused(f"{name}: every learned value needs a training count of at least 1")
    if not _whole(known) or known != sum(counts.values()):
        raise PackageRefused(f"{name}: the known row total does not add up")
    return _Vocabulary(dict(codes), dict(counts), known, False)


# ---- model text ------------------------------------------------------------------------------

def check_model_matches_encoder(text: str, encoder: FittedEncoder, trees: int) -> None:
    """The model must expect exactly these columns and these codes, before LightGBM reads it."""
    header: dict[str, str] = {}
    for line in text.split("\n"):
        if line.startswith("Tree=") or not line:
            break
        key, separator, value = line.partition("=")
        if separator:
            header[key] = value
    settings = dict(line[1:-1].split(": ", 1) for line in text.split("\n")
                    if line.startswith("[") and line.endswith("]") and ": " in line)
    count = len(encoder.names)
    if (not text.startswith("tree\nversion=v4\n") or header.get("num_class") != "1"
            or header.get("num_tree_per_iteration") != "1"
            or not header.get("objective", "").startswith("binary")
            or settings.get("objective") != "binary"):
        raise PackageRefused("the model is not a LightGBM 4 binary model saved as text")
    if header.get("max_feature_idx") != str(count - 1):
        raise PackageRefused("the model and the category codes disagree on the number of inputs")
    if settings.get("categorical_feature", "") != ",".join(map(str, encoder.categorical)):
        raise PackageRefused("the model and the category codes disagree on which inputs are categories")
    if settings.get("num_iterations") != str(trees) or sum(
            line.startswith("Tree=") for line in text.split("\n")) != trees or "\nend of trees\n" not in text:
        raise PackageRefused("the model does not have the expected number of trees")
    infos = header.get("feature_infos", "").split(" ")
    if len(infos) != count:
        raise PackageRefused("the model and the category codes disagree on the number of inputs")
    for column, info in enumerate(infos):
        name = encoder.names[column]
        if column in encoder.categorical:
            highest = len(encoder.vocabularies[name].codes)
            if info != "none" and not all(_code_text(part, highest) for part in info.split(":")):
                raise PackageRefused(f"the model uses a {name} code the category codes do not have")
        elif info != "none" and not (info.startswith("[") and info.endswith("]") and ":" in info):
            raise PackageRefused(f"the model treats the number {name} as a category")


def _code_text(part: str, highest: int) -> bool:
    try:
        return -1 <= int(part) <= highest and part == str(int(part))
    except ValueError:
        return False


def _model_text(data: bytes) -> str:
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as error:
        raise PackageRefused("the model text is not UTF-8") from error


def _load_booster(text: str, trees: int):
    import lightgbm

    booster = lightgbm.Booster(model_str=text)
    if booster.num_trees() != trees or booster.num_feature() != len(N3_INPUTS):
        raise PackageRefused("LightGBM read a different model than the text describes")
    return booster


# ---- checks ----------------------------------------------------------------------------------

def _check_expected(expected: Expected) -> None:
    if not isinstance(expected, Expected):
        raise TypeError("pass an Expected, such as APPROVED_N3 or a synthetic_expectation")
    Expected.__post_init__(expected)  # A hand-made copy is checked again.


def _check_manifest(data: bytes, expected: Expected) -> None:
    manifest = _strict_json(data, "the manifest")
    if not isinstance(manifest, dict):
        raise PackageRefused("the manifest must be a JSON object")
    if manifest.get("format") != PACKAGE_FORMAT:
        raise PackageRefused("this is not a ReviewBound model package")
    if manifest.get("manifest_version") not in SUPPORTED_MANIFEST_VERSIONS or isinstance(
            manifest.get("manifest_version"), bool):
        raise PackageRefused(f"unsupported manifest version: {manifest.get('manifest_version')!r}")
    files = manifest.get("files")
    if not isinstance(files, dict) or any(not _safe_name(name) for name in files):
        raise PackageRefused("the manifest names an unsafe file path")
    if manifest.get("kind") != expected.kind:
        if expected.kind == APPROVED:
            raise PackageRefused("a synthetic or unknown package is not the approved N3 model")
        raise PackageRefused("only a synthetic package may be verified as a synthetic fixture")
    wanted = expected.manifest()
    for key in ("feature_contract", "inputs", "categorical_inputs", "runtime", "semantics"):
        if manifest.get(key) != wanted[key]:
            raise PackageRefused(f"the manifest's {key.replace('_', ' ')} is not the approved one")
    if manifest != wanted:
        raise PackageRefused("the manifest is not the one the approved expectation allows")
    if data != canonical_json(wanted):
        raise PackageRefused("the manifest is not in its canonical form")


def _check_file_hashes(files: Mapping[str, bytes], expected: Expected) -> None:
    if sha256(files[MODEL_FILE]).hexdigest() != expected.model_sha256:
        raise PackageRefused("the model file is not the expected one")
    if sha256(files[ENCODER_FILE]).hexdigest() != expected.encoder_sha256:
        raise PackageRefused("the category code file is not the expected one")


def _check_fit_record(files: Mapping[str, bytes], encoder: FittedEncoder, expected: Expected) -> None:
    """M4B's own record of the fit must name these exact files and this setup."""
    meta = _strict_json(files[META_FILE], "the fit record", floats=True)
    try:
        agreed = (meta["files_sha256"] == {MODEL_FILE: expected.model_sha256,
                                            ENCODER_FILE: expected.encoder_sha256}
                  and meta["encoder_sha256"] == encoder.describe()["sha256"]
                  and meta["inputs"] == list(N3_INPUTS)
                  and meta["identity"]["setup_sha256"] == expected.setup_sha256)
    except (KeyError, TypeError):
        agreed = False
    if not agreed:
        raise PackageRefused("the fit record does not describe these files")


def _check_runtime() -> None:
    installed = _installed_runtime()
    for name in ("lightgbm", "numpy"):
        if installed[name] != RUNTIME[name]:
            raise PackageRefused(f"N3 needs {name} {RUNTIME[name]}, found {installed[name]}")
    if not installed["python"].startswith(RUNTIME["python"] + "."):
        raise PackageRefused(f"N3 needs Python {RUNTIME['python']}, found {installed['python']}")


def _installed_runtime() -> dict[str, str]:
    return {"python": platform.python_version(),
            **{name: importlib.metadata.version(name) for name in ("lightgbm", "numpy")}}


def _check_sources(root: Path) -> None:
    try:
        verify_sources(root)
    except ValueError as error:
        raise PackageRefused(str(error)) from error
    for relative, wanted in {**ENCODING_SOURCES_SHA256,
                             FEATURE_CONTRACT["document"]: FEATURE_CONTRACT["sha256"]}.items():
        if sha256((root / relative).read_bytes()).hexdigest() != wanted:
            raise PackageRefused(f"a file that defines the N3 inputs or codes changed: {relative}")


# ---- files -----------------------------------------------------------------------------------

def _read_folder(directory: Path, names: frozenset[str]) -> dict[str, bytes]:
    """Exactly these regular files, no links, no extras, each read once."""
    try:
        info = os.lstat(directory)
    except FileNotFoundError as error:
        raise PackageRefused(f"{directory.name} does not exist") from error
    if not stat.S_ISDIR(info.st_mode):
        raise PackageRefused(f"{directory.name} is not a plain folder")
    present = set(os.listdir(directory))
    if missing := sorted(names - present):
        raise PackageRefused(f"missing files: {', '.join(missing)}")
    if extra := sorted(present - names):
        raise PackageRefused(f"unexpected files: {', '.join(extra)}")
    return {name: _read_regular(directory / name, MAX_BYTES[name]) for name in sorted(names)}


def _read_regular(path: Path, limit: int) -> bytes:
    before = os.lstat(path)
    if not stat.S_ISREG(before.st_mode):
        raise PackageRefused(f"{path.name} is not a regular file")
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_BINARY", 0)
    try:
        handle = os.open(path, flags)
    except OSError as error:
        raise PackageRefused(f"{path.name} could not be opened safely") from error
    with os.fdopen(handle, "rb") as stream:
        opened = os.fstat(stream.fileno())
        if (opened.st_dev, opened.st_ino) != (before.st_dev, before.st_ino):
            raise PackageRefused(f"{path.name} changed while it was opened")
        data = stream.read(limit + 1)
    if len(data) > limit:
        raise PackageRefused(f"{path.name} is larger than allowed")
    return data


def _write(path: Path, data: bytes) -> None:
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(path, flags, 0o644), "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())


def _sync_directory(path: Path) -> None:
    if os.name == "nt":
        return
    handle = os.open(path, os.O_RDONLY)
    try:
        os.fsync(handle)
    finally:
        os.close(handle)


def _check_destination(destination: Path, root: Path) -> Path:
    """A new folder outside the repository, or inside one of its ignored private folders."""
    if not destination.name or destination.name in (".", "..") or not _safe_name(destination.name):
        raise PackageRefused("the destination needs a plain folder name")
    parent = destination.parent.resolve()
    if not parent.is_dir():
        raise PackageRefused("the destination's parent folder does not exist")
    target = parent / destination.name
    if os.path.lexists(target):
        raise PackageRefused("the destination already exists; nothing was overwritten")
    repository = root.resolve()
    if target.is_relative_to(repository) and not any(
            target.is_relative_to(repository / private) for private in ("artifacts", "data/processed")):
        raise PackageRefused("inside the repository a package may only go under artifacts/ or data/processed/")
    return target


def _safe_name(name: object) -> bool:
    return (isinstance(name, str) and name not in ("", ".", "..") and "/" not in name
            and "\\" not in name and ":" not in name and "\0" not in name and name == name.strip())


def _strict_json(data: bytes, what: str, *, floats: bool = False) -> object:
    def pairs(items):
        keys = [key for key, _ in items]
        if len(keys) != len(set(keys)):
            raise PackageRefused(f"{what}: a key appears twice")
        return dict(items)

    def refuse(value):
        raise PackageRefused(f"{what}: a value is not allowed: {value}")

    try:
        return json.loads(data.decode("utf-8"), object_pairs_hook=pairs, parse_constant=refuse,
                          **({} if floats else {"parse_float": refuse}))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise PackageRefused(f"{what}: not valid JSON") from error


def _whole(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_sha256(value: object) -> bool:
    return isinstance(value, str) and len(value) == 64 and all(c in "0123456789abcdef" for c in value)


def _root(root: Path | None) -> Path:
    return Path(root) if root is not None else Path(__file__).resolve().parents[1]


APPROVED_N3 = approved_n3()  # Defined last: it is checked with the helpers above.
