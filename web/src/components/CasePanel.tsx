import ContributionList from "./ContributionList";
import DecisionForm from "./DecisionForm";
import OutcomePanel from "./OutcomePanel";
import type {
  CaseItem, DecisionAction, PermittedFacts, UnresolvedMutation, WorkflowState,
} from "../types";

interface Props {
  item: CaseItem | null;
  loading: boolean;
  error: string | null;
  workflow?: WorkflowState | null;
  workflowLoading?: boolean;
  workflowError?: string | null;
  historicalOutcome?: 0 | 1 | null;
  decisionBusy?: boolean;
  decisionError?: string | null;
  decisionUnresolved?: UnresolvedMutation;
  onDecision?: (input: { action: DecisionAction; reason: string }) => void;
  onDecisionRecover?: () => void;
  onDecisionRetry?: () => void;
  revealBusy?: boolean;
  revealError?: string | null;
  revealUnresolved?: UnresolvedMutation;
  onReveal?: () => void;
  onRevealRecover?: () => void;
  onRevealRetry?: () => void;
}

const factLabels: Record<keyof PermittedFacts, string> = {
  TransactionAmt: "Transaction amount",
  ProductCD: "Product code",
  card1: "card1 masked attribute",
  card2: "card2 masked attribute",
  card3: "card3 masked attribute",
  card4: "card4 masked attribute",
  card5: "card5 masked attribute",
  card6: "card6 masked attribute",
  addr1: "addr1 masked attribute",
  addr2: "addr2 masked attribute",
  P_emaildomain: "P email-domain attribute",
  R_emaildomain: "R email-domain attribute",
};

function valueText(value: string | number | null): string {
  return value === null ? "Missing" : String(value);
}

function Provenance({ item }: { item: CaseItem }) {
  const rows = [
    ["Source", item.provenance.source_hash],
    ["Feature", `${item.provenance.feature_version} · ${item.provenance.feature_hash}`],
    ["Preprocessor", `${item.provenance.preprocessor_version} · ${item.provenance.preprocessor_hash}`],
    ["Model", `${item.provenance.model_version} · ${item.provenance.model_hash}`],
    ["Policy", `${item.provenance.policy_version} · ${item.provenance.policy_hash}`],
  ];
  return (
    <section className="provenance" aria-labelledby="provenance-title">
      <h3 id="provenance-title">Frozen provenance</h3>
      <dl>{rows.map(([label, value]) => (
        <div key={label}><dt>{label}</dt><dd><code>{value}</code></dd></div>
      ))}</dl>
    </section>
  );
}

export default function CasePanel({
  item, loading, error, workflow, workflowLoading = false, workflowError = null,
  historicalOutcome = null, decisionBusy = false, decisionError = null,
  decisionUnresolved = null, onDecision = () => {}, onDecisionRecover = () => {},
  onDecisionRetry = () => {}, revealBusy = false, revealError = null,
  revealUnresolved = null, onReveal = () => {}, onRevealRecover = () => {},
  onRevealRetry = () => {},
}: Props) {
  return (
    <main className="case-panel" aria-live="polite">
      <header className="case-context">
        <span className="context-badge">IEEE-CIS historical replay</span>
        <span className="risk-badge">uncalibrated risk score</span>
      </header>
      {loading ? <div className="state-card">Loading case…</div> : error ? (
        <div className="state-card error" role="alert">{error}</div>
      ) : !item ? <div className="state-card">Select a released case to inspect its saved evidence.</div> : (
        <article>
          <header className="case-title">
            <div>
              <p className="eyebrow">Relative day {item.relative_day} · event {item.event_ordinal}</p>
              <h2>Case {item.transaction_id}</h2>
              <p>Relative time {item.transaction_dt.toLocaleString()} seconds</p>
            </div>
            <div className="score-block" aria-label="uncalibrated risk score">
              <span>uncalibrated ranking signal</span>
              <strong>{item.risk_score.toFixed(6)}</strong>
              <small>Ordering signal only</small>
            </div>
          </header>

          <section className="selection-summary" aria-label="Queue selection">
            <div><span>Daily rank</span><strong>{item.daily_rank} / {item.daily_capacity}</strong></div>
            <div><span>Dataset amount</span><strong>Dataset USD {item.permitted_facts.TransactionAmt?.toFixed(2) ?? "Missing"}</strong></div>
            <div className="selection-reason"><span>Selection reason</span><strong>{item.selection_reason}</strong></div>
          </section>

          <section className="case-why" aria-label="Why this case entered the queue">
            <div><p className="eyebrow">Why this case is here</p><strong>Selected by the frozen daily review policy</strong></div>
            <p>The score orders the fixed review budget; it does not state the recorded outcome.</p>
          </section>

          <section aria-labelledby="facts-title">
            <div className="section-heading">
              <div><p className="eyebrow">Saved inputs</p><h3 id="facts-title">Permitted facts</h3></div>
              <span>{item.missing_fields.length} explicitly missing</span>
            </div>
            <dl className="facts-grid primary-facts">
              {(Object.keys(factLabels) as (keyof PermittedFacts)[]).slice(0, 4).map((key) => (
                <div key={key} data-testid={`fact-${key}`} className={item.permitted_facts[key] === null ? "is-missing" : ""}>
                  <dt>{factLabels[key]}</dt><dd>{valueText(item.permitted_facts[key])}</dd>
                </div>
              ))}
            </dl>
            <details className="technical-disclosure additional-facts">
              <summary>Additional permitted facts <span>({Object.keys(factLabels).length - 4})</span></summary>
              <dl className="facts-grid">
                {(Object.keys(factLabels) as (keyof PermittedFacts)[]).slice(4).map((key) => (
                  <div key={key} data-testid={`fact-${key}`} className={item.permitted_facts[key] === null ? "is-missing" : ""}>
                    <dt>{factLabels[key]}</dt><dd>{valueText(item.permitted_facts[key])}</dd>
                  </div>
                ))}
              </dl>
            </details>
          </section>

          <section className="version-strip" aria-label="Explanation versions">
            <span>Attached: {item.attached_explanation_version ?? "Unavailable"}</span>
            <span>Historical marker: {item.explanation_version}</span>
          </section>
          <ContributionList explanation={item.explanation} />
          <details className="technical-disclosure provenance-disclosure">
            <summary>Technical provenance and frozen versions</summary>
            <Provenance item={item} />
          </details>
          {workflow !== undefined && (
            <section className="workflow-section" aria-label="Decision and reveal workflow">
              {workflowLoading ? <div className="state-card">Recovering saved workflow…</div> : workflowError ? (
                <div className="state-card error" role="alert">{workflowError}</div>
              ) : (
                <>
                  <DecisionForm decision={workflow?.decision ?? null}
                    busy={decisionBusy} unresolved={decisionUnresolved}
                    error={decisionError} onSubmit={onDecision}
                    onRecover={onDecisionRecover} onRetry={onDecisionRetry} />
                  <OutcomePanel decision={workflow?.decision ?? null}
                    reveal={workflow?.reveal ?? null} historicalOutcome={historicalOutcome}
                    busy={revealBusy} unresolved={revealUnresolved}
                    error={revealError} onReveal={onReveal}
                    onRecover={onRevealRecover} onRetry={onRevealRetry} />
                </>
              )}
            </section>
          )}
        </article>
      )}
    </main>
  );
}
