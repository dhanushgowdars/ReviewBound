import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import CasePanel from "./CasePanel";
import type { CaseItem } from "../types";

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
    groups: [],
    top_positive: [{ group: "card1", display_name: "card1 masked attribute",
      contribution: 0.31, actual_value: "1000", missing: false }],
    top_negative: [{ group: "proxy_prior_mean_amount",
      display_name: "masked-attribute history proxy: prior mean amount",
      contribution: -0.12, actual_value: null, missing: true }],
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
  it("renders present, missing and real-zero facts with permanent labels", () => {
    render(<CasePanel item={item} loading={false} error={null} />);
    expect(screen.getByText("IEEE-CIS historical replay")).toBeInTheDocument();
    expect(screen.getAllByText("uncalibrated risk score").length).toBeGreaterThan(0);
    expect(screen.getByText("Dataset USD 0.00")).toBeInTheDocument();
    const amount = screen.getByTestId("fact-TransactionAmt");
    expect(within(amount).getByText("0")).toBeInTheDocument();
    const missing = screen.getByTestId("fact-card2");
    expect(within(missing).getByText("Missing")).toBeInTheDocument();
    expect(screen.getByText(/relative day 102/i)).toBeInTheDocument();
    expect(screen.getByText(/top score within daily capacity/i)).toBeInTheDocument();
    expect(document.body.textContent?.toLowerCase()).not.toContain("probability");
    expect(document.body.textContent?.toLowerCase()).not.toContain("confidence");
  });

  it("renders signed associations, actual values, proxies and both versions", () => {
    render(<CasePanel item={item} loading={false} error={null} />);
    expect(screen.getByText("+0.310000")).toBeInTheDocument();
    expect(screen.getByText("−0.120000")).toBeInTheDocument();
    expect(screen.getByText(/value: 1000/i)).toBeInTheDocument();
    expect(screen.getByText(/value: missing/i)).toBeInTheDocument();
    expect(screen.getAllByText(/card1 masked attribute/i)).toHaveLength(2);
    expect(screen.getByText(/history proxy/i)).toBeInTheDocument();
    expect(screen.getByText(/attached: native-grouped-associations-v1/i)).toBeInTheDocument();
    expect(screen.getByText(/historical marker: pending-p3-t5/i)).toBeInTheDocument();
    expect(screen.getByText(/displayed top groups are a subset/i)).toBeInTheDocument();
    expect(screen.getByText(/model-v1/i)).toBeInTheDocument();
    expect(screen.getByText(/prep-v1/i)).toBeInTheDocument();
    expect(screen.getByText(/feature-v1/i)).toBeInTheDocument();
    expect(screen.getByText(/daily-top-share-v1/i)).toBeInTheDocument();
  });

  it("shows explicit unavailable, loading, empty and sanitized error states", () => {
    const { rerender } = render(
      <CasePanel item={{ ...item, explanation: null, attached_explanation_version: null }} loading={false} error={null} />
    );
    expect(screen.getByText(/model associations unavailable/i)).toBeInTheDocument();
    rerender(<CasePanel item={null} loading={true} error={null} />);
    expect(screen.getByText(/loading case/i)).toBeInTheDocument();
    rerender(<CasePanel item={null} loading={false} error={null} />);
    expect(screen.getByText(/select a released case/i)).toBeInTheDocument();
    rerender(<CasePanel item={null} loading={false} error="Case details are unavailable." />);
    expect(screen.getByText("Case details are unavailable.")).toBeInTheDocument();
  });

  it("contains no decision, reveal or missed-case controls", () => {
    render(<CasePanel item={item} loading={false} error={null} />);
    expect(screen.queryByRole("button", { name: /decision|reveal|missed/i })).not.toBeInTheDocument();
    expect(document.body.textContent?.toLowerCase()).not.toContain("historical outcome");
  });
});
