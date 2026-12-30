export interface Replay {
  replay_id: string;
  replay_key: string;
  replay_kind: "smoke" | "full";
  declared_start_day: number;
  declared_end_day: number;
  expected_day_count: number;
  expected_event_count: number;
  expected_scored_row_count: number;
  intake_sealed: boolean;
  playback_cursor: number;
  replay_state: string;
  context: string;
}

export interface RunSummaryRecord {
  replay_id: string;
  replay_state: string;
  playback_cursor: number;
  expected_event_count: number;
  released_cases: number;
  decisions_recorded: number;
  outcomes_revealed: number;
  completed_at: string | null;
}

export interface CompletionReceipt extends Replay {
  completed_at: string;
  audit_event_id: number;
  audit_recorded_at: string;
}

export interface PermittedFacts {
  TransactionAmt: number | null;
  ProductCD: string | null;
  card1: string | null;
  card2: string | null;
  card3: string | null;
  card4: string | null;
  card5: string | null;
  card6: string | null;
  addr1: string | null;
  addr2: string | null;
  P_emaildomain: string | null;
  R_emaildomain: string | null;
}

export interface Provenance {
  source_hash: string;
  feature_version: string;
  feature_hash: string;
  preprocessor_version: string;
  preprocessor_hash: string;
  model_version: string;
  model_hash: string;
  policy_version: string;
  policy_hash: string;
}

export interface Contribution {
  group: string;
  display_name: string;
  contribution: number;
  actual_value: string | number | null;
  missing: boolean;
}

export interface ModelExplanation {
  explanation_version: string;
  base_value: number;
  raw_margin: number;
  reconciliation_error: number;
  groups: Contribution[];
  top_positive: Contribution[];
  top_negative: Contribution[];
  interpretation: string;
  content_digest: string;
}

export interface CaseItem {
  replay_id: string;
  recommendation_id: string;
  transaction_id: number;
  event_ordinal: number;
  transaction_dt: number;
  relative_day: number;
  permitted_facts: PermittedFacts;
  missing_fields: string[];
  risk_score: number;
  risk_score_interpretation: string;
  daily_rank: number;
  daily_capacity: number;
  selection_reason: string;
  explanation_version: string;
  attached_explanation_version: string | null;
  explanation: ModelExplanation | null;
  provenance: Provenance;
  context: string;
  decision_saved?: boolean;
  outcome_revealed?: boolean;
}

export interface CasePage {
  replay_id: string;
  playback_cursor: number;
  total: number;
  limit: number;
  offset: number;
  items: CaseItem[];
}

export type DecisionAction = "dismiss" | "investigate" | "escalate";

export interface DecisionReceipt {
  replay_id: string;
  recommendation_id: string;
  decision_id: string;
  action: DecisionAction;
  reason: string;
  decided_at: string;
  audit_event_id: number;
  audit_recorded_at: string;
}

export interface RevealReceipt {
  replay_id: string;
  recommendation_id: string;
  reveal_id: string;
  decision_id: string;
  revealed_at: string;
  audit_event_id: number;
  audit_recorded_at: string;
}

export interface WorkflowState {
  replay_id: string;
  recommendation_id: string;
  decision: DecisionReceipt | null;
  reveal: RevealReceipt | null;
}

export interface RevealedOutcome extends RevealReceipt {
  historical_outcome: 0 | 1;
}

export interface MissedCaseItem {
  replay_id: string;
  transaction_id: number;
  event_ordinal: number;
  transaction_dt: number;
  relative_day: number;
  permitted_facts: PermittedFacts;
  missing_fields: string[];
  risk_score: number;
  risk_score_interpretation: string;
  historical_outcome: 1;
  provenance: Provenance;
}

export interface MissedCaseReconciliation {
  eligible_scored_rows: number;
  selected_rows: number;
  missed_positive_rows: number;
  decided_selected_rows: number;
  undecided_selected_rows: number;
}

