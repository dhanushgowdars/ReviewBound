import * as api from "./api";
import type {
  CaseItem, CasePage, Debrief, DecisionAction, DecisionReceipt, Investigation, MissedCasePage, NextCase,
  RevealReceipt, WorkflowState,
} from "./types";

/** A saved reveal, the same for both sources: the receipt and the outcome value. */
export interface RevealResult { receipt: RevealReceipt; outcome: 0 | 1; }

export interface ReviewSource {
  kind: "historical" | "demo";
  runId: string;
  listCases(limit: number, offset: number, signal?: AbortSignal): Promise<CasePage>;
  getCase(caseId: string, signal?: AbortSignal): Promise<CaseItem>;
  getWorkflowState(caseId: string, signal?: AbortSignal): Promise<WorkflowState>;
  getInvestigation(caseId: string, signal?: AbortSignal): Promise<Investigation>;
  /** The next case without a decision after this one, across every page of the queue. */
  getNextCase(after: string | null, signal?: AbortSignal): Promise<NextCase>;
  getRevealedOutcome(caseId: string, signal?: AbortSignal): Promise<RevealResult>;
  decisionBody(input: { action: DecisionAction; reason: string }): string;
  saveDecision(caseId: string, serializedBody: string, key: string): Promise<DecisionReceipt>;
  revealBody(): string;
  revealOutcome(caseId: string, serializedBody: string, key: string): Promise<RevealResult>;
  listMissedCases(limit: number, offset: number, signal?: AbortSignal): Promise<MissedCasePage>;
  getDebrief(signal?: AbortSignal): Promise<Debrief>;
}

export function historicalSource(replayId: string): ReviewSource {
  return {
    kind: "historical",
    runId: replayId,
    listCases: (limit, offset, signal) => api.listCases(replayId, limit, offset, signal),
    getCase: (caseId, signal) => api.getCase(replayId, caseId, signal),
    getWorkflowState: (caseId, signal) => api.getWorkflowState(replayId, caseId, signal),
    getInvestigation: (caseId, signal) => api.getInvestigation(replayId, caseId, signal),
    getNextCase: (after, signal) => api.getNextCase(replayId, after, signal),
    getRevealedOutcome: async (caseId, signal) => {
      const { historical_outcome, ...receipt } = await api.getRevealedOutcome(replayId, caseId, signal);
      return { receipt, outcome: historical_outcome };
    },
    decisionBody: (input) => JSON.stringify({ replay_id: replayId, ...input }),
    saveDecision: (caseId, body, key) => api.saveDecision(caseId, body, key),
    revealBody: () => JSON.stringify({ replay_id: replayId }),
    revealOutcome: async (caseId, body, key) => {
      const { historical_outcome, ...receipt } = await api.revealOutcome(caseId, body, key);
      return { receipt, outcome: historical_outcome };
    },
    listMissedCases: (limit, offset, signal) => api.listMissedCases(replayId, limit, offset, signal),
    getDebrief: (signal) => api.getDebrief(replayId, signal),
  };
}

function demoReveal(saved: { synthetic_outcome: 0 | 1 } & RevealReceipt): RevealResult {
  const { replay_id, recommendation_id, reveal_id, decision_id, revealed_at, audit_event_id, audit_recorded_at } = saved;
  return {
    receipt: { replay_id, recommendation_id, reveal_id, decision_id, revealed_at, audit_event_id, audit_recorded_at },
    outcome: saved.synthetic_outcome,
  };
}

export function demoSource(runId: string): ReviewSource {
  return {
    kind: "demo",
    runId,
    listCases: (limit, offset, signal) => api.listDemoCases(runId, limit, offset, signal),
    getCase: (caseId, signal) => api.getDemoCase(runId, caseId, signal),
    getWorkflowState: (caseId, signal) => api.getDemoWorkflowState(runId, caseId, signal),
    getInvestigation: (caseId, signal) => api.getDemoInvestigation(runId, caseId, signal),
    getNextCase: (after, signal) => api.getDemoNextCase(runId, after, signal),
    getRevealedOutcome: async (caseId, signal) => demoReveal(await api.getDemoRevealedOutcome(runId, caseId, signal)),
    decisionBody: (input) => JSON.stringify(input),
    saveDecision: (caseId, body, key) => api.saveDemoDecision(runId, caseId, body, key),
    revealBody: () => "{}",
    revealOutcome: async (caseId, body, key) => demoReveal(await api.revealDemoOutcome(runId, caseId, body, key)),
    listMissedCases: async (limit, offset, signal) => {
      const page = await api.listDemoMissedCases(runId, limit, offset, signal);
      return {
        ...page,
        items: page.items.map(({ synthetic_outcome, outcome_basis: _basis, ...item }) => (
          { ...item, historical_outcome: synthetic_outcome }
        )),
      };
    },
    getDebrief: (signal) => api.getDemoDebrief(runId, signal),
  };
}
