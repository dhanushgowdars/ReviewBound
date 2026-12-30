import * as m from "motion/react-m";
import { useRef, useState, type ReactNode } from "react";
import { dayPayments, productIcon, wordsFor, type CaseWords } from "../caseWords";
import { CaretDown, CaretDoubleLeft, CaretDoubleRight, CaretLeft, CaretRight, Check, LockSimple, Play, WarningCircle } from "../shell/icons";
import type { CaseItem, CasePage, Replay } from "../types";
import { clock, count } from "../visuals/format";

export interface Tally { selected: number; decided: number; revealed: number; }
export type CaseState = "todo" | "done" | "open";
const STATE_WORDS: Record<CaseState, string> = { todo: "Needs a decision", done: "Decision recorded", open: "Outcome revealed" };

interface Props {
  /** The historical replay, for its playback controls. The demo has none. */
  replay: Replay | null;
  words?: CaseWords;
  /** "Day 120, run 1", or the days of a prepared run. */
  subtitle: string;
  tally: Tally | null;
  /** The demo's day: every payment can be one square. A historical day is shown as its review places. */
  payments: number | null;
  page: CasePage | null;
  stateOf?: (item: CaseItem) => CaseState;
  loading: boolean;
  error: string | null;
  selectedId: string | null;
  /** The next case without a decision, in any page of the queue. */
  next: { position: number; undecided: number } | null;
  onNext: () => void;
  advancing: boolean;
  advanceError: string | null;
  onAdvance?: () => void;
  onRefresh: () => void;
  onSelect: (id: string) => void;
  onPage: (offset: number) => void;
  /** The screen is one column, so a long list would push the open payment far down. */
  narrow?: boolean;
  small: boolean;
  onSmall: (small: boolean) => void;
  /** A link out of this review, beside the refresh. */
  leave?: ReactNode;
  children?: ReactNode;
}

/** Up to this many rows a phone shows the whole list. */
const SHORT_LIST = 3;
const savedState = (item: CaseItem): CaseState => (item.outcome_revealed ? "open" : item.decision_saved ? "done" : "todo");

