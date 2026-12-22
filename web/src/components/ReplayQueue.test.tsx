import "@testing-library/jest-dom/vitest";
import { act, cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import * as api from "../api";
import type { CaseItem, CasePage, Replay } from "../types";

vi.mock("../api", async () => {
  class ApiError extends Error {
    constructor(public status: number) { super(`Request failed (${status}).`); }
  }
  return {
    ApiError,
    referenceReplay: vi.fn(),
    listCases: vi.fn(),
    getCase: vi.fn(),
    advanceReplay: vi.fn(),
  };
});

const replay: Replay = {
  replay_id: "replay-a", replay_key: "smoke-a", replay_kind: "smoke",
  declared_start_day: 102, declared_end_day: 103, expected_day_count: 2,
  expected_event_count: 200, expected_scored_row_count: 200,
  intake_sealed: true, playback_cursor: 100, replay_state: "active",
  context: "IEEE-CIS historical replay",
};

const replayB: Replay = {
  ...replay, replay_id: "replay-b", replay_key: "smoke-b",
  playback_cursor: 50,
};

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (reason?: unknown) => void;
  const promise = new Promise<T>((promiseResolve, promiseReject) => {
    resolve = promiseResolve;
    reject = promiseReject;
  });
  return { promise, resolve, reject };
}

const facts = {
  TransactionAmt: 0, ProductCD: "W", card1: "1000", card2: null,
  card3: null, card4: null, card5: null, card6: null, addr1: "10",
  addr2: null, P_emaildomain: "example.test", R_emaildomain: null,
};

const provenance = {
  source_hash: "source", feature_version: "feature-v1", feature_hash: "feature-hash",
  preprocessor_version: "prep-v1", preprocessor_hash: "prep-hash",
  model_version: "model-v1", model_hash: "model-hash",
  policy_version: "daily-top-share-v1", policy_hash: "policy-hash",
};

function caseItem(id: string, transactionId = 1001, replayId = "replay-a"): CaseItem {
  return {
    replay_id: replayId, recommendation_id: id, transaction_id: transactionId,
    event_ordinal: 29, transaction_dt: 8_812_801, relative_day: 102,
    permitted_facts: facts, missing_fields: ["card2"], risk_score: 0.73,
    risk_score_interpretation: "uncalibrated risk score", daily_rank: 1,
    daily_capacity: 2, selection_reason: "Top daily risk score",
    explanation_version: "pending-p3-t5",
    attached_explanation_version: "native-grouped-associations-v1",
    explanation: null, provenance, context: "IEEE-CIS historical replay",
  };
}

function page(
  items = [caseItem("case-a"), caseItem("case-b", 1002)],
  replayId = "replay-a", playbackCursor = 100,
): CasePage {
  return { replay_id: replayId, playback_cursor: playbackCursor, total: items.length,
    limit: 10, offset: 0, items };
}

async function loadWorkspace(items = page().items, total = items.length) {
  vi.mocked(api.referenceReplay).mockResolvedValue({ ...replay });
  vi.mocked(api.listCases).mockResolvedValue({ ...page(items), total });
  vi.mocked(api.getCase).mockImplementation(async (_replay, id) =>
    items.find((item) => item.recommendation_id === id) ?? caseItem(id));
  const user = userEvent.setup();
  render(<App />);
  await user.type(screen.getByLabelText(/prepared replay id/i), "replay-a");
  await user.click(screen.getByRole("button", { name: /open replay/i }));
  await screen.findByRole("button", { name: /transaction 1001/i });
  return user;
}

beforeEach(() => {
  localStorage.clear();
  vi.clearAllMocks();
});
afterEach(cleanup);

