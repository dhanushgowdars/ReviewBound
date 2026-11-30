"""Explicit label-safe HTTP schemas for replay playback and case reads."""

from __future__ import annotations

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, field_validator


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


class CompleteReplayRequest(ApiModel):
    confirm_end_active_review: StrictBool


class CompleteReplayResponse(ReplayResponse):
    completed_at: datetime
    audit_event_id: int
    audit_recorded_at: datetime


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


class GroupContributionResponse(ApiModel):
    group: str
    display_name: str
    contribution: float
    actual_value: str | int | float | None
    missing: bool


class ModelExplanationResponse(ApiModel):
    explanation_version: str
    base_value: float
    raw_margin: float
    reconciliation_error: float
    groups: list[GroupContributionResponse]
    top_positive: list[GroupContributionResponse]
    top_negative: list[GroupContributionResponse]
    interpretation: str
    content_digest: str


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
    attached_explanation_version: str | None
    explanation: ModelExplanationResponse | None
    provenance: Provenance
    context: str = "IEEE-CIS historical replay"


class CasePage(ApiModel):
    replay_id: UUID
    playback_cursor: int
    total: int
    limit: int
    offset: int
    items: list[CaseResponse]


class DecisionRequest(ApiModel):
    replay_id: UUID
    action: Literal["dismiss", "investigate", "escalate"]
    reason: str

    @field_validator("reason")
    @classmethod
    def normalize_reason(cls, value: str) -> str:
        normalized = " ".join(value.split())
        if not normalized:
            raise ValueError("reason must be nonblank")
        return normalized


class DecisionResponse(ApiModel):
    replay_id: UUID
    recommendation_id: UUID
    decision_id: UUID
    action: Literal["dismiss", "investigate", "escalate"]
    reason: str
    decided_at: datetime
    audit_event_id: int
    audit_recorded_at: datetime


class RevealRequest(ApiModel):
    replay_id: UUID


class RevealResponse(ApiModel):
    replay_id: UUID
    recommendation_id: UUID
    reveal_id: UUID
    decision_id: UUID
    historical_outcome: Literal[0, 1]
    revealed_at: datetime
    audit_event_id: int
    audit_recorded_at: datetime


class RevealReceipt(ApiModel):
    replay_id: UUID
    recommendation_id: UUID
    reveal_id: UUID
    decision_id: UUID
    revealed_at: datetime
    audit_event_id: int
    audit_recorded_at: datetime


class WorkflowStateResponse(ApiModel):
    replay_id: UUID
    recommendation_id: UUID
    decision: DecisionResponse | None
    reveal: RevealReceipt | None


class RevealedOutcomeResponse(RevealResponse):
    pass


class MissedCaseResponse(ApiModel):
    replay_id: UUID
    transaction_id: int
    event_ordinal: int
    transaction_dt: int
    relative_day: int
    permitted_facts: PermittedFacts
    missing_fields: list[str]
    risk_score: float
    risk_score_interpretation: str = "uncalibrated risk score"
    historical_outcome: Literal[1]
    provenance: Provenance


class MissedCaseReconciliation(ApiModel):
    eligible_scored_rows: int
    selected_rows: int
    missed_positive_rows: int
    decided_selected_rows: int
    undecided_selected_rows: int


class MissedCasePage(ApiModel):
    replay_id: UUID
    total: int
    limit: int
    offset: int
    context: str = "IEEE-CIS historical replay"
    release_context: str = "completed-period historical outcomes"
    declared_start_day: int
    declared_end_day: int
    completed_at: datetime
    reconciliation: MissedCaseReconciliation
    items: list[MissedCaseResponse]


PageLimit = Annotated[int, Field(ge=1, le=100)]
PageOffset = Annotated[int, Field(ge=0)]


class WebhookReceiptResponse(ApiModel):
    receipt_id: UUID
    event_id: str
    event_type: str
    evidence_source: Literal["local_fixture", "provider_test_mode"]
    environment: Literal["test"]
    processing_state: Literal[
        "received", "processing", "applied", "evaluated_no_change",
        "unresolved_retryable", "unresolved_terminal",
    ]
    duplicate_disposition: Literal["new", "exact_duplicate"]
    received_at: datetime


class TestModeAuditEvent(ApiModel):
    audit_event_id: int
    event_type: str
    reason_code: str | None
    recorded_at: datetime


class TestModeHumanNote(ApiModel):
    note_id: UUID
    note_text: str
    created_at: datetime
    audit_event_id: int
    audit_recorded_at: datetime


class TestModeEvidenceItem(ApiModel):
    receipt_id: UUID
    environment: Literal["test"]
    evidence_source: Literal["local_fixture", "provider_test_mode"]
    event_type: Literal["payment.authorized", "payment.captured", "payment.failed"]
    event_id_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    provider_reference: str
    provider_state: Literal["authorized", "captured", "failed"] | None
    provider_state_source_time: datetime | None
    receipt_time: datetime
    processing_state: Literal[
        "received", "processing", "applied", "evaluated_no_change",
        "unresolved_retryable", "unresolved_terminal",
    ]
    evidence_status: Literal[
        "pending", "verified_applied", "verified_no_change", "unresolved"
    ]
    duplicate_disposition: Literal["new_only", "exact_duplicate_observed"]
    latest_audit: TestModeAuditEvent | None


class TestModeEvidencePage(ApiModel):
    total: int
    limit: int
    offset: int
    items: list[TestModeEvidenceItem]


class TestModeEvidenceDetail(TestModeEvidenceItem):
    audit_provenance: list[TestModeAuditEvent]
    human_notes: list[TestModeHumanNote]


class TestModeNoteRequest(ApiModel):
    note_text: str = Field(min_length=1, max_length=4000)

    @field_validator("note_text")
    @classmethod
    def note_must_not_be_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("note cannot be blank")
        return value


class TestModeNoteReceipt(TestModeHumanNote):
    exact_retry: bool
