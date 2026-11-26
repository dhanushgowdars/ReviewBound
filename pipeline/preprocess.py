"""Train-fitted, sparse model inputs for the point-in-time feature schema."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
import math

import numpy as np
from scipy.sparse import csr_matrix
from sklearn.compose import ColumnTransformer
from sklearn.impute import MissingIndicator, SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from core.features import ALLOWED_CURRENT_FIELDS


HISTORY_NUMERIC_FIELDS = (
    "card1_prior_count", "card1_prior_mean_amount",
    "proxy_prior_count", "proxy_prior_mean_amount",
)
NUMERIC_FIELDS = ("TransactionAmt",) + HISTORY_NUMERIC_FIELDS
CATEGORICAL_FIELDS = tuple(name for name in ALLOWED_CURRENT_FIELDS if name != "TransactionAmt")
INPUT_FIELDS = NUMERIC_FIELDS + CATEGORICAL_FIELDS
_NUMERIC_COLUMNS = tuple(range(len(NUMERIC_FIELDS)))
_CATEGORICAL_COLUMNS = tuple(range(len(NUMERIC_FIELDS), len(INPUT_FIELDS)))
_MISSING_CATEGORY = "<MISSING>"


def _numeric(value: object, name: str) -> float:
    if value is None or value == "":
        return np.nan
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"{name} must be numeric or missing") from exc
    if math.isnan(number):
        return np.nan
    if not math.isfinite(number):
        raise ValueError(f"{name} must be finite or missing")
    return number


def _categorical(value: object) -> str | float:
    if value is None:
        return np.nan
    if isinstance(value, float) and math.isnan(value):
        return np.nan
    value = str(value).strip()
    return value if value else np.nan


def _matrix(rows: Sequence[Mapping[str, object]]) -> np.ndarray:
    matrix = np.empty((len(rows), len(INPUT_FIELDS)), dtype=object)
    for index, row in enumerate(rows):
        for column, name in enumerate(NUMERIC_FIELDS):
            matrix[index, column] = _numeric(row.get(name), name)
        for offset, name in enumerate(CATEGORICAL_FIELDS, start=len(NUMERIC_FIELDS)):
            matrix[index, offset] = _categorical(row.get(name))
    return matrix


@dataclass(frozen=True)
class FittedPreprocessor:
    """A training-fitted transformer; transform never learns from later rows."""

    transformer: ColumnTransformer
    feature_names: tuple[str, ...]

    def transform(self, rows: Sequence[Mapping[str, object]]) -> csr_matrix:
        transformed = self.transformer.transform(_matrix(rows))
        return csr_matrix(transformed)


def fit_preprocessor(train_rows: Sequence[Mapping[str, object]]) -> FittedPreprocessor:
    """Fit on train vectors only; labels and extra keys are never read."""
    if not train_rows:
        raise ValueError("training feature rows must not be empty")
    numeric = Pipeline([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("scaler", StandardScaler()),
    ])
    categorical = Pipeline([
        ("imputer", SimpleImputer(strategy="constant", fill_value=_MISSING_CATEGORY,
                                   keep_empty_features=True)),
        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=True)),
    ])
    transformer = ColumnTransformer([
        ("numeric", numeric, _NUMERIC_COLUMNS),
        ("missing", MissingIndicator(features="all"), _NUMERIC_COLUMNS),
        ("categorical", categorical, _CATEGORICAL_COLUMNS),
    ], sparse_threshold=1.0)
    transformer.fit(_matrix(train_rows))
    return FittedPreprocessor(
        transformer=transformer,
        feature_names=tuple(transformer.get_feature_names_out(INPUT_FIELDS)),
    )
