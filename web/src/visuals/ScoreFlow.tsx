// The score as a river. Thickness is points and is conserved: the start enters at the left,
// and each part joins from above or leaves below.
import { useEffect, useId, useState } from "react";
import type { Contribution } from "../types";
import type { DrawnPayment } from "./examples";
import { capital, clock, rupees, signed } from "./format";
import { useWidth } from "./useWidth";

const SHORT: Record<string, string> = {
  amount_vs_usual: "Vs usual", recent_payments: "Last hour", region: "Region", amount_size: "Amount",
  email_match: "Emails", time_of_day: "Time", card_history: "History",
};

const direction = (part: Contribution) => (part.contribution > 0 ? "up" : part.contribution < 0 ? "down" : "none");
/** What raised the score first, then what changed nothing, then what lowered it. */
const ordered = (parts: Contribution[]) => [...parts].sort((a, b) => (
  Math.sign(b.contribution) - Math.sign(a.contribution) || Math.abs(b.contribution) - Math.abs(a.contribution)));

function said(part: Contribution, payment: DrawnPayment) {
  const value = part.actual_value;
  if (value === null || part.missing) return "Missing";
  switch (part.group) {
    case "amount_vs_usual": return `${value}×`;
    case "recent_payments": case "card_history": return `${value} earlier`;
    case "amount_size": return rupees(Number(value));
    case "time_of_day": return clock(payment.second);
    default: return capital(String(value));
  }
}

export function sentence(part: Contribution) {
  const points = part.contribution;
  return `${part.display_name}: ${part.missing ? "missing" : part.actual_value}. ${points > 0
    ? `That added ${points} points.` : points < 0 ? `That took away ${-points} points.` : "That changed nothing."}`;
}

interface Props { payment: DrawnPayment; hot: string | null; onHot: (group: string | null) => void; }

const SCALE = 0.98, TOP = 62, HEIGHT = 304, FLOOR = 214, BEND = 9;

export function ScoreFlow({ payment, hot, onHot }: Props) {
  const [box, width] = useWidth<HTMLDivElement>(), [seen, setSeen] = useState(false), id = useId();
  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") { setSeen(true); return; }
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) { setSeen(true); observer.disconnect(); }
    }, { threshold: 0.35 });
    observer.observe(box.current!);
    return () => observer.disconnect();
  }, [box]);

  const parts = ordered(payment.parts), base = payment.base;
  const left = width < 600 ? 48 : 58, right = width - (width < 600 ? 82 : 96), step = (right - left) / parts.length;
  let up = FLOOR - base * SCALE, low = FLOOR;
  const marks = parts.map((part, index) => {
    const size = Math.abs(part.contribution) * SCALE, x = left + step * (index + 0.5), kind = direction(part);
    // Two concentric quarter turns, so a band keeps its exact width around the corner.
    if (kind === "up") {
      up -= size;
      const land = x + size / 2 + BEND, outer = BEND + size;
      return { part, x, size, kind, y: up,
        path: `M${x - size / 2} ${TOP}V${up - BEND}A${outer} ${outer} 0 0 0 ${land} ${up + size}H${right}V${up}H${land}A${BEND} ${BEND} 0 0 1 ${x + size / 2} ${up - BEND}V${TOP}Z` };
    }
    if (kind === "down") {
      const bottom = low, start = x - size / 2 - BEND, outer = BEND + size;
      low -= size;
      return { part, x, size, kind, y: bottom,
        path: `M${start - 1} ${bottom - size}h1A${outer} ${outer} 0 0 1 ${x + size / 2} ${bottom + BEND}V${HEIGHT - 58}H${x - size / 2}V${bottom + BEND}A${BEND} ${BEND} 0 0 0 ${start} ${bottom}h-1Z` };
    }
    return { part, x, size, kind, y: up, path: "" };
  });
  const cuts = marks.filter((mark) => mark.kind === "down");
  let bed = `M${left} ${FLOOR - base * SCALE}H${right}V${low}`;
  let edge = low;
  for (const cut of [...cuts].reverse()) { edge += cut.size; bed += `H${cut.x - cut.size / 2 - BEND}V${edge}`; }
  bed += `H${left}Z`;

  return <div className="flow" ref={box} data-hot={hot ?? undefined} data-seen={seen || undefined}>
    {width > 0 && <svg width={width} height={HEIGHT} role="group" aria-label={`The score starts at ${base} points and ends at ${payment.score}.`}>
      <defs>
        <linearGradient id={`${id}bed`} x1="0" x2="1"><stop offset="0" stopColor="#3b4c92" /><stop offset="1" stopColor="#1a2658" /></linearGradient>
        <linearGradient id={`${id}up`} gradientUnits="userSpaceOnUse" x1="0" x2="0" y1={TOP} y2={FLOOR - base * SCALE}><stop offset="0" stopColor="#ff9d7a" stopOpacity=".12" /><stop offset=".42" stopColor="#ff8462" /><stop offset="1" stopColor="#ee5f45" /></linearGradient>
        <linearGradient id={`${id}down`} gradientUnits="userSpaceOnUse" x1="0" x2="0" y1={FLOOR - 20} y2={HEIGHT - 58}><stop offset="0" stopColor="#178b98" /><stop offset=".5" stopColor="#25a8b3" /><stop offset="1" stopColor="#58c9cf" stopOpacity=".15" /></linearGradient>
        <clipPath id={`${id}wipe`}><rect className="wipe" x="0" y="0" width={width} height={HEIGHT} /></clipPath>
      </defs>
      <g clipPath={`url(#${id}wipe)`}>
        <path d={bed} fill={`url(#${id}bed)`} />
        {marks.map((mark) => mark.path && <path key={mark.part.group} className="stream" d={mark.path} data-kind={mark.kind}
          data-on={hot === mark.part.group || undefined} fill={`url(#${id}${mark.kind})`} />)}
        <path d={`M${right + 7} ${up}h5V${low}h-5`} className="bracket" />
      </g>
      <text x={left - 12} y={FLOOR - base * SCALE / 2 - 2} className="big" textAnchor="end">{base}</text>
      <text x={left - 12} y={FLOOR - base * SCALE / 2 + 14} className="small" textAnchor="end">start</text>
      <text x={right + 22} y={(up + low) / 2 + 4} className="total">{payment.score}</text>
      <text x={right + 23} y={(up + low) / 2 + 22} className="small">points</text>
      {marks.map(({ part, x, y, kind }) => {
        const top = kind === "down" ? HEIGHT - 36 : 18;
        return <g key={part.group} className="gauge" data-kind={kind} data-on={hot === part.group || undefined} tabIndex={0} role="img" aria-label={sentence(part)}
          onPointerEnter={() => onHot(part.group)} onPointerLeave={() => onHot(null)} onFocus={() => onHot(part.group)} onBlur={() => onHot(null)}>
          <rect x={x - step / 2} y={0} width={step} height={HEIGHT} fill="transparent" />
          {kind === "none" && <path d={`M${x} ${TOP - 8}V${y - 5}`} className="dash" />}
          <text x={x} y={top} textAnchor="middle" className="pts">{signed(part.contribution)}</text>
          <text x={x} y={top + 18} textAnchor="middle" className="name">{SHORT[part.group] ?? part.display_name}</text>
          <text x={x} y={top + (kind === "down" ? 32 : 34)} textAnchor="middle" className="small">{said(part, payment)}</text>
        </g>;
      })}
    </svg>}
  </div>;
}

