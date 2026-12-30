import { useEffect, useRef } from "react";
import { easeInOut, easeOut, fit, ink, onResize, still } from "./ink";

export type SealState = "locked" | "ready" | "opening" | "open";
const TURN = Math.PI * 2;
const target = (state: SealState) => ({ open: state === "open" ? 1 : 0, lit: state === "locked" ? 0 : 1 });

/**
 * Interlaced security line-work over a sealed outcome, with its rosette at the left. When the outcome
 * is revealed the lines part to the edges and lie flat. It knows only the state, never the outcome.
 */
export function Seal({ state }: { state: SealState }) {
  const canvas = useRef<HTMLCanvasElement>(null), now = useRef({ ...target(state), turn: 0 });
  useEffect(() => {
    const element = canvas.current!, from = { ...now.current };
    const to = { ...target(state), turn: from.turn + (state === "ready" ? 0.5 : state === "opening" ? 0.3 : state === "open" ? 1 : 0) };
    const draw = () => {
      const sheet = fit(element);
      if (!sheet) return;
      const { context: c, width: w, height: h } = sheet, { open, lit, turn } = now.current;
      const middle = h / 2, size = Math.min(h * 0.42, 74), closed = 1 - open, centre = h * 0.56, reach = Math.max(centre, w - centre), lines = 18;
      c.strokeStyle = ink(c, 0, w); c.lineWidth = 0.8;
      for (let line = 0; line < lines; line++) {
        const phase = (line / lines) * TURN, side = line < lines / 2 ? -1 : 1;
        c.globalAlpha = (0.2 + lit * 0.4) * (1 - open * 0.35);
        c.beginPath();
        for (let x = -4; x <= w + 4; x += 3) {
          const u = (x - centre) / reach, spread = h * (0.12 + 0.3 * Math.min(1, Math.abs(u)) ** 1.2);
          c.lineTo(x, middle + (closed * spread + open * h * 0.05) * (Math.sin(x / 46 + phase + turn) * 0.62 + Math.sin(x / 23 - phase * 2 - turn) * 0.38)
            + side * open * (middle - h * 0.05));
        }
        c.stroke();
      }
      if (closed > 0.01) {
        c.save(); c.globalCompositeOperation = "destination-out"; c.globalAlpha = closed;
        c.beginPath(); c.arc(centre, middle, size * 1.04, 0, TURN); c.fill(); c.restore();
        c.strokeStyle = ink(c, centre - size, centre + size);
        for (let ring = 0; ring < 12; ring++) {
          const phase = (ring / 12) * TURN;
          c.globalAlpha = (0.34 + lit * 0.6) * closed * closed;
          c.beginPath();
          for (let point = 0; point <= 160; point++) {
            const t = (point / 160) * TURN, r = size * (0.74 + 0.2 * Math.sin(t * 9 + phase) + 0.06 * Math.sin(t * 18 - phase * 2)) * (1 + open * 0.5);
            c.lineTo(centre + r * Math.cos(t + turn * 0.6), middle + r * Math.sin(t + turn * 0.6));
          }
          c.stroke();
        }
      }
      c.globalAlpha = 1;
    };
    const settled = from.open === to.open && from.lit === to.lit && state !== "opening";
    const started = performance.now(), length = still() || settled ? 0 : state === "open" ? 800 : 600;
    let frame = 0;
    const step = (time: number) => {
      const part = length ? Math.max(0, Math.min(1, (time - started) / length)) : 1, eased = state === "open" ? easeInOut(part) : easeOut(part);
      for (const key of ["open", "lit", "turn"] as const) now.current[key] = from[key] + (to[key] - from[key]) * eased;
      draw();
      if (part < 1) frame = requestAnimationFrame(step);
    };
    frame = requestAnimationFrame(step);
    const stop = onResize(element, draw);
    return () => { cancelAnimationFrame(frame); stop(); };
  }, [state]);
  return <canvas ref={canvas} className="seal-lines" aria-hidden="true" />;
}
