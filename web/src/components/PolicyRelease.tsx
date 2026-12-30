import { FormEvent, useEffect, useRef, useState } from "react";
import * as api from "../api";
import type {
  PolicyLabAmountCoverage, PolicyLabBreakEvenState, PolicyLabCapacity, PolicyLabCell,
  PolicyLabInterval, PolicyLabRankerId, PolicyLabRelease, PolicyLabScenarioRequest,
  PolicyLabScenarioResponse,
} from "../types";

const FIXED_RELEASE = "p4-t6-development-validation-v1";
const CAPACITY_LABELS: Record<PolicyLabCapacity, string> = {
  "0.005": "0.5%", "0.01": "1%", "0.02": "2%", "0.05": "5%",
};
const RANKER_LABELS: Record<PolicyLabRankerId, string> = {
  historical_amount_rule: "Historical amount rule",
  lightgbm_selected_626: "Frozen LightGBM 626",
};

const integer = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
const decimal = new Intl.NumberFormat("en-US", { maximumFractionDigits: 3 });
const points = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const percent = new Intl.NumberFormat("en-US", { style: "percent", minimumFractionDigits: 2,
  maximumFractionDigits: 2 });

function equivalentUnsignedDecimal(left: string, right: string): boolean {
  const canonical = (value: string) => {
    if (!/^[0-9]+(?:\.[0-9]+)?$/.test(value)) return null;
    const [whole, fraction = ""] = value.split(".");
    const normalizedWhole = whole.replace(/^0+(?=\d)/, "");
    const normalizedFraction = fraction.replace(/0+$/, "");
    return normalizedFraction ? `${normalizedWhole}.${normalizedFraction}` : normalizedWhole;
  };
  const normalizedLeft = canonical(left), normalizedRight = canonical(right);
  return normalizedLeft !== null && normalizedLeft === normalizedRight;
}

function metric(value: PolicyLabInterval, kind: "percent" | "number" | "points") {
  if (value.point === null) return <span className="undefined-value">Undefined ({value.defined_draws} defined draws)</span>;
  const format = kind === "percent" ? percent.format : kind === "points"
    ? (part: number) => `${points.format(part * 100)} percentage points` : decimal.format;
  const bounds = value.lower === null || value.upper === null
    ? "interval undefined"
    : `95% interval ${format(value.lower)}–${format(value.upper)}`;
  return <><strong>{format(value.point)}</strong><small>{bounds} · {integer.format(value.defined_draws)} draws</small></>;
}

function amountCoverage(label: string, value: PolicyLabAmountCoverage) {
  return <div><dt>{label}</dt><dd>{integer.format(value.known_count)} known · {integer.format(value.missing_count)} missing</dd>
    <dd>{decimal.format(value.known_amount_sum_dataset_usd)} dataset USD known amount</dd></div>;
}

function FrozenHeadline({ release }: { release: PolicyLabRelease }) {
  const rule = release.cells.find((cell) => cell.ranker_id === "historical_amount_rule" && cell.capacity === "0.01");
  const model = release.cells.find((cell) => cell.ranker_id === "lightgbm_selected_626" && cell.capacity === "0.01");
  if (!rule || !model) return <p className="frozen-headline unavailable">Frozen 1% summary unavailable in this release.</p>;
  const labelledDifference = model.tp - rule.tp;
  const unnecessaryDifference = rule.fp - model.fp;
  const labelled = labelledDifference === 0 ? "the same number of labelled-positive transactions"
    : `${integer.format(Math.abs(labelledDifference))} ${labelledDifference > 0 ? "more" : "fewer"} labelled-positive transactions`;
  const unnecessary = unnecessaryDifference === 0 ? "the same number of false positives"
    : `${integer.format(Math.abs(unnecessaryDifference))} ${unnecessaryDifference > 0 ? "fewer" : "more"} false positives`;
  const maxFound = Math.max(model.tp, rule.tp, 1);
  return <div className="policy-summary-layout">
    <section className="policy-summary-card" aria-label="Frozen 1% policy comparison">
      <p className="eyebrow">Measured · development validation</p><h2>Review outcomes at 1% capacity</h2>
      <p className="policy-summary-subtitle">Labelled-positive transactions found</p>
      <div className="policy-summary-bars" aria-label="Labelled-positive transactions found">
        <div><span>Frozen model</span><strong>{integer.format(model.tp)}</strong><i style={{ width: `${model.tp / maxFound * 100}%` }} /></div>
        <div><span>Amount rule</span><strong>{integer.format(rule.tp)}</strong><i style={{ width: `${rule.tp / maxFound * 100}%` }} /></div>
      </div>
      <p className="frozen-headline">{labelled} · {unnecessary}</p>
    </section>
    <section className="policy-capacity-card" aria-label="Equal review capacity">
      <p className="eyebrow">Equal review capacity</p><h2>{model.reviewed === rule.reviewed ? integer.format(model.reviewed) : "Unequal"}</h2>
      <p>transactions reviewed by each approach</p>
      <dl><div><dt>Model precision</dt><dd>{model.precision.point === null ? "Unavailable" : percent.format(model.precision.point)}</dd></div>
        <div><dt>Model recall</dt><dd>{model.recall.point === null ? "Unavailable" : percent.format(model.recall.point)}</dd></div></dl>
      <small>Frozen LightGBM · development validation</small>
    </section>
  </div>;
}

