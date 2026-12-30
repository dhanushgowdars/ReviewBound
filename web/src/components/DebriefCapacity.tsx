import * as m from "motion/react-m";
import { useState, type PointerEvent } from "react";
import { against, BUDGET, KINDS, reviews, type DebriefWords, type OutcomeKind } from "../debriefWords";
import { Check } from "../shell/icons";
import type { Budget, Debrief, DebriefBudget } from "../types";
import { capital, count } from "../visuals/format";

export const Key = ({ kind }: { kind: OutcomeKind | "rest" }) => <i className="key" data-k={kind} aria-hidden="true">{kind === "found" && <Check size={9} weight="bold" />}</i>;

/** Above this many, single squares say nothing more than the totals do. */
const MOST_SQUARES = 400;

/**
 * The rank of every problem in the day, when the answer gives them all. It gives a few examples of each
 * kind, so this is known only when the examples are the whole. Otherwise only totals are drawn.
 */
function exactRanks(debrief: Debrief): Set<number> | null {
  const { payments, positives } = debrief.totals;
  if (debrief.declared_start_day !== debrief.declared_end_day || payments > MOST_SQUARES) return null;
  const ranks = new Set([...debrief.examples.found, ...debrief.examples.missed].filter((item) => item.day_payments === payments).map((item) => item.day_rank));
  if (ranks.size !== positives) return null;
  // The places must give the server's own counts at every capacity.
  return debrief.budgets.every((budget) => [...ranks].filter((rank) => rank <= budget.reviewed).length === budget.found) ? ranks : null;
}

function Squares({ ranks, total, chosen, words }: { ranks: Set<number>; total: number; chosen: DebriefBudget; words: DebriefWords }) {
  const [over, setOver] = useState<number | null>(null);
  const kind = (rank: number): OutcomeKind | "rest" => (rank <= chosen.reviewed ? (ranks.has(rank) ? "found" : "unnecessary") : ranks.has(rank) ? "missed" : "rest");
  const read = (event: PointerEvent) => { const rank = Number((event.target as HTMLElement).dataset.rank); setOver(rank || null); };
  const what = over === null ? null : kind(over);
  return <>
    <div className="squares" role="img" onPointerOver={read} onPointerLeave={() => setOver(null)}
      aria-label={`${count(total)} payments in rank order at ${BUDGET[chosen.budget]}: ${chosen.found} found, ${chosen.unnecessary} unnecessary, ${chosen.missed} missed`}>
      {Array.from({ length: total }, (_, index) => { const rank = index + 1, k = kind(rank); return <i key={rank} data-k={k} data-rank={rank}>{k === "found" && <Check size={12} weight="bold" />}</i>; })}
    </div>
    <p className="line peek" aria-hidden="true">{what === null ? "Each square is one payment. The first is ranked highest. Place is not a score." : `Rank ${over}: ${what === "rest" ? words.rest : words.kinds[what].help.toLowerCase()}.`}</p>
  </>;
}

/** Totals to scale, for a run with too many payments to draw. Both bars share one scale at every capacity. */
function Split({ debrief, chosen, words }: { debrief: Debrief; chosen: DebriefBudget; words: DebriefWords }) {
  const { positives } = debrief.totals, most = Math.max(positives, ...debrief.budgets.map((budget) => budget.reviewed), 1);
  const rows: { name: string; total: number; parts: [OutcomeKind, number][] }[] = [
    { name: "Reviews", total: chosen.reviewed, parts: [["found", chosen.found], ["unnecessary", chosen.unnecessary]] },
    { name: words.positive === "Fraud" ? "Labelled frauds" : "Invented problems", total: positives, parts: [["found", chosen.found], ["missed", chosen.missed]] },
  ];
  return <><div className="split" role="img" aria-label={`At ${BUDGET[chosen.budget]}, ${reviews(chosen.reviewed)}: ${count(chosen.found)} found and ${count(chosen.unnecessary)} unnecessary. ${words.positives(positives)} in all: ${count(chosen.found)} found and ${count(chosen.missed)} missed.`}>
    {rows.map((row) => <div key={row.name} aria-hidden="true"><p><b>{row.name}</b><span>{count(row.total)}</span></p>
      <div className="track">{row.parts.map(([kind, value]) => <i key={kind} data-k={kind} style={{ width: `${(value / most) * 100}%` }}>{value / most > 0.11 && <span>{count(value)}</span>}</i>)}</div></div>)}
  </div><p className="line peek">Both bars use one scale. {words.kinds.found.plural} are the same payments in each.</p></>;
}

/** What each review capacity would have reached. The finished review itself never changes. */
export default function DebriefCapacity({ debrief, words }: { debrief: Debrief; words: DebriefWords }) {
  const [at, setAt] = useState<Budget>(debrief.active_budget);
  const own = debrief.budgets.find((budget) => budget.active) ?? debrief.budgets[0], chosen = debrief.budgets.find((budget) => budget.budget === at) ?? own;
  const ranks = exactRanks(debrief), total = debrief.totals.payments;
  return <section id="capacity" aria-labelledby="capacity-title">
    <div className="head"><h2 id="capacity-title" tabIndex={-1}>What the review capacity decided</h2><p>{BUDGET[own.budget]} was the capacity of this review</p></div>
    <div className="day-view"><div>
      <fieldset className="cap-pick"><legend>Review capacity</legend>{debrief.budgets.map((budget) => <label key={budget.budget} data-on={budget.budget === at || undefined}>
        <input type="radio" name="debrief-capacity" checked={budget.budget === at} onChange={() => setAt(budget.budget)} />
        {budget.budget === at && <m.i layoutId="debrief-capacity" aria-hidden="true" />}<span><b>{BUDGET[budget.budget]}</b><small>{reviews(budget.reviewed)}{budget.active && ", yours"}</small></span></label>)}</fieldset>
      {ranks ? <Squares ranks={ranks} total={total} chosen={chosen} words={words} /> : <Split debrief={debrief} chosen={chosen} words={words} />}
    </div>
      <div><dl className="tri">{KINDS.map((kind) => <div key={kind}><dt><Key kind={kind} />{words.kinds[kind].plural}<small>{words.kinds[kind].help}</small></dt><dd>{count(chosen[kind])}</dd></div>)}</dl></div></div>
    <p className="say" aria-live="polite">{BUDGET[at]} of {count(total)} payments{debrief.declared_start_day === debrief.declared_end_day ? "" : ", counted day by day,"} is {reviews(chosen.reviewed)}. {chosen === own ? "This is the review you finished."
      : `${capital(against(words, chosen, own))} This is worked out from the same saved ranking. Your finished review does not change.`}</p>
    <div className="scroll" tabIndex={0} role="region" aria-label="Four capacities as a table"><table><caption>The same {debrief.declared_start_day === debrief.declared_end_day ? "day" : "period"} at four capacities</caption>
      <thead><tr><th scope="col">Capacity</th><th scope="col" className="n">Reviews</th>{KINDS.map((kind) => <th scope="col" key={kind} className="n">{words.kinds[kind].plural}</th>)}</tr></thead>
      <tbody>{debrief.budgets.map((budget) => <tr key={budget.budget} data-on={budget.budget === at || undefined}><th scope="row">{BUDGET[budget.budget]}<small>{budget.active ? "Your review" : "Alternative"}</small></th>
        <td className="n">{count(budget.reviewed)}</td>{KINDS.map((kind) => <td key={kind} className="n">{count(budget[kind])}</td>)}</tr>)}</tbody></table></div>
  </section>;
}
