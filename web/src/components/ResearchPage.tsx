import * as m from "motion/react-m";
import { useState } from "react";
import * as api from "../api";
import { useAnswer } from "../answer";
import { MEASURE, MEASURES, percent, range } from "../measures";
import { Check, Info, Minus, WarningCircle } from "../shell/icons";
import { Link } from "../shell/router";
import { SectionNav } from "../shell/SectionNav";
import { PageTop } from "../shell/Shell";
import type { Measure, ResearchDifference, ResearchEvidence, ResearchInterval } from "../types";
import { capital, count } from "../visuals/format";
import { AMOUNT_RULE, Found, Limit, STATUS, Verdict } from "../visuals/Research";
import { BUDGET } from "../debriefWords";
import { CopyButton } from "./CopyButton";
import Methodology from "./Methodology";

const SECTIONS = [{ id: "result", label: "Held-out result" }, { id: "compare", label: "N3 against A0" }, { id: "method", label: "How it was built" },
  { id: "development", label: "Development" }, { id: "rules", label: "Behaviour rules" }, { id: "bounds", label: "What it shows" }, { id: "sources", label: "Sources" }];
const ORDER = ["n3", "a0", "amount_rule"];

function Result({ data }: { data: ResearchEvidence["held_out"] }) {
  const limits = data.limits_set_in_advance, by = (method: string) => data.methods.find((item) => item.method === method)!;
  const rows = (measure: Measure) => ORDER.map((method) => ({ method, name: by(method).name, interval: by(method)[measure] }));
  const lead = data.paired_differences.find((item) => item.pair === "n3_minus_amount_rule");
  return <section id="result" aria-labelledby="result-title">
    <div className="head"><h2 id="result-title" tabIndex={-1}>Held-out result</h2><p>Days {data.first_day} to {data.last_day}, {BUDGET[data.budget]} capacity, run once and closed</p></div>
    <ol className="steps3"><li><b>Limits set first</b><span>Precision and false positives, frozen before the test</span></li>
      <li><b>{count(data.payments)} new payments</b><span>{data.day_count} days never used to choose a model, {count(data.fraud_labels)} labelled frauds</span></li>
      <li><b>One run</b><span>{count(data.reviews_per_method)} reviews for each method, then closed for good</span></li></ol>
    <div className="res-view"><div><h3>What held up</h3><p className="cap-p">Labelled fraud found in the same {count(data.reviews_per_method)} reviews</p>
      <Found methods={data.methods} reviews={data.reviews_per_method} />
      <Verdict ok>N3 found {count(by("n3").found)} and A0 {count(by("a0").found)}, against {count(by("amount_rule").found)} for the amount rule.</Verdict>
      {lead && lead.recall.lower > 0 && <Verdict ok>N3’s lead over the amount rule is clear. The whole interval of the difference is above zero.</Verdict>}
      <Verdict ok>The rule for passing was fixed in advance, and the failure was published.</Verdict>
      <p className="def">{AMOUNT_RULE}</p></div>
      <div><h3>What failed</h3><p className="cap-p">The dot is the result, the band its 95% interval. The tinted side passes</p>
        <h4>Precision: lower end at least {percent(limits.precision_lower_end_at_least, 0)}</h4>
        <Limit rows={rows("precision")} limit={limits.precision_lower_end_at_least} passes="above" max={0.6} step={0.2} show={percent} tick={MEASURE.precision.tick} />
        <h4>False positives per 1,000: upper end at most {limits.false_positives_per_1000_upper_end_at_most}</h4>
        <Limit rows={rows("false_positives_per_1000")} limit={limits.false_positives_per_1000_upper_end_at_most} passes="below" max={12} step={3} show={MEASURE.false_positives_per_1000.show} tick={String} />
        {data.failures.map((failure) => <Verdict key={failure.limit} ok={failure.met}>{failure.sentence}</Verdict>)}</div></div>
    <p className="line">{data.both_failures_stand}</p>
    <div className="scroll" tabIndex={0} role="region" aria-label="Held-out values, scrolls sideways when narrow"><table><caption>Held-out values with 95% intervals</caption>
      <thead><tr><th scope="col">Method</th><th scope="col" className="n">Found</th>{MEASURES.map((item) => <th key={item} scope="col" className="n">{MEASURE[item].name}</th>)}<th scope="col">Limits met</th></tr></thead>
      <tbody>{data.methods.map((row) => <tr key={row.method}><th scope="row">{row.name}<small>{STATUS[row.status] ?? row.status}</small></th><td className="n">{count(row.found)}</td>
        {MEASURES.map((item) => <td key={item} className="n">{MEASURE[item].show(row[item].point)}<small>{range(item, row[item])}</small></td>)}
        <td>{[row.meets_precision_limit, row.meets_false_positive_limit].filter(Boolean).length} of 2{row.decides_the_gate && <small>decides adoption</small>}</td></tr>)}</tbody></table></div>
  </section>;
}

