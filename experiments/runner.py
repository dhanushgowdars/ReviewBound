"""Run the matrix in order, one arm at a time, with results that can be resumed safely.

There is no path argument for data. Real runs read only the verified training-only source and
rehearsals use invented payments. The held-out periods are not reachable from here.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
import importlib.metadata
import json
import hashlib
import os
from pathlib import Path
import platform
import re
import subprocess
import time

import numpy as np

from experiments import plan, source
from experiments.encoding import fit_encoder
from experiments.features import FAMILIES
from experiments.measure import MemoryWatch
from experiments.plan import BASELINE, REVISED, Setup, WINDOWS
from experiments.scoring import choose_anchor, compare, family_rule, found, promotion_rules, score_window
from experiments.table import FeatureTable, build_table
from pipeline.train_lightgbm import chronological_tail_boundary


ROOT = source.ROOT
OUTPUT = ROOT / "artifacts" / "experiments"
CODE = ("core/features.py", "core/review_policy.py", "pipeline/preprocess.py",
        "pipeline/metrics.py", "pipeline/bootstrap.py", "pipeline/evaluate_stability.py",
        "pipeline/train_lightgbm.py", "experiments/features.py", "experiments/table.py",
        "experiments/encoding.py", "experiments/plan.py", "experiments/scoring.py",
        "experiments/source.py", "experiments/trainers.py", "experiments/runner.py")


class RunRefused(RuntimeError):
    """The run would mix, overwrite or trust something it must not."""


@dataclass(frozen=True)
class RunData:
    kind: str  # "training_only" or "synthetic"
    table: FeatureTable
    labels: np.ndarray
    identity: dict[str, str]


def load_data(directory: Path, contract: source.TrainingContract, kind: str) -> RunData:
    manifest = source.verify_training_source(directory, contract)
    table = build_table(source.stream_payments(directory, contract))
    by_id = source.load_training_labels(directory, contract)
    if set(by_id) != set(table.ids.tolist()):
        raise source.SourceRejected("labels and payments have different IDs")
    if (np.diff(table.times) < 0).any() or table.times[-1] > contract.train_end:
        raise source.SourceRejected("payments leave the training period")
    return RunData(kind, table, np.array([by_id[i] for i in table.ids.tolist()], np.int8),
                   dict(manifest["files_sha256"]))


def load_training_data() -> RunData:
    """The only real data this package can open."""
    return load_data(source.TRAINING_DIRECTORY, source.FROZEN_TRAINING, "training_only")


# ---- one setup ---------------------------------------------------------------------------

def window_rows(days: np.ndarray, window: plan.Window, gap_days: int) -> tuple[np.ndarray, np.ndarray]:
    fit = np.flatnonzero((days >= window.fit_first) & (days <= window.fit_last - gap_days))
    score = np.flatnonzero((days >= window.score_first) & (days <= window.score_last))
    if not len(fit) or not len(score) or days[fit].max() >= days[score].min():
        raise ValueError("fitting days must exist and come before scoring days")
    return fit, score


def fitting_rows(days: np.ndarray, window: plan.Window, setup: Setup) -> np.ndarray:
    """The rows a setup may fit on. The two controls only differ in which rows they give up."""
    before_gap, score = window_rows(days, window, setup.gap_days)
    if setup.fit_choice == "before_gap":
        return before_gap
    everything, _ = window_rows(days, window, 0)
    if setup.fit_choice == "recent_days":
        return everything[days[everything] >= window.fit_first + setup.gap_days]
    drawn = np.random.default_rng([setup.seed, window.fit_last]).choice(
        len(everything), len(before_gap), replace=False)
    return everything[np.sort(drawn)]


def _size(values: object) -> int:
    parts = [getattr(values, name) for name in ("data", "indices", "indptr")] \
        if hasattr(values, "indptr") else [values]
    return sum(part.nbytes for part in parts)


def code_commit() -> str:
    """The commit being run, marked if tracked files differ from it."""
    git = lambda *words: subprocess.run(["git", *words], cwd=ROOT, capture_output=True, text=True)
    commit = git("rev-parse", "HEAD").stdout.strip() or "unknown"
    return commit + ("" if git("diff", "--quiet", "HEAD").returncode == 0 else " with changes")


def run_setup(data: RunData, setup: Setup, stage: str, trainer) -> tuple[dict, dict[str, bytes]]:
    """Return the shareable result and the private files: scores and models."""
    if trainer.data_kind != data.kind:
        raise RunRefused(f"the {trainer.name} trainer may not use {data.kind} data")
    table, labels = data.table, data.labels
    encode = lambda rows: fit_encoder(setup.encoding, table, rows, setup.families,
                                      released_history=setup.released_history,
                                      without_inputs=setup.without_inputs)
    windows, private = [], {}
    for window in WINDOWS:
        started, cpu = time.perf_counter(), time.process_time()
        choose_seconds = 0.0
        fit, score = fitting_rows(table.days, window, setup), window_rows(table.days, window, 0)[1]
        trees, inner = setup.training.trees, None
        if trees is None:
            # Choose the tree count on the last fifth of the fitting rows, never on scoring days.
            cut = chronological_tail_boundary(table.times[fit].tolist(),
                                              prefix_fraction=plan.INNER_FIT_SHARE)
            head, tail = fit[:cut], fit[cut:]
            encoder = encode(head)
            inputs = (encoder.transform(table, head), labels[head],
                      encoder.transform(table, tail), labels[tail])
            choosing = time.perf_counter()
            trees = trainer.choose_trees(stage, setup.training, setup.seed, *inputs)
            choose_seconds = time.perf_counter() - choosing
            del inputs
            inner = {"fit_rows": len(head), "stop_rows": len(tail),
                     "stop_days": [int(table.days[tail[0]]), int(table.days[tail[-1]])]}
        encoder = encode(fit)
        fit_values, score_values = encoder.transform(table, fit), encoder.transform(table, score)
        fitted = trainer.fit_predict(
            stage, setup.training, trees, setup.seed, fit_values, labels[fit], score_values)
        prepared = time.perf_counter() - started - choose_seconds \
            - fitted.fit_seconds - fitted.predict_seconds
        scores_file = np.asarray(fitted.scores, "<f8").tobytes()
        model_file = fitted.model_text.encode()
        private[f"{window.name}.scores"] = scores_file
        private[f"{window.name}.model.txt"] = model_file
        measured = score_window(table.ids[score], table.times[score], labels[score], fitted.scores)
        windows.append({
            "window": window.name,
            "fit_rows": len(fit),
            "fit_positives": int(labels[fit].sum()),
            "fit_days": [int(table.days[fit[0]]), int(table.days[fit[-1]])],
            "early_stopping": inner,
            "trees": int(trees),
            "encoder": encoder.describe(),
            "columns_by_input": _by_input(encoder, fitted.facts),
            "matrix_bytes": [_size(fit_values.values), _size(score_values.values)],
            "score": measured,
            "private_sha256": {"scores": hashlib.sha256(scores_file).hexdigest(),
                               "model": hashlib.sha256(model_file).hexdigest()},
            "model_bytes": len(model_file),
            "timing": {"prepare": round(prepared, 3), "choose_trees": round(choose_seconds, 3),
                       "fit": round(fitted.fit_seconds, 3),
                       "predict": round(fitted.predict_seconds, 3),
                       "cpu": round(time.process_time() - cpu, 3)},
            "seconds": round(time.perf_counter() - started, 3),
        })
    return {"setup": json.loads(json.dumps(asdict(setup))), "setup_sha256": setup.sha256(),
            "stage": stage, "windows": windows, "code_commit": code_commit(),
            "seconds": round(sum(w["seconds"] for w in windows), 3)}, private


def _by_input(encoder, facts: dict[str, object]) -> dict[str, object]:
    """Add up what the model reports per column to one line per input."""
    if not facts:
        return {}
    total: dict[str, list] = {}
    for name, splits, gain in zip(encoder.names, facts["splits"], facts["gain"], strict=True):
        line = total.setdefault(encoder.source_of(name), [0, 0, 0.0])
        for i, value in enumerate((1, splits, gain)):
            line[i] += value
    return {"columns_splits_gain": {name: [a, b, round(c, 1)] for name, (a, b, c) in total.items()},
            "categories_kept_by_lightgbm": facts["categories_kept_by_lightgbm"],
            "trees_built": facts["trees_built"]}


# ---- results on disk ---------------------------------------------------------------------

def output_directory(name: str, root: Path = OUTPUT) -> Path:
    if not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,39}", name):
        raise RunRefused("run names use lowercase letters, digits and hyphens")
    released = (ROOT / "artifacts").resolve()
    target = (Path(root) / name).resolve()
    if target.is_relative_to(released) and not target.is_relative_to(OUTPUT.resolve()):
        raise RunRefused("released artifacts are read-only")
    return target


def _write(path: Path, value: dict[str, object]) -> None:
    """Write whole or not at all, sealed with its own hash."""
    body = {"content": value, "sha256": plan.digest(value)}
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(body, indent=1, sort_keys=True), encoding="utf-8")
    os.replace(temporary, path)


def _read(path: Path) -> dict[str, object]:
    try:
        body = json.loads(path.read_text(encoding="utf-8"))
        content = body["content"]
        intact = body["sha256"] == plan.digest(content)
    except (ValueError, KeyError, TypeError) as error:
        raise RunRefused(f"{path.name} is damaged") from error
    if not intact:
        raise RunRefused(f"{path.name} was changed after it was written")
    return content


@contextmanager
def _single_run(directory: Path):
    """An operating-system lock: it disappears if the process dies."""
    with (directory / "run.lock").open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RunRefused("another run is using this folder") from error
        yield


def run_identity(data: RunData, trainer) -> dict[str, object]:
    packages = ("lightgbm", "numpy", "scipy", "scikit-learn")
    return {"plan_version": plan.PLAN_VERSION, "plan_sha256": plan.plan_sha256(),
            "trainer": trainer.name, "data_kind": data.kind, "data": data.identity,
            "code": {name: source.file_sha256(ROOT / name) for name in CODE},
            "versions": {"python": platform.python_version(),
                         **{name: importlib.metadata.version(name) for name in packages}}}


class _Results:
    """Runs a setup once. Asking again, or resuming, returns the stored result."""

    def __init__(self, directory: Path, data: RunData, trainer, limit: float,
                 log: Callable[[str], None], most_fits: int, extra: dict | None = None) -> None:
        self.directory, self.data, self.trainer, self.limit, self.log = (
            directory, data, trainer, limit, log)
        self.fits, self.most_fits = 0, most_fits
        identity = run_identity(data, trainer) | (extra or {})
        directory.mkdir(parents=True, exist_ok=True)
        marker = directory / "run.json"
        if marker.exists():
            if _read(marker) != identity:
                raise RunRefused("this folder belongs to different code, data or plan; "
                                 "use a new run name")
        elif any(entry.name != "run.lock" for entry in directory.iterdir()):
            raise RunRefused("the output folder is not empty and is not a run")
        else:
            _write(marker, identity)
        self.spent = 0.0
        self.fresh = 0

    def get(self, arm: str, stage: str, setup: Setup) -> dict[str, object]:
        path = self.directory / f"setup-{setup.sha256()[:16]}.json"
        failure = self.directory / f"failed-{path.name}"
        if path.exists():
            result = _read(path)
            if result["setup_sha256"] != setup.sha256():
                raise RunRefused(f"{path.name} holds a different setup")
            for window in WINDOWS:
                read_private(self.directory, result, window.name)
            self.spent += result["seconds"]
        else:
            if self.spent >= self.limit:
                raise TimeLimitReached(arm)
            started = time.perf_counter()
            try:
                with MemoryWatch() as memory:
                    result, private = run_setup(self.data, setup, stage, self.trainer)
                result["peak_memory_bytes"] = memory.peak
                folder = private_folder(self.directory, setup.sha256())
                folder.mkdir(exist_ok=True)
                for name, content in private.items():
                    (folder / name).write_bytes(content)
            except Exception as error:
                _write(failure, {"arm": arm, "error": type(error).__name__, "detail": str(error),
                                 "seconds": round(time.perf_counter() - started, 3)})
                raise
            _write(path, result)
            failure.unlink(missing_ok=True)
            self.spent += result["seconds"]
            self.fresh += 1
        self.fits += len(WINDOWS) * (1 if setup.training.trees else 2)
        left = max(self.most_fits - self.fits, 0)
        self.log(f"{arm}: found {found(result)} = {sum(found(result))}. {self.fits} fits done, at most "
                 f"{left} left, {self.spent / 60:.1f} min used, about "
                 f"{self.spent / self.fits * left / 60:.1f} min to go")
        return result


def private_folder(directory: Path, setup_sha256: str) -> Path:
    return directory / f"private-{setup_sha256[:16]}"


def read_private(directory: Path, result: dict, window: str) -> np.ndarray:
    """Load one window's scores after checking them and the model against the sealed result."""
    folder = private_folder(directory, result["setup_sha256"])
    expected = next(w for w in result["windows"] if w["window"] == window)["private_sha256"]
    for kind, name in (("scores", f"{window}.scores"), ("model", f"{window}.model.txt")):
        path = folder / name
        if not path.is_file() or source.file_sha256(path) != expected[kind]:
            raise RunRefused(f"private file {name} is missing or was changed")
    return np.fromfile(folder / f"{window}.scores", "<f8")