export interface MissedCasePage {
  replay_id: string;
  total: number;
  limit: number;
  offset: number;
  context: string;
  release_context: string;
  declared_start_day: number;
  declared_end_day: number;
  completed_at: string;
  reconciliation: MissedCaseReconciliation;
  items: MissedCaseItem[];
}

export type UnresolvedMutation = "unknown" | "retry-ready" | null;

export type TestModeEvidenceStatus = "pending" | "verified_applied" | "verified_no_change" | "unresolved";
export interface TestModeAuditEvent {
  audit_event_id: number; event_type: string; reason_code: string | null; recorded_at: string;
}
export interface TestModeHumanNote {
  note_id: string; note_text: string; created_at: string;
  audit_event_id: number; audit_recorded_at: string;
}
export interface TestModeEvidenceItem {
  receipt_id: string; environment: "test";
  evidence_source: "local_fixture" | "provider_test_mode";
  event_type: "payment.authorized" | "payment.captured" | "payment.failed";
  event_id_digest: string; provider_reference: string;
  provider_state: "authorized" | "captured" | "failed" | null;
  provider_state_source_time: string | null; receipt_time: string;
  processing_state: "received" | "processing" | "applied" | "evaluated_no_change" | "unresolved_retryable" | "unresolved_terminal";
  evidence_status: TestModeEvidenceStatus;
  duplicate_disposition: "new_only" | "exact_duplicate_observed";
  latest_audit: TestModeAuditEvent | null;
}
export interface TestModeEvidencePage {
  total: number; limit: number; offset: number; items: TestModeEvidenceItem[];
}
export interface TestModeEvidenceDetail extends TestModeEvidenceItem {
  audit_provenance: TestModeAuditEvent[]; human_notes: TestModeHumanNote[];
}
export interface TestModeNoteReceipt extends TestModeHumanNote { exact_retry: boolean; }

export type PolicyLabCapacity = "0.005" | "0.01" | "0.02" | "0.05";
export type PolicyLabRankerId = "historical_amount_rule" | "lightgbm_selected_626";

export interface PolicyLabInterval {
  point: number | null; lower: number | null; upper: number | null; defined_draws: number;
}
export interface PolicyLabAmountCoverage {
  known_count: number; missing_count: number; known_amount_sum_dataset_usd: number;
}
export interface PolicyLabCell {
  ranker_id: PolicyLabRankerId; capacity: PolicyLabCapacity; eligible_rows: number;
  reviewed: number; tp: number; fp: number; fn: number; tn: number;
  precision: PolicyLabInterval; recall: PolicyLabInterval;
  false_positives_per_1000: PolicyLabInterval;
  capacity_ceiling: {
    maximum_found: number; ceiling_recall: number; actual_found_divided_by_maximum: number;
  };
  amount_coverage: {
    cohort_positives: PolicyLabAmountCoverage; found_positives: PolicyLabAmountCoverage;
    missed_positives: PolicyLabAmountCoverage; unnecessary_reviews: PolicyLabAmountCoverage;
  };
}
export interface PolicyLabMarginal {
  ranker_id: PolicyLabRankerId; from_capacity: PolicyLabCapacity; to_capacity: PolicyLabCapacity;
  incremental_reviews: number; incremental_tp: number; incremental_fp: number;
  marginal_precision: number | null;
  incremental_known_found_positive_amount_dataset_usd: number;
  incremental_missing_found_positive_amount_count: number;
}
export interface PolicyLabComparison {
  capacity: PolicyLabCapacity; reference: "historical_amount_rule";
  challenger: "lightgbm_selected_626";
  difference: { precision: PolicyLabInterval; recall: PolicyLabInterval;
    false_positives_per_1000: PolicyLabInterval };
}
export interface PolicyLabRelease {
  schema_version: number; release_id: string; result_kind: "development_validation_analysis";
  analysis_release_choice: "D-009-choice-A"; artifact_digest: string;
  cohort: { first_day: number; last_day: number; day_count: number; eligible_rows: number;
    positive_labels: number; negative_labels: number };
  capacities: PolicyLabCapacity[];
  rankers: Array<{ ranker_id: PolicyLabRankerId; implementation: string; version: string }>;
  cohort_positive_amount_coverage: PolicyLabAmountCoverage;
  cells: PolicyLabCell[]; adjacent_capacity_marginals: PolicyLabMarginal[];
  ranker_comparisons: PolicyLabComparison[];
  bootstrap: { draws: number; seed: number; unique_days: number; method: string;
    sample_indices_sha256: string; reused_lightgbm_intervals: boolean;
    derived_rule_and_paired_intervals: boolean };
  provenance: {
    code_sha256: Record<string, string>; configuration_sha256: string;
    input_sha256: Record<string, string>; model_sha256: string; policy_sha256: string;
    preprocessor_sha256: string; source_sha256: Record<string, string>;
  };
  limitations: string[];
}

