import "@testing-library/jest-dom/vitest";
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { findDecisionForm, findQueueButton, findReceipt, openPayment, queueButton } from "../test/workspace";
import App from "../App";
import * as api from "../api";
import fixtures from "../test/demoFixtures.json";
import { demoDebrief, demoMissed } from "../test/debriefAnswers";
import type {
  CaseItem, CasePage, DecisionReceipt, DemoOutcome, DemoRun, DemoSession, Investigation,
} from "../types";

// Real answers saved from the local demo API (invented data only).
vi.mock("../api", () => {
  class ApiError extends Error {
    constructor(public status: number, public code: string | null = null, public retryAfterSeconds: number | null = null) {
      super(`Request failed (${status}).`);
    }
  }
  class ConnectionError extends Error {
    constructor() { super("Request could not be completed."); this.name = "ConnectionError"; }
  }
  return {
    ApiError, ConnectionError,
    referenceReplay: vi.fn(), listCases: vi.fn(), getCase: vi.fn(), advanceReplay: vi.fn(),
    getWorkflowState: vi.fn(), getRevealedOutcome: vi.fn(), saveDecision: vi.fn(), revealOutcome: vi.fn(),
    getDemoSession: vi.fn(), startDemo: vi.fn(), startDemoAgain: vi.fn(), getDemoRun: vi.fn(),
    listDemoCases: vi.fn(), getDemoCase: vi.fn(), getDemoWorkflowState: vi.fn(),
    getDemoRevealedOutcome: vi.fn(), saveDemoDecision: vi.fn(), revealDemoOutcome: vi.fn(),
    completeDemoRun: vi.fn(), listDemoMissedCases: vi.fn(), getDemoDebrief: vi.fn(),
    getInvestigation: vi.fn(), getDemoInvestigation: vi.fn(), getDemoNextCase: vi.fn(),
  };
});

const activeSession = fixtures.session as DemoSession;
const run = activeSession.current_run as DemoRun;
const firstCase = fixtures.case as CaseItem;
const secondCase = fixtures.case2 as CaseItem;
const casePage = fixtures.cases as unknown as CasePage;
const decision = fixtures.decision as DecisionReceipt;
const outcome = fixtures.reveal as DemoOutcome;
const RUN = run.replay_id, CASE_A = firstCase.recommendation_id;

const notStarted: DemoSession = {
  ...activeSession, status: "not_started", expires_at: null, current_run: null, earlier_runs: [],
};
const refusal = (status: number, code: string) => new api.ApiError(status, code);
const runWith = (changes: Partial<DemoRun>): DemoRun => ({ ...run, ...changes });
const sessionWith = (changes: Partial<DemoRun>, extra: Partial<DemoSession> = {}): DemoSession => (
  { ...activeSession, current_run: runWith(changes), ...extra });
const emptyState = (id: string) => ({ replay_id: RUN, recommendation_id: id, decision: null, reveal: null });
function forbiddenWordsAbsent(root: Element = document.body) {
  const text = root.textContent ?? "";
  for (const word of ["IEEE", "LightGBM", "fraud", "Fraud", "historical"]) expect(text).not.toContain(word);
}

beforeEach(() => {
  localStorage.clear(); sessionStorage.clear();
  vi.mocked(api.getDemoSession).mockResolvedValue(notStarted);
  vi.mocked(api.listDemoCases).mockResolvedValue(casePage);
  vi.mocked(api.getDemoCase).mockImplementation(async (_run, id) => (id === CASE_A ? firstCase : secondCase));
  vi.mocked(api.getDemoWorkflowState).mockImplementation(async (_run, id) => emptyState(id));
  vi.mocked(api.getDemoRun).mockResolvedValue(run);
  // No payment opens by itself here, so each test opens its own. The browser test covers the first one opening.
  vi.mocked(api.getDemoNextCase).mockResolvedValue({ replay_id: RUN, recommendation_id: null, queue_position: null, released_cases: 2, undecided_cases: 2, none_left: false });
  vi.mocked(api.listDemoMissedCases).mockImplementation(async (id, limit = 20, offset = 0) => demoMissed(id, limit, offset) as never);
  vi.mocked(api.getDemoDebrief).mockImplementation(async (id) => demoDebrief(id, [CASE_A, secondCase.recommendation_id]));
  vi.mocked(api.getDemoInvestigation).mockImplementation(async (_run, id) => (
    { ...(fixtures.investigation as unknown as Investigation), recommendation_id: id }));
});

