// Invented debrief answers in the API's shape, for the unit and the browser tests. No dataset row and no result.
import type { CaseItem, Debrief, DebriefExample, MissedCasePage, PermittedFacts, Replay, WorkflowState } from "../types";

export const HISTORICAL_RUN = "00000000-0000-4000-8000-0000000000bb";
const provenance = {
  source_hash: "a".repeat(64), feature_version: "invented-inputs", feature_hash: "b".repeat(64), preprocessor_version: "invented-preprocessor",
  preprocessor_hash: "c".repeat(64), model_version: "invented-model", model_hash: "d".repeat(64), policy_version: "daily-top-share-v1", policy_hash: "e".repeat(64),
};
const datasetFacts = (index: number): PermittedFacts => ({
  TransactionAmt: 20 + index, ProductCD: "W", card1: String(1000 + index), card2: null, card3: "150", card4: "visa", card5: null, card6: "debit",
  addr1: index % 3 ? "120" : null, addr2: "87", P_emaildomain: "example.test", R_emaildomain: null,
});
const demoFacts = (index: number): PermittedFacts => ({
  ...datasetFacts(index), TransactionAmt: 9000 + index, ProductCD: "Travel", card1: `DEMO-CARD-${100 + index}`, card3: null, card4: null, addr1: "DEMO-REGION-3", addr2: null,
  P_emaildomain: "post.example", R_emaildomain: "post.example",
});

const example = (index: number, rank: number, facts: PermittedFacts, payments: number, more: Partial<DebriefExample> = {}): DebriefExample => ({
  transaction_id: 7000 + index, event_ordinal: index + 1, transaction_dt: 102 * 86400 + index * 60, relative_day: 102, permitted_facts: facts, missing_fields: [],
  risk_score: 0.9 - index / 200, recommendation_id: null, daily_rank: null, decision_action: null, day_rank: rank, day_payments: payments, ...more,
});

/** Two days, 4,000 payments and 100 labelled frauds, so there are far too many to draw one by one. */
export const historicalDebrief: Debrief = {
  replay_id: HISTORICAL_RUN, declared_start_day: 102, declared_end_day: 103, completed_at: "2026-12-26T10:00:00Z", active_budget: "0.01",
  totals: { payments: 4000, positives: 100, reviewed: 40, found: 15, unnecessary: 25, missed: 85, decided: 12, undecided: 28, revealed: 11 },
  decisions: [{ action: "dismiss", found: 1, unnecessary: 6 }, { action: "investigate", found: 3, unnecessary: 1 }, { action: "escalate", found: 1, unnecessary: 0 }],
  budgets: [
    { budget: "0.005", active: false, reviewed: 20, found: 9, unnecessary: 11, missed: 91 }, { budget: "0.01", active: true, reviewed: 40, found: 15, unnecessary: 25, missed: 85 },
    { budget: "0.02", active: false, reviewed: 80, found: 27, unnecessary: 53, missed: 73 }, { budget: "0.05", active: false, reviewed: 200, found: 48, unnecessary: 152, missed: 52 }],
  example_limit: 3,
  examples: {
    found: [0, 1, 2].map((index) => example(index, index + 1, datasetFacts(index), 2000, { recommendation_id: `case-${index}`, daily_rank: index + 1, decision_action: index ? null : "investigate" })),
    unnecessary: [3, 4, 5].map((index) => example(index, index + 1, datasetFacts(index), 2000, { recommendation_id: `case-${index}`, daily_rank: index + 1 })),
    missed: [100, 101, 102].map((index) => example(index, index - 79, datasetFacts(index), 2000)),
  },
  reconciliation: { saved_queue: 40, recomputed_active_queue: 40, same_cases: true },
  wording: { found: "frauds found", unnecessary: "unnecessary reviews", missed: "missed frauds",
    scorer: "Saved scores of invented-model: an uncalibrated ordering score, not a chance of fraud.",
    note: "Counts of this replay from its saved scores and the outcomes released at completion. They describe this period only. No savings are claimed." },
  provenance,
};

export const historicalRun = (changes: Partial<Replay> = {}): Replay => ({
  replay_id: HISTORICAL_RUN, replay_key: "prepared", replay_kind: "smoke", declared_start_day: 102, declared_end_day: 103, expected_day_count: 2,
  expected_event_count: 4000, expected_scored_row_count: 4000, intake_sealed: true, playback_cursor: 4000, replay_state: "completed", context: "IEEE-CIS historical replay", ...changes,
});

