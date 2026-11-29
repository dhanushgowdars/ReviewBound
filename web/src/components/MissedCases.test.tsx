import "@testing-library/jest-dom/vitest";
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import * as api from "../api";
import MissedCases from "./MissedCases";
import type { MissedCasePage, Replay } from "../types";

vi.mock("../api", () => ({
  ApiError: class ApiError extends Error { constructor(public status: number) { super(); } },
  referenceReplay: vi.fn(), listCases: vi.fn(), getCase: vi.fn(), advanceReplay: vi.fn(),
  getWorkflowState: vi.fn(), getRevealedOutcome: vi.fn(), saveDecision: vi.fn(),
  revealOutcome: vi.fn(), completeReplay: vi.fn(), listMissedCases: vi.fn(),
}));

afterEach(cleanup);
beforeEach(() => { localStorage.clear(); vi.resetAllMocks(); });

const page: MissedCasePage = {
  replay_id: "replay-a", total: 1, limit: 100, offset: 0,
  context: "IEEE-CIS historical replay",
  release_context: "completed-period historical outcomes",
  declared_start_day: 102, declared_end_day: 103,
  completed_at: "2026-11-29T12:00:00Z",
  reconciliation: {
    eligible_scored_rows: 6, selected_rows: 2, missed_positive_rows: 1,
    decided_selected_rows: 1, undecided_selected_rows: 1,
  },
  items: [{
    replay_id: "replay-a", transaction_id: 1003, event_ordinal: 3,
    transaction_dt: 8_812_803, relative_day: 102,
    permitted_facts: {
      TransactionAmt: 12, ProductCD: "W", card1: "1000", card2: null,
      card3: null, card4: null, card5: null, card6: null, addr1: "10",
      addr2: null, P_emaildomain: "example.test", R_emaildomain: null,
    },
    missing_fields: ["card2"], risk_score: .71,
    risk_score_interpretation: "uncalibrated risk score", historical_outcome: 1,
    provenance: {
      source_hash: "source", feature_version: "feature-v1", feature_hash: "feature",
      preprocessor_version: "prep-v1", preprocessor_hash: "prep",
      model_version: "model-v1", model_hash: "model",
      policy_version: "daily-top-share-v1", policy_hash: "policy",
    },
  }],
};