afterEach(() => { cleanup(); vi.clearAllMocks(); });

/** The start page offers the same action in its header, its first section and its footer. */
async function entryButton(name: string) {
  return (await screen.findAllByRole("button", { name }))[0];
}

/** The demo parts of the start page. Its labelled research section is about the historical dataset. */
const demoParts = () => ["entry-title", "preview-title", "lock-title"].map((id) => document.getElementById(id)!.closest("section")!);

async function startFromEntry() {
  vi.mocked(api.startDemo).mockResolvedValueOnce(activeSession);
  const user = userEvent.setup();
  render(<App />);
  await user.click(await entryButton("Start reviewing"));
  await findQueueButton(firstCase.transaction_id);
  return user;
}

describe("demo entry", () => {
  it("checks for a session first, then offers Start reviewing as the main action with the replay form tucked away", async () => {
    let answer!: (session: DemoSession) => void;
    vi.mocked(api.getDemoSession).mockReturnValueOnce(new Promise((resolve) => { answer = resolve; }));
    render(<App />);
    expect(screen.getAllByRole("status")[0]).toHaveTextContent(/checking for a review you already started/i);
    expect(screen.getAllByRole("button", { name: "Checking…" })[0]).toBeDisabled();
    answer(notStarted);
    expect(await entryButton("Start reviewing")).toBeEnabled();
    expect(screen.getByText("Synthetic demo: invented payments")).toBeInTheDocument();
    expect(screen.getByText(/^Example: the demo’s invented payments/)).toBeInTheDocument();
    const operator = screen.getByText("Open a prepared historical run").closest("details");
    expect(operator).not.toHaveAttribute("open");
    demoParts().forEach(forbiddenWordsAbsent);
  });

  it("offers Continue reviewing for an active session and opens it without starting another run", async () => {
    vi.mocked(api.getDemoSession).mockResolvedValue(activeSession);
    const user = userEvent.setup();
    render(<App />);
    await user.click(await entryButton("Continue reviewing"));
    await findQueueButton(firstCase.transaction_id);
    expect(api.startDemo).not.toHaveBeenCalled();
  });

  it("says an expired session has ended and offers a new start", async () => {
    vi.mocked(api.getDemoSession).mockResolvedValue({ ...notStarted, status: "expired" });
    render(<App />);
    expect(await screen.findByText(/your earlier demo has ended/i)).toBeInTheDocument();
    expect(screen.getAllByRole("button", { name: "Start reviewing" })[0]).toBeEnabled();
  });

  it("opens the operator form when the demo is not configured, and offers a retry", async () => {
    vi.mocked(api.getDemoSession).mockRejectedValue(refusal(503, "demo_unavailable"));
    render(<App />);
    expect(await screen.findByText(/demo is not available on this server/i)).toBeInTheDocument();
    expect(screen.getByText("Open a prepared historical run").closest("details")).toHaveAttribute("open");
    expect(screen.getAllByRole("button", { name: "Try again" })[0]).toBeEnabled();
  });

  it("says when the server cannot be reached", async () => {
    vi.mocked(api.getDemoSession).mockRejectedValue(new api.ConnectionError());
    render(<App />);
    expect(await screen.findByText(/could not reach its server/i)).toBeInTheDocument();
  });
});

