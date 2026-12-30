import "@testing-library/jest-dom/vitest";
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import * as api from "../api";
import fixtures from "../test/demoFixtures.json";
import { historicalCases, historicalDebrief, historicalMissed, historicalRun, historicalState } from "../test/debriefAnswers";
import { findPlayed, playedLine } from "../test/workspace";
import type { CaseItem, Debrief as DebriefAnswer, Replay } from "../types";
import DebriefCapacity from "./DebriefCapacity";
import { debriefWords } from "../debriefWords";

vi.mock("../api", () => ({
  ApiError: class ApiError extends Error { constructor(public status: number) { super(); } },
  referenceReplay: vi.fn(), listCases: vi.fn(), getCase: vi.fn(), advanceReplay: vi.fn(),
  getWorkflowState: vi.fn(), getRevealedOutcome: vi.fn(), saveDecision: vi.fn(), revealOutcome: vi.fn(),
  completeReplay: vi.fn(), listMissedCases: vi.fn(), getDebrief: vi.fn(), getRunSummary: vi.fn(), getInvestigation: vi.fn(),
}));

const cases = historicalCases(fixtures.case as CaseItem);
const casePage = (limit: number, offset: number) => ({ replay_id: historicalDebrief.replay_id, playback_cursor: 4000, total: cases.length, limit, offset, items: cases.slice(offset, offset + limit) });
const run = (id: string, changes: Partial<Replay> = {}) => historicalRun({ replay_id: id, expected_event_count: 6, playback_cursor: 6, replay_state: "active", ...changes });
const answerFor = (id: string, reviewed = 40): DebriefAnswer => ({ ...historicalDebrief, replay_id: id, totals: { ...historicalDebrief.totals, reviewed } });

beforeEach(() => {
  localStorage.clear(); vi.resetAllMocks();
  vi.mocked(api.getRunSummary).mockRejectedValue(new Error("not part of this test"));
  vi.mocked(api.listCases).mockImplementation(async (_id, limit, offset) => casePage(limit, offset));
  vi.mocked(api.listMissedCases).mockImplementation(async (_id, limit = 20, offset = 0) => historicalMissed(limit, offset));
  vi.mocked(api.getDebrief).mockImplementation(async (id) => answerFor(id));
  vi.mocked(api.getWorkflowState).mockImplementation(async (id, item) => ({ ...historicalState(Number(item.split("-")[1])), replay_id: id }));
  vi.mocked(api.getRevealedOutcome).mockImplementation(async (id, item) => ({ ...historicalState(Number(item.split("-")[1])).reveal!, replay_id: id, historical_outcome: 0, context: "", evidence_source: "historical" }) as never);
});
afterEach(cleanup);

async function open(id: string) {
  const user = userEvent.setup();
  render(<App />);
  await user.type(screen.getByLabelText(/prepared replay id/i), id);
  await user.click(screen.getByRole("button", { name: /open prepared run|change run/i }));
  return user;
}
async function openAnother(user: ReturnType<typeof userEvent.setup>, id: string) {
  await user.clear(screen.getByLabelText(/prepared replay id/i));
  await user.type(screen.getByLabelText(/prepared replay id/i), id);
  await user.click(screen.getByRole("button", { name: /open prepared run|change run/i }));
}
const title = (name: RegExp) => screen.findByRole("heading", { level: 1, name });