export interface PolicyLabScenarioRequest {
  release_id: string; ranker_id: PolicyLabRankerId; capacity: PolicyLabCapacity;
  review_cost: string; false_positive_friction: string; prevention_fraction: string;
}
export type PolicyLabBreakEvenState = "calculated" | "no_finite_break_even" |
  "undefined_indifferent" | "zero_cost_break_even" | "impossible_above_100_percent" |
  "already_non_worse_at_zero_percent" | "incomplete_amount_coverage";
export interface PolicyLabScenarioResponse {
  release_id: string; ranker_id: PolicyLabRankerId; capacity: PolicyLabCapacity;
  assumptions: { review_cost: string; false_positive_friction: string; prevention_fraction: string };
  measured: { reviewed: number; unnecessary_reviews: number;
    found_positive_amount_coverage: { known_count: number; missing_count: number;
      known_amount_sum_dataset_usd: string } };
  formula_terms: {
    prevention_fraction_times_known_found_positive_amount_dataset_usd: string;
    review_cost_times_reviews: string;
    false_positive_friction_times_unnecessary_reviews: string;
  };
  estimated_scenario_value_dataset_usd: string;
  estimate_status: "complete" | "incomplete_amount_coverage";
  scenario_label: "assumption_based_scenario_estimate";
  marginal_break_even: Array<{
    from_capacity: "0.005" | "0.01" | "0.02"; to_capacity: "0.01" | "0.02" | "0.05";
    incremental_reviews: number; incremental_unnecessary_reviews: number;
    incremental_assumed_cost_dataset_usd: string;
    amount_coverage: { status: "complete" | "incomplete";
      known_amount_sum_dataset_usd: string; missing_count: number;
      missing_amount_treatment: "not_imputed_as_zero" };
    state: PolicyLabBreakEvenState; break_even_prevention_fraction: string | null;
  }>;
  limitations: {
    scenario_basis: "supplied_assumptions_not_observed_savings"; amount_units: "dataset USD";
    amount_interpretation: "associated_amount_not_loss_or_prevented_loss";
    missing_amount_treatment: "not_imputed_or_extrapolated";
    inference_boundary: "published_aggregates_may_enable_inference_no_privacy_guarantee";
  };
}

// Synthetic demo (docs/DEMO_API.md). Demo answers name the outcome synthetic_outcome.
export interface DemoCaseProgress {
  recommendation_id: string;
  daily_rank: number;
  decision: DecisionReceipt | null;
  reveal: RevealReceipt | null;
}

export interface DemoCompletion {
  completed_at: string;
  audit_event_id: number;
  audit_recorded_at: string;
}

export type DemoRunState = "preparing" | "in_review" | "ready_to_complete" | "completed";

export interface DemoRun {
  evidence_source: "synthetic";
  context: string;
  replay_id: string;
  run_number: number;
  state: DemoRunState;
  active_budget: string;
  payments: number;
  released_cases: number;
  decisions_recorded: number;
  outcomes_revealed: number;
  cases: DemoCaseProgress[];
  completion: DemoCompletion | null;
}

export interface DemoEarlierRun {
  replay_id: string;
  run_number: number;
  created_at: string;
}