describe("demo start", () => {
  it("sends a 32-byte base64url start key, kept in localStorage until the start succeeds", async () => {
    let finish!: (session: DemoSession) => void;
    vi.mocked(api.startDemo).mockReturnValueOnce(new Promise((resolve) => { finish = resolve; }));
    const user = userEvent.setup();
    render(<App />);
    await user.click(await entryButton("Start reviewing"));
    const key = vi.mocked(api.startDemo).mock.calls[0][0];
    expect(key).toMatch(/^[A-Za-z0-9_-]{43}$/);
    expect(localStorage.getItem("reviewbound.demoStartKey")).toBe(key);
    expect(screen.getAllByRole("button", { name: "Starting…" })[0]).toBeDisabled();
    finish(activeSession);
    await findQueueButton(firstCase.transaction_id);
    expect(localStorage.getItem("reviewbound.demoStartKey")).toBeNull();
  });

  it("reuses a stored key, and on start_key_used makes a new key and retries once", async () => {
    localStorage.setItem("reviewbound.demoStartKey", "a".repeat(43));
    vi.mocked(api.startDemo)
      .mockRejectedValueOnce(refusal(409, "start_key_used"))
      .mockResolvedValueOnce(activeSession);
    const user = userEvent.setup();
    render(<App />);
    await user.click(await entryButton("Start reviewing"));
    await findQueueButton(firstCase.transaction_id);
    const [first, second] = vi.mocked(api.startDemo).mock.calls.map((call) => call[0]);
    expect(first).toBe("a".repeat(43));
    expect(second).not.toBe(first);
    expect(api.startDemo).toHaveBeenCalledTimes(2);
  });

  it("waits while another click prepares the run, then opens it", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    try {
      vi.mocked(api.startDemo).mockResolvedValueOnce(sessionWith({ state: "preparing", cases: [] }));
      vi.mocked(api.getDemoSession).mockResolvedValueOnce(notStarted).mockResolvedValue(activeSession);
      const user = userEvent.setup({ advanceTimers: vi.advanceTimersByTime });
      render(<App />);
      await user.click(await entryButton("Start reviewing"));
      expect(await screen.findByText(/preparing 200 invented payments/i)).toBeInTheDocument();
      await vi.advanceTimersByTimeAsync(1600);
      await findQueueButton(firstCase.transaction_id);
      expect(api.startDemo).toHaveBeenCalledTimes(1);
    } finally {
      vi.useRealTimers();
    }
  });

  it.each([
    [refusal(503, "demo_full"), /demo is full right now/i],
    [refusal(429, "too_many_starts"), /too many demos were started/i],
    [refusal(503, "demo_unavailable"), /could not start just now/i],
    [new api.ConnectionError(), /could not reach its server/i],
    [refusal(409, "run_limit_reached"), /used all five of its demo runs/i],
  ])("explains a refused start (%s)", async (error, message) => {
    vi.mocked(api.startDemo).mockRejectedValueOnce(error);
    const user = userEvent.setup();
    render(<App />);
    await user.click(await entryButton("Start reviewing"));
    expect(await screen.findByRole("alert")).toHaveTextContent(message);
    expect(localStorage.getItem("reviewbound.demoStartKey")).not.toBeNull();
  });
});

