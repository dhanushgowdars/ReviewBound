import * as m from "motion/react-m";
import { type FormEvent, useEffect, useLayoutEffect, useRef, useState } from "react";
import { ACTIONS, actionOf, NOT_AN_ACTION, REASON_LIMIT, savedAt } from "../caseWords";
import type { DecisionAction, DecisionReceipt, UnresolvedMutation } from "../types";
import { count } from "../visuals/format";

interface Props {
  decision: DecisionReceipt | null;
  busy: boolean;
  /** The saved state is still on its way. The draft shows, and nothing can be sent. */
  waiting?: boolean;
  unresolved: UnresolvedMutation;
  error: string | null;
  onSubmit: (input: { action: DecisionAction; reason: string }) => void;
  onRecover: () => void;
  onRetry: () => void;
  /** When set, an unsaved choice and reason survive a refresh until the decision is saved. */
  draftKey?: string;
  /** Keys 1 to 3 choose an action. */
  shortcuts?: boolean;
  /** Tells the panel when a choice and a reason are both there. */
  onReady?: (ready: boolean) => void;
}

interface Draft { action: DecisionAction | null; reason: string; }
const EMPTY: Draft = { action: null, reason: "" };

/** An older draft was the reason alone, as plain text. */
function readDraft(key?: string): Draft {
  if (!key) return EMPTY;
  let text: string | null = null;
  try { text = sessionStorage.getItem(key); } catch { return EMPTY; }
  if (!text) return EMPTY;
  try {
    const saved = JSON.parse(text) as Partial<Draft> | null;
    if (saved && typeof saved === "object" && typeof saved.reason === "string") {
      return { action: ACTIONS.some((action) => action.value === saved.action) ? saved.action! : null, reason: saved.reason };
    }
  } catch { /* Plain text. */ }
  return { action: null, reason: text };
}

/** True where a key is being typed into something, or belongs to a browser command. */
export const isTyping = (event: KeyboardEvent) => event.ctrlKey || event.metaKey || event.altKey
  || (event.target instanceof Element && event.target.closest("textarea, select, input:not([type=radio]), [contenteditable]") !== null);

/** The judgement: one of three actions and a reason. Once saved it is a receipt that cannot be changed. */
export default function DecisionForm({
  decision, busy, waiting = false, unresolved, error, onSubmit, onRecover, onRetry, draftKey, shortcuts = false, onReady,
}: Props) {
  const [draft, setDraft] = useState<Draft>(() => readDraft(draftKey));
  const [validation, setValidation] = useState<string | null>(null);
  const receipt = useRef<HTMLDivElement>(null), sent = useRef(false);
  const { action, reason } = draft, ready = action !== null && reason.trim() !== "";
  const locked = busy || waiting || unresolved !== null;

  useEffect(() => {
    if (!draftKey) return;
    try {
      if (decision) sessionStorage.removeItem(draftKey);
      else if (action || reason) sessionStorage.setItem(draftKey, JSON.stringify(draft));
      else if (!waiting) sessionStorage.removeItem(draftKey);
    } catch {
      // Storage can be off. The draft then lasts as long as the page.
    }
  }, [draftKey, decision, draft, waiting]);
  useEffect(() => { onReady?.(ready); }, [ready, onReady]);

  // The button that was pressed is gone once the decision is saved, so the focus moves to the receipt.
  useEffect(() => {
    if (!decision || !sent.current) return;
    sent.current = false;
    const at = document.activeElement;
    if (!at || at === document.body) receipt.current?.focus({ preventScroll: true });
  }, [decision]);

  const choose = (next: DecisionAction) => { setDraft((current) => ({ ...current, action: next })); setValidation(null); };
  // A layout effect, so a key works from the moment the form looks ready.
  useLayoutEffect(() => {
    if (!shortcuts || decision || locked) return;
    const press = (event: KeyboardEvent) => {
      const chosen = ["1", "2", "3"].indexOf(event.key);
      if (chosen < 0 || isTyping(event)) return;
      choose(ACTIONS[chosen].value);
    };
    document.addEventListener("keydown", press);
    return () => document.removeEventListener("keydown", press);
  }, [shortcuts, decision, locked]);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (locked) return;
    if (!action || !reason.trim()) {
      setValidation(!action && !reason.trim() ? "Choose an action and write a reason first." : !action ? "Choose an action first." : "Write a reason first.");
      return;
    }
    setValidation(null); sent.current = true;
    onSubmit({ action, reason: reason.trim() });
  };

  if (decision) {
    const saved = actionOf(decision.action), Glyph = saved.icon;
    return <div className="decide"><div className="receipt" ref={receipt} tabIndex={-1} role="group" aria-label="Recorded decision">
      <p><Glyph size={19} weight="bold" aria-hidden="true" /><b>{saved.verb}</b></p>
      <blockquote tabIndex={0} aria-label="Your reason">{decision.reason}</blockquote>
      <dl><div><dt>Recorded</dt><dd><time dateTime={decision.decided_at}>{savedAt(decision.decided_at)}</time></dd></div>
        <div><dt>Audit record</dt><dd>{decision.audit_event_id}</dd></div></dl>
      <small>Kept in ReviewBound only, and it cannot be changed. The payment was not changed and nobody was contacted.</small>
    </div></div>;
  }

  return <form className="decide" onSubmit={submit} aria-label="Decision" aria-busy={busy || undefined} noValidate>
    <fieldset disabled={locked}>
      <legend className="sr-only">Action</legend>
      {ACTIONS.map(({ value, verb, help, icon: Glyph }, index) => <label key={value} data-on={action === value || undefined}>
        <input type="radio" name="decision-action" value={value} checked={action === value} onChange={() => choose(value)} aria-label={verb} aria-describedby={`${value}-help`} />
        {action === value && <m.i layoutId="choice" aria-hidden="true" transition={{ duration: 0.2, ease: [0.23, 1, 0.32, 1] }} />}
        <Glyph size={19} weight={action === value ? "bold" : "regular"} aria-hidden="true" />
        <span><b>{verb}</b><small id={`${value}-help`}>{help}</small></span>
        {shortcuts && <kbd aria-hidden="true" title={`Key ${index + 1}`}>{index + 1}</kbd>}
      </label>)}
    </fieldset>
    <div className="why">
      <p><label htmlFor="reason">Reason</label><small id="reason-length">{reason.length ? `${count(reason.length)} of ${count(REASON_LIMIT)}` : "Required"}</small></p>
      <textarea id="reason" rows={4} maxLength={REASON_LIMIT} disabled={locked} value={reason} placeholder="What in the evidence led you here?"
        aria-describedby="reason-length" onChange={(event) => { const text = event.target.value; setDraft((current) => ({ ...current, reason: text })); setValidation(null); }} />
    </div>
    {unresolved ? <div className="unsure" role="alert">
      <p><b>{unresolved === "unknown" ? "Not sure it was recorded" : "It was not recorded"}</b>{error}</p>
      {unresolved === "unknown" ? <button type="button" className="go" onClick={onRecover} disabled={busy}>{busy ? "Checking" : "Check what is saved"}</button>
        : <button type="button" className="go" onClick={() => { sent.current = true; onRetry(); }} disabled={busy}>{busy ? "Recording" : "Send the same decision again"}</button>}
    </div> : <>
      <button type="submit" className="go" disabled={busy || waiting} data-dim={!ready || undefined}>{busy ? "Recording" : "Record decision"}</button>
      {validation || error ? <p className="tiny alarm" role="alert">{validation ?? error}</p>
        : <p className="tiny">A recorded decision cannot be changed. {NOT_AN_ACTION}</p>}
    </>}
  </form>;
}
