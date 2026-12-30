"""Check that the product's N3 inputs equal M4B's research values. The owner's computer only.

  python scripts/n3_parity.py features    LC-1: checks A and B on the real payments
  python scripts/n3_parity.py loader      LC-5: A0 and N3, through the loader, give M4B's saved scores

Check A, values: every payment from the first training payment to day 140 goes through the
product's `N3FeatureReplay`, one second at a time. Its 28 numeric inputs must equal the research
table (`experiments.table.build_table` on the same payments) byte for byte as float32, and its
10 category inputs must equal it as text.

Check B, scores: the product's own values for the 115,790 payments of days 102 to 140 are scored
through the verified N3 package. The score digest and the two score-file hashes must equal M4B's
saved ones, by the same three hashes as `scripts/n3_package.py check-scores`.

It reads the frozen training payments and M4B's saved later payments, through the same readers
and checks as `check-scores`. No label is parsed, no model is fitted, nothing after day 140 is
read and nothing is written. It prints counts, hashes and the names of differing columns. It never
prints a payment ID, a row, an amount or a score. See docs/phases/s2-n3-local-checks.md.

`loader` loads A0 and N3 through `api.model_loader`, the only way the product may load either. A0
scores the released inputs and N3 the product's own inputs for days 102 to 140. Each must give its
score digest and score-file hash saved by M4B. N3 first checks every payment's amount (D-023).
"""

from __future__ import annotations

import argparse
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from hashlib import sha256
from itertools import groupby
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core import n3_package as pkg  # noqa: E402
from core.n3_features import (  # noqa: E402
    CATEGORY_INPUTS, NUMERIC_INPUTS, RELEASED_NUMERIC_INPUTS, N3FeatureReplay, numeric_matrix,
)

PACKAGE = ROOT / "artifacts/n3_package"
LAST_DAY = 140  # D-023 and the S2 checklist: no payment after day 140 is read.


@dataclass
class Parity:
    """Counts and hashes only. Nothing here can identify a payment."""

    payments: int = 0
    scored: int = 0
    differing: dict[str, int] = field(default_factory=dict)  # Column -> payments that differ.
    first_column: str | None = None                          # The first differing column met.
    found: dict[str, str] = field(default_factory=dict)
    wanted: dict[str, str] = field(default_factory=dict)

    @property
    def values_equal(self) -> bool:
        return self.payments > 0 and not self.differing

    @property
    def scores_equal(self) -> bool:
        return self.scored > 0 and bool(self.wanted) and self.found == self.wanted


def _research_numbers(table, start: int, stop: int) -> np.ndarray:
    """The 28 numeric inputs of research rows start..stop, as the research encoder makes them."""
    from experiments.encoding import _numeric
    from experiments.features import NAMES

    values = np.empty((stop - start, len(NUMERIC_INPUTS)), dtype=np.float32)
    rows = table.released[start:stop]
    for column, name in enumerate(NUMERIC_INPUTS):
        if name in RELEASED_NUMERIC_INPUTS:
            values[:, column] = [_numeric(row.get(name), name) for row in rows]
        else:
            values[:, column] = table.recent[start:stop, NAMES.index(name)]
    return values


