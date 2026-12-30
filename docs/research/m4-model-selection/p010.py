"""P-010: prove how the two preprocessor files differ. Reads one released file, writes nothing.

  python docs/research/m4-model-selection/p010.py

The historical file was made by code whose FittedPreprocessor had two stored fields. Later code
added a third, `input_fields`, which pickle writes last. Two edits to a copy in memory must give
the historical file, byte for byte: take that entry out, and correct the 8-byte length of the block
that held it. The expected hash is read from the release records in Git, not from this script.
"""

from hashlib import sha256
from io import BytesIO
import importlib.metadata
import json
from pathlib import Path
import re
import struct
import subprocess
import sys
from types import ModuleType

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline.preprocess import INPUT_FIELDS, FittedPreprocessor  # noqa: E402

PATH = ROOT / "artifacts/p2_t2_lightgbm_full/full_preprocessor.joblib"
MODEL = PATH.with_name("lightgbm_selected.joblib")
MODEL_SHA256 = "0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234"
ORIGINAL_CODE, RELEASE = "4302c1b", "10c026b"  # Before the field existed; Phase 2 freeze.
RECONSTRUCTED = "e093cf2bd4ca0fdbac256d83928f58660438836e9ad94b9e81f7a3dbbbb92cce"
FRAME = b"\x95"  # Pickle: the next 8 bytes are the length of the block that follows.


def without_last_field(data: bytes) -> tuple[bytes, bytes]:
    """Drop the `input_fields` entry and shorten the last block by the same number of bytes."""
    start, end = data.rfind(b"\x8c\x0cinput_fields"), len(data) - 3
    if start < 0 or data[end:] != b"ub.":
        raise ValueError("the file does not end with the expected field")
    frame = next(i for i in range(start, -1, -1) if data[i:i + 1] == FRAME
                 and i + 9 + struct.unpack("<Q", data[i + 1:i + 9])[0] == len(data))
    length = struct.unpack("<Q", data[frame + 1:frame + 9])[0] - (end - start)
    return (data[:frame + 1] + struct.pack("<Q", length) + data[frame + 9:start] + data[end:],
            data[start:end])


def git_file(commit: str, path: str) -> str:
    return subprocess.run(["git", "show", f"{commit}:{path}"], cwd=ROOT, check=True,
                          capture_output=True, encoding="utf-8").stdout


def recorded_hashes() -> dict[str, str]:
    """The historical preprocessor hash as written down in three places."""
    texts = {"D-009": (ROOT / "docs/DECISIONS.md").read_text(encoding="utf-8"),
             f"Phase 2 freeze {RELEASE}": git_file(RELEASE, "docs/PHASE_2_SELECTION.md")}
    return {name: re.search(r"[Pp]reprocessor SHA-256:? `([0-9a-f]{64})`", text).group(1)
            for name, text in texts.items()}


def load_with_original_code(data: bytes):
    """Unpickle under the November code, which had no `input_fields` at all."""
    current = sys.modules["pipeline.preprocess"]
    old = ModuleType("pipeline.preprocess")
    sys.modules["pipeline.preprocess"] = old
    try:
        exec(compile(git_file(ORIGINAL_CODE, "pipeline/preprocess.py"), "original", "exec"), vars(old))
        return joblib.load(BytesIO(data))
    finally:
        sys.modules["pipeline.preprocess"] = current


def same(a, b) -> bool:
    return a.dtype == b.dtype and a.shape == b.shape and all(
        getattr(a, k).tobytes() == getattr(b, k).tobytes() for k in ("indptr", "indices", "data"))


