import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import CasePanel from "./CasePanel";
import fixtures from "../test/demoFixtures.json";
import type { CaseItem, Investigation } from "../types";

const item: CaseItem = {
  replay_id: "replay-a", recommendation_id: "case-a", transaction_id: 1001,
  event_ordinal: 29, transaction_dt: 8_812_801, relative_day: 102,
  permitted_facts: {
    TransactionAmt: 0, ProductCD: "W", card1: "1000", card2: null,
    card3: null, card4: null, card5: null, card6: null, addr1: "10",
    addr2: null, P_emaildomain: "example.test", R_emaildomain: null,
  },
  missing_fields: ["card2", "card3"], risk_score: 0.73,
  risk_score_interpretation: "uncalibrated risk score", daily_rank: 1,
  daily_capacity: 2, selection_reason: "Top score within daily capacity",
  explanation_version: "pending-p3-t5",
  attached_explanation_version: "native-grouped-associations-v1",
  explanation: {
    explanation_version: "native-grouped-associations-v1", base_value: -0.4,
    raw_margin: 0.2, reconciliation_error: 1e-14, content_digest: "digest",
    interpretation: "All grouped values plus the base value reconcile to the raw model margin; displayed top groups are a subset.",
    groups: [
      { group: "card1", display_name: "card1 masked attribute", contribution: 0.31, actual_value: "1000", missing: false },
      { group: "proxy_prior_mean_amount", display_name: "masked-attribute history proxy: prior mean amount", contribution: -0.12, actual_value: null, missing: true },
    ],
    top_positive: [], top_negative: [],
  },
  provenance: {
    source_hash: "source", feature_version: "feature-v1", feature_hash: "feature-hash",
    preprocessor_version: "prep-v1", preprocessor_hash: "prep-hash",
    model_version: "model-v1", model_hash: "model-hash",
    policy_version: "daily-top-share-v1", policy_hash: "policy-hash",
  },
  context: "IEEE-CIS historical replay",
};

afterEach(cleanup);

describe("case panel", () => {
  it("shows present, missing and real-zero facts, and keeps a zero apart from a missing value", () => {
    render(<CasePanel item={item} loading={false} error={null} investigationFailed />);
    expect(screen.getByRole("heading", { level: 1, name: "$0.00" })).toBeInTheDocument();
    const fact = (name: string) => document.querySelector<HTMLElement>(`#facts [data-field="${name}"]`)!;
    expect(fact("TransactionAmt")).toHaveTextContent("$0.00");
    expect(fact("TransactionAmt").dataset.s).toBe("present");
    expect(within(fact("card2")).getByText("Missing")).toBeInTheDocument();
    expect(fact("card2").dataset.s).toBe("missing");
    expect(screen.getByText(/on day 102, masked card group 1000/i)).toBeInTheDocument();
    expect(screen.getByText(/top score within daily capacity/i)).toBeInTheDocument();
    expect(document.body.textContent?.toLowerCase()).not.toContain("confidence");
    expect(document.body.textContent).not.toContain("%");
  });

  it("calls the score a ranking score and says that it is not a probability", () => {
    render(<CasePanel item={item} loading={false} error={null} investigationFailed />);
    expect(screen.getByText("Ranking score")).toBeInTheDocument();
    expect(screen.getByText("0.730")).toBeInTheDocument();
    const said = document.body.textContent!.toLowerCase().match(/[^.]*probability[^.]*/g) ?? [];
    expect(said.length).toBeGreaterThan(0);
    said.forEach((sentence) => expect(sentence).toMatch(/not a probability/));
  });

  it("shows signed parts with their saved values, and every version in the technical evidence", () => {
    render(<CasePanel item={item} loading={false} error={null} investigationFailed />);
    const raised = screen.getByRole("region", { name: /^raised the score/i }), lowered = screen.getByRole("region", { name: /^lowered the score/i });
    expect(within(raised).getAllByText("+0.31").length).toBeGreaterThan(0);
    expect(within(raised).getByText("1000")).toBeInTheDocument();
    expect(within(lowered).getAllByText("−0.12").length).toBeGreaterThan(0);
    expect(within(lowered).getByText(/missing/i)).toBeInTheDocument();
    const evidence = screen.getByText("Technical evidence").closest("details")!;
    for (const version of ["model-v1", "prep-v1", "feature-v1", "daily-top-share-v1", "native-grouped-associations-v1", "pending-p3-t5"]) {
      expect(within(evidence).getByText(version)).toBeInTheDocument();
    }
    expect(within(evidence).getByText(/displayed top groups are a subset/i)).toBeInTheDocument();
  });

  it("says that a run has no saved explanation, and shows no parts in its place", () => {
    render(<CasePanel item={{ ...item, explanation: null, attached_explanation_version: null }} loading={false} error={null} investigationFailed />);
    expect(screen.getAllByText("No saved explanation for this run").length).toBeGreaterThan(0);
    expect(screen.queryByRole("region", { name: /raised the score/i })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /flow|bar chart/i })).not.toBeInTheDocument();
    expect(screen.getByText("0.730")).toBeInTheDocument();
  });

  it("shows loading, empty and error states, and offers to try again", async () => {
    const retry = vi.fn();
    const { rerender } = render(<CasePanel item={null} loading={true} error={null} />);
    expect(screen.getByText(/opening the payment/i)).toBeInTheDocument();
    rerender(<CasePanel item={null} loading={false} error={null} />);
    expect(screen.getByText(/choose a payment to review/i)).toBeInTheDocument();
    rerender(<CasePanel item={null} loading={false} error="Nothing was changed." onRetry={retry} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Nothing was changed.");
    await userEvent.setup().click(screen.getByRole("button", { name: "Try again" }));
    expect(retry).toHaveBeenCalledTimes(1);
  });

  it("warns about a failed record check, names it, and never hides it in a closed list", () => {
    const investigation = structuredClone(fixtures.investigation) as unknown as Investigation;
    const failed = investigation.checks.find((check) => check.check === "facts_match_explanation") ?? investigation.checks[0];
    failed.passed = false; failed.detail = "The card differs."; investigation.consistent = false;
    render(<CasePanel item={item} loading={false} error={null} investigation={investigation} />);
    expect(screen.getByRole("alert")).toHaveTextContent(/parts of this record disagree/i);
    expect(screen.getByText(/6 of 7 record checks passed/i)).toBeInTheDocument();
    expect(screen.getByText("The card differs.").closest("details")).toHaveAttribute("open");
    expect(document.body.textContent?.toLowerCase()).not.toContain("tamper");
  });

  it("keeps the score, the facts and the case history when the checks did not load", () => {
    render(<CasePanel item={item} loading={false} error={null} investigationFailed />);
    expect(screen.getByText(/did not load. the score, the facts and your decision still work/i)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Score analysis" })).toBeInTheDocument();
    expect(document.querySelector('#facts [data-field="card1"]')).toHaveTextContent("1000");
    expect(screen.getByText(/this record is not confirmed here/i)).toBeInTheDocument();
  });

  it("contains no decision, reveal or missed-case controls", () => {
    render(<CasePanel item={item} loading={false} error={null} />);
    expect(screen.queryByRole("button", { name: /decision|reveal|missed/i })).not.toBeInTheDocument();
    expect(document.body.textContent?.toLowerCase()).not.toContain("historical outcome");
  });
});
