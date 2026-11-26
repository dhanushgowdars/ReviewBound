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
CARD_FIELDS = tuple(f"card{index}" for index in range(1, 7))
FEATURE_VARIANTS = {
    "full_permitted": INPUT_FIELDS,
    "no_history": tuple(
        name for name in INPUT_FIELDS if name not in HISTORY_NUMERIC_FIELDS
    ),
    "no_masked_card_fields": tuple(
        name for name in INPUT_FIELDS if name not in CARD_FIELDS
    ),
    "no_masked_card_fields_or_history": tuple(
        name for name in INPUT_FIELDS
        if name not in CARD_FIELDS and name not in HISTORY_NUMERIC_FIELDS
    ),
}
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


def _matrix(
    rows: Sequence[Mapping[str, object]],
    input_fields: tuple[str, ...],
) -> np.ndarray:
    numeric_fields = tuple(name for name in input_fields if name in NUMERIC_FIELDS)
    categorical_fields = tuple(name for name in input_fields if name in CATEGORICAL_FIELDS)
    matrix = np.empty((len(rows), len(input_fields)), dtype=object)
    for index, row in enumerate(rows):
        for column, name in enumerate(numeric_fields):
            matrix[index, column] = _numeric(row.get(name), name)
        for offset, name in enumerate(categorical_fields, start=len(numeric_fields)):
            matrix[index, offset] = _categorical(row.get(name))
    return matrix


@dataclass(frozen=True)
class FittedPreprocessor:
    """A training-fitted transformer; transform never learns from later rows."""

    transformer: ColumnTransformer
    feature_names: tuple[str, ...]
    input_fields: tuple[str, ...] = INPUT_FIELDS

    def transform(self, rows: Sequence[Mapping[str, object]]) -> csr_matrix:
        transformed = self.transformer.transform(_matrix(rows, self.input_fields))
        return csr_matrix(transformed)


def fit_preprocessor(
    train_rows: Sequence[Mapping[str, object]],
    *,
    input_fields: Sequence[str] = INPUT_FIELDS,
) -> FittedPreprocessor:
    """Fit on train vectors only; labels and extra keys are never read."""
    if not train_rows:
        raise ValueError("training feature rows must not be empty")
    selected = tuple(input_fields)
    if not selected or len(set(selected)) != len(selected):
        raise ValueError("input_fields must be a nonempty unique predictor subset")
    if any(name not in INPUT_FIELDS for name in selected):
        raise ValueError("input_fields contains a predictor outside the feature contract")
    selected_numeric = tuple(name for name in selected if name in NUMERIC_FIELDS)
    selected_categorical = tuple(name for name in selected if name in CATEGORICAL_FIELDS)
    ordered = selected_numeric + selected_categorical
    if selected != ordered:
        raise ValueError("input_fields must keep numeric fields before categorical fields")
    numeric_columns = tuple(range(len(selected_numeric)))
    categorical_columns = tuple(range(len(selected_numeric), len(selected)))
    numeric = Pipeline([
        ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
        ("scaler", StandardScaler()),
    ])
    categorical = Pipeline([
        ("imputer", SimpleImputer(strategy="constant", fill_value=_MISSING_CATEGORY,
                                   keep_empty_features=True)),
        ("onehot", OneHotEncoder(handle_unknown="ignore", sparse_output=True)),
    ])
    transformers = []
    if numeric_columns:
        transformers.extend([
            ("numeric", numeric, numeric_columns),
            ("missing", MissingIndicator(features="all"), numeric_columns),
        ])
    if categorical_columns:
        transformers.append(("categorical", categorical, categorical_columns))
    transformer = ColumnTransformer(transformers, sparse_threshold=1.0)
    transformer.fit(_matrix(train_rows, selected))
    return FittedPreprocessor(
        transformer=transformer,
        feature_names=tuple(transformer.get_feature_names_out(selected)),
        input_fields=selected,
    )
