import { useEffect, useState } from "react";
import * as api from "../api";
import { percent } from "../measures";
import { CaretDown, WarningCircle } from "../shell/icons";
import type { AssumptionName, Economics, EconomicsRequest, Span } from "../types";
import { rupees } from "../visuals/format";

interface Field { name: AssumptionName; label: string; unit: "₹" | "%"; help: string }
/** The five inputs of core/review_economics.py, in its own meaning. */
const FIELDS: Field[] = [
  { name: "net_loss_per_fraud", label: "Loss when a fraud gets through", unit: "₹", help: "Goods, shipping and fees you do not get back" },
  { name: "catch_rate", label: "Frauds your reviewer recognises", unit: "%", help: "Out of the real frauds they look at" },
  { name: "stoppable_rate", label: "Of those, still possible to stop", unit: "%", help: "Before the order leaves" },
  { name: "review_cost", label: "Cost of one review", unit: "₹", help: "The reviewer’s time for one order" },
  { name: "good_order_cost", label: "Cost a review adds to a good order", unit: "₹", help: "Contact, delay or a lost sale, on average" },
];
type Pair = [string, string];
const EXAMPLE: Record<AssumptionName, Pair> = { net_loss_per_fraud: ["1000", "2000"], catch_rate: ["80", "80"], stoppable_rate: ["90", "90"], review_cost: ["40", "40"], good_order_cost: ["5", "20"] };
const BOUNDS = ["Low", "High"] as const;

/** One typed number, or what is wrong with it. The server checks the same rules again. */
function read(text: string, unit: "₹" | "%"): number | string {
  const typed = text.trim();
  if (!typed) return "needs a low and a high number";
  // 1,600 and 1,00,000 are grouped digits. 2,5 could mean 2.5 or 25, so it is not guessed.
  if (typed.includes(",") && !/^\d{1,3}(,\d{2,3})*,\d{3}(\.\d*)?$/.test(typed)) return "has a comma in an unclear place. Use a point for decimals";
  const plain = typed.replace(/,/g, "");
  const value = Number(plain);
  if (!/^\d*\.?\d*$/.test(plain) || !Number.isFinite(value)) return "needs a number of zero or more";
  if (unit === "%" && value > 100) return "cannot be above 100%";
  return unit === "%" ? value / 100 : value;
}

type Checked = { body: EconomicsRequest } | { wrong: AssumptionName | "fraud_share"; message: string };
function check(values: Record<AssumptionName, Pair>, share: string): Checked {
  const assumptions = {} as Record<AssumptionName, Span>;
  for (const { name, label, unit } of FIELDS) {
    const [low, high] = values[name].map((text) => read(text, unit));
    if (typeof low === "string" || typeof high === "string") return { wrong: name, message: `${label}: ${typeof low === "string" ? low : high}.` };
    if (low > high) return { wrong: name, message: `${label}: the low number is above the high one.` };
    assumptions[name] = { low, high };
  }
  if (!share.trim()) return { body: { assumptions } };
  const mine = read(share, "%");
  return typeof mine === "string" ? { wrong: "fraud_share", message: `Your fraud share: ${mine}.` } : { body: { assumptions, fraud_share: { low: mine, high: mine } } };
}

const money = (value: number) => (Math.round(value) < 0 ? `−${rupees(-value)}` : rupees(Math.abs(value)));

/** The break-even share on a scale, and where the reader's own share falls. */
function Even({ span, mine, open }: { span: Span; mine: number | null; /** Some of the numbers never pay, so no share is safe for all of them. */ open: boolean }) {
  const top = [0.05, 0.1, 0.2, 0.3, 0.5, 1].find((value) => value >= Math.max(span.high * 1.25, (mine ?? 0) * 1.1)) ?? 1, at = (value: number) => `${Math.min(100, (value / top) * 100)}%`;
  const zones: ["no" | "maybe" | "yes", string][] = [["no", "Costs more than it stops"], ["maybe", "Depends on your numbers"], ["yes", "Pays for itself"]];
  const shown = zones.filter(([zone]) => (zone === "yes" ? !open : zone !== "maybe" || open || span.high > span.low));
  return <div className="even" role="img" aria-label={`Break-even fraud share: ${percent(span.low)} to ${percent(span.high)}${mine === null ? "" : `. Yours: ${percent(mine)}`}${open ? ". Above it, it still depends on your numbers" : ""}`}>
    <div className="bar" aria-hidden="true"><i data-z="no" style={{ left: 0, width: at(span.low) }} /><i data-z="maybe" style={{ left: at(span.low), width: open ? undefined : `${((span.high - span.low) / top) * 100}%`, right: open ? 0 : undefined }} />{!open && <i data-z="yes" style={{ left: at(span.high), right: 0 }} />}
      {mine !== null && <b style={{ left: at(mine) }}><span>Yours</span></b>}</div>
    <p aria-hidden="true"><span style={{ left: 0 }}>0%</span>{span.low / top > 0.06 && <span style={{ left: at(span.low) }}>{percent(span.low)}</span>}{span.high - span.low > top * 0.12 && span.high / top < 0.92 && <span style={{ left: at(span.high) }}>{percent(span.high)}</span>}<span style={{ left: "100%" }}>{percent(top, 0)}</span></p>
    <div className="zones" aria-hidden="true">{shown.map(([zone, text]) => <span key={zone} data-z={zone}>{text}</span>)}</div>
  </div>;
}

