"""Speed, memory, data quality and baseline compatibility on the training-only file.

  python docs/research/m2-feature-engineering/measure.py

No model is fitted and no score is made. The three encoding checks group values into LightGBM's
bins without labels, to learn memory use. Output holds totals only, never a payment.
"""

import json
from pathlib import Path
import pickle
import subprocess
import sys
import tempfile
import time

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from experiments.encoding import ENCODINGS, fit_encoder  # noqa: E402
from experiments.features import FAMILIES, NAMES  # noqa: E402
from experiments.measure import peak_memory_bytes  # noqa: E402
from experiments.plan import WINDOWS  # noqa: E402
from experiments.runner import load_training_data, window_rows  # noqa: E402

MB = 2**20


def clock(start):
    return f"{time.perf_counter() - start:.1f} s"


def compatibility(data):
    import joblib
    from experiments.source import file_sha256

    print("## Baseline compatibility")
    table, labels = data.table, data.labels
    report = json.loads((ROOT / "artifacts/p2_t3_stability_full/evaluation_report.json").read_text())
    for window, cohort in zip(WINDOWS, report["cohorts"]):
        fit, score = window_rows(table.days, window, 0)
        variant = next(v for v in cohort["variants"] if v["name"] == "full_permitted")
        old = next(r for r in variant["rankers"] if r["kind"] == "lightgbm")["parent"]
        encoder = fit_encoder("one_hot", table, fit)
        checks = {
            "fitting rows": len(fit) == variant["training_rows"],
            "fitting labels": np.bincount(labels[fit]).tolist()
                == [variant["training_class_counts"][k] for k in "01"],
            "scoring rows": len(score) == old["cohort"]["rows"],
            "scoring labels": int(labels[score].sum()) == old["cohort"]["positive_labels"],
            "every model column": list(encoder.names) == variant["feature_names"],
            "recorded reviews": old["capacities"]["0.01"]["reviewed"] == window.expected_reviews,
            "recorded found": old["capacities"]["0.01"]["tp"] == window.expected_found,
        }
        print(f"{window.name}: fit {len(fit):,} rows, score {len(score):,}, "
              f"{len(encoder.names):,} columns;", "all match" if all(checks.values()) else checks)
    path = ROOT / "artifacts/p2_t2_lightgbm_full/full_preprocessor.joblib"
    assert file_sha256(path) == "e093cf2bd4ca0fdbac256d83928f58660438836e9ad94b9e81f7a3dbbbb92cce"
    released = joblib.load(path)
    rows = np.arange(len(table.ids))
    new = fit_encoder("one_hot", table, rows).transform(table, rows).values
    old = released.transform(table.released)
    same = old.shape == new.shape and all(
        np.array_equal(getattr(old, part), getattr(new, part)) for part in ("data", "indices", "indptr"))
    print(f"Released preprocessor on all {len(rows):,} training rows: {old.shape[1]:,} columns, "
          f"{old.nnz:,} stored values;", "identical" if same else "DIFFERENT")


def encoding(data, name):
    import lightgbm

    table = data.table
    before = peak_memory_bytes()
    fit, score = window_rows(table.days, WINDOWS[2], 0)
    start = time.perf_counter()
    encoder = fit_encoder(name, table, fit, tuple(FAMILIES))
    fitted = clock(start)
    start = time.perf_counter()
    a, b = encoder.transform(table, fit), encoder.transform(table, score)
    moved = clock(start)
    size = sum(v.values.data.nbytes + (v.values.indices.nbytes + v.values.indptr.nbytes
               if hasattr(v.values, "indices") else 0) for v in (a, b))
    start = time.perf_counter()
    lightgbm.Dataset(a.values, categorical_feature=list(a.categorical) or "auto",
                     params={"verbosity": -1, "num_threads": 4, "max_bin": 255}).construct()
    print(f"## {name}, largest window, all families\n{a.values.shape[0]:,} + {b.values.shape[0]:,} "
          f"rows x {a.values.shape[1]:,} columns; learn {fitted}, convert {moved}, "
          f"size {size / MB:.0f} MB, group into bins {clock(start)}, "
          f"peak memory {peak_memory_bytes() / MB:.0f} MB (table alone {before / MB:.0f} MB)")
    if encoder.vocabularies:
        print("categories:", json.dumps(encoder.describe()["categories"]))
        later = [table.released[i] for i in score]
        for field in ("card1", "card2", "addr1", "P_emaildomain"):
            seen = encoder.vocabularies[field]
            present = [r[field] for r in later if r[field] not in (None, "")]
            print(f"  {field}: {np.mean([v not in seen.counts for v in present]):.2%} of later "
                  "known values were never seen while fitting")


def quality(data):
    recent, days = data.table.recent, data.table.days
    print("## The 23 inputs, days 1-100")
    keep = (days >= 1) & (days <= 100)
    early, late = days <= 20, (days >= 81) & keep
    print(f"{'input':24}{'missing':>9}{'d1-20':>8}{'d81-100':>9}{'median':>10}{'99%':>12}{'most':>13}")
    for i, name in enumerate(NAMES):
        column = recent[:, i]
        gone = np.isnan(column)
        known = column[keep & ~gone].astype(float)
        middle, high = np.percentile(known, (50, 99))
        print(f"{name:24}{gone[keep].mean():9.1%}{gone[early].mean():8.1%}{gone[late].mean():9.1%}"
              f"{middle:10.4g}{high:12.6g}{known.max():13.7g}")
    print("infinite values:", int(np.isinf(recent).sum()))


def scaling():
    from itertools import groupby
    from experiments.features import RecentBehaviour
    from experiments.source import stream_payments

    print("## Engine time as history grows")
    engine, start, last, done, step = RecentBehaviour(), time.perf_counter(), 0.0, 0, 70_000
    marks = [step * i for i in range(1, 6)]
    for _, group in groupby(stream_payments(), key=lambda row: row["TransactionDT"]):
        rows = list(group)
        engine.process_timestamp(rows)
        done += len(rows)
        if marks and done >= marks[0]:
            now = time.perf_counter() - start
            print(f"{marks.pop(0):>8,} payments: {(now - last) / step * 1e6:.0f} microseconds each")
            last = now
    print(f"peak memory with no output kept: {peak_memory_bytes() / MB:.0f} MB")


def main():
    if len(sys.argv) > 1:
        job, path = sys.argv[1:]
        if job == "scaling":
            return scaling()
        data = pickle.loads(Path(path).read_bytes())  # Written moments ago by this script.
        return {"compatibility": compatibility, "quality": quality}.get(
            job, lambda d: encoding(d, job))(data)
    start = time.perf_counter()
    data = load_training_data()
    print(f"# Training-only file\n{len(data.labels):,} payments, days {data.table.days[0]}-"
          f"{data.table.days[-1]}; checked, replayed and loaded in {clock(start)}, "
          f"peak memory {peak_memory_bytes() / MB:.0f} MB", flush=True)
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "table.pickle"
        path.write_bytes(pickle.dumps(data, protocol=5))
        for jobs in (("compatibility", "quality", "native"), ("scaling", "one_hot", "native_grouped")):
            running = [subprocess.Popen([sys.executable, __file__, job, str(path)], cwd=ROOT, text=True,
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                        encoding="utf-8") for job in jobs]
            for process in running:
                print("\n" + process.communicate()[0].rstrip(), flush=True)
                if process.returncode:
                    raise SystemExit("a check failed")
    assert set(ENCODINGS) == {"one_hot", "native", "native_grouped"}


if __name__ == "__main__":
    main()
