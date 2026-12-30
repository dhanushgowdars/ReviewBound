import { savedAt, type CaseWords } from "../caseWords";
import { CaretDown, SealCheck, Warning } from "../shell/icons";
import type { Debrief, DemoRun, MissedCasePage } from "../types";
import { count } from "../visuals/format";
import { CopyButton, shorten } from "./CopyButton";

const Values = ({ rows }: { rows: [string, string][] }) => <dl className="hashes">{rows.map(([name, value]) => <div key={name}><dt>{name}</dt><dd title={value}>{shorten(value)}<CopyButton text={value} label={name.toLowerCase()} /></dd></div>)}</dl>;

/** The review list worked out again from the saved scores, the receipts, and the versions behind them. */
export default function DebriefAudit({ debrief, missed, run, words }: { debrief: Debrief; missed: MissedCasePage | null; run: DemoRun | null; words: CaseWords }) {
  const { reconciliation, totals, provenance: p } = debrief, demo = words.kind === "demo", scorer = demo ? "Score formula" : "Model A0";
  const same = reconciliation.same_cases, checked = missed?.reconciliation;
  const rows: [string, number][] = [["Saved list", reconciliation.saved_queue], ["List worked out again", reconciliation.recomputed_active_queue],
    ["Payments scored", checked?.eligible_scored_rows ?? totals.payments], ["Decided", totals.decided], ["Left undecided", totals.undecided], ["Outcomes revealed", totals.revealed]];
  return <section id="audit" aria-labelledby="audit-title">
    <div className="head"><h2 id="audit-title" tabIndex={-1}>Audit evidence</h2><p>The list was worked out again and compared</p></div>
    <div className="aud-view"><div>
      <h3 className="sub" data-ok={same}>{same ? <SealCheck size={19} weight="duotone" aria-hidden="true" /> : <Warning size={19} weight="fill" aria-hidden="true" />}{same ? "The saved list and the list worked out again are the same" : "The saved list and the list worked out again differ"}</h3>
      {!same && <p role="alert" className="alarm">Do not rely on these counts until this difference is explained.</p>}
      <dl className="rec">{rows.map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{count(value)}</dd></div>)}</dl>
      <p className="line">Finished {savedAt(debrief.completed_at)}{run?.completion && `, audit record ${run.completion.audit_event_id}`}. {debrief.wording.note}</p></div>
      <div><Values rows={[[scorer, p.model_version], ["Selection policy", p.policy_version], ["Run ID", debrief.replay_id]]} />
        <details className="tech"><summary>Hashes and input versions<CaretDown size={13} weight="bold" aria-hidden="true" /></summary>
          <Values rows={[[`${scorer} hash`, p.model_hash], ["Policy hash", p.policy_hash], ["Inputs", p.feature_version], ["Inputs hash", p.feature_hash], ["Preprocessing", p.preprocessor_version], ["Preprocessing hash", p.preprocessor_hash], ["Source data hash", p.source_hash]]} /></details>
        <p className="line">{debrief.wording.scorer}</p></div></div>
  </section>;
}