class TimeLimitReached(RuntimeError):
    pass


# ---- the staged plan ---------------------------------------------------------------------

def execute(data: RunData, trainer, directory: Path, *, limit: float = plan.TIME_LIMIT_SECONDS,
            log: Callable[[str], None] = lambda text: None, through: str = "H",
            ) -> dict[str, object]:
    """Follow plan.matrix() and return every decision. Rejected arms are recorded too.

    `through="C"` stops after the encoding and training grid, which is milestone M3a.
    """
    if through not in ("C", "H"):
        raise ValueError("a run ends after stage C or stage H")
    most_fits = sum(arm.fits_per_window[1] for arm in plan.matrix() if arm.stage <= through) * 3
    if trainer.data_kind != data.kind:
        raise RunRefused(f"the {trainer.name} trainer may not use {data.kind} data")
    directory.mkdir(parents=True, exist_ok=True)
    with _single_run(directory):
        results = _Results(directory, data, trainer, limit, log, most_fits)
        arms: dict[str, dict[str, object]] = {}
        summary = {"trainer": trainer.name, "arms": arms}
        try:
            _follow_plan(results, arms, summary, through,
                         check_baseline=data.kind == "training_only")
        except TimeLimitReached as stop:
            summary["status"] = f"stopped at the time limit before {stop}"
        summary.setdefault("status", "complete")
        summary["machine_seconds"] = round(results.spent, 1)
        summary["setups_run_now"] = results.fresh
        _write(directory / f"summary-{through}.json", summary)
        return summary


