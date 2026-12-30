"""What turns encoded rows into scores: a stand-in for tests, and LightGBM.

A trainer receives fitting rows with labels and scoring rows without them, so it cannot learn
from the days it is judged on, even by mistake.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import time

import numpy as np

from experiments import plan
from experiments.encoding import Encoded
from experiments.plan import MAX_TREES, PATIENCE, Training
from pipeline.train_lightgbm import LightGBMConfiguration, _classifier


class TrainingNotAuthorised(PermissionError):
    """Real training needs the owner's approval, recorded in experiments/plan.py."""


@dataclass(frozen=True)
class Fitted:
    scores: np.ndarray
    model_text: str
    fit_seconds: float
    predict_seconds: float
    facts: dict[str, object]  # What the model itself says about its columns.


class StandInTrainer:
    """Repeatable made-up scores for testing the runner. It learns nothing."""

    name = "stand-in"
    data_kind = "synthetic"

    def choose_trees(self, stage, training, seed, fit, fit_labels, stop, stop_labels) -> int:
        return 50

    def fit_predict(self, stage, training, trees, seed, fit, fit_labels, score) -> Fitted:
        return Fitted(self.scores(score), "stand-in", 0.0, 0.0, {})

    @staticmethod
    def scores(score: Encoded) -> np.ndarray:
        values = score.values
        values = values.toarray() if hasattr(values, "toarray") else values
        weights = [int.from_bytes(hashlib.sha256(name.encode()).digest()[:4], "big") / 2**32
                   for name in score.names]
        total = np.tanh(np.nan_to_num(np.asarray(values, float)) / 100) @ np.array(weights)
        return (1 + total / (1 + np.abs(total))) / 2  # Between 0 and 1, same order.


class LightGBMTrainer:
    name = "lightgbm"
    data_kind = "training_only"

    @staticmethod
    def _model(stage: str, training: Training, trees: int, seed: int):
        if stage not in plan.AUTHORISED_STAGES:
            raise TrainingNotAuthorised(f"stage {stage} is not approved for training")
        model = _classifier(LightGBMConfiguration(
            training.leaves, training.depth, training.rate, training.leaf_rows), n_estimators=trees)
        if seed != plan.SEEDS[0]:
            model.set_params(**dict.fromkeys((
                "random_state", "data_random_seed", "feature_fraction_seed", "bagging_seed",
                "drop_seed"), seed))
        changes = {name: value for name, value, released in (
            ("colsample_bytree", training.feature_share, 1.0),
            ("subsample", training.row_share, 1.0), ("reg_lambda", training.l2, 0.0),
        ) if value != released}
        if "subsample" in changes:
            changes["subsample_freq"] = 1  # LightGBM ignores row sampling without this.
        return model.set_params(**changes) if changes else model

    @staticmethod
    def _columns(encoded: Encoded) -> dict[str, object]:
        # one_hot passes nothing extra, so its fit call is identical to the released one.
        return {"categorical_feature": list(encoded.categorical)} if encoded.categorical else {}

    @staticmethod
    def _inspect(booster, encoded: Encoded) -> dict[str, object]:
        """Ask the fitted model which columns it treated as categories. Refuse any surprise."""
        text = booster.model_to_string(num_iteration=-1)
        line = next(line for line in text.splitlines() if line.startswith("feature_infos="))
        infos = line.removeprefix("feature_infos=").split(" ")
        if len(infos) != len(encoded.names):
            raise RuntimeError("the model and the encoder have different columns")
        kept = {}
        for i, (name, info) in enumerate(zip(encoded.names, infos)):
            if info == "none":  # A constant column, never used.
                continue
            if info.startswith("[") == (i in encoded.categorical):
                raise RuntimeError(f"LightGBM read {name} as the wrong kind of column")
            if i in encoded.categorical:
                kept[name] = len(info.split(":"))
        return {"trees_built": booster.num_trees(), "categories_kept_by_lightgbm": kept,
                "splits": booster.feature_importance("split").tolist(),
                "gain": [round(float(v), 3) for v in booster.feature_importance("gain")]}

    def choose_trees(self, stage, training, seed, fit, fit_labels, stop, stop_labels) -> int:
        model = self._model(stage, training, MAX_TREES, seed)
        import lightgbm

        model.fit(fit.values, fit_labels, eval_set=[(stop.values, stop_labels)],
                  eval_metric="average_precision",
                  callbacks=[lightgbm.early_stopping(PATIENCE, first_metric_only=True, verbose=False),
                             lightgbm.log_evaluation(period=0)], **self._columns(fit))
        if not model.best_iteration_ or model.best_iteration_ < 1:
            raise RuntimeError("LightGBM did not report a best tree count")
        return int(model.best_iteration_)

    def fit_predict(self, stage, training, trees, seed, fit, fit_labels, score) -> Fitted:
        model = self._model(stage, training, trees, seed)
        started = time.perf_counter()
        model.fit(fit.values, fit_labels, **self._columns(fit))
        fitted = time.perf_counter()
        scores = np.asarray(model.booster_.predict(score.values), dtype=float)
        predicted = time.perf_counter()
        return Fitted(scores, model.booster_.model_to_string(), fitted - started,
                      predicted - fitted, self._inspect(model.booster_, fit))