type ChartMetric = "precision" | "recall";
function PolicyComparisonChart({ release }: { release: PolicyLabRelease }) {
  const [chartMetric, setChartMetric] = useState<ChartMetric>("precision");
  const chartViewport = useRef<HTMLDivElement>(null);
  const [plotWidth, setPlotWidth] = useState(640);
  useEffect(() => {
    const element = chartViewport.current;
    if (!element) return;
    const update = () => setPlotWidth(Math.max(320, Math.min(640, Math.round(element.clientWidth))));
    update();
    if (typeof ResizeObserver === "undefined") return;
    const observer = new ResizeObserver(update);
    observer.observe(element);
    return () => observer.disconnect();
  }, []);
  const rankers: PolicyLabRankerId[] = ["historical_amount_rule", "lightgbm_selected_626"];
  const pointFor = (ranker: PolicyLabRankerId, capacity: PolicyLabCapacity, selectedMetric: ChartMetric) => {
    const value = release.cells.find((cell) => cell.ranker_id === ranker && cell.capacity === capacity)?.[selectedMetric].point;
    return typeof value === "number" && Number.isFinite(value) && value >= 0 && value <= 1 ? value : null;
  };
  const point = (ranker: PolicyLabRankerId, capacity: PolicyLabCapacity) => pointFor(ranker, capacity, chartMetric);
  const maximum = Math.max(.1, Math.ceil(Math.max(...rankers.flatMap((ranker) =>
    release.capacities.map((capacity) => point(ranker, capacity) ?? 0))) * 10) / 10);
  const x = (index: number) => 42 + index * ((plotWidth - 84) / 3);
  const y = (value: number) => 14 + (1 - value / maximum) * 150;
  const description = `${chartMetric === "precision" ? "Precision" : "Recall"} point values for the historical amount rule and frozen LightGBM at the four approved capacities. Undefined points are omitted, not plotted as zero.`;
  return <><section className="comparison-chart" aria-labelledby="comparison-chart-title">
    <div className="chart-heading"><div><p className="eyebrow">Immutable point values</p><h3 id="comparison-chart-title">Precision and recall across approved capacities</h3></div>
      <div className="chart-metric-switch" role="group" aria-label="Chart metric">
        {(["precision", "recall"] as const).map((item) => <button key={item} type="button"
          aria-pressed={chartMetric === item} onClick={() => setChartMetric(item)}>{item === "precision" ? "Precision" : "Recall"}</button>)}
      </div></div>
    <p id="comparison-chart-description" className="chart-description">{description}</p>
    <div ref={chartViewport} className="chart-viewport" role="region" aria-label="Capacity chart" tabIndex={0}>
    <svg className="policy-chart" viewBox={`0 0 ${plotWidth} 210`} role="img"
      aria-labelledby="comparison-chart-title comparison-chart-description">
      {[0, maximum / 2, maximum].map((tick) => <g key={tick}><line x1="38" x2={plotWidth - 28} y1={y(tick)} y2={y(tick)} className="chart-grid" />
        <text x="32" y={y(tick) + 4} textAnchor="end">{`${Math.round(tick * 1000) / 10}%`}</text></g>)}
      {release.capacities.map((capacity, index) => <text key={capacity} x={x(index)} y="198" textAnchor="middle">{CAPACITY_LABELS[capacity]}</text>)}
      {rankers.map((ranker) => {
        const values = release.capacities.map((capacity) => point(ranker, capacity));
        return <g key={ranker} className={ranker === "historical_amount_rule" ? "chart-rule" : "chart-model"}>
          {values.slice(0, -1).map((value, index) => value !== null && values[index + 1] !== null
            ? <line key={index} x1={x(index)} y1={y(value)} x2={x(index + 1)} y2={y(values[index + 1]!)} className="chart-series" /> : null)}
          {values.map((value, index) => value === null ? null : ranker === "historical_amount_rule"
            ? <rect key={index} x={x(index) - 5} y={y(value) - 5} width="10" height="10"><title>{RANKER_LABELS[ranker]}, {CAPACITY_LABELS[release.capacities[index]]}: {percent.format(value)}</title></rect>
            : <circle key={index} cx={x(index)} cy={y(value)} r="5"><title>{RANKER_LABELS[ranker]}, {CAPACITY_LABELS[release.capacities[index]]}: {percent.format(value)}</title></circle>)}</g>;
      })}
    </svg></div>
    <div className="chart-legend" aria-label="Chart legend"><span className="legend-rule">Square, dashed: Historical amount rule</span><span className="legend-model">Circle, solid: Frozen LightGBM 626</span></div>
  </section><section className="capacity-values-panel" aria-labelledby="capacity-values-title"><div className="policy-section-heading"><div><p className="eyebrow">Artifact values</p><h3 id="capacity-values-title">Exact values at all four capacities</h3></div><span>Precision and recall</span></div>
    <div className="chart-table-wrap" role="region" aria-label="Exact chart values; scroll horizontally on narrow screens" tabIndex={0}><table><caption>Measured point values · development validation</caption>
      <thead><tr><th scope="col">Ranker</th><th scope="col">Metric</th>{release.capacities.map((capacity) => <th scope="col" key={capacity}>{CAPACITY_LABELS[capacity]}</th>)}</tr></thead>
      <tbody>{rankers.flatMap((ranker) => (["precision", "recall"] as const).map((selectedMetric) => <tr key={`${ranker}-${selectedMetric}`}><th scope="row">{RANKER_LABELS[ranker]}</th><td>{selectedMetric === "precision" ? "Precision" : "Recall"}</td>{release.capacities.map((capacity) => {
        const value = pointFor(ranker, capacity, selectedMetric); return <td key={capacity}>{value === null ? "Undefined — not plotted" : percent.format(value)}</td>;
      })}</tr>))}</tbody></table></div>
  </section></>;
}

