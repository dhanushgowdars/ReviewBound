import { FormEvent, useState } from "react";
import type {
  DecisionAction, DecisionReceipt, UnresolvedMutation,
} from "../types";

interface Props {
  decision: DecisionReceipt | null;
  busy: boolean;
  unresolved: UnresolvedMutation;
  error: string | null;
  onSubmit: (input: { action: DecisionAction; reason: string }) => void;
  onRecover: () => void;
  onRetry: () => void;
}

const actions: Array<{ value: DecisionAction; label: string }> = [
  { value: "dismiss", label: "Dismiss" },
  { value: "investigate", label: "Investigate" },
  { value: "escalate", label: "Escalate" },
];

export default function DecisionForm({
  decision, busy, unresolved, error, onSubmit, onRecover, onRetry,
}: Props) {
  const [action, setAction] = useState<DecisionAction | null>(null);
  const [reason, setReason] = useState("");
  const [validation, setValidation] = useState<string | null>(null);

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const trimmed = reason.trim();
    if (!action || !trimmed) {
      setValidation("Choose an action and provide a nonblank reason.");
      return;
    }
    setValidation(null);
    onSubmit({ action, reason: trimmed });
  };

  if (decision) {
    return (
      <section className="workflow-card decision-receipt" aria-labelledby="saved-decision-title">
        <p className="eyebrow">Server-confirmed analyst judgment</p>
        <h3 id="saved-decision-title">Saved analyst decision</h3>
        <p className="workflow-lede">This decision is durable and can be recovered after refresh. The recorded outcome is still separate.</p>
        <dl>
          <div><dt>Action</dt><dd>{decision.action}</dd></div>
          <div><dt>Normalized reason</dt><dd>{decision.reason}</dd></div>
          <div><dt>Decision ID</dt><dd><code>{decision.decision_id}</code></dd></div>
          <div><dt>Audit</dt><dd>Audit receipt {decision.audit_event_id}</dd></div>
          <div><dt>Saved</dt><dd>{decision.decided_at}</dd></div>
        </dl>
      </section>
    );
  }

  const locked = busy || unresolved !== null;
  return (
    <section className="workflow-card" aria-labelledby="decision-title">
      <p className="eyebrow">Analyst judgment</p>
      <h3 id="decision-title">Your decision <span className="sr-only">Record a reasoned decision</span></h3>
      <p className="workflow-lede">Choose one supported action and explain the evidence you used. The historical outcome stays hidden.</p>
      <form onSubmit={submit}>
        <fieldset disabled={locked}>
          <legend>Decision action</legend>
          <div className="action-options">
            {actions.map((item) => (
              <label key={item.value}>
                <input type="radio" name="decision-action" value={item.value}
                  checked={action === item.value}
                  onChange={() => setAction(item.value)} />
                {item.label}
              </label>
            ))}
          </div>
          <label htmlFor="analyst-reason">Analyst reason</label>
          <textarea id="analyst-reason" value={reason}
            onChange={(event) => setReason(event.target.value)} rows={3} />
        </fieldset>
        {validation && <p role="alert" className="inline-error">{validation}</p>}
        {error && <p role="alert" className="inline-error">{error}</p>}
        {unresolved === "unknown" ? (
          <button type="button" className="primary" onClick={onRecover} disabled={busy}>
            Recover saved decision
          </button>
        ) : unresolved === "retry-ready" ? (
          <button type="button" className="primary" onClick={onRetry} disabled={busy}>
            Retry exact decision request
          </button>
        ) : (
          <button type="submit" className="primary" disabled={busy}>
            {busy ? "Saving decision…" : "Save decision"}
          </button>
        )}
      </form>
    </section>
  );
}