def compare_features(payments: Sequence[Mapping[str, str]], verified: pkg.VerifiedPackage,
                     first_day: int, last_day: int, wanted: Mapping[str, str], *,
                     replay: Callable[[], N3FeatureReplay] = N3FeatureReplay) -> Parity:
    """Checks A and B. `payments` run in time order from the first training payment."""
    from experiments.encoding import _text
    from experiments.table import build_table
    from pipeline.evaluate_stability import _digest_scores

    if not 0 <= first_day <= last_day <= LAST_DAY:
        raise ValueError(f"only days up to {LAST_DAY} may be checked")
    table = build_table(payments)
    if int(table.days.max()) > last_day:
        raise ValueError(f"a payment after day {last_day} was given")
    days = table.days  # Worked out once: the property makes a new array each time it is read.
    scored_rows = np.flatnonzero((days >= first_day) & (days <= last_day))
    result = Parity(payments=len(table.ids), scored=len(scored_rows), wanted=dict(wanted))
    matrix = np.empty((len(scored_rows), len(NUMERIC_INPUTS) + len(CATEGORY_INPUTS)), dtype=np.float32)
    product, start, filled = replay(), 0, 0

    for _, group in groupby(payments, key=lambda row: int(row["TransactionDT"])):
        rows = list(group)
        stop = start + len(rows)
        vectors = product.process_timestamp(rows)
        numbers, expected = numeric_matrix(vectors), _research_numbers(table, start, stop)
        # Byte for byte: compare the float32 bit patterns, so NaN equals NaN and -0 is not 0.
        differs = numbers.view(np.uint32) != expected.view(np.uint32)
        for column in np.flatnonzero(differs.any(axis=0)):
            _count(result, NUMERIC_INPUTS[column], int(differs[:, column].sum()))
        for name in CATEGORY_INPUTS:
            count = sum(_text(vector[name]) != _text(row.get(name))
                        for vector, row in zip(vectors, table.released[start:stop], strict=True))
            if count:
                _count(result, name, count)
        scored = [i for i in range(len(rows)) if first_day <= days[start + i] <= last_day]
        if scored:
            matrix[filled:filled + len(scored)] = verified.encode([vectors[i] for i in scored])
            filled += len(scored)
        start = stop

    if start != len(table.ids) or filled != len(scored_rows):
        raise ValueError("the product and research timelines have different lengths")
    scores, raw = verified.predict(matrix), verified.predict(matrix, raw_score=True)
    result.found = {"scores_digest": _digest_scores(table.ids[scored_rows].tolist(), scores),
                    "scores_sha256": sha256(np.asarray(scores, "<f8").tobytes()).hexdigest(),
                    "raw_sha256": sha256(np.asarray(raw, "<f8").tobytes()).hexdigest()}
    return result


def _count(result: Parity, column: str, payments: int) -> None:
    if result.first_column is None:
        result.first_column = column
    result.differing[column] = result.differing.get(column, 0) + payments


def report(result: Parity) -> list[str]:
    """The printed lines: counts, PASS or FAIL, column names and hashes. No payment value."""
    columns = len(NUMERIC_INPUTS) + len(CATEGORY_INPUTS)
    lines = [f"{'PASS' if result.values_equal else 'FAIL'} A values: {result.payments} payments, "
             f"{columns} inputs ({len(NUMERIC_INPUTS)} numeric byte for byte, {len(CATEGORY_INPUTS)} categories as text)"]
    if result.differing:
        lines.append(f"     first differing column {result.first_column}")
        lines.extend(f"     {name:<26}{count} payments differ" for name, count in sorted(result.differing.items()))
    lines.append(f"{'PASS' if result.scores_equal else 'FAIL'} B scores: {result.scored} scored payments")
    lines.extend(f"     {name:<14}{result.found.get(name)}  wanted {value}" for name, value in result.wanted.items())
    return lines


def _real_inputs(*, a0: bool = False) -> tuple[list[dict[str, str]], int, int, dict[str, str]]:
    """The same payments and saved hashes as `scripts/n3_package.py check-scores`, checked the same way."""
    from experiments import m4b, source

    pkg.check_approved_record(ROOT)  # Pins the frozen record whose hashes are read below.
    frozen = json.loads((ROOT / pkg.FROZEN_RECORD).read_text(encoding="utf-8"))
    plan = m4b.REAL
    if plan.last_day > LAST_DAY:
        raise pkg.PackageRefused(f"the M4B plan reaches past day {LAST_DAY}")
    for name in ("payments.csv", "manifest.json"):
        if sha256((plan.work / "payments" / name).read_bytes()).hexdigest() != frozen["artifacts"][f"payments/{name}"]:
            raise pkg.PackageRefused(f"M4B's saved payments/{name} is not the one in the frozen record")
    payments = [*source.stream_payments(plan.training_directory, plan.training), *m4b._payments(plan)]
    wanted = {"scores_digest": frozen["n3"]["scores"],
              "scores_sha256": frozen["artifacts"]["score-n3-1/scores.f8"],
              "raw_sha256": frozen["artifacts"]["score-n3-1/raw.f8"]}
    if a0:
        wanted = {"A0": {"scores_digest": frozen["a0"]["scores"],
                         "scores_sha256": frozen["artifacts"]["score-a0-1/scores.f8"]},
                  "N3": {key: wanted[key] for key in ("scores_digest", "scores_sha256")}}
    return payments, plan.first_day, plan.last_day, wanted


def _approved_package(package: Path) -> pkg.VerifiedPackage:
    verified = pkg.verify_package(package, pkg.approved_n3())
    if not verified.approved:
        raise pkg.PackageRefused("only the approved package is compared with M4B's saved scores")
    return verified


