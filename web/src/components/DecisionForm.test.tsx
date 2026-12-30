import "@testing-library/jest-dom/vitest";
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { findDecisionForm, findOpenPayment, findQueueButton, findReceipt, queryReceipt, queueButton } from "../test/workspace";
import App from "../App";
import * as api from "../api";
import DecisionForm from "./DecisionForm";
import OutcomePanel from "./OutcomePanel";
import type {
  CaseItem, DecisionReceipt, Replay, RevealReceipt, WorkflowState,
} from "../types";

vi.mock("../api", () => ({
  ApiError: class ApiError extends Error { constructor(public status: number) { super(); } },
  referenceReplay: vi.fn(), listCases: vi.fn(), getCase: vi.fn(),
  advanceReplay: vi.fn(), getWorkflowState: vi.fn(), getRevealedOutcome: vi.fn(),
  saveDecision: vi.fn(), revealOutcome: vi.fn(),
}));

const decision: DecisionReceipt = {
  replay_id: "replay-a", recommendation_id: "case-a", decision_id: "decision-a",
  action: "investigate", reason: "review this case",
  decided_at: "2026-11-29T12:00:00Z", audit_event_id: 41,
  audit_recorded_at: "2026-11-29T12:00:01Z",
};

const reveal: RevealReceipt = {
  replay_id: "replay-a", recommendation_id: "case-a", reveal_id: "reveal-a",
  decision_id: "decision-a", revealed_at: "2026-11-29T12:01:00Z",
  audit_event_id: 42, audit_recorded_at: "2026-11-29T12:01:01Z",
};

beforeEach(() => { localStorage.clear(); vi.clearAllMocks(); });
afterEach(cleanup);