function MetricCard({ cell }: { cell: PolicyLabCell }) {
  const headroom = cell.capacity_ceiling.maximum_found - cell.tp;
  return <article className="policy-ranker-card" aria-label={RANKER_LABELS[cell.ranker_id]}>
    <header><p className="eyebrow">Measured artifact cell</p><h3>{RANKER_LABELS[cell.ranker_id]}</h3>
      <code>{cell.ranker_id}</code></header>
    <strong className="review-count">{integer.format(cell.reviewed)} reviewed</strong>
    <dl className="confusion-grid">
      <div><dt>True positives</dt><dd>{integer.format(cell.tp)}</dd></div>
      <div><dt>False positives</dt><dd>{integer.format(cell.fp)}</dd></div>
      <div><dt>False negatives</dt><dd>{integer.format(cell.fn)}</dd></div>
      <div><dt>True negatives</dt><dd>{integer.format(cell.tn)}</dd></div>
    </dl>
    <dl className="policy-metrics">
      <div><dt>Precision</dt><dd>{metric(cell.precision, "percent")}</dd></div>
      <div><dt>Recall</dt><dd>{metric(cell.recall, "percent")}</dd></div>
      <div><dt>False positives / 1,000</dt><dd>{metric(cell.false_positives_per_1000, "number")}</dd></div>
    </dl>
    <section className="ceiling-strip" aria-label="Capacity ceiling and headroom">
      <div><span>Maximum possible found</span><strong>{integer.format(cell.capacity_ceiling.maximum_found)}</strong></div>
      <div><span>Ceiling recall</span><strong>{percent.format(cell.capacity_ceiling.ceiling_recall)}</strong></div>
      <div><span>Found / ceiling</span><strong>{percent.format(cell.capacity_ceiling.actual_found_divided_by_maximum)}</strong></div>
      <div><span>Headroom to ceiling</span><strong>{integer.format(headroom)} labels</strong></div>
    </section>
    <details><summary>Historical amount coverage</summary><dl className="coverage-list">
      {amountCoverage("Found positive labels", cell.amount_coverage.found_positives)}
      {amountCoverage("Missed positive labels", cell.amount_coverage.missed_positives)}
      {amountCoverage("False positives", cell.amount_coverage.unnecessary_reviews)}
      {amountCoverage("Cohort positive labels", cell.amount_coverage.cohort_positives)}
    </dl></details>
  </article>;
}

const breakEvenLabels: Record<PolicyLabBreakEvenState, string> = {
  calculated: "Calculated threshold", no_finite_break_even: "No finite break-even",
  undefined_indifferent: "Undefined — indifferent", zero_cost_break_even: "Zero-cost break-even",
  impossible_above_100_percent: "Impossible above 100%", already_non_worse_at_zero_percent: "Already non-worse at 0%",
  incomplete_amount_coverage: "Incomplete amount coverage",
};

