import { useEffect, useRef, useState, type ComponentProps } from "react";
import { ONE_COLUMN, useKept, useMedia } from "../kept";
import { DataLabel, type DataKind } from "../shell/DataLabel";
import CasePanel from "./CasePanel";
import { isTyping } from "./DecisionForm";
import Dock, { type DockProps } from "./Dock";
import ReplayQueue from "./ReplayQueue";

type Queue = Omit<ComponentProps<typeof ReplayQueue>, "small" | "onSmall" | "narrow">;

/** The investigation workspace: the queue, the evidence and the decision, side by side. */
export default function Workspace({ kind, sourceName, queue, evidence, dock }: {
  kind: DataKind; sourceName?: string; queue: Queue; evidence: ComponentProps<typeof CasePanel>; dock: DockProps;
}) {
  const [queueSmall, setQueueSmall] = useKept("queueSmall", false), [dockSmall, setDockSmall] = useKept("dockSmall", false);
  const [shortcuts, setShortcuts] = useKept("shortcuts", true), oneColumn = useMedia(ONE_COLUMN);
  const foldedQueue = queueSmall && !oneColumn, foldedDock = dockSmall && !oneColumn;
  const centre = useRef<HTMLDivElement>(null), [reached, setReached] = useState(true);
  // On one column the button to the decision floats. It waits until the case fills the upper half, so it never lies on the queue or on the section links.
  useEffect(() => {
    if (!oneColumn || !centre.current || typeof IntersectionObserver === "undefined") { setReached(true); return; }
    const watch = new IntersectionObserver((reports) => setReached(reports[reports.length - 1].isIntersecting), // A busy page gets several at once: the last is now.
      { rootMargin: "0px 0px -60% 0px" });
    watch.observe(centre.current);
    return () => watch.disconnect();
  }, [oneColumn]);
  const latest = useRef(queue);
  latest.current = queue;

  useEffect(() => {
    if (!shortcuts) return;
    const press = (event: KeyboardEvent) => {
      const step = event.key.toLowerCase() === "j" ? 1 : event.key.toLowerCase() === "k" ? -1 : 0;
      if (!step || isTyping(event)) return;
      const { page, selectedId, onSelect } = latest.current, items = page?.items ?? [];
      const at = items.findIndex((item) => item.recommendation_id === selectedId), to = items[at < 0 ? 0 : at + step];
      if (to && to.recommendation_id !== selectedId) onSelect(to.recommendation_id);
    };
    document.addEventListener("keydown", press);
    return () => document.removeEventListener("keydown", press);
  }, [shortcuts]);

  const toDecision = () => {
    setDockSmall(false);
    requestAnimationFrame(() => {
      document.getElementById("decide")?.scrollIntoView({ block: "start", behavior: "instant" });
      document.getElementById("dock-title")?.focus({ preventScroll: true });
    });
  };

  return <div className="desk" data-q={foldedQueue || undefined} data-d={foldedDock || undefined}>
    <a className="skip-link" href="#decide" onClick={(event) => { event.preventDefault(); toDecision(); }}>Skip to the decision</a>
    <ReplayQueue {...queue} narrow={oneColumn} small={foldedQueue} onSmall={setQueueSmall} />
    <div className="desk-centre" ref={centre}><DataLabel kind={kind} name={sourceName} inside /><CasePanel {...evidence} /></div>
    {dock.caseId && <a className="jump" data-away={!reached || undefined} href="#decide" onClick={(event) => { event.preventDefault(); toDecision(); }}>Go to the decision</a>}
    <Dock {...dock} small={foldedDock} onSmall={setDockSmall} shortcuts={shortcuts} onShortcuts={setShortcuts} />
  </div>;
}
