"""Deterministic grouped LightGBM associations for frozen replay inputs."""

from __future__ import annotations

from dataclasses import asdict, dataclass
from hashlib import sha256
import json
import math
from typing import Any, Mapping, Sequence

import numpy as np


EXPLANATION_VERSION = "native-grouped-associations-v1"
RECONCILIATION_TOLERANCE = 1e-8
DEFAULT_TOP_GROUPS = 5


@dataclass(frozen=True)
class GroupContribution:
    group: str
    display_name: str
    contribution: float
    actual_value: str | int | float | None
    missing: bool


@dataclass(frozen=True)
class ModelExplanation:
    explanation_version: str
    base_value: float
    raw_margin: float
    reconciliation_error: float
    groups: tuple[GroupContribution, ...]
    top_positive: tuple[GroupContribution, ...]
    top_negative: tuple[GroupContribution, ...]
    content_digest: str
    interpretation: str = (
        "Model associations for frozen replay inputs. All grouped values plus the "
        "base value reconcile to the raw model margin; displayed top groups are a subset."
    )

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)


def _canonical_digest(payload: Mapping[str, Any]) -> str:
    return sha256(json.dumps(
        payload, sort_keys=True, separators=(",", ":"), allow_nan=False,
    ).encode("utf-8")).hexdigest()


def _plain_value(value: object) -> str | int | float | None:
    if value is None:
        return None
    if isinstance(value, (np.integer,)):
        return int(value)
    if isinstance(value, (np.floating, float)):
        number = float(value)
        return None if math.isnan(number) else number
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    text = str(value).strip()
    return text or None


def _display_name(group: str) -> str:
    if group.startswith("card") and "prior_" not in group:
        return f"{group} masked attribute"
    if group.startswith("addr"):
        return f"{group} masked attribute"
    if group.startswith("card1_prior_"):
        return f"card1 masked-attribute history proxy: {group.removeprefix('card1_')}"
    if group.startswith("proxy_prior_"):
        return f"masked-attribute history proxy: {group.removeprefix('proxy_')}"
    if group.endswith("emaildomain"):
        return f"{group} domain attribute"
    if group == "TransactionAmt":
        return "TransactionAmt permitted amount"
    return f"{group} permitted attribute"


def _source_group(feature_name: str, input_groups: Sequence[str]) -> str:
    if feature_name.startswith("numeric__"):
        group = feature_name.removeprefix("numeric__")
    elif feature_name.startswith("missing__missingindicator_"):
        group = feature_name.removeprefix("missing__missingindicator_")
    elif feature_name.startswith("categorical__"):
        encoded = feature_name.removeprefix("categorical__")
        matches = [name for name in input_groups if encoded.startswith(f"{name}_")]
        if not matches:
            raise ValueError(f"unmapped transformed column: {feature_name}")
        group = max(matches, key=len)
    else:
        raise ValueError(f"unmapped transformed column: {feature_name}")
    if group not in input_groups:
        raise ValueError(f"transformed column maps outside the input contract: {feature_name}")
    return group


def explain_native_contributions(
    feature_names: Sequence[str],
    native_contributions: Sequence[float],
    vector: Mapping[str, object],
    *,
    raw_margin: float,
    top_k: int = DEFAULT_TOP_GROUPS,
    tolerance: float = RECONCILIATION_TOLERANCE,
) -> ModelExplanation:
    if top_k < 1:
        raise ValueError("top_k must be positive")
    if len(native_contributions) != len(feature_names) + 1:
        raise ValueError("native contribution width must equal transformed columns plus base")
    if not math.isfinite(raw_margin) or tolerance < 0 or not math.isfinite(tolerance):
        raise ValueError("raw margin and tolerance must be finite")
    input_groups = tuple(vector.keys())
    if not input_groups or len(set(input_groups)) != len(input_groups):
        raise ValueError("input vector groups must be nonempty and unique")
    totals = {name: 0.0 for name in input_groups}
    for name, value in zip(feature_names, native_contributions[:-1]):
        contribution = float(value)
        if not math.isfinite(contribution):
            raise ValueError("native contributions must be finite")
        totals[_source_group(name, input_groups)] += contribution
    base_value = float(native_contributions[-1])
    if not math.isfinite(base_value):
        raise ValueError("base value must be finite")
    groups = tuple(
        GroupContribution(
            group=name,
            display_name=_display_name(name),
            contribution=float(totals[name]),
            actual_value=_plain_value(vector.get(name)),
            missing=_plain_value(vector.get(name)) is None,
        )
        for name in sorted(totals)
    )
    reconstructed = base_value + math.fsum(item.contribution for item in groups)
    error = abs(reconstructed - float(raw_margin))
    if error > tolerance:
        raise ValueError(
            f"grouped contributions do not reconcile to raw margin within {tolerance}"
        )
    positive = tuple(sorted(
        (item for item in groups if item.contribution > 0),
        key=lambda item: (-item.contribution, item.group),
    )[:top_k])
    negative = tuple(sorted(
        (item for item in groups if item.contribution < 0),
        key=lambda item: (item.contribution, item.group),
    )[:top_k])
    payload = {
        "explanation_version": EXPLANATION_VERSION,
        "base_value": base_value,
        "raw_margin": float(raw_margin),
        "reconciliation_error": error,
        "groups": [asdict(item) for item in groups],
        "top_positive": [asdict(item) for item in positive],
        "top_negative": [asdict(item) for item in negative],
        "interpretation": ModelExplanation.__dataclass_fields__["interpretation"].default,
    }
    return ModelExplanation(
        explanation_version=EXPLANATION_VERSION,
        base_value=base_value,
        raw_margin=float(raw_margin),
        reconciliation_error=error,
        groups=groups,
        top_positive=positive,
        top_negative=negative,
        content_digest=_canonical_digest(payload),
    )


def explain_vectors(runtime, vectors: Sequence[Mapping[str, object]]) -> list[ModelExplanation]:
    if not vectors:
        return []
    matrix = runtime.preprocessor.transform(vectors)
    booster = runtime.model.booster_
    native_result = booster.predict(matrix, pred_contrib=True)
    if hasattr(native_result, "toarray"):
        native_result = native_result.toarray()
    native = np.asarray(native_result, dtype=float)
    raw = np.asarray(booster.predict(matrix, raw_score=True), dtype=float)
    if native.ndim == 1:
        native = native.reshape(1, -1)
    if raw.ndim != 1 or native.shape[0] != len(vectors) or len(raw) != len(vectors):
        raise ValueError("frozen model returned an invalid contribution shape")
    return [
        explain_native_contributions(
            runtime.preprocessor.feature_names, row, vector, raw_margin=float(margin)
        )
        for row, vector, margin in zip(native, vectors, raw)
    ]
