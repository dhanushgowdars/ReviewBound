import { FormEvent, useCallback, useEffect, useMemo, useRef, useState } from "react";
import * as api from "./api";
import type { DemoProblem, DemoState } from "./components/demoAction";
import DemoEntry from "./components/DemoEntry";
import type { Finish, NextPayment } from "./components/Dock";
import EntryPage from "./components/EntryPage";
import type { Tally } from "./components/ReplayQueue";
import Workspace from "./components/Workspace";
import { wordsFor } from "./caseWords";
import { later } from "./shell/later";
import { Motion } from "./shell/motion";
import { CaretDown } from "./shell/icons";
import { Link, Router, currentRoute, useRouter, type Route } from "./shell/router";
import { Notice, Shell } from "./shell/Shell";
import type { DataKind } from "./shell/DataLabel";
import { demoSource, historicalSource, type ReviewSource } from "./reviewSource";
import {
  DRAFT_PREFIX, HISTORICAL_DRAFT_PREFIX, clearStartKey, forgetDemoView, newStartKey, readDemoCase, readStartKey, readView,
  rememberDemoCase, rememberDemoView,
} from "./demoStorage";
import type {
  CaseItem, CasePage, DecisionAction, DemoRun, DemoSession, Investigation, NextCase, Replay,
  RunSummaryRecord, WorkflowState,
} from "./types";

// The first load has the start page and the review. The other pages follow a moment later, or when they are opened.
const Debrief = later("Opening the debrief", () => import("./components/Debrief"));
const DebriefClosed = later("Opening the debrief", async () => ({ default: (await import("./components/Debrief")).DebriefClosed }));
const PolicyPage = later("Policy Lab", () => import("./components/PolicyPage"));
const ResearchPage = later("Research", () => import("./components/ResearchPage"));
const TestModeView = later("Test Mode", () => import("./components/TestModeView"));

const PAGE_SIZE = 10;
const PREPARATION_POLL_MS = 1500;
const PREPARATION_POLLS = 40;

interface AdvanceAttempt { replayId: string; expectedCursor: number; targetCursor: number; }
interface MutationAttempt {
  source: ReviewSource; replayId: string; recommendationId: string; key: string; body: string;
}

const pause = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

/** Why a prepared historical run did not open. The demo set-up answers 404 for every run. */
function openProblem(error: unknown): string {
  const status = error instanceof api.ApiError ? error.status : null;
  if (status === 404) return "No prepared run with that ID is available on this server. A public demo server has none. Check the ID, or use the private set-up.";
  if (status === 422) return "That is not a run ID. Check it and try again.";
  if (status === 409) return "That run exists but cannot be opened now. Finish preparing it, then try again.";
  if (status !== null) return "Prepared historical runs are not available on this server right now. Try again in a moment.";
  return "The replay API could not be reached. Check the local API process and try again.";
}

/** Maps a refused or failed demo start to the screen that explains it. */
function startProblem(error: unknown): DemoProblem {
  if (error instanceof api.ApiError) {
    if (error.code === "demo_full") return "full";
    if (error.code === "too_many_starts") return "too_many_starts";
    if (error.code === "run_limit_reached") return "run_limit";
    return "unavailable";
  }
  return isConnectionError(error) ? "offline" : "unavailable";
}

// By name, so a test that replaces the api module still classifies the error.
const isConnectionError = (error: unknown) => error instanceof Error && error.name === "ConnectionError";

const emptyWorkflow = (replayId: string, recommendationId: string): WorkflowState => ({
  replay_id: replayId, recommendation_id: recommendationId, decision: null, reveal: null,
});

export default function App() {
  return <Motion><Router><ReviewBound /></Router></Motion>;
}

/**
 * The review state lives here, above the screens, so another screen can open without closing the review.
 * A late answer moves a person only when they are still on the screen that asked for it.
 */