function readableThreshold(raw: string | null): string {
  if (raw === null) return "No numeric threshold";
  const value = Number(raw);
  if (!Number.isFinite(value)) return "Threshold unavailable";
  const percentage = value * 100;
  if (percentage > 0 && percentage < .01) return "Below 0.01% assumed prevention";
  return `${new Intl.NumberFormat("en-US", { maximumFractionDigits: 2 }).format(percentage)}% assumed prevention`;
}

function displayAmount(raw: string): string {
  const value = Number(raw);
  return Number.isFinite(value) ? new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(value) : raw;
}

function ScenarioResult({ value }: { value: PolicyLabScenarioResponse }) {
  const terms = value.formula_terms;
  return <div className="scenario-result" aria-live="polite">
    <div className={`scenario-status ${value.estimate_status === "complete" ? "" : "incomplete"}`}>
      <span className="scenario-result-kicker">Illustrative estimate · assumed, not measured</span>
      <strong>{displayAmount(value.estimated_scenario_value_dataset_usd)} <em>dataset USD</em></strong>
      <small>{value.estimate_status === "complete" ? "Complete known amount coverage" :
        `Incomplete amount coverage — ${value.measured.found_positive_amount_coverage.missing_count} found-positive amount(s) missing`}</small>
      <div className="scenario-equation" aria-label="Illustrative calculation terms">
        <div><span>Assumed associated amount</span><strong>{displayAmount(terms.prevention_fraction_times_known_found_positive_amount_dataset_usd)}</strong></div>
        <div><span>Review cost</span><strong>−{displayAmount(terms.review_cost_times_reviews)}</strong></div>
        <div><span>False-positive friction</span><strong>−{displayAmount(terms.false_positive_friction_times_unnecessary_reviews)}</strong></div>
      </div>
    </div>
    <section className="break-even" aria-labelledby="break-even-title"><div className="scenario-section-head"><p className="eyebrow">Illustrative thresholds</p><h3 id="break-even-title">What extra review capacity would require</h3></div>
      <div className="break-even-grid">{value.marginal_break_even.map((item) => <article key={`${item.from_capacity}-${item.to_capacity}`}>
        <strong>{CAPACITY_LABELS[item.from_capacity]} → {CAPACITY_LABELS[item.to_capacity]}</strong>
        <span>{breakEvenLabels[item.state]}</span>
        <p>{readableThreshold(item.break_even_prevention_fraction)}</p>
      </article>)}</div>
    </section>
  </div>;
}

function ScenarioTechnical({ value }: { value: PolicyLabScenarioResponse }) {
  const terms = value.formula_terms;
  return <details className="scenario-technical"><summary>Exact calculation and amount coverage</summary>
      <p>Exact scenario estimate: {value.estimated_scenario_value_dataset_usd} dataset USD</p>
      <p className="formula-line"><strong>Formula:</strong> assumed prevented associated amount − review cost − false-positive friction</p>
      <dl className="formula-terms">
        <div><dt>Prevention fraction × known found-positive amount</dt><dd>{terms.prevention_fraction_times_known_found_positive_amount_dataset_usd} dataset USD</dd></div>
        <div><dt>Review cost × reviews</dt><dd>{terms.review_cost_times_reviews} dataset USD</dd></div>
        <div><dt>False-positive friction × false positives</dt><dd>{terms.false_positive_friction_times_unnecessary_reviews} dataset USD</dd></div>
        <div><dt>Measured reviews</dt><dd>{integer.format(value.measured.reviewed)}</dd></div>
        <div><dt>Measured false positives</dt><dd>{integer.format(value.measured.unnecessary_reviews)}</dd></div>
        <div><dt>Known found-positive amount coverage</dt><dd>{value.measured.found_positive_amount_coverage.known_count} known / {value.measured.found_positive_amount_coverage.missing_count} missing · {value.measured.found_positive_amount_coverage.known_amount_sum_dataset_usd} dataset USD</dd></div>
      </dl>
      <dl className="scenario-threshold-exact">{value.marginal_break_even.map((item) => <div key={`${item.from_capacity}-${item.to_capacity}`}>
        <dt>{CAPACITY_LABELS[item.from_capacity]} → {CAPACITY_LABELS[item.to_capacity]}</dt>
        <dd>{item.break_even_prevention_fraction === null ? "No numeric fraction is defined" : `Threshold fraction ${item.break_even_prevention_fraction}`} · {item.incremental_reviews} incremental reviews · {item.incremental_unnecessary_reviews} unnecessary · {item.incremental_assumed_cost_dataset_usd} dataset USD assumed incremental cost · Amount coverage: {item.amount_coverage.status}; {item.amount_coverage.missing_count} missing; missing is not zero</dd>
      </div>)}</dl>
    </details>;
}

