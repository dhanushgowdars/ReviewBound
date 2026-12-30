import { AnimatePresence } from "motion/react";
import * as m from "motion/react-m";
import { useCallback, useEffect, useState, type KeyboardEvent, type ReactNode } from "react";
import * as api from "../api";
import { Logo } from "../shell/Brand";
import { DataLabel } from "../shell/DataLabel";
import {
  ArrowRight, ChartLineUp, ClockCounterClockwise, CreditCard, LockSimple, SealCheck, WarningCircle,
} from "../shell/icons";
import { Link, type Route } from "../shell/router";
import type { DemoRun, ResearchEvidence } from "../types";
import { CardTrail } from "../visuals/CardTrail";
import { EXAMPLES } from "../visuals/examples";
import { capital, clock, count, inWords, rupees } from "../visuals/format";
import { Ground, LockedSeal } from "../visuals/LineWork";
import { AMOUNT_RULE, Found, Limit, Verdict } from "../visuals/Research";
import { ScoreBars, ScoreFlow, sentence } from "../visuals/ScoreFlow";
import { PRACTICE_PLACES, Stream } from "../visuals/Stream";
import { useWidth } from "../visuals/useWidth";
import { demoAction, type DemoState } from "./demoAction";

type Place = "hero" | "preview" | "footer";
interface Demo { state: DemoState; action: ReturnType<typeof demoAction>; asked: Place; ask: (place: Place) => void; }

function Go({ demo, at, className, short, children }: {
  demo: Demo; at: Place; className: string; short?: string; children?: string;
}) {
  const { action } = demo;
  return <button type="button" className={className} disabled={action.disabled} onClick={() => demo.ask(at)}>
    {(action.kind === "busy" ? short : action.kind === "start" || action.kind === "continue" ? children : null) ?? action.label}
    <ArrowRight size={18} weight="bold" aria-hidden="true" /></button>;
}

/** What happened to a start, beside the button that was pressed. */
function Answer({ demo, at }: { demo: Demo; at: Place }) {
  const { note, alert, kind } = demo.action, { state } = demo;
  if (demo.asked !== at) return null;
  return <>
    {note && <p className={state.check === "checking" ? "sr-only" : "answer"} role={kind === "busy" ? "status" : undefined}>{note}</p>}
    {alert && <p className="trouble" role="alert"><WarningCircle size={18} aria-hidden="true" /><span>{alert}</span></p>}
  </>;
}

const STEPS = [
  { icon: ChartLineUp, title: "Why it is on the list", text: "The score is taken apart. Each part is as wide as the points it added or took away." },
  { icon: CreditCard, title: "How the card behaved", text: "Earlier payments on the same card sit on one time axis, with circle area in proportion to amount." },
  { icon: LockSimple, title: "Decide before you know", text: "Record a decision and a reason. Only then does the server release the outcome." },
];

