import type {
  DecisionReceipt, RevealReceipt, UnresolvedMutation,
} from "../types";

interface Props {
  decision: DecisionReceipt | null;
  reveal: RevealReceipt | null;
  historicalOutcome: 0 | 1 | null;
  busy: boolean;
  unresolved: UnresolvedMutation;
  error: string | null;
  onReveal: () => void;
  onRecover: () => void;
  onRetry: () => void;
}

export default function OutcomePanel({
  decision, reveal, historicalOutcome, busy, unresolved, error,
  onReveal, onRecover, onRetry,
}: Props) {
  return (
    <section className="workflow-card outcome-card" aria-labelledby="outcome-title">
      <p className="eyebrow">Restricted historical evidence</p>
      <h3 id="outcome-title">Recorded outcome <span className="sr-only">Historical dataset outcome</span></h3>
      <p className="separation-note">
        Analyst judgment remains separate from the historical dataset outcome.
      </p>
      {historicalOutcome === null ? (
        <p className="muted">
          {decision
            ? "Locked until you explicitly reveal and persist it."
            : "Save a decision before reveal is permitted."}
        </p>
      ) : (
        <div className="outcome-receipt">
          <strong>Dataset label {historicalOutcome}</strong>
          <span>Historical replay label; not a payment action.</span>
          {reveal && <span>Audit receipt {reveal.audit_event_id}</span>}
        </div>
      )}
      {error && <p role="alert" className="inline-error">{error}</p>}
      {historicalOutcome === null && (unresolved === "unknown" ? (
        <button type="button" className="primary" onClick={onRecover} disabled={busy}>
          Recover saved reveal
        </button>
      ) : unresolved === "retry-ready" ? (
        <button type="button" className="primary" onClick={onRetry} disabled={busy}>
          Retry exact reveal request
        </button>
      ) : (
        <button type="button" className="primary" aria-label="Reveal historical outcome" onClick={onReveal}
          disabled={!decision || busy || Boolean(reveal)}>
          {busy ? "Persisting reveal…" : "Reveal recorded outcome"}
        </button>
      ))}
    </section>
  );
}
