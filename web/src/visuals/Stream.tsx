// The 200 invented payments of the demo day: left in the order they arrived, right in the order of
// their points. The capacity decides how many get through.
import { useEffect, useRef, useState, type CSSProperties } from "react";
import { STREAM } from "./examples";
import { clock, rupees } from "./format";
import { easeInOut, fadingInk, fit, ink, onResize, still } from "./ink";

const TOTAL = STREAM.length, LAST = TOTAL - 1;
/** The practice session always uses this one. The others are a preview. */
export const PRACTICE_PLACES = 2;
const CAPACITIES: [label: string, places: number][] = [["0.5%", 1], ["1%", PRACTICE_PLACES], ["2%", 4], ["5%", 10]];
const LIST = 320, FEWEST_ROWS = 6.4;

const bezier = (a: number, b: number, c: number, d: number, t: number) => (
  (1 - t) ** 3 * a + 3 * (1 - t) ** 2 * t * b + 3 * (1 - t) * t * t * c + t ** 3 * d);
const rowHeight = (places: number) => LIST / Math.max(places, FEWEST_ROWS);

interface Frame { end: number; listTop: number; height: number; top: number; }

export function Stream({ onPick }: { onPick: (places: number) => void }) {
  const canvas = useRef<HTMLCanvasElement>(null), list = useRef<HTMLOListElement>(null);
  const [places, setPlaces] = useState(PRACTICE_PLACES);
  const [tip, setTip] = useState<{ rank: number; x: number; y: number } | null>(null);
  const live = useRef({ places: PRACTICE_PLACES, before: PRACTICE_PLACES, started: 0, first: true, hover: -1, frame: 0 });
  const redraw = useRef(() => {});

  useEffect(() => {
    const element = canvas.current!, state = live.current;
    state.started = performance.now(); state.first = true;

    const measure = (width: number, height: number): Frame => {
      const narrow = width < 720;
      return { height, top: narrow ? 92 : 62, listTop: list.current!.offsetTop,
        end: width - list.current!.offsetWidth - (narrow ? 16 : Math.max(24, (width - 1280) / 2)) - 14 };
    };
    const arrivalY = (rank: number, frame: Frame) => frame.top + (STREAM[rank][0] / LAST) * (frame.height - frame.top - 14);
    const rankY = (rank: number, selected: number, frame: Frame) => {
      const row = rowHeight(selected);
      if (rank < selected) return frame.listTop + row * (rank + 0.5);
      const start = frame.listTop + row * selected + (frame.top > 80 ? 148 : 116);
      return start + ((rank - selected) / (TOTAL - selected)) * (frame.height - start + 30);
    };

    const draw = (now: number) => {
      state.frame = 0;
      const sheet = fit(element);
      if (!sheet) return;
      const { context: c, width, height } = sheet, frame = measure(width, height), quiet = still(), age = now - state.started;
      const intro = state.first && !quiet ? easeInOut(Math.min(1, age / 2100)) : 1;
      const move = quiet || state.first ? 1 : easeInOut(Math.min(1, age / 700));
      const far = Math.min(width, frame.end + 330), selectedInk = ink(c, 0, frame.end), otherInk = fadingInk(c, frame.end, far);
      const bend = [frame.end * 0.42, frame.end * 0.6] as const;
      const heights = (rank: number) => {
        const from = rankY(rank, state.before, frame);
        return [arrivalY(rank, frame), from + (rankY(rank, state.places, frame) - from) * move] as const;
      };
      c.lineCap = "butt";
      c.save();
      if (intro < 1) { c.beginPath(); c.rect(0, 0, frame.end * intro + (intro > 0.98 ? width : 2), height); c.clip(); }
      for (let rank = LAST; rank >= 0; rank--) {
        const [y0, y1] = heights(rank), hovered = state.hover === rank;
        const inside = rank < state.places ? (rank < state.before ? 1 : move) : rank < state.before ? 1 - move : 0;
        c.beginPath(); c.moveTo(0, y0); c.bezierCurveTo(bend[0], y0, bend[1], y1, frame.end, y1);
        if (!inside && !hovered) c.lineTo(far, y1);
        c.strokeStyle = hovered ? "#fff" : inside ? selectedInk : otherInk;
        c.lineWidth = 0.8 + inside * 1.6 + (hovered ? 0.8 : 0);
        c.globalAlpha = hovered ? 1 : inside ? 0.3 + inside * 0.7 : 0.5 - (rank / TOTAL) * 0.22;
        c.stroke();
      }
      c.restore();
      // A light runs along each payment that made the list, once for each choice.
      const run = (age - (state.first ? 1700 : 350)) / 1500;
      if (!quiet && run > 0 && run < 1.35) {
        c.strokeStyle = "#fff";
        for (let rank = 0; rank < state.places; rank++) {
          const [y0, y1] = heights(rank), head = run - rank * 0.035;
          for (let piece = 0; piece < 40; piece++) {
            const to = head - piece * 0.006, from = to - 0.0066;
            if (from < 0 || to > 1) continue;
            c.globalAlpha = (1 - piece / 40) ** 2; c.lineWidth = 4 - piece * 0.06;
            c.beginPath();
            c.moveTo(bezier(0, bend[0], bend[1], frame.end, from), bezier(y0, y0, y1, y1, from));
            c.lineTo(bezier(0, bend[0], bend[1], frame.end, to), bezier(y0, y0, y1, y1, to));
            c.stroke();
          }
        }
      }
      c.globalAlpha = intro; c.fillStyle = "#ffbf73";
      for (let rank = 0; rank < state.places; rank++) { c.beginPath(); c.arc(frame.end, heights(rank)[1], 3.4, 0, 7); c.fill(); }
      const used = (selected: number) => rowHeight(selected) * selected;
      const cut = frame.listTop + used(state.before) * (1 - move) + used(state.places) * move + 14;
      c.fillStyle = "#fff";
      c.fillRect(frame.end, cut, width, 1.5);
      c.fillRect(frame.end - 0.75, frame.listTop - 6, 1.5, cut - frame.listTop + 7.5);
      c.fillRect(frame.end - 0.75, frame.listTop - 6, 12, 1.5);
      c.globalAlpha = 1;
      element.parentElement!.style.setProperty("--cut", `${cut}px`);
      if (!quiet && age < (state.first ? 3900 : 2600)) state.frame = requestAnimationFrame(draw);
    };
    redraw.current = () => { if (!state.frame) state.frame = requestAnimationFrame(draw); };
    redraw.current();
    const stopWatching = onResize(element, () => redraw.current());

    const point = (event: PointerEvent) => {
      const box = element.getBoundingClientRect(), frame = measure(box.width, box.height);
      const x = event.clientX - box.left, y = event.clientY - box.top;
      let best = -1, gap = 14;
      if (x < frame.end) {
        // Every line has the same x for the same position, so one search serves all of them.
        let from = 0, to = 1;
        for (let turn = 0; turn < 14; turn++) {
          const middle = (from + to) / 2;
          if (bezier(0, frame.end * 0.42, frame.end * 0.6, frame.end, middle) < x) from = middle; else to = middle;
        }
        for (let rank = 0; rank < TOTAL; rank++) {
          const y0 = arrivalY(rank, frame), y1 = rankY(rank, state.places, frame), away = Math.abs(bezier(y0, y0, y1, y1, from) - y);
          if (away < gap) { gap = away; best = rank; }
        }
      }
      if (best !== state.hover) { state.hover = best; redraw.current(); }
      setTip(best < 0 ? null : { rank: best, x: Math.min(x, box.width - 230), y });
    };
    const leave = () => { state.hover = -1; setTip(null); redraw.current(); };
    element.addEventListener("pointermove", point);
    element.addEventListener("pointerleave", leave);
    return () => {
      cancelAnimationFrame(state.frame); state.frame = 0; stopWatching();
      element.removeEventListener("pointermove", point);
      element.removeEventListener("pointerleave", leave);
    };
  }, []);

  const pick = (chosen: number) => {
    const state = live.current;
    state.before = state.places; state.places = chosen; state.started = performance.now(); state.first = false;
    setPlaces(chosen); onPick(chosen); redraw.current();
  };

  const hovered = tip && STREAM[tip.rank];
  return <div className="weave">
    <canvas ref={canvas} aria-hidden="true" />
    <p className="stage-l at-in"><b>Intake</b><span>{TOTAL} payments, in order of arrival</span></p>
    <p className="stage-l at-rank"><b>Ranking</b><span>Ordered by points, highest first</span></p>
    <fieldset className="budget"><legend>Review capacity</legend>
      {CAPACITIES.map(([label, value]) => <label key={value} data-on={places === value || undefined}>
        <input type="radio" name="preview-capacity" checked={places === value} onChange={() => pick(value)} />{label}</label>)}
    </fieldset>
    <p className="stage-l at-sel"><b>Selected cases</b><span>{places} {places === 1 ? "place" : "places"}</span></p>
    <ol ref={list} className="through" aria-label={`Example: ${places} of ${TOTAL} payments are selected for review`} style={{ "--n": Math.max(places, FEWEST_ROWS) } as CSSProperties}>
      {STREAM.slice(0, places).map((row, index) => <li key={index} style={{ "--i": index } as CSSProperties}>
        <i>{index + 1}</i><b>{rupees(row[2])}</b><span>{row[3]}</span><em>{row[4]}</em></li>)}
    </ol>
    <p className="rest" aria-live="polite"><b>{places} selected for review, {TOTAL - places} not selected.</b>
      <span>Selected is not reviewed. A person still has to decide {places === 1 ? "it" : "each one"}.</span>
      <strong>{places === PRACTICE_PLACES ? "Your practice session uses this 1%." : "Preview only. Practice stays at 1%."}</strong></p>
    <p className="axis-l">Example: the demo’s invented payments. Height shows order only, not a score</p>
    {tip && hovered && <div className="tip" style={{ transform: `translate(${tip.x + 16}px, ${tip.y + 14}px)` }}>
      <b>{rupees(hovered[2])}</b> {hovered[3]}
      <small>Arrived {clock(hovered[1])}. Rank {tip.rank + 1}, {hovered[4]} points. {tip.rank < places ? "Selected" : "Not selected"}</small></div>}
  </div>;
}
