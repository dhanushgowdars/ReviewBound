import {
  createContext, useCallback, useContext, useEffect, useMemo, useRef, useState,
  type AnchorHTMLAttributes, type ReactNode,
} from "react";

export type Route = "entry" | "practice" | "debrief" | "policy" | "research" | "test-mode";

/** The addresses accepted in D-029. */
export const PATHS: Record<Route, string> = {
  entry: "/lab",
  practice: "/lab/practice",
  debrief: "/lab/debrief",
  policy: "/lab/policy",
  research: "/evidence",
  "test-mode": "/test-mode",
};

const TITLES: Record<Route, string> = {
  entry: "Start",
  practice: "Review",
  debrief: "Debrief",
  policy: "Policy Lab",
  research: "Research",
  "test-mode": "Test Mode",
};

/** The route of the present address, or null when no screen has that address. */
export function currentRoute(): Route | null {
  const path = window.location.pathname.replace(/\/+$/, "") || "/";
  return (Object.keys(PATHS) as Route[]).find((route) => PATHS[route] === path) ?? null;
}

type Navigate = (to: Route, options?: { replace?: boolean }) => void;
const RouterContext = createContext<{ route: Route; navigate: Navigate } | null>(null);

export function useRouter() {
  const value = useContext(RouterContext);
  if (!value) throw new Error("useRouter needs a Router above it.");
  return value;
}

/** Small on purpose: six fixed addresses, Back and Forward, and focus on the new heading. */
export function Router({ children }: { children: ReactNode }) {
  const [route, setRoute] = useState<Route>(() => currentRoute() ?? "entry");
  const shown = useRef(route);

  useEffect(() => {
    // The old address and unknown addresses lead to the start.
    if (!currentRoute()) window.history.replaceState(null, "", PATHS.entry + window.location.search);
    const follow = () => setRoute(currentRoute() ?? "entry");
    window.addEventListener("popstate", follow);
    return () => window.removeEventListener("popstate", follow);
  }, []);

  const navigate = useCallback<Navigate>((to, options) => {
    // At once, also from the start page, which scrolls smoothly to its own sections.
    const toTop = () => { for (const root of [document.documentElement, document.body]) root.scrollTo?.({ top: 0, behavior: "instant" }); };
    if (currentRoute() === to) {
      toTop();
      document.querySelector<HTMLElement>("main h1")?.focus({ preventScroll: true });
      return;
    }
    window.history[options?.replace ? "replaceState" : "pushState"](null, "", PATHS[to]);
    setRoute(to);
    toTop();
  }, []);

  useEffect(() => {
    document.title = `${TITLES[route]} | ReviewBound`;
    if (shown.current === route) return;
    shown.current = route;
    // A screen may have placed the focus itself, such as an open case on a phone.
    const main = document.querySelector("main"), focused = document.activeElement;
    if (main && focused !== main && main.contains(focused)) {
      // On Back the browser puts the old scroll position in place first.
      const frame = requestAnimationFrame(() => focused?.scrollIntoView({ block: "nearest" }));
      return () => cancelAnimationFrame(frame);
    }
    main?.querySelector<HTMLElement>("h1")?.focus({ preventScroll: true });
  }, [route]);

  const value = useMemo(() => ({ route, navigate }), [route, navigate]);
  return <RouterContext value={value}>{children}</RouterContext>;
}

/** A real link: it can be opened in a new tab, and it says which screen is open. */
export function Link({ to, onClick, ...rest }: { to: Route } & AnchorHTMLAttributes<HTMLAnchorElement>) {
  const { route, navigate } = useRouter();
  return <a href={PATHS[to]} aria-current={route === to ? "page" : undefined} {...rest}
    onClick={(event) => {
      onClick?.(event);
      if (event.defaultPrevented || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey || event.button !== 0) return;
      event.preventDefault();
      navigate(to);
    }} />;
}