describe("investigator queue", () => {
  it("opens the next persisted undecided released case without advancing playback", async () => {
    const reviewed = { ...caseItem("case-a"), decision_saved: true, outcome_revealed: true };
    const pending = { ...caseItem("case-b", 1002), decision_saved: false, outcome_revealed: false };
    const user = await loadWorkspace([reviewed, pending]);
    expect(screen.getByText("Outcome revealed")).toBeInTheDocument();
    expect(screen.getByText("Awaiting decision")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /review next released case/i }));
    await waitFor(() => expect(api.getCase).toHaveBeenCalledWith("replay-a", "case-b", expect.any(AbortSignal)));
    expect(api.advanceReplay).not.toHaveBeenCalled();
  });
  it("keeps permanent labels, durable replay context and keyboard selection", async () => {
    const user = await loadWorkspace();
    expect(screen.getAllByText("IEEE-CIS historical replay").length).toBeGreaterThan(0);
    expect(screen.getAllByText("uncalibrated risk score").length).toBeGreaterThan(0);
    expect(screen.getByText(/smoke · days 102–103/i)).toBeInTheDocument();
    expect(screen.getByText(/100 of 200 events persisted/i)).toBeInTheDocument();
    const first = screen.getByRole("button", { name: /transaction 1001/i });
    const second = screen.getByRole("button", { name: /transaction 1002/i });
    first.focus();
    await user.keyboard("{ArrowDown}");
    expect(second).toHaveFocus();
    await user.keyboard("{Enter}");
    await waitFor(() => expect(api.getCase).toHaveBeenCalledWith(
      "replay-a", "case-b", expect.any(AbortSignal)));
    expect(api.advanceReplay).not.toHaveBeenCalled();
  });

  it("uses displayed cursor, blocks duplicate advances and waits for acknowledgement", async () => {
    const user = await loadWorkspace();
    let acknowledge!: (value: Replay) => void;
    vi.mocked(api.advanceReplay).mockReturnValue(new Promise((resolve) => {
      acknowledge = resolve;
    }));
    const advance = screen.getByRole("button", { name: /advance one event/i });
    await user.dblClick(advance);
    expect(api.advanceReplay).toHaveBeenCalledTimes(1);
    expect(api.advanceReplay).toHaveBeenCalledWith("replay-a", 100, 101);
    expect(screen.getByText(/100 of 200 events persisted/i)).toBeInTheDocument();
    acknowledge({ ...replay, playback_cursor: 101 });
    await screen.findByText(/101 of 200 events persisted/i);
  });

  it("recovers authoritative state after a lost response without advancing twice", async () => {
    const user = await loadWorkspace();
    vi.mocked(api.advanceReplay).mockRejectedValueOnce(new Error("private body"));
    await user.click(screen.getByRole("button", { name: /advance one event/i }));
    expect(await screen.findByText(/advance result is unknown/i)).toBeInTheDocument();
    expect(screen.queryByText(/private body/i)).not.toBeInTheDocument();
    expect(screen.getByText(/100 of 200 events persisted/i)).toBeInTheDocument();
    vi.mocked(api.referenceReplay).mockResolvedValueOnce({ ...replay, playback_cursor: 101 });
    await user.click(screen.getByRole("button", { name: /retry advancement/i }));
    expect(api.advanceReplay).toHaveBeenCalledTimes(1);
    expect(api.advanceReplay).toHaveBeenLastCalledWith("replay-a", 100, 101);
    await screen.findByText(/101 of 200 events persisted/i);
    expect(api.referenceReplay).toHaveBeenLastCalledWith("replay-a", expect.any(AbortSignal));
  });

  it("recovers durable state after a 409 conflict", async () => {
    const user = await loadWorkspace();
    vi.mocked(api.advanceReplay).mockRejectedValueOnce(new api.ApiError(409));
    vi.mocked(api.referenceReplay).mockResolvedValueOnce({ ...replay, playback_cursor: 101 });
    await user.click(screen.getByRole("button", { name: /advance one event/i }));
    await screen.findByText(/101 of 200 events persisted/i);
    expect(api.advanceReplay).toHaveBeenCalledTimes(1);
    expect(api.referenceReplay).toHaveBeenLastCalledWith("replay-a", expect.any(AbortSignal));
  });

  it("renders loading, empty, sanitized errors and server-owned pagination", async () => {
    let resolveReplay!: (value: Replay) => void;
    vi.mocked(api.referenceReplay).mockReturnValue(new Promise((resolve) => {
      resolveReplay = resolve;
    }));
    const user = userEvent.setup();
    render(<App />);
    await user.type(screen.getByLabelText(/prepared replay id/i), "replay-a");
    await user.click(screen.getByRole("button", { name: /open replay/i }));
    expect(screen.getAllByText(/loading replay/i)).toHaveLength(2);
    vi.mocked(api.listCases).mockResolvedValue({ ...page([]), total: 0 });
    resolveReplay(replay);
    expect(await screen.findByText(/no released cases/i)).toBeInTheDocument();
    expect(api.advanceReplay).not.toHaveBeenCalled();

    vi.mocked(api.listCases).mockRejectedValueOnce(new Error("postgres secret"));
    await user.click(screen.getByRole("button", { name: /refresh queue/i }));
    expect(await screen.findByText(/could not load the released queue/i)).toBeInTheDocument();
    expect(screen.queryByText(/postgres secret/i)).not.toBeInTheDocument();
  });

  it("paginates through backend results without fabricating future cases", async () => {
    const items = Array.from({ length: 10 }, (_, index) => caseItem(`case-${index}`, 1001 + index));
    const user = await loadWorkspace(items, 11);
    vi.mocked(api.listCases).mockResolvedValueOnce({
      ...page([caseItem("case-next", 2001)]), total: 11, offset: 10,
    });
    await user.click(screen.getByRole("button", { name: /next queue page/i }));
    await screen.findByRole("button", { name: /transaction 2001/i });
    expect(api.listCases).toHaveBeenLastCalledWith("replay-a", 10, 10, expect.any(AbortSignal));
    expect(screen.queryByText(/relative day 103/i)).not.toBeInTheDocument();
  });

  it("ignores stale case responses after a newer selection", async () => {
    const user = await loadWorkspace();
    let oldResolve!: (value: CaseItem) => void;
    vi.mocked(api.getCase)
      .mockReturnValueOnce(new Promise((resolve) => { oldResolve = resolve; }))
      .mockResolvedValueOnce(caseItem("case-b", 1002));
    await user.click(screen.getByRole("button", { name: /transaction 1001/i }));
    await user.click(screen.getByRole("button", { name: /transaction 1002/i }));
    await screen.findByText(/case 1002/i);
    oldResolve(caseItem("case-a", 1001));
    await waitFor(() => expect(screen.queryByText(/case 1001/i)).not.toBeInTheDocument());
  });

  it("invalidates a delayed case when another replay starts opening", async () => {
    const user = await loadWorkspace();
    const oldCase = deferred<CaseItem>();
    vi.mocked(api.getCase).mockReturnValueOnce(oldCase.promise);
    await user.click(screen.getByRole("button", { name: /transaction 1001/i }));
    expect(screen.getByText(/loading case/i)).toBeInTheDocument();

    const replayInput = screen.getByLabelText(/prepared replay id/i);
    vi.mocked(api.referenceReplay).mockResolvedValueOnce(replayB);
    vi.mocked(api.listCases).mockResolvedValueOnce(
      page([caseItem("case-b1", 2001, "replay-b")], "replay-b", 50),
    );
    await user.clear(replayInput);
    await user.type(replayInput, "replay-b");
    await user.click(screen.getByRole("button", { name: /open replay/i }));
    expect(screen.queryByRole("button", { name: /transaction 1001/i })).not.toBeInTheDocument();
    await screen.findByRole("button", { name: /transaction 2001/i });

    await act(async () => oldCase.resolve(caseItem("case-a", 1001)));
    expect(screen.queryByText(/case 1001/i)).not.toBeInTheDocument();
    expect(screen.getByText(/50 of 200 events persisted/i)).toBeInTheDocument();
  });

  it("invalidates a delayed case as soon as queue pagination starts", async () => {
    const items = Array.from({ length: 10 }, (_, index) => caseItem(`case-${index}`, 1001 + index));
    const user = await loadWorkspace(items, 11);
    const oldCase = deferred<CaseItem>();
    vi.mocked(api.getCase).mockReturnValueOnce(oldCase.promise);
    await user.click(screen.getByRole("button", { name: /transaction 1001/i }));

    vi.mocked(api.listCases).mockResolvedValueOnce({
      ...page([caseItem("case-next", 2001)]), total: 11, offset: 10,
    });
    await user.click(screen.getByRole("button", { name: /next queue page/i }));
    await screen.findByRole("button", { name: /transaction 2001/i });
    await act(async () => oldCase.resolve(caseItem("case-0", 1001)));
    expect(screen.queryByText(/case 1001/i)).not.toBeInTheDocument();
    expect(screen.getByText(/select a released case/i)).toBeInTheDocument();
  });

  it("does not let delayed advancement success replace a newly opened replay", async () => {
    const user = await loadWorkspace();
    const oldAdvance = deferred<Replay>();
    vi.mocked(api.advanceReplay).mockReturnValueOnce(oldAdvance.promise);
    await user.click(screen.getByRole("button", { name: /advance one event/i }));

    vi.mocked(api.referenceReplay).mockResolvedValueOnce(replayB);
    vi.mocked(api.listCases).mockResolvedValueOnce(
      page([caseItem("case-b1", 2001, "replay-b")], "replay-b", 50),
    );
    const replayInput = screen.getByLabelText(/prepared replay id/i);
    await user.clear(replayInput);
    await user.type(replayInput, "replay-b");
    await user.click(screen.getByRole("button", { name: /open replay/i }));
    await screen.findByText(/50 of 200 events persisted/i);

    await act(async () => oldAdvance.resolve({ ...replay, playback_cursor: 101 }));
    expect(screen.getByText(/50 of 200 events persisted/i)).toBeInTheDocument();
    expect(screen.queryByText(/101 of 200 events persisted/i)).not.toBeInTheDocument();
  });

  it("does not let delayed conflict recovery replace a newly opened replay", async () => {
    const user = await loadWorkspace();
    const oldRecovery = deferred<Replay>();
    vi.mocked(api.advanceReplay).mockRejectedValueOnce(new api.ApiError(409));
    vi.mocked(api.referenceReplay).mockImplementation(async (id) => {
      if (id === "replay-a") return oldRecovery.promise;
      return replayB;
    });
    await user.click(screen.getByRole("button", { name: /advance one event/i }));
    await waitFor(() => expect(api.referenceReplay).toHaveBeenCalledTimes(2));

    vi.mocked(api.listCases).mockResolvedValueOnce(
      page([caseItem("case-b1", 2001, "replay-b")], "replay-b", 50),
    );
    const replayInput = screen.getByLabelText(/prepared replay id/i);
    await user.clear(replayInput);
    await user.type(replayInput, "replay-b");
    await user.click(screen.getByRole("button", { name: /open replay/i }));
    await screen.findByText(/50 of 200 events persisted/i);

    await act(async () => oldRecovery.resolve({ ...replay, playback_cursor: 101 }));
    expect(screen.getByText(/50 of 200 events persisted/i)).toBeInTheDocument();
  });

  it("ignores obsolete case errors and finally while the current case is loading", async () => {
    const user = await loadWorkspace();
    const oldCase = deferred<CaseItem>();
    const currentCase = deferred<CaseItem>();
    vi.mocked(api.getCase)
      .mockReturnValueOnce(oldCase.promise)
      .mockReturnValueOnce(currentCase.promise);
    await user.click(screen.getByRole("button", { name: /transaction 1001/i }));
    await user.click(screen.getByRole("button", { name: /transaction 1002/i }));
    await act(async () => oldCase.reject(new Error("obsolete private error")));
    expect(screen.getByText(/loading case/i)).toBeInTheDocument();
    expect(screen.queryByText(/case details are unavailable/i)).not.toBeInTheDocument();
    await act(async () => currentCase.resolve(caseItem("case-b", 1002)));
    await screen.findByText(/case 1002/i);
  });
});
