// The drawings of "How the models were built". Every size is a fixed fact of methodology.ts on a stated
// scale, except the look-back drawing, which shows an order in time and no measured value.
import { DATASET, INPUTS, LAST_DAY, PERIODS, SEARCH, VARIANTS, WINDOWS, number } from "../methodology";
import { count } from "./format";
import { useWidth } from "./useWidth";

/** Two hundred payments. The marked ones are the share that carries the fraud label. */
export function Share() {
  const marked = Math.round((DATASET.fraud / DATASET.payments) * 200);
  return <figure className="share"><div role="img" aria-label={`About ${marked} in every 200 payments carry the fraud label`}>{Array.from({ length: 200 }, (_, index) => <i key={index} data-on={(index * 37 + 11) % 200 < marked || undefined} />)}</div>
    <figcaption>Each square is one payment in 200. About <b>{marked} in 200</b> carry the fraud label.</figcaption></figure>;
}

/** The three periods on one line of days, to scale. */
export function Periods() {
  const at = (day: number) => ((day - 1) / LAST_DAY) * 100;
  return <figure className="periods"><div className="days" aria-hidden="true">{PERIODS.map((period) => <i key={period.id} data-p={period.id} style={{ left: `${at(period.first)}%`, width: `${at(period.last + 1) - at(period.first)}%` }} />)}
    <u style={{ left: `${at(WINDOWS.first)}%`, width: `${at(WINDOWS.last + 1) - at(WINDOWS.first)}%` }}>Research windows</u></div>
    <p className="ends" aria-hidden="true"><span>Day 1</span><span>Day {LAST_DAY}</span></p>
    <ul>{PERIODS.map((period) => <li key={period.id} data-p={period.id}><b>{period.name}</b><span>Days {period.first} to {period.last}</span><em>{count(period.rows)} payments</em><small>{period.use}</small></li>)}</ul></figure>;
}

/** What one payment may know: strictly earlier payments, and nothing else. */
export function LookBack() {
  const [box, width] = useWidth<HTMLDivElement>(), now = width * 0.62, y = 92, small = width < 460;
  const earlier = [0.05, 0.16, 0.24, 0.38, 0.49].map((part) => part * width), later = [0.8, 0.95].map((part) => part * width);
  return <div ref={box} className="look">{width > 0 && <svg width={width} height="176" role="img" aria-label="The inputs of a payment use earlier payments only. A payment in the same second and later payments are not counted.">
    <rect x="0" y="20" width={now - 22} height="112" rx="10" className="known" /><path d={`M0 ${y}H${width}`} className="axis" />
    {earlier.map((x) => <g key={x}><path d={`M${x} ${y - 9}C${x} ${y - 58} ${now} ${y - 58} ${now} ${y - 15}`} className="uses" /><circle cx={x} cy={y} r="7" className="past" /></g>)}
    <circle cx={now} cy={y} r="13" className="this" /><circle cx={now} cy={y + 30} r="7" className="no" />
    {later.map((x) => <circle key={x} cx={x} cy={y} r="7" className="no" />)}
    <text x="12" y="40" className="say-in">Earlier: counted</text><text x={now + 20} y={y - 20} className="name">This payment</text>
    <text x={now + 14} y={y + 35}>{small ? "Same second: no" : "Same second: not counted"}</text><text x={width} y={y - 20 + (small ? -22 : 0)} textAnchor="end">{small ? "Later: no" : "Later: not counted"}</text>
    <text x="0" y="164">Time</text><path d={`M36 160H${width - 4}m-6 -4l6 4l-6 4`} className="arrow" /></svg>}</div>;
}

/** The inputs of A0 and N3, one mark for each, by group. */
export function Inputs() {
  return <table className="inputs"><caption>Inputs by group</caption><thead><tr><th scope="col">Group</th><th scope="col">A0</th><th scope="col">N3</th></tr></thead>
    <tbody>{INPUTS.map((row) => <tr key={row.group}><th scope="row">{row.group}<small>{row.example}</small></th>
      {([["a0", row.a0], ["n3", row.n3]] as const).map(([method, amount]) => <td key={method} data-m={method}><b>{amount || "None"}</b><span aria-hidden="true">{Array.from({ length: amount }, (_, index) => <i key={index} />)}</span></td>)}</tr>)}</tbody>
    <tfoot><tr><th scope="row">All inputs</th><td><b>{INPUTS.reduce((sum, row) => sum + row.a0, 0)}</b></td><td><b>{INPUTS.reduce((sum, row) => sum + row.n3, 0)}</b></td></tr></tfoot></table>;
}

/** The found frauds of each kind of model in the same number of reviews. */
export function Ladder({ rows, reviews }: { rows: { name: string; method: string; found: number }[]; reviews: number }) {
  return <ul className="ladder">{rows.map((row) => <li key={row.name} data-m={row.method}><span>{row.name}</span><i aria-hidden="true"><u style={{ width: `${(row.found / reviews) * 100}%` }} /></i><b>{count(row.found)}</b></li>)}</ul>;
}

/** The sixteen settings by average precision on the last part of the training period. */
export function Settings() {
  const low = 0.165, high = 0.195, best = Math.max(...SEARCH.map((row) => row[5])), at = (value: number) => `${((value - low) / (high - low)) * 100}%`;
  return <figure className="settings"><div role="img" aria-label={`Sixteen settings. Average precision from ${Math.min(...SEARCH.map((row) => row[5])).toFixed(3)} to ${best.toFixed(3)}. The highest was chosen.`}>
    {SEARCH.map((row) => <i key={row.join()} data-best={row[5] === best || undefined} style={{ left: at(row[5]) }} />)}<b style={{ left: at(best) }}>Chosen</b></div>
    <p className="ends" aria-hidden="true"><span>{low}</span><span>Average precision</span><span>{high}</span></p></figure>;
}

/** Each setup with all fitting days, and with the last 28 removed. */
export function Variants() {
  const max = 1200, at = (text: string) => `${(number(text) / max) * 100}%`;
  return <figure className="variants"><p className="cap-p">Frauds found in 1,848 reviews, mean of five seeds</p><p className="legend" aria-hidden="true"><span data-k="late">Last 28 fitting days removed</span><span data-k="full">All fitting days</span></p>
    <ul>{VARIANTS.map((row) => <li key={row.name} data-n3={row.name === "N3" || undefined}><b>{row.name}</b><div aria-hidden="true"><u style={{ left: at(row.late), right: `calc(100% - ${at(row.full)})` }} /><i data-k="late" style={{ left: at(row.late) }} /><i data-k="full" style={{ left: at(row.full) }} /></div>
      <span><strong>{row.late}</strong><small>{row.full}</small></span></li>)}</ul>
    <p className="ends" aria-hidden="true"><span>0</span><span>{count(max)}</span></p></figure>;
}
