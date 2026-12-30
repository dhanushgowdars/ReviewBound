// The historical score as a run of steps. A0 starts below zero and adds parts of both signs, so its total
// cannot be a river of one width: each ribbon goes from the level before it to the level after it.
import { useEffect, useId, useState } from "react";
import type { Contribution } from "../types";
import { useWidth } from "./useWidth";

interface Props {
  base: number;
  total: number;
  parts: Contribution[];
  name: (part: Contribution) => string;
  value: (part: Contribution) => string;
  change: (value: number) => string;
  sentence: (part: Contribution) => string;
  hot: string | null;
  onHot: (group: string | null) => void;
}

const HEIGHT = 304, TOP = 66, FLOOR = 232, MOST = 7, ROOM = 86, REST = "the-rest";

export function ScoreSteps({ base, total, parts, name, value, change, sentence, hot, onHot }: Props) {
  const [box, width] = useWidth<HTMLDivElement>(), [seen, setSeen] = useState(false), id = useId();
  useEffect(() => {
    if (typeof IntersectionObserver === "undefined") { setSeen(true); return; }
    const observer = new IntersectionObserver(([entry]) => {
      if (entry.isIntersecting) { setSeen(true); observer.disconnect(); }
    }, { threshold: 0.35 });
    observer.observe(box.current!);
    return () => observer.disconnect();
  }, [box]);

  // The largest parts are drawn on their own. The others are added up in one step, so the total still holds.
  const bySize = [...parts].sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution));
  // How many depends on the room their names need.
  const left = 58, right = width - 92, shown = Math.max(3, Math.min(MOST, Math.floor((right - left) / ROOM) - 1));
  const main = bySize.slice(0, shown).sort((a, b) => b.contribution - a.contribution), rest = bySize.slice(shown);
  const restSum = rest.reduce((sum, part) => sum + part.contribution, 0);
  const steps = [...main.map((part) => ({ key: part.group, size: part.contribution, label: name(part), note: value(part), said: sentence(part) })),
    ...(rest.length ? [{ key: REST, size: restSum, label: `${rest.length} smaller`, note: "added up",
      said: `${rest.length} smaller parts together change the total by ${restSum.toFixed(3)}.` }] : [])];
  let level = base;
  const levels = steps.map((step) => { const from = level; level += step.size; return { ...step, from, to: level }; });
  const every = [base, total, ...levels.flatMap((step) => [step.from, step.to])];
  const high = Math.max(...every), low = Math.min(...every), span = high - low || 1;
  const y = (at: number) => TOP + ((high - at) / span) * (FLOOR - TOP);
  const column = (right - left) / Math.max(steps.length, 1), ribbon = Math.min(column * 0.5, 34);

  return <div className="flow steps" ref={box} data-hot={hot ?? undefined} data-seen={seen || undefined}>
    {width > 0 && <svg width={width} height={HEIGHT} role="group" aria-label={`The model’s total starts at ${base.toFixed(2)} and ends at ${total.toFixed(2)}.`}>
      <defs>
        <linearGradient id={`${id}up`} x1="0" x2="0" y1="1" y2="0"><stop offset="0" stopColor="#ff9d7a" /><stop offset="1" stopColor="#ee5f45" /></linearGradient>
        <linearGradient id={`${id}down`} x1="0" x2="0" y1="0" y2="1"><stop offset="0" stopColor="#58c9cf" /><stop offset="1" stopColor="#178b98" /></linearGradient>
        <clipPath id={`${id}wipe`}><rect className="wipe" x="0" y="-20" width={width} height={HEIGHT + 40} /></clipPath>
      </defs>
      {low < 0 && high > 0 && <><path d={`M${left} ${y(0)}H${right}`} className="dash" /><text x={right + 10} y={y(0) + 4} className="small">0</text></>}
      <g clipPath={`url(#${id}wipe)`}>
        <path className="level" d={`M${left} ${y(base)}H${left + column / 2 - ribbon / 2}`} />
        {levels.map((step, index) => {
          const x = left + column * (index + 0.5), above = Math.min(y(step.from), y(step.to)), size = Math.max(1.5, Math.abs(y(step.from) - y(step.to)));
          return <g key={step.key}>
            <path className="level" d={`M${x + ribbon / 2} ${y(step.to)}H${index === levels.length - 1 ? right : x + column - ribbon / 2}`} />
            <rect className="stream" data-on={hot === step.key || undefined} x={x - ribbon / 2} y={above} width={ribbon} height={size} rx={Math.min(4, size / 2)}
              fill={step.size === 0 ? "#7f8bab" : `url(#${id}${step.size > 0 ? "up" : "down"})`} />
          </g>;
        })}
      </g>
      <text x={left - 10} y={y(base) + 5} className="big" textAnchor="end">{base.toFixed(2).replace("-", "−")}</text>
      <text x={left - 10} y={y(base) + 21} className="small" textAnchor="end">start</text>
      <text x={right + 10} y={y(total) + 8} className="total">{total.toFixed(2).replace("-", "−")}</text>
      <text x={right + 11} y={y(total) + 26} className="small">total</text>
      {levels.map((step, index) => {
        const x = left + column * (index + 0.5), kind = step.size > 0 ? "up" : step.size < 0 ? "down" : "none";
        const low = kind === "down", at = low ? Math.max(y(step.from), y(step.to)) + 20 : Math.min(y(step.from), y(step.to)) - 44;
        return <g key={step.key} className="gauge" data-kind={kind} data-on={hot === step.key || undefined} tabIndex={0} role="img" aria-label={step.said}
          onPointerEnter={() => onHot(step.key)} onPointerLeave={() => onHot(null)} onFocus={() => onHot(step.key)} onBlur={() => onHot(null)}>
          <rect x={x - column / 2} y={0} width={column} height={HEIGHT} fill="transparent" />
          <text x={x} y={at} textAnchor="middle" className="pts">{change(step.size)}</text>
          <text x={x} y={at + 17} textAnchor="middle" className="name">{step.label}</text>
          <text x={x} y={at + 32} textAnchor="middle" className="small">{step.note.length > 14 ? `${step.note.slice(0, 13)}…` : step.note}</text>
        </g>;
      })}
    </svg>}
  </div>;
}