export interface DemoSession {
  evidence_source: "synthetic";
  context: string;
  status: "not_started" | "active" | "expired";
  expires_at: string | null;
  can_start_again: boolean;
  current_run: DemoRun | null;
  earlier_runs: DemoEarlierRun[];
}

export interface DemoOutcome extends RevealReceipt {
  evidence_source: "synthetic";
  outcome_basis: "invented_for_demo";
  synthetic_outcome: 0 | 1;
}

export interface DemoMissedCaseItem extends Omit<MissedCaseItem, "historical_outcome"> {
  outcome_basis: "invented_for_demo";
  synthetic_outcome: 1;
}

export interface DemoMissedCasePage extends Omit<MissedCasePage, "items"> {
  evidence_source: "synthetic";
  items: DemoMissedCaseItem[];
}

// Step 3 (D-028): one case's investigation, built from its saved records. Never an outcome.
export interface InvestigationFact {
  field: keyof PermittedFacts;
  label: string;
  value: string | number | null;
  status: "present" | "missing" | "not_recorded";
}

export interface InvestigationCheck { check: string; passed: boolean; detail: string; }

export interface BriefSentence {
  kind: "why_here" | "raised" | "lowered" | "missing" | "check" | "boundary";
  text: string;
  refs: string[];
}

export interface InvestigationReason extends Contribution { direction: "raised" | "lowered"; sentence: string; }

export interface BehaviourItem {
  key: string;
  label: string;
  value: string | number | null;
  missing: boolean;
  source: "model_input" | "formula_part" | "derived";
  inputs: string[];
}

export interface EarlierPayment {
  transaction_id: number;
  relative_day: number;
  transaction_dt: number;
  amount: number | null;
  product: string | null;
  region: string | null;
  payer_email: string | null;
}

export interface CaseHistoryEvent {
  audit_event_id: number;
  event_type: string;
  recorded_at: string;
  decision_id: string | null;
  reveal_id: string | null;
  model_version: string | null;
  model_hash: string | null;
  policy_version: string | null;
  policy_hash: string | null;
  action: DecisionAction | null;
}

export interface Investigation {
  replay_id: string;
  recommendation_id: string;
  transaction_id: number;
  explanation_version: string | null;
  explanation_digest: string | null;
  facts: InvestigationFact[];
  missing_count: number;
  reasons: InvestigationReason[];
  behaviour: BehaviourItem[];
  checks: InvestigationCheck[];
  consistent: boolean;
  brief: { brief_version: string; sentences: BriefSentence[]; digest: string };
  card_history: {
    scope: string; available: boolean; reason: string | null; total_earlier: number; items: EarlierPayment[];
  };
  case_history: CaseHistoryEvent[];
}

/** The next case without a decision, in queue order and across pages. */
export interface NextCase {
  replay_id: string;
  recommendation_id: string | null;
  queue_position: number | null;
  released_cases: number;
  undecided_cases: number;
  none_left: boolean;
}

// The committed research results (FA-01), for the start page and Research.
export interface ResearchInterval { point: number; lower: number; upper: number; }

export interface ResearchMethod {
  method: string;
  name: string;
  status: string;
  found: number;
  precision: ResearchInterval;
  recall: ResearchInterval;
  false_positives_per_1000: ResearchInterval;
}

export interface ResearchDifference {
  pair: string; precision: ResearchInterval; recall: ResearchInterval; false_positives_per_1000: ResearchInterval;
}

