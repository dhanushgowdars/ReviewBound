import { useId, useState, type FormEvent } from "react";
import { count } from "../visuals/format";

/** Which part of a long list is shown, and the way to the others. The server gives each page. */
export default function Pages({ total, limit, offset, busy, name, onPage }: {
  total: number; limit: number; offset: number; busy: boolean; name: string; onPage: (offset: number) => void;
}) {
  const id = useId(), [typed, setTyped] = useState("");
  const pages = Math.max(1, Math.ceil(total / limit)), page = Math.floor(offset / limit) + 1;
  if (pages === 1) return null;
  const go = (to: number) => { if (!busy) onPage((Math.min(pages, Math.max(1, to)) - 1) * limit); };
  const jump = (event: FormEvent) => { event.preventDefault(); const to = Number(typed); if (Number.isInteger(to) && to >= 1) { go(to); setTyped(""); } };
  // Not disabled at the ends: a disabled button would drop the keyboard focus that is on it.
  return <nav className="pages" aria-label={name}>
    <button type="button" aria-disabled={page === 1 || busy} onClick={() => { if (page > 1) go(page - 1); }}>Previous</button>
    <span aria-live="polite">{busy ? "Loading" : `${count(offset + 1)} to ${count(Math.min(offset + limit, total))} of ${count(total)}`}</span>
    <button type="button" aria-disabled={page === pages || busy} onClick={() => { if (page < pages) go(page + 1); }}>Next</button>
    {pages > 5 && <form onSubmit={jump}><label htmlFor={id}>Page {count(page)} of {count(pages)}. Go to</label>
      <input id={id} type="number" inputMode="numeric" min={1} max={pages} value={typed} onChange={(event) => setTyped(event.target.value)} /><button type="submit" disabled={!typed || busy}>Go</button></form>}
  </nav>;
}
