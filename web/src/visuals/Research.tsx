// Exact research charts. Every position is a value from the API answer over the stated scale.
import type { ReactNode } from "react";
import { CheckCircle, XCircle } from "../shell/icons";
import type { ResearchInterval, ResearchMethod } from "../types";
import { count } from "./format";

export const STATUS: Record<string, string> = {
  evaluated_not_adopted: "Evaluated, not adopted",
  historical_research_baseline: "Historical research baseline",
  comparison_rule: "Fixed comparison, no training",
};

/** The definition of core/rules.py, amount-relative-v1, in the accepted words. */
export const AMOUNT_RULE = "The amount rule ranks a payment higher the larger it is compared with the earlier average for the same card group. Without earlier payments it uses the amount alone. It is a fixed comparison, not a trained model.";

/** How many of the same number of reviews found labelled fraud. The full width is every review. */
export function Found({ methods, reviews }: { methods: ResearchMethod[]; reviews: number }) {
  return <ul className="found">{methods.map((method) => <li key={method.method} data-m={method.method}>
    <p><b>{method.name}</b><small>{STATUS[method.status] ?? method.status}</small></p>
    <i><u style={{ width: `${(method.found / reviews) * 100}%` }} /></i>
    <em>{count(method.found)}<small> of {count(reviews)}</small></em>
  </li>)}</ul>;
}

/** One acceptance limit and each method's 95% interval on the same scale. The tinted side passes. */
export function Limit({ rows, limit, passes, max, step, show, tick }: {
  rows: { method: string; name: string; interval: ResearchInterval }[]; limit: number; passes: "above" | "below"; max: number; step: number;
  show: (value: number) => string; tick: (value: number) => string;
}) {
  const at = (value: number) => `${Math.min(100, (value / max) * 100)}%`, above = passes === "above";
  const lanes = rows.map((row) => { const end = above ? row.interval.lower : row.interval.upper; return { ...row, end, met: above ? end >= limit : end <= limit }; });
  const ticks = Array.from({ length: Math.round(max / step) + 1 }, (_, index) => Number((index * step).toFixed(4)));
  return <div className="limit" role="img" aria-label={`Limit ${tick(limit)}. ${lanes.map(({ name, interval, met }) => `${name}: ${show(interval.point)}, 95% interval ${show(interval.lower)} to ${show(interval.upper)}. ${met ? "Met" : "Not met"}.`).join(" ")}`}>
    <div className="lane cap" aria-hidden="true"><span /><div><b style={{ left: at(limit) }}>Limit {tick(limit)}</b></div><span>{above ? "Lower end" : "Upper end"}</span></div>
    {lanes.map(({ method, name, interval, end, met }) => <div key={method} className="lane" data-m={method} aria-hidden="true"><span>{name}</span><div>
      <i className="ok" style={above ? { left: at(limit), right: 0 } : { left: 0, width: at(limit) }} /><i className="base" />
      <i className="iv" style={{ left: at(interval.lower), width: `${((interval.upper - interval.lower) / max) * 100}%` }} />
      <i className="pt" style={{ left: at(interval.point) }} /><i className="at" style={{ left: at(limit) }} />
    </div><span data-ok={met}>{show(end)}</span></div>)}
    <div className="lane foot" aria-hidden="true"><span /><div>{ticks.map((value) => <em key={value} style={{ left: at(value) }}>{tick(value)}</em>)}</div><span /></div>
  </div>;
}

export const Verdict = ({ ok, children }: { ok: boolean; children: ReactNode }) => <p className="verdict" data-ok={ok}>
  {ok ? <CheckCircle size={19} weight="duotone" aria-hidden="true" /> : <XCircle size={19} weight="duotone" aria-hidden="true" />}<span>{children}</span></p>;