def content_sha256(fitted: FittedPreprocessor) -> str:
    """Identity of what was learned. It does not depend on how the file was written."""
    steps = fitted.transformer.named_transformers_
    number, category = steps["numeric"], steps["categorical"]
    learned = {
        "inputs": fitted.input_fields, "columns": fitted.feature_names,
        "medians": [v.hex() for v in number["imputer"].statistics_.astype(float).tolist()],
        "means": [v.hex() for v in number["scaler"].mean_.tolist()],
        "scales": [v.hex() for v in number["scaler"].scale_.tolist()],
        "missing_flags": steps["missing"].features_.tolist(),
        "missing_category": category["imputer"].statistics_.tolist(),
        "categories": [v.tolist() for v in category["onehot"].categories_],
        "unknown_category": category["onehot"].handle_unknown,
    }
    return sha256(json.dumps(learned, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def cases() -> list[dict[str, object]]:
    """Invented payments: known, unseen and missing categories, missing and extreme numbers."""
    rng, rows = np.random.default_rng(1), []
    for i in range(500):
        row = {name: None for name in INPUT_FIELDS}
        for name in INPUT_FIELDS[:5]:
            row[name] = None if rng.random() < .2 else float(rng.lognormal(3, 3))
        for name in INPUT_FIELDS[5:]:
            row[name] = rng.choice(["", "W", "C", "visa", "debit", "gmail.com", "87.0", "150.0",
                                    str(rng.integers(1_000, 18_000)), "never seen"])
        rows.append(row)
    return rows


def main() -> None:
    print("Python", sys.version.split()[0], *(f"{n} {importlib.metadata.version(n)}" for n in (
        "numpy", "scipy", "scikit-learn", "joblib", "lightgbm")))
    data = PATH.read_bytes()
    assert sha256(data).hexdigest() == RECONSTRUCTED
    records = recorded_hashes()
    for name, value in records.items():
        print(f"historical hash in {name}: {value}")
    recovered, removed = without_last_field(data)
    assert set(records.values()) == {sha256(recovered).hexdigest()}
    print(f"current file, {len(data):,} bytes: {RECONSTRUCTED}")
    print(f"reproduced bytes, {len(recovered):,} bytes: {sha256(recovered).hexdigest()}")
    changed = [i for i, (a, b) in enumerate(zip(data, recovered[:-3])) if a != b]
    print(f"edits: {len(removed)} bytes removed; {len(changed)} byte(s) changed in one block length")

    new, old = joblib.load(BytesIO(data)), joblib.load(BytesIO(recovered))
    original = load_with_original_code(recovered)
    print("fields stored:", list(vars(new)), "and", list(vars(old)))
    assert "input_fields" not in vars(old) and old.input_fields == new.input_fields == INPUT_FIELDS
    assert not hasattr(original, "input_fields") and type(original) is not type(old)
    assert content_sha256(new) == content_sha256(old)
    print("content fingerprint of both:", content_sha256(new))

    rows = cases()
    results = {"current file, current code": new.transform(rows),
               "reproduced bytes, current code": old.transform(rows),
               "reproduced bytes, original code": original.transform(rows)}
    assert sha256(MODEL.read_bytes()).hexdigest() == MODEL_SHA256
    booster = joblib.load(MODEL).booster_
    first = results["current file, current code"]
    scores = booster.predict(first).tobytes()
    for name, values in results.items():
        assert same(first, values) and booster.predict(values).tobytes() == scores
        print(f"{name}: same {values.shape[1]:,} columns and same model scores on {len(rows)} invented payments")
    # Input order, extra keys, absent keys, blanks and bad numbers are handled alike.
    odd = [dict(reversed(list(rows[0].items()))), {**rows[1], "isFraud": "1", "extra": 5}, {},
           {name: "" for name in INPUT_FIELDS}, {name: "  " if name == "card1" else None for name in INPUT_FIELDS}]
    assert same(new.transform(odd), old.transform(odd)) and same(new.transform(odd), original.transform(odd))
    for bad in ({"TransactionAmt": "abc"}, {"TransactionAmt": "inf"}):
        for fitted in (new, old, original):
            try:
                fitted.transform([bad])
            except ValueError:
                continue
            raise AssertionError("a bad number was accepted")
    print("reordered, extra, absent, blank and invalid inputs: same result or same refusal")


if __name__ == "__main__":
    main()
