import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { dayPayments, productIcon, wordsFor, type CaseWords } from "../caseWords";
import { CaretDown, WarningCircle } from "../shell/icons";
import { SectionNav, type Section } from "../shell/SectionNav";
import type { CaseItem, Investigation, WorkflowState } from "../types";
import { clock, count } from "../visuals/format";
import Behaviour from "./Behaviour";
import CaseAudit from "./CaseAudit";
import ContributionList from "./ContributionList";
import Reasons, { type Hot } from "./Reasons";
import TransactionFacts from "./TransactionFacts";

interface Props {
  item: CaseItem | null;
  loading: boolean;
  error: string | null;
  words?: CaseWords;
  workflow?: WorkflowState | null;
  investigation?: Investigation | null;
  investigationFailed?: boolean;
  /** How many payments the day had. The demo knows it from its run. */
  dayTotal?: number | null;
  /** Every released payment is decided. More come when the run is played on. */
  caughtUp?: boolean;
  /** Rises when the person opens a case themselves, so the view and the focus follow. */
  visit?: number;
  onRetry?: () => void;
  onRetryInvestigation?: () => void;
}

const SECTIONS: Section[] = [
  { id: "overview", label: "Overview" }, { id: "analysis", label: "Score analysis" }, { id: "behaviour", label: "Behaviour" },
  { id: "facts", label: "Transaction facts" }, { id: "audit", label: "Audit" },
];

function Overview({ item, investigation, words, dayTotal, ...linked }: {
  item: CaseItem; investigation: Investigation | null; words: CaseWords; dayTotal: number | null;
} & Hot) {
  const facts = item.permitted_facts, Product = productIcon(facts.ProductCD), demo = words.kind === "demo", brief = investigation?.brief;
  const card = facts.card1 === null ? "card missing" : demo ? words.factValue("card1", facts.card1).toLowerCase() : `masked card group ${facts.card1}`;
  return <section id="overview" className="overview" aria-label="Overview">
    <header className="top">
      <span className="tile"><Product size={25} weight="duotone" aria-hidden="true" /></span>
      <div><h1 tabIndex={-1}>{words.amount(facts.TransactionAmt)}</h1>
        <p>{demo ? facts.ProductCD ?? "Product missing" : `Product code ${facts.ProductCD ?? "missing"}`}, {clock(item.transaction_dt)} on day {item.relative_day}, {card}</p></div>
      <dl><div><dt>Rank</dt><dd>{item.daily_rank}<small> of {dayTotal ? count(dayTotal) : `${item.daily_capacity} places`}</small></dd></div>
        <div><dt>{words.scoreName}</dt><dd>{words.score(item.risk_score)}{words.scoreUnit && <small> {words.scoreUnit}</small>}</dd></div></dl>
    </header>
    <h2 className="sr-only">Reasons for its rank</h2>
    <Reasons item={item} investigation={investigation} words={words} {...linked} />
    {brief && <details className="brief"><summary><span>Evidence brief</span><small>Made by code from this case’s saved records</small><CaretDown size={13} weight="bold" aria-hidden="true" /></summary>
      <ul>{brief.sentences.map((sentence, index) => <li key={index} data-kind={sentence.kind}>{sentence.text}</li>)}</ul></details>}
  </section>;
}

/** The evidence of one payment, on one sheet. It scrolls by itself, so the queue and the decision stay in view. */
export default function CasePanel({
  item, loading, error, words = wordsFor("historical"), workflow = null, investigation = null, investigationFailed = false,
  dayTotal = null, caughtUp = false, visit = 0, onRetry = () => {}, onRetryInvestigation = () => {},
}: Props) {
  const box = useRef<HTMLElement>(null), [hot, setHot] = useState<string | null>(null), seen = useRef(0), first = useRef(true);
  const id = item?.recommendation_id ?? null, linked = { hot, onHot: setHot };

  // Another case always opens at its top.
  useLayoutEffect(() => { setHot(null); if (box.current) box.current.scrollTop = 0; }, [id]);
  // The view and the focus follow a case the person opened. In one column the sheet is below the queue.
  useEffect(() => {
    const sheet = box.current, back = first.current;
    first.current = false;
    if (!id || !sheet || (seen.current === visit && !back)) return;
    seen.current = visit;
    if (visit === 0) return;
    const flows = getComputedStyle(sheet).overflowY === "visible" && typeof window.matchMedia === "function" && window.matchMedia("(max-width: 1080px)").matches;
    const heading = sheet.querySelector<HTMLElement>("h1"), at = document.activeElement;
    if (flows) sheet.scrollIntoView({ block: "start", behavior: "instant" });
    if (flows || !at || at === document.body || at.closest(".dock")) heading?.focus({ preventScroll: true });
  }, [id, visit]);

  return <article className="sheet" aria-label="Evidence" ref={box} data-transaction={item?.transaction_id} aria-busy={loading || undefined}>
    {item && <SectionNav sections={SECTIONS} name="Evidence sections" root={box} reset={id ?? ""} lead={<b>{words.amount(item.permitted_facts.TransactionAmt)}</b>} />}
    {loading ? <div className="blank" role="status"><h1 tabIndex={-1}>Opening the payment</h1></div>
      : error ? <div className="blank"><h1 tabIndex={-1}>This payment did not open</h1><p role="alert">{error}</p><button type="button" className="solid" onClick={onRetry}>Try again</button></div>
      : !item ? <div className="blank">{caughtUp ? <><h1 tabIndex={-1}>Every payment here is decided</h1><p>Play the run on to release the next day, or open a payment to read its record again.</p></>
        : <><h1 tabIndex={-1}>Choose a payment to review</h1><p>Its evidence opens here, with the reasons for its rank first.</p></>}</div>
      : <div key={id} className="in">
        <Overview item={item} investigation={investigation} words={words} dayTotal={dayTotal ?? dayPayments(item.selection_reason)} {...linked} />
        <ContributionList item={item} investigation={investigation} words={words} {...linked} />
        {investigation ? <Behaviour item={item} investigation={investigation} words={words} {...linked} />
          : <section id="behaviour" aria-labelledby="behaviour-title"><div className="head"><h2 id="behaviour-title" tabIndex={-1}>Behaviour</h2></div>
            {investigationFailed ? <div className="lost" role="alert"><WarningCircle size={20} aria-hidden="true" /><p>The behaviour and the record checks did not load. The score, the facts and your decision still work.</p><button type="button" onClick={onRetryInvestigation}>Try again</button></div>
              : <p className="line" role="status">Loading the behaviour and the record checks</p>}</section>}
        <TransactionFacts item={item} investigation={investigation} words={words} hot={hot} />
        {(investigation || investigationFailed) ? <CaseAudit item={item} investigation={investigation} workflow={workflow} words={words} />
          : <section id="audit" aria-labelledby="audit-title"><div className="head"><h2 id="audit-title" tabIndex={-1}>Audit</h2></div><p className="line">Loading the record checks</p></section>}
      </div>}
  </article>;
}
