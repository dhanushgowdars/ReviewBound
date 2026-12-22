import "@testing-library/jest-dom/vitest";
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../api";
import type { CaseItem, DecisionReceipt, PolicyLabBreakEvenState, PolicyLabRelease, PolicyLabScenarioResponse, Replay, WorkflowState } from "../types";
import App from "../App";
import PolicyLab from "./PolicyLab";

vi.mock("../api", () => ({
  ApiError: class ApiError extends Error { constructor(public status: number) { super(); } },
  getPolicyLabEvaluation: vi.fn(), simulatePolicy: vi.fn(),
  referenceReplay: vi.fn(), listCases: vi.fn(), getCase: vi.fn(), advanceReplay: vi.fn(),
  completeReplay: vi.fn(), listMissedCases: vi.fn(), getWorkflowState: vi.fn(),
  getRevealedOutcome: vi.fn(), saveDecision: vi.fn(), revealOutcome: vi.fn(),
  listTestModeEvidence: vi.fn(), getTestModeEvidence: vi.fn(), appendTestModeNote: vi.fn(),
}));

const interval = (point: number | null) => ({
  point, lower: point === null ? null : point - 0.01,
  upper: point === null ? null : point + 0.01, defined_draws: point === null ? 0 : 2000,
});
const coverage = (known: number, missing = 0) => ({
  known_count: known, missing_count: missing, known_amount_sum_dataset_usd: known * 10,
});

function release(releaseId = "p4-t6-development-validation-v1"): PolicyLabRelease {
  const capacities = ["0.005", "0.01", "0.02", "0.05"] as const;
  const rankers = ["historical_amount_rule", "lightgbm_selected_626"] as const;
  return {
    schema_version: 1, release_id: releaseId, result_kind: "development_validation_analysis",
    analysis_release_choice: "D-009-choice-A", artifact_digest: "5dab".padEnd(64, "0"),
    cohort: { first_day: 102, last_day: 140, day_count: 39, eligible_rows: 115790,
      positive_labels: 4551, negative_labels: 111239 },
    capacities: [...capacities],
    rankers: rankers.map((ranker_id) => ({ ranker_id,
      implementation: ranker_id === "historical_amount_rule" ? "core.rules.rank_rule" : "LightGBM 4.6.0",
      version: ranker_id === "historical_amount_rule" ? "amount-relative-v1" : "626 iterations" })),
    cohort_positive_amount_coverage: coverage(4551),
    cells: rankers.flatMap((ranker_id, rankerIndex) => capacities.map((capacity, capacityIndex) => {
      const reviewed = [562, 1143, 2299, 5773][capacityIndex];
      const tp = (rankerIndex ? [290, 542, 869, 1558] : [33, 65, 118, 329])[capacityIndex];
      return { ranker_id, capacity, eligible_rows: 115790, reviewed, tp, fp: reviewed - tp,
        fn: 4551 - tp, tn: 111239 - (reviewed - tp), precision: interval(tp / reviewed),
        recall: interval(tp / 4551), false_positives_per_1000: interval((reviewed - tp) / 115.79),
        capacity_ceiling: { maximum_found: reviewed, ceiling_recall: reviewed / 4551,
          actual_found_divided_by_maximum: tp / reviewed },
        amount_coverage: { cohort_positives: coverage(4551), found_positives: coverage(tp),
          missed_positives: coverage(4551 - tp), unnecessary_reviews: coverage(reviewed - tp) } };
    })),
    adjacent_capacity_marginals: rankers.flatMap((ranker_id) => capacities.slice(0, -1).map((from, index) => ({
      ranker_id, from_capacity: from, to_capacity: capacities[index + 1], incremental_reviews: 581,
      incremental_tp: 30, incremental_fp: 551, marginal_precision: 30 / 581,
      incremental_known_found_positive_amount_dataset_usd: 300,
      incremental_missing_found_positive_amount_count: 0,
    }))),
    ranker_comparisons: capacities.map((capacity) => ({ capacity,
      reference: "historical_amount_rule", challenger: "lightgbm_selected_626",
      difference: { precision: interval(0.4), recall: interval(0.1), false_positives_per_1000: interval(-4) } })),
    bootstrap: { draws: 2000, seed: 20261126, unique_days: 39,
      method: "paired 39-day block bootstrap over frozen daily confusion counts",
      sample_indices_sha256: "7".repeat(64), reused_lightgbm_intervals: true,
      derived_rule_and_paired_intervals: true },
    provenance: { code_sha256: { builder: "b".repeat(64), metrics: "m".repeat(64) },
      configuration_sha256: "c".repeat(64), input_sha256: { p1_rules_report: "1".repeat(64) },
      model_sha256: "d".repeat(64), policy_sha256: "e".repeat(64),
      preprocessor_sha256: "f".repeat(64), source_sha256: { transaction: "t".repeat(64), identity: "i".repeat(64) } },
    limitations: ["development-validation analysis; never final performance",
      "fixed aggregates can permit inference when combined with outside knowledge"],
  };
}

