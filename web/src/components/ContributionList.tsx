import * as m from "motion/react-m";
import { useState } from "react";
import type { CaseWords } from "../caseWords";
import { useMedia } from "../kept";
import type { CaseItem, Contribution, Investigation } from "../types";
import type { DrawnPayment } from "../visuals/examples";
import { ScoreBars, ScoreFlow } from "../visuals/ScoreFlow";
import { ScoreSteps } from "../visuals/ScoreSteps";
import type { Hot } from "./Reasons";

/** A saved case in the form the drawings take. `earlier` is empty until the investigation answer is here. */
export function drawn(item: CaseItem, investigation: Investigation | null): DrawnPayment {
  return {
    amount: item.permitted_facts.TransactionAmt, product: item.permitted_facts.ProductCD ?? "", second: item.transaction_dt,
    score: item.risk_score, base: item.explanation?.base_value ?? 0, parts: item.explanation?.groups ?? [],
    earlier: (investigation?.card_history.items ?? []).map((earlier) => ({ second: earlier.transaction_dt, amount: earlier.amount }))
      .sort((a, b) => a.second - b.second),
  };
}

/** Score analysis: the whole saved explanation, as a flow or as bars, in the source's own unit. */
export default function ContributionList({ item, investigation, words, hot, onHot }: {
  item: CaseItem; investigation: Investigation | null; words: CaseWords;
} & Hot) {
  const [view, setView] = useState<"flow" | "bars">("flow");
  // The flow needs room. A narrow screen always has the bars.
  const narrow = useMedia("(max-width: 720px)"), drawnAsFlow = !narrow && view === "flow";
  const explanation = item.explanation, historical = words.kind === "historical";
  const head = (switchable: boolean) => <div className="head"><h2 id="analysis-title" tabIndex={-1}>Score analysis</h2>
    {switchable && <div className="seg" role="group" aria-label="Show the score as">
      {(["flow", "bars"] as const).map((option) => <button key={option} type="button" aria-pressed={view === option} onClick={() => setView(option)}>
        {view === option && <m.i layoutId="score-view" aria-hidden="true" />}<span>{option === "flow" ? "Flow" : "Bar chart"}</span></button>)}
    </div>}</div>;
  if (!explanation) return <section id="analysis" aria-labelledby="analysis-title">{head(false)}
    <p className="unavailable"><b>No saved explanation for this run</b>{historical ? "A0 scored this payment offline, and only its ranking score was kept." : "Only the total was kept."} Nothing is drawn in its place.</p></section>;

  const active = explanation.groups.find((part) => part.group === hot), payment = drawn(item, investigation);
  // The API's own sentence for the demo's strongest reasons. The same words are built here for the others.
  const say = (part: Contribution) => (historical ? null : investigation?.reasons?.find((reason) => reason.group === part.group)?.sentence) ?? words.sentence(part, item);
  const value = (part: Contribution) => words.partDetail(part, item).replace("The value is missing", "Missing");
  const total = explanation.raw_margin.toFixed(2).replace("-", "−"), base = explanation.base_value.toFixed(2).replace("-", "−");
  const bars = <ScoreBars payment={payment} hot={hot} onHot={onHot} words={historical ? {
    name: narrow ? words.partShort : words.partName, value, change: words.change, start: `${base} to start, plus every part`, total: `${total} total`,
  } : undefined} />;
  const rest = historical
    ? `${drawnAsFlow ? "Each step" : "Each bar"} is a change on A0’s own scale. The total, ${total}, becomes the ranking score ${words.score(item.risk_score)}. It orders the review list and is not a probability.`
    : `${drawnAsFlow ? "Width" : "Bar length"} is points. A published formula made this score. It is not a trained model or a probability.`;
  return <section id="analysis" aria-labelledby="analysis-title">{head(true)}
    <div className="plot">
      <div className="wide">{view === "bars" ? bars : historical
        ? <ScoreSteps base={explanation.base_value} total={explanation.raw_margin} parts={explanation.groups} name={words.partShort} value={value}
          change={words.change} sentence={say} hot={hot} onHot={onHot} />
        : <ScoreFlow payment={payment} hot={hot} onHot={onHot} />}</div>
      <div className="slim">{bars}</div>
    </div>
    <p className="line" data-on={active ? true : undefined}>{active ? say(active) : rest}</p>
    {historical && <p className="line">Scored offline by A0 ({item.provenance.model_version}) before this run was opened. Nothing is scored while you review.</p>}
  </section>;
}
