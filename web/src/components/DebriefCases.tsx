import { useRef, useState, type ReactNode } from "react";
import type { Answer } from "../answer";
import { actionOf, productIcon, type CaseWords } from "../caseWords";
import type { DebriefWords, OutcomeKind } from "../debriefWords";
import { ArrowRight, CaretDown, WarningCircle } from "../shell/icons";
import type { ReviewSource } from "../reviewSource";
import type { Debrief, DebriefExample, MissedCaseItem, MissedCasePage, PermittedFacts } from "../types";
import { capital, clock, count } from "../visuals/format";
import { CopyButton, shorten } from "./CopyButton";
import { Key } from "./DebriefCapacity";
import Pages from "./Pages";

type Row = Pick<DebriefExample, "transaction_id" | "event_ordinal" | "transaction_dt" | "relative_day" | "permitted_facts" | "missing_fields" | "risk_score">;

/** The facts that tell payments apart. A missing one is said when it is part of the story. */
export function glance(words: CaseWords, facts: PermittedFacts): string {
  if (words.kind === "demo") {
    return [facts.card1 ? words.factValue("card1", facts.card1) : "Card missing", facts.card6 && capital(facts.card6),
      facts.addr1 ? words.factValue("addr1", facts.addr1) : "Region missing"].filter(Boolean).join(", ");
  }
  return [facts.card1 ? `Card group ${facts.card1}` : "Card group missing", facts.addr1 ? `address ${facts.addr1}` : "address missing", facts.P_emaildomain ?? "payer email missing"].join(", ");
}

export const when = (words: CaseWords, item: { transaction_dt: number; relative_day: number }) => (words.kind === "demo" ? clock(item.transaction_dt) : `day ${item.relative_day}, ${clock(item.transaction_dt)}`);

const FACTS: (keyof PermittedFacts)[] = ["TransactionAmt", "ProductCD", "card1", "card2", "card3", "card4", "card5", "card6", "addr1", "addr2", "P_emaildomain", "R_emaildomain"];
const DEMO_NAMES: Partial<Record<keyof PermittedFacts, string>> = { TransactionAmt: "Amount", ProductCD: "What was bought", card1: "Card", card6: "Card type", addr1: "Billing region", P_emaildomain: "Payer email provider", R_emaildomain: "Receiver email provider" };

/** Everything the record holds about a payment nobody reviewed. */
function Record({ item, words }: { item: Row & Partial<Pick<MissedCaseItem, "provenance">>; words: CaseWords }) {
  const demo = words.kind === "demo", p = item.provenance;
  // The demo never fills the other card fields, so naming them would only add empty lines.
  const facts = FACTS.filter((field) => !demo || field in DEMO_NAMES);
  const technical: [string, string][] = [["Transaction number", String(item.transaction_id)], ["Position in the run", count(item.event_ordinal)],
    ...(p ? [[demo ? "Formula" : "Model", p.model_version], [demo ? "Formula hash" : "Model hash", p.model_hash], ["Policy", p.policy_version], ["Policy hash", p.policy_hash],
      ["Inputs", p.feature_version], ["Preprocessing", p.preprocessor_version], ["Source data hash", p.source_hash]] as [string, string][] : [])];
  return <div className="record">
    <dl>{facts.map((field) => <div key={field}><dt>{words.factName(field, DEMO_NAMES[field] ?? field)}</dt><dd data-gone={item.permitted_facts[field] === null || undefined}>{words.factValue(field, item.permitted_facts[field])}</dd></div>)}</dl>
    <dl className="hashes">{technical.map(([name, value]) => <div key={name}><dt>{name}</dt><dd title={value}>{shorten(value)}<CopyButton text={value} label={name.toLowerCase()} /></dd></div>)}</dl>
  </div>;
}

function CaseRow({ item, kind, words, place, did, action, open }: {
  item: Row; kind: OutcomeKind; words: CaseWords; place: string | null; did?: [string, string]; action?: ReactNode; open?: () => ReactNode;
}) {
  // The facts are drawn when they are asked for, so a page of missed cases stays small.
  const [shown, setShown] = useState(false);
  const Product = productIcon(item.permitted_facts.ProductCD);
  const line = <><Key kind={kind} /><Product size={20} aria-hidden="true" />
    <span className="what"><b>{words.amount(item.permitted_facts.TransactionAmt)}</b><small>{words.kind === "demo" ? item.permitted_facts.ProductCD : `Product ${item.permitted_facts.ProductCD ?? "missing"}`}, {when(words, item)}</small></span>
    <span className="fx">{glance(words, item.permitted_facts)}<small>{words.scoreUnit ? `${words.score(item.risk_score)} ${words.scoreUnit}` : `${words.scoreName} ${words.score(item.risk_score)}`}{place && `, ${place}`}</small></span>
    {did && <span className="did">{did[0]}<small>{did[1]}</small></span>}</>;
  return <li data-transaction={item.transaction_id}>{open ? <details onToggle={(event) => { if (event.currentTarget.open) setShown(true); }}><summary>{line}<span className="more">Facts<CaretDown size={13} weight="bold" aria-hidden="true" /></span></summary>{shown && open()}</details>
    : <div className="row">{line}{action}</div>}</li>;
}

