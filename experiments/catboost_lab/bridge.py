"""The project side of a CatBoost fit: prepare a job, enforce the limits, read the scores back."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import json
import os
from pathlib import Path
import subprocess
import time

import numpy as np

from experiments.encoding import Encoded

WORKER = Path(__file__).with_name("worker.py")
LAB_PYTHON = Path(__file__).resolve().parents[3] / "ReviewBound-catboost-env" / "Scripts" / "python.exe"
TREE_COUNTS = (200, 400, 600, 800, 1_000)
MOST_FITS, MOST_SECONDS, FIT_SECONDS = 86, 4 * 3_600, 15 * 60
# 6 GB in all: 5 for CatBoost and its children, 1 for the project process.
WORKER_BYTES = 5 * 10**9


class LimitReached(RuntimeError):
    pass


class FitFailed(RuntimeError):
    pass


@dataclass(frozen=True)
class Limits:
    fits: int = MOST_FITS
    seconds: float = MOST_SECONDS
    fit_seconds: float = FIT_SECONDS
    worker_bytes: int = WORKER_BYTES


class Ledger:
    """Counts every started fit on disk before it runs, so a crash cannot hide one."""

    def __init__(self, path: Path, limits: Limits = Limits()):
        self.path, self.limits = path, limits
        self.entries = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
        for entry in self.entries:
            if entry["state"] == "started":  # The computer or run stopped here. Charge the full time.
                entry |= {"state": "interrupted", "seconds": limits.fit_seconds}
        self._save()

    def _save(self) -> None:
        part = self.path.with_suffix(".part")
        part.write_text(json.dumps(self.entries, indent=1), encoding="utf-8")
        part.replace(self.path)

    @property
    def seconds(self) -> float:
        return sum(entry["seconds"] for entry in self.entries)

    def start(self, job: str) -> dict:
        earlier = [entry for entry in self.entries if entry["job"] == job]
        if any(entry["state"] == "done" for entry in earlier):
            raise LimitReached(f"{job} is already done")
        if len(earlier) >= 2:
            raise LimitReached(f"{job} failed twice. Only one identical retry is allowed")
        if len(self.entries) >= self.limits.fits:
            raise LimitReached("no fits left")
        if self.seconds + self.limits.fit_seconds > self.limits.seconds:
            raise LimitReached("a full-length fit would pass the total time limit")
        entry = {"job": job, "state": "started", "seconds": 0.0}
        self.entries.append(entry)
        self._save()
        return entry

    def finish(self, entry: dict, state: str, seconds: float) -> None:
        entry |= {"state": state, "seconds": round(seconds, 3)}
        self._save()


def one_row_per_second(times: np.ndarray, ids: np.ndarray) -> np.ndarray:
    """Positions of the smallest ID in each second. Labels are not an argument, on purpose.

    CatBoost feeds one payment's label into the next payment's statistics even inside one second.
    With one payment per second, "earlier row" and "strictly earlier second" mean the same thing.
    """
    order = np.lexsort((ids, times))
    return order[np.r_[True, np.diff(times[order]) > 0]]


def split(encoded: Encoded) -> dict[str, np.ndarray]:
    """Numbers as float32, category codes as integers. Codes are labels, never quantities."""
    kinds = np.isin(np.arange(len(encoded.names)), encoded.categorical)
    codes = encoded.values[:, kinds]
    if (codes != np.round(codes)).any() or (codes < 0).any():
        raise ValueError("category codes must be whole numbers from 0")
    return {"numbers": encoded.values[:, ~kinds], "categories": codes.astype(np.int32)}


def choose_trees(scores: np.ndarray, labels: np.ndarray, counts: Sequence[int] = TREE_COUNTS) -> int:
    """Best average precision on the inner tuning rows. A tie takes fewer trees."""
    from sklearn.metrics import average_precision_score

    if scores.shape != (len(labels), len(counts)):
        raise ValueError("one column of scores is needed for each tree count")
    values = [average_precision_score(labels, column) for column in scores.T]
    return counts[int(np.argmax(values))]  # argmax returns the first, which has the fewest trees.


def fit_and_score(
    folder: Path, name: str, ledger: Ledger, *, kind: str, fit: Mapping[str, np.ndarray],
    score: Mapping[str, np.ndarray], last_fit_time: int, trees: int, seed: int, sampled: bool,
    staged: Sequence[int] = (), python: Path = LAB_PYTHON, worker: Path = WORKER,
) -> tuple[np.ndarray, dict]:
    """Run one job. `score` has no place for labels; the worker refuses any extra array."""
    folder.mkdir(parents=True, exist_ok=True)
    for old in ("scores.npy", "facts.json", "model.cbm"):
        (folder / old).unlink(missing_ok=True)
    np.savez(folder / "fit.npz", **fit)
    np.savez(folder / "score.npz", **score)
    (folder / "job.json").write_text(json.dumps({
        "kind": kind, "trees": trees, "seed": seed, "sampled": sampled, "staged": list(staged),
        "last_fit_time": int(last_fit_time), "memory_bytes": ledger.limits.worker_bytes}), encoding="utf-8")
    entry, started = ledger.start(name), time.monotonic()
    log = (folder / "worker.log").open("w", encoding="utf-8")
    process = subprocess.Popen([str(python), "-I", str(worker), str(folder)], stdout=log, stderr=log)
    state = "failed"
    try:
        code = process.wait(ledger.limits.fit_seconds)
        state = "done" if code == 0 and (folder / "facts.json").exists() else "failed"
    except subprocess.TimeoutExpired:
        state = "too slow"
    finally:
        if process.poll() is None:  # Also reached on Ctrl+C. /T stops the children as well.
            if os.name == "nt":
                subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
            else:
                process.kill()
            process.wait()
        log.close()
        ledger.finish(entry, state, time.monotonic() - started)
    if state != "done":
        detail = (folder / "worker.log").read_text(encoding="utf-8", errors="replace").strip()
        raise FitFailed(f"{name}: {state}. {detail.splitlines()[-1] if detail else ''}")
    scores = np.load(folder / "scores.npy", allow_pickle=False)
    if len(scores) != len(score["ids"]) or not np.isfinite(scores).all():
        raise FitFailed(f"{name}: scores are missing or not finite")
    return scores, json.loads((folder / "facts.json").read_text(encoding="utf-8"))