describe("the debrief of a historical run", () => {
  it("asks for no debrief and no missed case while the review is open, and says what is saved", async () => {
    vi.mocked(api.referenceReplay).mockResolvedValue(run("replay-a", { playback_cursor: 3 }));
    vi.mocked(api.getRunSummary).mockResolvedValue({ replay_id: "replay-a", replay_state: "active", playback_cursor: 3, expected_event_count: 6,
      released_cases: 62, decisions_recorded: 3, outcomes_revealed: 2, completed_at: null });
    const user = await open("replay-a");
    await findPlayed(3, 6);
    await user.click(within(screen.getByRole("navigation", { name: "Main" })).getByRole("link", { name: "Debrief" }));
    await title(/the debrief opens when the review is finished/i);
    await waitFor(() => expect(document.querySelector(".so-far")).toHaveTextContent("Selected for review"));
    expect(document.querySelector(".so-far")).toHaveTextContent(/3 of 6.*62.*3 of 62.*2 of 62/);
    expect(api.getDebrief).not.toHaveBeenCalled();
    expect(api.listMissedCases).not.toHaveBeenCalled();
  });

  it("shows no invented number when the saved totals cannot be read, and reads them again", async () => {
    vi.mocked(api.referenceReplay).mockResolvedValue(run("replay-a", { playback_cursor: 3 }));
    const user = await open("replay-a");
    await findPlayed(3, 6);
    await user.click(within(screen.getByRole("navigation", { name: "Main" })).getByRole("link", { name: "Debrief" }));
    expect(await screen.findByText(/the saved totals did not load/i)).toBeInTheDocument();
    expect(document.querySelectorAll(".so-far dd")[1]).toHaveTextContent("–");
    vi.mocked(api.getRunSummary).mockResolvedValue({ replay_id: "replay-a", replay_state: "active", playback_cursor: 3, expected_event_count: 6,
      released_cases: 9, decisions_recorded: 1, outcomes_revealed: 0, completed_at: null });
    await user.click(screen.getByRole("button", { name: "Try again" }));
    await waitFor(() => expect(document.querySelectorAll(".so-far dd")[1]).toHaveTextContent("9"));
  });

  it("names the counts of the run, keeps the released list in pages of 20, and never says saving or probability", async () => {
    vi.mocked(api.referenceReplay).mockResolvedValue(run("replay-a", { replay_state: "completed" }));
    const user = await open("replay-a");
    await title(/40 selected, 12 decided\. 15 labelled frauds found, 85 missed\./i);
    await waitFor(() => expect(document.querySelectorAll("#cases .case-list").length).toBe(3));
    expect(api.listMissedCases).toHaveBeenCalledWith("replay-a", 20, 0, expect.anything());
    await user.click(within(screen.getByRole("navigation", { name: "Pages of missed cases" })).getByRole("button", { name: "Next" }));
    await waitFor(() => expect(api.listMissedCases).toHaveBeenLastCalledWith("replay-a", 20, 20, expect.anything()));
    expect(document.body.textContent).not.toMatch(/tamper|probabilit|money saved|IEEE-CIS.*approved/i);
    expect(document.body.textContent).toMatch(/no savings? (is|are) claimed/i);
  });

  it("finds the saved decisions without reading more of the queue than it needs, ten at a time", async () => {
    vi.mocked(api.referenceReplay).mockResolvedValue(run("replay-a", { replay_state: "completed" }));
    const user = await open("replay-a");
    expect(await screen.findByText("Prepared reason 0.")).toBeInTheDocument();
    expect(vi.mocked(api.listCases).mock.calls.map(([, limit, offset]) => [limit, offset])).toEqual([[100, 0]]);
    expect(screen.queryByText("Prepared reason 10.")).not.toBeInTheDocument();
    await user.click(within(screen.getByRole("navigation", { name: "Pages of decisions" })).getByRole("button", { name: "Next" }));
    expect(await screen.findByText("Prepared reason 11.")).toBeInTheDocument();
    // The twelfth decision was never revealed, so its outcome is not asked for.
    expect(vi.mocked(api.getRevealedOutcome).mock.calls.map(([, id]) => id)).not.toContain("case-11");
  });

  it("explains a debrief that cannot be read, and reads it again", async () => {
    vi.mocked(api.referenceReplay).mockResolvedValue(run("replay-a", { replay_state: "completed" }));
    vi.mocked(api.getDebrief).mockRejectedValueOnce(new Error("postgres secret"));
    const user = await open("replay-a");
    await title(/the debrief did not load/i);
    expect(screen.queryByText(/postgres|secret/i)).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Try again" }));
    await title(/40 selected/i);
  });

  it("keeps the rest of the page when only the missed cases fail, and says when there are none", async () => {
    vi.mocked(api.referenceReplay).mockResolvedValue(run("replay-a", { replay_state: "completed" }));
    vi.mocked(api.listMissedCases).mockRejectedValueOnce(new Error("lost"));
    const user = await open("replay-a");
    await title(/40 selected/i);
    expect(await screen.findByText(/the missed cases did not load/i)).toBeInTheDocument();
    vi.mocked(api.listMissedCases).mockResolvedValueOnce({ ...historicalMissed(20, 0), total: 0, items: [] });
    await user.click(within(document.getElementById("cases")!).getByRole("button", { name: "Try again" }));
    expect(await screen.findByText(/every labelled fraud of this period was in the review list/i)).toBeInTheDocument();
  });

  it("opens a reviewed payment read-only, on its own page of the queue", async () => {
    vi.mocked(api.referenceReplay).mockResolvedValue(run("replay-a", { replay_state: "completed" }));
    vi.mocked(api.getDebrief).mockResolvedValue({ ...historicalDebrief, replay_id: "replay-a", examples: { ...historicalDebrief.examples,
      found: [{ ...historicalDebrief.examples.found[0], recommendation_id: "case-33", relative_day: 103, daily_rank: 14 }] } });
    vi.mocked(api.listCases).mockImplementation(async (id, limit, offset) => ({ ...casePage(limit, offset), replay_id: id }));
    vi.mocked(api.getCase).mockImplementation(async (id, item) => ({ ...cases[Number(item.split("-")[1])], replay_id: id }));
    vi.mocked(api.getWorkflowState).mockImplementation(async (id, item) => ({ ...historicalState(Number(item.split("-")[1])), replay_id: id }));
    vi.mocked(api.getInvestigation).mockRejectedValue(new Error("not part of this test"));
    const user = await open("replay-a");
    await title(/40 selected/i);
    await user.click((await screen.findAllByRole("button", { name: /^open case/i }))[0]);
    expect(await screen.findByRole("heading", { name: "No decision" })).toBeInTheDocument();
    expect(screen.queryByLabelText("Reason")).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /record decision|reveal|play|end the review/i })).not.toBeInTheDocument();
    await waitFor(() => expect(document.querySelector('.queue li[data-on] button')).toHaveAttribute("data-transaction", "7033"));
    await user.click(screen.getByRole("link", { name: "Back to the debrief" }));
    await title(/40 selected/i);
  });

  it("discards a delayed answer after another run opens", async () => {
    let resolveOld!: (value: DebriefAnswer) => void;
    vi.mocked(api.referenceReplay).mockResolvedValueOnce(run("replay-a", { replay_state: "completed" })).mockResolvedValueOnce(run("replay-b", { replay_state: "completed" }));
    vi.mocked(api.getDebrief).mockReturnValueOnce(new Promise((resolve) => { resolveOld = resolve; }));
    const user = await open("replay-a");
    await title(/opening the debrief/i);
    vi.mocked(api.getDebrief).mockResolvedValueOnce(answerFor("replay-b", 41));
    await user.click(within(screen.getByRole("navigation", { name: "Main" })).getByRole("link", { name: "Start" }));
    await user.click(screen.getByText("Open a prepared historical run"));
    await openAnother(user, "replay-b");
    await title(/41 selected/i);
    await act(async () => resolveOld(answerFor("replay-a", 40)));
    expect(screen.getByRole("heading", { level: 1 })).toHaveTextContent(/41 selected/);
  });

  it("asks for the next missed page again when it failed, and Next is pressed once more", async () => {
    vi.mocked(api.referenceReplay).mockResolvedValue(run("replay-a", { replay_state: "completed" }));
    const user = await open("replay-a");
    await title(/40 selected/i);
    const pages = within(await screen.findByRole("navigation", { name: "Pages of missed cases" }));
    vi.mocked(api.listMissedCases).mockRejectedValueOnce(new Error("lost"));
    await user.click(pages.getByRole("button", { name: /next/i }));
    expect(await screen.findByText(/the missed cases did not load/i)).toBeInTheDocument();
    const asked = vi.mocked(api.listMissedCases).mock.calls.length;
    await user.click(pages.getByRole("button", { name: /next/i }));
    await waitFor(() => expect(screen.queryByText(/the missed cases did not load/i)).not.toBeInTheDocument());
    expect(vi.mocked(api.listMissedCases).mock.calls.length).toBe(asked + 1);
  });

  it("recovers a committed completion after its response is lost", async () => {
    vi.mocked(api.referenceReplay).mockResolvedValueOnce(run("replay-a")).mockResolvedValueOnce(run("replay-a", { replay_state: "completed" }));
    vi.mocked(api.completeReplay).mockRejectedValueOnce(new Error("response lost"));
    const user = await open("replay-a");
    await screen.findByRole("heading", { name: /end this review/i });
    await user.click(screen.getByLabelText(/confirm that this review is ending/i));
    await user.click(screen.getByRole("button", { name: "End the review" }));
    await title(/40 selected/i);
    expect(api.completeReplay).toHaveBeenCalledTimes(1);
    expect(api.referenceReplay).toHaveBeenCalledTimes(2);
    expect(screen.queryByText(/response lost/i)).not.toBeInTheDocument();
  });

  it("does not let a delayed completion response replace a newly opened run", async () => {
    let resolveCompletion!: (value: Replay) => void;
    vi.mocked(api.referenceReplay).mockResolvedValueOnce(run("replay-a")).mockResolvedValueOnce(run("replay-b", { playback_cursor: 0 }));
    vi.mocked(api.completeReplay).mockReturnValueOnce(new Promise<Replay>((resolve) => { resolveCompletion = resolve; }) as ReturnType<typeof api.completeReplay>);
    const user = await open("replay-a");
    await screen.findByRole("heading", { name: /end this review/i });
    await user.click(screen.getByLabelText(/confirm that this review is ending/i));
    await user.click(screen.getByRole("button", { name: "End the review" }));
    await openAnother(user, "replay-b");
    await findPlayed(0, 6);
    await act(async () => resolveCompletion(run("replay-a", { replay_state: "completed" })));
    expect(playedLine()).toBe("0 of 6 payments played");
    expect(api.getDebrief).not.toHaveBeenCalled();
  });
});