function Preview({ demo }: { demo: Demo }) {
  const [step, setStep] = useState(0), [chosen, setChosen] = useState(0), [hot, setHot] = useState<string | null>(null);
  const payment = EXAMPLES[chosen], part = payment.parts.find((item) => item.group === hot);
  const move = (event: KeyboardEvent) => {
    if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return;
    const next = { ArrowDown: step + 1, ArrowRight: step + 1, ArrowUp: step - 1, ArrowLeft: step - 1, Home: 0, End: STEPS.length - 1 }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    const to = (next + STEPS.length) % STEPS.length;
    setStep(to); document.getElementById(`step-${to}`)?.focus();
  };
  return <section className="preview" id="preview" aria-labelledby="preview-title"><div className="wrap">
    <header><h2 id="preview-title" tabIndex={-1}>A short list is only useful if you can see why</h2><p>Try it here with two invented payments. Point at any part of the score.</p></header>
    <div className="bench">
      <div className="steps" role="tablist" aria-label="Preview" aria-orientation="vertical" onKeyDown={move}>
        {STEPS.map(({ icon: Glyph, title, text }, index) => <button type="button" key={title} role="tab" id={`step-${index}`} aria-selected={step === index}
          tabIndex={step === index ? 0 : -1} aria-controls="stage" onClick={() => setStep(index)}>
          {step === index && <m.i layoutId="step" />}<Glyph size={24} weight="duotone" aria-hidden="true" /><b>{title}</b><span>{text}</span></button>)}
      </div>
      <div className="stage" id="stage" role="tabpanel" aria-labelledby={`step-${step}`}><Ground />
        <div className="glass">
          <div className="swap" role="group" aria-label="Example payment">
            {EXAMPLES.map((item, index) => <button type="button" key={item.second} aria-pressed={chosen === index} onClick={() => setChosen(index)}>
              {chosen === index && <m.i layoutId="swap" />}<span><b>{rupees(item.amount)}</b> {item.product}<u>, {clock(item.second)}</u></span></button>)}
          </div>
          <AnimatePresence mode="wait" initial={false}>
            <m.div key={`${step}-${chosen}`} className="view" initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, transition: { duration: 0.1 } }}>
              {step === 0 && <><div className="wide"><ScoreFlow payment={payment} hot={hot} onHot={setHot} /></div>
                <div className="slim"><ScoreBars payment={payment} hot={hot} onHot={setHot} /></div>
                <p className="line" data-on={part ? true : undefined}>{part ? sentence(part) : "A published formula made this score. It is not a trained model or a probability."}</p></>}
              {step === 1 && <><CardTrail payment={payment} /><p className="line">Circle area is amount. The dashed circle is the card’s usual amount.</p></>}
              {step === 2 && <div className="sealed"><div className="vault"><LockedSeal /><span className="core"><LockSimple size={24} weight="bold" aria-hidden="true" /></span></div>
                <div><p>This outcome is not in the page. It stays on the server until a decision is recorded, and a recorded decision cannot be changed.</p>
                  <Go demo={demo} at="preview" className="solid-cta">Make the decision</Go></div></div>}
            </m.div>
          </AnimatePresence>
          <Answer demo={demo} at="preview" />
        </div>
      </div>
    </div></div></section>;
}

type Message = [from: number, to: number, words: string, kind: "send" | "ask" | "answer"];

/** Who asks whom, in order. The server lets the outcome through only after a recorded decision. */
function LockDrawing() {
  const [box, width] = useWidth<HTMLDivElement>(), small = width < 420, x = [width * 0.1, width * 0.5, width * 0.9];
  const lanes = small ? ["You", "Server", "Record"] : ["You", "ReviewBound server", "Audit record"];
  const rows: Message[] = [
    [0, 1, small ? "Decision" : "Decision and reason", "send"], [1, 2, "Recorded", "send"],
    [0, 1, small ? "Ask" : "Ask for the outcome", "send"], [1, 2, small ? "Decided?" : "Is a decision recorded?", "ask"],
    [1, 0, "Outcome", "answer"],
  ];
  return <div className="lock-plot"><div ref={box}>{width > 0 && <svg width={width} height="368" role="img" aria-label="You send a decision and a reason. The server records them. Only then does a request for the outcome succeed.">
    <defs><marker id="lock-tip" viewBox="0 0 8 8" refX="7" refY="4" markerWidth="8" markerHeight="8" orient="auto"><path d="M0 0 8 4 0 8Z" fill="context-stroke" /></marker></defs>
    {lanes.map((lane, index) => <g key={lane}><path d={`M${x[index]} 46V356`} className="lock-lane" />
      <text x={[0, x[1], width][index]} y="24" textAnchor={(["start", "middle", "end"] as const)[index]} className="who">{lane}</text></g>)}
    <rect x={x[1] - 7} y="70" width="14" height="272" rx="7" className="gate" />
    {rows.map(([from, to, words, kind], index) => {
      const y = 88 + index * 58, way = Math.sign(to - from);
      return <g key={words} data-kind={kind}><path d={`M${x[from] + (from === 1 ? 7 * way : 0)} ${y}H${x[to] - way * (to === 1 ? 10 : 3)}`} className="msg" markerEnd="url(#lock-tip)" />
        <text x={(x[from] + x[to]) / 2} y={y - 10} textAnchor="middle">{words}</text></g>;
    })}
  </svg>}</div></div>;
}