function HashList({ label, values }: { label: string; values: Record<string, string> }) {
  return <section><h4>{label}</h4><dl>{Object.entries(values).map(([name, value]) =>
    <div key={name}><dt>{name}</dt><dd><code>{value}</code></dd></div>)}</dl></section>;
}

/**
 * The full private release and its cost scenario, kept as they were built. They need a result file that stays
 * on the owner's machine, so they sit in a closed block of the Policy Lab and are read only when it is opened.
 */
export default function PolicyRelease({ releaseId = FIXED_RELEASE }: { releaseId?: string }) {
  const [tab, setTab] = useState<"summary" | "capacity" | "scenarios" | "methodology">("summary");
  const [release, setRelease] = useState<PolicyLabRelease | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reload, setReload] = useState(0);
  const [capacity, setCapacity] = useState<PolicyLabCapacity>("0.01");
  const [ranker, setRanker] = useState<PolicyLabRankerId>("lightgbm_selected_626");
  const [scenarioCapacity, setScenarioCapacity] = useState<PolicyLabCapacity>("0.01");
  const [assumptions, setAssumptions] = useState({ review_cost: "10", false_positive_friction: "2",
    prevention_fraction: "0.25" });
  const [simulation, setSimulation] = useState<PolicyLabScenarioResponse | null>(null);
  const [simulationLoading, setSimulationLoading] = useState(false);
  const [simulationError, setSimulationError] = useState<string | null>(null);
  const evaluationRequest = useRef(0), simulationRequest = useRef(0);
  const scenarioOwner = useRef("");

  useEffect(() => {
    const requestId = ++evaluationRequest.current;
    ++simulationRequest.current; scenarioOwner.current = "";
    setRelease(null); setLoading(true); setError(null); setSimulation(null); setSimulationLoading(false);
    const controller = new AbortController();
    api.getPolicyLabEvaluation(releaseId, controller.signal).then((result) => {
      if (requestId === evaluationRequest.current && result.release_id === releaseId) setRelease(result);
    }).catch((cause: unknown) => {
      if (cause instanceof DOMException && cause.name === "AbortError") return;
      if (requestId === evaluationRequest.current) setError("The fixed Policy Lab release is unavailable.");
    }).finally(() => { if (requestId === evaluationRequest.current) setLoading(false); });
    return () => controller.abort();
  }, [releaseId, reload]);

  const invalidateScenario = () => {
    ++simulationRequest.current; scenarioOwner.current = "";
    setSimulation(null); setSimulationLoading(false); setSimulationError(null);
  };
  const selectCapacity = (next: PolicyLabCapacity) => { setCapacity(next); };
  const selectRanker = (next: PolicyLabRankerId) => { invalidateScenario(); setRanker(next); };
  const selectScenarioCapacity = (next: PolicyLabCapacity) => { invalidateScenario(); setScenarioCapacity(next); };
  const setAssumption = (name: keyof typeof assumptions, value: string) => {
    invalidateScenario(); setAssumptions((current) => ({ ...current, [name]: value }));
  };

  const submitScenario = async (event: FormEvent) => {
    event.preventDefault();
    if (!release || simulationLoading) return;
    const body: PolicyLabScenarioRequest = { release_id: release.release_id, ranker_id: ranker, capacity: scenarioCapacity,
      ...assumptions };
    const owner = JSON.stringify(body), requestId = ++simulationRequest.current;
    scenarioOwner.current = owner; setSimulation(null); setSimulationLoading(true); setSimulationError(null);
    const controller = new AbortController();
    try {
      const result = await api.simulatePolicy(body, controller.signal);
      if (requestId !== simulationRequest.current || scenarioOwner.current !== owner) return;
      if (result.release_id !== body.release_id || result.ranker_id !== body.ranker_id || result.capacity !== body.capacity) return;
      if (!equivalentUnsignedDecimal(result.assumptions.review_cost, body.review_cost)
          || !equivalentUnsignedDecimal(result.assumptions.false_positive_friction, body.false_positive_friction)
          || !equivalentUnsignedDecimal(result.assumptions.prevention_fraction, body.prevention_fraction)) return;
      setSimulation(result);
    } catch {
      if (requestId === simulationRequest.current && scenarioOwner.current === owner)
        setSimulationError("The assumption-based scenario could not be calculated.");
    } finally {
      if (requestId === simulationRequest.current && scenarioOwner.current === owner) setSimulationLoading(false);
    }
  };

  if (loading) return <p className="line" role="status">Reading the full release</p>;
  if (error || !release) return <div className="lost" role="alert"><span>{error ?? "The fixed Policy Lab release is unavailable."} It needs a result file that is kept private, so a public copy does not have it. The comparison above is complete without it.</span>
    <button type="button" onClick={() => setReload((value) => value + 1)}>Retry release</button></div>;

  const cells = (["historical_amount_rule", "lightgbm_selected_626"] as const).map((id) =>
    release.cells.find((cell) => cell.ranker_id === id && cell.capacity === capacity)).filter(Boolean) as PolicyLabCell[];
  const equalSlots = cells.length === 2 && cells[0].reviewed === cells[1].reviewed;
  const comparison = release.ranker_comparisons.find((item) => item.capacity === capacity);
  const provenance = release.provenance;

  return <div className="policy-lab">
    <p className="line">Why the frozen ranking policy was selected. Development validation, never final performance.</p>
    <nav className="policy-tabs" role="tablist" aria-label="Policy Lab sections">
      {([ ["summary", "Summary"], ["capacity", "Evaluation details"], ["scenarios", "Scenarios"], ["methodology", "Methodology"] ] as const).map(([id, label]) =>
        <button key={id} id={`policy-tab-${id}`} type="button" role="tab" aria-selected={tab === id}
          aria-controls={`policy-panel-${id}`} tabIndex={tab === id ? 0 : -1}
          onKeyDown={(event) => { if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") return;
            const order = ["summary", "capacity", "scenarios", "methodology"] as const;
            const next = order[(order.indexOf(id) + (event.key === "ArrowRight" ? 1 : 3)) % order.length];
            setTab(next); document.getElementById(`policy-tab-${next}`)?.focus(); }}
          onClick={() => setTab(id)}>{label}</button>)}
    </nav>
    {tab === "summary" && <section role="tabpanel" id="policy-panel-summary" aria-labelledby="policy-tab-summary"><FrozenHeadline release={release} />
    <aside className="replay-boundary"><strong>What 1% means</strong>
      <span>The frozen policy selects the highest-ranked 1% of eligible transactions from each completed day for a fixed review budget. Both approaches receive the same daily slots. <b>Active replay remains fixed at 1%.</b> This is a review share, not a fraud probability.</span></aside></section>}

    {tab === "capacity" && <section role="tabpanel" id="policy-panel-capacity" aria-labelledby="policy-tab-capacity"><section className="measured-panel" aria-label="Measured evaluation">
      <div className="policy-section-heading"><div><p className="eyebrow">Measured from the immutable artifact</p><h2>Rule and model at identical daily slots</h2></div>
        <div className="capacity-switch" role="group" aria-label="Measured review capacity">{release.capacities.map((item) =>
          <button type="button" key={item} aria-pressed={capacity === item} onClick={() => selectCapacity(item)}>{CAPACITY_LABELS[item]}</button>)}</div></div>
      <p className={equalSlots ? "slot-check" : "slot-check mismatch"}>{equalSlots ?
        `Equal-slot check: both rankers review ${integer.format(cells[0].reviewed)} rows across 39 complete days.` :
        "Artifact mismatch: rankers do not have equal reviewed counts."}</p>
      <div className="summary-table-wrap" role="region" aria-label="Comparison table; scroll horizontally on narrow screens" tabIndex={0}><table className="summary-table"><caption>Comparison at {CAPACITY_LABELS[capacity]} capacity · development validation</caption>
        <thead><tr><th scope="col">Approach</th><th scope="col">Reviewed</th><th scope="col">Precision</th><th scope="col">Recall</th><th scope="col">False positives</th></tr></thead>
        <tbody>{cells.map((cell) => <tr key={cell.ranker_id}><th scope="row">{RANKER_LABELS[cell.ranker_id]}</th><td>{integer.format(cell.reviewed)}</td><td>{cell.precision.point === null ? "Undefined" : percent.format(cell.precision.point)}</td><td>{cell.recall.point === null ? "Undefined" : percent.format(cell.recall.point)}</td><td>{integer.format(cell.fp)}</td></tr>)}</tbody>
      </table></div>
      <details className="cell-detail"><summary>Detailed counts, uncertainty and amount coverage</summary><div className="ranker-comparison">{cells.map((cell) => <MetricCard key={cell.ranker_id} cell={cell} />)}</div></details>
      <section className="difference-panel"><h3>Frozen LightGBM minus historical rule</h3>{comparison ? <dl>
        <div><dt>Precision difference</dt><dd>{metric(comparison.difference.precision, "points")}</dd></div>
        <div><dt>Recall difference</dt><dd>{metric(comparison.difference.recall, "points")}</dd></div>
        <div><dt>FP / 1,000 difference</dt><dd>{metric(comparison.difference.false_positives_per_1000, "number")}</dd></div>
      </dl> : <p>Comparison unavailable for this approved capacity.</p>}</section>
    </section><section className="capacity-analysis-panel" aria-labelledby="capacity-analysis-title"><div className="capacity-analysis-intro"><p className="eyebrow">Across approved review budgets</p><h2 id="capacity-analysis-title">Capacity analysis</h2><p>See how precision and recall change when the number of daily review slots changes. These are measured development-validation comparisons; the active queue stays at 1%.</p></div><PolicyComparisonChart release={release} /></section>
      <section className="marginal-panel" aria-labelledby="marginal-title"><div className="policy-section-heading"><div><p className="eyebrow">Incremental measured evidence</p><h2 id="marginal-title">Additional reviews between capacities</h2></div><span>Adjacent capacity steps</span></div>
        <div className="summary-table-wrap" role="region" aria-label="Adjacent capacity table; scroll horizontally on narrow screens" tabIndex={0}><table className="summary-table"><caption>Adjacent capacity evidence; known amounts are dataset USD</caption><thead><tr><th scope="col">Approach</th><th scope="col">Capacity</th><th scope="col">Extra reviews</th><th scope="col">Positive labels</th><th scope="col">False positives</th><th scope="col">Marginal precision</th><th scope="col">Known amount (dataset USD)</th><th scope="col">Missing amounts</th></tr></thead>
          <tbody>{release.adjacent_capacity_marginals.map((item) => <tr key={`${item.ranker_id}-${item.to_capacity}`}><th scope="row">{RANKER_LABELS[item.ranker_id]}</th><td>{CAPACITY_LABELS[item.from_capacity]} → {CAPACITY_LABELS[item.to_capacity]}</td><td>{integer.format(item.incremental_reviews)}</td><td>{integer.format(item.incremental_tp)}</td><td>{integer.format(item.incremental_fp)}</td><td>{item.marginal_precision === null ? "Undefined" : percent.format(item.marginal_precision)}</td><td>{decimal.format(item.incremental_known_found_positive_amount_dataset_usd)}</td><td>{integer.format(item.incremental_missing_found_positive_amount_count)}</td></tr>)}</tbody>
        </table></div></section></section>}

    {tab === "scenarios" && <section role="tabpanel" id="policy-panel-scenarios" aria-labelledby="policy-tab-scenarios" className="scenario-panel" aria-label="Assumption-based scenario">
      <div className="policy-section-heading"><div><p className="eyebrow">Assumed — not measured</p><h2>Scenario arithmetic</h2></div>
        <span className="assumption-badge">Illustrative assumptions</span></div>
      <p className="illustrative-note">Illustrative assumptions only. This output is not observed savings or a guaranteed financial outcome; calculate explicitly to see a result.</p>
      <form onSubmit={(event) => void submitScenario(event)} className="scenario-form">
        <label>Ranker<select value={ranker} onChange={(event) => selectRanker(event.target.value as PolicyLabRankerId)}>
          <option value="historical_amount_rule">Historical amount rule</option><option value="lightgbm_selected_626">Frozen LightGBM 626</option></select></label>
        <label>Scenario capacity<select value={scenarioCapacity} onChange={(event) => selectScenarioCapacity(event.target.value as PolicyLabCapacity)}>
          {release.capacities.map((item) => <option key={item} value={item}>{CAPACITY_LABELS[item]}</option>)}</select></label>
        <label>Review cost (dataset USD assumption)<input type="number" min="0" max="1000000" step="0.0001" value={assumptions.review_cost}
          onChange={(event) => setAssumption("review_cost", event.target.value)} required /></label>
        <label>False-positive friction (dataset USD assumption)<input type="number" min="0" max="1000000" step="0.0001" value={assumptions.false_positive_friction}
          onChange={(event) => setAssumption("false_positive_friction", event.target.value)} required /></label>
        <label>Effective prevention fraction<input type="number" min="0" max="1" step="0.000001" value={assumptions.prevention_fraction}
          onChange={(event) => setAssumption("prevention_fraction", event.target.value)} required /></label>
        <div className="scenario-selection"><span>Scenario cell</span><strong>{RANKER_LABELS[ranker]} at {CAPACITY_LABELS[scenarioCapacity]}</strong></div>
        <button type="submit" className="primary" disabled={simulationLoading}>{simulationLoading ? "Calculating…" : "Calculate scenario"}</button>
      </form>
      {simulationLoading && <p role="status" aria-live="polite" className="scenario-loading">Calculating the explicit assumption scenario…</p>}
      {simulationError && <p role="alert" className="inline-error">{simulationError}</p>}
      {!simulation && !simulationLoading && <div className="scenario-empty"><h3>Scenario output</h3><p>Choose illustrative assumptions, then calculate to view the result and break-even states. No scenario is saved.</p></div>}
      {simulation && <ScenarioResult value={simulation} />}
      {simulation && <ScenarioTechnical value={simulation} />}
      <details className="scenario-limits"><summary>Amount and interpretation limits</summary><p>Associated transaction amounts are not observed losses or savings. Missing amounts are not imputed, extrapolated, or treated as zero. Values use dataset USD, not INR. These examples are not merchant-specific recommendations.</p></details>
    </section>}

    {tab === "methodology" && <section role="tabpanel" id="policy-panel-methodology" aria-labelledby="policy-tab-methodology" className="methodology-panel"><p className="eyebrow">Evidence boundary</p><h2>Methodology</h2><p className="methodology-intro">This comparison uses a frozen ranking policy and complete historical development-validation days. Both approaches receive identical daily review capacity.</p>
      <div className="methodology-stats"><article><span>Complete days</span><strong>{release.cohort.day_count}</strong><small>Relative days {release.cohort.first_day} to {release.cohort.last_day}</small></article><article><span>Eligible transactions</span><strong>{integer.format(release.cohort.eligible_rows)}</strong><small>Evaluation cohort</small></article><article><span>Positive labels</span><strong>{integer.format(release.cohort.positive_labels)}</strong><small>Historical labels in cohort</small></article><article><span>Negative labels</span><strong>{integer.format(release.cohort.negative_labels)}</strong><small>Historical labels in cohort</small></article></div>
      <div className="methodology-boundaries"><section><h3>Frozen release</h3><p>{release.release_id}</p><small>Measured development validation · paired bootstrap with {integer.format(release.bootstrap.draws)} draws</small></section><section><h3>Interpretation limits</h3><p>Scores are uncalibrated ranking signals, not fraud probabilities. Dataset amounts are not observed losses or savings. This release used no final-test labels. The final test was opened later, once. Research shows it.</p></section></div>
      <details className="release-details"><summary>Full release provenance and limitations</summary><div className="release-details-content"><p className="eyebrow">Traceable release</p><h2>Cohort, provenance and limitations</h2>
      <dl className="cohort-grid"><div><dt>Period</dt><dd>Relative days {release.cohort.first_day} to {release.cohort.last_day}</dd></div>
        <div><dt>Complete days</dt><dd>{release.cohort.day_count}</dd></div><div><dt>Eligible rows</dt><dd>{integer.format(release.cohort.eligible_rows)}</dd></div>
        <div><dt>Positive / negative labels</dt><dd>{integer.format(release.cohort.positive_labels)} / {integer.format(release.cohort.negative_labels)}</dd></div>
        <div><dt>Release choice</dt><dd>{release.analysis_release_choice}</dd></div><div><dt>Schema / result kind</dt><dd>v{release.schema_version} / {release.result_kind}</dd></div>
        <div><dt>Approved capacities</dt><dd>{release.capacities.map((item) => CAPACITY_LABELS[item]).join(", ")}</dd></div><div><dt>Artifact digest</dt><dd><code>{release.artifact_digest}</code></dd></div></dl>
      <div className="ranker-provenance">{release.rankers.map((item) => <article key={item.ranker_id}><strong>{item.ranker_id}</strong><span>{item.implementation}</span><span>{item.version}</span></article>)}</div>
      <dl className="coverage-list">{amountCoverage("Cohort positive-label amount coverage", release.cohort_positive_amount_coverage)}</dl>
      <div className="bootstrap-card"><h3>Uncertainty provenance</h3><p>{release.bootstrap.method}</p><dl><div><dt>Draws / seed / days</dt><dd>{release.bootstrap.draws} / {release.bootstrap.seed} / {release.bootstrap.unique_days}</dd></div>
        <div><dt>Sample identity</dt><dd><code>{release.bootstrap.sample_indices_sha256}</code></dd></div><div><dt>Frozen interval handling</dt><dd>LightGBM reused: {String(release.bootstrap.reused_lightgbm_intervals)} · paired rule/difference derived: {String(release.bootstrap.derived_rule_and_paired_intervals)}</dd></div></dl></div>
      <div className="hash-grid"><HashList label="Code SHA-256" values={provenance.code_sha256} /><HashList label="Input SHA-256" values={provenance.input_sha256} />
        <HashList label="Source SHA-256" values={provenance.source_sha256} /><HashList label="Frozen artifact SHA-256" values={{ configuration: provenance.configuration_sha256,
          model: provenance.model_sha256, preprocessor: provenance.preprocessor_sha256, policy: provenance.policy_sha256 }} /></div>
      <aside className="limitations"><h3>Permanent limitations</h3><ul>{release.limitations.map((item) => <li key={item}>{item}</li>)}</ul>
        <p><strong>Accepted D-009 inference limitation:</strong> separately published aggregates may allow inference when combined with other information; this interface provides no privacy guarantee.</p>
        <p>This is retrospective development-validation analysis of an uncalibrated risk score on masked IEEE-CIS data. It is not prospective production evidence, causal evidence, or final-test performance.</p></aside>
    </div></details></section>}
  </div>;
}
