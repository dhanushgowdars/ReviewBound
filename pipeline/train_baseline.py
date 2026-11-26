"""Stream point-in-time features and fit the fixed P1-T5 logistic grid."""

from __future__ import annotations

import csv
import hashlib
import importlib.metadata
import json
import math
import os
import platform
import subprocess
import sys
import time
import warnings
from collections import Counter
from collections.abc import Callable, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import joblib
import numpy as np
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression

from core.features import ALLOWED_CURRENT_FIELDS, FeatureReplay
from pipeline.cohort import APPROVED_RULES
from pipeline.preprocess import FittedPreprocessor, fit_preprocessor
from pipeline.split import FROZEN_CONTRACT, period_for_time
from scripts.inspect_dataset import sha256_file


@dataclass(frozen=True)
class TrainingSettings:
    c_grid: tuple[float, ...] = (0.1, 1.0, 10.0)
    solver: str = "liblinear"
    penalty: str = "l2"
    seed: int = 20_261_126
    tolerance: float = 1e-4
    max_iterations: int = 1_000
    class_weight: str = "balanced"
    smoke_training_rows: int = 20_000
    smoke_validation_days: int = 2


DEFAULT_SETTINGS = TrainingSettings()
VALIDATION_RULE = next(rule for rule in APPROVED_RULES if rule.period == "validation")
ARTIFACT_RELOAD_TOLERANCE = 1e-12
PROVENANCE_FILES = (
    "core/features.py",
    "core/review_policy.py",
    "core/rules.py",
    "pipeline/cohort.py",
    "pipeline/evaluate_validation.py",
    "pipeline/metrics.py",
    "pipeline/preprocess.py",
    "pipeline/split.py",
    "pipeline/train_baseline.py",
    "scripts/inspect_dataset.py",
    "requirements.txt",
    "docs/FEATURE_CONTRACT.md",
    "docs/EVALUATION_CONTRACT.md",
)


@dataclass(frozen=True)
class CandidateModel:
    c: float
    model: LogisticRegression
    converged: bool
    convergence_warnings: tuple[str, ...]
    iterations: int
    fit_seconds: float


@dataclass(frozen=True)
class TrainingResult:
    preprocessor: FittedPreprocessor
    candidates: tuple[CandidateModel, ...]
    training_rows: int
    class_counts: dict[int, int]
    transform_shape: tuple[int, int]
    fit_seconds: float
    memory: dict[str, int | None]
    settings: TrainingSettings


@dataclass(frozen=True)
class RunData:
    mode: str
    source_sha256: str
    train_features: list[dict[str, object]]
    train_labels: list[int]
    validation_features: list[dict[str, object]]
    validation_ids: list[int]
    validation_times: list[int]
    validation_labels: list[int]
    validation_first_day: int
    validation_last_day: int
    validation_closed_before: int
    rows_read: int
    stream_seconds: float
    memory: dict[str, int | None]


def _binary_label(value: object) -> int:
    if isinstance(value, bool):
        raise ValueError("isFraud must be binary 0 or 1")
    try:
        label = int(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("isFraud must be binary 0 or 1") from exc
    if str(value).strip() not in {"0", "1"} or label not in (0, 1):
        raise ValueError("isFraud must be binary 0 or 1")
    return label


def read_permitted_label(
    period: str,
    eligible_validation: bool,
    loader: Callable[[], object],
) -> int | None:
    """Check period/cohort permission before invoking the label loader."""
    if period == "final_test":
        raise RuntimeError("final-test labels are forbidden during P1-T5")
    if period == "validation" and not eligible_validation:
        return None
    if period not in {"train", "validation"}:
        raise ValueError("period must be train, validation, or final_test")
    return _binary_label(loader())


def _process_memory_bytes() -> tuple[int | None, int | None]:
    if os.name != "nt":
        return None, None
    try:
        import ctypes
        from ctypes import wintypes

        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [
                ("cb", wintypes.DWORD),
                ("PageFaultCount", wintypes.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t),
                ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t),
                ("PeakPagefileUsage", ctypes.c_size_t),
            ]

        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        process = ctypes.windll.kernel32.GetCurrentProcess()
        ok = ctypes.windll.psapi.GetProcessMemoryInfo(
            process, ctypes.byref(counters), counters.cb
        )
        if not ok:
            return None, None
        return int(counters.WorkingSetSize), int(counters.PeakWorkingSetSize)
    except (AttributeError, OSError):
        return None, None