export interface ResearchEvidence {
  evidence_kind: "historical";
  label: string;
  held_out: {
    label: string; first_day: number; last_day: number; day_count: number; payments: number; fraud_labels: number;
    reviews_per_method: number; budget: Budget;
    limits_set_in_advance: {
      precision_lower_end_at_least: number; false_positives_per_1000_upper_end_at_most: number; deciding_model: string;
    };
    passed: boolean;
    failures: { limit: string; met: boolean; sentence: string }[];
    both_failures_stand: string;
    outcome: string;
    methods: (ResearchMethod & { meets_precision_limit: boolean; meets_false_positive_limit: boolean; decides_the_gate: boolean })[];
    paired_differences: ResearchDifference[];
  };
  development: {
    label: string; first_day: number; last_day: number; payments: number; fraud_rate: number;
    budgets: { budget: Budget; reviews: number; methods: ResearchMethod[] }[];
  };
  bridge: {
    label: string; rules_version: string; sentence: string; limits: string; success_wording: string; shows_signal: boolean;
    tested_rules: { rule: string; stand_in: string }[];
    untestable_rules: { rule: string; reason: string }[];
    budgets: {
      budget: Budget; reviews: number; rules_found: number; amount_rule_found: number; a0_found: number; n3_found: number;
      found_by_chance: number; rules_precision: ResearchInterval;
    }[];
  };
  model_limits: { statements: string[] };
  source_files: { path: string; sha256: string }[];
}

/** The four review capacities of the research and of every debrief. */
export type Budget = "0.005" | "0.01" | "0.02" | "0.05";

export interface DebriefExample {
  transaction_id: number;
  event_ordinal: number;
  transaction_dt: number;
  relative_day: number;
  permitted_facts: PermittedFacts;
  missing_fields: string[];
  risk_score: number;
  recommendation_id: string | null;
  daily_rank: number | null;
  decision_action: DecisionAction | null;
  day_rank: number;
  day_payments: number;
}

export interface DebriefBudget {
  budget: Budget; active: boolean; reviewed: number; found: number; unnecessary: number; missed: number;
}

/** One shape for both sources. The server gives it only after the review has ended. */
export interface Debrief {
  replay_id: string;
  declared_start_day: number;
  declared_end_day: number;
  completed_at: string;
  active_budget: Budget;
  totals: {
    payments: number; positives: number; reviewed: number; found: number; unnecessary: number;
    missed: number; decided: number; undecided: number; revealed: number;
  };
  decisions: { action: DecisionAction; found: number; unnecessary: number }[];
  budgets: DebriefBudget[];
  example_limit: number;
  examples: { found: DebriefExample[]; unnecessary: DebriefExample[]; missed: DebriefExample[] };
  reconciliation: { saved_queue: number; recomputed_active_queue: number; same_cases: boolean };
  wording: { found: string; unnecessary: string; missed: string; scorer: string; note: string };
  provenance: Provenance;
}

export interface MeasuredInterval extends ResearchInterval { defined_draws?: number; }
export type Measure = "precision" | "recall" | "false_positives_per_1000";

/** The public comparison of the Policy Lab, from a committed file. */
export interface BudgetComparison {
  evidence_kind: "historical";
  label: string;
  never_final_performance: string;
  cohort: { first_day: number; last_day: number; day_count: number; eligible_rows: number; positive_labels: number; negative_labels: number };
  capacities: Budget[];
  rankers: { ranker_id: PolicyLabRankerId; implementation: string; version: string; name: string; status: string }[];
  cells: ({ ranker_id: PolicyLabRankerId; capacity: Budget; reviewed: number; tp: number; fp: number } & Record<Measure, MeasuredInterval>)[];
  amounts_note: string;
  source_file: { path: string; sha256: string };
}

export type AssumptionName = "net_loss_per_fraud" | "catch_rate" | "stoppable_rate" | "review_cost" | "good_order_cost";
export interface Span { low: number; high: number; }
export interface EconomicsRequest { assumptions: Record<AssumptionName, Span>; fraud_share?: Span; }

/** Break-even arithmetic on the reader's own numbers. Never a measured result. */
export interface Economics {
  evidence_kind: "assumptions";
  label: string;
  inputs: ({ name: AssumptionName; description: string } & Span)[];
  fraud_share: Span | null;
  break_even_share: Span | null;
  never_pays_for_some_assumptions: boolean;
  sentence: string;
  note: string;
  net_per_review: (Span & { label: string }) | null;
  limitations: string[];
}
