// The words of the debrief. The demo speaks of invented problems, the historical run of the dataset's labels.
import type { Budget } from "./types";
import { count } from "./visuals/format";

export type OutcomeKind = "found" | "unnecessary" | "missed";
export const KINDS: OutcomeKind[] = ["found", "unnecessary", "missed"];

export interface DebriefWords {
  kinds: Record<OutcomeKind, { name: string; plural: string; help: string }>;
  positive: string;
  negative: string;
  positives: (value: number) => string;
  rest: string;
  selectedNote: string;
}

const many = (value: number, one: string, more = `${one}s`) => `${count(value)} ${value === 1 ? one : more}`;

const demo: DebriefWords = {
  kinds: {
    found: { name: "Problem found", plural: "Problems found", help: "Reviewed, invented problem" },
    unnecessary: { name: "Unnecessary review", plural: "Unnecessary reviews", help: "Reviewed, no invented problem" },
    missed: { name: "Problem missed", plural: "Problems missed", help: "Not reviewed, invented problem" },
  },
  positive: "Problem", negative: "No problem",
  positives: (value) => many(value, "problem"),
  rest: "not reviewed, no invented problem",
  selectedNote: "Every outcome is invented",
};

const historical: DebriefWords = {
  kinds: {
    found: { name: "Fraud found", plural: "Frauds found", help: "Selected, recorded as fraud" },
    unnecessary: { name: "Unnecessary review", plural: "Unnecessary reviews", help: "Selected, recorded as not fraud" },
    missed: { name: "Fraud missed", plural: "Frauds missed", help: "Not selected, recorded as fraud" },
  },
  positive: "Fraud", negative: "Not fraud",
  positives: (value) => many(value, "labelled fraud"),
  rest: "not selected, recorded as not fraud",
  selectedNote: "Outcomes are the dataset’s own labels",
};

export const debriefWords = (kind: "demo" | "historical") => (kind === "demo" ? demo : historical);
export const reviews = (value: number) => many(value, "review");
export const BUDGET: Record<Budget, string> = { "0.005": "0.5%", "0.01": "1%", "0.02": "2%", "0.05": "5%" };

const change = (value: number, name: (value: number) => string) => {
  const size = Math.abs(value), text = name(size), space = text.indexOf(" ");
  return `${text.slice(0, space)} ${value > 0 ? "more" : "fewer"}${text.slice(space)}`;
};

/** What another capacity would have changed, against the review that was finished. */
export function against(words: DebriefWords, chosen: { reviewed: number; found: number; unnecessary: number }, own: { reviewed: number; found: number; unnecessary: number }) {
  const found = chosen.found - own.found, extra = chosen.unnecessary - own.unnecessary;
  const more = chosen.reviewed - own.reviewed;
  return `${more === 0 ? "The same number of reviews as yours" : `${change(more, reviews)} than yours`}: ${
    found === 0 ? `the same ${words.positives(own.found)} found` : `${change(found, words.positives)} found`}, ${
    extra === 0 ? "as many unnecessary reviews" : change(extra, (value) => many(value, "unnecessary review"))}.`;
}
