"""Invented rows through the whole path, then a speed test. Run with the project environment:

  python -m experiments.catboost_lab.rehearse            the path and the limits
  python -m experiments.catboost_lab.rehearse --speed    one large fit at each tree count
"""

from __future__ import annotations

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import time

import numpy as np

from experiments import m3c1
from experiments.catboost_lab import bridge
from experiments.catboost_lab.bridge import FitFailed, Ledger, Limits, TREE_COUNTS
from experiments.encoding import fit_encoder
from experiments.plan import INNER_FIT_SHARE, WINDOWS
from experiments.rehearsal import synthetic_data
from experiments.runner import window_rows
from experiments.scoring import score_window
from pipeline.train_lightgbm import chronological_tail_boundary


def part(encoder, data, rows, labels=False):
    table = data.table
    made = bridge.split(encoder.transform(table, rows)) | {"times": table.times[rows], "ids": table.ids[rows]}
    return made | ({"labels": data.labels[rows].astype(np.int8)} if labels else {})


def path(folder: Path) -> None:
    (folder / "data").mkdir()
    data = synthetic_data(folder / "data", per_day=60)
    times, ids = data.table.times, data.table.ids
    ledger = Ledger(folder / "ledger.json")
    for name, window, gap in (("N3", WINDOWS[0], 28), ("L5", WINDOWS[2], 0)):
        setup = m3c1.CANDIDATES[name]
        allowed, score = window_rows(data.table.days, window, gap)

        def fit(label, rows, target, trees, staged=()):
            encoder = fit_encoder(setup.encoding, data.table, rows, setup.families,
                                  without_inputs=setup.without_inputs)
            kept = rows[bridge.one_row_per_second(times[rows], ids[rows])]
            return bridge.fit_and_score(
                folder / label, label, ledger, kind=data.kind, fit=part(encoder, data, kept, True),
                score=part(encoder, data, target), last_fit_time=int(times[rows].max()), trees=trees,
                seed=20_261_126, sampled=False, staged=staged)

        cut = chronological_tail_boundary(times[allowed].tolist(), prefix_fraction=INNER_FIT_SHARE)
        tuning = allowed[cut:]
        staged, _ = fit(f"{name} trees", allowed[:cut], tuning, TREE_COUNTS[-1], TREE_COUNTS)
        trees = bridge.choose_trees(staged, data.labels[tuning])
        scores, facts = fit(f"{name} main", allowed, score, trees)
        mixed = np.random.default_rng(1).permutation(len(score))
        again, _ = fit(f"{name} main, scoring rows shuffled", allowed, score[mixed], trees)
        assert again[np.argsort(mixed)].tobytes() == scores.tobytes()
        result = lambda rows, values: score_window(ids[rows], times[rows], data.labels[rows], 1 / (1 + np.exp(-values[:, 0])))
        same = result(score, scores)
        order = np.lexsort((ids[score[mixed]], times[score[mixed]]))
        assert same == result(score[mixed][order], again[order])
        print(f"{name}: tuning rows after day {data.table.days[allowed[cut - 1]]}, {trees} trees chosen, "
              f"{len(score)} rows scored, same scores and reviews after shuffling, "
              f"peak {facts['peak_memory_bytes'] / 1e6:.0f} MB")
    print("Fits counted:", len(ledger.entries), {e["state"] for e in ledger.entries})

    job, big = invented(60_000)
    for label, limits in (("too slow", Limits(fit_seconds=3)), ("too much memory", Limits(worker_bytes=500 * 10**6))):
        guarded = Ledger(folder / f"{label}.json", limits)
        try:
            bridge.fit_and_score(folder / label, label, guarded, **job, **big, trees=1_000, seed=1, sampled=False)
            raise AssertionError(f"{label} was not stopped")
        except FitFailed as error:
            print(f"Limit test, {label}: stopped after {guarded.seconds:.1f} s. {str(error)[:150]}")


def invented(rows: int, scored: int = 70_000):
    """Same number of rows, columns and category values as the largest real fit. All values made up."""
    rng = np.random.default_rng(rows)
    total = rows + scored
    sizes = (11_735, 500, 103, 109, 309, 65, 60, 61, 5, 5, 5)
    codes = np.column_stack([np.minimum(rng.zipf(1.3, total), n) for n in sizes]).astype(np.int32)
    numbers = rng.lognormal(size=(total, 27)).astype(np.float32)
    numbers[rng.random((total, 27)) < .2] = np.nan
    risk = rng.normal(size=11_736)[codes[:, 0]] + rng.normal(size=501)[codes[:, 1]] + np.nan_to_num(numbers[:, 0])
    labels = (risk + 2 * rng.normal(size=total) > 6.5).astype(np.int8)
    whole = {"numbers": numbers, "categories": codes, "times": np.arange(total) + 1, "ids": np.arange(total)}
    fit = {k: v[:rows] for k, v in whole.items()} | {"labels": labels[:rows]}
    return {"kind": "synthetic", "last_fit_time": rows}, {"fit": fit, "score": {k: v[rows:] for k, v in whole.items()}}


def speed(folder: Path) -> None:
    ledger = Ledger(folder / "ledger.json")
    for rows, trees, sampled in ((50_000, 1_000, False), (285_426, 1_000, False), (285_426, 200, False),
                                 (285_426, 1_000, True)):
        job, parts = invented(rows)
        started = time.perf_counter()
        _, facts = bridge.fit_and_score(folder / "job", f"{rows} {trees} {sampled}", ledger, **job, **parts,
                                        trees=trees, seed=1, sampled=sampled)
        print(f"{rows:,} rows, {trees} trees, sampled {sampled}: {time.perf_counter() - started:.0f} s in all, "
              f"{facts['fit_seconds']:.0f} s fitting, {facts['score_seconds']:.2f} s scoring 70,000, "
              f"peak {facts['peak_memory_bytes'] / 1e9:.2f} GB, model {facts['model_bytes'] / 1e6:.0f} MB, "
              f"positives {parts['fit']['labels'].mean():.1%}", flush=True)


if __name__ == "__main__":
    with TemporaryDirectory() as temporary:
        (speed if "--speed" in sys.argv else path)(Path(temporary))