def _available_memory_bytes() -> int | None:
    if os.name != "nt":
        return None
    try:
        import ctypes

        class MemoryStatusEx(ctypes.Structure):
            _fields_ = [
                ("dwLength", ctypes.c_ulong),
                ("dwMemoryLoad", ctypes.c_ulong),
                ("ullTotalPhys", ctypes.c_ulonglong),
                ("ullAvailPhys", ctypes.c_ulonglong),
                ("ullTotalPageFile", ctypes.c_ulonglong),
                ("ullAvailPageFile", ctypes.c_ulonglong),
                ("ullTotalVirtual", ctypes.c_ulonglong),
                ("ullAvailVirtual", ctypes.c_ulonglong),
                ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
            ]

        status = MemoryStatusEx()
        status.dwLength = ctypes.sizeof(status)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
            return None
        return int(status.ullAvailPhys)
    except (AttributeError, OSError):
        return None


def memory_snapshot() -> dict[str, int | None]:
    working, peak = _process_memory_bytes()
    return {
        "process_working_set_bytes": working,
        "process_peak_working_set_bytes": peak,
        "system_available_physical_bytes": _available_memory_bytes(),
    }


def train_logistic_candidates(
    train_features: Sequence[dict[str, object]],
    train_labels: Sequence[int],
    *,
    settings: TrainingSettings = DEFAULT_SETTINGS,
) -> TrainingResult:
    """Fit preprocessing on train only, then fit every predefined candidate."""
    if len(train_features) != len(train_labels) or not train_features:
        raise ValueError("training features and labels must be nonempty and aligned")
    labels = np.asarray(train_labels, dtype=np.int8)
    counts = Counter(int(label) for label in labels)
    if set(counts) != {0, 1}:
        raise ValueError("training requires both binary classes")

    started = time.perf_counter()
    preprocessor = fit_preprocessor(train_features)
    transformed = preprocessor.transform(train_features)
    candidates = []
    for c_value in settings.c_grid:
        model = LogisticRegression(
            C=c_value,
            solver=settings.solver,
            penalty=settings.penalty,
            random_state=settings.seed,
            tol=settings.tolerance,
            max_iter=settings.max_iterations,
            class_weight=settings.class_weight,
        )
        candidate_started = time.perf_counter()
        with warnings.catch_warnings(record=True) as caught:
            warnings.simplefilter("always", ConvergenceWarning)
            model.fit(transformed, labels)
        convergence = tuple(
            str(item.message) for item in caught
            if issubclass(item.category, ConvergenceWarning)
        )
        iterations = int(np.max(model.n_iter_))
        candidates.append(CandidateModel(
            c=c_value,
            model=model,
            converged=not convergence and iterations < settings.max_iterations,
            convergence_warnings=convergence,
            iterations=iterations,
            fit_seconds=time.perf_counter() - candidate_started,
        ))
    return TrainingResult(
        preprocessor=preprocessor,
        candidates=tuple(candidates),
        training_rows=len(train_features),
        class_counts=dict(sorted(counts.items())),
        transform_shape=transformed.shape,
        fit_seconds=time.perf_counter() - started,
        memory=memory_snapshot(),
        settings=settings,
    )