function Tested({ children }: { children: ReactNode }) {
  const [evidence, setEvidence] = useState<ResearchEvidence | "loading" | "failed">("loading");
  const load = useCallback(async (signal?: AbortSignal) => {
    setEvidence("loading");
    try {
      const answer = await api.getResearchEvidence(signal);
      if (!signal?.aborted) setEvidence(answer?.held_out ? answer : "failed");
    } catch { if (!signal?.aborted) setEvidence("failed"); }
  }, []);
  useEffect(() => { const controller = new AbortController(); void load(controller.signal); return () => controller.abort(); }, [load]);

  const result = typeof evidence === "object" ? evidence.held_out : null, limits = result?.limits_set_in_advance;
  const method = (name: string) => result?.methods.find((item) => item.method === name);
  const n3 = method("n3"), rule = method("amount_rule"), times = n3 && rule && rule.found > 0 ? Math.round(n3.found / rule.found) : null;
  const percent = (value: number, digits = 0) => `${(value * 100).toFixed(digits)}%`;
  return <section className="tested" id="research" aria-labelledby="tested-title"><div className="wrap">
    <DataLabel kind="research" />
    <header><h2 id="tested-title" tabIndex={-1}>{times ? `Our trained model found ${inWords(times)} times as many labelled fraud cases as a simple rule. It still failed our limits.`
      : "Our trained model found more labelled fraud cases than a simple rule. It still failed our limits."}</h2>
      <p>This is separate from the demo. The limits were written down first, then the test ran once on {result ? `${result.day_count} days and ${count(result.payments)} historical payments` : "historical payments"} never used to choose a model. N3 missed both limits, so it was not adopted.</p></header>
    {evidence === "loading" && <div className="results-state" aria-busy="true">Loading the measured results…</div>}
    {evidence === "failed" && <div className="results-state" role="status"><p>The measured results could not be loaded from the server, so no figure is shown here.</p>
      <button type="button" className="solid" onClick={() => void load()}>Load the results again</button></div>}
    {result && n3 && limits && <div className="results">
      <figure><h3>What it achieved</h3><p>Labelled fraud cases found in the same {count(result.reviews_per_method)} reviews</p>
        <Found methods={result.methods} reviews={result.reviews_per_method} />
        <Verdict ok>Both trained models found far more labelled fraud cases than the fixed rule.</Verdict>
        <Verdict ok>The limits were frozen before the test, and it ran once.</Verdict></figure>
      <figure><h3>What it failed</h3><p>N3 with its 95% interval. The tinted side would have passed</p>
        <h4>Precision had to reach {percent(limits.precision_lower_end_at_least)} at its lower end</h4>
        <Limit rows={[{ method: "n3", name: "N3", interval: n3.precision }]} limit={limits.precision_lower_end_at_least} passes="above" max={0.6} step={0.2} show={(value) => percent(value, 1)} tick={percent} />
        <h4>False positives per 1,000 had to stay at {limits.false_positives_per_1000_upper_end_at_most} or below at the upper end</h4>
        <Limit rows={[{ method: "n3", name: "N3", interval: n3.false_positives_per_1000 }]} limit={limits.false_positives_per_1000_upper_end_at_most} passes="below" max={9} step={3} show={(value) => value.toFixed(2)} tick={String} />
        {result.failures.map((failure) => <Verdict key={failure.limit} ok={failure.met}>{failure.sentence}</Verdict>)}</figure>
    </div>}
    <div className="fine-2"><p>{AMOUNT_RULE}</p><p>The test does not show N3 better than A0, the historical research baseline, which misses the same limits. Neither model scores the demo’s payments.</p>
      <Link to="research" className="solid">Read the full research<ArrowRight size={17} weight="bold" aria-hidden="true" /></Link></div>
    {children}
  </div></section>;
}

const SCREENS: [Route, string][] = [["entry", "Start"], ["practice", "Review"], ["debrief", "Debrief"], ["policy", "Policy Lab"], ["research", "Research"]];

