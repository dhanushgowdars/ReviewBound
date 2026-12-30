import { LazyMotion, MotionConfig, MotionGlobalConfig } from "motion/react";
import { useEffect, type ReactNode } from "react";

// Loaded after the page, so the first view does not wait for it.
const features = () => import("./motionFeatures").then((module) => module.default);
const query = "(prefers-reduced-motion: reduce)";

/** True when the person asked their system for less motion. */
export const prefersStill = () => typeof window.matchMedia === "function" && window.matchMedia(query).matches;

/** Motion for every screen. With reduced motion each change happens at once, and nothing is lost. */
export function Motion({ children }: { children: ReactNode }) {
  useEffect(() => {
    if (typeof window.matchMedia !== "function") return;
    const media = window.matchMedia(query);
    const follow = () => { MotionGlobalConfig.skipAnimations = media.matches; };
    follow();
    media.addEventListener("change", follow);
    return () => media.removeEventListener("change", follow);
  }, []);
  return <LazyMotion features={features} strict>
    <MotionConfig transition={{ duration: 0.26, ease: [0.23, 1, 0.32, 1] }}>{children}</MotionConfig>
  </LazyMotion>;
}