function scenario(overrides: Partial<PolicyLabScenarioResponse> = {}): PolicyLabScenarioResponse {
  return {
    release_id: "p4-t6-development-validation-v1", ranker_id: "lightgbm_selected_626", capacity: "0.01",
    assumptions: { review_cost: "10", false_positive_friction: "2", prevention_fraction: "0.25" },
    measured: { reviewed: 1143, unnecessary_reviews: 600,
      found_positive_amount_coverage: { known_count: 500, missing_count: 1,
        known_amount_sum_dataset_usd: "10000" } },
    formula_terms: { prevention_fraction_times_known_found_positive_amount_dataset_usd: "5000",
      review_cost_times_reviews: "1143", false_positive_friction_times_unnecessary_reviews: "1200" },
    estimated_scenario_value_dataset_usd: "2657", estimate_status: "incomplete_amount_coverage",
    scenario_label: "assumption_based_scenario_estimate",
    marginal_break_even: [
      { from_capacity: "0.005", to_capacity: "0.01", incremental_reviews: 581,
        incremental_unnecessary_reviews: 500, incremental_assumed_cost_dataset_usd: "1581",
        amount_coverage: { status: "incomplete", known_amount_sum_dataset_usd: "3000", missing_count: 1,
          missing_amount_treatment: "not_imputed_as_zero" }, state: "incomplete_amount_coverage",
        break_even_prevention_fraction: null },
      { from_capacity: "0.01", to_capacity: "0.02", incremental_reviews: 1157,
        incremental_unnecessary_reviews: 1000, incremental_assumed_cost_dataset_usd: "3157",
        amount_coverage: { status: "complete", known_amount_sum_dataset_usd: "1000", missing_count: 0,
          missing_amount_treatment: "not_imputed_as_zero" }, state: "impossible_above_100_percent",
        break_even_prevention_fraction: "3.157" },
      { from_capacity: "0.02", to_capacity: "0.05", incremental_reviews: 3472,
        incremental_unnecessary_reviews: 3000, incremental_assumed_cost_dataset_usd: "0",
        amount_coverage: { status: "complete", known_amount_sum_dataset_usd: "0", missing_count: 0,
          missing_amount_treatment: "not_imputed_as_zero" }, state: "undefined_indifferent",
        break_even_prevention_fraction: null },
    ],
    limitations: { scenario_basis: "supplied_assumptions_not_observed_savings", amount_units: "dataset USD",
      amount_interpretation: "associated_amount_not_loss_or_prevented_loss",
      missing_amount_treatment: "not_imputed_or_extrapolated",
      inference_boundary: "published_aggregates_may_enable_inference_no_privacy_guarantee" },
    ...overrides,
  };
}

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((done, fail) => { resolve = done; reject = fail; });
  return { promise, resolve, reject };
}

const replayFixture: Replay = {
  replay_id: "replay-a", replay_key: "smoke-a", replay_kind: "smoke",
  declared_start_day: 102, declared_end_day: 103, expected_day_count: 2,
  expected_event_count: 200, expected_scored_row_count: 200, intake_sealed: true,
  playback_cursor: 100, replay_state: "active", context: "IEEE-CIS historical replay",
};

