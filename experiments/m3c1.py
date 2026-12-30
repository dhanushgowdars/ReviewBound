"""The M3c-1 list: seven frozen setups, five seeds, 90% row sampling, full and late labels.

Every trained model is opened again and its own parameters are checked, because LightGBM ignores
row sampling silently when `bagging_freq` is 0.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict, replace
import hashlib
from pathlib import Path
import re

import numpy as np

from experiments import m3b, m3b2, plan, runner, source
from experiments.scoring import compare, promotion_rules


STAGE = "M3c1"
LATE = m3b2.LATE
CANDIDATES = {"A0": m3b.A0, "A2": m3b.A2, "N2": m3b.N2, "N3": m3b.N3,
              "L5": m3b2.REMOVED["L5"], "B4": m3b2.ADDED["B4"], "P1": m3b2.CARD["P1"]}
REFERENCE_ONLY = ("P1",)  # It failed rules 1 and 2 before this run. It can never be eligible.
SAMPLED = replace(plan.ORIGINAL, name="original-sampled", row_share=plan.ROBUST_ROW_SHARE)
# Where the unsampled results live: (all fitting days, last 28 removed).
ORIGINALS = {"A0": ("m3a", "m3b"), "A2": ("m3a", "m3b"), "N2": ("m3b", "m3b"), "N3": ("m3b", "m3b"),
             "L5": ("m3b2", "m3b2"), "B4": ("m3b2", "m3b2"), "P1": ("m3b2", "m3b2")}


def key(name: str, seed: int, late: str = "") -> str:
    return f"{name} seed {seed}{late}"


def setups() -> dict[str, plan.Setup]:
    """A whole seed finishes before the next one starts, so a stopped run stays comparable."""
    return {key(name, seed, late): replace(setup, seed=seed, gap_days=gap, training=SAMPLED)
            for seed in plan.SEEDS for late, gap in (("", 0), (LATE, plan.LABEL_GAP_DAYS))
            for name, setup in CANDIDATES.items()}


def m3c1_sha256() -> str:
    return plan.digest([plan.plan_sha256(), {k: asdict(v) for k, v in setups().items()},
                        REFERENCE_ONLY])


def audit_model(text: str, seed: int) -> dict[str, object]:
    """Read what LightGBM really did. Return a fingerprint of the rows sampled for each tree."""
    parameters = dict(re.findall(r"^\[(\w+): (.*)\]$", text, re.MULTILINE))
    expected = {"boosting": "gbdt", "data_sample_strategy": "bagging", "bagging_fraction": "0.9",
                "bagging_freq": "1", "pos_bagging_fraction": "1", "neg_bagging_fraction": "1",
                "bagging_by_query": "0", "feature_fraction": "1", "feature_fraction_bynode": "1",
                "extra_trees": "0", "deterministic": "1", "num_iterations": "626",
                "num_leaves": "31", "max_depth": "8", "learning_rate": "0.07",
                "min_data_in_leaf": "100", "lambda_l1": "0", "lambda_l2": "0",
                **dict.fromkeys(("seed", "bagging_seed", "data_random_seed", "feature_fraction_seed",
                                 "drop_seed"), str(seed))}
    wrong = {name: parameters.get(name) for name, value in expected.items()
             if parameters.get(name) != value}
    if wrong:
        raise runner.RunRefused(f"the model was not trained as planned: {wrong}")
    roots = [int(v) for v in re.findall(r"^internal_count=(\d+)", text, re.MULTILINE)]
    if len(roots) != 626 or len(set(roots)) < 2:
        raise runner.RunRefused("row sampling did not change from tree to tree")
    return {"sample": hashlib.sha256(repr(roots).encode()).hexdigest(),
            "rows_per_tree": [min(roots), max(roots)]}


def audit(directory: Path, report: dict, seed: int) -> dict[str, dict]:
    folder = runner.private_folder(directory, report["setup_sha256"])
    result = {}
    for window in report["windows"]:
        found = audit_model((folder / f"{window['window']}.model.txt").read_text(encoding="utf-8"), seed)
        shares = [n / window["fit_rows"] for n in found["rows_per_tree"]]
        if not .88 < shares[0] <= shares[1] < .92:
            raise runner.RunRefused(f"sampled shares are not close to 90%: {shares}")
        result[window["window"]] = found
    return result


def load_originals(data: runner.RunData, root: Path = runner.OUTPUT) -> dict[str, tuple[Path, dict]]:
    loaded = {}
    for name, setup in CANDIDATES.items():
        for late, gap, run in zip(("", LATE), (0, plan.LABEL_GAP_DAYS), ORIGINALS[name]):
            wanted, directory = replace(setup, gap_days=gap), root / run
            if runner._read(directory / "run.json")["data"] != data.identity:
                raise runner.RunRefused(f"{run} used different data")
            report = runner._read(directory / f"setup-{wanted.sha256()[:16]}.json")
            if report["setup_sha256"] != wanted.sha256():
                raise runner.RunRefused(f"{name}{late} is a different setup")
            loaded[name + late] = directory, report
    return loaded


def execute(data: runner.RunData, trainer, directory: Path,
            log: Callable[[str], None] = lambda text: None) -> dict[str, object]:
    if trainer.data_kind != data.kind:
        raise runner.RunRefused(f"the {trainer.name} trainer may not use {data.kind} data")
    listed = setups()
    directory.mkdir(parents=True, exist_ok=True)
    extra = {"m3c1_sha256": m3c1_sha256(), "m3c1_code": {
        name: source.file_sha256(runner.ROOT / "experiments" / name)
        for name in ("m3b.py", "m3b2.py", "m3c1.py")}}
    with runner._single_run(directory):
        results = runner._Results(directory, data, trainer, plan.TIME_LIMIT_SECONDS, log,
                                  3 * len(listed), extra)
        done, samples = {}, {}
        for name, setup in listed.items():
            report = results.get(name, STAGE, setup)
            done[name] = report["setup_sha256"]
            if trainer.name == "lightgbm":
                samples[name] = audit(directory, report, setup.seed)
        summary = {"setups": done, "samples": samples}
        runner._write(directory / "summary-M3c1.json", summary)
        return summary


# ---- arithmetic used by the report -------------------------------------------------------

def daily_found(report: Mapping, capacity: str = "0.01") -> np.ndarray:
    return np.array([[day["found"] for day in window["score"]["capacities"][capacity]["daily"]]
                     for window in report["windows"]])


def mean_daily_difference(new: list[Mapping], old: list[Mapping]) -> np.ndarray:
    """Windows by days, averaged over seeds first. Each day then counts once, not five times."""
    if len(new) != len(old):
        raise ValueError("seeds must be matched")
    return np.mean([daily_found(a) - daily_found(b) for a, b in zip(new, old)], axis=0)


def spread(values) -> dict[str, float]:
    values = np.asarray(values, float)
    return {"mean": values.mean(), "sd": values.std(ddof=1), "min": values.min(),
            "max": values.max(), "median": float(np.median(values))}


def eligibility(name: str, original: Mapping[str, Mapping], seeds: Mapping[str, Mapping]) -> dict:
    """All six rules. 1, 2, 3, 5 and 6 use the unsampled results. Only rule 4 uses the seeds."""
    main = compare(original[name], original["A0"])
    late = compare(original[name + LATE], original["A0" + LATE])
    paired = [compare(seeds[key(name, s)], seeds[key("A0", s)]) for s in plan.SEEDS]
    result = promotion_rules(main, paired, late)
    return {"rules": result["rules"], "passes": result["promote"],
            "eligible": result["promote"] and name not in REFERENCE_ONLY,
            "main": main, "late": late, "seed_gains": [c["extra_found"] for c in paired]}
