import type { Contribution } from "../types";
import saved from "../data/entryExamples.json";

/** A payment drawn by the score flow and the card history. Points, never a probability. */
export interface DrawnPayment {
  amount: number | null; product: string; second: number; score: number; base: number;
  parts: Contribution[]; earlier: { second: number; amount: number | null }[];
}
/** One line of the stream: arrival position, second of the day, amount, product, points. */
export type StreamRow = [arrival: number, second: number, amount: number | null, product: string, points: number];

// Invented payments of the demo day, made by scripts/entry_examples.py. They hold no outcome.
export const STREAM = saved.payments as StreamRow[];
export const EXAMPLES: DrawnPayment[] = saved.cases;