def features(package: Path) -> int:
    try:
        verified = _approved_package(package)
        payments, first_day, last_day, wanted = _real_inputs()
        result = compare_features(payments, verified, first_day, last_day, wanted)
    except (pkg.PackageRefused, FileNotFoundError, ValueError, RuntimeError) as error:
        # Every message these raise names a file, a stage or a count, never a payment value.
        print(f"REFUSED {error}")
        return 1
    print(f"PASS {verified.label}")
    for line in report(result):
        print(line)
    return 0 if result.values_equal and result.scores_equal else 1


def compare_loader(payments: Sequence[Mapping[str, str]], models: Mapping[str, object], first_day: int,
                   last_day: int, wanted: Mapping[str, Mapping[str, str]], *,
                   replay: Callable[[], N3FeatureReplay] = N3FeatureReplay) -> dict[str, dict[str, object]]:
    """LC-5. `models` holds A0 and N3 as `api.model_loader` loaded them."""
    from experiments.table import build_table
    from pipeline.evaluate_stability import _digest_scores

    if not 0 <= first_day <= last_day <= LAST_DAY:
        raise ValueError(f"only days up to {LAST_DAY} may be checked")
    models["N3"].check_amounts(row.get("TransactionAmt") for row in payments)  # D-023, all payments.
    table = build_table(payments)
    if int(table.days.max()) > last_day:
        raise ValueError(f"a payment after day {last_day} was given")
    days = table.days  # Worked out once: the property makes a new array each time it is read.
    scored = np.flatnonzero((days >= first_day) & (days <= last_day))
    ids = table.ids[scored].tolist()
    vectors = {"A0": [table.released[i] for i in scored], "N3": []}
    product, position = replay(), 0
    for _, group in groupby(payments, key=lambda row: int(row["TransactionDT"])):
        rows = list(group)
        for vector in product.process_timestamp(rows):
            if first_day <= days[position] <= last_day:
                vectors["N3"].append(vector)
            position += 1
    results = {}
    for name in ("A0", "N3"):
        scores = models[name].score(vectors[name])
        found = {"scores_digest": _digest_scores(ids, scores),
                 "scores_sha256": sha256(np.asarray(scores, "<f8").tobytes()).hexdigest()}
        results[name] = {"rows": len(scores), "found": found, "wanted": dict(wanted[name]),
                         "same": len(scores) == len(ids) and found == dict(wanted[name])}
    return results


def loader_report(results: Mapping[str, Mapping[str, object]]) -> list[str]:
    lines = []
    for name, result in results.items():
        lines.append(f"{'PASS' if result['same'] else 'FAIL'} {name} through the loader: "
                     f"{result['rows']} scored payments")
        lines.extend(f"     {key:<14}{result['found'].get(key)}  wanted {value}"
                     for key, value in result["wanted"].items())
    return lines


def _load_both() -> dict[str, object]:
    from api.model_loader import load_model
    from core.model_catalog import A0_FEATURE_VERSION, HISTORICAL, N3_FEATURE_VERSION

    return {"A0": load_model("A0", data_source=HISTORICAL, feature_version=A0_FEATURE_VERSION),
            "N3": load_model("N3", data_source=HISTORICAL, feature_version=N3_FEATURE_VERSION)}


def loader() -> int:
    from core.model_catalog import ModelRefused

    try:
        models = _load_both()
        payments, first_day, last_day, wanted = _real_inputs(a0=True)
        results = compare_loader(payments, models, first_day, last_day, wanted)
    except ModelRefused as error:
        print(f"REFUSED {error.code}: {error}")
        return 1
    except (pkg.PackageRefused, FileNotFoundError, ValueError, RuntimeError) as error:
        print(f"REFUSED {error}")
        return 1
    for name, model in models.items():
        print(f"PASS loaded {name} {model.version}")
    for line in loader_report(results):
        print(line)
    return 0 if all(result["same"] for result in results.values()) else 1


def main(arguments: Iterable[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("step", choices=("features", "loader"))
    parser.add_argument("--package", type=Path, default=PACKAGE, help="the verified N3 package folder")
    options = parser.parse_args(None if arguments is None else list(arguments))
    return features(options.package) if options.step == "features" else loader()


if __name__ == "__main__":
    raise SystemExit(main())
