// The three measures of a review list, in plain words and one number format, for the Policy Lab and Research.
import type { Measure, ResearchInterval } from "./types";

export const percent = (value: number, digits = 1) => `${(value * 100).toFixed(digits)}%`;
export const MEASURES: Measure[] = ["recall", "precision", "false_positives_per_1000"];
export const MEASURE: Record<Measure, { name: string; plain: string; show: (value: number) => string; tick: (value: number) => string }> = {
  recall: { name: "Recall", plain: "Of all fraud, the share that was reviewed", show: percent, tick: (value) => percent(value, 0) },
  precision: { name: "Precision", plain: "Of the reviewed payments, the share that was fraud", show: percent, tick: (value) => percent(value, 0) },
  false_positives_per_1000: { name: "False positives per 1,000", plain: "Reviewed payments that were not fraud, for each 1,000 payments", show: (value) => value.toFixed(2), tick: String },
};
export const range = (measure: Measure, interval: ResearchInterval) => `${MEASURE[measure].show(interval.lower)} to ${MEASURE[measure].show(interval.upper)}`;

/** An axis from zero to a round number above `top`, in at most six steps. */
export function axis(top: number): { max: number; step: number } {
  const size = 10 ** Math.floor(Math.log10(top || 1)), step = [0.1, 0.2, 0.5, 1, 2].map((part) => part * size).find((part) => top / part <= 6) ?? 2 * size;
  return { step, max: Math.ceil(top / step - 1e-9) * step };
}