/** Words for another kind of score than the demo's points. */
export interface BarWords {
  name: (part: Contribution) => string;
  value: (part: Contribution) => string;
  change: (value: number) => string;
  /** The line under the bars: what they start from, and what they come to. */
  start: string;
  total: string;
}

/** A round step that gives four to eight lines over the span. */
function roundStep(span: number) {
  const rough = span / 6, power = 10 ** Math.floor(Math.log10(rough || 1));
  return [1, 2, 5, 10].map((times) => times * power).find((step) => step >= rough)!;
}

/** The same parts as signed bars around one zero line. Every width uses the same scale. */
export function ScoreBars({ payment, hot, onHot, words }: Props & { words?: BarWords }) {
  const parts = ordered(payment.parts), values = parts.map((part) => part.contribution);
  const least = Math.min(...values, 0), most = Math.max(...values, 0), tick = words ? roundStep(most - least) : 10;
  const low = Math.floor(least / tick), high = Math.max(1, Math.ceil(most / tick));
  const span = (high - low) * tick, at = (value: number) => `${((value - low * tick) / span) * 100}%`;
  const ticks = Array.from({ length: high - low + 1 }, (_, index) => (low + index) * tick);
  const digits = Math.max(0, -Math.floor(Math.log10(tick)));
  const change = words?.change ?? signed;
  return <div className="bars" data-long={words ? true : undefined}>
    <ul>
      {parts.map((part) => <li key={part.group} data-on={hot === part.group || undefined} onPointerEnter={() => onHot(part.group)} onPointerLeave={() => onHot(null)}>
        <span><b>{words ? words.name(part) : SHORT[part.group] ?? part.display_name}</b><small>{words ? words.value(part) : said(part, payment)}</small></span>
        <i>{ticks.map((line) => <s key={line} data-zero={line === 0 || undefined} style={{ left: at(line) }} />)}
          <u data-kind={direction(part)} style={{ left: at(Math.min(0, part.contribution)), width: `${(Math.abs(part.contribution) / span) * 100}%` }} /></i>
        <b className="pts" data-kind={direction(part)}>{change(part.contribution)}</b>
      </li>)}
      <li className="scale" aria-hidden="true"><span /><i>{ticks.map((line) => <em key={line} style={{ left: at(line) }}>{words && line !== 0 ? `${line > 0 ? "+" : "−"}${Math.abs(line).toFixed(digits)}` : signed(line)}</em>)}</i><b /></li>
    </ul>
    <p className="sum"><span>{words?.start ?? `${payment.base} to start, plus every part`}</span><b>{words?.total ?? `${payment.score} points`}</b></p>
  </div>;
}