function caseFixture(recommendationId: string, transactionId: number): CaseItem {
  return {
    replay_id: "replay-a", recommendation_id: recommendationId, transaction_id: transactionId,
    event_ordinal: transactionId - 1000, transaction_dt: 102 * 86400, relative_day: 102,
    permitted_facts: { TransactionAmt: 10, ProductCD: "W", card1: "1000", card2: null,
      card3: null, card4: null, card5: null, card6: null, addr1: "10", addr2: null,
      P_emaildomain: "example.test", R_emaildomain: null },
    missing_fields: ["card2"], risk_score: 0.8, risk_score_interpretation: "uncalibrated risk score",
    daily_rank: 1, daily_capacity: 2, selection_reason: "daily selection",
    explanation_version: "pending-p3-t5", attached_explanation_version: null, explanation: null,
    provenance: { source_hash: "source", feature_version: "feature-v1", feature_hash: "feature",
      preprocessor_version: "prep-v1", preprocessor_hash: "prep", model_version: "model-v1",
      model_hash: "model", policy_version: "daily-top-share-v1", policy_hash: "policy" },
    context: "IEEE-CIS historical replay",
  };
}

const emptyWorkflow = (recommendationId: string): WorkflowState => ({
  replay_id: "replay-a", recommendation_id: recommendationId, decision: null, reveal: null,
});

const savedDecision: DecisionReceipt = {
  replay_id: "replay-a", recommendation_id: "case-a", decision_id: "decision-a",
  action: "investigate", reason: "review this case", decided_at: "2026-12-02T12:00:00Z",
  audit_event_id: 42, audit_recorded_at: "2026-12-02T12:00:00Z",
};

function prepareReplayQueue() {
  const first = caseFixture("case-a", 1001), second = caseFixture("case-b", 1002);
  vi.mocked(api.referenceReplay).mockResolvedValue(replayFixture);
  vi.mocked(api.listCases).mockResolvedValue({ replay_id: "replay-a", playback_cursor: 100,
    total: 2, limit: 10, offset: 0, items: [first, second] });
  vi.mocked(api.getCase).mockImplementation(async (_replay, id) => id === "case-a" ? first : second);
  vi.mocked(api.getWorkflowState).mockImplementation(async (_replay, id) => emptyWorkflow(id));
}

async function openReplayAndCase(user: ReturnType<typeof userEvent.setup>) {
  prepareReplayQueue();
  render(<App />);
  await user.type(screen.getByLabelText(/prepared replay id/i), "replay-a");
  await user.click(screen.getByRole("button", { name: /open replay/i }));
  await user.click(await screen.findByRole("button", { name: /transaction 1001/i }));
  await screen.findByRole("heading", { name: /record a reasoned decision/i });
}

const findHeadline = (sentence: string) => screen.findByText((_, element) =>
  element?.classList.contains("frozen-headline") === true && element.textContent === sentence);
async function openTab(name: "Summary" | "Scenarios" | "Evaluation details" | "Methodology") {
  await screen.findByRole("tab", { name });
  await userEvent.setup().click(screen.getByRole("tab", { name }));
}

beforeEach(() => {
  localStorage.clear();
  vi.clearAllMocks();
  vi.mocked(api.getPolicyLabEvaluation).mockResolvedValue(release());
  vi.mocked(api.simulatePolicy).mockResolvedValue(scenario());
});
afterEach(cleanup);

