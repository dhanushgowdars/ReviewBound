"""Explicit label-safe HTTP schemas for replay playback and case reads."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import re
from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    BaseModel, ConfigDict, Field, StrictBool, StrictInt, field_validator,
    model_validator,
)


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


class RunSummaryResponse(ApiModel):
    replay_id: UUID
    replay_state: str
    playback_cursor: int
    expected_event_count: int
    released_cases: int
    decisions_recorded: int
    outcomes_revealed: int
    completed_at: datetime | None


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
    decision_saved: bool = False
    outcome_revealed: bool = False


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


MAX_SCENARIO_COST = Decimal("1000000")
MAX_SCENARIO_COST_TOTAL_DIGITS = 11
MAX_SCENARIO_COST_SCALE = 4
MAX_PREVENTION_TOTAL_DIGITS = 7
MAX_PREVENTION_SCALE = 6
_ORDINARY_UNSIGNED_DECIMAL = re.compile(r"^[0-9]+(?:\.[0-9]+)?$")


def _bounded_decimal_string(
    value: object, *, name: str, maximum: Decimal,
    total_digits: int, scale: int,
) -> Decimal:
    if not isinstance(value, str) or not _ORDINARY_UNSIGNED_DECIMAL.fullmatch(value):
        raise ValueError(f"{name} must be an unsigned ordinary decimal string")
    integer, separator, fraction = value.partition(".")
    if len(integer) + len(fraction) > total_digits:
        raise ValueError(f"{name} has too many digits")
    if separator and len(fraction) > scale:
        raise ValueError(f"{name} has too many fractional digits")
    parsed = Decimal(value)
    if parsed > maximum:
        raise ValueError(f"{name} exceeds the maximum")
    return parsed


class PolicyLabScenarioRequest(ApiModel):
    release_id: str = Field(min_length=1)
    ranker_id: Literal["historical_amount_rule", "lightgbm_selected_626"]
    capacity: Literal["0.005", "0.01", "0.02", "0.05"]
    review_cost: Decimal = Field(ge=0)
    false_positive_friction: Decimal = Field(ge=0)
    prevention_fraction: Decimal = Field(ge=0, le=1)

    @field_validator("review_cost", "false_positive_friction", mode="before")
    @classmethod
    def bounded_cost(cls, value: object) -> Decimal:
        return _bounded_decimal_string(
            value, name="cost", maximum=MAX_SCENARIO_COST,
            total_digits=MAX_SCENARIO_COST_TOTAL_DIGITS,
            scale=MAX_SCENARIO_COST_SCALE,
        )

    @field_validator("prevention_fraction", mode="before")
    @classmethod
    def bounded_prevention_fraction(cls, value: object) -> Decimal:
        return _bounded_decimal_string(
            value, name="prevention_fraction", maximum=Decimal(1),
            total_digits=MAX_PREVENTION_TOTAL_DIGITS,
            scale=MAX_PREVENTION_SCALE,
        )


class PolicyLabScenarioAssumptions(ApiModel):
    review_cost: str
    false_positive_friction: str
    prevention_fraction: str


class PolicyLabAmountCoverage(ApiModel):
    known_count: StrictInt
    missing_count: StrictInt
    known_amount_sum_dataset_usd: str


class PolicyLabMeasuredInputs(ApiModel):
    reviewed: StrictInt
    unnecessary_reviews: StrictInt
    found_positive_amount_coverage: PolicyLabAmountCoverage


class PolicyLabFormulaTerms(ApiModel):
    prevention_fraction_times_known_found_positive_amount_dataset_usd: str
    review_cost_times_reviews: str
    false_positive_friction_times_unnecessary_reviews: str


class PolicyLabMarginalAmountCoverage(ApiModel):
    status: Literal["complete", "incomplete"]
    known_amount_sum_dataset_usd: str
    missing_count: StrictInt
    missing_amount_treatment: Literal["not_imputed_as_zero"]

    @model_validator(mode="after")
    def coverage_state_matches_missing_count(self) -> "PolicyLabMarginalAmountCoverage":
        if self.status == "complete" and self.missing_count != 0:
            raise ValueError("complete marginal coverage requires zero missing amounts")
        if self.status == "incomplete" and self.missing_count <= 0:
            raise ValueError("incomplete marginal coverage requires missing amounts")
        return self


class PolicyLabMarginalBreakEven(ApiModel):
    from_capacity: Literal["0.005", "0.01", "0.02"]
    to_capacity: Literal["0.01", "0.02", "0.05"]
    incremental_reviews: StrictInt
    incremental_unnecessary_reviews: StrictInt
    incremental_assumed_cost_dataset_usd: str
    amount_coverage: PolicyLabMarginalAmountCoverage
    state: Literal[
        "calculated", "no_finite_break_even", "undefined_indifferent",
        "zero_cost_break_even", "impossible_above_100_percent",
        "already_non_worse_at_zero_percent", "incomplete_amount_coverage",
    ]
    break_even_prevention_fraction: str | None

    @model_validator(mode="after")
    def state_matches_fraction_and_coverage(self) -> "PolicyLabMarginalBreakEven":
        fraction = None
        if self.break_even_prevention_fraction is not None:
            try:
                fraction = Decimal(self.break_even_prevention_fraction)
            except Exception as exc:
                raise ValueError("break-even fraction must be a decimal string") from exc
            if not fraction.is_finite() or fraction < 0:
                raise ValueError("break-even fraction must be finite and nonnegative")

        if self.state == "incomplete_amount_coverage":
            if self.amount_coverage.status != "incomplete" or fraction is not None:
                raise ValueError("incomplete break-even requires incomplete coverage and no fraction")
            return self
        if self.amount_coverage.status != "complete":
            raise ValueError("definitive break-even states require complete amount coverage")

        if self.state in {"undefined_indifferent", "no_finite_break_even"}:
            if fraction is not None:
                raise ValueError("undefined break-even states require a null fraction")
        elif self.state == "calculated":
            if fraction is None or not 0 < fraction <= 1:
                raise ValueError("calculated break-even requires a fraction in (0, 1]")
        elif self.state in {"zero_cost_break_even", "already_non_worse_at_zero_percent"}:
            if fraction != 0:
                raise ValueError("zero-percent break-even states require fraction zero")
        elif self.state == "impossible_above_100_percent":
            if fraction is None or fraction <= 1:
                raise ValueError("impossible break-even requires a fraction above one")
        return self


class PolicyLabScenarioLimitations(ApiModel):
    scenario_basis: Literal["supplied_assumptions_not_observed_savings"]
    amount_units: Literal["dataset USD"]
    amount_interpretation: Literal["associated_amount_not_loss_or_prevented_loss"]
    missing_amount_treatment: Literal["not_imputed_or_extrapolated"]
    inference_boundary: Literal["published_aggregates_may_enable_inference_no_privacy_guarantee"]


class PolicyLabScenarioResponse(ApiModel):
    release_id: str
    ranker_id: Literal["historical_amount_rule", "lightgbm_selected_626"]
    capacity: Literal["0.005", "0.01", "0.02", "0.05"]
    assumptions: PolicyLabScenarioAssumptions
    measured: PolicyLabMeasuredInputs
    formula_terms: PolicyLabFormulaTerms
    estimated_scenario_value_dataset_usd: str
    estimate_status: Literal["complete", "incomplete_amount_coverage"]
    scenario_label: Literal["assumption_based_scenario_estimate"]
    marginal_break_even: list[PolicyLabMarginalBreakEven]
    limitations: PolicyLabScenarioLimitations
