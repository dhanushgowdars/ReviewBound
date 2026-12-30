import * as m from "motion/react-m";
import { useState } from "react";
import * as api from "../api";
import { useAnswer } from "../answer";
import { BUDGET, reviews } from "../debriefWords";
import { axis, MEASURE, MEASURES, percent, range } from "../measures";
import { Info, WarningCircle } from "../shell/icons";
import { Link } from "../shell/router";
import type { Budget, BudgetComparison, Measure } from "../types";
import { count } from "../visuals/format";
import { AMOUNT_RULE } from "../visuals/Research";
import { useWidth } from "../visuals/useWidth";
import { CopyButton, shorten } from "./CopyButton";

type Method = "a0" | "amount_rule";
const METHODS: { key: Method; name: string }[] = [{ key: "a0", name: "A0" }, { key: "amount_rule", name: "Amount rule" }];
type Cell = BudgetComparison["cells"][number];
const cellOf = (data: BudgetComparison, capacity: Budget, method: Method): Cell =>
  data.cells.find((cell) => cell.capacity === capacity && (cell.ranker_id === "historical_amount_rule") === (method === "amount_rule"))!;

/** What one measured value counts, with the counts themselves. */
const counted = (measure: Measure, cell: Cell, data: BudgetComparison) => (measure === "recall" ? `${count(cell.tp)} of ${count(data.cohort.positive_labels)} frauds`
  : measure === "precision" ? `${count(cell.tp)} of ${count(cell.reviewed)} reviews` : `${count(cell.fp)} in ${count(data.cohort.eligible_rows)} payments`);

/** One measure at the four capacities, with its 95% intervals. The table holds every value as text. */
function Trend({ data, at, onPick, measure }: { data: BudgetComparison; at: Budget; onPick: (budget: Budget) => void; measure: Measure }) {
  const [box, width] = useWidth<HTMLDivElement>(), [over, setOver] = useState<Budget | null>(null);
  const { max, step } = axis(Math.max(...data.cells.map((cell) => cell[measure].upper)));
  const height = 264, left = 46, right = width < 520 ? 14 : 100, top = 14, base = 224, chosen = data.capacities.indexOf(at), shown = over ?? at;
  const x = (index: number) => left + 34 + (index / (data.capacities.length - 1)) * (width - left - right - 68), y = (value: number) => base - (value / max) * (base - top);
  return <div ref={box} className="trend">{width > 0 && <svg width={width} height={height} role="img" aria-label={`${MEASURE[measure].name} at four capacities. Every value is in the table below.`} onPointerLeave={() => setOver(null)}>
    <m.rect className="here" initial={false} animate={{ x: x(chosen) - 32 }} transition={{ duration: 0.3, ease: [0.77, 0, 0.175, 1] }} y={top - 6} width="64" height={base - top + 6} rx="8" />
    {Array.from({ length: Math.round(max / step) + 1 }, (_, index) => Number((index * step).toPrecision(6))).map((value) => <g key={value}>
      <path d={`M${left} ${y(value)}H${width - right}`} className={value ? "grid" : "zero"} /><text x={left - 9} y={y(value) + 4} textAnchor="end">{MEASURE[measure].tick(value)}</text></g>)}
    {[...METHODS].reverse().map(({ key, name }) => { const values = data.capacities.map((capacity) => cellOf(data, capacity, key)[measure]); return <g key={key} data-m={key} className="series">
      <m.path initial={false} animate={{ d: values.map((value, index) => `${index ? "L" : "M"}${x(index)} ${y(value.point)}`).join("") }} className="mean" />
      {values.map((value, index) => <g key={data.capacities[index]}><m.path className="spread" initial={false} animate={{ d: `M${x(index)} ${y(value.lower)}V${y(value.upper)}` }} />
        <m.circle cx={x(index)} initial={false} animate={{ cy: y(value.point) }} r={index === chosen ? 6 : 4.5} /></g>)}
      {right > 20 && <text x={x(values.length - 1) + 22} y={y(values[values.length - 1].point) + 5} className="named">{name}</text>}</g>; })}
    {data.capacities.map((capacity, index) => <g key={capacity} onClick={() => onPick(capacity)} onPointerEnter={() => setOver(capacity)} className="hit">
      <rect x={x(index) - 40} y="0" width="80" height={height} fill="transparent" /><text x={x(index)} y={base + 24} textAnchor="middle" className={index === chosen ? "named" : undefined}>{BUDGET[capacity]}</text></g>)}
  </svg>}
    <dl className="readout" aria-label={`${MEASURE[measure].name} at ${BUDGET[shown]}`}>{METHODS.map(({ key, name }) => { const cell = cellOf(data, shown, key), value = cell[measure]; return <div key={key} data-m={key}>
      <dt><i aria-hidden="true" />{name} at {BUDGET[shown]}</dt><dd><b>{MEASURE[measure].show(value.point)}</b> {range(measure, value)}<small>{counted(measure, cell, data)}</small></dd></div>; })}</dl>
  </div>;
}