def _source_code_hashes(root: Path) -> dict[str, str]:
    hashes = {}
    for relative in PROVENANCE_FILES:
        path = root / relative
        if not path.is_file():
            raise FileNotFoundError(f"required provenance file is missing: {relative}")
        hashes[relative] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def code_revision(root: Path) -> dict[str, object]:
    try:
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=root, check=True,
            capture_output=True, text=True,
        ).stdout.strip()
        dirty = bool(subprocess.run(
            ["git", "status", "--porcelain"], cwd=root, check=True,
            capture_output=True, text=True,
        ).stdout.strip())
    except (OSError, subprocess.CalledProcessError):
        head, dirty = "unavailable", None
    return {
        "git_head": head,
        "working_tree_dirty": dirty,
        "files_sha256": _source_code_hashes(root),
    }


def dependency_versions() -> dict[str, str]:
    names = ("numpy", "scipy", "scikit-learn", "joblib", "cloudpickle",
             "threadpoolctl", "narwhals")
    return {name: importlib.metadata.version(name) for name in names}


def python_runtime() -> dict[str, str]:
    return {
        "version": platform.python_version(),
        "implementation": platform.python_implementation(),
        "executable": sys.executable,
        "version_detail": sys.version,
    }


def stream_run_data(
    source: Path,
    mode: str,
    *,
    settings: TrainingSettings = DEFAULT_SETTINGS,
) -> RunData:
    """Stream needed columns through FeatureReplay, stopping before final test."""
    if mode not in {"smoke", "full"}:
        raise ValueError("mode must be smoke or full")
    source = Path(source)
    digest = sha256_file(source)
    if digest != FROZEN_CONTRACT.source_sha256:
        raise ValueError("transaction source SHA-256 disagrees with the frozen contract")

    started = time.perf_counter()
    replay = FeatureReplay()
    train_features: list[dict[str, object]] = []
    train_labels: list[int] = []
    validation_features: list[dict[str, object]] = []
    validation_ids: list[int] = []
    validation_times: list[int] = []
    validation_labels: list[int] = []
    rows_read = 0
    smoke_cutoff_day: int | None = None
    smoke_first_day: int | None = None
    smoke_last_day: int | None = None

    with source.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        required = ("TransactionID", "TransactionDT", "isFraud") + ALLOWED_CURRENT_FIELDS
        if not header or any(header.count(name) != 1 for name in required):
            raise ValueError("transaction CSV is missing a unique required P1-T5 column")
        indices = {name: header.index(name) for name in required}
        group_time: int | None = None
        group: list[tuple[list[str], dict[str, object]]] = []
        last_time: int | None = None
        stop = False
        full_row_limit = sum(FROZEN_CONTRACT.expected_counts[:2])

        def process_group() -> None:
            nonlocal smoke_cutoff_day, smoke_first_day, smoke_last_day, stop
            if not group:
                return
            relative_seconds = group_time
            assert relative_seconds is not None
            period = period_for_time(relative_seconds, FROZEN_CONTRACT)
            if period == "final_test":
                stop = True
                return
            vectors = replay.process_timestamp([item[1] for item in group])

            if mode == "full":
                if period == "train":
                    for (raw, _), vector in zip(group, vectors):
                        label = read_permitted_label(
                            "train", False,
                            lambda raw=raw: raw[indices["isFraud"]],
                        )
                        train_features.append(vector)
                        train_labels.append(label)
                else:
                    eligible = VALIDATION_RULE.includes(relative_seconds)
                    for (raw, row), vector in zip(group, vectors):
                        label = read_permitted_label(
                            "validation", eligible,
                            lambda raw=raw: raw[indices["isFraud"]],
                        )
                        if eligible:
                            validation_features.append(vector)
                            validation_ids.append(int(row["TransactionID"]))
                            validation_times.append(relative_seconds)
                            validation_labels.append(label)
                return

            day = relative_seconds // 86_400
            if smoke_cutoff_day is None:
                for (raw, _), vector in zip(group, vectors):
                    label = read_permitted_label(
                        "train", False,
                        lambda raw=raw: raw[indices["isFraud"]],
                    )
                    train_features.append(vector)
                    train_labels.append(label)
                if len(train_features) >= settings.smoke_training_rows:
                    smoke_cutoff_day = day
                    smoke_first_day = day + 1
                    smoke_last_day = smoke_first_day + settings.smoke_validation_days - 1
                return
            if day <= smoke_cutoff_day:
                return  # history update only for the remainder of the cutoff day
            assert smoke_first_day is not None and smoke_last_day is not None
            if day > smoke_last_day:
                stop = True
                return
            for (raw, row), vector in zip(group, vectors):
                label = read_permitted_label(
                    "train", False,
                    lambda raw=raw: raw[indices["isFraud"]],
                )
                validation_features.append(vector)
                validation_ids.append(int(row["TransactionID"]))
                validation_times.append(relative_seconds)
                validation_labels.append(label)

        for raw in reader:
            if len(raw) != len(header):
                raise ValueError("malformed transaction CSV row")
            relative_seconds = int(raw[indices["TransactionDT"]])
            if last_time is not None and relative_seconds < last_time:
                raise ValueError("transaction source must be chronological")
            if group_time is not None and relative_seconds != group_time:
                process_group()
                group.clear()
                if stop:
                    break
            row = {
                "TransactionID": raw[indices["TransactionID"]],
                "TransactionDT": raw[indices["TransactionDT"]],
                **{name: raw[indices[name]] for name in ALLOWED_CURRENT_FIELDS},
            }
            group_time = relative_seconds
            group.append((raw, row))
            last_time = relative_seconds
            rows_read += 1
            if mode == "full" and rows_read == full_row_limit:
                process_group()
                group.clear()
                break
        else:
            process_group()

    if sha256_file(source) != digest:
        raise ValueError("transaction source SHA-256 changed during P1-T5 streaming")
    if mode == "full":
        first_day, last_day = VALIDATION_RULE.first_day, VALIDATION_RULE.last_day
        closed_before = VALIDATION_RULE.end_exclusive
        if len(train_features) != FROZEN_CONTRACT.expected_counts[0]:
            raise ValueError("training row count disagrees with the frozen split")
        if len(validation_features) != VALIDATION_RULE.expected_eligible_count:
            raise ValueError("validation row count disagrees with D-007")
    else:
        if smoke_first_day is None or smoke_last_day is None:
            raise ValueError("smoke training target was not reached")
        first_day, last_day = smoke_first_day, smoke_last_day
        closed_before = (last_day + 1) * 86_400
        if not validation_features:
            raise ValueError("smoke validation slice is empty")
    if set(train_labels) != {0, 1}:
        raise ValueError("training slice must contain both classes")

    return RunData(
        mode=mode,
        source_sha256=digest,
        train_features=train_features,
        train_labels=train_labels,
        validation_features=validation_features,
        validation_ids=validation_ids,
        validation_times=validation_times,
        validation_labels=validation_labels,
        validation_first_day=first_day,
        validation_last_day=last_day,
        validation_closed_before=closed_before,
        rows_read=rows_read,
        stream_seconds=time.perf_counter() - started,
        memory=memory_snapshot(),
    )


