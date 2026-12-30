import { useEffect, useRef, useState } from "react";
import { productIcon, type CaseWords } from "../caseWords";
import { ArrowRight, CaretDoubleLeft, CaretDoubleRight, CaretDown, Check, LockSimple, LockSimpleOpen, Scales } from "../shell/icons";
import type { CaseItem, DecisionAction, UnresolvedMutation, WorkflowState } from "../types";
import { count } from "../visuals/format";
import DecisionForm from "./DecisionForm";
import OutcomePanel from "./OutcomePanel";

/** Ending the whole review. It opens the debrief, and nothing can be saved after it. */
export interface Finish {
  title: string;
  text: string;
  /** Payments still wait for a decision, so ending stays folded until it is asked for. */
  early: boolean;
  confirm: string;
  button: string;
  busyText: string;
  confirmed: boolean;
  busy: boolean;
  error: string | null;
  onConfirm: (confirmed: boolean) => void;
  onFinish: () => void;
}
export interface NextPayment { item: CaseItem | null; position: number; undecided: number; onOpen: () => void; }

export interface DockProps {
  words: CaseWords;
  caseId: string | null;
  workflow: WorkflowState | null;
  /** The queue already says this case is decided, so no empty form shows while its receipt loads. */
  knownDecided: boolean;
  workflowError: string | null;
  onReload: () => void;
  outcome: 0 | 1 | null;
  draftKey: string;
  decisionBusy: boolean;
  decisionError: string | null;
  decisionUnresolved: UnresolvedMutation;
  onDecision: (input: { action: DecisionAction; reason: string }) => void;
  onDecisionRecover: () => void;
  onDecisionRetry: () => void;
  revealBusy: boolean;
  revealError: string | null;
  revealUnresolved: UnresolvedMutation;
  onReveal: () => void;
  onRevealRecover: () => void;
  onRevealRetry: () => void;
  next: NextPayment | null;
  finish: Finish | null;
  caughtUp?: boolean;
  /** The review has ended, so its records can be read and nothing can be saved. */
  closed?: boolean;
}

const STEPS = ["Judge", "Record", "Reveal"];

function Ending({ finish }: { finish: Finish }) {
  const body = <><p>{finish.text}</p>
    <label><input type="checkbox" checked={finish.confirmed} onChange={(event) => finish.onConfirm(event.target.checked)} />{finish.confirm}</label>
    <button type="button" className="go" disabled={!finish.confirmed || finish.busy} onClick={finish.onFinish}>{finish.busy ? finish.busyText : finish.button}</button>
    {finish.error && <p className="tiny alarm" role="alert">{finish.error}</p>}</>;
  if (finish.early) return <details className="finish"><summary><h3>{finish.title}</h3><CaretDown size={13} weight="bold" aria-hidden="true" /></summary><div>{body}</div></details>;
  return <section className="finish" aria-labelledby="finish-title"><h3 id="finish-title">{finish.title}</h3>{body}</section>;
}

