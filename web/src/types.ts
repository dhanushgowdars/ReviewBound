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