describe("demo review", () => {
  it("labels every view as synthetic, hides playback, and never names the dataset, model or fraud", async () => {
    const user = await startFromEntry();
    expect(screen.queryByRole("button", { name: /play the next payment/i })).not.toBeInTheDocument();
    await user.click(queueButton(firstCase.transaction_id));
    await findDecisionForm();
    expect(screen.getAllByText("Synthetic demo: invented payments").length).toBeGreaterThan(0);
    expect(screen.getByText("Score", { selector: "dt" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 1, name: "₹24,999" })).toBeInTheDocument();
    expect(screen.getAllByText(/not a trained model/i).length).toBeGreaterThan(0);
    forbiddenWordsAbsent();
    await user.click(screen.getByRole("link", { name: "Debrief" }));
    // Once for the whole page, above its content.
    expect(within(screen.getByRole("complementary", { name: "Data on this page" })).getByText("Synthetic demo: invented payments")).toBeInTheDocument();
    forbiddenWordsAbsent();
  });

  it("saves a decision without replay_id, reveals with an empty body, and words the outcome as invented", async () => {
    vi.mocked(api.saveDemoDecision).mockResolvedValueOnce(decision);
    vi.mocked(api.revealDemoOutcome).mockResolvedValueOnce(outcome);
    const user = await startFromEntry();
    await user.click(queueButton(firstCase.transaction_id));
    await findDecisionForm();
    expect(screen.queryByRole("button", { name: /reveal/i })).not.toBeInTheDocument();
    expect(screen.getByText("Outcome sealed")).toBeInTheDocument();
    expect(screen.queryByText(/^invented outcome$/i)).not.toBeInTheDocument();
    await user.click(screen.getByLabelText(/investigate/i));
    await user.type(screen.getByLabelText("Reason"), "Checked the evidence.");
    await user.click(screen.getByRole("button", { name: "Record decision" }));
    await findReceipt();
    const [runId, caseId, body, key] = vi.mocked(api.saveDemoDecision).mock.calls[0];
    expect([runId, caseId]).toEqual([RUN, CASE_A]);
    expect(JSON.parse(body)).toEqual({ action: "investigate", reason: "Checked the evidence." });
    expect(key).toMatch(/[0-9a-f-]{36}/);
    expect(api.getDemoRun).toHaveBeenCalledWith(RUN);
    await user.click(screen.getByRole("button", { name: "Reveal the outcome" }));
    expect((await screen.findByText("Invented outcome")).parentElement).toHaveTextContent("Problem");
    expect(vi.mocked(api.revealDemoOutcome).mock.calls[0][2]).toBe("{}");
    forbiddenWordsAbsent();
  });

  it("recovers a lost decision response by reading the saved state, then repeats the exact request", async () => {
    vi.mocked(api.saveDemoDecision)
      .mockRejectedValueOnce(new api.ConnectionError())
      .mockResolvedValueOnce(decision);
    const user = await startFromEntry();
    await user.click(queueButton(firstCase.transaction_id));
    await findDecisionForm();
    await user.click(screen.getByLabelText(/investigate/i));
    await user.type(screen.getByLabelText("Reason"), "Checked the evidence.");
    await user.click(screen.getByRole("button", { name: "Record decision" }));
    expect(await screen.findByText(/not sure it was recorded/i)).toBeInTheDocument();
    expect(screen.getByLabelText("Reason")).toHaveValue("Checked the evidence.");
    await user.click(screen.getByRole("button", { name: "Check what is saved" }));
    await user.click(await screen.findByRole("button", { name: "Send the same decision again" }));
    await findReceipt();
    const [first, second] = vi.mocked(api.saveDemoDecision).mock.calls;
    expect(second).toEqual(first);
  });

  it("returns to the same run and case after a refresh, with an unsaved reason kept", async () => {
    const user = await startFromEntry();
    await user.click(queueButton(firstCase.transaction_id));
    await findDecisionForm();
    await user.type(screen.getByLabelText("Reason"), "Half written");
    cleanup();
    vi.mocked(api.getDemoSession).mockResolvedValue(activeSession);
    render(<App />);
    await findDecisionForm();
    expect(openPayment()).toBe(firstCase.transaction_id);
    expect(screen.getByLabelText("Reason")).toHaveValue("Half written");
    expect(api.startDemo).toHaveBeenCalledTimes(1);
  });

  it("returns to the entry screen with a message when the session has ended", async () => {
    const user = await startFromEntry();
    vi.mocked(api.getDemoCase).mockRejectedValueOnce(refusal(401, "session_expired"));
    vi.mocked(api.getDemoSession).mockResolvedValue({ ...notStarted, status: "expired" });
    await user.click(queueButton(firstCase.transaction_id));
    expect(await screen.findByText(/your earlier demo has ended/i)).toBeInTheDocument();
  });
});