/** Four review capacities for A0 and the amount rule, measured on the development days. */
export default function PolicyCapacity() {
  const answer = useAnswer<BudgetComparison>("policy", "comparison", (signal) => api.getBudgetComparison(signal)), data = answer.data;
  const [at, setAt] = useState<Budget>("0.01"), [measure, setMeasure] = useState<Measure>("recall");
  if (!data) return <section id="capacity" aria-labelledby="capacity-title"><h2 id="capacity-title" tabIndex={-1}>Four review capacities</h2>
    {answer.error ? <p className="lost" role="alert"><WarningCircle size={20} aria-hidden="true" />The comparison did not load, so no figure is shown. The calculator below still works.<button type="button" onClick={answer.retry}>Try again</button></p>
      : <><p className="line" role="status">Loading the comparison</p><div className="ghosts" aria-hidden="true"><i /><i /><i /></div></>}</section>;

  const a0 = cellOf(data, at, "a0"), rule = cellOf(data, at, "amount_rule"), index = data.capacities.indexOf(at), before = index > 0 ? cellOf(data, data.capacities[index - 1], "a0") : null;
  return <section id="capacity" aria-labelledby="capacity-title">
    <div className="head"><h2 id="capacity-title" tabIndex={-1}>Four review capacities</h2><p>Development days {data.cohort.first_day} to {data.cohort.last_day}, {count(data.cohort.eligible_rows)} payments</p></div>
    <p className="warn"><Info size={18} weight="duotone" aria-hidden="true" /><span>These days helped to choose the model. This is not final performance, and the review itself stays at 1%.</span><Link to="research">See the held-out test</Link></p>
    <div className="pol-view"><div className="mix">
      <fieldset className="cap-pick"><legend>Review capacity</legend>{data.capacities.map((capacity) => <label key={capacity} data-on={capacity === at || undefined}>
        <input type="radio" name="policy-capacity" checked={capacity === at} onChange={() => setAt(capacity)} />{capacity === at && <m.i layoutId="policy-capacity" aria-hidden="true" />}
        <span><b>{BUDGET[capacity]}</b><small>{count(cellOf(data, capacity, "a0").reviewed)}<u className="unit"> reviews</u></small></span></label>)}</fieldset>
      <h3>What {reviews(a0.reviewed)} found</h3>
      <ul className="yield">{METHODS.map(({ key, name }) => { const cell = key === "a0" ? a0 : rule; return <li key={key} data-m={key}><b>{name}</b>
        <i aria-hidden="true"><m.u initial={false} animate={{ width: `${(cell.tp / cell.reviewed) * 100}%` }} transition={{ duration: 0.45, ease: [0.23, 1, 0.32, 1] }} /></i>
        <p><span><b>{count(cell.tp)}</b> fraud</span><span><b>{count(cell.fp)}</b> not fraud</span></p></li>; })}</ul>
      <p className="say" aria-live="polite">{before
        ? `From ${BUDGET[before.capacity]} to ${BUDGET[at]}, A0 needs ${count(a0.reviewed - before.reviewed)} more reviews. They find ${count(a0.tp - before.tp)} more frauds, and ${count(a0.fp - before.fp)} of them find none.`
        : `Of ${count(data.cohort.positive_labels)} labelled frauds in these days, A0 reaches ${percent(a0.recall.point)} and the amount rule ${percent(rule.recall.point)}.`}</p>
    </div>
      <div><h3 id="measure-title">{MEASURE[measure].plain}</h3>
        <div className="seg" role="group" aria-label="Measure">{MEASURES.map((item) => <button type="button" key={item} aria-pressed={item === measure} onClick={() => setMeasure(item)}>
          {item === measure && <m.i layoutId="policy-measure" aria-hidden="true" />}<span>{MEASURE[item].name}</span></button>)}</div>
        <Trend data={data} at={at} onPick={setAt} measure={measure} />
        <p className="line">Upright lines are 95% intervals: other days could give another value. The capacities are drawn evenly apart, although the steps between them differ.</p></div></div>
    <div className="scroll" tabIndex={0} role="region" aria-label="All values with intervals, scrolls sideways when narrow"><table><caption>Every value, with its 95% interval</caption>
      <thead><tr><th scope="col">Capacity</th><th scope="col">Method</th><th scope="col" className="n">Reviews</th><th scope="col" className="n">Fraud found</th><th scope="col" className="n">Not fraud</th>{MEASURES.map((item) => <th scope="col" key={item} className="n">{MEASURE[item].name}</th>)}</tr></thead>
      {data.capacities.map((capacity) => <tbody key={capacity}>{METHODS.map(({ key, name }, row) => { const cell = cellOf(data, capacity, key); return <tr key={capacity + key} data-on={capacity === at || undefined}>
        {row === 0 && <th scope="rowgroup" rowSpan={METHODS.length}>{BUDGET[capacity]}</th>}<td>{name}</td><td className="n">{count(cell.reviewed)}</td><td className="n">{count(cell.tp)}</td><td className="n">{count(cell.fp)}</td>
        {MEASURES.map((item) => <td key={item} className="n">{MEASURE[item].show(cell[item].point)}<small>{range(item, cell[item])}</small></td>)}</tr>; })}</tbody>)}</table></div>
    <div className="notes"><p><b>Amount rule.</b> {AMOUNT_RULE}</p>
      <p><b>A0.</b> The historical research baseline. It missed the limits on the held-out days and is not approved for live payments.</p>
      <p className="src"><b>Source file.</b> {data.source_file.path}<small title={data.source_file.sha256}>{shorten(data.source_file.sha256)}<CopyButton text={data.source_file.sha256} label="source file hash" /></small></p></div>
  </section>;
}