describe("decision and reveal controls", () => {
  it("requires an action and trimmed nonblank reason", async () => {
    const submit = vi.fn();
    const user = userEvent.setup();
    render(<DecisionForm decision={null} busy={false} unresolved={null}
      error={null} onSubmit={submit} onRecover={vi.fn()} onRetry={vi.fn()} />);
    await user.type(screen.getByLabelText("Reason"), "   ");
    await user.click(screen.getByRole("button", { name: "Record decision" }));
    expect(submit).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent(/choose an action and write a reason first/i);

    await user.click(screen.getByLabelText(/investigate/i));
    await user.clear(screen.getByLabelText("Reason"));
    await user.type(screen.getByLabelText("Reason"), "  review this case  ");
    await user.click(screen.getByRole("button", { name: "Record decision" }));
    expect(submit).toHaveBeenCalledWith({
      action: "investigate", reason: "review this case",
    });
  });

  it("locks unresolved identity and renders the normalized saved receipt", async () => {
    const recover = vi.fn();
    const user = userEvent.setup();
    const { rerender } = render(
      <DecisionForm decision={null} busy={false} unresolved="unknown"
        error="Decision result is unknown." onSubmit={vi.fn()}
        onRecover={recover} onRetry={vi.fn()} />
    );
    expect(screen.getByLabelText("Reason")).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Check what is saved" }));
    expect(recover).toHaveBeenCalledTimes(1);
    rerender(<DecisionForm decision={decision} busy={false} unresolved={null}
      error={null} onSubmit={vi.fn()} onRecover={vi.fn()} onRetry={vi.fn()} />);
    expect(queryReceipt()).toBeInTheDocument();
    expect(screen.getByText("review this case")).toBeInTheDocument();
    expect(screen.getByText(/^41$/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Record decision" })).not.toBeInTheDocument();
  });

  it("keeps analyst judgment separate and enables reveal only after persistence", async () => {
    const revealOutcome = vi.fn();
    const user = userEvent.setup();
    const { rerender } = render(
      <OutcomePanel decision={null} reveal={null} outcome={null}
        busy={false} unresolved={null} error={null} onReveal={revealOutcome}
        onRecover={vi.fn()} onRetry={vi.fn()} />
    );
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
    expect(screen.getByText("Outcome sealed")).toBeInTheDocument();
    rerender(<OutcomePanel decision={decision} reveal={null} outcome={null}
      busy={false} unresolved={null} error={null} onReveal={revealOutcome}
      onRecover={vi.fn()} onRetry={vi.fn()} />);
    await user.click(screen.getByRole("button", { name: "Reveal the outcome" }));
    expect(revealOutcome).toHaveBeenCalledTimes(1);

    rerender(<OutcomePanel decision={decision} reveal={reveal} outcome={1}
      busy={false} unresolved={null} error={null} onReveal={vi.fn()}
      onRecover={vi.fn()} onRetry={vi.fn()} />);
    expect(screen.getByText("Recorded in the dataset as").parentElement!).toHaveTextContent("Fraud");
    expect(screen.getByText("Recorded in the dataset as")).toBeInTheDocument();
    expect(screen.getByText(/not a grade|does not grade/i)).toBeInTheDocument();
    expect(screen.getByText(/audit record 42/i)).toBeInTheDocument();
  });
});

const replay: Replay = {
  replay_id: "replay-a", replay_key: "smoke-a", replay_kind: "smoke",
  declared_start_day: 102, declared_end_day: 103, expected_day_count: 2,
  expected_event_count: 200, expected_scored_row_count: 200, intake_sealed: true,
  playback_cursor: 100, replay_state: "active", context: "IEEE-CIS historical replay",
};

function caseItem(id: string, transactionId: number): CaseItem {
  return {
    replay_id: "replay-a", recommendation_id: id, transaction_id: transactionId,
    event_ordinal: transactionId - 1000, transaction_dt: 102 * 86400,
    relative_day: 102, permitted_facts: {
      TransactionAmt: 10, ProductCD: "W", card1: "1000", card2: null,
      card3: null, card4: null, card5: null, card6: null, addr1: "10",
      addr2: null, P_emaildomain: "example.test", R_emaildomain: null,
    }, missing_fields: ["card2"], risk_score: 0.8,
    risk_score_interpretation: "uncalibrated risk score", daily_rank: 1,
    daily_capacity: 2, selection_reason: "daily selection",
    explanation_version: "pending-p3-t5", attached_explanation_version: null,
    explanation: null, provenance: {
      source_hash: "source", feature_version: "feature-v1", feature_hash: "feature",
      preprocessor_version: "prep-v1", preprocessor_hash: "prep",
      model_version: "model-v1", model_hash: "model",
      policy_version: "daily-top-share-v1", policy_hash: "policy",
    }, context: "IEEE-CIS historical replay",
  };
}

const emptyState = (recommendationId: string): WorkflowState => ({
  replay_id: "replay-a", recommendation_id: recommendationId,
  decision: null, reveal: null,
});

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((yes, no) => { resolve = yes; reject = no; });
  return { promise, resolve, reject };
}

async function openCase() {
  const first = caseItem("case-a", 1001), second = caseItem("case-b", 1002);
  vi.mocked(api.referenceReplay).mockResolvedValue(replay);
  vi.mocked(api.listCases).mockResolvedValue({
    replay_id: "replay-a", playback_cursor: 100, total: 2, limit: 10,
    offset: 0, items: [first, second],
  });
  vi.mocked(api.getCase).mockImplementation(async (_replay, id) => id === "case-a" ? first : second);
  vi.mocked(api.getWorkflowState).mockImplementation(async (_replay, id) => emptyState(id));
  const user = userEvent.setup();
  render(<App />);
  await user.type(screen.getByLabelText(/prepared replay id/i), "replay-a");
  await user.click(screen.getByRole("button", { name: /open prepared run|change run/i }));
  await user.click(await findQueueButton(1001));
  await findDecisionForm();
  return user;
}

async function fillDecision(user: ReturnType<typeof userEvent.setup>) {
  await user.click(screen.getByLabelText(/investigate/i));
  await user.type(screen.getByLabelText("Reason"), "review this case");
}

describe("durable workflow ownership", () => {
  it("recovers a committed decision after response loss without a second mutation", async () => {
    const user = await openCase();
    vi.mocked(api.saveDecision).mockRejectedValueOnce(new Error("lost response"));
    await fillDecision(user);
    await user.click(screen.getByRole("button", { name: "Record decision" }));
    expect(await screen.findByText(/not sure it was recorded/i)).toBeInTheDocument();
    vi.mocked(api.getWorkflowState).mockResolvedValueOnce({
      ...emptyState("case-a"), decision,
    });
    await user.click(screen.getByRole("button", { name: "Check what is saved" }));
    await findReceipt();
    expect(api.saveDecision).toHaveBeenCalledTimes(1);
  });

  it("retries an absent decision with identical bytes and idempotency key", async () => {
    const user = await openCase();
    vi.mocked(api.saveDecision)
      .mockRejectedValueOnce(new Error("lost before commit"))
      .mockResolvedValueOnce(decision);
    await fillDecision(user);
    await user.click(screen.getByRole("button", { name: "Record decision" }));
    await screen.findByText(/not sure it was recorded/i);
    vi.mocked(api.getWorkflowState).mockResolvedValueOnce(emptyState("case-a"));
    await user.click(screen.getByRole("button", { name: "Check what is saved" }));
    await user.click(await screen.findByRole("button", { name: "Send the same decision again" }));
    await findReceipt();
    const first = vi.mocked(api.saveDecision).mock.calls[0];
    const second = vi.mocked(api.saveDecision).mock.calls[1];
    expect(second[1]).toBe(first[1]);
    expect(second[2]).toBe(first[2]);
  });

  it("blocks duplicate clicks and ignores a delayed decision after case selection changes", async () => {
    const user = await openCase();
    const pending = deferred<DecisionReceipt>();
    vi.mocked(api.saveDecision).mockReturnValueOnce(pending.promise);
    await fillDecision(user);
    await user.dblClick(screen.getByRole("button", { name: "Record decision" }));
    expect(api.saveDecision).toHaveBeenCalledTimes(1);
    await user.click(queueButton(1002));
    await findOpenPayment(1002);
    await act(async () => pending.resolve(decision));
    await waitFor(() => expect(queryReceipt()).not.toBeInTheDocument());
    await findDecisionForm();
  });
});