def training_manifest(
    result: TrainingResult,
    data: RunData,
    root: Path,
    *,
    artifact_reload_verification: dict[str, object] | None = None,
    artifact_files_sha256: dict[str, str] | None = None,
) -> dict[str, object]:
    return {
        "schema_version": 2,
        "result_kind": "smoke" if data.mode == "smoke" else "validation",
        "source_sha256": data.source_sha256,
        "code_revision": code_revision(root),
        "python": python_runtime(),
        "dependencies": dependency_versions(),
        "settings": asdict(result.settings),
        "data": {
            "training_rows": result.training_rows,
            "training_class_counts": {str(k): v for k, v in result.class_counts.items()},
            "validation_rows": len(data.validation_ids),
            "validation_days": [data.validation_first_day, data.validation_last_day],
            "rows_read": data.rows_read,
        },
        "feature_names": list(result.preprocessor.feature_names),
        "transformed_training_shape": list(result.transform_shape),
        "candidates": [
            {
                "C": candidate.c,
                "solver": result.settings.solver,
                "penalty": result.settings.penalty,
                "class_weight": result.settings.class_weight,
                "seed": result.settings.seed,
                "tolerance": result.settings.tolerance,
                "max_iterations": result.settings.max_iterations,
                "iterations": candidate.iterations,
                "converged": candidate.converged,
                "convergence_warnings": list(candidate.convergence_warnings),
                "fit_seconds": candidate.fit_seconds,
            }
            for candidate in result.candidates
        ],
        "runtime_seconds": {
            "stream": data.stream_seconds,
            "fit_and_transform": result.fit_seconds,
        },
        "memory": {"after_stream": data.memory, "after_training": result.memory},
        "artifact_files_sha256": artifact_files_sha256 or {},
        "artifact_reload_verification": artifact_reload_verification,
    }


