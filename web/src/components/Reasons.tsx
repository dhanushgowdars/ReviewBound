import { orderedParts, type CaseWords } from "../caseWords";
import { Eye, Minus } from "../shell/icons";
import type { CaseItem, Contribution, Investigation } from "../types";

export interface Hot { hot: string | null; onHot: (group: string | null) => void; }
/** The demo formula has seven parts, and all are listed. A0 has sixteen, so its smaller ones are added up. */
const LISTED = { demo: 7, historical: 5 } as const;

/** Why the payment ranked where it did: structured reasons from the saved explanation, before any raw fact. */
export default function Reasons({ item, investigation, words, hot, onHot }: {
  item: CaseItem; investigation: Investigation | null; words: CaseWords;
} & Hot) {
  const parts = orderedParts(item.explanation?.groups ?? []), checks = investigation?.brief.sentences.filter((sentence) => sentence.kind === "check") ?? [];
  const largest = Math.max(...parts.map((part) => Math.abs(part.contribution)), Number.MIN_VALUE), limit = LISTED[words.kind];
  const up = parts.filter((part) => part.contribution > 0), down = parts.filter((part) => part.contribution < 0), none = parts.filter((part) => part.contribution === 0);
  const sum = (some: Contribution[]) => some.reduce((total, part) => total + part.contribution, 0);

  const row = (part: Contribution) => {
    const Glyph = words.partIcon(part), kind = part.contribution > 0 ? "up" : "down";
    return <li key={part.group} data-kind={kind} data-on={hot === part.group || undefined} onPointerEnter={() => onHot(part.group)} onPointerLeave={() => onHot(null)}>
      <Glyph size={18} aria-hidden="true" /><span><b>{words.partName(part)}</b><small>{words.partDetail(part, item)}</small></span>
      <em>{words.change(part.contribution)}</em><i aria-hidden="true"><u style={{ width: `${(Math.abs(part.contribution) / largest) * 100}%` }} /></i>
    </li>;
  };
  const list = (all: Contribution[], empty: string) => {
    const largestFirst = [...all].sort((a, b) => Math.abs(b.contribution) - Math.abs(a.contribution)), shown = largestFirst.slice(0, limit), others = largestFirst.slice(limit);
    return <>{all.length ? <ul>{shown.map(row)}</ul> : <p className="noeff">{empty}</p>}
      {others.length > 0 && <p className="noeff">{others.length} smaller {others.length === 1 ? "part" : "parts"}, together {words.change(sum(others))}. The score analysis lists every one.</p>}</>;
  };
  // The brief says "this card" for both sources. The dataset has only masked groups, so this list says that.
  // The whole brief stays word for word below.
  const ask = checks.length > 0 && <div className="ask"><h3>Worth checking</h3><ul>{checks.map((sentence) => <li key={sentence.text}><Eye size={17} aria-hidden="true" />{words.kind === "historical" ? sentence.text.replace(/\bthis card\b/g, words.card) : sentence.text}</li>)}</ul></div>;

  if (parts.length === 0) return <div className="reasons single"><section>
    <p className="unavailable"><b>No saved explanation for this run</b>The payment keeps its rank and score. The parts behind the score were not saved, so none are shown.</p>{ask}</section></div>;
  return <div className="reasons">
    <section aria-labelledby="raised-title"><h3 id="raised-title">Raised the score<em data-kind="up">{words.change(sum(up))}</em></h3>{list(up, "Nothing raised it.")}</section>
    <section aria-labelledby="lowered-title"><h3 id="lowered-title">Lowered the score<em data-kind="down">{words.change(sum(down))}</em></h3>{list(down, "Nothing lowered it.")}
      {none.length > 0 && <p className="noeff"><Minus size={14} aria-hidden="true" />No effect: {none.map((part) => words.partName(part).toLowerCase()).join(", ")}</p>}
      {ask}</section>
  </div>;
}
