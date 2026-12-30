import * as m from "motion/react-m";
import type { ReactNode } from "react";
import { LogoMark } from "./Brand";
import { DataLabel, type DataKind } from "./DataLabel";
import { ChartBar, CreditCard, Flask, House, MagnifyingGlass, SlidersHorizontal, type Icon } from "./icons";
import { Link, useRouter, type Route } from "./router";

const MENU: { to: Route; name: string; icon: Icon }[] = [
  { to: "entry", name: "Start", icon: House },
  { to: "practice", name: "Review", icon: MagnifyingGlass },
  { to: "debrief", name: "Debrief", icon: ChartBar },
  { to: "policy", name: "Policy Lab", icon: SlidersHorizontal },
  { to: "research", name: "Research", icon: Flask },
];

function Menu({ testMode }: { testMode: boolean }) {
  const { route } = useRouter();
  return <header className="rail">
    <Link to="entry" className="rail-logo" aria-label="ReviewBound, start" aria-current={undefined}><LogoMark size={28} /></Link>
    <nav aria-label="Main">
      {MENU.map(({ to, name, icon: Glyph }) => <Link key={to} to={to}>
        {route === to && <m.span className="rail-mark" aria-hidden="true" layoutId="rail-mark" />}
        <Glyph size={20} aria-hidden="true" /><span>{name}</span>
      </Link>)}
    </nav>
    {testMode && <Link to="test-mode" className="rail-extra"><CreditCard size={16} aria-hidden="true" /><span>Test Mode</span></Link>}
  </header>;
}

/**
 * The frame of every screen: the menu, the data label, then the page. `desk` is for the workspace. It
 * fills the window, and shows the data label itself, over the evidence.
 */
export function Shell({ kind, sourceName, testMode, desk = false, children }: {
  kind: DataKind; sourceName?: string; testMode: boolean; desk?: boolean; children: ReactNode;
}) {
  const { route } = useRouter();
  return <div className="page">
    <a className="skip-link" href="#content" onClick={(event) => {
      event.preventDefault(); document.getElementById("content")?.focus();
    }}>Skip to the content</a>
    <Menu testMode={testMode} />
    <div className="page-body" data-desk={desk || undefined}>
      {!desk && <DataLabel kind={kind} name={sourceName} />}
      <main id="content" tabIndex={-1}><div key={route} className="page-enter">{children}</div></main>
    </div>
  </div>;
}

/** A page's title row. Counts and forms go in as children. */
export function PageTop({ title, eyebrow, lead, children }: {
  title: string; eyebrow?: string; lead?: string; children?: ReactNode;
}) {
  return <header className="page-top">
    <div className="page-title">{eyebrow && <p className="eyebrow">{eyebrow}</p>}<h1 tabIndex={-1}>{title}</h1>{lead && <p>{lead}</p>}</div>
    {children}
  </header>;
}

/** A page with nothing to show yet: it says why, and what to do next. */
export function Notice({ title, text, children }: { title: string; text: string; children?: ReactNode }) {
  return <section className="notice"><LogoMark size={36} /><h1 tabIndex={-1}>{title}</h1><p>{text}</p>{children}</section>;
}
