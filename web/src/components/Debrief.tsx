import { useEffect, useState, type ReactNode } from "react";
import { useAnswer } from "../answer";
import { wordsFor } from "../caseWords";
import { debriefWords } from "../debriefWords";
import { LogoMark } from "../shell/Brand";
import { ArrowRight } from "../shell/icons";
import { Link } from "../shell/router";
import { SectionNav } from "../shell/SectionNav";
import { PageTop } from "../shell/Shell";
import type { ReviewSource } from "../reviewSource";
import type { Debrief as DebriefAnswer, DebriefExample, DemoRun, MissedCasePage, Replay } from "../types";
import { count } from "../visuals/format";
import DebriefAudit from "./DebriefAudit";
import DebriefCapacity from "./DebriefCapacity";
import DebriefCases from "./DebriefCases";
import DebriefDecisions from "./DebriefDecisions";
import { problemText, type DemoProblem } from "./demoAction";

const SECTIONS = [
  { id: "capacity", label: "Review capacity" }, { id: "cases", label: "Cases" },
  { id: "decisions", label: "Decision history" }, { id: "audit", label: "Audit evidence" }, { id: "onward", label: "What next" },
];
export const MISSED_PAGE = 20;

export interface AgainProps {
  allowed: boolean; run: number; busy: boolean; problem: DemoProblem | null; onStart: () => void;
  /** The session is being read again, so whether a new run is allowed is not known yet. */
  checking: boolean; onCheck: () => void;
}

/** Starting again asks first. The finished run is kept. */
function Again({ allowed, run, busy, problem, onStart, checking, onCheck }: AgainProps) {
  const [sure, setSure] = useState(false);
  const spent = problem === "run_limit" || run >= 5;
  return <div><h2>Review an invented day again</h2>
    {!allowed ? spent ? <p>{problemText.run_limit}</p> : checking ? <p role="status">Checking whether a new run is available</p>
      : <><p>A new run is not available for this browser right now.</p><button type="button" className="solid quiet" onClick={onCheck}>Check again</button></> : <>
      <p>A new run has new invented payments and starts empty. This finished run stays saved.</p>
      <label><input type="checkbox" checked={sure} disabled={busy} onChange={(event) => setSure(event.target.checked)} />I want to start a new run</label>
      <button type="button" className="solid quiet" disabled={!sure || busy} onClick={onStart}>{busy ? "Starting a new run" : "Start again"}</button>
      {problem && <p role="alert" className="alarm">{problemText[problem]}</p>}</>}
  </div>;
}

export interface DebriefProps {
  source: ReviewSource;
  run: DemoRun | null;
  replay: Replay | null;
  /** Opens one reviewed payment read-only in the workspace. */
  onOpen: (place: Pick<DebriefExample, "recommendation_id" | "relative_day" | "daily_rank">) => void;
  onBrowse: () => void;
  onRefused: (error: unknown) => void;
  leave?: ReactNode;
  again: AgainProps | null;
  /** The form that opens another prepared run. */
  another?: ReactNode;
}