def _follow_plan(results: _Results, arms: dict, summary: dict, through: str,
                 *, check_baseline: bool) -> None:
    baseline = results.get("A0", "A", BASELINE)
    reviews = [w["score"]["capacities"]["0.01"]["reviewed"] for w in baseline["windows"]]
    arms["A0"] = {"found": found(baseline), "reviews": reviews}
    if check_baseline and (found(baseline) != [w.expected_found for w in WINDOWS]
                           or reviews != [w.expected_reviews for w in WINDOWS]):
        arms["A0"]["decision"] = "failed to reproduce"
        summary["status"] = "stopped: the baseline was not reproduced"
        return
    arms["A0"]["decision"] = "baseline" if check_baseline else "baseline, rehearsal only"
    leader, leading = BASELINE, baseline

    def judge(arm: str, stage: str, setup: Setup, reference: dict, rule=family_rule):
        result = results.get(arm, stage, setup)
        comparison = compare(result, reference)
        passed = rule(comparison)
        arms[arm] = {"setup": result["setup_sha256"], "comparison": comparison,
                     "decision": "passed" if passed else "rejected"}
        return result, passed

    def skip(arm: str, why: str) -> None:
        arms[arm] = {"decision": f"skipped: {why}"}

    # B and C: two factors, crossed, so each effect can be read on its own.
    grid = {("one_hot", "original"): baseline}
    best = None
    for arm, stage, encoding, training in (
        ("B1", "B", "native", plan.ORIGINAL), ("B2", "B", "native_grouped", plan.ORIGINAL),
        ("C1", "C", "one_hot", REVISED), ("C2", "C", "native", REVISED),
        ("C3", "C", "native_grouped", REVISED),
    ):
        setup = replace(BASELINE, encoding=encoding, training=training)
        result, passed = judge(arm, stage, setup, baseline)
        grid[encoding, training.name] = result
        if passed and (best is None or sum(found(result)) > sum(found(best[1]))):
            best = setup, result, arm
    summary["encoding_by_training"] = {
        f"{encoding} / {training}": sum(found(result)) for (encoding, training), result in grid.items()}
    if best:
        leader, leading = best[:2]
        arms[best[2]]["decision"] = "leader"
    if through == "C":
        summary["anchor"] = choose_anchor({
            name: grid[encoding, training] for name, (encoding, training) in {
                "A0": ("one_hot", "original"), "A1": ("one_hot", "revised"),
                "A2": ("native", "original"), "A3": ("native", "revised"),
                "A4": ("native_grouped", "original"), "A5": ("native_grouped", "revised"),
            }.items()})
        summary["status"] = "complete through stage C"
        return

    # D to H0: add families, keeping each only if it passes.
    for arm, stage, families in (("D1", "D", ("velocity",)), ("E1", "E", ("amount",)),
                                 ("F1", "F", ("change", "sharing")), ("G1", "G", ("time",)),
                                 ("H0", "H", tuple(FAMILIES))):
        setup = leader.with_families(*families)
        if setup == leader:
            skip(arm, "the leader already has every family")
            continue
        result, passed = judge(arm, stage, setup, leading)
        if passed:
            leader, leading = setup, result
            arms[arm]["decision"] = "leader"

    if leader == BASELINE:
        summary["status"] = "complete: nothing beat the released model, so keep it"
        summary["finalist"] = None
        for arm in plan.matrix():
            if arm.id not in arms:
                skip(arm.id, "there is no finalist to refine or check")
        return

    # H1 to H6: take one part away at a time.
    for i, name in enumerate((*FAMILIES, "released_history"), 1):
        setup = leader.without(name)
        if setup == leader:
            skip(f"H{i}", f"the leader does not use {name}")
            continue
        result, passed = judge(f"H{i}", "H", setup, leading, lambda c: c["extra_found"] >= 0)
        if passed:
            leader, leading = setup, result
            arms[f"H{i}"]["decision"] = f"dropped {name}"
        else:
            arms[f"H{i}"]["decision"] = f"kept {name}"
    best = None
    for i, training in enumerate(plan.tuning_draws(), 1):
        setup = replace(leader, training=training)
        result, passed = judge(f"T{i:02d}", "H", setup, leading)
        if passed and (best is None or sum(found(result)) > sum(found(best[1]))):
            best = setup, result, f"T{i:02d}"
    if best:
        leader, leading = best[:2]
        arms[best[2]]["decision"] = "leader"

    # P1 to P6: does the final leader deserve promotion?
    main = compare(leading, baseline)
    sampled = lambda setup, seed: replace(setup, seed=seed, training=replace(
        setup.training, name=setup.training.name + "-sampled", row_share=plan.ROBUST_ROW_SHARE))
    paired = []
    for i, seed in enumerate(plan.SEEDS, 1):
        reference = results.get(f"P{i} A0", "H", sampled(BASELINE, seed))
        paired.append(judge_pair(results, f"P{i}", sampled(leader, seed), reference, arms))
    late = results.get("P6 A0", "H", replace(BASELINE, gap_days=plan.LABEL_GAP_DAYS))
    late_labels = judge_pair(results, "P6", replace(leader, gap_days=plan.LABEL_GAP_DAYS), late, arms)
    summary["finalist"] = {
        "setup": leading["setup"], "setup_sha256": leader.sha256(), "against_released": main,
        "other_budgets": {c: compare(leading, baseline, c) for c in ("0.005", "0.02", "0.05")},
        "promotion": promotion_rules(main, paired, late_labels),
        "setups_compared": sum("comparison" in arm for arm in arms.values()),
    }
    skip("I1", "CatBoost belongs to a later stage")
    skip("J1", "locked until the owner approves it separately")


def judge_pair(results: _Results, arm: str, setup: Setup, reference: dict, arms: dict) -> dict:
    result = results.get(arm, "H", setup)
    comparison = compare(result, reference)
    arms[arm] = {"setup": result["setup_sha256"], "comparison": comparison,
                 "decision": "gain" if comparison["extra_found"] > 0 else "no gain"}
    return comparison
