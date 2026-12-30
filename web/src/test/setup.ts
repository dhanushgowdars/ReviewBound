import { MotionGlobalConfig } from "motion/react";
import { afterEach } from "vitest";

// jsdom does not paint, so motion ends at once. Every test starts at the first address.
MotionGlobalConfig.skipAnimations = true;
afterEach(() => { window.history.replaceState(null, "", "/"); });