describe("evidence brief (step 3)", () => {
  it("shows the brief made by code and marks facts an invented payment does not have", async () => {
    const user = await startFromEntry();
    await user.click(queueButton(firstCase.transaction_id));
    expect(await screen.findByText("Evidence brief", { selector: "summary *" })).toBeInTheDocument();
    expect(screen.getByText(/the points formula gave this payment 104 points/i)).toBeInTheDocument();
    expect(screen.getByText(/7 of 7 record checks passed/i)).toBeInTheDocument();
    expect(screen.getAllByText("Never recorded").length).toBe(5);
    expect(screen.getByText("0 missing")).toBeInTheDocument();
    expect(api.getDemoInvestigation).toHaveBeenCalledWith(RUN, CASE_A, expect.anything());
    forbiddenWordsAbsent();
  });

  it("still shows the case when the brief cannot be read", async () => {
    vi.mocked(api.getDemoInvestigation).mockRejectedValue(new api.ConnectionError());
    const user = await startFromEntry();
    await user.click(queueButton(firstCase.transaction_id));
    await findDecisionForm();
    expect(screen.queryByText("Evidence brief", { selector: "summary *" })).not.toBeInTheDocument();
    expect(await screen.findByText(/the behaviour and the record checks did not load/i)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Score analysis" })).toBeInTheDocument();
    vi.mocked(api.getDemoInvestigation).mockResolvedValue(fixtures.investigation as unknown as Investigation);
    await user.click(screen.getByRole("button", { name: "Try again" }));
    expect(await screen.findByText("Evidence brief", { selector: "summary *" })).toBeInTheDocument();
  });
});

describe("demo completion and start again", () => {
  it("asks for confirmation before finishing, then shows the counts and the receipt", async () => {
    const ready = sessionWith({ state: "ready_to_complete", decisions_recorded: 2, outcomes_revealed: 2 });
    const completed = runWith({
      state: "completed", decisions_recorded: 2, outcomes_revealed: 2,
      completion: { completed_at: "2026-12-27T08:30:00Z", audit_event_id: 9, audit_recorded_at: "2026-12-27T08:30:00Z" },
    });
    vi.mocked(api.getDemoSession).mockResolvedValueOnce(ready).mockResolvedValue({ ...ready, current_run: completed, can_start_again: true });
    vi.mocked(api.completeDemoRun).mockResolvedValueOnce(completed);
    const user = userEvent.setup();
    render(<App />);
    await user.click(await entryButton("Continue reviewing"));
    const finish = await screen.findByRole("button", { name: "Finish the review" });
    expect(finish).toBeDisabled();
    await user.click(screen.getByLabelText(/i am ready to finish this review/i));
    await user.click(finish);
    expect(await screen.findByRole("heading", { level: 1, name: "2 reviewed. 1 problem found, 3 missed." })).toBeInTheDocument();
    expect(api.completeDemoRun).toHaveBeenCalledWith(RUN);
    expect(screen.getByText(/finished .*audit record 9/i)).toBeInTheDocument();
    await waitFor(() => expect(document.querySelectorAll(".case-list details")).toHaveLength(3));
    forbiddenWordsAbsent();
  });

  it("does not pull someone back who left while the finish was still being saved", async () => {
    const ready = sessionWith({ state: "ready_to_complete", decisions_recorded: 2, outcomes_revealed: 2 });
    vi.mocked(api.getDemoSession).mockResolvedValue(ready);
    let answer!: (run: DemoRun) => void;
    vi.mocked(api.completeDemoRun).mockReturnValueOnce(new Promise((resolve) => { answer = resolve; }));
    const user = userEvent.setup();
    render(<App />);
    await user.click(await entryButton("Continue reviewing"));
    await user.click(await screen.findByLabelText(/i am ready to finish this review/i));
    await user.click(screen.getByRole("button", { name: "Finish the review" }));
    await user.click(screen.getByRole("button", { name: "Back to start" }));
    expect(window.location.pathname).toBe("/lab");
    await act(async () => answer(runWith({ state: "completed" })));
    expect(window.location.pathname).toBe("/lab");
    expect(screen.getAllByRole("button", { name: "Continue reviewing" })[0]).toBeInTheDocument();
  });

  it("asks before starting again, keeps the finished run, and opens the new one", async () => {
    const completed = sessionWith({ state: "completed", decisions_recorded: 2, outcomes_revealed: 2,
      completion: { completed_at: "2026-12-27T08:30:00Z", audit_event_id: 9, audit_recorded_at: "2026-12-27T08:30:00Z" } },
      { can_start_again: true });
    const next = sessionWith({ replay_id: "11111111-2222-5333-8444-555555555555", run_number: 2 }, {
      earlier_runs: [{ replay_id: RUN, run_number: 1, created_at: "2026-12-27T08:00:00Z" }],
    });
    vi.mocked(api.getDemoSession).mockResolvedValue(completed);
    vi.mocked(api.startDemoAgain).mockResolvedValueOnce(next);
    const user = userEvent.setup();
    render(<App />);
    await user.click(await entryButton("Open your debrief"));
    const again = await screen.findByRole("button", { name: "Start again" });
    expect(again).toBeDisabled();
    expect(screen.getByText(/this finished run stays saved/i)).toBeInTheDocument();
    await user.click(again);
    expect(api.startDemoAgain).not.toHaveBeenCalled();
    await user.click(screen.getByLabelText("I want to start a new run"));
    await user.click(again);
    expect(await screen.findByText(/run 2/i)).toBeInTheDocument();
    expect(api.startDemoAgain).toHaveBeenCalledWith(RUN);
  });

  it("keeps the new run on the start page for someone who left while it was being made", async () => {
    const done = { completed_at: "2026-12-27T08:30:00Z", audit_event_id: 9, audit_recorded_at: "2026-12-27T08:30:00Z" };
    vi.mocked(api.getDemoSession).mockResolvedValue(sessionWith({ state: "completed", completion: done }, { can_start_again: true }));
    let answer!: (session: DemoSession) => void;
    vi.mocked(api.startDemoAgain).mockReturnValueOnce(new Promise((resolve) => { answer = resolve; }));
    const user = userEvent.setup();
    render(<App />);
    await user.click(await entryButton("Open your debrief"));
    await user.click(await screen.findByLabelText("I want to start a new run"));
    await user.click(screen.getByRole("button", { name: "Start again" }));
    await user.click(screen.getByRole("button", { name: "Back to start" }));
    await act(async () => answer(sessionWith({ replay_id: "11111111-2222-5333-8444-555555555555", run_number: 2 })));
    expect(window.location.pathname).toBe("/lab");
    await user.click(screen.getAllByRole("button", { name: "Continue reviewing" })[0]);
    expect(await screen.findByText(/run 2/i)).toBeInTheDocument();
  });

  it("stays where the menu led when a finish is confirmed later", async () => {
    const ready = sessionWith({ state: "ready_to_complete", decisions_recorded: 2, outcomes_revealed: 2 });
    vi.mocked(api.getDemoSession).mockResolvedValue(ready);
    let answer!: (run: DemoRun) => void;
    vi.mocked(api.completeDemoRun).mockReturnValueOnce(new Promise((resolve) => { answer = resolve; }));
    const user = userEvent.setup();
    render(<App />);
    await user.click(await entryButton("Continue reviewing"));
    await user.click(await screen.findByLabelText(/i am ready to finish this review/i));
    await user.click(screen.getByRole("button", { name: "Finish the review" }));
    await user.click(screen.getByRole("link", { name: "Start" }));
    await act(async () => answer(runWith({ state: "completed" })));
    expect(window.location.pathname).toBe("/lab");
  });

  it("says the session has used its runs when it cannot start again", async () => {
    vi.mocked(api.getDemoSession).mockResolvedValue(sessionWith({ state: "completed", run_number: 5,
      completion: { completed_at: "2026-12-27T08:30:00Z", audit_event_id: 9, audit_recorded_at: "2026-12-27T08:30:00Z" } }));
    const user = userEvent.setup();
    render(<App />);
    await user.click(await entryButton("Open your debrief"));
    expect(await screen.findByText(/used all five of its demo runs/i)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Start again" })).not.toBeInTheDocument();
  });
});

describe("button names (B11)", () => {
  it("announces every entry and demo button with the text it shows", async () => {
    const user = userEvent.setup();
    vi.mocked(api.startDemo).mockResolvedValueOnce(activeSession);
    render(<App />);
    await entryButton("Start reviewing");
    await user.click(screen.getByText("Open a prepared historical run"));
    const check = () => {
      for (const button of screen.getAllByRole("button")) {
        const label = button.getAttribute("aria-label");
        if (label) expect(label.toLowerCase()).toContain((button.textContent ?? "").trim().toLowerCase());
      }
    };
    check();
    expect(screen.getByRole("button", { name: "Open prepared run" })).toBeInTheDocument();
    await user.click(screen.getAllByRole("button", { name: "Start reviewing" })[0]);
    await user.click(await findQueueButton(firstCase.transaction_id));
    await findDecisionForm();
    check();
  });
});
