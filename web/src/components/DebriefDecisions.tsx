import { useState } from "react";
import { useAnswer } from "../answer";
import { actionOf, savedAt, type CaseWords } from "../caseWords";
import type { DebriefWords } from "../debriefWords";
import { Flag, LockSimpleOpen, WarningCircle, type Icon } from "../shell/icons";
import type { ReviewSource } from "../reviewSource";
import type { CaseItem, Debrief, DecisionReceipt, DemoRun, RevealReceipt } from "../types";
import { count } from "../visuals/format";
import Pages from "./Pages";

const PAGE = 10, SCAN = 100;
interface Entry { /** Null where the answer names no audit record. */ record: number | null; at: string; what: string; on: string; why: string | null; outcome: string | null; icon: Icon }
interface Judged { item: CaseItem | null; decision: DecisionReceipt | null; reveal: RevealReceipt | null; outcome: 0 | 1 | null }

function Log({ entries }: { entries: Entry[] }) {
  return <ol className="log">{entries.map(({ record, at, what, on, why, outcome, icon: Glyph }) => <li key={record ?? at}><i><Glyph size={14} weight="bold" aria-hidden="true" /></i>
    <div><b>{what}</b><small>{on}</small>{outcome && <p>{outcome}</p>}{why && <blockquote tabIndex={why.length > 240 ? 0 : undefined}>{why}</blockquote>}</div>
    <small><time dateTime={at}>{savedAt(at)}</time>{record !== null && <><br />Audit record {record}</>}</small></li>)}</ol>;
}

/**
 * The payments with a saved decision. The API lists reviewed payments, not decisions, so the list is read
 * from its start until every decision counted by the server is found.
 */
async function decidedCases(source: ReviewSource, wanted: number, signal: AbortSignal): Promise<CaseItem[]> {
  const found: CaseItem[] = [];
  for (let offset = 0; found.length < wanted; offset += SCAN) {
    const page = await source.listCases(SCAN, offset, signal);
    found.push(...page.items.filter((item) => item.decision_saved));
    if (page.items.length === 0 || offset + page.items.length >= page.total) break;
  }
  return found;
}

async function receipts(source: ReviewSource, items: CaseItem[], signal: AbortSignal): Promise<Judged[]> {
  return Promise.all(items.map(async (item) => {
    const state = await source.getWorkflowState(item.recommendation_id, signal);
    const outcome = state.reveal ? (await source.getRevealedOutcome(item.recommendation_id, signal)).outcome : null;
    return { item, decision: state.decision, reveal: state.reveal, outcome };
  }));
}

function entriesOf(judged: Judged[], words: CaseWords, name: (index: number) => string): Entry[] {
  return judged.flatMap(({ decision, reveal, outcome }, index): Entry[] => [
    ...(decision ? [{ record: decision.audit_event_id, at: decision.decided_at, what: `${actionOf(decision.action).verb} recorded`, on: name(index), why: decision.reason, outcome: null, icon: actionOf(decision.action).icon }] : []),
    ...(reveal ? [{ record: reveal.audit_event_id, at: reveal.revealed_at, what: "Outcome revealed", on: name(index), why: null, outcome: outcome === null ? null : `${words.outcomeLead}: ${words.outcome(outcome).toLowerCase()}`, icon: LockSimpleOpen }] : []),
  ]);
}

/** What was recorded, in order, and how the decisions met the outcomes. */
export default function DebriefDecisions({ source, debrief, run, words, say }: {
  source: ReviewSource; debrief: Debrief; run: DemoRun | null; words: CaseWords; say: DebriefWords;
}) {
  const [offset, setOffset] = useState(0), { totals } = debrief, historical = run === null;
  const cases = useAnswer<CaseItem[]>(historical && totals.decided > 0 ? source.runId : null, "decided", (signal) => decidedCases(source, totals.decided, signal));
  const shown = cases.data?.slice(offset, offset + PAGE) ?? null;
  const read = useAnswer<Judged[]>(shown ? source.runId : null, `receipts ${offset}`, (signal) => receipts(source, shown ?? [], signal));
  const amounts = new Map([...debrief.examples.found, ...debrief.examples.unnecessary].map((item) => [item.recommendation_id, words.amount(item.permitted_facts.TransactionAmt)]));

  const demoEntries = run ? [...entriesOf(run.cases.map((item) => ({ item: null, decision: item.decision, reveal: item.reveal, outcome: null })) as Judged[], words, (index) => amounts.get(run.cases[index].recommendation_id) ?? `Rank ${run.cases[index].daily_rank}`),
    ...(run.completion ? [{ record: run.completion.audit_event_id, at: run.completion.completed_at, what: "Review finished", on: "Whole day", why: null, outcome: null, icon: Flag }] : [])] : [];
  const entries = historical ? entriesOf(read.data ?? [], words, (index) => { const item = read.data![index].item!; return `${words.amount(item.permitted_facts.TransactionAmt)}, day ${item.relative_day}, rank ${item.daily_rank}`; }) : demoEntries;
  const failed = cases.error ?? read.error;

  return <section id="decisions" aria-labelledby="decisions-title">
    <div className="head"><h2 id="decisions-title" tabIndex={-1}>Decision history</h2><p>{historical ? "In queue order, as saved" : "In the order it was recorded"}</p></div>
    <div className="dec-view"><div>
      {historical && totals.decided === 0 ? <p className="line">No decision was saved before this run ended.</p>
        : failed ? <p className="lost" role="alert"><WarningCircle size={20} aria-hidden="true" />The saved decisions did not load.<button type="button" onClick={cases.error ? cases.retry : read.retry}>Try again</button></p>
          : historical && !read.data ? <p className="line" role="status">Reading {count(totals.decided)} saved {totals.decided === 1 ? "decision" : "decisions"}</p>
            : <Log entries={historical ? entries : [...entries].sort((a, b) => (a.record ?? 0) - (b.record ?? 0))} />}
      {historical && <Pages total={cases.data?.length ?? 0} limit={PAGE} offset={offset} busy={read.loading} name="Pages of decisions" onPage={setOffset} />}
      {historical && <Log entries={[{ record: null, at: debrief.completed_at, what: "Review ended", on: `Days ${debrief.declared_start_day} to ${debrief.declared_end_day}`, why: null, outcome: null, icon: Flag }]} />}
    </div>
      <div><table className="cross"><caption>Your decisions and {words.kind === "demo" ? "the invented outcomes" : "the dataset’s labels"}</caption>
        <thead><tr><th scope="col">Decision</th><th scope="col" className="n">{say.positive}</th><th scope="col" className="n">{say.negative}</th></tr></thead>
        <tbody>{debrief.decisions.map((row) => { const action = actionOf(row.action), Glyph = action.icon; return <tr key={row.action}><th scope="row"><Glyph size={16} aria-hidden="true" />{action.verb}</th><td className="n">{count(row.found)}</td><td className="n">{count(row.unnecessary)}</td></tr>; })}</tbody></table>
        <p className="line">A comparison, not a grade. Decisions are kept in ReviewBound and changed no payment.</p></div></div>
  </section>;
}
