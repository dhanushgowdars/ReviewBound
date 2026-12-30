// Earlier payments on the same card, on a true time axis. Circle area is amount, with no minimum
// size: a pale ring marks the small ones instead.
import type { DrawnPayment } from "./examples";
import { clock, rupees } from "./format";
import { useWidth } from "./useWidth";

const HEIGHT = 206, AXIS = 96, HOUR = 3600, DAY = 86400;
const STEPS = [900, 1800, HOUR, 2 * HOUR, 6 * HOUR, 12 * HOUR, DAY, 2 * DAY, 7 * DAY, 14 * DAY, 30 * DAY];

/** Round times before the payment: at most four, at even steps. */
function timeMarks(span: number) {
  if (span <= 2 * HOUR) return [3600, 2700, 1800, 900];
  const step = STEPS.find((size) => span / size <= 4.01) ?? Math.ceil(span / (4 * 30 * DAY)) * 30 * DAY;
  return Array.from({ length: Math.floor(span / step) }, (_, index) => (index + 1) * step).reverse();
}
const before = (seconds: number, slim: boolean) => {
  const [size, unit, short] = seconds < 2 * HOUR ? [60, "min", "m"] : seconds < 2 * DAY ? [HOUR, "h", "h"] : [DAY, "days", "d"];
  return slim ? `−${seconds / (size as number)}${seconds < 2 * HOUR ? "" : short}` : `${seconds / (size as number)} ${unit} before`;
};

export function CardTrail({ payment, amountText = rupees }: { payment: DrawnPayment; amountText?: (value: number | null) => string }) {
  const [box, width] = useWidth<HTMLDivElement>(), slim = width < 480, largest = slim ? 38 : 50;
  const left = slim ? 14 : 34, right = largest + (slim ? 2 : 26);
  const amount = payment.amount ?? 0, now = payment.second, first = Math.min(now - HOUR, ...payment.earlier.map((item) => item.second));
  const most = Math.max(amount, ...payment.earlier.map((item) => item.amount ?? 0));
  const times = Number(payment.parts.find((part) => part.group === "amount_vs_usual")?.actual_value) || 0;
  const x = (second: number) => left + ((second - first) / (now - first || 1)) * (width - left - right);
  const radius = (value: number) => (most ? largest * Math.sqrt(value / most) : 0);
  const size = radius(amount), usual = times > 1 ? size / Math.sqrt(times) : 0, hour = x(now) - x(now - HOUR);
  const roomy = size >= 34, manyDays = Math.floor(first / DAY) !== Math.floor(now / DAY);
  const when = (second: number) => (manyDays ? `Day ${Math.floor(second / DAY)}` : clock(second));
  // Payments close together share the space of one label. The table under the drawing names every one.
  let free = x(now) - (slim ? 46 : 56);
  const named = new Set([...payment.earlier].sort((a, b) => b.second - a.second).filter((item) => {
    const at = x(item.second);
    if (at > free) return false;
    free = at - (slim ? 50 : 64);
    return true;
  }));
  return <div ref={box} className="trail">{width > 0 && <svg width={width} height={HEIGHT} role="img"
    aria-label={`Earlier payments: ${payment.earlier.map((item) => `${amountText(item.amount)} at ${clock(item.second)}${manyDays ? ` on day ${Math.floor(item.second / DAY)}` : ""}`).join(", ") || "none"}. This payment: ${amountText(payment.amount)} at ${clock(now)}.`}>
    {hour >= 24 && <rect x={x(now - HOUR)} y="30" width={hour} height={AXIS + 20} className="hour" rx="6" />}
    {timeMarks(now - first).map((seconds, index) => <g key={seconds}><path d={`M${x(now - seconds)} 30V${AXIS + 50}`} className="grid" />
      <text x={x(now - seconds)} y="20" textAnchor={index === 0 && x(now - seconds) < 50 ? "start" : "middle"} className="small">{before(seconds, slim)}</text></g>)}
    <path d={`M0 ${AXIS}H${width}`} className="axis" />
    {payment.earlier.map((item, index) => {
      const at = x(item.second), r = radius(item.amount ?? 0);
      return <g key={index} className="past">
        {named.has(item) && <path d={`M${at} ${AXIS + r + 4}V${HEIGHT - 40}`} className="stem" />}
        <circle cx={at} cy={AXIS} r={r + 6} className="halo" /><circle cx={at} cy={AXIS} r={r} />
        {named.has(item) && <><text x={at} y={HEIGHT - 24} textAnchor="middle" className="amt">{amountText(item.amount)}</text>
          <text x={at} y={HEIGHT - 7} textAnchor="middle" className="small">{when(item.second)}</text></>}
      </g>;
    })}
    <g className="this">
      <circle cx={x(now)} cy={AXIS} r={size || 6} />
      {usual > 0 && <circle cx={x(now)} cy={AXIS + size - usual - 4} r={usual} className="usual" />}
      {roomy ? <text x={x(now)} y={usual > 0 ? AXIS - 10 : AXIS + 5} textAnchor="middle" className="on">{amountText(payment.amount)}</text>
        : <text x={x(now)} y={AXIS - (size || 6) - 10} textAnchor="middle" className="amt">{amountText(payment.amount)}</text>}
      <text x={x(now)} y={HEIGHT - 24} textAnchor="middle" className="amt">{slim ? "This one" : "This payment"}</text>
      <text x={x(now)} y={HEIGHT - 7} textAnchor="middle" className="small">{when(now)}</text>
    </g>
  </svg>}</div>;
}
