import { useRef } from "react";
import type { CasePage, Replay } from "../types";

interface Props {
  replay: Replay;
  page: CasePage | null;
  loading: boolean;
  error: string | null;
  selectedId: string | null;
  advancing: boolean;
  advanceError: string | null;
  onAdvance: () => void;
  onRefresh: () => void;
  onSelect: (id: string) => void;
  onPage: (offset: number) => void;
}

export default function ReplayQueue({
  replay, page, loading, error, selectedId, advancing, advanceError,
  onAdvance, onRefresh, onSelect, onPage,
}: Props) {
  const itemRefs = useRef<Array<HTMLButtonElement | null>>([]);
  const moveFocus = (index: number, direction: number) => {
    const target = Math.max(0, Math.min((page?.items.length ?? 1) - 1, index + direction));
    itemRefs.current[target]?.focus();
  };
  const atStart = !page || page.offset === 0;
  const atEnd = !page || page.offset + page.limit >= page.total;
  const selectedIndex = page?.items.findIndex((item) => item.recommendation_id === selectedId) ?? -1;
  const nextCase = page?.items.slice(selectedIndex + 1).find((item) => !item.decision_saved)
    ?? page?.items.slice(0, selectedIndex + 1).find((item) => !item.decision_saved);

  return (
    <aside className="replay-rail" aria-labelledby="queue-title">
      <header>
        <span className="context-badge">IEEE-CIS historical replay</span>
        <p className="eyebrow">Prepared replay</p>
        <h2 id="queue-title">Investigator queue</h2>
        <p className="replay-period">{replay.replay_kind} · days {replay.declared_start_day}–{replay.declared_end_day}</p>
      </header>
      <section className="playback-card" aria-label="Durable playback position">
        <div className="playback-label"><span>Playback position</span><strong>{replay.playback_cursor} of {replay.expected_event_count} events persisted</strong></div>
        <div className="progress-track" aria-hidden="true"><span style={{ width: `${Math.min(100, replay.playback_cursor / replay.expected_event_count * 100)}%` }} /></div>
        <button type="button" className="primary" onClick={onAdvance} disabled={advancing || replay.playback_cursor >= replay.expected_event_count}>
          {advancing ? "Persisting next event…" : advanceError ? "Retry advancement" : "Advance one event"}
        </button>
        {advanceError && <p className="inline-error" role="alert">{advanceError}</p>}
        <p className="helper">Queue visibility is released only by closed replay days on the server.</p>
      </section>

      <div className="queue-heading">
        <div><p className="eyebrow">Closed-day cases</p><h3>Released queue</h3></div>
        <button type="button" className="quiet" onClick={onRefresh}>Refresh queue</button>
      </div>
      <button type="button" className="primary review-next" disabled={!nextCase || loading}
        onClick={() => nextCase && onSelect(nextCase.recommendation_id)}>
        Review next released case
      </button>
      {page && page.items.length > 0 && !nextCase && <p className="helper">No undecided case on this page. Check another queue page or advance playback separately.</p>}
      {loading ? <div className="queue-state">Loading released queue…</div> : error ? (
        <div className="queue-state error" role="alert">{error}</div>
      ) : !page || page.items.length === 0 ? (
        <div className="queue-state">No released cases at this playback position.</div>
      ) : (
        <ol className="queue-list">
          {page.items.map((item, index) => (
            <li key={item.recommendation_id}>
              <button
                ref={(node) => { itemRefs.current[index] = node; }}
                type="button"
                className={selectedId === item.recommendation_id ? "selected" : ""}
                aria-pressed={selectedId === item.recommendation_id}
                onClick={() => onSelect(item.recommendation_id)}
                onKeyDown={(event) => {
                  if (event.key === "ArrowDown") { event.preventDefault(); moveFocus(index, 1); }
                  if (event.key === "ArrowUp") { event.preventDefault(); moveFocus(index, -1); }
                }}
              >
                <span><strong>Transaction {item.transaction_id}</strong><small>Relative day {item.relative_day} · time {item.transaction_dt.toLocaleString()}</small><small className="queue-review-status">{item.outcome_revealed ? "Outcome revealed" : item.decision_saved ? "Decision saved" : "Awaiting decision"}</small></span>
                <span className="queue-score"><small>rank {item.daily_rank}/{item.daily_capacity}</small><strong>{item.risk_score.toFixed(4)}</strong></span>
              </button>
            </li>
          ))}
        </ol>
      )}
      <nav className="pagination" aria-label="Queue pagination">
        <button type="button" onClick={() => page && onPage(Math.max(0, page.offset - page.limit))} disabled={atStart}>Previous queue page</button>
        <span>{page ? `${page.offset + 1}–${Math.min(page.offset + page.limit, page.total)} of ${page.total}` : "0 cases"}</span>
        <button type="button" onClick={() => page && onPage(page.offset + page.limit)} disabled={atEnd}>Next queue page</button>
      </nav>
    </aside>
  );
}