const SPAN: Record<Measure, number> = { precision: 0.4, recall: 0.12, false_positives_per_1000: 4 };
const PAIR: Record<string, string> = { n3_minus_a0: "N3 minus A0", n3_minus_amount_rule: "N3 minus the amount rule" };
const change = (measure: Measure, value: number) => { const shown = measure === "false_positives_per_1000" ? value : value * 100; return `${shown < 0 ? "−" : "+"}${Math.abs(shown).toFixed(2)}`; };
const holdsZero = (interval: ResearchInterval) => interval.lower <= 0 && interval.upper >= 0;

function Compare({ pairs }: { pairs: ResearchDifference[] }) {
  const models = pairs.find((item) => item.pair === "n3_minus_a0"), open = models ? MEASURES.every((measure) => holdsZero(models[measure])) : false;
  return <section id="compare" aria-labelledby="compare-title">
    <div className="head"><h2 id="compare-title" tabIndex={-1}>Was N3 better than A0?</h2><p>Differences on the same held-out days, 95% intervals</p></div>
    {open && <p className="say">The test does not show it. Every N3 minus A0 interval includes zero. A0 stays because the candidate failed, not because A0 passed.</p>}
    <div className="forest">{MEASURES.map((measure) => { const span = SPAN[measure], at = (value: number) => `${((value + span) / (2 * span)) * 100}%`;
      return <div key={measure}><h3>{MEASURE[measure].name}<small>{measure === "false_positives_per_1000" ? "Per 1,000 payments. Lower is better" : "Percentage points. Higher is better"}</small></h3>
        {pairs.map((pair) => { const value = pair[measure], zero = holdsZero(value); return <div className="diff" key={pair.pair} data-m={zero ? "amount_rule" : "n3"}><p>{PAIR[pair.pair] ?? pair.pair}<b>{change(measure, value.point)}</b></p>
          <div aria-hidden="true"><i className="zero" /><i className="iv" style={{ left: at(value.lower), width: `${((value.upper - value.lower) / (2 * span)) * 100}%` }} /><i className="pt" style={{ left: at(value.point) }} /></div>
          <small>{change(measure, value.lower)} to {change(measure, value.upper)}{zero ? ", includes zero" : ""}</small></div>; })}
        <p className="ends" aria-hidden="true"><span>{change(measure, -span)}</span><span>0</span><span>{change(measure, span)}</span></p></div>; })}</div>
  </section>;
}

function Development({ data }: { data: ResearchEvidence["development"] }) {
  const [measure, setMeasure] = useState<Measure>("precision"), of = (budget: (typeof data.budgets)[number], method: string) => budget.methods.find((item) => item.method === method)!;
  const always = data.budgets.every((budget) => of(budget, "n3").found > of(budget, "a0").found);
  return <section id="development" aria-labelledby="development-title">
    <div className="head"><h2 id="development-title" tabIndex={-1}>Development results</h2><p>Days {data.first_day} to {data.last_day}, {count(data.payments)} payments, {percent(data.fraud_rate)} labelled fraud</p></div>
    <p className="warn"><Info size={18} weight="duotone" aria-hidden="true" /><span>{data.label}</span></p>
    {always && <p className="say">N3 found more fraud than A0 at all four capacities here. The held-out test did not prove that lead.</p>}
    <div className="four">{data.budgets.map((budget) => { const most = Math.max(...budget.methods.map((item) => item.found)); return <div key={budget.budget}><h3>{BUDGET[budget.budget]}<small>{count(budget.reviews)} reviews</small></h3>
      {ORDER.map((method) => { const row = of(budget, method); return <p key={method} data-m={method}><span>{row.name}</span><i aria-hidden="true"><u style={{ width: `${(row.found / most) * 100}%` }} /></i><b>{count(row.found)}</b></p>; })}</div>; })}</div>
    <p className="line">Frauds found. Each capacity has its own scale, so compare bars inside one group only.</p>
    <div className="head tight"><h3>{MEASURE[measure].plain}</h3><div className="seg" role="group" aria-label="Measure">{MEASURES.map((item) => <button type="button" key={item} aria-pressed={item === measure} onClick={() => setMeasure(item)}>
      {item === measure && <m.i layoutId="research-measure" aria-hidden="true" />}<span>{MEASURE[item].name}</span></button>)}</div></div>
    <div className="scroll" tabIndex={0} role="region" aria-label="Development values, scrolls sideways when narrow"><table><caption className="sr-only">{MEASURE[measure].name} on the development days</caption>
      <thead><tr><th scope="col">Capacity</th><th scope="col" className="n">Reviews</th>{ORDER.map((method) => <th key={method} scope="col" className="n">{of(data.budgets[0], method).name}</th>)}</tr></thead>
      <tbody>{data.budgets.map((budget) => <tr key={budget.budget}><th scope="row">{BUDGET[budget.budget]}</th><td className="n">{count(budget.reviews)}</td>
        {ORDER.map((method) => <td key={method} className="n">{MEASURE[measure].show(of(budget, method)[measure].point)}<small>{range(measure, of(budget, method)[measure])}</small></td>)}</tr>)}</tbody></table></div>
    <p className="line">The <Link to="policy">Policy Lab</Link> draws A0 and the amount rule at each capacity.</p>
  </section>;
}

function Rules({ data }: { data: ResearchEvidence["bridge"] }) {
  return <section id="rules" aria-labelledby="rules-title">
    <div className="head"><h2 id="rules-title" tabIndex={-1}>Merchant behaviour rules</h2><p>Development days, a separate small test</p></div>
    <p className="say">{data.sentence}</p>
    <div className="rule-view"><div className="scroll" tabIndex={0} role="region" aria-label="Rules at four capacities, scrolls sideways when narrow"><table><caption>Labelled fraud found</caption>
      <thead><tr><th scope="col">Capacity</th><th scope="col" className="n">Reviews</th><th scope="col" className="n">Tested rules</th><th scope="col" className="n">Amount rule</th><th scope="col" className="n">By chance</th><th scope="col" className="n">A0</th><th scope="col" className="n">N3</th></tr></thead>
      <tbody>{data.budgets.map((row) => <tr key={row.budget}><th scope="row">{BUDGET[row.budget]}</th><td className="n">{count(row.reviews)}</td><td className="n"><b>{count(row.rules_found)}</b></td><td className="n">{count(row.amount_rule_found)}</td>
        <td className="n">{row.found_by_chance.toFixed(0)}</td><td className="n">{count(row.a0_found)}</td><td className="n">{count(row.n3_found)}</td></tr>)}</tbody></table></div>
      <ul className="rule-list">{data.tested_rules.map((rule) => <li key={rule.rule}><Check size={15} weight="bold" aria-hidden="true" /><span><b>{rule.rule} measured</b><small>Using {rule.stand_in}</small></span></li>)}
        {data.untestable_rules.map((rule) => <li key={rule.rule} data-no><Minus size={15} weight="bold" aria-hidden="true" /><span><b>{rule.rule} not testable</b><small>{capital(rule.reason)}</small></span></li>)}</ul></div>
    <p className="line">{data.success_wording} {data.shows_signal ? "They do." : "They do not."}</p>
    <p className="line">{data.limits}</p>
  </section>;
}

/** What the project does show, beside the limits that the server gives. */
const SHOWS = ["A ranking can be tested the way a team would use it: with a fixed number of reviews each day.", "No input looks ahead. Later payments and labels change nothing that was known earlier.",
  "Limits can be written down first, and a failed result can be published.", "A reviewer can decide before seeing the answer, and the server keeps that order."];

/** All measured research in one place: what held up, what failed, how it was made and what it cannot show. */
export default function ResearchPage() {
  const { data, error, retry } = useAnswer<ResearchEvidence>("research", "evidence", (signal) => api.getResearchEvidence(signal));
  const ready = data?.held_out && data.development ? data : null;
  if (!ready) return <div className="report research"><PageTop title="Research" lead="The held-out test, the comparisons and how the models were built." />
    <section className="whole">{error || data ? <><h2>The research is not shown</h2>
      <p className="lost" role="alert"><WarningCircle size={20} aria-hidden="true" />{error instanceof Error && error.name === "ConnectionError" ? "The server could not be reached" : "The files behind this page could not be checked"}, so no figure is shown.<button type="button" onClick={retry}>Try again</button></p>
      <p className="line">The result still stands: N3 missed both acceptance limits, so it was not adopted.</p></>
      : <><p className="line" role="status">Checking the research files</p><div className="ghosts" aria-hidden="true"><i /><i /><i /></div></>}</section></div>;
  const passed = ready.held_out.passed;
  return <div className="report research">
    <PageTop title={passed ? "Research" : "N3 far outperformed a simple rule. It failed both limits, so it was not adopted."}
      lead="A trained model has to earn its place. This page keeps the gains, the two failed limits and the open questions together." />
    <SectionNav sections={SECTIONS} name="Research sections" />
    <Result data={ready.held_out} />
    <Compare pairs={ready.held_out.paired_differences} />
    <Methodology evidence={ready} />
    <Development data={ready.development} />
    <Rules data={ready.bridge} />
    <section id="bounds" aria-labelledby="bounds-title"><div className="head"><h2 id="bounds-title" tabIndex={-1}>What this shows, and what it does not</h2></div>
      <div className="bounds"><div><h3>It shows</h3><ul>{SHOWS.map((line) => <li key={line}><Check size={15} weight="bold" aria-hidden="true" />{line}</li>)}</ul></div>
        <div><h3>It does not show</h3><ul data-no>{ready.model_limits.statements.map((line) => <li key={line}><Minus size={15} weight="bold" aria-hidden="true" />{line}</li>)}</ul></div></div></section>
    <section id="sources" aria-labelledby="sources-title"><div className="head"><h2 id="sources-title" tabIndex={-1}>Sources</h2><p>If one of these files changes, this page shows no numbers</p></div>
      <ul className="files">{ready.source_files.map((file) => <li key={file.path}><b>{file.path}</b><code title={file.sha256}>{file.sha256}</code><CopyButton text={file.sha256} label={`hash of ${file.path}`} /></li>)}</ul></section>
  </div>;
}