/** The decision and the outcome of the open payment, in the order they happen. */
export default function Dock({
  words, caseId, workflow, knownDecided, workflowError, onReload, outcome, draftKey,
  decisionBusy, decisionError, decisionUnresolved, onDecision, onDecisionRecover, onDecisionRetry,
  revealBusy, revealError, revealUnresolved, onReveal, onRevealRecover, onRevealRetry, next, finish, caughtUp = false, closed = false,
  small, onSmall, shortcuts, onShortcuts,
}: DockProps & { small: boolean; onSmall: (small: boolean) => void; shortcuts: boolean; onShortcuts: (on: boolean) => void }) {
  const [ready, setReady] = useState(false);
  const tab = useRef<HTMLButtonElement>(null), fold = useRef<HTMLButtonElement>(null), pressed = useRef(false);
  // Each of the two buttons disappears when it is pressed, so the focus goes to the other one.
  useEffect(() => { if (pressed.current) (small ? tab : fold).current?.focus({ preventScroll: true }); pressed.current = false; }, [small]);
  const setSmall = (value: boolean) => { pressed.current = true; onSmall(value); };
  const decision = workflow?.decision ?? null, reveal = workflow?.reveal ?? null, open = outcome !== null, waiting = workflow === null;
  const recorded = decision !== null || (waiting && knownDecided), at = open ? 3 : recorded ? 2 : ready ? 1 : 0;
  const title = !caseId ? "Decision" : recorded ? "Decision recorded" : closed ? "No decision" : "Your decision";
  const NextIcon = productIcon(next?.item?.permitted_facts.ProductCD ?? null);
  const TabIcon = open ? LockSimpleOpen : recorded ? LockSimple : Scales;

  return <section className="dock" id="decide" aria-labelledby="dock-title" data-small={small || undefined}>
    {small && <button ref={tab} type="button" className="tab" onClick={() => setSmall(false)} aria-expanded="false" title="Expand the decision panel">
      <CaretDoubleLeft size={16} aria-hidden="true" /><TabIcon size={18} aria-hidden="true" /><span>{open ? "Outcome open" : recorded ? "Decision recorded" : closed ? "No decision" : "Decide"}</span><span className="sr-only">, expand the decision panel</span></button>}
    {/* Kept in the page while folded, so a draft and an unconfirmed answer are not lost. */}
    <div className="dock-body" hidden={small}>
      <header><h2 id="dock-title" tabIndex={-1}>{title}</h2>
        <button ref={fold} type="button" className="fold" onClick={() => setSmall(true)} aria-expanded="true" aria-label="Collapse the decision panel" title="Collapse the decision panel"><CaretDoubleRight size={16} aria-hidden="true" /></button></header>
      {!caseId ? !finish && <p className="dock-note">{closed ? "This review is finished. " : caughtUp ? "Every payment here is decided. " : ""}Open a payment from the queue. {closed || caughtUp ? "Its record shows here." : "Your decision on it goes here."}</p> : <>
        <ol className="prog" aria-label="Progress of this payment">{STEPS.map((step, index) => {
          const stage = index < at ? "done" : index === at ? "now" : undefined;
          return <li key={step} data-s={stage} aria-current={stage === "now" ? "step" : undefined}><i>{stage === "done" && <Check size={9} weight="bold" aria-hidden="true" />}</i>{step}{stage === "done" && <span className="sr-only"> done</span>}</li>;
        })}</ol>
        {workflowError && <div className="unsure dock-note" role="alert"><p><b>{waiting ? "The saved state did not load" : "The outcome did not load"}</b>{workflowError}</p><button type="button" className="ghost" onClick={onReload}>Load it again</button></div>}
        {waiting && knownDecided ? !workflowError && <p className="dock-note tall" role="status">Loading your decision</p>
          : closed && !recorded ? !waiting && <p className="dock-note tall">This review ended before a decision was recorded for this payment. Nothing more can be saved.</p>
          : !(waiting && workflowError) && <DecisionForm key={caseId} decision={decision} busy={decisionBusy} waiting={waiting} unresolved={decisionUnresolved} error={decisionError}
            onSubmit={onDecision} onRecover={onDecisionRecover} onRetry={onDecisionRetry} draftKey={draftKey} shortcuts={shortcuts && !small} onReady={setReady} />}
        {(!closed || reveal) && <OutcomePanel key={`${caseId} outcome`} decision={decision} reveal={reveal} outcome={outcome} words={words} busy={revealBusy} unresolved={revealUnresolved} error={revealError} missing={workflowError !== null}
          onReveal={onReveal} onRecover={onRevealRecover} onRetry={onRevealRetry}>
          {next && <button type="button" className="next" onClick={next.onOpen}><NextIcon size={20} aria-hidden="true" />
            {next.item ? <span><small>Next payment, rank {next.item.daily_rank}</small><b>{words.amount(next.item.permitted_facts.TransactionAmt)}</b></span>
              : <span><small>Next payment, {count(next.undecided)} still waiting</small><b>Place {count(next.position)} in the queue</b></span>}
            <ArrowRight size={18} weight="bold" aria-hidden="true" /></button>}
          {!next && caughtUp && <p className="tiny">Every payment here is decided. Play the run on to release the next day.</p>}
        </OutcomePanel>}
        {closed && decision && !reveal && <p className="dock-note">Its outcome was not revealed before the review ended. The debrief has the totals.</p>}
      </>}
      {finish && <Ending finish={finish} />}
      <div className="keys">
        <label><input type="checkbox" role="switch" checked={shortcuts} onChange={(event) => onShortcuts(event.target.checked)} />Keyboard shortcuts</label>
        {shortcuts && <small><kbd>1</kbd> to <kbd>3</kbd> choose an action. <kbd>J</kbd> and <kbd>K</kbd> open the next or the previous payment.</small>}
      </div>
    </div>
  </section>;
}
