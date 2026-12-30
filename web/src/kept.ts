import { useEffect, useState } from "react";

/** A yes-or-no choice kept in this browser. Without storage it lasts as long as the page. */
export function useKept(name: string, start: boolean) {
  const key = `reviewbound.${name}`;
  const [value, setValue] = useState(() => {
    try { return (localStorage.getItem(key) ?? String(start)) === "true"; } catch { return start; }
  });
  const change = (next: boolean) => {
    setValue(next);
    try { localStorage.setItem(key, String(next)); } catch { /* Not kept. */ }
  };
  return [value, change] as const;
}

/** True while the window matches. False where the browser cannot tell. */
export function useMedia(query: string) {
  const read = () => typeof window.matchMedia === "function" && window.matchMedia(query).matches;
  const [matches, setMatches] = useState(read);
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const media = window.matchMedia(query), follow = () => setMatches(media.matches);
    follow();
    media.addEventListener("change", follow);
    return () => media.removeEventListener("change", follow);
  }, [query]);
  return matches;
}

/** The workspace is one column at this size: nothing collapses, and the page itself scrolls. */
export const ONE_COLUMN = "(max-width: 1080px)";
