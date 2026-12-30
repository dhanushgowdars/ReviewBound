import { useEffect, useRef, type ReactNode } from "react";
import { actionOf, historicalWords, savedAt, type CaseWords } from "../caseWords";
import { CheckCircle, LockSimple, LockSimpleOpen, WarningCircle } from "../shell/icons";
import type { DecisionReceipt, RevealReceipt, UnresolvedMutation } from "../types";
import { Seal, type SealState } from "../visuals/Seal";

interface Props {
  decision: DecisionReceipt | null;
  reveal: RevealReceipt | null;
  /** Null until the person reveals it. The server keeps it until then. */
  outcome: 0 | 1 | null;
  words?: CaseWords;
  busy: boolean;
  unresolved: UnresolvedMutation;
  error: string | null;
  /** The outcome is revealed on the server, but it could not be read. The panel above offers the retry. */
  missing?: boolean;
  onReveal: () => void;
  onRecover: () => void;
  onRetry: () => void;
  /** What comes after a revealed outcome: the next payment. */
  children?: ReactNode;
}

/** The sealed outcome. It opens only on an explicit reveal, and only after a decision is saved. */
export default function OutcomePanel({
  decision, reveal, outcome, words = historicalWords, busy, unresolved, error, missing = false, onReveal, onRecover, onRetry, children,
}: Props) {
  const told = useRef<HTMLDivElement>(null), asked = useRef(false), open = outcome !== null;
  const state: SealState = open ? "open" : busy && unresolved === null ? "opening" : decision ? "ready" : "locked";
  useEffect(() => {
    if (!open || !asked.current) return;
    asked.current = false;
    const at = document.activeElement;
    if (!at || at === document.body) told.current?.focus({ preventScroll: true });
    // In a low window the way on can be below the edge of the panel.
    const ways = told.current?.closest(".dock")?.querySelectorAll<HTMLElement>(".next, .finish");
    ways?.[ways.length - 1]?.scrollIntoView?.({ block: "nearest" });
  }, [open]);
  const ask = (send: () => void) => () => { asked.current = true; send(); };

  return <section className="outcome" data-state={state} aria-label="Outcome">
    <div className="slip"><Seal state={state} />
      {open ? <div key="open" className="told" data-hit={outcome} ref={told} tabIndex={-1}>
        {outcome === 1 ? <WarningCircle size={26} weight="duotone" aria-hidden="true" /> : <CheckCircle size={26} weight="duotone" aria-hidden="true" />}
        <p><small>{words.outcomeLead}</small><b>{words.outcome(outcome)}</b></p></div>
        : <div key="shut" className="shut"><span className="core">{decision ? <LockSimpleOpen size={18} weight="bold" aria-hidden="true" /> : <LockSimple size={18} weight="bold" aria-hidden="true" />}</span>
          <p><b>{state === "opening" ? "Opening" : reveal ? (missing ? "Outcome not loaded" : "Loading the outcome") : decision ? "Ready to reveal" : "Outcome sealed"}</b>
            <small>{decision ? "Your decision is on record" : "Kept on the server until you decide"}</small></p></div>}
    </div>
    <div aria-live="polite">{open && <p className="cmp">{decision && <>You recorded <b>{actionOf(decision.action).verb.toLowerCase()}</b>. </>}{words.compare}
      {reveal && <small>Revealed {savedAt(reveal.revealed_at)}, audit record {reveal.audit_event_id}</small>}</p>}</div>
    {!open && unresolved ? <div className="unsure" role="alert">
      <p><b>{unresolved === "unknown" ? "Not sure it was revealed" : "It was not revealed"}</b>{error}</p>
      {unresolved === "unknown" ? <button type="button" className="go" onClick={ask(onRecover)} disabled={busy}>{busy ? "Checking" : "Check what is saved"}</button>
        : <button type="button" className="go" onClick={ask(onRetry)} disabled={busy}>{busy ? "Opening the seal" : "Send the same reveal again"}</button>}
    </div> : !open && decision && !reveal && <>
      <button type="button" className="go" onClick={ask(onReveal)} disabled={busy}>{busy ? "Opening the seal" : "Reveal the outcome"}</button>
      {error && <p className="tiny alarm" role="alert">{error}</p>}
    </>}
    {open && children}
  </section>;
}
