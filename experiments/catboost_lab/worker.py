"""One CatBoost fit, run by the separate CatBoost environment. Needs nothing from this project.

  python worker.py <job folder>

The job folder holds job.json, fit.npz and score.npz. Scoring labels are not part of a job, so they
cannot reach the model. Any extra array, field or changed setting is refused.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

# Project data stays locked until the owner approves M3c-2B.
AUTHORISED_KINDS = frozenset({"synthetic"})
FIT_ARRAYS = frozenset({"numbers", "categories", "labels", "times", "ids"})
SCORE_ARRAYS = frozenset({"numbers", "categories", "times", "ids"})
JOB_FIELDS = frozenset({"kind", "trees", "seed", "sampled", "last_fit_time", "staged", "memory_bytes"})
SAMPLE_SHARE = 0.9
# Only label statistics, computed row by row in time order. The usual extra, "Counter", is left out:
# it describes every fitting row with counts taken over later fitting rows too.
STATISTIC = ("Borders:CtrBorderCount=15:CtrBorderType=Uniform:TargetBorderCount=1:"
             "TargetBorderType=MinEntropy:Prior=0/1:Prior=0.5/1:Prior=1/1")


class JobRefused(RuntimeError):
    pass


def settings(trees: int, seed: int, sampled: bool) -> dict[str, object]:
    chosen = dict(
        iterations=trees, loss_function="Logloss", boosting_type="Plain", depth=6, learning_rate=0.07,
        l2_leaf_reg=3, random_strength=1, rsm=1, border_count=254, nan_mode="Min",
        grow_policy="SymmetricTree", has_time=True, one_hot_max_size=10, max_ctr_complexity=2,
        simple_ctr=[STATISTIC], combinations_ctr=[STATISTIC], counter_calc_method="SkipTest",
        boost_from_average=False, model_size_reg=0.5, task_type="CPU", random_seed=seed, bootstrap_type="No")
    if sampled:
        chosen |= dict(bootstrap_type="Bernoulli", subsample=SAMPLE_SHARE, sampling_frequency="PerTree")
    return chosen


def check_job(job: dict, fit: dict, score: dict) -> None:
    if set(job) != JOB_FIELDS or set(fit) != FIT_ARRAYS or set(score) != SCORE_ARRAYS:
        raise JobRefused("the job holds missing or unexpected parts")
    if job["kind"] not in AUTHORISED_KINDS:
        raise JobRefused(f"{job['kind']} data is not approved for CatBoost")
    for name, part in (("fit", fit), ("score", score)):
        if len({len(values) for values in part.values()}) != 1 or not len(part["ids"]):
            raise JobRefused(f"{name} arrays must have the same, non-zero length")
        if len(set(part["ids"].tolist())) != len(part["ids"]):
            raise JobRefused(f"{name} IDs must be unique")
    if (np.diff(fit["times"]) <= 0).any():
        raise JobRefused("fitting rows must be in time order, with one row per second")
    if fit["times"][-1] > job["last_fit_time"]:
        raise JobRefused("a row after the last allowed fitting time was sent")
    if job["last_fit_time"] >= score["times"].min():
        raise JobRefused("fitting must end before scoring starts")
    if set(np.unique(fit["labels"]).tolist()) != {0, 1}:
        raise JobRefused("fitting needs both labels, coded 0 and 1")
    if job["staged"] and (max(job["staged"]) != job["trees"] or sorted(set(job["staged"])) != job["staged"]):
        raise JobRefused("tree counts must rise and end at the fitted count")


def pool(part: dict, labels=None):
    import catboost
    import pandas

    frame = pandas.DataFrame(part["numbers"], columns=[f"n{i}" for i in range(part["numbers"].shape[1])])
    names = []
    for i in range(part["categories"].shape[1]):
        names.append(f"c{i}")
        frame[f"c{i}"] = part["categories"][:, i].astype(np.int64)
    return catboost.Pool(frame, labels, cat_features=names)


def table_totals(model, work: Path) -> set[tuple[int, int]]:
    """For every category table saved in the model: how many rows it counted, and the last class."""
    path = work / "model.json"
    model.save_model(str(path), format="json")
    tables = json.loads(path.read_text(encoding="utf-8")).get("ctr_data") or {}
    path.unlink()
    empty, totals = str(2**64 - 1), set()  # `empty` marks an unused slot. It repeats another entry.
    for table in tables.values():
        stride, values = table["hash_stride"], table["hash_map"]
        kept = [values[i + 1:i + stride] for i in range(0, len(values), stride) if values[i] != empty]
        totals.add((sum(sum(entry) for entry in kept), sum(entry[-1] for entry in kept)))
    return totals


def check_model(model, wanted: dict, labels: np.ndarray, work: Path) -> dict[str, object]:
    """Compare the model's own record with the plan, and count the rows behind its statistics.

    Every table must cover exactly the fitting rows and their positives, no more and no fewer."""
    used = model.get_all_params()
    different = {}
    for name, value in wanted.items():
        got = used.get(name)
        same = abs(got - value) < 1e-6 if isinstance(value, float) and isinstance(got, (int, float)) \
            else got == value
        if not same:
            different[name] = got
    if different or model.tree_count_ != wanted["iterations"]:
        raise JobRefused(f"the model was not trained as planned: {different}, {model.tree_count_} trees")
    expected, totals = (len(labels), int(labels.sum())), table_totals(model, work)
    if totals - {expected}:
        raise JobRefused(f"category statistics cover {sorted(totals)} (rows, positives), not {expected}")
    return {"parameters": used, "rows_behind_statistics": sorted(total for total, _ in totals)}


def limit_memory(limit: int):
    """Put this process and any children in a Windows job with a hard limit. Returns a peak reader."""
    import ctypes
    from ctypes import wintypes

    class Basic(ctypes.Structure):
        _fields_ = [("a", ctypes.c_int64), ("b", ctypes.c_int64), ("LimitFlags", wintypes.DWORD),
                    ("c", ctypes.c_size_t), ("d", ctypes.c_size_t), ("e", wintypes.DWORD),
                    ("f", ctypes.c_size_t), ("g", wintypes.DWORD), ("h", wintypes.DWORD)]

    class Extended(ctypes.Structure):
        _fields_ = [("basic", Basic), ("io", ctypes.c_uint64 * 6), ("ProcessMemoryLimit", ctypes.c_size_t),
                    ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcess", ctypes.c_size_t),
                    ("PeakJob", ctypes.c_size_t)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = kernel.GetCurrentProcess.restype = wintypes.HANDLE
    kernel.AssignProcessToJobObject.argtypes = (wintypes.HANDLE, wintypes.HANDLE)
    kernel.SetInformationJobObject.argtypes = (wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    kernel.QueryInformationJobObject.argtypes = (
        wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p)
    handle, info = kernel.CreateJobObjectW(None, None), Extended()
    info.basic.LimitFlags, info.JobMemoryLimit = 0x200, limit  # 0x200: limit the whole job.
    if not (handle and kernel.SetInformationJobObject(handle, 9, ctypes.byref(info), ctypes.sizeof(info))
            and kernel.AssignProcessToJobObject(handle, kernel.GetCurrentProcess())):
        raise JobRefused("the memory limit could not be set")

    def peak() -> int:
        kernel.QueryInformationJobObject(handle, 9, ctypes.byref(info), ctypes.sizeof(info), None)
        return int(info.PeakJob)
    return peak


def run(job: dict, fit: dict, score: dict, work: Path) -> tuple[np.ndarray, dict[str, object]]:
    """Scores have one row per payment and one column per tree count asked for."""
    from catboost import CatBoostClassifier

    check_job(job, fit, score)
    wanted = settings(job["trees"], job["seed"], job["sampled"])
    model = CatBoostClassifier(**wanted, thread_count=4, allow_writing_files=False, verbose=0)
    started = time.perf_counter()
    model.fit(pool(fit, fit["labels"]))  # No evaluation set, ever.
    fitted = time.perf_counter()
    facts = check_model(model, wanted, fit["labels"], work)
    checked = time.perf_counter()
    data = pool(score)
    scores = np.column_stack([
        model.predict(data, prediction_type="RawFormulaVal", ntree_end=n, thread_count=4)
        for n in job["staged"] or [job["trees"]]])
    done = time.perf_counter()
    model.save_model(str(work / "model.cbm"))
    return scores, facts | {
        "fit_seconds": fitted - started, "score_seconds": done - checked,
        "model_sha256": hashlib.sha256((work / "model.cbm").read_bytes()).hexdigest(),
        "model_bytes": (work / "model.cbm").stat().st_size}


def main(folder: Path) -> None:
    job = json.loads((folder / "job.json").read_text(encoding="utf-8"))
    peak = limit_memory(job["memory_bytes"])
    parts = []
    for name in ("fit", "score"):
        with np.load(folder / f"{name}.npz", allow_pickle=False) as file:
            parts.append({key: file[key] for key in file.files})
    import catboost

    scores, facts = run(job, *parts, folder)
    np.save(folder / "scores.npy", scores)
    facts |= {"peak_memory_bytes": peak(), "catboost": catboost.__version__,
              "python": sys.version.split()[0], "numpy": np.__version__,
              "scores_sha256": hashlib.sha256(scores.tobytes()).hexdigest()}
    (folder / "facts.json").write_text(json.dumps(facts, indent=1, sort_keys=True), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
