import { actionOf, savedAt, type CaseWords } from "../caseWords";
import { CaretDown, Check, ClockCounterClockwise, SealCheck, Warning } from "../shell/icons";
import type { CaseItem, Investigation, WorkflowState } from "../types";
import { CopyButton, shorten } from "./CopyButton";
import { count } from "../visuals/format";

const CHECK_GROUPS: [string, string[]][] = [
  ["Score arithmetic", ["contributions_add_up", "score_matches_explanation", "top_reasons_are_saved_parts"]],
  ["Facts and inputs", ["facts_match_explanation", "inputs_match_case", "missing_count", "saved_missing_matches_values", "explanation_missing_matches_facts"]],
  ["Explanation record", ["explanation_belongs_to_case", "explanation_digest", "explanation_version_known", "single_explanation_version"]],
];
const CHECK_NAMES: Record<string, string> = {
  missing_count: "Missing values are counted right",
  saved_missing_matches_values: "The missing list matches the saved facts",
  explanation_version_known: "The explanation version is the expected one",
  single_explanation_version: "Only one explanation is saved",
  explanation_belongs_to_case: "The explanation belongs to this case",
  explanation_digest: "The explanation matches its saved digest",
  contributions_add_up: "The start and the parts add up to the total",
  top_reasons_are_saved_parts: "The reasons shown are saved parts",
  score_matches_explanation: "The score shown equals the explained total",
  facts_match_explanation: "The facts equal the explained inputs",
  inputs_match_case: "The inputs were worked out again",
  explanation_missing_matches_facts: "Missing marks agree everywhere",
};
/** How this record was checked, what happened to it, and which versions made it. */
export default function CaseAudit({ item, investigation, workflow, words }: {
  item: CaseItem; investigation: Investigation | null; workflow: WorkflowState | null; words: CaseWords;
}) {
  const checks = investigation?.checks ?? [], passed = checks.filter((check) => check.passed).length, demo = words.kind === "demo";
  const grouped = new Set(CHECK_GROUPS.flatMap(([, names]) => names)), others = checks.filter((check) => !grouped.has(check.check)).map((check) => check.check);
  const groups = others.length ? [...CHECK_GROUPS, ["Other checks", others] as [string, string[]]] : CHECK_GROUPS;
  const events = investigation?.case_history ?? [];
  const decisionEvent = events.find((event) => event.event_type === "decision_saved"), revealEvent = events.find((event) => event.event_type === "outcome_revealed");
  const decision = workflow?.decision ?? null, reveal = workflow?.reveal ?? null;
  const action = decision?.action ?? decisionEvent?.action ?? null;
  const recorded = decision ? { at: decision.decided_at, id: decision.audit_event_id } : decisionEvent ? { at: decisionEvent.recorded_at, id: decisionEvent.audit_event_id } : null;
  const revealed = reveal ? { at: reveal.revealed_at, id: reveal.audit_event_id } : revealEvent ? { at: revealEvent.recorded_at, id: revealEvent.audit_event_id } : null;
  const versions = (event: typeof decisionEvent) => event?.model_version && `${demo ? "Formula" : "Model"} ${event.model_version}${event.policy_version ? `, policy ${event.policy_version}` : ""}`;

  const p = item.provenance, scorer = demo ? "Score formula" : "Model A0";
  const rows: [string, string, string | null | undefined][] = [
    ["Payment", "Transaction number", String(item.transaction_id)], ["Payment", "Position in the run", count(item.event_ordinal)],
    ["Payment", "Time in seconds", count(item.transaction_dt)], ["Case", "ID", item.recommendation_id],
    [scorer, "Version", p.model_version], [scorer, "Hash", p.model_hash],
    ["Inputs", "Version", p.feature_version], ["Inputs", "Hash", p.feature_hash],
    ["Preprocessing", "Version", p.preprocessor_version], ["Preprocessing", "Hash", p.preprocessor_hash],
    ["Selection policy", "Version", p.policy_version], ["Selection policy", "Hash", p.policy_hash],
    ["Source data", "Hash", p.source_hash],
    ["Explanation", "Version", item.attached_explanation_version ?? "None saved"], ["Explanation", "Hash", item.explanation?.content_digest],
    ["Case record", "Explanation marker", item.explanation_version],
    ["Evidence brief", "Version", investigation?.brief.brief_version], ["Evidence brief", "Hash", investigation?.brief.digest],
    ["Decision", "ID", decision?.decision_id], ["Reveal", "ID", reveal?.reveal_id],
  ];
  const notes = [["How it was selected", item.selection_reason], ["How to read the parts", item.explanation?.interpretation],
    ["Rounding difference", item.explanation ? item.explanation.reconciliation_error.toExponential(2) : null]].filter(([, text]) => text);

  return <section id="audit" aria-labelledby="audit-title">
    <div className="head"><h2 id="audit-title" tabIndex={-1}>Audit</h2><p>How this record was checked, and what happened to it</p></div>
    <div className="audit">
      <div className="checks">{investigation ? <>
        <h3 data-ok={investigation.consistent}>{investigation.consistent ? <SealCheck size={19} weight="duotone" aria-hidden="true" /> : <Warning size={19} weight="fill" aria-hidden="true" />}{passed} of {checks.length} record checks passed</h3>
        {investigation.consistent ? <p>The score, its parts and the facts were compared again and agree.</p>
          : <p role="alert" className="warn">Parts of this record disagree. Read the failed checks below before you rely on it. You can still decide.</p>}
        {groups.map(([name, names]) => {
          const mine = checks.filter((check) => names.includes(check.check)), good = mine.filter((check) => check.passed).length;
          return mine.length > 0 && <details key={name} open={good < mine.length || undefined}>
            <summary><span>{name}</span><i aria-hidden="true">{mine.map((check) => <u key={check.check} data-ok={check.passed} />)}</i><em>{good} of {mine.length}</em><CaretDown size={13} weight="bold" aria-hidden="true" /></summary>
            <ul>{mine.map((check) => <li key={check.check} data-ok={check.passed}>{check.passed ? <Check size={13} weight="bold" aria-hidden="true" /> : <Warning size={13} weight="fill" aria-hidden="true" />}
              <span>{!check.passed && "Failed: "}{CHECK_NAMES[check.check] ?? check.check}<small>{check.detail}</small></span></li>)}</ul></details>;
        })}</> : <><h3>Record checks</h3><p>The checks did not load, so this record is not confirmed here.</p></>}
      </div>
      <div className="story"><h3><ClockCounterClockwise size={19} weight="duotone" aria-hidden="true" />Case history</h3><ol>
        <li data-done=""><i><Check size={9} weight="bold" aria-hidden="true" /></i><b>Selected for review</b><small>Rank {item.daily_rank}, within the {item.daily_capacity} places of day {item.relative_day}</small></li>
        <li data-done={recorded ? "" : undefined}><i>{recorded && <Check size={9} weight="bold" aria-hidden="true" />}</i>{recorded
          ? <><b>Decision recorded{action && `: ${actionOf(action).verb.toLowerCase()}`}</b><small><time dateTime={recorded.at}>{savedAt(recorded.at)}</time>, audit record {recorded.id}</small>{decision && <q tabIndex={0}>{decision.reason}</q>}{versions(decisionEvent) && <small>{versions(decisionEvent)}</small>}</>
          : <><b>Decision</b><small>Not recorded yet</small></>}</li>
        <li data-done={revealed ? "" : undefined}><i>{revealed && <Check size={9} weight="bold" aria-hidden="true" />}</i>{revealed
          ? <><b>Outcome revealed</b><small><time dateTime={revealed.at}>{savedAt(revealed.at)}</time>, audit record {revealed.id}</small></>
          : <><b>Outcome reveal</b><small>Possible only after a decision is saved</small></>}</li>
      </ol></div>
    </div>
    <details className="tech"><summary><span>Technical evidence</span><small>Numbers, versions and SHA-256 hashes</small><CaretDown size={13} weight="bold" aria-hidden="true" /></summary>
      <dl>{rows.filter(([, , value]) => value).map(([name, what, value]) => <div key={name + what}><dt>{name}<small>{what}</small></dt><dd title={value!}><span>{shorten(value!)}</span><CopyButton text={value!} label={`${name} ${what}`.toLowerCase()} /></dd></div>)}</dl>
      <dl className="notes">{notes.map(([name, text]) => <div key={name}><dt>{name}</dt><dd>{text}</dd></div>)}</dl>
    </details>
  </section>;
}
