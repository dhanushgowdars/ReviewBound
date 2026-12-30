"""Three ways to present the same inputs to a model. All are fitted on fitting rows only.

one_hot         The released preprocessor, unchanged.
native          Each category becomes a LightGBM category. Codes are labels, never quantities.
native_grouped  As native, but in the large fields a value seen fewer than 100 times joins one
                "rare" category, and a column gives how common the value was while fitting.

No encoder reads a label, so there is no target encoding.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
import hashlib
import json

import numpy as np
from scipy.sparse import csr_matrix, hstack

from experiments.features import FAMILIES, NAMES
from experiments.table import FeatureTable
from pipeline.preprocess import (
    CATEGORICAL_FIELDS, FEATURE_VARIANTS, INPUT_FIELDS, NUMERIC_FIELDS,
    FittedPreprocessor, _categorical, _numeric, fit_preprocessor,
)


ENCODINGS = ("one_hot", "native", "native_grouped")
LARGE_FIELDS = ("card1", "card2", "addr1")
RARE_BELOW = 100  # The released model's minimum leaf size: fewer rows cannot fill a leaf.
SHARE_SUFFIX = "_fitting_share"


@dataclass(frozen=True)
class Encoded:
    values: object                  # csr_matrix for one_hot, float32 array otherwise.
    names: tuple[str, ...]
    categorical: tuple[int, ...]    # Positions the model must treat as unordered labels.


@dataclass(frozen=True)
class _Vocabulary:
    """Text to code. Missing, unseen and rare values each have a fixed, separate meaning."""

    codes: dict[str, int]
    counts: dict[str, int]
    known_rows: int
    grouped: bool

    MISSING = 0

    @property
    def other(self) -> int:
        """Rare and unseen when grouped; otherwise unseen only, which no fitting row has."""
        return len(self.codes) + 1

    def code(self, value: str | None) -> int:
        return self.MISSING if value is None else self.codes.get(value, self.other)

    def share(self, value: str | None) -> float:
        return np.nan if value is None else self.counts.get(value, 0) / max(self.known_rows, 1)


def _text(value: object) -> str | None:
    value = _categorical(value)
    return value if isinstance(value, str) else None


def _learn(values: Sequence[object], grouped: bool) -> _Vocabulary:
    counts = Counter(text for text in map(_text, values) if text is not None)
    kept = sorted(value for value, n in counts.items() if not grouped or n >= RARE_BELOW)
    return _Vocabulary({value: i for i, value in enumerate(kept, 1)}, dict(counts),
                       sum(counts.values()), grouped)


@dataclass(frozen=True)
class FittedEncoder:
    encoding: str
    released_fields: tuple[str, ...]
    recent_names: tuple[str, ...]
    names: tuple[str, ...]
    categorical: tuple[int, ...]
    preprocessor: FittedPreprocessor | None
    vocabularies: dict[str, _Vocabulary]

    def transform(self, table: FeatureTable, rows: np.ndarray) -> Encoded:
        recent = table.recent[np.ix_(rows, [NAMES.index(name) for name in self.recent_names])]
        released = [table.released[i] for i in rows]
        if self.preprocessor is not None:
            values = self.preprocessor.transform(released)
            if self.recent_names:
                values = csr_matrix(hstack([values, csr_matrix(recent.astype(np.float64))]))
            return Encoded(values, self.names, ())
        values = np.empty((len(rows), len(self.names)), dtype=np.float32)
        column = 0
        for name in self.released_fields:
            cells = [row.get(name) for row in released]
            if name in NUMERIC_FIELDS:
                values[:, column] = [_numeric(cell, name) for cell in cells]
            else:
                vocabulary, texts = self.vocabularies[name], [_text(cell) for cell in cells]
                values[:, column] = [vocabulary.code(text) for text in texts]
                if vocabulary.grouped:
                    column += 1
                    values[:, column] = [vocabulary.share(text) for text in texts]
            column += 1
        values[:, column:] = recent
        return Encoded(values, self.names, self.categorical)

    def source_of(self, column: str) -> str:
        """The input behind a model column, for reasons and audit."""
        if column in self.recent_names or column in self.released_fields:
            return column
        if column.endswith(SHARE_SUFFIX):
            return column.removesuffix(SHARE_SUFFIX)
        text = column.split("__", 1)[-1].removeprefix("missingindicator_")
        matches = [name for name in self.released_fields
                   if text == name or text.startswith(name + "_")]
        if not matches:
            raise KeyError(column)
        return max(matches, key=len)

    def describe(self) -> dict[str, object]:
        """Audit facts without printing any dataset value."""
        learned = {name: [vocabulary.codes, vocabulary.counts]
                   for name, vocabulary in sorted(self.vocabularies.items())}
        payload = json.dumps([self.names, learned], sort_keys=True).encode()
        return {
            "encoding": self.encoding,
            "columns": len(self.names),
            "categorical_columns": [self.names[i] for i in self.categorical],
            "categories": {name: len(v.codes) for name, v in self.vocabularies.items()},
            "sha256": hashlib.sha256(payload).hexdigest(),
        }


def fit_encoder(
    encoding: str, table: FeatureTable, rows: np.ndarray, families: Sequence[str] = (),
    *, released_history: bool = True, without_inputs: Sequence[str] = (),
) -> FittedEncoder:
    """Learn categories and fill-in values from `rows` alone."""
    if encoding not in ENCODINGS:
        raise ValueError(f"unknown encoding: {encoding}")
    if not len(rows):
        raise ValueError("an encoder needs fitting rows")
    unknown = set(families) - set(FAMILIES)
    if unknown or len(set(families)) != len(families):
        raise ValueError(f"unknown or repeated feature families: {sorted(unknown)}")
    recent = tuple(name for family in FAMILIES if family in families for name in FAMILIES[family])
    fields = INPUT_FIELDS if released_history else FEATURE_VARIANTS["no_history"]
    if not set(without_inputs) <= set(fields) or without_inputs and encoding == "one_hot":
        raise ValueError("only native encodings can leave out an existing input")
    fields = tuple(name for name in fields if name not in without_inputs)
    released = [table.released[i] for i in rows]
    if encoding == "one_hot":
        fitted = fit_preprocessor(released, input_fields=fields)
        return FittedEncoder(encoding, fields, recent, fitted.feature_names + recent, (), fitted, {})
    names: list[str] = []
    categorical: list[int] = []
    vocabularies: dict[str, _Vocabulary] = {}
    for name in fields:
        if name in CATEGORICAL_FIELDS:
            grouped = encoding == "native_grouped" and name in LARGE_FIELDS
            vocabularies[name] = _learn([row.get(name) for row in released], grouped)
            categorical.append(len(names))
            names.append(name)
            if grouped:
                names.append(name + SHARE_SUFFIX)
        else:
            names.append(name)
    return FittedEncoder(encoding, fields, recent, (*names, *recent), tuple(categorical), None,
                         vocabularies)