export default function ReplayQueue({
  replay, words = wordsFor(replay ? "historical" : "demo"), subtitle, tally, payments, page, stateOf = savedState, loading, error,
  selectedId, next, onNext, advancing, advanceError, onAdvance = () => {}, onRefresh, onSelect, onPage, narrow = false, small, onSmall, leave, children,
}: Props) {
  const [whole, setWhole] = useState(false);
  const buttons = useRef<Array<HTMLButtonElement | null>>([]);
  const moveFocus = (index: number, direction: number) => {
    const target = Math.max(0, Math.min((page?.items.length ?? 1) - 1, index + direction));
    buttons.current[target]?.focus();
  };
  const items = page?.items ?? [], historical = words.kind === "historical";
  const atStart = !page || page.offset === 0, atEnd = !page || page.offset + page.limit >= page.total;
  const played = replay !== null && replay.playback_cursor >= replay.expected_event_count;

  const foldable = narrow && items.length > SHORT_LIST && items.some((item) => item.recommendation_id === selectedId), folded = foldable && !whole;

  return <section className="queue" aria-labelledby="queue-title" data-small={small || undefined}>
    <header>
      <div className="queue-head"><h2 id="queue-title">Review queue</h2><p>{subtitle}</p></div>
      <button type="button" className="fold" onClick={() => onSmall(!small)} aria-expanded={!small}
        aria-label={small ? "Expand the queue" : "Collapse the queue"} title={small ? "Expand the queue" : "Collapse the queue"}>
        {small ? <CaretDoubleRight size={16} aria-hidden="true" /> : <CaretDoubleLeft size={16} aria-hidden="true" />}
      </button>
    </header>
    {small && (error || advanceError) && <button type="button" className="fold-problem" role="alert" onClick={() => onSmall(false)} title="Open the queue to see the problem">
      <WarningCircle size={18} weight="bold" aria-hidden="true" /><span className="sr-only">{error ?? advanceError} Open the queue.</span></button>}
    {tally && <dl className="tally" aria-label="Review progress">
      <div><dt>Selected</dt><dd>{count(tally.selected)}</dd></div>
      <div><dt>Decided</dt><dd>{count(tally.decided)}<small> of {count(tally.selected)}</small></dd></div>
      <div><dt>Revealed</dt><dd>{count(tally.revealed)}<small> of {count(tally.selected)}</small></dd></div>
    </dl>}

    {replay && <section className="play" aria-label="Playback">
      <p><b>{count(replay.playback_cursor)} of {count(replay.expected_event_count)}</b> payments played</p>
      <span className="play-track" aria-hidden="true"><i style={{ width: `${Math.min(100, (replay.playback_cursor / replay.expected_event_count) * 100)}%` }} /></span>
      <button type="button" className="plain" onClick={onAdvance} disabled={advancing || played}>
        {!played && <Play size={14} weight="fill" aria-hidden="true" />}
        {advancing ? "Playing the next payment" : advanceError ? "Check the position again" : played ? "Every payment is played" : "Play the next payment"}
      </button>
      {advanceError && <p className="problem" role="alert">{advanceError}</p>}
      {!played && <p className="note">A day’s payments appear here once the whole day is played.</p>}
    </section>}

    {next && (historical || !selectedId) && <button type="button" className="plain to-next" onClick={onNext}>
      <span>Next to decide<small>Place {count(next.position)}, {count(next.undecided)} still waiting</small></span><CaretRight size={15} weight="bold" aria-hidden="true" />
    </button>}

    {foldable && <button type="button" className="plain show-list" aria-expanded={!folded} onClick={() => setWhole(folded)}>
      {folded ? `Show all ${items.length} payments of this page` : "Show only the open payment"}<CaretDown size={14} weight="bold" aria-hidden="true" /></button>}
    {error && <div className="problem" role="alert"><p>{error}</p><button type="button" className="plain" onClick={onRefresh}>Load the queue again</button></div>}
    {loading && !page ? <p className="waiting" role="status">Loading the queue</p>
      : page && items.length === 0 ? <p className="waiting">{historical ? "No day has been played to its end yet, so no payment waits for review." : "No payment waits for review in this run."}</p>
      : page && <ol aria-busy={loading || undefined} data-folded={folded || undefined}>
        {items.map((item, index) => {
          const state = stateOf(item), on = item.recommendation_id === selectedId, Product = productIcon(item.permitted_facts.ProductCD);
          return <li key={item.recommendation_id} data-on={on || undefined}>
            {on && <m.i layoutId="picked" className="picked" aria-hidden="true" transition={{ duration: 0.3, ease: [0.77, 0, 0.175, 1] }} />}
            <button ref={(node) => { buttons.current[index] = node; }} type="button" aria-pressed={on} data-transaction={item.transaction_id}
              aria-label={small ? `${words.amount(item.permitted_facts.TransactionAmt)}, rank ${item.daily_rank}, ${STATE_WORDS[state].toLowerCase()}` : undefined}
              onClick={() => { setWhole(false); onSelect(item.recommendation_id); }}
              onKeyDown={(event) => {
                if (event.key === "ArrowDown") { event.preventDefault(); moveFocus(index, 1); }
                if (event.key === "ArrowUp") { event.preventDefault(); moveFocus(index, -1); }
              }}>
              <span className="ico" data-st={state}><Product size={19} aria-hidden="true" />
                <i>{state === "open" ? <Check size={9} weight="bold" aria-hidden="true" /> : state === "done" ? <LockSimple size={9} weight="fill" aria-hidden="true" /> : null}</i></span>
              <span className="who"><b>{words.amount(item.permitted_facts.TransactionAmt)}</b>
                <small>{historical ? `Day ${item.relative_day}, ` : `${item.permitted_facts.ProductCD ?? "Product missing"}, `}{clock(item.transaction_dt)}</small></span>
              <span className="rk"><b>{item.daily_rank}</b><small>rank</small></span>
              <span className="st" data-st={state}>{STATE_WORDS[state]}<em>{words.score(item.risk_score)}{words.scoreUnit ? ` ${words.scoreUnit}` : ""}</em></span>
            </button>
          </li>;
        })}
      </ol>}

    {page && page.total > page.limit && <nav className="pages" aria-label="Queue pages">
      <button type="button" className="plain" onClick={() => onPage(Math.max(0, page.offset - page.limit))} disabled={atStart} aria-label="Previous page"><CaretLeft size={15} weight="bold" aria-hidden="true" /></button>
      <span>{count(page.offset + 1)} to {count(Math.min(page.offset + page.limit, page.total))} of {count(page.total)}</span>
      <button type="button" className="plain" onClick={() => onPage(page.offset + page.limit)} disabled={atEnd} aria-label="Next page"><CaretRight size={15} weight="bold" aria-hidden="true" /></button>
    </nav>}

    {items.length > 0 && (historical
      ? <DayPlaces items={items} selected={items.find((item) => item.recommendation_id === selectedId) ?? items[0]} stateOf={stateOf} selectedId={selectedId} />
      : payments !== null && <div className="day">
        <div className="cells" role="img" aria-label={`${page!.total} of ${payments} payments were selected for review`}>
          {Array.from({ length: payments }, (_, index) => <i key={index} data-on={index < page!.total || undefined} />)}
        </div>
        <p><b>{page!.total} of {payments} selected</b> by the fixed 1% limit. The other {payments - page!.total} are not reviewed.</p>
        <small>One square is one payment.</small>
      </div>)}
    <div className="queue-end"><div className="links">
      <button type="button" className="textlink" onClick={onRefresh} disabled={loading}>Refresh the queue</button>{leave}</div>{children}</div>
  </section>;
}

/** A historical day has thousands of payments, so one square is one review place, not one payment. */
function DayPlaces({ items, selected, stateOf, selectedId }: {
  items: CaseItem[]; selected: CaseItem; stateOf: (item: CaseItem) => CaseState; selectedId: string | null;
}) {
  const places = selected.daily_capacity, day = selected.relative_day, all = dayPayments(selected.selection_reason);
  const known = new Map(items.filter((item) => item.relative_day === day).map((item) => [item.daily_rank, item]));
  const elsewhere = places > known.size;
  return <div className="day places">
    {places <= 120 && <div className="cells" role="img" aria-label={`Day ${day} has ${places} review places`}>
      {Array.from({ length: places }, (_, index) => {
        const item = known.get(index + 1);
        return <i key={index} data-on={(item && item.recommendation_id === selectedId) || undefined} data-st={item ? stateOf(item) : undefined} data-else={!item || undefined} />;
      })}
    </div>}
    <p><b>{count(places)} review places on day {day}</b>{all ? `, the top 1% of its ${count(all)} payments` : ", its top 1%"}. The payments below that line are not reviewed.</p>
    <small>One square is one place. The orange one is open, and dark ones are decided.{elsewhere && places <= 120 && " Outlined ones are on another page."}</small>
  </div>;
}
