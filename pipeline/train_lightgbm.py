"""Bounded chronological LightGBM search and full-training refit for P2-T2."""

from __future__ import annotations

import csv
import math
import time
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import product
from pathlib import Path

import lightgbm as lgb
import numpy as np
from sklearn.metrics import average_precision_score

from pipeline.preprocess import FittedPreprocessor, fit_preprocessor
from pipeline.train_baseline import memory_snapshot
from scripts.inspect_dataset import sha256_file


LIGHTGBM_SEED = 20_261_126
LIGHTGBM_THREADS = 4
MAX_ESTIMATORS = 2_000
EARLY_STOPPING_ROUNDS = 100
PREFIX_FRACTION = 0.8


@dataclass(frozen=True, order=True)
class LightGBMConfiguration:
    num_leaves: int
    max_depth: int
    learning_rate: float
    min_child_samples: int


LIGHTGBM_CONFIGURATIONS = tuple(
    LightGBMConfiguration(leaves, depth, rate, child)
    for leaves, depth, rate, child in product(
        (15, 31), (4, 8), (0.03, 0.07), (100, 500)
    )
)


@dataclass(frozen=True)
class SearchTrial:
    configuration: LightGBMConfiguration
    status: str
    best_iteration: int | None
    tail_average_precision: float | None
    fit_seconds: float
    error: str | None


@dataclass(frozen=True)
class LightGBMSearchResult:
    preprocessor: FittedPreprocessor
    trials: tuple[SearchTrial, ...]
    selected: SearchTrial
    prefix_rows: int
    tail_rows: int
    prefix_last_time: int
    tail_first_time: int
    prefix_class_counts: dict[int, int]
    tail_class_counts: dict[int, int]
    transformed_prefix_shape: tuple[int, int]
    transformed_tail_shape: tuple[int, int]
    search_seconds: float
    memory: dict[str, int | None]


@dataclass(frozen=True)
class LightGBMRefitResult:
    preprocessor: FittedPreprocessor
    model: lgb.LGBMClassifier
    selected: SearchTrial
    training_rows: int
    class_counts: dict[int, int]
    transformed_shape: tuple[int, int]
    fit_seconds: float
    memory: dict[str, int | None]


@dataclass(frozen=True)
class LightGBMTrainingResult:
    search: LightGBMSearchResult
    refit: LightGBMRefitResult


def chronological_tail_boundary(
    transaction_times: Sequence[int],
    *,
    prefix_fraction: float = PREFIX_FRACTION,
) -> int:
    """Return the last complete timestamp-group end not exceeding the target."""
    if not transaction_times or not 0 < prefix_fraction < 1:
        raise ValueError("training times and a prefix fraction between 0 and 1 are required")
    times = [int(value) for value in transaction_times]
    if any(value < 0 for value in times) or any(
        current < previous for previous, current in zip(times, times[1:])
    ):
        raise ValueError("training times must be chronological nonnegative integers")
    target = math.floor(prefix_fraction * len(times))
    boundary = 0
    for index in range(1, len(times) + 1):
        group_ends = index == len(times) or times[index] != times[index - 1]
        if group_ends and index <= target:
            boundary = index
    if boundary <= 0 or boundary >= len(times):
        raise ValueError("chronological prefix and tail must both be nonempty")
    if times[boundary - 1] >= times[boundary]:
        raise ValueError("timestamp group crosses the chronological tail boundary")
    return boundary


def read_training_times(source: Path, count: int, expected_sha256: str) -> list[int]:
    """Read only the chronological training times aligned to streamed features."""
    source = Path(source)
    if count <= 0 or sha256_file(source) != expected_sha256:
        raise ValueError("transaction source or requested training count is invalid")
    times = []
    with source.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if not header or header.count("TransactionDT") != 1:
            raise ValueError("transaction CSV requires one TransactionDT column")
        time_index = header.index("TransactionDT")
        for row in reader:
            if len(row) != len(header):
                raise ValueError("malformed transaction CSV row")
            times.append(int(row[time_index]))
            if len(times) == count:
                break
    if len(times) != count:
        raise ValueError("transaction source ended before the requested training rows")
    if any(current < previous for previous, current in zip(times, times[1:])):
        raise ValueError("transaction source must be chronological")
    if sha256_file(source) != expected_sha256:
        raise ValueError("transaction source SHA-256 changed during time scan")
    return times


def _classifier(
    configuration: LightGBMConfiguration,
    *,
    n_estimators: int,
) -> lgb.LGBMClassifier:
    return lgb.LGBMClassifier(
        boosting_type="gbdt",
        objective="binary",
        metric="average_precision",
        n_estimators=n_estimators,
        num_leaves=configuration.num_leaves,
        max_depth=configuration.max_depth,
        learning_rate=configuration.learning_rate,
        min_child_samples=configuration.min_child_samples,
        subsample=1.0,
        colsample_bytree=1.0,
        class_weight=None,
        random_state=LIGHTGBM_SEED,
        data_random_seed=LIGHTGBM_SEED,
        feature_fraction_seed=LIGHTGBM_SEED,
        bagging_seed=LIGHTGBM_SEED,
        drop_seed=LIGHTGBM_SEED,
        deterministic=True,
        force_col_wise=True,
        n_jobs=LIGHTGBM_THREADS,
        verbosity=-1,
    )