describe("completed-period missed cases", () => {
  it("is clearly separated and shows only released values and provenance", () => {
    render(<MissedCases page={page} loading={false} error={null} onRetry={vi.fn()} onPage={vi.fn()} />);
    expect(screen.getByRole("heading", { name: /completed-period historical outcomes/i })).toBeInTheDocument();
    expect(screen.getByText("IEEE-CIS historical replay")).toBeInTheDocument();
    expect(screen.getByText("uncalibrated risk score")).toBeInTheDocument();
    expect(screen.getByText(/transaction 1003/i)).toBeInTheDocument();
    expect(screen.getByText(/dataset label 1/i)).toBeInTheDocument();
    expect(screen.getByText(/model-v1/i)).toBeInTheDocument();
    expect(screen.getByText(/1 selected case remains undecided/i)).toBeInTheDocument();
    expect(screen.queryByText(/historical positives selected/i)).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /decision|reopen|payment/i })).not.toBeInTheDocument();
  });

  it("handles loading, empty, sanitized error and retry states", () => {
    const retry = vi.fn();
    const { rerender } = render(<MissedCases page={null} loading error={null} onRetry={retry} onPage={vi.fn()} />);
    expect(screen.getByText(/loading completed-period outcomes/i)).toBeInTheDocument();
    rerender(<MissedCases page={{ ...page, total: 0, items: [], reconciliation: {
      ...page.reconciliation, missed_positive_rows: 0,
    } }} loading={false} error={null} onRetry={retry} onPage={vi.fn()} />);
    expect(screen.getByText(/no unselected historical positives/i)).toBeInTheDocument();
    rerender(<MissedCases page={null} loading={false} error="Completed-period outcomes are unavailable." onRetry={retry} onPage={vi.fn()} />);
    expect(screen.getByRole("alert")).toHaveTextContent("Completed-period outcomes are unavailable.");
    expect(screen.queryByText(/postgres|secret/i)).not.toBeInTheDocument();
    screen.getByRole("button", { name: /retry/i }).click();
    expect(retry).toHaveBeenCalledTimes(1);
  });

  it("is absent during active review", async () => {
    const active: Replay = {
      replay_id: "active-a", replay_key: "active", replay_kind: "smoke",
      declared_start_day: 102, declared_end_day: 103, expected_day_count: 2,
      expected_event_count: 6, expected_scored_row_count: 6, intake_sealed: true,
      playback_cursor: 0, replay_state: "active", context: "IEEE-CIS historical replay",
    };
    vi.mocked(api.referenceReplay).mockResolvedValue(active);
    vi.mocked(api.listCases).mockResolvedValue({ replay_id: active.replay_id,
      playback_cursor: 0, total: 0, limit: 10, offset: 0, items: [] });
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByLabelText(/prepared replay id/i), active.replay_id);
    await user.click(screen.getByRole("button", { name: /open replay/i }));
    await screen.findByText(/no released cases/i);
    expect(screen.queryByRole("heading", { name: /completed-period historical outcomes/i })).not.toBeInTheDocument();
    expect(api.listMissedCases).not.toHaveBeenCalled();
  });

  it("discards a delayed completed-period response after another replay opens", async () => {
    let resolveOld!: (value: MissedCasePage) => void;
    const oldResult = new Promise<MissedCasePage>((resolve) => { resolveOld = resolve; });
    const completed = (id: string): Replay => ({
      replay_id: id, replay_key: id, replay_kind: "smoke", declared_start_day: 102,
      declared_end_day: 103, expected_day_count: 2, expected_event_count: 6,
      expected_scored_row_count: 6, intake_sealed: true, playback_cursor: 6,
      replay_state: "completed", context: "IEEE-CIS historical replay",
    });
    vi.mocked(api.referenceReplay)
      .mockResolvedValueOnce(completed("replay-a"))
      .mockResolvedValueOnce(completed("replay-b"));
    vi.mocked(api.listMissedCases)
      .mockReturnValueOnce(oldResult)
      .mockResolvedValueOnce({ ...page, replay_id: "replay-b", items: [
        { ...page.items[0], replay_id: "replay-b", transaction_id: 2003 },
      ] });
    const user = userEvent.setup();
    render(<App />);
    const input = screen.getByLabelText(/prepared replay id/i);
    await user.type(input, "replay-a");
    await user.click(screen.getByRole("button", { name: /open replay/i }));
    await screen.findByText(/loading completed-period outcomes/i);
    await user.clear(input); await user.type(input, "replay-b");
    await user.click(screen.getByRole("button", { name: /open replay/i }));
    await screen.findByText(/transaction 2003/i);
    await act(async () => resolveOld(page));
    await waitFor(() => expect(screen.queryByText(/transaction 1003/i)).not.toBeInTheDocument());
    expect(screen.getByText(/transaction 2003/i)).toBeInTheDocument();
  });

  it("recovers a committed completion after its mutation response is lost", async () => {
    const active: Replay = {
      replay_id: "replay-a", replay_key: "replay-a", replay_kind: "smoke",
      declared_start_day: 102, declared_end_day: 103, expected_day_count: 2,
      expected_event_count: 6, expected_scored_row_count: 6, intake_sealed: true,
      playback_cursor: 6, replay_state: "active", context: "IEEE-CIS historical replay",
    };
    const completed: Replay = { ...active, replay_state: "completed" };
    vi.mocked(api.referenceReplay)
      .mockResolvedValueOnce(active)
      .mockResolvedValueOnce(completed);
    vi.mocked(api.listCases).mockResolvedValue({
      replay_id: active.replay_id, playback_cursor: 6, total: 0,
      limit: 10, offset: 0, items: [],
    });
    vi.mocked(api.completeReplay).mockRejectedValueOnce(new Error("response lost"));
    vi.mocked(api.listMissedCases).mockResolvedValue(page);
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByLabelText(/prepared replay id/i), active.replay_id);
    await user.click(screen.getByRole("button", { name: /open replay/i }));
    await screen.findByRole("heading", { name: /end active review/i });
    await user.click(screen.getByLabelText(/confirm active review is ending/i));
    await user.click(screen.getByRole("button", { name: /complete declared period/i }));
    await screen.findByRole("heading", { name: /completed-period historical outcomes/i });
    expect(api.completeReplay).toHaveBeenCalledTimes(1);
    expect(api.referenceReplay).toHaveBeenCalledTimes(2);
    expect(screen.queryByText(/response lost/i)).not.toBeInTheDocument();
  });

  it("does not let a delayed completion response replace a newly opened replay", async () => {
    let resolveCompletion!: (value: Replay) => void;
    const delayed = new Promise<Replay>((resolve) => { resolveCompletion = resolve; });
    const active = (id: string, cursor: number): Replay => ({
      replay_id: id, replay_key: id, replay_kind: "smoke", declared_start_day: 102,
      declared_end_day: 103, expected_day_count: 2, expected_event_count: 6,
      expected_scored_row_count: 6, intake_sealed: true, playback_cursor: cursor,
      replay_state: "active", context: "IEEE-CIS historical replay",
    });
    vi.mocked(api.referenceReplay)
      .mockResolvedValueOnce(active("replay-a", 6))
      .mockResolvedValueOnce(active("replay-b", 0));
    vi.mocked(api.listCases).mockImplementation(async (replayId) => ({
      replay_id: replayId, playback_cursor: replayId === "replay-a" ? 6 : 0,
      total: 0, limit: 10, offset: 0, items: [],
    }));
    vi.mocked(api.completeReplay).mockReturnValueOnce(delayed as ReturnType<typeof api.completeReplay>);
    const user = userEvent.setup();
    render(<App />);
    const input = screen.getByLabelText(/prepared replay id/i);
    await user.type(input, "replay-a");
    await user.click(screen.getByRole("button", { name: /open replay/i }));
    await screen.findByRole("heading", { name: /end active review/i });
    await user.click(screen.getByLabelText(/confirm active review is ending/i));
    await user.click(screen.getByRole("button", { name: /complete declared period/i }));
    await user.clear(input); await user.type(input, "replay-b");
    await user.click(screen.getByRole("button", { name: /open replay/i }));
    await screen.findByText(/0 of 6 events persisted/i);
    await act(async () => resolveCompletion({
      ...active("replay-a", 6), replay_state: "completed",
    }));
    expect(screen.getByText(/0 of 6 events persisted/i)).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: /completed-period historical outcomes/i })).not.toBeInTheDocument();
  });
});
