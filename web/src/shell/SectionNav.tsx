import * as m from "motion/react-m";
import { useCallback, useEffect, useRef, useState, type ReactNode, type RefObject } from "react";
import { prefersStill } from "./motion";

export interface Section { id: string; label: string }

/**
 * Links to the parts of a long sheet. It stays in view and marks the part being read. On a narrow
 * screen it scrolls sideways, and its edge fades while more links follow. `root` is a box that scrolls by
 * itself; without one, or while the box is as tall as its content, the page is followed. `reset` starts
 * again at the first part, and `lead` says what is open once its own heading has left the view.
 */
export function SectionNav({ sections, name, root, reset, lead }: {
  sections: Section[]; name: string; root?: RefObject<HTMLElement | null>; reset?: string; lead?: ReactNode;
}) {
  const [active, setActive] = useState(sections[0].id);
  const [more, setMore] = useState({ before: false, after: false });
  const nav = useRef<HTMLElement>(null), heldUntil = useRef(0);
  const ids = sections.map((section) => section.id).join(" ");

  const measureEdges = useCallback(() => {
    const element = nav.current;
    if (!element) return;
    const before = element.scrollLeft > 4;
    const after = element.scrollLeft + element.clientWidth < element.scrollWidth - 4;
    setMore((old) => (old.before === before && old.after === after ? old : { before, after }));
  }, []);

  /** The box, when it is the one that scrolls. */
  const scroller = useCallback(() => {
    const box = root?.current;
    return box && getComputedStyle(box).overflowY !== "visible" ? box : null;
  }, [root]);

  useEffect(() => { heldUntil.current = 0; setActive(ids.split(" ")[0]); }, [reset, ids]);

  useEffect(() => {
    const list = ids.split(" "), own = root?.current;
    const follow = () => {
      if (performance.now() < heldUntil.current) return;
      const edge = (nav.current?.getBoundingClientRect().bottom ?? 0) + 48;
      const passed = list.filter((id) => (document.getElementById(id)?.getBoundingClientRect().top ?? Infinity) <= edge);
      const page = document.documentElement, box = scroller();
      const atEnd = box ? box.scrollTop > 0 && box.scrollTop + box.clientHeight >= box.scrollHeight - 4
        : window.scrollY > 0 && window.scrollY + window.innerHeight >= page.scrollHeight - 4;
      setActive((atEnd ? list.at(-1) : passed.at(-1)) ?? list[0]);
    };
    follow(); measureEdges();
    window.addEventListener("scroll", follow, { passive: true });
    own?.addEventListener("scroll", follow, { passive: true });
    // The parts grow when their data arrives, so look again whenever the page changes size.
    const watcher = typeof ResizeObserver === "function" ? new ResizeObserver(() => { follow(); measureEdges(); }) : null;
    watcher?.observe(document.body);
    return () => { window.removeEventListener("scroll", follow); own?.removeEventListener("scroll", follow); watcher?.disconnect(); };
  }, [ids, measureEdges, root, scroller]);

  useEffect(() => {
    const element = nav.current, link = element?.querySelector<HTMLElement>("[aria-current]");
    if (!element || !link || element.scrollWidth <= element.clientWidth) return;
    element.scrollTo({ left: link.offsetLeft - 40, behavior: prefersStill() ? "auto" : "smooth" });
  }, [active]);

  const open = (id: string) => {
    const target = document.getElementById(id);
    if (!target) return;
    setActive(id);
    heldUntil.current = performance.now() + (prefersStill() ? 80 : 700);
    const box = scroller(), bar = nav.current?.offsetHeight ?? 0, behavior = prefersStill() ? "auto" : "smooth";
    if (box) box.scrollTo({ top: box.scrollTop + target.getBoundingClientRect().top - box.getBoundingClientRect().top - bar + 1, behavior });
    else window.scrollTo({ top: window.scrollY + target.getBoundingClientRect().top - bar - 8, behavior });
    // Focus follows the link, so the next Tab continues inside the part that was opened.
    target.setAttribute("tabindex", "-1");
    target.focus({ preventScroll: true });
  };

  return <nav ref={nav} className="section-nav" aria-label={name} onScroll={measureEdges}
    data-before={more.before || undefined} data-after={more.after || undefined} data-first={active === sections[0].id || undefined}>
    {lead && <span className="section-lead">{lead}</span>}
    {sections.map((section) => <a key={section.id} href={`#${section.id}`}
      aria-current={active === section.id ? "location" : undefined}
      onClick={(event) => { event.preventDefault(); open(section.id); }}>
      {section.label}
      {active === section.id && <m.span className="section-mark" aria-hidden="true" layoutId={`mark ${name}`} />}
    </a>)}
  </nav>;
}
