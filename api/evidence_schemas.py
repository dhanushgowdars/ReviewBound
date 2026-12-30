"""Typed answers of step 4 of D-028: research evidence (FA-01), the Policy Lab chart (FA-27) and review
economics (FA-19). Historical research results and the reader's own assumptions, never a demo result."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt


class EvidenceModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class EvidenceInterval(EvidenceModel):
    point: float
    lower: float
    upper: float
    defined_draws: int


class EvidenceModelName(EvidenceModel):
    method: Literal["a0", "n3", "amount_rule"]
    name: str
    status: Literal["historical_research_baseline", "evaluated_not_adopted", "comparison_rule"]
    description: str


class HeldOutLimits(EvidenceModel):
    precision_lower_end_at_least: float
    false_positives_per_1000_upper_end_at_most: float
    deciding_model: Literal["n3"]
    bootstrap_draws: int
    bootstrap_seed: int
    source: str


class HeldOutFailure(EvidenceModel):
    limit: Literal["precision_lower_at_least_40_percent", "false_positives_upper_at_most_6"]
    met: Literal[False]
    sentence: str


class HeldOutMethod(EvidenceModel):
    method: Literal["a0", "n3", "amount_rule"]
    name: str
    status: Literal["historical_research_baseline", "evaluated_not_adopted", "comparison_rule"]
    description: str
    found: int
    precision: EvidenceInterval
    recall: EvidenceInterval
    false_positives_per_1000: EvidenceInterval
    meets_precision_limit: bool
    meets_false_positive_limit: bool
    decides_the_gate: bool


class PairedDifference(EvidenceModel):
    pair: Literal["n3_minus_a0", "n3_minus_amount_rule"]
    precision: EvidenceInterval
    recall: EvidenceInterval
    false_positives_per_1000: EvidenceInterval


class HeldOutResult(EvidenceModel):
    label: str
    result_kind: Literal["held_out_final_test"]
    first_day: int
    last_day: int
    day_count: int
    payments: int
    fraud_labels: int
    reviews_per_method: int
    budget: str
    limits_set_in_advance: HeldOutLimits
    passed: Literal[False]
    failures: list[HeldOutFailure] = Field(min_length=2, max_length=2)
    both_failures_stand: str
    outcome: str
    methods: list[HeldOutMethod]
    paired_differences: list[PairedDifference]


class DevelopmentMethod(EvidenceModel):
    method: Literal["a0", "n3", "amount_rule"]
    name: str
    status: Literal["historical_research_baseline", "evaluated_not_adopted", "comparison_rule"]
    found: int
    precision: EvidenceInterval
    recall: EvidenceInterval
    false_positives_per_1000: EvidenceInterval


class DevelopmentBudget(EvidenceModel):
    budget: Literal["0.005", "0.01", "0.02", "0.05"]
    reviews: int
    methods: list[DevelopmentMethod]


class DevelopmentResults(EvidenceModel):
    label: str
    result_kind: Literal["development"]
    first_day: int
    last_day: int
    payments: int
    fraud_rate: float
    budgets: list[DevelopmentBudget]


class BridgeRule(EvidenceModel):
    rule: str
    stand_in: str


class BridgeUntestableRule(EvidenceModel):
    rule: str
    reason: str


class BridgeBudget(EvidenceModel):
    budget: Literal["0.005", "0.01", "0.02", "0.05"]
    reviews: int
    rules_found: int
    amount_rule_found: int
    a0_found: int
    n3_found: int
    found_by_chance: float
    rules_precision: EvidenceInterval


class BridgeResult(EvidenceModel):
    label: str
    result_kind: Literal["development_bridge_test"]
    rules_version: str
    sentence: str
    limits: str
    success_wording: str
    shows_signal: bool
    tested_rules: list[BridgeRule]
    untestable_rules: list[BridgeUntestableRule]
    budgets: list[BridgeBudget]


class A0AgainstLimits(EvidenceModel):
    precision_lower_end: float
    precision_lower_end_at_least: float
    meets_precision_limit: bool
    false_positives_per_1000_upper_end: float
    false_positives_per_1000_upper_end_at_most: float
    meets_false_positive_limit: bool


class ModelLimits(EvidenceModel):
    statements: list[str]
    a0_held_out_against_limits: A0AgainstLimits


class SourceFile(EvidenceModel):
    path: str
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class ResearchEvidenceResponse(EvidenceModel):
    evidence_kind: Literal["historical"]
    label: str
    models: list[EvidenceModelName]
    held_out: HeldOutResult
    development: DevelopmentResults
    bridge: BridgeResult
    model_limits: ModelLimits
    source_files: list[SourceFile]


class ComparisonCohort(EvidenceModel):
    first_day: int
    last_day: int
    day_count: int
    eligible_rows: int
    positive_labels: int
    negative_labels: int


class ComparisonRanker(EvidenceModel):
    ranker_id: Literal["historical_amount_rule", "lightgbm_selected_626"]
    implementation: str
    version: str
    name: str
    status: Literal["historical_research_baseline", "comparison_rule"]


class ComparisonCell(EvidenceModel):
    ranker_id: Literal["historical_amount_rule", "lightgbm_selected_626"]
    capacity: Literal["0.005", "0.01", "0.02", "0.05"]
    reviewed: int
    tp: int
    fp: int
    precision: EvidenceInterval
    recall: EvidenceInterval
    false_positives_per_1000: EvidenceInterval


class PolicyLabComparisonResponse(EvidenceModel):
    evidence_kind: Literal["historical"]
    label: str
    result_kind: Literal["development_validation_analysis"]
    analysis_release_choice: Literal["D-009-choice-A"]
    never_final_performance: str
    cohort: ComparisonCohort
    capacities: list[Literal["0.005", "0.01", "0.02", "0.05"]]
    rankers: list[ComparisonRanker]
    cells: list[ComparisonCell] = Field(min_length=8, max_length=8)
    amounts_note: str
    source_file: SourceFile


# Review economics (FA-19): the reader's own assumptions, given to core/review_economics.py as built.

Amount = StrictInt | StrictFloat


class AssumptionRange(EvidenceModel):
    low: Amount
    high: Amount


Assumption = Amount | AssumptionRange


class EconomicsAssumptions(EvidenceModel):
    net_loss_per_fraud: Assumption
    catch_rate: Assumption
    stoppable_rate: Assumption
    review_cost: Assumption
    good_order_cost: Assumption


class EconomicsRequest(EvidenceModel):
    assumptions: EconomicsAssumptions
    fraud_share: Assumption | None = None


class ShareRange(EvidenceModel):
    low: float
    high: float


class NetPerReview(EvidenceModel):
    low: float
    high: float
    label: Literal["Your assumptions"]


class EconomicsInput(EvidenceModel):
    name: Literal["net_loss_per_fraud", "catch_rate", "stoppable_rate", "review_cost", "good_order_cost"]
    description: str
    low: float
    high: float


class EconomicsResponse(EvidenceModel):
    evidence_kind: Literal["assumptions"]
    label: Literal["Your assumptions"]
    scenario_basis: Literal["supplied_assumptions_not_observed_savings"]
    calculation: Literal["core.review_economics.break_even"]
    inputs: list[EconomicsInput]
    fraud_share: ShareRange | None
    break_even_share: ShareRange | None
    never_pays_for_some_assumptions: bool
    sentence: str
    note: str
    net_per_review: NetPerReview | None
    limitations: list[str]
