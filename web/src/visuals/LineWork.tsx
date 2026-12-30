import { useEffect, useRef } from "react";
import { fit, ink, onResize } from "./ink";

const TURN = Math.PI * 2;

/** Draws once, and again only when the box changes size. */
function Drawing({ className, draw }: { className: string; draw: (canvas: HTMLCanvasElement) => void }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  useEffect(() => {
    const element = canvas.current!, paint = () => draw(element);
    paint();
    return onResize(element, paint);
  }, [draw]);
  return <canvas ref={canvas} className={className} aria-hidden="true" />;
}

function drawGround(canvas: HTMLCanvasElement) {
  const sheet = fit(canvas);
  if (!sheet) return;
  const { context: c, width: w, height: h } = sheet;
  c.strokeStyle = ink(c, 0, w); c.lineWidth = 1; c.globalAlpha = 0.5;
  for (let line = 0; line < 44; line++) {
    const phase = (line / 44) * TURN;
    c.beginPath();
    for (let x = -5; x <= w + 5; x += 5) {
      const u = x / w;
      c.lineTo(x, h * 0.5 + h * (0.36 + 0.16 * Math.abs(u - 0.5)) * (Math.sin(u * 8.4 + phase) * 0.66 + Math.sin(u * 16.8 - phase * 2) * 0.34));
    }
    c.stroke();
  }
  c.globalAlpha = 1;
}

/** Interlaced security lines with a rosette where the lock sits: a sealed outcome. */
function drawSeal(canvas: HTMLCanvasElement) {
  const sheet = fit(canvas);
  if (!sheet) return;
  const { context: c, width: w, height: h } = sheet, middle = h / 2, size = Math.min(h * 0.42, 74), centre = w / 2;
  c.strokeStyle = ink(c, 0, w); c.lineWidth = 0.8; c.globalAlpha = 0.2;
  for (let line = 0; line < 18; line++) {
    const phase = (line / 18) * TURN;
    c.beginPath();
    for (let x = -4; x <= w + 4; x += 3) {
      const u = (x - centre) / centre, spread = h * (0.12 + 0.3 * Math.min(1, Math.abs(u)) ** 1.2);
      c.lineTo(x, middle + spread * (Math.sin(x / 46 + phase) * 0.62 + Math.sin(x / 23 - phase * 2) * 0.38));
    }
    c.stroke();
  }
  c.save(); c.globalCompositeOperation = "destination-out"; c.globalAlpha = 1;
  c.beginPath(); c.arc(centre, middle, size * 1.04, 0, TURN); c.fill(); c.restore();
  c.strokeStyle = ink(c, centre - size, centre + size); c.globalAlpha = 0.34;
  for (let ring = 0; ring < 12; ring++) {
    const phase = (ring / 12) * TURN;
    c.beginPath();
    for (let point = 0; point <= 160; point++) {
      const t = (point / 160) * TURN, r = size * (0.74 + 0.2 * Math.sin(t * 9 + phase) + 0.06 * Math.sin(t * 18 - phase * 2));
      c.lineTo(centre + r * Math.cos(t), middle + r * Math.sin(t));
    }
    c.stroke();
  }
  c.globalAlpha = 1;
}

export const Ground = () => <Drawing className="ground" draw={drawGround} />;
export const LockedSeal = () => <Drawing className="seal-lines" draw={drawSeal} />;
