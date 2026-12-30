import { useCallback, useEffect, useRef, useState } from "react";

export interface Answer<T> {
  data: T | null;
  error: unknown;
  loading: boolean;
  retry: () => void;
}

/** A "Try again" button goes away when it is pressed. The focus then moves to the heading of its section. */
export function focusHeading() {
  const from = document.activeElement;
  if (!(from instanceof HTMLButtonElement) || !from.closest("main")) return;
  const heading = from.closest("section:not(.whole, .notice)")?.querySelector<HTMLElement>("h2, h3") ?? document.querySelector<HTMLElement>("main h1");
  if (!heading) return;
  if (!heading.hasAttribute("tabindex")) heading.tabIndex = -1;
  heading.focus({ preventScroll: true });
}

/**
 * Reads one answer of the API for a view. `about` names what it belongs to and `part` a page of it. A new
 * part keeps the old one in view while it loads. Another `about` shows nothing of the old one, and a late
 * answer for either is dropped.
 */
export function useAnswer<T>(about: string | null, part: string | number, read: (signal: AbortSignal) => Promise<T>): Answer<T> {
  const [turn, setTurn] = useState(0), latest = useRef(read);
  const [held, setHeld] = useState<{ about: string | null; key: string; data: T | null; error: unknown }>({ about: null, key: "", data: null, error: null });
  latest.current = read;
  const key = `${about} ${part} ${turn}`;
  useEffect(() => {
    if (about === null) return;
    const control = new AbortController();
    // A call that throws at once is a failed answer too.
    Promise.resolve().then(() => latest.current(control.signal)).then(
      (data) => { if (!control.signal.aborted) setHeld({ about, key, data, error: null }); },
      (error: unknown) => {
        if (!control.signal.aborted) setHeld((old) => ({ about, key, data: old.about === about ? old.data : null, error: error ?? new Error("No answer") }));
      },
    );
    return () => control.abort();
  }, [about, key]);
  const mine = about !== null && held.about === about, settled = held.key === key;
  return { data: mine ? held.data : null, error: mine && settled ? held.error : null, loading: about !== null && !settled, retry: useCallback(() => { focusHeading(); setTurn((value) => value + 1); }, []) };
}
