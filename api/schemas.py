"""Explicit label-safe HTTP schemas for replay playback and case reads."""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictInt


class ApiModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ReplayReference(ApiModel):
    replay_id: UUID


class AdvanceRequest(ApiModel):
    expected_cursor: StrictInt
    target_cursor: StrictInt


class ReplayResponse(ApiModel):
    replay_id: UUID
    replay_key: str
    replay_kind: str
    declared_start_day: int
    declared_end_day: int
    expected_day_count: int
    expected_event_count: int
    expected_scored_row_count: int
    intake_sealed: bool
    playback_cursor: int
    replay_state: str
    context: str = "IEEE-CIS historical replay"


class PermittedFacts(ApiModel):
    TransactionAmt: float | None
    ProductCD: str | None
    card1: str | None
    card2: str | None
    card3: str | None
    card4: str | None
    card5: str | None
    card6: str | None
    addr1: str | None
    addr2: str | None
    P_emaildomain: str | None
    R_emaildomain: str | None


class Provenance(ApiModel):
    source_hash: str
    feature_version: str
    feature_hash: str
    preprocessor_version: str
    preprocessor_hash: str
    model_version: str
    model_hash: str
    policy_version: str
    policy_hash: str


class EventResponse(ApiModel):
    replay_id: UUID
    transaction_id: int
    event_ordinal: int
    transaction_dt: int
    relative_day: int
    permitted_facts: PermittedFacts
    missing_fields: list[str]
    risk_score: float
    risk_score_interpretation: str = "uncalibrated risk score"
    provenance: Provenance


class EventPage(ApiModel):
    replay_id: UUID
    playback_cursor: int
    total: int
    limit: int
    offset: int
    items: list[EventResponse]


class CaseResponse(ApiModel):
    replay_id: UUID
    recommendation_id: UUID
    transaction_id: int
    event_ordinal: int
    transaction_dt: int
    relative_day: int
    permitted_facts: PermittedFacts
    missing_fields: list[str]
    risk_score: float
    risk_score_interpretation: str = "uncalibrated risk score"
    daily_rank: int
    daily_capacity: int
    selection_reason: str
    explanation_version: str
    provenance: Provenance
    context: str = "IEEE-CIS historical replay"


class CasePage(ApiModel):
    replay_id: UUID
    playback_cursor: int
    total: int
    limit: int
    offset: int
    items: list[CaseResponse]


PageLimit = Annotated[int, Field(ge=1, le=100)]
PageOffset = Annotated[int, Field(ge=0)]