def _fit_search_configuration(
    configuration: LightGBMConfiguration,
    prefix_matrix,
    prefix_labels: np.ndarray,
    tail_matrix,
    tail_labels: np.ndarray,
) -> SearchTrial:
    started = time.perf_counter()
    try:
        model = _classifier(configuration, n_estimators=MAX_ESTIMATORS)
        model.fit(
            prefix_matrix,
            prefix_labels,
            eval_set=[(tail_matrix, tail_labels)],
            eval_metric="average_precision",
            callbacks=[
                lgb.early_stopping(
                    EARLY_STOPPING_ROUNDS, first_metric_only=True, verbose=False
                ),
                lgb.log_evaluation(period=0),
            ],
        )
        best_iteration = int(model.best_iteration_)
        if best_iteration <= 0:
            raise RuntimeError("LightGBM did not report a positive best iteration")
        scores = model.booster_.predict(tail_matrix, num_iteration=best_iteration)
        tail_ap = float(average_precision_score(tail_labels, scores))
        return SearchTrial(
            configuration, "ok", best_iteration, tail_ap,
            time.perf_counter() - started, None,
        )
    except Exception as exc:  # Retain every failed trial before selecting among successes.
        return SearchTrial(
            configuration, "failed", None, None,
            time.perf_counter() - started,
            f"{type(exc).__name__}: {exc}",
        )


def choose_search_trial(trials: Sequence[SearchTrial]) -> SearchTrial:
    successful = [
        trial for trial in trials
        if trial.status == "ok"
        and trial.best_iteration is not None
        and trial.best_iteration > 0
        and trial.tail_average_precision is not None
        and math.isfinite(trial.tail_average_precision)
    ]
    if not successful:
        raise RuntimeError("no LightGBM search configuration completed successfully")
    return min(successful, key=lambda trial: (
        -trial.tail_average_precision,
        trial.best_iteration,
        trial.configuration.num_leaves,
        trial.configuration.max_depth,
        -trial.configuration.min_child_samples,
        trial.configuration.learning_rate,
    ))


def run_lightgbm_search(
    train_features: Sequence[dict[str, object]],
    train_labels: Sequence[int],
    transaction_times: Sequence[int],
) -> LightGBMSearchResult:
    if not train_features or len(train_features) != len(train_labels) or len(train_features) != len(transaction_times):
        raise ValueError("training features, labels and times must be nonempty and aligned")
    boundary = chronological_tail_boundary(transaction_times)
    prefix_features = train_features[:boundary]
    tail_features = train_features[boundary:]
    prefix_labels = np.asarray(train_labels[:boundary], dtype=np.int8)
    tail_labels = np.asarray(train_labels[boundary:], dtype=np.int8)
    prefix_counts = Counter(int(value) for value in prefix_labels)
    tail_counts = Counter(int(value) for value in tail_labels)
    if set(prefix_counts) != {0, 1} or set(tail_counts) != {0, 1}:
        raise ValueError("chronological prefix and tail must each contain both classes")

    started = time.perf_counter()
    preprocessor = fit_preprocessor(prefix_features)
    prefix_matrix = preprocessor.transform(prefix_features)
    tail_matrix = preprocessor.transform(tail_features)
    trials = tuple(
        _fit_search_configuration(
            configuration, prefix_matrix, prefix_labels, tail_matrix, tail_labels
        )
        for configuration in LIGHTGBM_CONFIGURATIONS
    )
    selected = choose_search_trial(trials)
    return LightGBMSearchResult(
        preprocessor=preprocessor,
        trials=trials,
        selected=selected,
        prefix_rows=boundary,
        tail_rows=len(train_features) - boundary,
        prefix_last_time=int(transaction_times[boundary - 1]),
        tail_first_time=int(transaction_times[boundary]),
        prefix_class_counts=dict(sorted(prefix_counts.items())),
        tail_class_counts=dict(sorted(tail_counts.items())),
        transformed_prefix_shape=prefix_matrix.shape,
        transformed_tail_shape=tail_matrix.shape,
        search_seconds=time.perf_counter() - started,
        memory=memory_snapshot(),
    )


def refit_full_training(
    train_features: Sequence[dict[str, object]],
    train_labels: Sequence[int],
    selected: SearchTrial,
) -> LightGBMRefitResult:
    if selected.status != "ok" or selected.best_iteration is None:
        raise ValueError("full refit requires one successful selected trial")
    if not train_features or len(train_features) != len(train_labels):
        raise ValueError("full-training features and labels must be nonempty and aligned")
    labels = np.asarray(train_labels, dtype=np.int8)
    class_counts = Counter(int(value) for value in labels)
    if set(class_counts) != {0, 1}:
        raise ValueError("full LightGBM refit requires both classes")

    started = time.perf_counter()
    preprocessor = fit_preprocessor(train_features)
    transformed = preprocessor.transform(train_features)
    model = _classifier(
        selected.configuration, n_estimators=selected.best_iteration
    )
    model.fit(transformed, labels, callbacks=[lgb.log_evaluation(period=0)])
    return LightGBMRefitResult(
        preprocessor=preprocessor,
        model=model,
        selected=selected,
        training_rows=len(train_features),
        class_counts=dict(sorted(class_counts.items())),
        transformed_shape=transformed.shape,
        fit_seconds=time.perf_counter() - started,
        memory=memory_snapshot(),
    )


def train_lightgbm(
    train_features: Sequence[dict[str, object]],
    train_labels: Sequence[int],
    transaction_times: Sequence[int],
) -> LightGBMTrainingResult:
    search = run_lightgbm_search(train_features, train_labels, transaction_times)
    refit = refit_full_training(train_features, train_labels, search.selected)
    return LightGBMTrainingResult(search=search, refit=refit)
