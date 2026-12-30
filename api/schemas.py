"""Explicit label-safe HTTP schemas for replay playback and case reads."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import re
from typing import Annotated, Literal
from uuid import UUID

from fastapi import Query
from pydantic import (
    BaseModel, ConfigDict, Field, StrictBool, StrictInt, field_validator,
    model_validator,
)

from api.evidence_source import (
    HISTORICAL_CONTEXT, HISTORICAL_RELEASE, HISTORICAL_SCORE, EvidenceSource,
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
    evidence_source: EvidenceSource = "historical"
    context: str = HISTORICAL_CONTEXT


class RunSummaryResponse(ApiModel):
    replay_id: UUID
    evidence_source: EvidenceSource = "historical"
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
    risk_score_interpretation: str = HISTORICAL_SCORE
    provenance: Provenance


class EventPage(ApiModel):
    replay_id: UUID
    evidence_source: EvidenceSource = "historical"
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
    risk_score_interpretation: str = HISTORICAL_SCORE
    daily_rank: int
    daily_capacity: int
    selection_reason: str
    explanation_version: str
    attached_explanation_version: str | None
    explanation: ModelExplanationResponse | None
    provenance: Provenance
    evidence_source: EvidenceSource = "historical"
    context: str = HISTORICAL_CONTEXT
    decision_saved: bool = False
    outcome_revealed: bool = False


class CasePage(ApiModel):
    replay_id: UUID
    evidence_source: EvidenceSource = "historical"
    playback_cursor: int
    total: int
    limit: int
    offset: int
    items: list[CaseResponse]


FactValue = str | int | float | None


class FactEvidenceResponse(ApiModel):
    field: str
    label: str
    value: FactValue
    status: Literal["present", "missing", "not_recorded"]


class ReasonResponse(ApiModel):
    group: str
    display_name: str
    direction: Literal["raised", "lowered"]
    contribution: float
    actual_value: FactValue
    missing: bool
    sentence: str


class BehaviourItemResponse(ApiModel):
    key: str
    label: str
    value: FactValue
    missing: bool
    source: Literal["model_input", "formula_part", "derived"]
    inputs: list[str]


class ConsistencyCheckResponse(ApiModel):
    check: str
    passed: bool
    detail: str


class BriefSentenceResponse(ApiModel):
    kind: Literal["why_here", "raised", "lowered", "missing", "check", "boundary"]
    text: str
    refs: list[str]


class EvidenceBriefResponse(ApiModel):
    brief_version: str
    sentences: list[BriefSentenceResponse]
    digest: str


class CardHistoryItem(ApiModel):
    transaction_id: int
    relative_day: int
    transaction_dt: int
    amount: float | None
    product: str | None
    region: str | None
    payer_email: str | None


class CardHistoryResponse(ApiModel):
    scope: str
    available: bool
    reason: str | None
    total_earlier: int
    items: list[CardHistoryItem]


class CaseHistoryEvent(ApiModel):
    audit_event_id: int
    event_type: str
    recorded_at: datetime
    decision_id: UUID | None
    reveal_id: UUID | None
    model_version: str | None
    model_hash: str | None
    policy_version: str | None
    policy_hash: str | None
    action: Literal["dismiss", "investigate", "escalate"] | None


class InvestigationResponse(ApiModel):
    """Everything an investigator reads for one case, built from its saved records. Never an outcome."""
    replay_id: UUID
    recommendation_id: UUID
    transaction_id: int
    evidence_source: EvidenceSource
    context: str
    risk_score: float
    risk_score_interpretation: str
    explanation_version: str | None
    explanation_digest: str | None
    facts: list[FactEvidenceResponse]
    missing_count: int
    reasons: list[ReasonResponse]
    behaviour: list[BehaviourItemResponse]
    checks: list[ConsistencyCheckResponse]
    consistent: bool
    brief: EvidenceBriefResponse
    card_history: CardHistoryResponse
    case_history: list[CaseHistoryEvent]
    decision_saved: bool
    outcome_revealed: bool


class NextCaseResponse(ApiModel):
    replay_id: UUID
    recommendation_id: UUID | None
    queue_position: int | None
    released_cases: int
    undecided_cases: int
    none_left: bool


# The same limits as the synthetic demo's decisions (api/demo_schemas.py, api/routes/demo.py).
MAX_DECISION_REASON = 2000
MAX_IDEMPOTENCY_KEY = 200
MAX_DECISION_BODY_BYTES = 16_384


class DecisionRequest(ApiModel):
    replay_id: UUID
    action: Literal["dismiss", "investigate", "escalate"]
    reason: str = Field(max_length=MAX_DECISION_REASON)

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
    evidence_source: EvidenceSource = "historical"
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
    risk_score_interpretation: str = HISTORICAL_SCORE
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
    evidence_source: EvidenceSource = "historical"
    context: str = HISTORICAL_CONTEXT
    release_context: str = HISTORICAL_RELEASE
    declared_start_day: int
    declared_end_day: int
    completed_at: datetime
    reconciliation: MissedCaseReconciliation
    items: list[MissedCaseResponse]


# The page limits of the lab's list answers since phase 3. Query() makes FastAPI enforce them on the query string.
PageLimit = Annotated[int, Query(ge=1, le=100)]
PageOffset = Annotated[int, Query(ge=0)]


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


PolicyLabCapacity = Literal["0.005", "0.01", "0.02", "0.05"]
PolicyLabRanker = Literal["historical_amount_rule", "lightgbm_selected_626"]


class PolicyLabInterval(ApiModel):
    point: float | None
    lower: float | None
    upper: float | None
    defined_draws: StrictInt


class PolicyLabReleaseAmounts(ApiModel):
    known_count: StrictInt
    missing_count: StrictInt
    known_amount_sum_dataset_usd: float


class PolicyLabCellAmounts(ApiModel):
    cohort_positives: PolicyLabReleaseAmounts
    found_positives: PolicyLabReleaseAmounts
    missed_positives: PolicyLabReleaseAmounts
    unnecessary_reviews: PolicyLabReleaseAmounts


class PolicyLabCapacityCeiling(ApiModel):
    maximum_found: StrictInt
    ceiling_recall: float | None
    actual_found_divided_by_maximum: float | None


class PolicyLabCell(ApiModel):
    ranker_id: PolicyLabRanker
    capacity: PolicyLabCapacity
    eligible_rows: StrictInt
    reviewed: StrictInt
    tp: StrictInt
    fp: StrictInt
    fn: StrictInt
    tn: StrictInt
    precision: PolicyLabInterval
    recall: PolicyLabInterval
    false_positives_per_1000: PolicyLabInterval
    capacity_ceiling: PolicyLabCapacityCeiling
    amount_coverage: PolicyLabCellAmounts


class PolicyLabMarginal(ApiModel):
    ranker_id: PolicyLabRanker
    from_capacity: PolicyLabCapacity
    to_capacity: PolicyLabCapacity
    incremental_reviews: StrictInt
    incremental_tp: StrictInt
    incremental_fp: StrictInt
    marginal_precision: float | None
    incremental_known_found_positive_amount_dataset_usd: float
    incremental_missing_found_positive_amount_count: StrictInt


class PolicyLabDifference(ApiModel):
    precision: PolicyLabInterval
    recall: PolicyLabInterval
    false_positives_per_1000: PolicyLabInterval


class PolicyLabComparison(ApiModel):
    capacity: PolicyLabCapacity
    reference: Literal["historical_amount_rule"]
    challenger: Literal["lightgbm_selected_626"]
    difference: PolicyLabDifference


class PolicyLabRanking(ApiModel):
    ranker_id: PolicyLabRanker
    implementation: str
    version: str


class PolicyLabCohort(ApiModel):
    first_day: StrictInt
    last_day: StrictInt
    day_count: StrictInt
    eligible_rows: StrictInt
    positive_labels: StrictInt
    negative_labels: StrictInt


class PolicyLabBootstrap(ApiModel):
    draws: StrictInt
    seed: StrictInt
    unique_days: StrictInt
    method: str
    sample_indices_sha256: str
    reused_lightgbm_intervals: StrictBool
    derived_rule_and_paired_intervals: StrictBool


class PolicyLabProvenance(ApiModel):
    code_sha256: dict[str, str]
    configuration_sha256: str
    input_sha256: dict[str, str]
    model_sha256: str
    policy_sha256: str
    preprocessor_sha256: str
    source_sha256: dict[str, str]


class PolicyLabReleaseResponse(ApiModel):
    """The committed development release, as `PolicyLabService` verified it. Totals only, no payment."""

    schema_version: StrictInt
    release_id: str
    result_kind: Literal["development_validation_analysis"]
    analysis_release_choice: Literal["D-009-choice-A"]
    artifact_digest: str
    cohort: PolicyLabCohort
    capacities: list[PolicyLabCapacity]
    rankers: list[PolicyLabRanking]
    cohort_positive_amount_coverage: PolicyLabReleaseAmounts
    cells: list[PolicyLabCell]
    adjacent_capacity_marginals: list[PolicyLabMarginal]
    ranker_comparisons: list[PolicyLabComparison]
    bootstrap: PolicyLabBootstrap
    provenance: PolicyLabProvenance
    limitations: list[str]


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
