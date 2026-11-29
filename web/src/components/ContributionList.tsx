import type { Contribution, ModelExplanation } from "../types";

function signed(value: number): string {
  return value < 0 ? `−${Math.abs(value).toFixed(6)}` : `+${value.toFixed(6)}`;
}

function sourceValue(item: Contribution): string {
  if (item.missing || item.actual_value === null) return "Missing";
  return String(item.actual_value);
}

function AssociationGroup({ title, items }: { title: string; items: Contribution[] }) {
  return (
    <section className="association-group" aria-labelledby={`association-${title}`}>
      <h4 id={`association-${title}`}>{title}</h4>
      {items.length === 0 ? <p className="muted">No associations in this direction.</p> : (
        <ol className="association-list">
          {items.map((item) => (
            <li key={item.group}>
              <div>
                <strong>{item.display_name}</strong>
                <span className="source-value">Value: {sourceValue(item)}</span>
              </div>
              <data className={item.contribution < 0 ? "negative" : "positive"} value={item.contribution}>
                {signed(item.contribution)}
              </data>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

export default function ContributionList({ explanation }: { explanation: ModelExplanation | null }) {
  if (!explanation) {
    return (
      <section className="explanation-card" aria-labelledby="model-associations-title">
        <h3 id="model-associations-title">Model associations</h3>
        <p className="empty-state">Model associations unavailable for this saved case.</p>
      </section>
    );
  }
  return (
    <section className="explanation-card" aria-labelledby="model-associations-title">
      <div className="section-heading">
        <div>
          <p className="eyebrow">Frozen model evidence</p>
          <h3 id="model-associations-title">Top model associations</h3>
        </div>
        <code>{explanation.explanation_version}</code>
      </div>
      <p className="explanation-note">{explanation.interpretation}</p>
      <div className="association-columns">
        <AssociationGroup title="Positive associations" items={explanation.top_positive} />
        <AssociationGroup title="Negative associations" items={explanation.top_negative} />
      </div>
      <dl className="compact-metrics" aria-label="Complete explanation reconciliation">
        <div><dt>Base value</dt><dd>{explanation.base_value.toFixed(6)}</dd></div>
        <div><dt>Raw margin</dt><dd>{explanation.raw_margin.toFixed(6)}</dd></div>
        <div><dt>Reconciliation error</dt><dd>{explanation.reconciliation_error.toExponential(2)}</dd></div>
      </dl>
    </section>
  );
}
