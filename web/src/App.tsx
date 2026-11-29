import { FormEvent, useCallback, useEffect, useRef, useState } from "react";
import { ApiError, advanceReplay, getCase, listCases, referenceReplay } from "./api";
import CasePanel from "./components/CasePanel";
import ReplayQueue from "./components/ReplayQueue";
import type { CaseItem, CasePage, Replay } from "./types";

const PAGE_SIZE = 10;

export default function App() {
  const [replayInput, setReplayInput] = useState(() => localStorage.getItem("reviewbound.replayId") ?? "");
  const [replay, setReplay] = useState<Replay | null>(null);
  const [replayLoading, setReplayLoading] = useState(false);
  const [replayError, setReplayError] = useState<string | null>(null);
  const [page, setPage] = useState<CasePage | null>(null);
  const [offset, setOffset] = useState(0);
  const [queueLoading, setQueueLoading] = useState(false);
  const [queueError, setQueueError] = useState<string | null>(null);
  const [refreshSequence, setRefreshSequence] = useState(0);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedCase, setSelectedCase] = useState<CaseItem | null>(null);
  const [caseLoading, setCaseLoading] = useState(false);
  const [caseError, setCaseError] = useState<string | null>(null);
  const [advancing, setAdvancing] = useState(false);
  const [advanceError, setAdvanceError] = useState<string | null>(null);
  const replayRequest = useRef(0);
  const queueRequest = useRef(0);
  const caseRequest = useRef(0);
  const advanceLock = useRef(false);

  const openReplay = async (event: FormEvent) => {
    event.preventDefault();
    const replayId = replayInput.trim();
    if (!replayId) { setReplayError("Enter a prepared replay ID."); return; }
    const requestId = ++replayRequest.current;
    const controller = new AbortController();
    setReplayLoading(true); setReplayError(null); setAdvanceError(null);
    setSelectedId(null); setSelectedCase(null); setPage(null); setOffset(0);
    try {
      const recovered = await referenceReplay(replayId, controller.signal);
      if (requestId !== replayRequest.current) return;
      setReplay(recovered);
      localStorage.setItem("reviewbound.replayId", recovered.replay_id);
    } catch {
      if (requestId === replayRequest.current) {
        setReplay(null); setReplayError("Could not open that prepared replay.");
      }
    } finally {
      if (requestId === replayRequest.current) setReplayLoading(false);
    }
  };

  useEffect(() => {
    if (!replay) return;
    const requestId = ++queueRequest.current;
    const controller = new AbortController();
    setQueueLoading(true); setQueueError(null);
    listCases(replay.replay_id, PAGE_SIZE, offset, controller.signal)
      .then((result) => {
        if (requestId === queueRequest.current && result.replay_id === replay.replay_id) setPage(result);
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        if (requestId === queueRequest.current) setQueueError("Could not load the released queue.");
      })
      .finally(() => { if (requestId === queueRequest.current) setQueueLoading(false); });
    return () => controller.abort();
  }, [replay?.replay_id, replay?.playback_cursor, offset, refreshSequence]);

  const selectCase = useCallback((recommendationId: string) => {
    if (!replay) return;
    const replayId = replay.replay_id;
    const requestId = ++caseRequest.current;
    const controller = new AbortController();
    setSelectedId(recommendationId); setSelectedCase(null);
    setCaseLoading(true); setCaseError(null);
    getCase(replayId, recommendationId, controller.signal)
      .then((result) => {
        if (requestId === caseRequest.current && result.replay_id === replayId && result.recommendation_id === recommendationId) setSelectedCase(result);
      })
      .catch((error: unknown) => {
        if (error instanceof DOMException && error.name === "AbortError") return;
        if (requestId === caseRequest.current) setCaseError("Case details are unavailable.");
      })
      .finally(() => { if (requestId === caseRequest.current) setCaseLoading(false); });
  }, [replay]);

  const advance = async () => {
    if (!replay || advanceLock.current) return;
    advanceLock.current = true; setAdvancing(true); setAdvanceError(null);
    const currentReplay = replay;
    try {
      const acknowledged = await advanceReplay(
        currentReplay.replay_id, currentReplay.playback_cursor,
        currentReplay.playback_cursor + 1,
      );
      if (acknowledged.replay_id === currentReplay.replay_id) setReplay(acknowledged);
    } catch (error) {
      if (error instanceof ApiError && error.status === 409) {
        try {
          const controller = new AbortController();
          const durable = await referenceReplay(currentReplay.replay_id, controller.signal);
          setReplay(durable);
        } catch {
          setAdvanceError("Could not recover the durable playback position.");
        }
      } else {
        setAdvanceError("Advance was not acknowledged. Durable position was not changed.");
      }
    } finally {
      advanceLock.current = false; setAdvancing(false);
    }
  };

  return (
    <div className="app-shell">
      <header className="topbar">
        <div><span className="brand-mark">RB</span><div><strong>ReviewBound</strong><span>Investigator workspace</span></div></div>
        <span className="topbar-context">IEEE-CIS historical replay · uncalibrated risk score</span>
      </header>
      <section className="replay-reference" aria-labelledby="reference-title">
        <div><p className="eyebrow">Durable local workflow</p><h1 id="reference-title">Open a prepared replay</h1></div>
        <form onSubmit={openReplay}>
          <label htmlFor="replay-id">Prepared replay ID</label>
          <div><input id="replay-id" value={replayInput} onChange={(event) => setReplayInput(event.target.value)} autoComplete="off" /><button type="submit" disabled={replayLoading}>{replayLoading ? "Loading replay…" : "Open replay"}</button></div>
          {replayError && <p role="alert" className="inline-error">{replayError}</p>}
        </form>
      </section>
      {replayLoading && !replay ? <div className="workspace-state">Loading replay…</div> : !replay ? (
        <div className="workspace-state">Reference an already prepared replay to recover its durable playback position.</div>
      ) : (
        <div className="workspace-grid">
          <ReplayQueue replay={replay} page={page} loading={queueLoading} error={queueError} selectedId={selectedId} advancing={advancing} advanceError={advanceError} onAdvance={advance} onRefresh={() => setRefreshSequence((value) => value + 1)} onSelect={selectCase} onPage={(nextOffset) => { setOffset(nextOffset); setSelectedId(null); setSelectedCase(null); }} />
          <CasePanel item={selectedCase} loading={caseLoading} error={caseError} />
        </div>
      )}
    </div>
  );
}