describe("Policy Lab", () => {
  it("keeps the selected capacity and completed scenario across accessible tab changes", async () => {
    const user = userEvent.setup();
    render(<PolicyLab />);
    await screen.findByRole("tabpanel", { name: "Summary" });
    await openTab("Evaluation details");
    await user.click(screen.getByRole("button", { name: "2%" }));
    expect(screen.getByRole("button", { name: "2%" })).toHaveAttribute("aria-pressed", "true");
    await openTab("Scenarios");
    await user.clear(screen.getByLabelText(/review cost/i));
    await user.type(screen.getByLabelText(/review cost/i), "3");
    vi.mocked(api.simulatePolicy).mockResolvedValueOnce(scenario({ assumptions: {
      review_cost: "3", false_positive_friction: "2", prevention_fraction: "0.25",
    } }));
    await user.click(screen.getByRole("button", { name: /calculate scenario/i }));
    expect(await screen.findByText(/2,657\.00/)).toBeInTheDocument();
    await openTab("Evaluation details");
    expect(screen.queryByText(/2,657\.00/)).not.toBeInTheDocument();
    await openTab("Summary");
    await openTab("Evaluation details");
    expect(screen.getByRole("button", { name: "2%" })).toHaveAttribute("aria-pressed", "true");
    const difference = screen.getByText("Precision difference").closest("div")!;
    expect(within(difference).getByText("40.00 percentage points")).toBeInTheDocument();
    await openTab("Scenarios");
    expect(screen.getByLabelText(/review cost/i)).toHaveValue(3);
    expect(screen.getByText(/2,657\.00/)).toBeInTheDocument();
  });
  it("switches only the displayed artifact cells and keeps equal review slots", async () => {
    const user = userEvent.setup();
    render(<PolicyLab />);
    expect(await screen.findByRole("heading", { name: "Policy Lab" })).toBeInTheDocument();
    await openTab("Evaluation details");
    expect(screen.getByRole("region", { name: /measured evaluation/i })).toBeInTheDocument();
    await user.click(screen.getByText("Detailed counts, uncertainty and amount coverage"));
    expect(screen.getAllByText("1,143 reviewed")).toHaveLength(2);
    for (const [label, reviewed] of [["0.5%", "562"], ["2%", "2,299"], ["5%", "5,773"]]) {
      await user.click(screen.getByRole("button", { name: label }));
      for (const ranker of [/historical amount rule/i, /frozen lightgbm 626/i]) {
        expect(within(screen.getByRole("article", { name: ranker })).getByText(`${reviewed} reviewed`)).toBeInTheDocument();
      }
    }
    expect(screen.queryByText("1,143 reviewed")).not.toBeInTheDocument();
    expect(api.getPolicyLabEvaluation).toHaveBeenCalledTimes(1);
  });

  it("labels assumptions and renders null, incomplete, impossible and undefined states honestly", async () => {
    const value = release();
    value.cells[1].precision = interval(null);
    vi.mocked(api.getPolicyLabEvaluation).mockResolvedValue(value);
    const user = userEvent.setup();
    render(<PolicyLab />);
    await openTab("Evaluation details");
    await screen.findByRole("region", { name: /measured evaluation/i });
    await user.click(screen.getByText("Detailed counts, uncertainty and amount coverage"));
    expect(screen.getAllByText(/undefined/i).length).toBeGreaterThan(0);
    await openTab("Scenarios");
    expect(screen.getByRole("tabpanel", { name: "Scenarios" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /calculate scenario/i }));
    expect((await screen.findAllByText(/incomplete amount coverage/i)).length).toBeGreaterThan(0);
    expect(screen.getByText(/impossible above 100%/i)).toBeInTheDocument();
    expect(screen.getByText(/undefined.*indifferent/i)).toBeInTheDocument();
    expect(screen.getByText(/associated transaction amounts are not observed losses or savings/i)).toBeInTheDocument();
    await user.click(screen.getByText("Exact calculation and amount coverage"));
    expect(screen.getByText(/prevention fraction × known found-positive amount/i)).toBeInTheDocument();
  });

  it("does not let a stale evaluation populate another release", async () => {
    const first = deferred<PolicyLabRelease>();
    vi.mocked(api.getPolicyLabEvaluation).mockImplementation((id) =>
      id === "release-a" ? first.promise : Promise.resolve(release("release-b")));
    const { rerender } = render(<PolicyLab releaseId="release-a" />);
    rerender(<PolicyLab releaseId="release-b" />);
    await openTab("Methodology");
    expect(await screen.findByText("release-b")).toBeInTheDocument();
    first.resolve(release("release-a"));
    await waitFor(() => expect(screen.queryByText("release-a")).not.toBeInTheDocument());
    expect(screen.getByText("release-b")).toBeInTheDocument();
  });

  it("does not let a stale simulation replace a newer assumption set", async () => {
    const first = deferred<PolicyLabScenarioResponse>();
    const second = deferred<PolicyLabScenarioResponse>();
    vi.mocked(api.simulatePolicy).mockReturnValueOnce(first.promise).mockReturnValueOnce(second.promise);
    const user = userEvent.setup();
    render(<PolicyLab />);
    await openTab("Scenarios");
    await screen.findByRole("tabpanel", { name: "Scenarios" });
    await user.click(screen.getByRole("button", { name: /calculate scenario/i }));
    await user.clear(screen.getByLabelText(/review cost/i));
    await user.type(screen.getByLabelText(/review cost/i), "3");
    await user.click(screen.getByRole("button", { name: /calculate scenario/i }));
    second.resolve(scenario({ assumptions: { review_cost: "3", false_positive_friction: "2",
      prevention_fraction: "0.25" }, estimated_scenario_value_dataset_usd: "3717" }));
    expect(await screen.findByText(/3,717\.00/)).toBeInTheDocument();
    first.resolve(scenario({ estimated_scenario_value_dataset_usd: "9999" }));
    await waitFor(() => expect(screen.queryByText(/9,999\.00/)).not.toBeInTheDocument());
  });

  it("preserves illustrative defaults, measured inspection and exact decimal request strings", async () => {
    const user = userEvent.setup();
    vi.mocked(api.simulatePolicy).mockResolvedValueOnce(scenario({ assumptions: {
      review_cost: "0.0001", false_positive_friction: "1.2345", prevention_fraction: "0.425001",
    } }));
    render(<PolicyLab />);
    await openTab("Scenarios");
    await screen.findByRole("tabpanel", { name: "Scenarios" });
    expect(screen.getByLabelText(/review cost/i)).toHaveValue(10);
    expect(screen.getByLabelText(/false-positive friction/i)).toHaveValue(2);
    expect(screen.getByLabelText(/effective prevention fraction/i)).toHaveValue(.25);
    expect(screen.getByLabelText(/scenario capacity/i)).toHaveValue("0.01");
    expect(api.simulatePolicy).not.toHaveBeenCalled();
    await openTab("Evaluation details");
    await user.click(screen.getByRole("button", { name: "2%" }));
    await openTab("Scenarios");
    expect(screen.getByLabelText(/scenario capacity/i)).toHaveValue("0.01");
    expect(screen.getByLabelText(/review cost/i)).toHaveValue(10);
    for (const [label, value] of [[/review cost/i, "0.0001"], [/false-positive friction/i, "1.2345"], [/effective prevention fraction/i, "0.425001"]] as const) {
      await user.clear(screen.getByLabelText(label)); await user.type(screen.getByLabelText(label), value);
    }
    await user.click(screen.getByRole("button", { name: /calculate scenario/i }));
    expect(api.simulatePolicy).toHaveBeenCalledWith(expect.objectContaining({ review_cost: "0.0001",
      false_positive_friction: "1.2345", prevention_fraction: "0.425001", capacity: "0.01" }), expect.any(AbortSignal));
  });

  it("submits maximum-scale boundary strings without normalization", async () => {
    const user = userEvent.setup();
    vi.mocked(api.simulatePolicy).mockResolvedValueOnce(scenario({ assumptions: {
      review_cost: "1000000.0000", false_positive_friction: "1000000.0000", prevention_fraction: "1.000000",
    } }));
    render(<PolicyLab />); await openTab("Scenarios"); await screen.findByRole("tabpanel", { name: "Scenarios" });
    for (const [label, value] of [[/review cost/i, "1000000.0000"], [/false-positive friction/i, "1000000.0000"], [/effective prevention fraction/i, "1.000000"]] as const) {
      await user.clear(screen.getByLabelText(label)); await user.type(screen.getByLabelText(label), value);
    }
    await user.click(screen.getByRole("button", { name: /calculate scenario/i }));
    expect(api.simulatePolicy).toHaveBeenCalledWith(expect.objectContaining({ review_cost: "1000000.0000",
      false_positive_friction: "1000000.0000", prevention_fraction: "1.000000" }), expect.any(AbortSignal));
  });

  it("renders exact negative scenario decimals and formula terms", async () => {
    const user = userEvent.setup();
    vi.mocked(api.simulatePolicy).mockResolvedValueOnce(scenario({
      estimated_scenario_value_dataset_usd: "-123.456789",
      formula_terms: { prevention_fraction_times_known_found_positive_amount_dataset_usd: "5000.000000",
        review_cost_times_reviews: "4000.123400", false_positive_friction_times_unnecessary_reviews: "1123.333389" },
    }));
    render(<PolicyLab />); await openTab("Scenarios"); await screen.findByRole("tabpanel", { name: "Scenarios" });
    await user.click(screen.getByRole("button", { name: /calculate scenario/i }));
    expect(await screen.findByText(/-123\.46/)).toBeInTheDocument();
    await user.click(screen.getByText("Exact calculation and amount coverage"));
    expect(screen.getByText(/Exact scenario estimate: -123\.456789 dataset USD/)).toBeInTheDocument();
    expect(screen.getByText("5000.000000 dataset USD")).toBeInTheDocument();
    expect(screen.getByText("4000.123400 dataset USD")).toBeInTheDocument();
    expect(screen.getByText("1123.333389 dataset USD")).toBeInTheDocument();
  });

  it("derives the frozen 1% headline independently of measured capacity", async () => {
    const user = userEvent.setup(); render(<PolicyLab />);
    const sentence = "477 more labelled-positive transactions · 477 fewer unnecessary reviews";
    expect(await findHeadline(sentence)).toBeInTheDocument();
    await openTab("Evaluation details");
    await user.click(screen.getByRole("button", { name: "5%" }));
    await openTab("Summary");
    expect(await findHeadline(sentence)).toBeInTheDocument();
  });

  it("handles mixed, equal and unavailable frozen 1% headline cells", async () => {
    const mixed = release();
    const rule = mixed.cells.find((cell) => cell.ranker_id === "historical_amount_rule" && cell.capacity === "0.01")!;
    const model = mixed.cells.find((cell) => cell.ranker_id === "lightgbm_selected_626" && cell.capacity === "0.01")!;
    model.tp = rule.tp - 2; model.fp = rule.fp + 3;
    vi.mocked(api.getPolicyLabEvaluation).mockResolvedValueOnce(mixed);
    const { rerender } = render(<PolicyLab />);
    expect(await findHeadline("2 fewer labelled-positive transactions · 3 more unnecessary reviews")).toBeInTheDocument();
    const equal = release("equal-release");
    const equalRule = equal.cells.find((cell) => cell.ranker_id === "historical_amount_rule" && cell.capacity === "0.01")!;
    const equalModel = equal.cells.find((cell) => cell.ranker_id === "lightgbm_selected_626" && cell.capacity === "0.01")!;
    equalModel.tp = equalRule.tp; equalModel.fp = equalRule.fp;
    vi.mocked(api.getPolicyLabEvaluation).mockResolvedValueOnce(equal);
    rerender(<PolicyLab releaseId="equal-release" />);
    expect(await findHeadline("the same number of labelled-positive transactions · the same number of unnecessary reviews")).toBeInTheDocument();
    const unavailable = release("unavailable-release"); unavailable.cells = unavailable.cells.filter((cell) => cell.capacity !== "0.01");
    vi.mocked(api.getPolicyLabEvaluation).mockResolvedValueOnce(unavailable);
    rerender(<PolicyLab releaseId="unavailable-release" />);
    expect(await screen.findByText(/frozen 1% summary unavailable/i)).toBeInTheDocument();
  });

  it("renders an accessible four-capacity chart, switches metric by keyboard and omits null points", async () => {
    const value = release();
    value.cells.find((cell) => cell.ranker_id === "historical_amount_rule" && cell.capacity === "0.02")!.precision = interval(null);
    vi.mocked(api.getPolicyLabEvaluation).mockResolvedValueOnce(value);
    const user = userEvent.setup(); render(<PolicyLab />); await openTab("Evaluation details");
    const chart = await screen.findByRole("img", { name: /precision and recall across approved capacities.*precision point values/i });
    expect(chart).toBeInTheDocument();
    expect(screen.getByText(/square, dashed: historical amount rule/i)).toBeInTheDocument();
    expect(screen.getByText(/circle, solid: frozen lightgbm 626/i)).toBeInTheDocument();
    expect(screen.getByText("Exact values at all four capacities")).toBeVisible();
    expect(screen.getByText(/undefined — not plotted/i)).toBeInTheDocument();
    for (const label of ["0.5%", "1%", "2%", "5%"]) expect(within(chart).getByText(label)).toBeInTheDocument();
    const recall = screen.getByRole("button", { name: "Recall" }); recall.focus(); await user.keyboard("{Enter}");
    expect(recall).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("img", { name: /recall point values/i })).toBeInTheDocument();
  });

  it("keeps complete provenance collapsed and keyboard accessible", async () => {
    const user = userEvent.setup(); render(<PolicyLab />); await openTab("Methodology");
    const summary = await screen.findByText(/full release provenance and limitations/i);
    const details = summary.closest("details")!;
    expect(details).not.toHaveAttribute("open");
    summary.focus(); expect(summary).toHaveFocus(); await user.click(summary);
    expect(details).toHaveAttribute("open");
    expect(within(details).getByText(/cohort, provenance and limitations/i)).toBeVisible();
    expect(within(details).getByText(/approved capacities/i)).toBeVisible();
    expect(within(details).getByText("5dab".padEnd(64, "0"))).toBeVisible();
  });
});

