"""One place that says whether a run is historical or invented, for every response."""

from __future__ import annotations

from typing import Literal


EvidenceSource = Literal["historical", "synthetic"]
HISTORICAL_CONTEXT = "IEEE-CIS historical replay"
HISTORICAL_SCORE = "uncalibrated risk score"
HISTORICAL_RELEASE = "completed-period historical outcomes"
SYNTHETIC_CONTEXT = "Synthetic demo: invented payments"
SYNTHETIC_SCORE = "Demo points total"
SYNTHETIC_RELEASE = "completed demo day, invented outcomes"


def is_synthetic(replay_kind: str) -> bool:
    return replay_kind == "synthetic_demo"


def source_of(replay_kind: str) -> dict[str, str]:
    return {"evidence_source": "synthetic" if is_synthetic(replay_kind) else "historical"}


def context_of(replay_kind: str) -> dict[str, str]:
    context = SYNTHETIC_CONTEXT if is_synthetic(replay_kind) else HISTORICAL_CONTEXT
    return {**source_of(replay_kind), "context": context}


def score_of(replay_kind: str) -> dict[str, str]:
    return {"risk_score_interpretation":
            SYNTHETIC_SCORE if is_synthetic(replay_kind) else HISTORICAL_SCORE}


def release_of(replay_kind: str) -> dict[str, str]:
    return {"release_context":
            SYNTHETIC_RELEASE if is_synthetic(replay_kind) else HISTORICAL_RELEASE}
