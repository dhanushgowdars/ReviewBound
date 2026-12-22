import { useEffect, useRef, useState } from "react";
import * as api from "../api";
import type { PolicyLabRelease, TestModeEvidencePage } from "../types";

type LoadState<T> = { status: "loading" } | { status: "ready"; value: T } | { status: "unavailable" };
interface OverviewProps { onNavigate: (workspace: "replay" | "policy-lab" | "test-mode") => void; }
const initialState = <T,>(): LoadState<T> => ({ status: "loading" });

function StateLabel({ state }: { state: LoadState<unknown> }) {
  if (state.status === "loading") return <span className="status-pill is-loading">Loading</span>;
  if (state.status === "unavailable") return <span className="status-pill is-unavailable">Unavailable</span>;
  return null;
}

export default function Overview({ onNavigate }: OverviewProps) {
  const [policy, setPolicy] = useState<LoadState<PolicyLabRelease>>(initialState);
  const [testMode, setTestMode] = useState<LoadState<TestModeEvidencePage>>(initialState);
  const requestGeneration = useRef(0);
  useEffect(() => {
    const generation = ++requestGeneration.current;
    const controller = new AbortController();
    setPolicy({ status: "loading" }); setTestMode({ status: "loading" });
    const apiModule = api as typeof api & Record<string, unknown>;
    if (Object.prototype.hasOwnProperty.call(apiModule, "getPolicyLabEvaluation")) {
      (apiModule.getPolicyLabEvaluation as typeof api.getPolicyLabEvaluation)("p4-t6-development-validation-v1", controller.signal)
        .then((value) => { if (generation === requestGeneration.current) setPolicy({ status: "ready", value }); })
        .catch((error: unknown) => { if (!(error instanceof DOMException && error.name === "AbortError") && generation === requestGeneration.current) setPolicy({ status: "unavailable" }); });
    } else setPolicy({ status: "unavailable" });
    if (Object.prototype.hasOwnProperty.call(apiModule, "listTestModeEvidence")) {
      (apiModule.listTestModeEvidence as typeof api.listTestModeEvidence)(5, 0, controller.signal)
        .then((value) => { if (generation === requestGeneration.current) setTestMode({ status: "ready", value }); })
        .catch((error: unknown) => { if (!(error instanceof DOMException && error.name === "AbortError") && generation === requestGeneration.current) setTestMode({ status: "unavailable" }); });
    } else setTestMode({ status: "unavailable" });
    return () => controller.abort();
  }, []);
  const latestEvent = testMode.status === "ready" ? testMode.value.items[0] : null;
  const policyRelease = policy.status === "ready" ? policy.value : null;
  const model = policyRelease?.cells.find((cell) => cell.ranker_id === "lightgbm_selected_626" && cell.capacity === "0.01");
  const rule = policyRelease?.cells.find((cell) => cell.ranker_id === "historical_amount_rule" && cell.capacity === "0.01");
  const count = new Intl.NumberFormat("en-US");
  const percentage = new Intl.NumberFormat("en-US", { style: "percent", minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const maxFound = Math.max(model?.tp ?? 0, rule?.tp ?? 0, 1);
  return <main className="overview-page" aria-labelledby="overview-title">
    <section className="overview-hero"><h1 id="overview-title">Overview</h1><p className="overview-lede">A limited daily review budget means the rule and model must be compared at the same number of reviews.</p></section>
    <section className="overview-result" aria-label="Development-validation result">
      <div className="result-heading"><div><h2>1% review capacity</h2><p>Development validation · frozen model compared with the historical amount rule</p></div><StateLabel state={policy} /></div>
      {model && rule ? <>
        <div className="result-metrics"><div><span>Transactions reviewed</span><strong>{count.format(model.reviewed)}</strong><small>Development validation · equal capacity</small></div><div><span>Precision</span><strong>{model.precision.point === null ? "Undefined" : percentage.format(model.precision.point)}</strong><small>Development validation</small></div><div><span>Recall</span><strong>{model.recall.point === null ? "Undefined" : percentage.format(model.recall.point)}</strong><small>Development validation</small></div></div>
        <section className="result-comparison" aria-labelledby="overview-comparison-title"><div className="comparison-heading"><div><h3 id="overview-comparison-title">Model versus rule</h3><p>Both approaches use the same review capacity. Bars show labelled-positive transactions found.</p></div><span className="comparison-capacity">1% capacity</span></div><div className="comparison-bars">{[{ label: "Frozen model", value: model.tp }, { label: "Historical amount rule", value: rule.tp }].map((item) => <div className="comparison-bar-row" key={item.label}><div><span>{item.label}</span><strong>{count.format(item.value)}</strong></div><div className="comparison-bar-track"><span style={{ width: `${Math.max(0, Math.min(100, (item.value / maxFound) * 100))}%` }} /></div></div>)}</div><p className="comparison-note">The model finds {count.format(model.tp - rule.tp)} more labelled-positive rows and has {count.format(rule.fp - model.fp)} fewer unnecessary reviews at this equal capacity.</p><button type="button" onClick={() => onNavigate("policy-lab")}>Open Policy Lab</button></section>
        <details className="overview-release"><summary>Technical release identity</summary><dl><div><dt>Release</dt><dd>{policyRelease?.release_id}</dd></div><div><dt>Artifact digest</dt><dd>{policyRelease?.artifact_digest}</dd></div></dl></details>
      </> : <p role="status">{policy.status === "loading" ? "Loading the verified development-validation release…" : "Development-validation metrics unavailable. No values are inferred."}</p>}
    </section>
    <div className="overview-context" aria-label="Evidence boundaries"><span><b>01</b> Historical replay</span><span><b>02</b> Development validation</span><span><b>03</b> Provider Test Mode</span><span className="context-closed">Final-test labels closed</span></div>
    <section className="overview-grid" aria-label="Workspace overview">
      <article className="overview-card overview-card-primary"><div className="card-kicker"><span>Historical replay</span><span>Prepared ID required</span></div><h2>Investigations</h2><p className="card-description">Resume a prepared replay with durable cursor, decision and reveal state.</p><div className="overview-card-footer"><span className="quiet-status">Prepared replay required</span><button type="button" onClick={() => onNavigate("replay")}>Open workspace <span aria-hidden="true">→</span></button></div></article>
      <article className="overview-card overview-card-accent"><div className="card-kicker"><span>Provider Test Mode</span><StateLabel state={testMode} /></div><h2>Razorpay Test Mode</h2>{testMode.status === "ready" ? <><p className="card-description">{testMode.value.total} stored event{testMode.value.total === 1 ? "" : "s"} in the trusted provider scope.</p><dl className="overview-facts"><div><dt>Latest event</dt><dd>{latestEvent?.event_type ?? "No events"}</dd></div><div><dt>Source</dt><dd>{latestEvent?.evidence_source ?? "No evidence"}</dd></div></dl></> : <p className="card-description">{testMode.status === "loading" ? "Checking durable provider evidence…" : "Provider evidence is unavailable. No activity is inferred."}</p>}<div className="overview-card-footer"><span className="quiet-status">Separate from replay</span><button type="button" onClick={() => onNavigate("test-mode")}>Open evidence <span aria-hidden="true">→</span></button></div></article>
    </section>
  </main>;
}