def verify_saved_artifacts(
    result: TrainingResult,
    data: RunData,
    directory: Path,
    *,
    tolerance: float = ARTIFACT_RELOAD_TOLERANCE,
) -> dict[str, object]:
    """Reload the serialized preprocessing/models and compare validation scores."""
    if not math.isfinite(tolerance) or tolerance < 0:
        raise ValueError("artifact reload tolerance must be finite and nonnegative")
    directory = Path(directory)
    reloaded_preprocessor = joblib.load(directory / "preprocessor.joblib")
    if tuple(reloaded_preprocessor.feature_names) != tuple(result.preprocessor.feature_names):
        raise ValueError("reloaded preprocessor feature names differ from the fitted object")

    expected_matrix = result.preprocessor.transform(data.validation_features)
    reloaded_matrix = reloaded_preprocessor.transform(data.validation_features)
    candidates = []
    maximum = 0.0
    within_tolerance = True
    for candidate in result.candidates:
        reloaded_model = joblib.load(directory / f"logistic_c_{candidate.c:g}.joblib")
        expected = np.asarray(candidate.model.decision_function(expected_matrix), dtype=float)
        observed = np.asarray(reloaded_model.decision_function(reloaded_matrix), dtype=float)
        if expected.shape != observed.shape:
            raise ValueError("reloaded model validation score shape differs")
        difference = float(np.max(np.abs(expected - observed))) if expected.size else 0.0
        candidate_matches = bool(np.allclose(expected, observed, rtol=0.0, atol=tolerance))
        maximum = max(maximum, difference)
        within_tolerance = within_tolerance and candidate_matches
        candidates.append({
            "C": candidate.c,
            "rows_scored": int(expected.size),
            "maximum_absolute_score_difference": difference,
            "within_tolerance": candidate_matches,
        })
    return {
        "preprocessor_reloaded": True,
        "models_reloaded": len(candidates),
        "score_kind": "logistic_decision_function_risk_score",
        "tolerance": tolerance,
        "relative_tolerance": 0.0,
        "maximum_absolute_score_difference": maximum,
        "within_tolerance": within_tolerance,
        "candidates": candidates,
    }


def save_training_artifacts(
    result: TrainingResult,
    data: RunData,
    directory: Path,
    root: Path,
) -> dict[str, object]:
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    joblib.dump(result.preprocessor, directory / "preprocessor.joblib")
    for candidate in result.candidates:
        joblib.dump(candidate.model, directory / f"logistic_c_{candidate.c:g}.joblib")
    verification = verify_saved_artifacts(result, data, directory)
    if not verification["within_tolerance"]:
        raise RuntimeError("reloaded artifacts did not reproduce validation risk scores")
    artifact_paths = [directory / "preprocessor.joblib"] + [
        directory / f"logistic_c_{candidate.c:g}.joblib"
        for candidate in result.candidates
    ]
    artifact_hashes = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in artifact_paths
    }
    manifest = training_manifest(
        result,
        data,
        root,
        artifact_reload_verification=verification,
        artifact_files_sha256=artifact_hashes,
    )
    (directory / "training_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifest
