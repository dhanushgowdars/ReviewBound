import * as m from "motion/react-m";
import { useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import { DATASET, RECORDS, SEARCH, SIMPLE_MODELS, STEPS, VARIANTS, type RecordName } from "../methodology";
import { percent } from "../measures";
import { ArrowRight, CaretDown, CheckCircle, SealCheck, XCircle } from "../shell/icons";
import type { ResearchEvidence } from "../types";
import { count } from "../visuals/format";
import { Inputs, Ladder, LookBack, Periods, Settings, Share, Variants } from "../visuals/Method";

interface Chapter { id: string; tab: string; title: string; text: ReactNode; drawing: ReactNode; more: [string, ReactNode][]; records: RecordName[]; }

/** The six chapters. Results come from the API answer. Everything else is a fact of methodology.ts. */
function chapters(evidence: ResearchEvidence): Chapter[] {
  const held = evidence.held_out, day = evidence.development.budgets.find((item) => item.budget === "0.01")!;
  const dev = (method: string) => day.methods.find((item) => item.method === method)!, test = (method: string) => held.methods.find((item) => item.method === method)!;
  const best = (kind: string) => Math.max(...SIMPLE_MODELS.filter((item) => item.kind === kind).map((item) => item.found));
  return [
    { id: "question", tab: "Question", title: "Which payments should a small team check?", drawing: <Share />,
      text: <><p>A team can check only a few payments each day. So the useful question is how many frauds it finds in the reviews it can afford.</p>
        <p>Every method here gets the same number of reviews: 1% of each finished day.</p></>,
      more: [["The dataset", <p>IEEE-CIS, a public and anonymised card-payment set: {count(DATASET.payments)} payments in time order, {count(DATASET.fraud)} with the fraud label. Card, region and email values are masked. The label is the dataset’s own. It is not proof of a chargeback.</p>],
        ["Why accuracy would mislead", <p>Fraud is rare. A model that calls every payment good is right {percent(1 - DATASET.fraud / DATASET.payments)} of the time and finds nothing. Precision, recall and false positives at a fixed number of reviews show the real work.</p>]], records: ["data", "contract"] },
    { id: "time", tab: "Time order", title: "Learn on the past, test on the future", drawing: <Periods />,
      text: <><p>The payments were split by time, never at random. A random split would let a model learn from days after the ones it is tested on.</p>
        <p>Only whole days count, because a day is ranked after it ends.</p></>,
      more: [["Days that are not scored", <p>Both cuts fall inside a day, and the last day is not complete. Payments of days 101, 141 and 182 are therefore never scored. Those before a scored day can still be earlier history, without labels.</p>],
        ["What this cannot show", <p>The labels are final ones. The dataset does not say when each fraud was reported, so real reporting delays cannot be measured here.</p>]], records: ["contract"] },
    { id: "inputs", tab: "Inputs", title: "No input looks ahead", drawing: <><LookBack /><Inputs /></>,
      text: <><p>A payment may use only payments from earlier seconds. Payments in the same second never see each other, and no input uses a fraud label.</p>
        <p>Tests add later payments and change later labels. The earlier inputs stay the same.</p></>,
      more: [["How values are prepared", <p>Missing values stay visible as missing. A0 turns each category into its own column: 12,967 columns in all, 10 of them numbers. N3 uses LightGBM’s own way to read categories. Both learn the categories from training payments only.</p>],
        ["What was left out, and why", <p>The C, D, M and V columns and the identity data. Their meaning, or the time they become known, is not documented. The payment ID and the raw time only order the payments.</p>],
        ["How it was checked", <p>A second calculator that shares no code gave the same answer for 165,600 values. Seventeen planted bugs were all caught.</p>]], records: ["inputs", "encoding", "locked", "journey"] },
    { id: "first", tab: "First models", title: "Simple models first", drawing: <><p className="cap-p">Labelled frauds found in the same {count(day.reviews)} reviews, development days</p>
      <Ladder reviews={day.reviews} rows={[{ name: "Amount rule", method: "amount_rule", found: dev("amount_rule").found }, { name: "Best logistic regression", method: "simple", found: best("logistic") }, { name: "Best small tree", method: "simple", found: best("tree") }, { name: "LightGBM, A0", method: "a0", found: dev("a0").found }]} />
      <h4>Sixteen LightGBM settings, tried inside the training period</h4><Settings /></>,
      text: <><p>A complex model had to earn its place. A0 was kept because it found more than all seven simpler models, with every interval above zero.</p>
        <p>At a 5% budget the lead over logistic regression was not clear.</p></>,
      more: [["All seven simple models", <div className="scroll" tabIndex={0} role="region" aria-label="Simple models, scrolls sideways when narrow"><table><thead><tr><th scope="col">Model</th><th scope="col" className="n">Found</th><th scope="col" className="n">False positives</th></tr></thead><tbody>{SIMPLE_MODELS.map((row) => <tr key={row.name}><th scope="row">{row.name}</th><td className="n">{row.found}</td><td className="n">{row.wrong}</td></tr>)}</tbody></table></div>],
        ["How the settings were chosen", <><p>Each setting learned on the first 283,459 training payments and was scored on the last 70,865. The best was fitted once more on all 354,324. No development label was used.</p>
          <div className="scroll" tabIndex={0} role="region" aria-label="LightGBM settings, scrolls sideways when narrow"><table><thead><tr><th scope="col" className="n">Leaves</th><th scope="col" className="n">Depth</th><th scope="col" className="n">Rate</th><th scope="col" className="n">Smallest leaf</th><th scope="col" className="n">Trees</th><th scope="col" className="n">Average precision</th></tr></thead>
            <tbody>{SEARCH.map((row) => <tr key={row.join()} data-on={row[4] === 626 || undefined}>{row.map((value, index) => <td key={index} className="n">{index === 5 ? (value as number).toFixed(4) : index === 2 ? `0${value}` : value}</td>)}</tr>)}</tbody></table></div></>],
        ["Known weak points of A0", <p>Without the masked card values its average precision falls by about 18% to 26%. It also changes a lot from one period to another.</p>],
        ["How a score is explained", <p>LightGBM splits each score into one part for each input. The parts and the base value add up to the model’s raw total, checked for every shown case. The ranking score is made from that total. A part says what moved the score, not what caused fraud.</p>]], records: ["first", "second", "selection"] },
    { id: "better", tab: "Better inputs", title: "N3 came from testing inputs, not from more trees", drawing: <Variants />,
      text: <><p>375 training runs on earlier windows, days 41 to 100, compared inputs, encodings and tree counts. Two more trained N3 for the locked check. Without the last 28 fitting days, every model lost 30% to 47% of its finds.</p>
        <p>N3 was chosen by a rule agreed before the five-seed run. Of the setups that passed all six rules, it has the highest mean without recent days. N3, N2 and L5 cannot be told apart on that measure.</p></>,
      more: [["The six setups", <><div className="scroll" tabIndex={0} role="region" aria-label="Setups, scrolls sideways when narrow"><table><thead><tr><th scope="col">Setup</th><th scope="col">What it is</th><th scope="col" className="n">First frauds found, of 588</th></tr></thead><tbody>{VARIANTS.map((row) => <tr key={row.name}><th scope="row">{row.name}</th><td>{row.what}</td><td className="n">{row.first}</td></tr>)}</tbody></table></div><p>A seventh, N3 without a second card value, found more without recent days: 713.2. It failed three of the six rules, so it was only a reference.</p></>],
        ["What did not help", <p>Choosing the number of trees automatically did not help, and no single group of inputs was a proven gain. With all fitting days, N3 found fewer frauds than the other four candidates.</p>],
        ["Repeated fraud, not new fraud", <p>N3 finds 40 of 588 first frauds on a masked card number, about 7%. All these models mainly find repeated fraud.</p>],
        ["CatBoost was never trained on this data", <p>A safety test on invented data found that one payment’s label could influence another in the same second, and that one default input counts later payments. The work was put aside. Nothing is claimed about its results.</p>]], records: ["comparison", "evidence", "catboost"] },
    { id: "checks", tab: "Final checks", title: "One locked check, then one held-out run", drawing: <ol className="steps-down">{STEPS.map((step) => <li key={step.day} data-s={step.state}>{step.state === "failed" ? <XCircle size={20} weight="duotone" aria-hidden="true" /> : step.state === "met" ? <CheckCircle size={20} weight="duotone" aria-hidden="true" /> : <SealCheck size={20} weight="duotone" aria-hidden="true" />}
        <div><small>{step.day} 2026</small><b>{step.title}</b><p>{step.text}</p></div></li>)}</ol>,
      text: <><p>N3 was trained twice and both files were identical. All scores were fixed before any label was opened.</p>
        <p>On the held-out days N3 found {count(test("n3").found)} frauds and A0 {count(test("a0").found)}, in {count(held.reviews_per_method)} reviews each. N3 missed both limits. It stays inactive, and A0 stays the historical baseline.</p></>,
      more: [["How the intervals are made", <p>Whole days are drawn again at random, 2,000 times, and the measure is worked out each time. The interval holds the middle 95% of the answers. It shows how much the days differ, not what a real merchant would see.</p>],
        ["Why the result was lower", <><p>Two things changed after the development days. Fewer payments were fraud: 3.39% instead of 3.93%. That fits about 7 of the 16 points of precision that N3 lost. The ranking was also weaker, perhaps because the training data was older by then.</p><p>This explanation fits the totals. No experiment tested it.</p></>],
        ["With and without identity data", <p>Most reviews of both models went to payments with an identity record, where fraud is more common. These groups only describe the lists. They decided nothing.</p>],
        ["Will it be run again?", <p>No. A second run, or other limits, would turn the final test into one more choice.</p>]], records: ["check", "final"] },
  ];
}

/** How the models were built, in six chapters. One is open at a time, and each names its records. */
export default function Methodology({ evidence }: { evidence: ResearchEvidence }) {
  const all = chapters(evidence), [at, setAt] = useState(0), tabs = useRef<(HTMLButtonElement | null)[]>([]), top = useRef<HTMLHeadingElement>(null);
  const chapter = all[at], next = all[at + 1];
  const onKey = (event: KeyboardEvent) => {
    const to = ({ ArrowRight: at + 1, ArrowLeft: at - 1, Home: 0, End: all.length - 1 } as Record<string, number>)[event.key];
    if (to === undefined) return;
    event.preventDefault();
    const index = (to + all.length) % all.length;
    setAt(index); tabs.current[index]?.focus();
  };
  return <section id="method" aria-labelledby="method-title">
    <div className="head"><h2 id="method-title" tabIndex={-1}>How the models were built</h2><p>Six steps, from the project’s own records</p></div>
    <div className="steps-nav" role="tablist" aria-label="Steps of the work" onKeyDown={onKey}>{all.map((item, index) => <button type="button" role="tab" key={item.id} id={`step-${item.id}`} aria-controls="step-panel" aria-selected={index === at}
      tabIndex={index === at ? 0 : -1} data-done={index < at || undefined} ref={(element) => { tabs.current[index] = element; }} onClick={() => setAt(index)}>{index === at && <m.i layoutId="method-step" aria-hidden="true" />}<span>{item.tab}</span></button>)}</div>
    <m.div key={chapter.id} id="step-panel" role="tabpanel" aria-labelledby={`step-${chapter.id}`} className="chapter" initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.24, ease: [0.23, 1, 0.32, 1] }}>
      <div><h3 ref={top} tabIndex={-1}>{chapter.title}</h3>{chapter.text}</div>
      <div className="drawn">{chapter.drawing}</div>
      <div className="more-list">{chapter.more.map(([title, body]) => <details key={title}><summary><b>{title}</b><CaretDown size={14} weight="bold" aria-hidden="true" /></summary><div>{body}</div></details>)}</div>
      <p className="from">From {chapter.records.map((name, index) => <span key={name}>{index > 0 && ", "}<code>{RECORDS[name]}</code></span>)}</p>
      {next && <button type="button" className="onto" onClick={() => { setAt(at + 1); requestAnimationFrame(() => top.current?.focus()); }}>Next: {next.tab}<ArrowRight size={15} weight="bold" aria-hidden="true" /></button>}
    </m.div>
  </section>;
}
