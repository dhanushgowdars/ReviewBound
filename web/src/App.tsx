import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import * as api from "./api";
import CasePanel from "./components/CasePanel";
import MissedCases from "./components/MissedCases";
import ReplayQueue from "./components/ReplayQueue";
import TestModeView from "./components/TestModeView";
import PolicyLab from "./components/PolicyLab";
import RunSummary from "./components/RunSummary";
import type { CaseItem, CasePage, DecisionAction, MissedCasePage, Replay, RunSummaryRecord, WorkflowState } from "./types";

const PAGE_SIZE = 10;

interface AdvanceAttempt { replayId: string; expectedCursor: number; targetCursor: number; }
interface MutationAttempt { replayId: string; recommendationId: string; key: string; body: string; }

const emptyWorkflow = (replayId: string, recommendationId: string): WorkflowState => ({
  replay_id: replayId, recommendation_id: recommendationId, decision: null, reveal: null,
});

export default function App() {
  const [workspace, setWorkspace] = useState<"replay" | "summary" | "policy-lab" | "evidence">("replay");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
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
  const [workflowLoading, setWorkflowLoading] = useState(false);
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
  const [missedPage, setMissedPage] = useState<MissedCasePage | null>(null);
  const [missedLoading, setMissedLoading] = useState(false);
  const [missedError, setMissedError] = useState<string | null>(null);
  const [missedRefresh, setMissedRefresh] = useState(0);
  const [missedOffset, setMissedOffset] = useState(0);
  const [runSummary, setRunSummary] = useState<RunSummaryRecord | null>(null);
  const [summaryLoading, setSummaryLoading] = useState(false);
  const [summaryError, setSummaryError] = useState<string | null>(null);
  const [summaryRefresh, setSummaryRefresh] = useState(0);
  const replayRequest = useRef(0), queueRequest = useRef(0), caseRequest = useRef(0);
  const decisionRequest = useRef(0), revealRequest = useRef(0), advanceRequest = useRef(0);
  const completionRequest = useRef(0), missedRequest = useRef(0);
  const summaryRequest = useRef(0);
  const workspaceRequest = useRef(0);
  const advanceLock = useRef(false), decisionLock = useRef(false), revealLock = useRef(false);
  const uncertainAdvance = useRef<AdvanceAttempt | null>(null);
  const decisionAttempt = useRef<MutationAttempt | null>(null);
  const revealAttempt = useRef<MutationAttempt | null>(null);

  const clearWorkflow = () => {
    ++decisionRequest.current; ++revealRequest.current;
    decisionLock.current = false; revealLock.current = false;
    decisionAttempt.current = null; revealAttempt.current = null;
    setWorkflow(null); setWorkflowLoading(false); setWorkflowError(null); setHistoricalOutcome(null);
    setDecisionBusy(false); setDecisionError(null); setDecisionUnresolved(null);
    setRevealBusy(false); setRevealError(null); setRevealUnresolved(null);
  };

  const openReplay = async (event: FormEvent) => {
    event.preventDefault();
    const replayId = replayInput.trim();
    if (!replayId) { setReplayError("Enter a prepared replay ID."); return; }
    const workspaceId = ++workspaceRequest.current;
    const requestId = ++replayRequest.current;
    ++queueRequest.current; ++caseRequest.current; ++advanceRequest.current;
    ++completionRequest.current; ++missedRequest.current; ++summaryRequest.current;
    advanceLock.current = false; uncertainAdvance.current = null; clearWorkflow();
    const controller = new AbortController();
    setReplayLoading(true); setReplayError(null); setReplayErrorKind(null); setAdvanceError(null);
    setReplay(null); setPage(null); setOffset(0); setQueueLoading(false); setQueueError(null);
    setCompletionConfirmed(false); setCompleting(false); setCompletionError(null);
    setMissedPage(null); setMissedLoading(false); setMissedError(null);
    setRunSummary(null); setSummaryLoading(false); setSummaryError(null);
    setMissedOffset(0);
    setSelectedId(null); setSelectedCase(null); setCaseLoading(false); setCaseError(null); setAdvancing(false);
    try {
      const recovered = await api.referenceReplay(replayId, controller.signal);
      if (workspaceId !== workspaceRequest.current || requestId !== replayRequest.current) return;
      setReplay(recovered); localStorage.setItem("reviewbound.replayId", recovered.replay_id);
    } catch (error) {
      if (workspaceId === workspaceRequest.current && requestId === replayRequest.current) {
        setReplay(null);
        if (error instanceof api.ApiError && error.status === 404) {
          setReplayErrorKind("missing");
          setReplayError("That prepared replay is not available from this API. Check the ID or presentation database.");
        } else {
          setReplayErrorKind("offline");
          setReplayError("The replay API could not be reached. Check the local API process and try again.");
        }
      }
    } finally {
      if (workspaceId === workspaceRequest.current && requestId === replayRequest.current) setReplayLoading(false);
    }
  };

  useEffect(() => {
    if (!replay) return;
    if (replay.replay_state === "completed") { setPage(null); setQueueLoading(false); return; }
    const workspaceId = workspaceRequest.current, requestId = ++queueRequest.current;
    const controller = new AbortController();
    setQueueLoading(true); setQueueError(null);
    api.listCases(replay.replay_id, PAGE_SIZE, offset, controller.signal)
      .then((result) => {
        if (workspaceId === workspaceRequest.current && requestId === queueRequest.current && result.replay_id === replay.replay_id) setPage(result);
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        if (workspaceId === workspaceRequest.current && requestId === queueRequest.current) setQueueError("Could not load the released queue.");
      })
      .finally(() => {
        if (workspaceId === workspaceRequest.current && requestId === queueRequest.current) setQueueLoading(false);
      });
    return () => controller.abort();
  }, [replay?.replay_id, replay?.playback_cursor, offset, refreshSequence]);

  useEffect(() => {
    if (!replay || workspace !== "summary") return;
    const workspaceId = workspaceRequest.current, requestId = ++summaryRequest.current;
    const replayId = replay.replay_id, controller = new AbortController();
    setSummaryLoading(true); setSummaryError(null); setRunSummary(null);
    api.getRunSummary(replayId, controller.signal)
      .then((result) => {
        if (workspaceId === workspaceRequest.current && requestId === summaryRequest.current
            && result.replay_id === replayId) setRunSummary(result);
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        if (workspaceId === workspaceRequest.current && requestId === summaryRequest.current)
          setSummaryError("Saved run totals are unavailable from this API.");
      })
      .finally(() => {
        if (workspaceId === workspaceRequest.current && requestId === summaryRequest.current) setSummaryLoading(false);
      });
    return () => { controller.abort(); ++summaryRequest.current; };
  }, [workspace, replay?.replay_id, replay?.playback_cursor, replay?.replay_state, summaryRefresh]);

  useEffect(() => {
    if (!replay || replay.replay_state !== "completed") {
      setMissedPage(null); setMissedLoading(false); setMissedError(null); return;
    }
    const workspaceId = workspaceRequest.current, requestId = ++missedRequest.current;
    const replayId = replay.replay_id, controller = new AbortController();
    setMissedLoading(true); setMissedError(null);
    api.listMissedCases(replayId, 100, missedOffset, controller.signal)
      .then((result) => {
        if (workspaceId === workspaceRequest.current && requestId === missedRequest.current
            && result.replay_id === replayId) setMissedPage(result);
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        if (workspaceId === workspaceRequest.current && requestId === missedRequest.current)
          setMissedError("Completed-period outcomes are unavailable.");
      })
      .finally(() => {
        if (workspaceId === workspaceRequest.current && requestId === missedRequest.current)
          setMissedLoading(false);
      });
    return () => controller.abort();
  }, [replay?.replay_id, replay?.replay_state, missedRefresh, missedOffset]);

  const selectCase = useCallback((recommendationId: string) => {
    if (!replay) return;
    const workspaceId = workspaceRequest.current, replayId = replay.replay_id;
    const requestId = ++caseRequest.current;
    clearWorkflow();
    const controller = new AbortController();
    const ownsCase = () => workspaceId === workspaceRequest.current && requestId === caseRequest.current;
    setSelectedId(recommendationId); setSelectedCase(null); setCaseLoading(true); setCaseError(null);
    void (async () => {
      let caseLoaded = false;
      try {
        const result = await api.getCase(replayId, recommendationId, controller.signal);
        if (!ownsCase() || result.replay_id !== replayId || result.recommendation_id !== recommendationId) return;
        caseLoaded = true; setSelectedCase(result); setCaseLoading(false); setWorkflowLoading(true);
        if (!Object.prototype.hasOwnProperty.call(api, "getWorkflowState")) {
          setWorkflow(emptyWorkflow(replayId, recommendationId)); return;
        }
        const recovered = await api.getWorkflowState(replayId, recommendationId, controller.signal);
        if (!ownsCase() || recovered.replay_id !== replayId || recovered.recommendation_id !== recommendationId) return;
        setWorkflow(recovered);
        if (recovered.reveal) {
          const outcome = await api.getRevealedOutcome(replayId, recommendationId, controller.signal);
          if (!ownsCase() || outcome.replay_id !== replayId || outcome.recommendation_id !== recommendationId) return;
          setHistoricalOutcome(outcome.historical_outcome);
        }
      } catch (error) {
        if (error instanceof DOMException && error.name === "AbortError") return;
        if (ownsCase()) {
          if (caseLoaded) setWorkflowError("Saved workflow state is unavailable.");
          else setCaseError("Case details are unavailable.");
        }
      } finally {
        if (ownsCase()) { setCaseLoading(false); setWorkflowLoading(false); }
      }
    })();
  }, [replay]);

  const ownsMutation = (workspaceId: number, caseId: number, requestId: number, requestRef: { current: number }) => (
    workspaceId === workspaceRequest.current && caseId === caseRequest.current && requestId === requestRef.current
  );

  const performDecision = async (attempt: MutationAttempt) => {
    if (decisionLock.current) return;
    const workspaceId = workspaceRequest.current, caseId = caseRequest.current;
    const requestId = ++decisionRequest.current;
    decisionLock.current = true; setDecisionBusy(true); setDecisionError(null);
    try {
      const saved = await api.saveDecision(attempt.recommendationId, attempt.body, attempt.key);
      if (!ownsMutation(workspaceId, caseId, requestId, decisionRequest)
          || saved.replay_id !== attempt.replayId || saved.recommendation_id !== attempt.recommendationId) return;
      setWorkflow((current) => ({ ...(current ?? emptyWorkflow(attempt.replayId, attempt.recommendationId)), decision: saved }));
      setRefreshSequence((value) => value + 1); setSummaryRefresh((value) => value + 1);
      decisionAttempt.current = null; setDecisionUnresolved(null);
    } catch {
      if (ownsMutation(workspaceId, caseId, requestId, decisionRequest)) {
        setDecisionUnresolved("unknown");
        setDecisionError("Decision result is unknown. Recover server state before retrying.");
      }
    } finally {
      if (ownsMutation(workspaceId, caseId, requestId, decisionRequest)) {
        decisionLock.current = false; setDecisionBusy(false);
      }
    }
  };

  const submitDecision = (input: { action: DecisionAction; reason: string }) => {
    if (!replay || !selectedCase || workflow?.decision || decisionAttempt.current) return;
    const attempt = { replayId: replay.replay_id, recommendationId: selectedCase.recommendation_id,
      key: crypto.randomUUID(), body: JSON.stringify({ replay_id: replay.replay_id, ...input }) };
    decisionAttempt.current = attempt; void performDecision(attempt);
  };

  const recoverDecision = async () => {
    const attempt = decisionAttempt.current;
    if (!attempt || decisionLock.current) return;
    const workspaceId = workspaceRequest.current, caseId = caseRequest.current;
    const requestId = ++decisionRequest.current;
    decisionLock.current = true; setDecisionBusy(true); setDecisionError(null);
    try {
      const recovered = await api.getWorkflowState(attempt.replayId, attempt.recommendationId);
      if (!ownsMutation(workspaceId, caseId, requestId, decisionRequest)) return;
      setWorkflow(recovered);
      if (recovered.decision) { decisionAttempt.current = null; setDecisionUnresolved(null); }
      else {
        setDecisionUnresolved("retry-ready");
        setDecisionError("No saved decision was found. The exact original request can now be retried.");
      }
    } catch {
      if (ownsMutation(workspaceId, caseId, requestId, decisionRequest)) {
        setDecisionUnresolved("unknown"); setDecisionError("Decision recovery failed. Saved state is still unknown.");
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
      const saved = await api.revealOutcome(attempt.recommendationId, attempt.body, attempt.key);
      if (!ownsMutation(workspaceId, caseId, requestId, revealRequest)
          || saved.replay_id !== attempt.replayId || saved.recommendation_id !== attempt.recommendationId) return;
      const { historical_outcome, ...receipt } = saved;
      setWorkflow((current) => ({ ...(current ?? emptyWorkflow(attempt.replayId, attempt.recommendationId)), reveal: receipt }));
      setRefreshSequence((value) => value + 1); setSummaryRefresh((value) => value + 1);
      setHistoricalOutcome(historical_outcome); revealAttempt.current = null; setRevealUnresolved(null);
    } catch {
      if (ownsMutation(workspaceId, caseId, requestId, revealRequest)) {
        setRevealUnresolved("unknown"); setRevealError("Reveal result is unknown. Recover server state before retrying.");
      }
    } finally {
      if (ownsMutation(workspaceId, caseId, requestId, revealRequest)) {
        revealLock.current = false; setRevealBusy(false);
      }
    }
  };

  const submitReveal = () => {
    if (!replay || !selectedCase || !workflow?.decision || workflow.reveal || revealAttempt.current) return;
    const attempt = { replayId: replay.replay_id, recommendationId: selectedCase.recommendation_id,
      key: crypto.randomUUID(), body: JSON.stringify({ replay_id: replay.replay_id }) };
    revealAttempt.current = attempt; void performReveal(attempt);
  };

  const recoverReveal = async () => {
    const attempt = revealAttempt.current;
    if (!attempt || revealLock.current) return;
    const workspaceId = workspaceRequest.current, caseId = caseRequest.current;
    const requestId = ++revealRequest.current;
    revealLock.current = true; setRevealBusy(true); setRevealError(null);
    try {
      const recovered = await api.getWorkflowState(attempt.replayId, attempt.recommendationId);
      if (!ownsMutation(workspaceId, caseId, requestId, revealRequest)) return;
      setWorkflow(recovered);
      if (recovered.reveal) {
        const outcome = await api.getRevealedOutcome(attempt.replayId, attempt.recommendationId);
        if (!ownsMutation(workspaceId, caseId, requestId, revealRequest)) return;
        setHistoricalOutcome(outcome.historical_outcome); revealAttempt.current = null; setRevealUnresolved(null);
      } else {
        setRevealUnresolved("retry-ready");
        setRevealError("No saved reveal was found. The exact original request can now be retried.");
      }
    } catch {
      if (ownsMutation(workspaceId, caseId, requestId, revealRequest)) {
        setRevealUnresolved("unknown"); setRevealError("Reveal recovery failed. Saved state is still unknown.");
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
        } catch { if (ownsRequest()) setAdvanceError("Could not recover the durable playback position. The prior advance result is still unknown."); }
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
        } catch { if (ownsRequest()) setAdvanceError("Could not recover the durable playback position. The prior advance must be reconciled first."); }
      } else {
        uncertainAdvance.current = attempt;
        setAdvanceError("Advance result is unknown. Retry will recover the durable position before another advance.");
      }
    } finally {
      if (ownsRequest()) { advanceLock.current = false; setAdvancing(false); }
    }
  };

  const completePeriod = async () => {
    if (!replay || replay.replay_state !== "active" || !completionConfirmed
        || replay.playback_cursor !== replay.expected_event_count || completing) return;
    const workspaceId = workspaceRequest.current, requestId = ++completionRequest.current;
    const replayId = replay.replay_id;
    setCompleting(true); setCompletionError(null);
    try {
      const completed = await api.completeReplay(replayId);
      if (workspaceId === workspaceRequest.current && requestId === completionRequest.current
          && completed.replay_id === replayId) setReplay(completed);
    } catch {
      if (workspaceId !== workspaceRequest.current || requestId !== completionRequest.current) return;
      try {
        const durable = await api.referenceReplay(replayId, new AbortController().signal);
        if (workspaceId !== workspaceRequest.current || requestId !== completionRequest.current
            || durable.replay_id !== replayId) return;
        if (durable.replay_state === "completed") setReplay(durable);
        else setCompletionError("Completion was not saved. Confirm the period again when ready.");
      } catch {
        if (workspaceId === workspaceRequest.current && requestId === completionRequest.current)
          setCompletionError("Completion result is unknown. Reopen the replay to recover its durable state.");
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
  };

  const switchWorkspace = (next: "replay" | "summary" | "policy-lab" | "evidence") => {
    if (next === workspace) return;
    setWorkspace(next);
    setMobileMenuOpen(false);
    document.documentElement.scrollTop = 0;
    document.body.scrollTop = 0;
  };

  const workspaceContext = workspace === "replay" ? "Prepared historical replay · fixed-budget queue"
    : workspace === "summary" ? "Durable operational run record"
    : workspace === "policy-lab" ? "Fixed development-validation · measured ≠ assumed"
    : "Razorpay Test Mode · separate evidence";

  return (
    <div className="app-shell">
      <header className="topbar">
        <div><span className="brand-mark" aria-hidden="true" /><div><strong>ReviewBound</strong></div></div>
        <button type="button" className="mobile-menu-toggle" aria-expanded={mobileMenuOpen} aria-controls="workspace-menu" onClick={() => setMobileMenuOpen((open) => !open)}>Menu</button>
        <nav id="workspace-menu" className="workspace-switch" data-mobile-open={mobileMenuOpen} aria-label="Workspace">
          <button type="button" aria-pressed={workspace === "replay"} onClick={() => switchWorkspace("replay")}>Investigations</button>
          <button type="button" aria-pressed={workspace === "summary"} onClick={() => switchWorkspace("summary")}>Run Summary</button>
          <button type="button" aria-pressed={workspace === "policy-lab"} onClick={() => switchWorkspace("policy-lab")}>Policy Lab</button>
          <button type="button" aria-pressed={workspace === "evidence"} onClick={() => switchWorkspace("evidence")}>Evidence</button>
        </nav>
        <span className="topbar-context">{workspaceContext}</span>
      </header>
      {workspace === "summary" ? <RunSummary replay={replay} summary={runSummary} loading={summaryLoading} error={summaryError} missedPage={missedPage} onContinue={() => switchWorkspace("replay")} /> : workspace === "evidence" ? <TestModeView /> : workspace === "policy-lab" ? <PolicyLab /> : <>
      <section className={replay ? "loaded-run-header" : "replay-reference replay-entry"} aria-labelledby="reference-title">
        <div className={replay ? "loaded-run-title" : undefined}><p className="eyebrow">{replay ? "Prepared historical investigation" : "Fixed-budget historical review"}</p><h1 id="reference-title">Investigations</h1><p className={replay ? undefined : "entry-lede"}>{replay ? "Review the released queue selected by the frozen daily 1% policy." : "Open a prepared historical run to inspect released cases, record a decision, reveal the recorded outcome, and resume later."}</p></div>
        {replay && <div className="loaded-run-meta" aria-label="Opened replay details">
          <div><span>Replay</span><strong>{replay.replay_kind}</strong></div>
          <div><span>Playback</span><strong>{replay.playback_cursor.toLocaleString()} / {replay.expected_event_count.toLocaleString()} events</strong></div>
          <div><span>Released cases</span><strong>{page ? page.total.toLocaleString() : "Loading…"}</strong></div>
        </div>}
        <form className={replay ? "loaded-run-form" : undefined} onSubmit={openReplay}>
          <label htmlFor="replay-id">Prepared replay ID</label>
          <div><input id="replay-id" value={replayInput} onChange={(event) => setReplayInput(event.target.value)} autoComplete="off" placeholder="Known prepared replay ID" /><button type="submit" aria-label="Open replay" disabled={replayLoading}>{replayLoading ? "Loading replay…" : replay ? "Change run" : "Open prepared run"}</button></div>
          {replayError && <p role="alert" className="inline-error">{replayError}</p>}
          {!replay && replayErrorKind === "missing" && <button type="button" className="quiet-button entry-edit" onClick={() => document.getElementById("replay-id")?.focus()}>Edit replay ID</button>}
        </form>
      </section>
      {replayLoading && !replay ? <div className="workspace-state">Loading replay…</div> : !replay ? (
        <div className="replay-entry-note"><div className="workflow-strip" aria-label="How review works"><span>Queue</span><b>→</b><span>Decide</span><b>→</b><span>Reveal</span><b>→</b><span>Resume</span></div><p>A prepared replay ID opens its persisted queue and playback position. The API does not provide replay discovery, so ReviewBound never invents recent runs.</p></div>
      ) : replay.replay_state === "completed" ? (
        <MissedCases page={missedPage} loading={missedLoading} error={missedError}
          onRetry={() => setMissedRefresh((value) => value + 1)} onPage={setMissedOffset} />
      ) : (
        <>
        <div className="workspace-grid">
          <ReplayQueue replay={replay} page={page} loading={queueLoading} error={queueError} selectedId={selectedId} advancing={advancing} advanceError={advanceError} onAdvance={advance} onRefresh={() => setRefreshSequence((value) => value + 1)} onSelect={selectCase} onPage={changePage} />
          <CasePanel item={selectedCase} loading={caseLoading} error={caseError}
            workflow={workflow} workflowLoading={workflowLoading} workflowError={workflowError}
            historicalOutcome={historicalOutcome}
            decisionBusy={decisionBusy} decisionError={decisionError} decisionUnresolved={decisionUnresolved}
            onDecision={submitDecision} onDecisionRecover={() => void recoverDecision()}
            onDecisionRetry={() => decisionAttempt.current && void performDecision(decisionAttempt.current)}
            revealBusy={revealBusy} revealError={revealError} revealUnresolved={revealUnresolved}
            onReveal={submitReveal} onRevealRecover={() => void recoverReveal()}
            onRevealRetry={() => revealAttempt.current && void performReveal(revealAttempt.current)} />
        </div>
        {replay.playback_cursor === replay.expected_event_count && <section className="completion-card" aria-labelledby="completion-title">
          <p className="eyebrow">Irreversible period close</p>
          <h2 id="completion-title">End active review</h2>
          <p>Completion permanently ends advancement, decisions and reveals, then releases the separate completed-period historical outcome view.</p>
          <label><input type="checkbox" checked={completionConfirmed} onChange={(event) => setCompletionConfirmed(event.target.checked)} /> I confirm active review is ending for this declared period.</label>
          <button type="button" className="primary" disabled={!completionConfirmed || completing} onClick={() => void completePeriod()}>{completing ? "Completing period..." : "Complete declared period"}</button>
          {completionError && <p role="alert" className="inline-error">{completionError}</p>}
        </section>}
        </>
      )}
      </>}
    </div>
  );
}