/** The debrief of a finished review, for the demo and for a historical run. Nothing here can change the review. */
export default function Debrief({ source, run, replay, onOpen, onBrowse, onRefused, leave, again, another }: DebriefProps) {
  const debrief = useAnswer<DebriefAnswer>(source.runId, "debrief", (signal) => source.getDebrief(signal));
  const [missedOffset, setMissedOffset] = useState(0);
  const missed = useAnswer<MissedCasePage>(source.runId, missedOffset, (signal) => source.listMissedCases(MISSED_PAGE, missedOffset, signal));
  const words = wordsFor(source.kind), say = debriefWords(source.kind), answer = debrief.data, failed = debrief.error;
  useEffect(() => { if (failed) onRefused(failed); }, [failed]);

  const demo = source.kind === "demo", totals = answer?.totals;
  const days = replay && (replay.declared_start_day === replay.declared_end_day ? `day ${replay.declared_start_day}` : `days ${replay.declared_start_day} to ${replay.declared_end_day}`);
  const eyebrow = run ? `Finished review, run ${run.run_number}` : replay ? `Finished ${replay.replay_kind === "smoke" ? "sample" : "full"} run, ${days}` : undefined;
  return <div className="report debrief">
    <PageTop eyebrow={eyebrow}
      title={totals ? `${totals.undecided > 0 ? `${count(totals.reviewed)} selected, ${count(totals.decided)} decided` : `${count(totals.reviewed)} reviewed`}. ${say.positives(totals.found)} found, ${count(totals.missed)} missed.` : failed ? "The debrief did not load" : "Opening the debrief"}
      lead={totals ? demo
        ? `${count(totals.payments)} invented payments held ${say.positives(totals.positives)}. This shows what a small review capacity can and cannot reach. It measures no model.`
        : `${count(totals.payments)} payments held ${say.positives(totals.positives)}. These counts describe this run only. They are not the held-out test, and no saving is claimed.`
        : failed ? "Your review is saved. Only this page could not be read from the server." : undefined}>
      <div className="top-side">
        {totals && <dl className="counts" aria-label="Saved review">
          <div><dt>Selected</dt><dd>{count(totals.reviewed)}<small> of {count(totals.payments)}</small></dd></div>
          <div><dt>Decided</dt><dd>{count(totals.decided)}<small> of {count(totals.reviewed)}</small></dd></div>
          <div><dt>Revealed</dt><dd>{count(totals.revealed)}<small> of {count(totals.reviewed)}</small></dd></div>
        </dl>}
        {leave}
      </div>
    </PageTop>
    {answer ? <>
      <SectionNav sections={SECTIONS} name="Debrief sections" />
      <DebriefCapacity debrief={answer} words={say} />
      <DebriefCases source={source} debrief={answer} words={words} say={say} missed={missed} onPage={(offset) => (offset === missedOffset ? missed.retry() : setMissedOffset(offset))} onOpen={onOpen} onBrowse={onBrowse} />
      <DebriefDecisions source={source} debrief={answer} run={run} words={words} say={say} />
      <DebriefAudit debrief={answer} missed={missed.data} run={run} words={words} />
      <section className="onward" id="onward" aria-label="What next">
        <div><h2>{demo ? "See the same trade on a public dataset" : "Compare the four capacities"}</h2>
          <p>{demo ? "The Policy Lab compares four review capacities on research data, kept apart from this demo." : "The Policy Lab shows A0 and a simple amount rule at each capacity, with their uncertainty."}</p>
          <Link to="policy" className="solid">Open the Policy Lab<ArrowRight size={17} weight="bold" aria-hidden="true" /></Link></div>
        {again ? <Again {...again} /> : <div><h2>Open another run</h2><p>Each prepared run keeps its own decisions and its own debrief.</p>{another}</div>}
      </section>
    </> : <section className="whole">{failed
      ? <><p role="alert">The server did not answer for this debrief.</p><button type="button" className="solid" onClick={debrief.retry}>Try again</button>{another}</>
      : <><div className="ghosts" aria-hidden="true"><i /><i /><i /></div><p role="status">Reading what this review recorded</p></>}</section>}
  </div>;
}

/** The review has not ended, so its outcomes stay on the server. This is what is saved so far. */
export function DebriefClosed({ demo, name, tally, payments, played, period, problem, onRetry, leave, another }: {
  demo: boolean; name: string; tally: { selected: number; decided: number; revealed: number } | null;
  /** All payments of the run, and for a historical run how many are played. */
  payments: number; played: number | null; period: string | null; problem: string | null; onRetry: () => void; leave?: ReactNode; another?: ReactNode;
}) {
  const rows: [string, number | null, number | null, string][] = [
    ...(played === null ? [] : [["Payments played", played, payments, "The queue grows as each day is played to its end"] as [string, number, number, string]]),
    ["Selected for review", tally?.selected ?? null, null, played === null ? `Of ${count(payments)} ${demo ? "invented " : ""}payments` : "Released so far"],
    ["Decisions saved", tally?.decided ?? null, tally?.selected ?? null, "Each with its reason and its audit record"],
    ["Outcomes revealed", tally?.revealed ?? null, tally?.selected ?? null, "Only after your own decision"],
  ];
  return <div className="report debrief shut">
    <section className="closed" aria-labelledby="closed-title">
      <div><LogoMark size={38} /><p className="eyebrow">{name}</p>
        <h1 id="closed-title" tabIndex={-1}>The debrief opens when the review is finished</h1>
        <p>{demo ? "It compares four review capacities, and it shows the problems the review list missed." : "It compares four review capacities, and it lists the labelled frauds the review list missed."} Until then those outcomes stay on the server.</p>
        <div className="ways"><Link to="practice" className="solid">Continue reviewing<ArrowRight size={17} weight="bold" aria-hidden="true" /></Link>{leave}</div></div>
      <div><h2>Saved so far</h2>
        <dl className="so-far">{rows.map(([label, value, of, note]) => <div key={label}><dt>{label}<small>{note}</small></dt>
          <dd>{value === null ? "–" : count(value)}{of !== null && of > 0 && value !== null && <small> of {count(of)}</small>}</dd>
          {of !== null && value !== null && of > 0 && <i aria-hidden="true"><u style={{ width: `${(value / of) * 100}%` }} /></i>}</div>)}</dl>
        {problem && <p className="lost" role="alert">{problem}<button type="button" onClick={onRetry}>Try again</button></p>}
        {period && <p className="line">{period}</p>}</div>
    </section>
    {another && <details className="other-run"><summary>Open another run</summary>{another}</details>}
  </div>;
}
