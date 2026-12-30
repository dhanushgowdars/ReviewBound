import { CreditCard, Flask, Pulse, type Icon } from "./icons";

export type DataKind = "synthetic" | "historical" | "mixed" | "research" | "test-mode";

const LABELS: Record<DataKind, { name: string; note: string; icon: Icon }> = {
  synthetic: { name: "Synthetic demo", note: "Every payment and outcome is invented", icon: Flask },
  historical: { name: "Historical replay", note: "Ranked by A0, a research baseline that did not meet the acceptance limits", icon: Pulse },
  mixed: { name: "Historical research and your assumptions", note: "Kept in separate sections", icon: Pulse },
  research: { name: "Historical research", note: "A public, anonymised dataset. Not the demo", icon: Pulse },
  "test-mode": { name: "Razorpay Test Mode", note: "No real money", icon: CreditCard },
};

/** Every view names its source. `name` carries the words the API sends for the synthetic demo, and they need no second line. */
export function DataLabel({ kind, name, inside = false }: { kind: DataKind; name?: string; inside?: boolean }) {
  const label = LABELS[kind], Glyph = label.icon;
  // Inside the main content it is a note: a page landmark cannot sit in another one.
  const Frame = inside ? "div" : "aside";
  return <Frame className="data-label" data-kind={kind} role={inside ? "note" : undefined} aria-label="Data on this page">
    <Glyph size={16} weight="duotone" aria-hidden="true" />
    <strong className="context-badge">{name ?? label.name}</strong>
    {!name && <span>{label.note}</span>}
  </Frame>;
}
