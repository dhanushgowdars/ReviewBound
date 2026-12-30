import { prefersStill } from "../shell/motion";

/** The one gradient of the product, used only on line-work. */
const INK: [number, string][] = [[0, "#4f9bff"], [0.4, "#a9a4f2"], [0.62, "#f48fa6"], [0.82, "#ff7d5c"], [1, "#ffbf73"]];
const LAST = "255 191 115";

export function ink(context: CanvasRenderingContext2D, from: number, to: number) {
  const gradient = context.createLinearGradient(from, 0, to, 0);
  INK.forEach(([at, colour]) => gradient.addColorStop(at, colour));
  return gradient;
}

/** The same ink, running out beyond `end`: the payments that are not selected. */
export function fadingInk(context: CanvasRenderingContext2D, end: number, far: number) {
  const gradient = context.createLinearGradient(0, 0, far, 0);
  INK.forEach(([at, colour]) => gradient.addColorStop(at * 0.985 * end / far, colour));
  gradient.addColorStop(Math.min(0.999, end * 1.06 / far), `rgb(${LAST} / .5)`);
  gradient.addColorStop(1, `rgb(${LAST} / 0)`);
  return gradient;
}

export const still = prefersStill;
export const easeInOut = (t: number) => (t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2);
export const easeOut = (t: number) => 1 - (1 - t) ** 4;

/** Sizes a canvas for the screen and clears it. Null where the browser cannot draw. */
export function fit(canvas: HTMLCanvasElement) {
  const { width, height } = canvas.getBoundingClientRect(), density = Math.min(devicePixelRatio || 1, 2);
  const context = canvas.getContext("2d");
  if (!context || !width || !height) return null;
  const w = Math.round(width * density), h = Math.round(height * density);
  if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  context.setTransform(density, 0, 0, density, 0, 0);
  context.clearRect(0, 0, width, height);
  return { context, width, height };
}

/** Calls back when the element changes size. Returns the clean-up. */
export function onResize(element: Element, changed: () => void) {
  if (typeof ResizeObserver === "undefined") return () => {};
  const observer = new ResizeObserver(changed);
  observer.observe(element);
  return () => observer.disconnect();
}