/** The reviewed payments, then the ones that ranked too low for anyone to see. */
export default function DebriefCases({ source, debrief, words, say, missed, onPage, onOpen, onBrowse }: {
  source: ReviewSource; debrief: Debrief; words: CaseWords; say: DebriefWords; missed: Answer<MissedCasePage>;
  onPage: (offset: number) => void; onOpen: (item: DebriefExample) => void; onBrowse: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null), { examples, totals } = debrief, demo = source.kind === "demo";
  const place = (item: DebriefExample) => `rank ${count(item.day_rank)} of ${count(item.day_payments)}`;
  const ranks = new Map(examples.missed.map((item) => [item.transaction_id, place(item)]));
  const reviewed = (kind: "found" | "unnecessary") => examples[kind].map((item) => <CaseRow key={item.transaction_id} item={item} kind={kind} words={words} place={place(item)}
    did={item.decision_action ? [actionOf(item.decision_action).verb, "Your decision"] : ["No decision", "The review ended first"]}
    action={item.recommendation_id && <button type="button" className="open" onClick={() => onOpen(item)}>Open case<ArrowRight size={15} weight="bold" aria-hidden="true" /><span className="sr-only">, {words.amount(item.permitted_facts.TransactionAmt)}</span></button>} />);
  const all = examples.found.length === totals.found && examples.unnecessary.length === totals.unnecessary;
  const page = missed.data;
  const turn = (offset: number) => { onPage(offset); const top = heading.current?.getBoundingClientRect().top ?? 0; if (top < 60) heading.current?.scrollIntoView?.({ block: "start", behavior: "instant" }); };
  return <section id="cases" aria-labelledby="cases-title">
    <div className="head"><h2 id="cases-title" tabIndex={-1}>Cases</h2><p>{say.selectedNote}</p></div>
    {all ? <><h3 className="sub">{totals.undecided > 0 ? "Selected" : "Reviewed"}<small>{count(totals.reviewed)} selected</small></h3><ul className="case-list">{reviewed("found")}{reviewed("unnecessary")}</ul></>
      : (["found", "unnecessary"] as const).map((kind) => <div key={kind}><h3 className="sub">{say.kinds[kind].plural}<small>{count(examples[kind].length)} of {count(totals[kind])}, as examples</small></h3><ul className="case-list">{reviewed(kind)}</ul></div>)}
    {!all && <button type="button" className="browse" onClick={onBrowse}>Look through all {count(totals.reviewed)} selected<ArrowRight size={15} weight="bold" aria-hidden="true" /></button>}
    <h3 className="sub" ref={heading} id="missed" tabIndex={-1}>Missed<small>{count(totals.missed)} ranked below the review capacity</small></h3>
    {missed.error ? <p className="lost" role="alert"><WarningCircle size={20} aria-hidden="true" />The missed cases did not load.<button type="button" onClick={missed.retry}>Try again</button></p>
      : !page ? <p className="line" role="status">Loading the missed cases</p>
        : page.items.length === 0 ? <p className="line">{demo ? "Every invented problem was in the review list." : "Every labelled fraud of this period was in the review list."}</p>
          : <ul className="case-list" aria-busy={missed.loading || undefined}>{page.items.map((item) => <CaseRow key={item.transaction_id} item={item} kind="missed" words={words} place={ranks.get(item.transaction_id) ?? null}
            open={() => <Record item={item} words={words} />} />)}</ul>}
    {page && page.total > 0 && <Pages total={page.total} limit={page.limit} offset={page.offset} busy={missed.loading} name="Pages of missed cases" onPage={turn} />}
    <p className="line">{demo ? "A missed problem ranked too low for the review capacity, so no person judged it." : `A missed fraud ranked too low that day, so no person judged it. ${totals.undecided > 0 ? `${count(totals.undecided)} selected ${totals.undecided === 1 ? "payment has" : "payments have"} no decision. Their single outcomes stay unrevealed, apart from the examples above.` : ""}`}</p>
  </section>;
}