const breakEvenCases: Array<[PolicyLabBreakEvenState, string, string | null, "complete" | "incomplete", number]> = [
  ["calculated", "Calculated threshold", "0.5", "complete", 0],
  ["zero_cost_break_even", "Zero-cost break-even", "0", "complete", 0],
  ["already_non_worse_at_zero_percent", "Already non-worse at 0%", "0", "complete", 0],
  ["no_finite_break_even", "No finite break-even", null, "complete", 0],
  ["undefined_indifferent", "Undefined — indifferent", null, "complete", 0],
  ["impossible_above_100_percent", "Impossible above 100%", "1.5", "complete", 0],
  ["incomplete_amount_coverage", "Incomplete amount coverage", null, "incomplete", 1],
];

describe("Policy Lab break-even state contract", () => {
  it.each(breakEvenCases)("renders %s with its numeric/null and coverage convention", async (state, label, fraction, status, missing) => {
    vi.mocked(api.getPolicyLabEvaluation).mockResolvedValue(release());
    const response = scenario();
    response.marginal_break_even = [{ from_capacity: "0.005", to_capacity: "0.01", incremental_reviews: 581,
      incremental_unnecessary_reviews: 500, incremental_assumed_cost_dataset_usd: state === "undefined_indifferent" ? "0" : "100",
      amount_coverage: { status, known_amount_sum_dataset_usd: status === "incomplete" ? "3000" : "1000", missing_count: missing,
        missing_amount_treatment: "not_imputed_as_zero" }, state, break_even_prevention_fraction: fraction }];
    vi.mocked(api.simulatePolicy).mockResolvedValueOnce(response);
    const user = userEvent.setup(); render(<PolicyLab />); await openTab("Scenarios");
    await screen.findByRole("tabpanel", { name: "Scenarios" });
    await user.click(screen.getByRole("button", { name: /calculate scenario/i }));
    expect(await screen.findByText(label)).toBeInTheDocument();
    expect(screen.getByText(fraction === null ? "No numeric threshold" : `${Number(fraction) * 100}% assumed prevention`)).toBeInTheDocument();
    await user.click(screen.getByText("Exact calculation and amount coverage"));
    expect(screen.getByText(new RegExp(fraction === null ? "No numeric fraction is defined" : `Threshold fraction ${fraction}`))).toBeInTheDocument();
    expect(screen.getByText(new RegExp(`Amount coverage: ${status}; ${missing} missing`))).toBeInTheDocument();
    expect(document.body.textContent).not.toMatch(/fraud prevented|money saved|guaranteed savings/i);
  });
});