function closing(run: DemoRun | null) {
  if (!run || run.state === "preparing") return "Two payments are selected. Neither is reviewed.";
  if (run.state === "completed") return "Your review is finished.";
  const left = run.released_cases - run.outcomes_revealed;
  if (left <= 0) return "Both are reviewed. Finish the day.";
  return `${capital(inWords(left))} ${left === 1 ? "payment is" : "payments are"} still waiting for you.`;
}

/** The start page of Concept D. Its graphics use labelled, invented examples; its actions use the real demo. */
export default function EntryPage({ state, context, testMode, historical, onStart, onRetry }: {
  state: DemoState; context: string; testMode: boolean; historical: ReactNode; onStart: () => void; onRetry: () => void;
}) {
  const [asked, setAsked] = useState<Place>("hero"), [places, setPlaces] = useState(PRACTICE_PLACES), action = demoAction(state);
  const demo: Demo = { state, action, asked, ask: (place) => { setAsked(place); (action.kind === "retry" ? onRetry : onStart)(); } };
  return <div className="site">
    <a className="skip-link" href="#preview-title">Skip to the preview</a>
    <main id="content" tabIndex={-1}>
      <section className="hero" aria-labelledby="entry-title">
        <div className="wrap nav"><Logo />
          <nav aria-label="On this page"><a href="#preview">Preview</a><a href="#lock">How it works</a><a href="#research">Research</a><Link to="policy">Policy Lab</Link></nav>
          <Go demo={demo} at="hero" className="nav-cta" short="One moment…" /></div>
        <div className="wrap lead">
          <h1 id="entry-title" tabIndex={-1}><span>200 payments today.</span> <span>Time to review <AnimatePresence mode="popLayout" initial={false}>
            <m.em key={places} initial={{ y: ".5em", opacity: 0 }} animate={{ y: 0, opacity: 1 }} exit={{ y: "-.5em", opacity: 0 }} transition={{ duration: 0.32, ease: [0.23, 1, 0.32, 1] }}>{inWords(places)}.</m.em></AnimatePresence></span></h1>
          <div><p>ReviewBound ranks a day of payments, selects only as many as your team can review, and shows the evidence behind each one.</p>
            <div className="acts"><Go demo={demo} at="hero" className="cta" /><small><span className="context-badge">{context}</span>. <span className="keep">No sign-up</span></small></div>
            <Answer demo={demo} at="hero" />
            {state.check === "unavailable" && <p className="answer">On a private set-up you can <a href="#historical">open a prepared historical run</a> instead.</p>}</div>
        </div>
        <Stream onPick={setPlaces} />
      </section>
      <Preview demo={demo} />
      <section className="lock" id="lock" aria-labelledby="lock-title"><div className="wrap">
        <div><h2 id="lock-title" tabIndex={-1}>Your decision comes first. Then the outcome.</h2>
          <p>Knowing what happened changes how a case looks. So the outcome is locked on the server, not hidden in the page.</p>
          <dl>
            <div><dt><LockSimple size={21} weight="duotone" aria-hidden="true" />Nothing to peek at</dt><dd>The page holds no outcome before a decision is recorded.</dd></div>
            <div><dt><SealCheck size={21} weight="duotone" aria-hidden="true" />Twelve record checks</dt><dd>The score, its parts and the facts are compared again for every case.</dd></div>
            <div><dt><ClockCounterClockwise size={21} weight="duotone" aria-hidden="true" />A lost answer is not a lost decision</dt><dd>Each save has its own key, so sending it twice records it once.</dd></div>
          </dl></div><LockDrawing /></div></section>
      <Tested>{historical}</Tested>
    </main>
    <footer><div className="wrap">
      <div className="closing"><div><h2>{closing(state.session?.status === "active" ? state.session.current_run : null)}</h2><Answer demo={demo} at="footer" /></div><Go demo={demo} at="footer" className="cta" /></div>
      <nav aria-label="Main">{SCREENS.map(([to, name]) => <Link key={to} to={to}>{name}</Link>)}{testMode && <Link to="test-mode">Test Mode</Link>}</nav>
      <p className="colophon"><Logo /><span>The demo is synthetic: every payment and outcome is invented. The research uses a public, anonymised historical dataset. The two are never mixed.</span></p>
    </div></footer>
  </div>;
}