const page = (total: number, limit: number, offset: number, made: (index: number) => MissedCasePage["items"][number], debrief: Debrief): MissedCasePage => ({
  replay_id: debrief.replay_id, total, limit, offset, context: "", release_context: "", declared_start_day: debrief.declared_start_day, declared_end_day: debrief.declared_end_day,
  completed_at: debrief.completed_at,
  reconciliation: { eligible_scored_rows: debrief.totals.payments, selected_rows: debrief.totals.reviewed, missed_positive_rows: total, decided_selected_rows: debrief.totals.decided, undecided_selected_rows: debrief.totals.undecided },
  items: Array.from({ length: Math.max(0, Math.min(limit, total - offset)) }, (_, index) => made(offset + index)),
});
const missedItem = (run: string, index: number, facts: PermittedFacts, scale: (index: number) => number) => ({
  replay_id: run, transaction_id: 7100 + index, event_ordinal: 101 + index, transaction_dt: 102 * 86400 + 6000 + index * 60, relative_day: 102, permitted_facts: facts,
  missing_fields: [], risk_score: scale(index), risk_score_interpretation: "uncalibrated risk score", historical_outcome: 1 as const, provenance,
});
export const historicalMissed = (limit: number, offset: number) => page(85, limit, offset, (index) => missedItem(HISTORICAL_RUN, index, datasetFacts(100 + index), (at) => 0.2 - at / 1000), historicalDebrief);

/** 40 reviewed payments over two days. The first twelve have a decision, and eleven of those an outcome. */
export const historicalCases = (template: CaseItem): CaseItem[] => Array.from({ length: 40 }, (_, index) => ({
  ...template, replay_id: HISTORICAL_RUN, recommendation_id: `case-${index}`, transaction_id: 7000 + index, event_ordinal: index + 1, transaction_dt: (index < 20 ? 102 : 103) * 86400 + index * 60,
  relative_day: index < 20 ? 102 : 103, daily_rank: (index % 20) + 1, daily_capacity: 20, permitted_facts: datasetFacts(index), missing_fields: [], risk_score: 0.9 - index / 200,
  risk_score_interpretation: "uncalibrated risk score", selection_reason: "Prepared selection sentence.", explanation: null, attached_explanation_version: null,
  context: "IEEE-CIS historical replay", decision_saved: index < 12, outcome_revealed: index < 11, provenance,
}));
export const historicalState = (index: number): WorkflowState => {
  const base = { replay_id: HISTORICAL_RUN, recommendation_id: `case-${index}` }, at = `2026-12-26T09:${String(10 + index).padStart(2, "0")}:00Z`;
  return { ...base,
    decision: index < 12 ? { ...base, decision_id: `decision-${index}`, action: index % 2 ? "dismiss" : "investigate", reason: `Prepared reason ${index}.`, decided_at: at, audit_event_id: 300 + index * 2, audit_recorded_at: at } : null,
    reveal: index < 11 ? { ...base, reveal_id: `reveal-${index}`, decision_id: `decision-${index}`, revealed_at: at, audit_event_id: 301 + index * 2, audit_recorded_at: at } : null };
};

/** One invented day of 200 payments with five problems. All five places are given, so each square is exact. */
export const demoDebrief = (runId: string, cases: [string, string]): Debrief => ({
  ...historicalDebrief, replay_id: runId, declared_start_day: 120, declared_end_day: 120,
  totals: { payments: 200, positives: 4, reviewed: 2, found: 1, unnecessary: 1, missed: 3, decided: 2, undecided: 0, revealed: 2 },
  decisions: [{ action: "dismiss", found: 0, unnecessary: 1 }, { action: "investigate", found: 1, unnecessary: 0 }, { action: "escalate", found: 0, unnecessary: 0 }],
  budgets: [{ budget: "0.005", active: false, reviewed: 1, found: 1, unnecessary: 0, missed: 3 }, { budget: "0.01", active: true, reviewed: 2, found: 1, unnecessary: 1, missed: 3 },
    { budget: "0.02", active: false, reviewed: 4, found: 2, unnecessary: 2, missed: 2 }, { budget: "0.05", active: false, reviewed: 10, found: 3, unnecessary: 7, missed: 1 }],
  examples: {
    found: [example(0, 1, demoFacts(0), 200, { relative_day: 120, risk_score: 104, recommendation_id: cases[0], daily_rank: 1, decision_action: "investigate" })],
    unnecessary: [example(1, 2, demoFacts(1), 200, { relative_day: 120, risk_score: 92, recommendation_id: cases[1], daily_rank: 2, decision_action: "dismiss" })],
    missed: [[100, 3], [101, 9], [102, 14]].map(([index, rank]) => example(index, rank, demoFacts(index), 200, { relative_day: 120, risk_score: 90 - rank })),
  },
  reconciliation: { saved_queue: 2, recomputed_active_queue: 2, same_cases: true },
  wording: { found: "invented positives found", unnecessary: "reviews where the invented outcome was not positive", missed: "invented positives missed",
    scorer: "The demo points formula (demo-points-v1): a published points formula, not a trained model. A higher total means look sooner.",
    note: "Synthetic demo: 200 invented payments with outcomes placed by hand. Teaching material about review budgets, not a measure of any model." },
  provenance: { ...provenance, model_version: "demo-points-v1" },
});
export function demoMissed(runId: string, limit: number, offset: number) {
  const answer = page(3, limit, offset, (index) => missedItem(runId, index, demoFacts(100 + index), (at) => 87 - at), demoDebrief(runId, ["", ""]));
  return { ...answer, items: answer.items.map(({ historical_outcome, ...item }) => ({ ...item, synthetic_outcome: historical_outcome, outcome_basis: "invented_for_demo" as const })) };
}
