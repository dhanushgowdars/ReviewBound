import type { DemoSession } from "../types";

export type DemoProblem = "full" | "too_many_starts" | "unavailable" | "offline" | "run_limit";

export interface DemoState {
  check: "checking" | "ready" | "unavailable" | "offline";
  session: DemoSession | null;
  start: "idle" | "starting" | "preparing";
  problem: DemoProblem | null;
}

export const problemText: Record<DemoProblem, string> = {
  full: "The demo is full right now. Please try again in a few minutes.",
  too_many_starts: "Too many demos were started just now. Please wait a minute, then try again.",
  unavailable: "The demo could not start just now. Please try again.",
  offline: "ReviewBound could not reach its server. Check your connection, then try again.",
  run_limit: "This browser has used all five of its demo runs for today.",
};

/** The one main action of the demo, and what to say beside it, in every state of the visitor's session. */
export function demoAction({ check, session, start, problem }: DemoState): {
  kind: "busy" | "retry" | "start" | "continue" | "debrief"; label: string; disabled: boolean; note: string | null; alert: string | null;
} {
  const plain = { kind: "start" as const, disabled: false, note: null, alert: null }, busy = { ...plain, kind: "busy" as const, disabled: true };
  if (check === "checking") return { ...busy, label: "Checking…", note: "Checking for a review you already started." };
  if (check !== "ready") {
    return { ...plain, kind: "retry", label: "Try again",
      alert: check === "offline" ? problemText.offline : "The demo is not available on this server right now." };
  }
  if (start === "starting") return { ...busy, label: "Starting…", note: "Starting your private review." };
  if (start === "preparing") {
    return { ...busy, label: "Preparing 200 payments", note: "Preparing 200 invented payments. This usually takes a few seconds." };
  }
  const run = session?.status === "active" && session.current_run?.state !== "preparing" ? session.current_run : null;
  const alert = problem && problemText[problem];
  if (run?.state === "completed") return { ...plain, kind: "debrief", label: "Open your debrief", note: `Run ${run.run_number} is finished.`, alert };
  if (run) {
    return { ...plain, kind: "continue", label: "Continue reviewing", alert,
      note: `Run ${run.run_number}: ${run.decisions_recorded} of ${run.released_cases} decisions saved.` };
  }
  return { ...plain, label: "Start reviewing", disabled: problem === "run_limit", alert,
    note: session?.status === "expired" ? "Your earlier demo has ended. Its record is kept but can no longer be opened. You can start a new one." : null };
}