describe("Investigator ownership across workspace visibility", () => {
  it("settles a deferred replay reference after an Investigator to Policy Lab round trip", async () => {
    const pending = deferred<Replay>();
    vi.mocked(api.referenceReplay).mockReturnValueOnce(pending.promise);
    vi.mocked(api.listCases).mockResolvedValue({ replay_id: "replay-a", playback_cursor: 100,
      total: 0, limit: 10, offset: 0, items: [] });
    const user = userEvent.setup(); render(<App />);
    await user.type(screen.getByLabelText(/prepared replay id/i), "replay-a");
    await user.click(screen.getByRole("button", { name: /open replay/i }));
    await user.click(screen.getByRole("button", { name: /^policy lab$/i }));
    await user.click(screen.getByRole("button", { name: "Investigations" }));
    expect(screen.getAllByText(/loading replay/i)).toHaveLength(2);
    await act(async () => pending.resolve(replayFixture));
    expect(await screen.findByText(/100 of 200 events persisted/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /open replay/i })).not.toBeDisabled();
    expect(api.referenceReplay).toHaveBeenCalledTimes(1);
  });

  it("settles a deferred uncertain decision and preserves durable recovery without duplicate mutation", async () => {
    const user = userEvent.setup(); await openReplayAndCase(user);
    const pending = deferred<DecisionReceipt>();
    vi.mocked(api.saveDecision).mockReturnValueOnce(pending.promise);
    await user.click(screen.getByLabelText(/investigate/i));
    await user.type(screen.getByLabelText(/analyst reason/i), "review this case");
    await user.click(screen.getByRole("button", { name: /save decision/i }));
    await user.click(screen.getByRole("button", { name: /^policy lab$/i }));
    await user.click(screen.getByRole("button", { name: "Investigations" }));
    await act(async () => pending.reject(new Error("response lost")));
    expect(await screen.findByText(/decision result is unknown/i)).toBeInTheDocument();
    vi.mocked(api.getWorkflowState).mockResolvedValueOnce({ ...emptyWorkflow("case-a"), decision: savedDecision });
    await user.click(screen.getByRole("button", { name: /recover saved decision/i }));
    expect(await screen.findByRole("heading", { name: /saved analyst decision/i })).toBeInTheDocument();
    expect(api.saveDecision).toHaveBeenCalledTimes(1);
  });

  it("accepts a deferred successful decision after an Investigator to Policy Lab round trip", async () => {
    const user = userEvent.setup(); await openReplayAndCase(user);
    const pending = deferred<DecisionReceipt>();
    vi.mocked(api.saveDecision).mockReturnValueOnce(pending.promise);
    await user.click(screen.getByLabelText(/investigate/i));
    await user.type(screen.getByLabelText(/analyst reason/i), "review this case");
    await user.click(screen.getByRole("button", { name: /save decision/i }));
    expect(screen.getByRole("button", { name: /saving decision/i })).toBeDisabled();
    expect(api.saveDecision).toHaveBeenCalledTimes(1);
    await user.click(screen.getByRole("button", { name: /^policy lab$/i }));
    await user.click(screen.getByRole("button", { name: "Investigations" }));
    expect(screen.getByRole("button", { name: /saving decision/i })).toBeDisabled();
    await act(async () => pending.resolve(savedDecision));
    expect(await screen.findByRole("heading", { name: /saved analyst decision/i })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /saving decision|recover saved decision/i })).not.toBeInTheDocument();
    expect(screen.queryByText(/decision result is unknown/i)).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: /policy lab/i })).not.toBeInTheDocument();
    expect(api.saveDecision).toHaveBeenCalledTimes(1);
  });

  it("settles one deferred replay request after rapid repeated workspace switching", async () => {
    const pending = deferred<Replay>();
    vi.mocked(api.referenceReplay).mockReturnValueOnce(pending.promise);
    vi.mocked(api.listCases).mockResolvedValue({ replay_id: "replay-a", playback_cursor: 100,
      total: 0, limit: 10, offset: 0, items: [] });
    const user = userEvent.setup(); render(<App />);
    await user.type(screen.getByLabelText(/prepared replay id/i), "replay-a");
    await user.click(screen.getByRole("button", { name: /open replay/i }));
    for (let index = 0; index < 3; index += 1) {
      await user.click(screen.getByRole("button", { name: /^policy lab$/i }));
      await user.click(screen.getByRole("button", { name: "Investigations" }));
    }
    await user.click(screen.getByRole("button", { name: /^policy lab$/i }));
    expect(api.referenceReplay).toHaveBeenCalledTimes(1);
    await act(async () => pending.resolve(replayFixture));
    await user.click(screen.getByRole("button", { name: "Investigations" }));
    expect(await screen.findByText(/100 of 200 events persisted/i)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /open replay/i })).not.toBeDisabled();
    expect(screen.queryByText(/loading replay/i)).not.toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: /policy lab/i })).not.toBeInTheDocument();
    expect(api.referenceReplay).toHaveBeenCalledTimes(1);
  });

  it("does not let an older case response populate a newly selected case", async () => {
    prepareReplayQueue();
    const oldCase = deferred<CaseItem>();
    vi.mocked(api.getCase).mockImplementation((_replay, id) => id === "case-a"
      ? oldCase.promise : Promise.resolve(caseFixture("case-b", 1002)));
    const user = userEvent.setup(); render(<App />);
    await user.type(screen.getByLabelText(/prepared replay id/i), "replay-a");
    await user.click(screen.getByRole("button", { name: /open replay/i }));
    await user.click(await screen.findByRole("button", { name: /transaction 1001/i }));
    await user.click(screen.getByRole("button", { name: /transaction 1002/i }));
    expect(await screen.findByRole("heading", { name: /case 1002/i })).toBeInTheDocument();
    await act(async () => oldCase.resolve(caseFixture("case-a", 1001)));
    await waitFor(() => expect(screen.queryByRole("heading", { name: /case 1001/i })).not.toBeInTheDocument());
    expect(screen.getByRole("heading", { name: /case 1002/i })).toBeInTheDocument();
  });
});