function ReviewBound() {
  const { route, navigate } = useRouter();
  // The address before D-029. A refresh there still returns to an open demo.
  const [landedOnRoot] = useState(() => window.location.pathname === "/");
  const [testModeAnswers, setTestModeAnswers] = useState(false);
  useEffect(() => { const timer = window.setTimeout(() => { for (const page of [Debrief, DebriefClosed, PolicyPage, ResearchPage]) page.early(); }, 2500); return () => window.clearTimeout(timer); }, []);
  const [replayInput, setReplayInput] = useState(() => localStorage.getItem("reviewbound.replayId") ?? "");
  const [replay, setReplay] = useState<Replay | null>(null);
  const [replayLoading, setReplayLoading] = useState(false);
  const [replayError, setReplayError] = useState<string | null>(null);
  const [replayErrorKind, setReplayErrorKind] = useState<"missing" | "offline" | null>(null);
  const [page, setPage] = useState<CasePage | null>(null);
  const [offset, setOffset] = useState(0);
  const [queueLoading, setQueueLoading] = useState(false);
  const [queueError, setQueueError] = useState<string | null>(null);
  const [refreshSequence, setRefreshSequence] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedCase, setSelectedCase] = useState<CaseItem | null>(null);
  const [caseLoading, setCaseLoading] = useState(false);
  const [caseError, setCaseError] = useState<string | null>(null);
  const [workflow, setWorkflow] = useState<WorkflowState | null>(null);
  const [investigation, setInvestigation] = useState<Investigation | null>(null);
  const [investigationFailed, setInvestigationFailed] = useState(false);
  const [nextCase, setNextCase] = useState<NextCase | null>(null);
  /** Rises when the person opens a case themselves. The view and the focus then follow it. */
  const [visit, setVisit] = useState(0);
  const [workflowError, setWorkflowError] = useState<string | null>(null);
  const [historicalOutcome, setHistoricalOutcome] = useState<0 | 1 | null>(null);
  const [decisionBusy, setDecisionBusy] = useState(false);
  const [decisionError, setDecisionError] = useState<string | null>(null);
  const [decisionUnresolved, setDecisionUnresolved] = useState<"unknown" | "retry-ready" | null>(null);
  const [revealBusy, setRevealBusy] = useState(false);
  const [revealError, setRevealError] = useState<string | null>(null);
  const [revealUnresolved, setRevealUnresolved] = useState<"unknown" | "retry-ready" | null>(null);
  const [advancing, setAdvancing] = useState(false);
  const [advanceError, setAdvanceError] = useState<string | null>(null);
  const [completionConfirmed, setCompletionConfirmed] = useState(false);
  const [completing, setCompleting] = useState(false);
  const [completionError, setCompletionError] = useState<string | null>(null);
  const [runSummary, setRunSummary] = useState<RunSummaryRecord | null>(null);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [summaryRefresh, setSummaryRefresh] = useState(0);
  const [operatorOpen, setOperatorOpen] = useState(false);
  const [demoSession, setDemoSession] = useState<DemoSession | null>(null);
  const [demoCheck, setDemoCheck] = useState<"checking" | "ready" | "unavailable" | "offline">("checking");
  const [demoStart, setDemoStart] = useState<"idle" | "starting" | "preparing">("idle");
  const [demoProblem, setDemoProblem] = useState<DemoProblem | null>(null);
  const [inDemo, setInDemo] = useState(false);
  const [demoConfirmed, setDemoConfirmed] = useState(false);
  const [demoCompleting, setDemoCompleting] = useState(false);
  const [demoCompletionError, setDemoCompletionError] = useState<string | null>(null);
  /** A finished review opened again to read its payments. Nothing can be saved in it. */
  const [looking, setLooking] = useState(false);
  const [startAgainBusy, setStartAgainBusy] = useState(false);
  const [againChecking, setAgainChecking] = useState(false);
  const [startAgainProblem, setStartAgainProblem] = useState<DemoProblem | null>(null);
  const demoRequest = useRef(0), sessionRequest = useRef(0), startLock = useRef(false), restoredRun = useRef<string | null>(null);
  const replayRequest = useRef(0), queueRequest = useRef(0), caseRequest = useRef(0);
  const decisionRequest = useRef(0), revealRequest = useRef(0), advanceRequest = useRef(0);
  const completionRequest = useRef(0);
  const summaryRequest = useRef(0);
  const workspaceRequest = useRef(0), evidenceRequest = useRef(0), openedFirst = useRef<string | null>(null);
  const evidenceControl = useRef<AbortController | null>(null);
  const advanceLock = useRef(false), decisionLock = useRef(false), revealLock = useRef(false);
  const uncertainAdvance = useRef<AdvanceAttempt | null>(null);
  const decisionAttempt = useRef<MutationAttempt | null>(null);
  const revealAttempt = useRef<MutationAttempt | null>(null);

  const clearWorkflow = () => {
    ++decisionRequest.current; ++revealRequest.current;
    decisionLock.current = false; revealLock.current = false;
    decisionAttempt.current = null; revealAttempt.current = null;
    setWorkflow(null); setWorkflowError(null); setHistoricalOutcome(null);
    setDecisionBusy(false); setDecisionError(null); setDecisionUnresolved(null);
    setRevealBusy(false); setRevealError(null); setRevealUnresolved(null);
  };

  const openReplay = async (event: FormEvent) => {
    event.preventDefault();
    const replayId = replayInput.trim();
    if (!replayId) { setReplayError("Enter a prepared replay ID."); return; }
    const workspaceId = ++workspaceRequest.current, from = currentRoute();
    const requestId = ++replayRequest.current;
    ++queueRequest.current; ++caseRequest.current; ++advanceRequest.current;
    ++completionRequest.current; ++summaryRequest.current;
    advanceLock.current = false; uncertainAdvance.current = null; clearWorkflow();
    setInDemo(false); forgetDemoView();
    const controller = new AbortController();
    setReplayLoading(true); setReplayError(null); setReplayErrorKind(null); setAdvanceError(null);
    setReplay(null); setPage(null); setOffset(0); setQueueLoading(false); setQueueError(null);
    setCompletionConfirmed(false); setCompleting(false); setCompletionError(null);
    setRunSummary(null); setSummaryError(null); setLooking(false);
    setNextCase(null); openedFirst.current = null;
    setSelectedId(null); setSelectedCase(null); setCaseLoading(false); setCaseError(null); setAdvancing(false);
    try {
      const recovered = await api.referenceReplay(replayId, controller.signal);
      if (workspaceId !== workspaceRequest.current || requestId !== replayRequest.current) return;
      setReplay(recovered); localStorage.setItem("reviewbound.replayId", recovered.replay_id);
      if (currentRoute() === from) navigate(recovered.replay_state === "completed" ? "debrief" : "practice");
    } catch (error) {
      if (workspaceId === workspaceRequest.current && requestId === replayRequest.current) {
        setReplay(null);
        setReplayErrorKind(error instanceof api.ApiError && [404, 422].includes(error.status) ? "missing" : "offline");
        setReplayError(openProblem(error));
      }
    } finally {
      if (workspaceId === workspaceRequest.current && requestId === replayRequest.current) setReplayLoading(false);
    }
  };

  const demoRun: DemoRun | null = inDemo ? demoSession?.current_run ?? null : null;
  const demoReady = demoRun !== null && demoRun.state !== "preparing";
  const demoContext = demoSession?.context ?? "Synthetic demo: invented payments";
  const source = useMemo<ReviewSource | null>(() => {
    if (inDemo) return demoReady && demoRun ? demoSource(demoRun.replay_id) : null;
    return replay ? historicalSource(replay.replay_id) : null;
  }, [inDemo, demoReady, demoRun?.replay_id, replay?.replay_id]);
  const reviewClosed = inDemo ? demoRun?.state === "completed" : replay?.replay_state === "completed";

  useEffect(() => {
    if (!source) return;
    if (reviewClosed && !looking) { setPage(null); setQueueLoading(false); return; }
    const workspaceId = workspaceRequest.current, requestId = ++queueRequest.current;
    const controller = new AbortController();
    setQueueLoading(true); setQueueError(null);
    source.listCases(PAGE_SIZE, offset, controller.signal)
      .then((result) => {
        if (workspaceId === workspaceRequest.current && requestId === queueRequest.current && result.replay_id === source.runId) setPage(result);
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        if (workspaceId === workspaceRequest.current && requestId === queueRequest.current) setQueueError("The queue could not be loaded.");
      })
      .finally(() => {
        if (workspaceId === workspaceRequest.current && requestId === queueRequest.current) setQueueLoading(false);
      });
    return () => controller.abort();
  }, [source, reviewClosed, looking, replay?.playback_cursor, offset, refreshSequence]);

  useEffect(() => {
    // The workspace shows the saved totals too, where the API has them.
    if (!replay || (route !== "debrief" && route !== "practice") || (reviewClosed && !looking)) return;
    if (route === "practice" && !Object.prototype.hasOwnProperty.call(api, "getRunSummary")) return;
    const workspaceId = workspaceRequest.current, requestId = ++summaryRequest.current;
    const replayId = replay.replay_id, controller = new AbortController();
    setSummaryError(null);
    // The counts beside the queue stay in place while they are read again.
    setRunSummary((current) => (route === "practice" && current?.replay_id === replayId ? current : null));
    api.getRunSummary(replayId, controller.signal)
      .then((result) => {
        if (workspaceId === workspaceRequest.current && requestId === summaryRequest.current
            && result.replay_id === replayId) setRunSummary(result);
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        if (workspaceId === workspaceRequest.current && requestId === summaryRequest.current)
          setSummaryError("The saved totals did not load.");
      });
    return () => { controller.abort(); ++summaryRequest.current; };
  }, [route, replay?.replay_id, replay?.playback_cursor, replay?.replay_state, looking, summaryRefresh]);

  /**
   * Reads the evidence around a case: the brief, the behaviour, the checks and its history. The case works
   * without it, so a failure is shown inside the evidence and never stops a decision.
   */
  const loadEvidence = async (current: ReviewSource, recommendationId: string) => {
    const requestId = ++evidenceRequest.current, caseId = caseRequest.current, workspaceId = workspaceRequest.current;
    const owns = () => requestId === evidenceRequest.current && caseId === caseRequest.current && workspaceId === workspaceRequest.current;
    evidenceControl.current?.abort();
    const control = evidenceControl.current = new AbortController();
    setInvestigationFailed(false);
    try {
      const evidence = await current.getInvestigation(recommendationId, control.signal);
      if (owns() && evidence.recommendation_id === recommendationId) setInvestigation(evidence);
    } catch {
      if (owns()) setInvestigationFailed(true);
    }
  };

  const selectCase = useCallback((recommendationId: string) => {
    if (!source) return;
    const workspaceId = workspaceRequest.current, replayId = source.runId, current = source;
    if (current.kind === "demo") rememberDemoCase(recommendationId);
    const requestId = ++caseRequest.current;
    clearWorkflow(); evidenceControl.current?.abort();
    const controller = new AbortController();
    const ownsCase = () => workspaceId === workspaceRequest.current && requestId === caseRequest.current;
    setSelectedId(recommendationId); setSelectedCase(null); setCaseLoading(true); setCaseError(null);
    setInvestigation(null); setInvestigationFailed(false);
    void (async () => {
      let caseLoaded = false, stateLoaded = false;
      try {
        const result = await current.getCase(recommendationId, controller.signal);
        if (!ownsCase() || result.replay_id !== replayId || result.recommendation_id !== recommendationId) return;
        caseLoaded = true; setSelectedCase(result); setCaseLoading(false);
        void loadEvidence(current, recommendationId);
        if (current.kind === "historical" && !Object.prototype.hasOwnProperty.call(api, "getWorkflowState")) {
          setWorkflow(emptyWorkflow(replayId, recommendationId)); return;
        }
        const recovered = await current.getWorkflowState(recommendationId, controller.signal);
        if (!ownsCase() || recovered.replay_id !== replayId || recovered.recommendation_id !== recommendationId) return;
        stateLoaded = true; setWorkflow(recovered);
        if (recovered.reveal) {
          const outcome = await current.getRevealedOutcome(recommendationId, controller.signal);
          if (!ownsCase() || outcome.receipt.replay_id !== replayId || outcome.receipt.recommendation_id !== recommendationId) return;
          setHistoricalOutcome(outcome.outcome);
        }
      } catch (error) {
        if (error instanceof DOMException && error.name === "AbortError") return;
        if (ownsCase()) {
          if (stateLoaded) setWorkflowError("Your decision and the reveal are on record.");
          else if (caseLoaded) setWorkflowError("Nothing can be saved until it is known what is already on record.");
          else setCaseError("Its details could not be read from the server.");
          if (current.kind === "demo") void demoRefused(error);
        }
      } finally {
        if (ownsCase()) setCaseLoading(false);
      }
    })();
  }, [source]);

  /** A person opens a case. A case that is already open keeps its unsaved work, and only comes into view. */
  const openCase = (recommendationId: string) => {
    setVisit((value) => value + 1);
    if (recommendationId !== selectedId || caseError) selectCase(recommendationId);
  };

  /**
   * Opens a finished review to read one of its payments. The debrief knows the payment, not its page, so
   * the page is found by halving: the queue is ordered by day, then by rank.
   */
  const lookAt = (place?: { recommendation_id: string | null; relative_day: number; daily_rank: number | null }) => {
    setLooking(true);
    if (place?.recommendation_id) {
      openCase(place.recommendation_id);
      if (source?.kind === "historical") void showPageOf(source, { day: place.relative_day, rank: place.daily_rank ?? 1 });
    }
    navigate("practice");
  };

  const showPageOf = async (current: ReviewSource, place: { day: number; rank: number }) => {
    const workspaceId = workspaceRequest.current, caseId = caseRequest.current;
    let low = 0, high = Number.POSITIVE_INFINITY, at = 0;
    try {
      while (low < high) {
        const answer = await current.listCases(PAGE_SIZE, at * PAGE_SIZE), first = answer.items[0], last = answer.items.at(-1);
        if (workspaceId !== workspaceRequest.current || caseId !== caseRequest.current) return;
        const order = (item: CaseItem) => item.relative_day - place.day || item.daily_rank - place.rank;
        if (!first || !last) return;
        high = Math.min(high, Math.ceil(answer.total / PAGE_SIZE) - 1);
        if (order(first) <= 0 && order(last) >= 0) { setOffset(at * PAGE_SIZE); return; }
        if (order(first) > 0) high = at - 1; else low = at + 1;
        at = Math.floor((low + high) / 2);
      }
      if (low === high) setOffset(low * PAGE_SIZE);
    } catch { /* The payment is open. Only its page in the queue is not known. */ }
  };

  /** The next undecided case can be on another page of the queue, so the page follows it. */
  const openPlace = (next: NextCase) => {
    if (!next.recommendation_id || !next.queue_position) return;
    setOffset(Math.floor((next.queue_position - 1) / PAGE_SIZE) * PAGE_SIZE);
    selectCase(next.recommendation_id);
  };

  // The next case comes from the server, in queue order over every page. The first one opens by itself.
  useEffect(() => {
    const client = source?.kind === "demo" ? "getDemoNextCase" : "getNextCase";
    if (!source || reviewClosed || route !== "practice" || !Object.prototype.hasOwnProperty.call(api, client)) { setNextCase(null); return; }
    const controller = new AbortController(), workspaceId = workspaceRequest.current;
    source.getNextCase(selectedId, controller.signal)
      .then((next) => {
        if (controller.signal.aborted || workspaceId !== workspaceRequest.current || next.replay_id !== source.runId) return;
        setNextCase(next);
        const first = openedFirst.current !== source.runId;
        openedFirst.current = source.runId;
        if (first && !selectedId) openPlace(next);
      })
      .catch(() => { if (!controller.signal.aborted) setNextCase(null); });
    return () => controller.abort();
  }, [source, reviewClosed, route, selectedId, refreshSequence, replay?.playback_cursor]);

  const ownsMutation = (workspaceId: number, caseId: number, requestId: number, requestRef: { current: number }) => (
    workspaceId === workspaceRequest.current && caseId === caseRequest.current && requestId === requestRef.current
  );

  /** Either way the saved state decides, so the next step is the same check. */
  const lostOrRefused = (error: unknown) => (error instanceof api.ApiError
    ? "The server did not accept it. It may already be saved from another tab. Check what is saved."
    : "The answer from the server was lost. Check what is saved before you send it again.");

  /** Another tab can have ended the review. Then nothing more can be saved, and the debrief is the way on. */
  const recheckRun = async (attempt: MutationAttempt) => {
    if (attempt.source.kind === "demo") return refreshDemoRun(attempt.replayId);
    const workspaceId = workspaceRequest.current;
    try {
      const current = await api.referenceReplay(attempt.replayId);
      if (workspaceId === workspaceRequest.current && current?.replay_id === attempt.replayId && current.replay_state === "completed") setReplay(current);
    } catch { /* The form still offers the check and the same decision. */ }
  };

  const performDecision = async (attempt: MutationAttempt) => {
    if (decisionLock.current) return;
    const workspaceId = workspaceRequest.current, caseId = caseRequest.current;
    const requestId = ++decisionRequest.current;
    decisionLock.current = true; setDecisionBusy(true); setDecisionError(null);
    try {
      const saved = await attempt.source.saveDecision(attempt.recommendationId, attempt.body, attempt.key);
      if (!ownsMutation(workspaceId, caseId, requestId, decisionRequest)
          || saved.replay_id !== attempt.replayId || saved.recommendation_id !== attempt.recommendationId) return;
      setWorkflow((current) => ({ ...(current ?? emptyWorkflow(attempt.replayId, attempt.recommendationId)), decision: saved }));
      setRefreshSequence((value) => value + 1); setSummaryRefresh((value) => value + 1);
      decisionAttempt.current = null; setDecisionUnresolved(null);
      void loadEvidence(attempt.source, attempt.recommendationId);
      if (attempt.source.kind === "demo") void refreshDemoRun(attempt.replayId);
    } catch (error) {
      if (ownsMutation(workspaceId, caseId, requestId, decisionRequest)) {
        setDecisionUnresolved("unknown");
        setDecisionError(lostOrRefused(error));
        // An ended session or a replaced run is a fact, not a doubt: the page says it at once.
        if (attempt.source.kind === "demo") void demoRefused(error);
      }
    } finally {
      if (ownsMutation(workspaceId, caseId, requestId, decisionRequest)) {
        decisionLock.current = false; setDecisionBusy(false);
      }
    }
  };

  const submitDecision = (input: { action: DecisionAction; reason: string }) => {
    if (!source || !selectedCase || workflow?.decision || decisionAttempt.current) return;
    const attempt = { source, replayId: source.runId, recommendationId: selectedCase.recommendation_id,
      key: crypto.randomUUID(), body: source.decisionBody(input) };
    decisionAttempt.current = attempt; void performDecision(attempt);
  };

  const recoverDecision = async () => {
    const attempt = decisionAttempt.current;
    if (!attempt || decisionLock.current) return;
    const workspaceId = workspaceRequest.current, caseId = caseRequest.current;
    const requestId = ++decisionRequest.current;
    decisionLock.current = true; setDecisionBusy(true); setDecisionError(null);
    try {
      const recovered = await attempt.source.getWorkflowState(attempt.recommendationId);
      if (!ownsMutation(workspaceId, caseId, requestId, decisionRequest)) return;
      setWorkflow(recovered);
      if (recovered.decision) {
        decisionAttempt.current = null; setDecisionUnresolved(null);
        setRefreshSequence((value) => value + 1); setSummaryRefresh((value) => value + 1);
        void loadEvidence(attempt.source, attempt.recommendationId);
        if (attempt.source.kind === "demo") void refreshDemoRun(attempt.replayId);
      }
      else {
        setDecisionUnresolved("retry-ready");
        setDecisionError("The server has no decision for this payment. You can send the same one again.");
        void recheckRun(attempt);
      }
    } catch (error) {
      if (ownsMutation(workspaceId, caseId, requestId, decisionRequest)) {
        setDecisionUnresolved("unknown"); setDecisionError("The check did not get an answer, so it is still not known. Try the check again.");
        if (attempt.source.kind === "demo") void demoRefused(error);
      }
    } finally {
      if (ownsMutation(workspaceId, caseId, requestId, decisionRequest)) {
        decisionLock.current = false; setDecisionBusy(false);
      }
    }
  };

  const performReveal = async (attempt: MutationAttempt) => {
    if (revealLock.current) return;
    const workspaceId = workspaceRequest.current, caseId = caseRequest.current;
    const requestId = ++revealRequest.current;
    revealLock.current = true; setRevealBusy(true); setRevealError(null);
    try {
      const saved = await attempt.source.revealOutcome(attempt.recommendationId, attempt.body, attempt.key);
      if (!ownsMutation(workspaceId, caseId, requestId, revealRequest)
          || saved.receipt.replay_id !== attempt.replayId || saved.receipt.recommendation_id !== attempt.recommendationId) return;
      setWorkflow((current) => ({ ...(current ?? emptyWorkflow(attempt.replayId, attempt.recommendationId)), reveal: saved.receipt }));
      setRefreshSequence((value) => value + 1); setSummaryRefresh((value) => value + 1);
      setHistoricalOutcome(saved.outcome); revealAttempt.current = null; setRevealUnresolved(null);
      void loadEvidence(attempt.source, attempt.recommendationId);
      if (attempt.source.kind === "demo") void refreshDemoRun(attempt.replayId);
    } catch (error) {
      if (ownsMutation(workspaceId, caseId, requestId, revealRequest)) {
        setRevealUnresolved("unknown"); setRevealError(lostOrRefused(error));
        if (attempt.source.kind === "demo") void demoRefused(error);
      }
    } finally {
      if (ownsMutation(workspaceId, caseId, requestId, revealRequest)) {
        revealLock.current = false; setRevealBusy(false);
      }
    }
  };

  const submitReveal = () => {
    if (!source || !selectedCase || !workflow?.decision || workflow.reveal || revealAttempt.current) return;
    const attempt = { source, replayId: source.runId, recommendationId: selectedCase.recommendation_id,
      key: crypto.randomUUID(), body: source.revealBody() };
    revealAttempt.current = attempt; void performReveal(attempt);
  };

  const recoverReveal = async () => {
    const attempt = revealAttempt.current;
    if (!attempt || revealLock.current) return;
    const workspaceId = workspaceRequest.current, caseId = caseRequest.current;
    const requestId = ++revealRequest.current;
    revealLock.current = true; setRevealBusy(true); setRevealError(null);
    try {
      const recovered = await attempt.source.getWorkflowState(attempt.recommendationId);
      if (!ownsMutation(workspaceId, caseId, requestId, revealRequest)) return;
      setWorkflow(recovered);
      if (recovered.reveal) {
        const outcome = await attempt.source.getRevealedOutcome(attempt.recommendationId);
        if (!ownsMutation(workspaceId, caseId, requestId, revealRequest)) return;
        setHistoricalOutcome(outcome.outcome); revealAttempt.current = null; setRevealUnresolved(null);
        setRefreshSequence((value) => value + 1); setSummaryRefresh((value) => value + 1);
        void loadEvidence(attempt.source, attempt.recommendationId);
        if (attempt.source.kind === "demo") void refreshDemoRun(attempt.replayId);
      } else {
        setRevealUnresolved("retry-ready");
        setRevealError("The server has no reveal for this payment. You can send the same one again.");
      }
    } catch (error) {
      if (ownsMutation(workspaceId, caseId, requestId, revealRequest)) {
        setRevealUnresolved("unknown"); setRevealError("The check did not get an answer, so it is still not known. Try the check again.");
        if (attempt.source.kind === "demo") void demoRefused(error);
      }
    } finally {
      if (ownsMutation(workspaceId, caseId, requestId, revealRequest)) {
        revealLock.current = false; setRevealBusy(false);
      }
    }
  };

  const advance = async () => {
    if (!replay || advanceLock.current) return;
    const workspaceId = workspaceRequest.current, requestId = ++advanceRequest.current;
    advanceLock.current = true; setAdvancing(true); setAdvanceError(null);
    const currentReplay = replay;
    const ownsRequest = () => workspaceId === workspaceRequest.current && requestId === advanceRequest.current;
    try {
      const unresolved = uncertainAdvance.current;
      if (unresolved?.replayId === currentReplay.replay_id) {
        try {
          const durable = await api.referenceReplay(currentReplay.replay_id, new AbortController().signal);
          if (ownsRequest() && durable.replay_id === currentReplay.replay_id) {
            uncertainAdvance.current = null; setReplay(durable); setAdvanceError(null);
          }
        } catch { if (ownsRequest()) setAdvanceError("The saved position could not be read, so it is still not known whether the last payment was played."); }
        return;
      }
      const attempt = { replayId: currentReplay.replay_id, expectedCursor: currentReplay.playback_cursor,
        targetCursor: currentReplay.playback_cursor + 1 };
      const acknowledged = await api.advanceReplay(attempt.replayId, attempt.expectedCursor, attempt.targetCursor);
      if (ownsRequest() && acknowledged.replay_id === currentReplay.replay_id) {
        uncertainAdvance.current = null; setReplay(acknowledged);
      }
    } catch (error) {
      if (!ownsRequest()) return;
      const attempt = { replayId: currentReplay.replay_id, expectedCursor: currentReplay.playback_cursor,
        targetCursor: currentReplay.playback_cursor + 1 };
      if (error instanceof api.ApiError && error.status === 409) {
        uncertainAdvance.current = attempt;
        try {
          const durable = await api.referenceReplay(currentReplay.replay_id, new AbortController().signal);
          if (ownsRequest() && durable.replay_id === currentReplay.replay_id) {
            uncertainAdvance.current = null; setReplay(durable);
          }
        } catch { if (ownsRequest()) setAdvanceError("The saved position could not be read. Check it before playing another payment."); }
      } else {
        uncertainAdvance.current = attempt;
        setAdvanceError("The answer was lost. Check the saved position before playing another payment.");
      }
    } finally {
      if (ownsRequest()) { advanceLock.current = false; setAdvancing(false); }
    }
  };

  /** A finished review opens its debrief. */
  const showDebrief = () => { if (currentRoute() === "practice") navigate("debrief"); };

  const completePeriod = async () => {
    if (!replay || replay.replay_state !== "active" || !completionConfirmed
        || replay.playback_cursor !== replay.expected_event_count || completing) return;
    const workspaceId = workspaceRequest.current, requestId = ++completionRequest.current;
    const replayId = replay.replay_id;
    setCompleting(true); setCompletionError(null);
    try {
      const completed = await api.completeReplay(replayId);
      if (workspaceId === workspaceRequest.current && requestId === completionRequest.current
          && completed.replay_id === replayId) { setReplay(completed); showDebrief(); }
    } catch {
      if (workspaceId !== workspaceRequest.current || requestId !== completionRequest.current) return;
      try {
        const durable = await api.referenceReplay(replayId, new AbortController().signal);
        if (workspaceId !== workspaceRequest.current || requestId !== completionRequest.current
            || durable.replay_id !== replayId) return;
        if (durable.replay_state === "completed") { setReplay(durable); showDebrief(); }
        else setCompletionError("The review was not ended. Confirm again when you are ready.");
      } catch {
        if (workspaceId === workspaceRequest.current && requestId === completionRequest.current)
          setCompletionError("Could not tell whether the review ended. Open the run again to check.");
      }
    } finally {
      if (workspaceId === workspaceRequest.current && requestId === completionRequest.current)
        setCompleting(false);
    }
  };

  const changePage = (nextOffset: number) => {
    ++queueRequest.current; ++caseRequest.current; clearWorkflow();
    setPage(null); setQueueLoading(true); setQueueError(null);
    setSelectedId(null); setSelectedCase(null); setCaseLoading(false); setCaseError(null); setOffset(nextOffset);
    // The page can already be on its way, so it is always asked for again. A chosen page also ends the first opening.
    setRefreshSequence((value) => value + 1);
    if (source) openedFirst.current = source.runId;
  };

  const resetReview = () => {
    ++workspaceRequest.current; ++replayRequest.current; ++queueRequest.current; ++caseRequest.current;
    ++advanceRequest.current; ++completionRequest.current; ++summaryRequest.current;
    advanceLock.current = false; uncertainAdvance.current = null; clearWorkflow();
    setReplay(null); setReplayLoading(false); setReplayError(null); setReplayErrorKind(null);
    setPage(null); setOffset(0); setQueueLoading(false); setQueueError(null);
    setSelectedId(null); setSelectedCase(null); setCaseLoading(false); setCaseError(null);
    setAdvancing(false); setAdvanceError(null); setCompletionConfirmed(false); setCompletionError(null);
    setRunSummary(null); setSummaryError(null); setLooking(false);
    setNextCase(null); openedFirst.current = null;
    setDemoConfirmed(false); setDemoCompleting(false); setDemoCompletionError(null);
    setStartAgainProblem(null);
  };

  const openRun = (session: DemoSession, from: Route | null) => {
    if (currentRoute() === from) navigate(session.current_run?.state === "completed" ? "debrief" : "practice");
  };

  const enterDemo = (session: DemoSession) => {
    sessionRequest.current += 1; // A session read that is still on its way must not replace this one.
    resetReview(); restoredRun.current = null;
    setDemoSession(session); setDemoProblem(null); setInDemo(true); rememberDemoView();
  };

  const leaveDemo = () => {
    resetReview(); setInDemo(false); forgetDemoView();
    const at = currentRoute();
    if (at === "practice" || at === "debrief") navigate("entry");
  };

  /** Reads the visitor's session. `quiet` keeps the entry screen as it is while reading. */
  const loadDemoSession = useCallback(async (signal?: AbortSignal, quiet = false): Promise<DemoSession | null> => {
    const requestId = ++sessionRequest.current;
    if (!quiet) setDemoCheck("checking");
    try {
      if (!Object.prototype.hasOwnProperty.call(api, "getDemoSession")) throw new api.ApiError(503, "demo_unavailable");
      const session = await api.getDemoSession(signal);
      if (!session || typeof session !== "object" || !("status" in session)) throw new api.ApiError(503, "demo_unavailable");
      if (requestId !== sessionRequest.current) return session;
      setDemoSession(session); setDemoCheck("ready");
      return session;
    } catch (error) {
      if (error instanceof DOMException && error.name === "AbortError") return null;
      if (requestId === sessionRequest.current && !quiet) {
        const offline = isConnectionError(error);
        setDemoCheck(offline ? "offline" : "unavailable");
        if (!offline) setOperatorOpen(true);
      }
      return null;
    }
  }, []);

  /** Handles a refusal on a demo run route: an ended session, or a run that is gone. */
  const demoRefused = async (error: unknown) => {
    if (!(error instanceof api.ApiError)) return;
    if (error.status === 401) { leaveDemo(); await loadDemoSession(); return; }
    if (error.code === "not_found" || error.code === "run_superseded") {
      const session = await loadDemoSession(undefined, true);
      if (session?.status === "active" && session.current_run && session.current_run.state !== "preparing") enterDemo(session);
      else leaveDemo();
    }
  };

  const refreshDemoRun = async (runId: string) => {
    try {
      const run = await api.getDemoRun(runId);
      setDemoSession((current) => current?.current_run?.replay_id === run.replay_id ? { ...current, current_run: run } : current);
    } catch (error) { await demoRefused(error); }
  };

  const startWithKey = async (): Promise<DemoSession> => {
    try {
      return await api.startDemo(readStartKey() ?? newStartKey());
    } catch (error) {
      // A key already used up: make a new one and try once more.
      if (error instanceof api.ApiError && error.code === "start_key_used") return api.startDemo(newStartKey());
      if (error instanceof api.ApiError && error.code === "run_preparing") {
        await pause(PREPARATION_POLL_MS);
        return api.startDemo(readStartKey() ?? newStartKey());
      }
      throw error;
    }
  };

  /** Waits while another click of this visitor prepares the run. Start is repeated rarely, as it is rate limited. */
  const finishPreparation = async (first: DemoSession, owns: () => boolean): Promise<DemoSession | null> => {
    let session = first;
    for (let poll = 1; session.current_run?.state === "preparing" || !session.current_run; poll += 1) {
      if (!owns() || poll > PREPARATION_POLLS) return owns() ? session : null;
      setDemoSession(session); setDemoStart("preparing");
      await pause(PREPARATION_POLL_MS);
      const read = poll % 10 === 0 ? null : await loadDemoSession(undefined, true);
      session = read?.current_run ? read : await startWithKey();
    }
    return owns() ? session : null;
  };

  const startDemo = async () => {
    if (startLock.current) return;
    startLock.current = true;
    sessionRequest.current += 1;
    const requestId = ++demoRequest.current, workspaceId = workspaceRequest.current, from = currentRoute();
    const owns = () => requestId === demoRequest.current;
    setDemoProblem(null); setDemoStart("starting");
    try {
      const session = await finishPreparation(await startWithKey(), owns);
      if (!session || !owns()) return;
      if (!session.current_run || session.current_run.state === "preparing") {
        setDemoSession(session); setDemoProblem("unavailable"); return;
      }
      clearStartKey(); setDemoCheck("ready");
      // Another review was opened meanwhile: keep it, and offer this run on the start page.
      if (workspaceId !== workspaceRequest.current) { setDemoSession(session); return; }
      enterDemo(session); openRun(session, from);
    } catch (error) {
      if (owns()) setDemoProblem(startProblem(error));
    } finally {
      if (owns()) setDemoStart("idle");
      startLock.current = false;
    }
  };

  const resumeDemo = () => {
    const run = demoSession?.current_run;
    // Already open in this tab: going back to it keeps the case and anything not yet confirmed.
    if (inDemo && demoSession && demoReady) { openRun(demoSession, currentRoute()); return; }
    if (demoSession?.status === "active" && run && run.state !== "preparing") { enterDemo(demoSession); openRun(demoSession, currentRoute()); }
    else void startDemo();
  };

  useEffect(() => {
    const controller = new AbortController();
    void loadDemoSession(controller.signal).then((session) => {
      if (controller.signal.aborted || !session || readView() !== "demo") return;
      if (session.status === "active" && session.current_run) {
        if (session.current_run.state === "preparing") void startDemo();
        else { enterDemo(session); if (landedOnRoot) openRun(session, "entry"); }
      } else forgetDemoView();
    });
    return () => controller.abort();
  }, [loadDemoSession]);

  // Another tab may have started, decided or finished meanwhile. An open review here is never replaced.
  useEffect(() => {
    if (route !== "entry" || inDemo || demoCheck !== "ready") return;
    const reread = () => {
      if (document.visibilityState === "visible" && !startLock.current) void loadDemoSession(undefined, true);
    };
    document.addEventListener("visibilitychange", reread);
    window.addEventListener("focus", reread);
    return () => { document.removeEventListener("visibilitychange", reread); window.removeEventListener("focus", reread); };
  }, [route, inDemo, demoCheck, loadDemoSession]);

  // Test Mode is outside the main menu and appears only where the API serves it.
  useEffect(() => {
    if (!Object.prototype.hasOwnProperty.call(api, "listTestModeEvidence")) return;
    const controller = new AbortController();
    void (async () => {
      try {
        const answer = await api.listTestModeEvidence(1, 0, controller.signal);
        if (Array.isArray(answer?.items)) setTestModeAnswers(true);
      } catch { /* Not served here: no link. The address still explains itself. */ }
    })();
    return () => controller.abort();
  }, []);

  // A refresh returns to the case that was open.
  useEffect(() => {
    if (!source || source.kind !== "demo" || restoredRun.current === source.runId) return;
    restoredRun.current = source.runId;
    const saved = readDemoCase();
    if (saved && demoRun?.cases.some((item) => item.recommendation_id === saved)) openCase(saved);
  }, [source, selectCase]);

  const checkAgain = async () => { setAgainChecking(true); await loadDemoSession(undefined, true); setAgainChecking(false); };

  const completeDemo = async () => {
    if (!demoRun || demoRun.state !== "ready_to_complete" || !demoConfirmed || demoCompleting) return;
    const runId = demoRun.replay_id, workspaceId = workspaceRequest.current;
    // Someone who has left this review stays where they are.
    const finished = () => { if (workspaceId === workspaceRequest.current) showDebrief(); };
    const place = (run: DemoRun) => setDemoSession((current) => (
      current?.current_run?.replay_id === runId ? { ...current, current_run: run } : current));
    setDemoCompleting(true); setDemoCompletionError(null); setAgainChecking(true);
    try {
      place(await api.completeDemoRun(runId)); finished();
    } catch (error) {
      await demoRefused(error);
      try {
        const run = await api.getDemoRun(runId);
        place(run);
        if (run.state === "completed") finished();
        else setDemoCompletionError("The review was not finished. Confirm again when you are ready.");
      } catch {
        setDemoCompletionError("Could not tell whether the review finished. Refresh the page to check.");
      }
    } finally {
      setDemoCompleting(false);
    }
    // Finishing changes whether this session may start again.
    await checkAgain();
  };

  const startAgain = async () => {
    if (!demoRun || demoRun.state !== "completed" || startAgainBusy) return;
    const afterRun = demoRun.replay_id;
    const requestId = ++demoRequest.current, workspaceId = workspaceRequest.current, from = currentRoute();
    const owns = () => requestId === demoRequest.current;
    setStartAgainBusy(true); setStartAgainProblem(null);
    try {
      const session = await finishPreparation(await api.startDemoAgain(afterRun), owns);
      if (!session || !owns()) return;
      setDemoStart("idle");
      if (!session.current_run || session.current_run.state === "preparing") { setStartAgainProblem("unavailable"); return; }
      // They left while the run was being made: it waits on the start page.
      if (workspaceId !== workspaceRequest.current) { setDemoSession(session); return; }
      forgetDemoView(); enterDemo(session); openRun(session, from);
    } catch (error) {
      if (!owns()) return;
      setDemoStart("idle");
      if (error instanceof api.ApiError && error.status === 401) { await demoRefused(error); return; }
      setStartAgainProblem(startProblem(error));
    } finally {
      if (owns()) setStartAgainBusy(false);
    }
  };

  const operatorForm = <form className={replay ? "run-form" : "operator-form"} onSubmit={openReplay}>
    <label htmlFor="replay-id">Prepared replay ID</label>
    <div><input id="replay-id" value={replayInput} onChange={(event) => setReplayInput(event.target.value)} autoComplete="off" placeholder="Known prepared replay ID" /><button type="submit" disabled={replayLoading}>{replayLoading ? "Loading replay…" : replay ? "Change run" : "Open prepared run"}</button></div>
    {replayError && <p role="alert" className="inline-error">{replayError}</p>}
    {!replay && replayErrorKind === "missing" && <button type="button" className="quiet-button" onClick={() => document.getElementById("replay-id")?.focus()}>Edit replay ID</button>}
  </form>;

  const kind: DataKind = route === "policy" ? "mixed" : route === "research" ? "research" : route === "test-mode" ? "test-mode"
    : !inDemo && replay ? "historical" : "synthetic";
  const caseItem = selectedCase, evidence = caseItem && investigation?.recommendation_id === caseItem.recommendation_id ? investigation : null;
  const tally: Tally | null = demoRun ? { selected: demoRun.released_cases, decided: demoRun.decisions_recorded, revealed: demoRun.outcomes_revealed }
    : runSummary && replay && runSummary.replay_id === replay.replay_id
      ? { selected: runSummary.released_cases, decided: runSummary.decisions_recorded, revealed: runSummary.outcomes_revealed } : null;

  const workspace = (finish: Finish | null) => {
    if (!source) return null;
    const words = wordsFor(source.kind), waitsNext = nextCase && !nextCase.none_left && nextCase.recommendation_id !== selectedId ? nextCase : null;
    const goNext = () => { if (waitsNext) { setVisit((value) => value + 1); openPlace(waitsNext); } };
    const next: NextPayment | null = waitsNext && { item: page?.items.find((item) => item.recommendation_id === waitsNext.recommendation_id) ?? null,
      position: waitsNext.queue_position ?? 0, undecided: waitsNext.undecided_cases, onOpen: goNext };
    // Every released payment is decided, and the run has more to play.
    const caughtUp = source.kind === "historical" && !finish && nextCase !== null && nextCase.none_left && nextCase.released_cases > 0;
    const listed = page?.items.find((item) => item.recommendation_id === selectedId);
    return <Workspace kind={kind} sourceName={source.kind === "demo" ? demoContext : undefined}
      queue={{
        replay: source.kind === "demo" || reviewClosed ? null : replay, words, tally, page, loading: queueLoading, error: queueError, selectedId,
        subtitle: demoRun ? `${page?.items[0] ? `Day ${page.items[0].relative_day}, run` : "Run"} ${demoRun.run_number}` : replay ? `Days ${replay.declared_start_day} to ${replay.declared_end_day}, ${replay.replay_kind === "smoke" ? "sample run" : "full run"}` : "",
        payments: demoRun?.payments ?? null,
        // The open case is known first here, before the queue is read again.
        stateOf: (item) => {
          const open = item.recommendation_id === selectedId ? workflow : null;
          return open?.reveal || item.outcome_revealed ? "open" : open?.decision || item.decision_saved ? "done" : "todo";
        },
        next: waitsNext && { position: waitsNext.queue_position ?? 0, undecided: waitsNext.undecided_cases }, onNext: goNext,
        advancing, advanceError, onAdvance: () => void advance(), onRefresh: () => setRefreshSequence((value) => value + 1), onSelect: openCase, onPage: changePage,
        leave: <>{reviewClosed && <Link to="debrief" className="textlink">Back to the debrief</Link>}
          {source.kind === "demo" && <button type="button" className="textlink" onClick={leaveDemo}>Back to start</button>}</>,
        children: source.kind === "historical" && <details><summary><span>Open another run</span><CaretDown size={13} weight="bold" aria-hidden="true" /></summary>{operatorForm}</details>,
      }}
      evidence={{
        item: caseItem, loading: caseLoading, error: caseError, words, workflow, investigation: evidence, investigationFailed, visit,
        dayTotal: demoRun?.payments ?? null, caughtUp, onRetry: () => { if (selectedId) selectCase(selectedId); },
        onRetryInvestigation: () => { if (selectedId) void loadEvidence(source, selectedId); },
      }}
      dock={{
        words, caseId: caseItem || caseLoading ? selectedId : null, workflow, knownDecided: Boolean(listed?.decision_saved), workflowError,
        onReload: () => { if (selectedId) selectCase(selectedId); }, outcome: historicalOutcome,
        draftKey: `${source.kind === "demo" ? DRAFT_PREFIX : HISTORICAL_DRAFT_PREFIX}${selectedId}`,
        decisionBusy, decisionError, decisionUnresolved, onDecision: submitDecision, onDecisionRecover: () => void recoverDecision(),
        onDecisionRetry: () => { if (decisionAttempt.current) void performDecision(decisionAttempt.current); },
        revealBusy, revealError, revealUnresolved, onReveal: submitReveal, onRevealRecover: () => void recoverReveal(),
        onRevealRetry: () => { if (revealAttempt.current) void performReveal(revealAttempt.current); },
        next, finish, caughtUp, closed: reviewClosed,
      }} />;
  };

  const demoState: DemoState = { check: demoCheck, session: demoSession, start: demoStart, problem: demoProblem };
  const retryDemo = () => { setDemoProblem(null); void loadDemoSession(); };

  const historicalWay = <>
    <details className="operator-section" id="historical" open={operatorOpen} onToggle={(event) => setOperatorOpen(event.currentTarget.open)}>
      <summary>Open a prepared historical run</summary>
      <p className="helper">For a private set-up that holds prepared runs. The payments come from the public, anonymised dataset. A0, a research baseline that did not meet the acceptance limits, ranked them before the run was opened. Nothing here is a live prediction.</p>
      {replay && !inDemo && <p className="helper">A historical run is open now. <Link to={replay.replay_state === "completed" ? "debrief" : "practice"}>Go back to it</Link></p>}
      {operatorForm}
    </details>
    {replayLoading && !replay && <p role="status" className="workspace-state">Loading replay…</p>}
  </>;

  const ways = <><DemoEntry {...demoState} onStart={resumeDemo} onRetry={retryDemo} />{historicalWay}</>;

  const nothingOpen = <Notice title={demoCheck === "checking" ? "Looking for your review" : "No review is open"}
    text="Start the demo with invented payments, or open a prepared historical run.">{ways}</Notice>;

  const finished = <Notice title="This review is finished" text="No more decisions or reveals can be saved. The debrief shows what you recorded and what the review list missed.">
    <Link to="debrief" className="button primary">Open the debrief</Link>
    <button type="button" className="quiet-button" onClick={() => setLooking(true)}>Look through the reviewed payments</button>
  </Notice>;

  const demoFinish: Finish | null = demoRun?.state === "ready_to_complete" ? {
    title: demoRun.released_cases === 2 ? "Both payments are reviewed" : "Every payment is reviewed",
    text: `Finishing ends this run and opens the debrief for all ${demoRun.payments.toLocaleString()} payments. What you saved stays, and nothing more can be saved.`,
    early: false,
    confirm: "I am ready to finish this review", button: "Finish the review", busyText: "Finishing the review", confirmed: demoConfirmed, busy: demoCompleting,
    error: demoCompletionError, onConfirm: setDemoConfirmed, onFinish: () => void completeDemo(),
  } : null;
  const waitingCases = tally ? tally.selected - tally.decided : 0;
  const replayFinish: Finish | null = replay && replay.playback_cursor === replay.expected_event_count ? {
    title: "End this review",
    text: `Every payment is played. Ending cannot be undone. It closes all decisions and reveals, then opens the debrief.${
      waitingCases > 0 ? ` ${waitingCases.toLocaleString()} ${waitingCases === 1 ? "payment has" : "payments have"} no decision yet.` : ""}`,
    // Folded until the counts are known, so it never closes under someone’s pointer.
    early: !tally || waitingCases > 0,
    confirm: "I confirm that this review is ending", button: "End the review", busyText: "Ending the review", confirmed: completionConfirmed, busy: completing,
    error: completionError, onConfirm: setCompletionConfirmed, onFinish: () => void completePeriod(),
  } : null;

  const practicePage = demoRun && source && inDemo ? (reviewClosed && !looking ? finished : workspace(demoFinish))
    : !replay ? nothingOpen : reviewClosed ? (looking ? workspace(null) : finished) : workspace(replayFinish);

  const back = <button type="button" className="quiet-button demo-leave" onClick={leaveDemo}>Back to start</button>;
  const debriefPage = !source || !(demoRun || replay) ? nothingOpen : reviewClosed
    ? <Debrief key={source.runId} source={source} run={demoRun} replay={inDemo ? null : replay} onOpen={lookAt} onBrowse={() => lookAt()}
      onRefused={(error) => { if (source.kind === "demo") void demoRefused(error); }} leave={demoRun && back}
      again={demoRun && { allowed: Boolean(demoSession?.can_start_again), run: demoRun.run_number, busy: startAgainBusy, problem: startAgainProblem, onStart: () => void startAgain(), checking: againChecking, onCheck: () => void checkAgain() }}
      another={!demoRun && operatorForm} />
    : <DebriefClosed demo={Boolean(demoRun)} name={demoRun ? `Run ${demoRun.run_number}` : replay!.replay_kind === "smoke" ? "Short sample run" : "Full run"} tally={tally}
      payments={demoRun?.payments ?? replay!.expected_event_count} played={demoRun ? null : replay!.playback_cursor}
      period={replay && !demoRun ? `Days ${replay.declared_start_day} to ${replay.declared_end_day}. Run ID ${replay.replay_id}` : null}
      problem={demoRun ? null : summaryError} onRetry={() => setSummaryRefresh((value) => value + 1)} leave={demoRun && back} another={!demoRun && operatorForm} />;

  // The start page has its own frame. Every other screen sits in the shell.
  if (route === "entry") return <EntryPage state={demoState} context={demoContext} testMode={testModeAnswers}
    historical={historicalWay} onStart={resumeDemo} onRetry={retryDemo} />;

  return <Shell kind={kind} sourceName={kind === "synthetic" ? demoContext : undefined} testMode={testModeAnswers || route === "test-mode"}
    desk={route === "practice" && Boolean(source) && (!reviewClosed || looking)}>
    {route === "practice" ? practicePage : route === "debrief" ? debriefPage : route === "policy" ? <PolicyPage />
      : route === "research" ? <ResearchPage /> : <TestModeView />}
  </Shell>;
}
