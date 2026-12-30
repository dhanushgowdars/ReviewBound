"""The M3b-2 list: one behaviour family at a time, card fields, then combinations chosen by rule.

The first 25 setups are fixed. The runner itself picks at most three combinations from their
results with `choose_combinations`, so nobody chooses after seeing numbers. A2 and N2 come from
the finished M3a and M3b runs and are not trained again.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import asdict, replace
from pathlib import Path

import numpy as np

from experiments import m3b, plan, runner, source
from experiments.diagnostics import daily_slots, known_history, top_per_day
from experiments.features import FAMILIES
from experiments.m3b import A2, N2, N3, N4
from experiments.scoring import found


STAGE = "M3b2"
GAP = plan.LABEL_GAP_DAYS
LATE = f" gap {GAP}"
ADDED = {f"B{i}": A2.with_families(name) for i, name in enumerate(FAMILIES, 1)}
REMOVED = {f"L{i}": N2.without(name) for i, name in enumerate(FAMILIES, 1)}
# card1, card2, card3 and card5 are numbered codes. card4 and card6 hold only four words each
# (brand and type), so they describe a card without narrowing it down.
CARD = {"P1": replace(N3, without_inputs=("card1", "card2")),
        "P2": replace(N3, without_inputs=("card1", "card2", "card3", "card5"))}
SAVED = {"A2": ("m3a", A2), "A2" + LATE: ("m3b", replace(A2, gap_days=GAP)),
         "N2": ("m3b", N2), "N2" + LATE: ("m3b", replace(N2, gap_days=GAP))}


def with_late(listed: Mapping[str, plan.Setup]) -> dict[str, plan.Setup]:
    return {name + late: replace(setup, gap_days=gap) for name, setup in listed.items()
            for late, gap in (("", 0), (LATE, GAP))}


def setups() -> dict[str, plan.Setup]:
    return with_late(ADDED | REMOVED) | {"N4" + LATE: replace(N4, gap_days=GAP)} | with_late(CARD)


def effects(counts: Mapping[str, tuple[int, int]]) -> dict[str, dict[str, int]]:
    """Per family: frauds gained by adding it to A2 plus frauds lost by taking it out of N2.

    `counts` maps a setup to (frauds found, first frauds found).
    """
    result = {}
    for i, family in enumerate(FAMILIES, 1):
        parts = {late: [counts[f"B{i}{late}"][k] - counts[f"A2{late}"][k]
                        + counts[f"N2{late}"][k] - counts[f"L{i}{late}"][k] for k in (0, 1)]
                 for late in ("", LATE)}
        result[family] = {"total": parts[""][0] + parts[LATE][0], "late": parts[LATE][0],
                          "first": parts[""][1] + parts[LATE][1]}
    return result


def choose_combinations(effect: Mapping[str, Mapping[str, int]]) -> dict[str, plan.Setup | None]:
    """C1 compact, C2 for late labels, C3 for first frauds. None means no family qualified."""
    best = sorted((f for f in effect if effect[f]["total"] > 0),
                  key=lambda f: (-effect[f]["total"], f))[:2]
    late = [f for f in effect if effect[f]["late"] > 0]
    first = [f for f in effect if effect[f]["first"] > 0 and effect[f]["total"] > 0]
    return {"C1": A2.with_families(*best) if best else None,
            "C2": A2.with_families(*late) if late else None,
            "C3": m3b.N1.with_families(*first) if first else None}


def m3b2_sha256() -> str:
    return plan.digest([plan.plan_sha256(), {k: asdict(v) for k, v in setups().items()},
                        {k: asdict(v[1]) for k, v in SAVED.items()}])


def first_frauds(data: runner.RunData) -> tuple[np.ndarray, np.ndarray]:
    """The scored rows, and which are a proxy's first fraud since the data began."""
    table = data.table
    card = ["" if row.get("card1") is None else str(row["card1"]) for row in table.released]
    group, _ = known_history(card, table.times, data.labels, 0)
    rows = np.concatenate([runner.window_rows(table.days, w, 0)[1] for w in plan.WINDOWS])
    return rows, (data.labels[rows] == 1) & np.isin(group[rows], ("U", "S0"))


def count(data: runner.RunData, directory: Path, report: dict, rows: np.ndarray,
          first: np.ndarray) -> tuple[int, int]:
    scores = np.concatenate([runner.read_private(directory, report, w.name) for w in plan.WINDOWS])
    days = data.table.days[rows]
    chosen = top_per_day(days, data.table.times[rows], data.table.ids[rows], daily_slots(days), scores)
    total = int((chosen & (data.labels[rows] == 1)).sum())
    if total != sum(found(report)):
        raise runner.RunRefused("private scores do not match the sealed result")
    return total, int((chosen & first).sum())


def load_saved(data: runner.RunData, root: Path = runner.OUTPUT) -> dict[str, tuple[Path, dict]]:
    """Earlier results, only if they used the same data."""
    loaded = {}
    for name, (run, setup) in SAVED.items():
        directory = root / run
        if runner._read(directory / "run.json")["data"] != data.identity:
            raise runner.RunRefused(f"{run} used different data")
        report = runner._read(directory / f"setup-{setup.sha256()[:16]}.json")
        if report["setup_sha256"] != setup.sha256():
            raise runner.RunRefused(f"{name} is a different setup")
        loaded[name] = directory, report
    return loaded


def execute(data: runner.RunData, trainer, directory: Path, saved: Mapping[str, tuple[Path, dict]],
            log: Callable[[str], None] = lambda text: None) -> dict[str, object]:
    """Run or resume: the fixed list, then the combinations the rule picks."""
    if trainer.data_kind != data.kind:
        raise runner.RunRefused(f"the {trainer.name} trainer may not use {data.kind} data")
    listed = setups()
    directory.mkdir(parents=True, exist_ok=True)
    extra = {"m3b2_sha256": m3b2_sha256(), "m3b2_code": {
        name: source.file_sha256(runner.ROOT / "experiments" / name)
        for name in ("m3b.py", "m3b2.py", "diagnostics.py")}}
    with runner._single_run(directory):
        results = runner._Results(directory, data, trainer, plan.TIME_LIMIT_SECONDS, log,
                                  3 * (len(listed) + 6), extra)
        reports = {name: results.get(name, STAGE, setup) for name, setup in listed.items()}
        rows, first = first_frauds(data)
        counts = {name: count(data, where, report, rows, first)
                  for name, (where, report) in saved.items()}
        counts |= {name: count(data, directory, report, rows, first)
                   for name, report in reports.items()}
        effect = effects(counts)
        known = {setup.sha256(): name for name, setup in (
            {"A2": A2, "N1": m3b.N1, "N2": N2, "N3": N3} | ADDED | REMOVED).items()}
        decisions = {}
        for name, setup in choose_combinations(effect).items():
            if setup is None:
                decisions[name] = "skipped: no family qualified"
            elif setup.sha256() in known:
                decisions[name] = f"same as {known[setup.sha256()]}, not trained again"
            else:
                known[setup.sha256()] = name
                decisions[name] = "trained: " + ", ".join(setup.families)
                for late_name, late_setup in with_late({name: setup}).items():
                    reports[late_name] = results.get(late_name, STAGE, late_setup)
        summary = {"effects": effect, "combinations": decisions,
                   "setups": {name: report["setup_sha256"] for name, report in reports.items()}}
        runner._write(directory / "summary-M3b2.json", summary)
        return summary