/** When a review pays for itself, from the reader's own numbers. The server does the arithmetic. */
export default function ReviewWorth() {
  const [values, setValues] = useState(EXAMPLE), [share, setShare] = useState(""), [turn, setTurn] = useState(0);
  const [answer, setAnswer] = useState<{ key: string; data: Economics | null; failed: boolean }>({ key: "", data: null, failed: false });
  const checked = check(values, share), wrong = "wrong" in checked ? checked : null, key = wrong ? "" : JSON.stringify((checked as { body: EconomicsRequest }).body) + turn;
  useEffect(() => {
    if (!key) return;
    const control = new AbortController();
    const timer = setTimeout(() => {
      Promise.resolve().then(() => api.getReviewEconomics((checked as { body: EconomicsRequest }).body, control.signal)).then(
        (data) => { if (!control.signal.aborted) setAnswer({ key, data, failed: false }); },
        () => { if (!control.signal.aborted) setAnswer((old) => ({ key, data: old.data, failed: true })); });
    }, 220);
    return () => { control.abort(); clearTimeout(timer); };
  }, [key]);
  const settled = answer.key === key, out = wrong || (settled && answer.failed) ? null : answer.data, changed = share !== "" || JSON.stringify(values) !== JSON.stringify(EXAMPLE);
  const set = (name: AssumptionName, index: number, text: string) => setValues((old) => ({ ...old, [name]: index ? [old[name][0], text] : [text, old[name][1]] }));

  return <section id="worth" aria-labelledby="worth-title">
    <div className="head"><h2 id="worth-title" tabIndex={-1}>When does a review pay for itself?</h2><p>Your assumptions, in rupees. Not measured results</p></div>
    <div className="worth">
      <form onSubmit={(event) => event.preventDefault()} aria-label="Your assumptions">
        <div className="columns" aria-hidden="true"><span>{changed ? "Your numbers" : "Example numbers. Put in your own"}</span><span>Low</span><span>High</span></div>
        {FIELDS.map(({ name, label, unit, help }) => <fieldset key={name} aria-describedby={`${name}-help`}><legend>{label}<small id={`${name}-help`}>{help}</small></legend>
          {BOUNDS.map((bound, index) => <label key={bound} data-wrong={wrong?.wrong === name || undefined}><span className="sr-only">{label}, {bound.toLowerCase()}</span>{unit === "₹" && <i aria-hidden="true">₹</i>}
            <input inputMode="decimal" autoComplete="off" value={values[name][index]} aria-invalid={wrong?.wrong === name || undefined} aria-describedby={wrong?.wrong === name ? "worth-wrong" : undefined} onChange={(event) => set(name, index, event.target.value)} />{unit === "%" && <i aria-hidden="true">%</i>}</label>)}</fieldset>)}
        <fieldset className="own" aria-describedby="share-help"><legend>Your fraud share<small id="share-help">Optional. Out of the orders you review. It is never filled in from the research</small></legend>
          <label data-wrong={wrong?.wrong === "fraud_share" || undefined}><span className="sr-only">Your fraud share</span><input inputMode="decimal" autoComplete="off" placeholder="None" value={share} aria-invalid={wrong?.wrong === "fraud_share" || undefined} aria-describedby={wrong?.wrong === "fraud_share" ? "worth-wrong" : undefined} onChange={(event) => setShare(event.target.value)} /><i aria-hidden="true">%</i></label></fieldset>
        {changed && <button type="button" className="reset" onClick={() => { setValues(EXAMPLE); setShare(""); }}>Back to the example numbers</button>}
      </form>
      <div className="result" aria-busy={!settled && !wrong ? true : undefined}>
        {wrong ? <p className="lost" role="alert" id="worth-wrong"><WarningCircle size={20} aria-hidden="true" />{wrong.message}</p>
          : settled && answer.failed ? <p className="lost" role="alert"><WarningCircle size={20} aria-hidden="true" />The calculator did not answer. Your numbers are still here.<button type="button" onClick={() => setTurn((value) => value + 1)}>Try again</button></p>
            : !out ? <p className="line" role="status">Working it out</p> : null}
        {out && <><p className="big" aria-live="polite">{out.sentence}</p>
          {out.break_even_share && <><Even span={out.break_even_share} mine={out.fraud_share?.low ?? null} open={out.never_pays_for_some_assumptions} />
            <p className="line">The scale is the share of reviewed orders that are real fraud. {out.never_pays_for_some_assumptions && "Some of your numbers never reach the break-even. "}</p></>}
          {out.net_per_review ? <p className="net"><b>{money(out.net_per_review.low)} to {money(out.net_per_review.high)}</b> for each review, on average, at the share you entered. This is your assumption worked through, not a result.</p>
            : <p className="net">Enter your fraud share to see what one review would cost or bring, on average.</p>}
          <details className="how"><summary>How this is worked out<CaretDown size={13} weight="bold" aria-hidden="true" /></summary>
            <ol><li><b>What a review can stop:</b> the loss, times the frauds recognised, times those still possible to stop. It counts only for real fraud.</li>
              <li><b>What a review costs:</b> the review itself, always. For a good order also the contact, delay or lost sale.</li>
              <li><b>Break-even:</b> the share of real fraud where both are equal. With low and high numbers it is worked out for every combination, so the answer is a range.</li></ol></details>
          <ul className="limits">{out.limitations.map((line) => <li key={line}>{line}</li>)}</ul></>}
      </div>
    </div>
  </section>;
}
