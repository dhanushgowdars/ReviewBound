import { useEffect, useRef, useState, type ComponentType } from "react";
import { focusHeading } from "../answer";
import { Notice } from "./Shell";

/**
 * A page whose script loads when it is first opened. While it loads, its name is the heading, so the focus
 * has a place to be. If the script does not arrive, the page says so and can be tried again.
 */
export function later<P extends object>(name: string, load: () => Promise<{ default: ComponentType<P> }>) {
  let ready: ComponentType<P> | null = null;
  const fetchPage = () => load().then((module) => { ready = module.default; return ready; });
  function Page(props: P) {
    const [Shown, setShown] = useState<ComponentType<P> | null>(() => ready), [failed, setFailed] = useState(false), [turn, setTurn] = useState(0);
    const held = useRef(false);
    useEffect(() => {
      if (Shown) return;
      let open = true;
      setFailed(false);
      fetchPage().then((page) => { if (open) { held.current = Boolean(document.activeElement?.matches("main h1")); setShown(() => page); } }, () => { if (open) setFailed(true); });
      return () => { open = false; };
    }, [turn, Shown]);
    // A heading that held the focus is gone now. Its successor takes it.
    useEffect(() => {
      if (Shown && held.current) document.querySelector<HTMLElement>("main h1")?.focus({ preventScroll: true });
    }, [Shown]);
    if (Shown) return <Shown {...props} />;
    if (failed) return <Notice title={name} text="This page did not load. Check the connection. Your review is safe on the server."><button type="button" className="primary" onClick={() => { focusHeading(); setTurn((value) => value + 1); }}>Try again</button>
      {/* After an update of the site the old script is gone, and only a fresh page finds the new one. */}
      {turn > 0 && <button type="button" onClick={() => window.location.reload()}>Reload the page</button>}</Notice>;
    return <Notice title={name} text="Opening the page" />;
  }
  /** Loads the script early, while nothing else is happening. A failure here is tried again on opening. */
  Page.early = () => { if (!ready) void fetchPage().catch(() => {}); };
  return Page;
}
