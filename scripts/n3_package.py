"""Package and check the approved N3 model on the owner's computer. Never run in the cloud.

  python scripts/n3_package.py package        data/processed/m4b/fit-1  ->  artifacts/n3_package
  python scripts/n3_package.py verify         the package, against the approved hashes
  python scripts/n3_package.py check-scores   the package gives M4B's saved N3 scores

`package` and `verify` read only the three files of one M4B fit, besides committed files. `check-scores` also reads the
frozen training payments and M4B's saved later payments, as M4B's own score stage did, and
compares the result with the score hashes in the committed M4B record. Like M4B, it hashes the
training labels file to confirm the frozen training folder, but no stage parses a label,
fits a model, opens a final-test day or writes anything except the new package folder. Every
check that fails stops with a reason. See docs/research/b1-2-model-packaging/B1_2_REPORT.md.
"""

from __future__ import annotations

import argparse
from collections.abc import Mapping, Sequence
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import n3_package as pkg  # noqa: E402

FIT = ROOT / "data/processed/m4b/fit-1"
PACKAGE = ROOT / "artifacts/n3_package"


def check_scores(verified: pkg.VerifiedPackage, training: Sequence[Mapping[str, str]],
                 later: Sequence[Mapping[str, str]], first_day: int, last_day: int, *,
                 scores_digest: str, scores_sha256: str, raw_sha256: str) -> dict[str, object]:
    """Score M4B's days with the package, exactly as M4B's score stage did, and compare."""
    from experiments.table import build_table
    from pipeline.evaluate_stability import _digest_scores

    table = build_table([*training, *later])
    rows = np.flatnonzero((table.days >= first_day) & (table.days <= last_day))
    matrix = verified.encoder.transform(table, rows).values
    scores, raw = verified.predict(matrix), verified.predict(matrix, raw_score=True)
    found = {"scores_digest": _digest_scores(table.ids[rows].tolist(), scores),
             "scores_sha256": sha256(np.asarray(scores, "<f8").tobytes()).hexdigest(),
             "raw_sha256": sha256(np.asarray(raw, "<f8").tobytes()).hexdigest()}
    wanted = {"scores_digest": scores_digest, "scores_sha256": scores_sha256, "raw_sha256": raw_sha256}
    return {"rows": len(rows), "same": found == wanted, "found": found, "wanted": wanted}


def _real_scores(verified: pkg.VerifiedPackage) -> dict[str, object]:
    from experiments import m4b, source

    if not verified.approved:
        raise pkg.PackageRefused("only the approved package is compared with M4B's saved scores")
    pkg.check_approved_record(ROOT)  # Also pins the record whose hashes are used below.
    frozen = json.loads((ROOT / pkg.FROZEN_RECORD).read_text(encoding="utf-8"))
    plan = m4b.REAL
    for name in ("payments.csv", "manifest.json"):
        if sha256((plan.work / "payments" / name).read_bytes()).hexdigest() != frozen["artifacts"][f"payments/{name}"]:
            raise pkg.PackageRefused(f"M4B's saved payments/{name} is not the one in the frozen record")
    return check_scores(
        verified, list(source.stream_payments(plan.training_directory, plan.training)),
        m4b._payments(plan), plan.first_day, plan.last_day, scores_digest=frozen["n3"]["scores"],
        scores_sha256=frozen["artifacts"]["score-n3-1/scores.f8"],
        raw_sha256=frozen["artifacts"]["score-n3-1/raw.f8"])


def main(arguments: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("package", "verify", "check-scores"))
    parser.add_argument("--fit", type=Path, default=FIT, help="one M4B fit folder (default: fit-1)")
    parser.add_argument("--package", type=Path, default=PACKAGE, help="the package folder")
    options = parser.parse_args(arguments)
    try:
        expected = pkg.approved_n3(options.fit.name)
    except ValueError as error:
        print(f"REFUSED {error}")
        return 1
    try:
        if options.step == "package":
            verified = pkg.build_package(options.fit, options.package, expected)
        else:
            verified = pkg.verify_package(options.package, expected)
        print(f"PASS {verified.label}")
        print(f"     manifest {verified.manifest_sha256}")
        print(f"     model    {verified.model_sha256}")
        print(f"     codes    {verified.encoder_sha256}")
        if options.step == "check-scores":
            result = _real_scores(verified)
            print(f"{'PASS' if result['same'] else 'FAIL'} {result['rows']} scored payments")
            for name, value in result["found"].items():
                print(f"     {name:<14}{value}  wanted {result['wanted'][name]}")
            return 0 if result["same"] else 1
    except (pkg.PackageRefused, FileNotFoundError) as error:
        print(f"REFUSED {error}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