describe("the capacity drawing", () => {
  it("draws single payments only when every problem's place is given", () => {
    const day: DebriefAnswer = { ...historicalDebrief, declared_end_day: 102, totals: { ...historicalDebrief.totals, payments: 200, positives: 2, reviewed: 2, found: 1, unnecessary: 1, missed: 1 },
      budgets: [{ budget: "0.005", active: false, reviewed: 1, found: 1, unnecessary: 0, missed: 1 }, { budget: "0.01", active: true, reviewed: 2, found: 1, unnecessary: 1, missed: 1 }],
      examples: { found: [{ ...historicalDebrief.examples.found[0], day_rank: 1, day_payments: 200 }], unnecessary: [], missed: [{ ...historicalDebrief.examples.missed[0], day_rank: 7, day_payments: 200 }] } };
    const { rerender } = render(<DebriefCapacity debrief={day} words={debriefWords("demo")} />);
    expect(document.querySelectorAll(".squares i[data-rank]")).toHaveLength(200);
    expect(document.querySelector('.squares [data-rank="7"]')).toHaveAttribute("data-k", "missed");
    // Three problems but two known places: no square may be guessed.
    rerender(<DebriefCapacity debrief={{ ...day, totals: { ...day.totals, positives: 3 } }} words={debriefWords("demo")} />);
    expect(document.querySelector(".squares")).toBeNull();
    expect(document.querySelector(".split")).not.toBeNull();
    // Places that disagree with the server's own counts are not drawn either.
    rerender(<DebriefCapacity debrief={{ ...day, budgets: day.budgets.map((budget) => ({ ...budget, found: 0 })) }} words={debriefWords("demo")} />);
    expect(document.querySelector(".squares")).toBeNull();
  });

  it("compares another capacity in words and says the finished review stays as it is", async () => {
    const user = userEvent.setup();
    render(<DebriefCapacity debrief={historicalDebrief} words={debriefWords("historical")} />);
    expect(screen.getByText(/this is the review you finished/i)).toBeInTheDocument();
    await user.click(screen.getByRole("radio", { name: /^5%/ }));
    expect(screen.getByText(/160 more reviews than yours: 33 more labelled frauds found, 127 more unnecessary reviews\..*does not change/i)).toBeInTheDocument();
    await user.click(screen.getByRole("radio", { name: /^0\.5%/ }));
    expect(screen.getByText(/20 fewer reviews than yours: 6 fewer labelled frauds found, 14 fewer unnecessary reviews\./i)).toBeInTheDocument();
  });
});
