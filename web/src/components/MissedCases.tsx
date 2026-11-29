import type { MissedCasePage } from "../types";

interface Props {
  page: MissedCasePage | null;
  loading: boolean;
  error: string | null;
  onRetry: () => void;
  onPage: (offset: number) => void;
}

export default function MissedCases({ page, loading, error, onRetry, onPage }: Props) {
  if (loading) return <main className="after-period state-card">Loading completed-period outcomes...</main>;
  if (error) return <main className="after-period state-card"><p role="alert" className="error">{error}</p><button type="button" className="quiet" onClick={onRetry}>Retry completed-period review</button></main>;
  if (!page) return null;
  return (
    <main className="after-period" aria-labelledby="missed-cases-title">
      <header className="after-period-header">
        <div>
          <span className="context-badge">{page.context}</span>
          <p className="eyebrow">After-period review only</p>
          <h2 id="missed-cases-title">Completed-period historical outcomes</h2>
          <p>Irreversible completed replay - declared days {page.declared_start_day}-{page.declared_end_day}</p>
        </div>
        <span className="risk-badge">uncalibrated risk score</span>
      </header>
      <p className="separation-note">This released historical outcome view is separate from active investigator decisions. It does not reopen or edit the completed queue.</p>
      <section className="release-reconciliation" aria-label="Completed-period reconciliation">
        <div><span>Eligible scored rows</span><strong>{page.reconciliation.eligible_scored_rows}</strong></div>
        <div><span>Frozen selected queue</span><strong>{page.reconciliation.selected_rows}</strong></div>
        <div><span>Historical positives selected</span><strong>{page.reconciliation.selected_positive_rows}</strong></div>
        <div><span>Historical positives not selected</span><strong>{page.reconciliation.missed_positive_rows}</strong></div>
      </section>
      <p className="helper">{page.reconciliation.undecided_selected_rows} selected {page.reconciliation.undecided_selected_rows === 1 ? "case remains" : "cases remain"} undecided; their outcomes are not shown here.</p>
      {page.items.length === 0 ? <div className="state-card">No unselected historical positives exist in this replay's declared period.</div> : (
        <ol className="missed-list">
          {page.items.map((item) => <li key={item.transaction_id}>
            <div className="missed-title"><h3>Transaction {item.transaction_id}</h3><strong>Dataset label 1</strong></div>
            <p>Relative day {item.relative_day} - time {item.transaction_dt.toLocaleString()} - event {item.event_ordinal}</p>
            <dl>
              <div><dt>Dataset USD amount</dt><dd>{item.permitted_facts.TransactionAmt ?? "Missing"}</dd></div>
              <div><dt>Product</dt><dd>{item.permitted_facts.ProductCD ?? "Missing"}</dd></div>
              <div><dt>Risk score</dt><dd>{item.risk_score.toFixed(4)} ({item.risk_score_interpretation})</dd></div>
              <div><dt>Model</dt><dd>{item.provenance.model_version}</dd></div>
              <div><dt>Feature schema</dt><dd>{item.provenance.feature_version}</dd></div>
              <div><dt>Preprocessor</dt><dd>{item.provenance.preprocessor_version}</dd></div>
              <div><dt>Policy</dt><dd>{item.provenance.policy_version}</dd></div>
              <div><dt>Source hash</dt><dd><code>{item.provenance.source_hash}</code></dd></div>
            </dl>
          </li>)}
        </ol>
      )}
      <nav className="pagination" aria-label="Completed-period pagination">
        <button type="button" onClick={() => onPage(Math.max(0, page.offset - page.limit))} disabled={page.offset === 0}>Previous outcome page</button>
        <span>{page.total === 0 ? "0 released cases" : `${page.offset + 1}-${Math.min(page.offset + page.limit, page.total)} of ${page.total}`}</span>
        <button type="button" onClick={() => onPage(page.offset + page.limit)} disabled={page.offset + page.limit >= page.total}>Next outcome page</button>
      </nav>
    </main>
  );
}
