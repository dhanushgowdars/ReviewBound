import type {
  CaseItem, CasePage, CompletionReceipt, DecisionReceipt, MissedCasePage, NextCase,
  Replay, RevealedOutcome, WorkflowState, RunSummaryRecord,
  TestModeEvidenceDetail, TestModeEvidencePage, TestModeNoteReceipt,
  BudgetComparison, Economics, EconomicsRequest, PolicyLabRelease, PolicyLabScenarioRequest, PolicyLabScenarioResponse,
  Debrief, DemoMissedCasePage, DemoOutcome, DemoRun, DemoSession, Investigation, ResearchEvidence,
} from "./types";

const API_ROOT = "/api";

export class ApiError extends Error {
  /** `code` is the API's refusal code, when the answer had one. Screens decide by it, never by text. */
  constructor(
    public readonly status: number,
    public readonly code: string | null = null,
    public readonly retryAfterSeconds: number | null = null,
  ) {
    super(`Request failed (${status}).`);
    this.name = "ApiError";
  }
}

/** Thrown when no answer arrived at all: offline, or the API is not running. */
export class ConnectionError extends Error {
  constructor() {
    super("Request could not be completed.");
    this.name = "ConnectionError";
  }
}

export function listTestModeEvidence(
  limit = 25, offset = 0, signal?: AbortSignal,
): Promise<TestModeEvidencePage> {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  return request<TestModeEvidencePage>(`/test-mode/events?${query}`, { signal });
}

export function getTestModeEvidence(
  receiptId: string, signal?: AbortSignal,
): Promise<TestModeEvidenceDetail> {
  return request<TestModeEvidenceDetail>(
    `/test-mode/events/${encodeURIComponent(receiptId)}`, { signal },
  );
}

export function appendTestModeNote(
  receiptId: string, serializedBody: string, idempotencyKey: string,
  signal?: AbortSignal,
): Promise<TestModeNoteReceipt> {
  return request<TestModeNoteReceipt>(
    `/test-mode/events/${encodeURIComponent(receiptId)}/notes`,
    { method: "POST", body: serializedBody,
      headers: { "Idempotency-Key": idempotencyKey }, signal },
  );
}

export function getPolicyLabEvaluation(
  releaseId: string, signal?: AbortSignal,
): Promise<PolicyLabRelease> {
  return request<PolicyLabRelease>(`/evaluations/${encodeURIComponent(releaseId)}`, { signal });
}

export function getResearchEvidence(signal?: AbortSignal): Promise<ResearchEvidence> {
  return request<ResearchEvidence>("/evaluations/research-evidence", { signal });
}

export function getBudgetComparison(signal?: AbortSignal): Promise<BudgetComparison> {
  return request<BudgetComparison>("/policies/budget-comparison", { signal });
}

export function getReviewEconomics(body: EconomicsRequest, signal?: AbortSignal): Promise<Economics> {
  return request<Economics>("/policies/review-economics", { method: "POST", body: JSON.stringify(body), signal });
}

export function simulatePolicy(
  body: PolicyLabScenarioRequest, signal?: AbortSignal,
): Promise<PolicyLabScenarioResponse> {
  return request<PolicyLabScenarioResponse>("/policies/simulate", {
    method: "POST", body: JSON.stringify(body), signal,
  });
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_ROOT}${path}`, {
      ...init,
      headers: { "Content-Type": "application/json", ...init?.headers },
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ConnectionError();
  }
  if (!response.ok) throw await refusal(response);
  return response.json() as Promise<T>;
}

async function refusal(response: Response): Promise<ApiError> {
  let code: string | null = null;
  try {
    const body: unknown = await response.json();
    if (body && typeof body === "object" && typeof (body as { code?: unknown }).code === "string") {
      code = (body as { code: string }).code;
    }
  } catch {
    // A refusal without a JSON body keeps its status only.
  }
  const retryAfter = Number(response.headers?.get?.("Retry-After"));
  return new ApiError(response.status, code, Number.isFinite(retryAfter) && retryAfter > 0 ? retryAfter : null);
}

// Synthetic demo. The website calls /api/demo/...; the API sees /demo/....
const demoRun = (runId: string) => `/demo/runs/${encodeURIComponent(runId)}`;
const demoCase = (runId: string, caseId: string) => `${demoRun(runId)}/cases/${encodeURIComponent(caseId)}`;

export function getInvestigation(
  replayId: string, recommendationId: string, signal?: AbortSignal,
): Promise<Investigation> {
  const query = new URLSearchParams({ replay_id: replayId });
  return request<Investigation>(`/cases/${encodeURIComponent(recommendationId)}/investigation?${query}`, { signal });
}

export function getDemoInvestigation(runId: string, caseId: string, signal?: AbortSignal): Promise<Investigation> {
  return request<Investigation>(`${demoCase(runId, caseId)}/investigation`, { signal, cache: "no-store" });
}

/** `after` is the open case: the answer is the next one behind it, or the first one still waiting. */
export function getNextCase(replayId: string, after: string | null, signal?: AbortSignal): Promise<NextCase> {
  const query = new URLSearchParams({ replay_id: replayId, ...(after ? { after } : {}) });
  return request<NextCase>(`/cases/next-undecided?${query}`, { signal });
}

export function getDemoNextCase(runId: string, after: string | null, signal?: AbortSignal): Promise<NextCase> {
  const query = after ? `?${new URLSearchParams({ after })}` : "";
  return request<NextCase>(`${demoRun(runId)}/next-case${query}`, { signal, cache: "no-store" });
}

export function getDemoSession(signal?: AbortSignal): Promise<DemoSession> {
  return request<DemoSession>("/demo/session", { signal, cache: "no-store" });
}

export function startDemo(startKey: string): Promise<DemoSession> {
  return request<DemoSession>("/demo/start", {
    method: "POST", body: "{}", headers: { "Start-Key": startKey }, credentials: "same-origin",
  });
}

export function startDemoAgain(afterReplayId: string): Promise<DemoSession> {
  return request<DemoSession>("/demo/start-again", {
    method: "POST", body: JSON.stringify({ after_replay_id: afterReplayId, confirm_new_run: true }),
  });
}

export function getDemoRun(runId: string, signal?: AbortSignal): Promise<DemoRun> {
  return request<DemoRun>(demoRun(runId), { signal, cache: "no-store" });
}

export function listDemoCases(
  runId: string, limit: number, offset: number, signal?: AbortSignal,
): Promise<CasePage> {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  return request<CasePage>(`${demoRun(runId)}/cases?${query}`, { signal, cache: "no-store" });
}

export function getDemoCase(runId: string, caseId: string, signal?: AbortSignal): Promise<CaseItem> {
  return request<CaseItem>(demoCase(runId, caseId), { signal, cache: "no-store" });
}

export function getDemoWorkflowState(
  runId: string, caseId: string, signal?: AbortSignal,
): Promise<WorkflowState> {
  return request<WorkflowState>(`${demoCase(runId, caseId)}/workflow-state`, { signal, cache: "no-store" });
}

export function getDemoRevealedOutcome(
  runId: string, caseId: string, signal?: AbortSignal,
): Promise<DemoOutcome> {
  return request<DemoOutcome>(`${demoCase(runId, caseId)}/revealed-outcome`, { signal, cache: "no-store" });
}

export function saveDemoDecision(
  runId: string, caseId: string, serializedBody: string, idempotencyKey: string,
): Promise<DecisionReceipt> {
  return request<DecisionReceipt>(`${demoCase(runId, caseId)}/decisions`, {
    method: "POST", body: serializedBody, headers: { "Idempotency-Key": idempotencyKey },
  });
}

export function revealDemoOutcome(
  runId: string, caseId: string, serializedBody: string, idempotencyKey: string,
): Promise<DemoOutcome> {
  return request<DemoOutcome>(`${demoCase(runId, caseId)}/reveal`, {
    method: "POST", body: serializedBody, headers: { "Idempotency-Key": idempotencyKey },
  });
}

export function completeDemoRun(runId: string): Promise<DemoRun> {
  return request<DemoRun>(`${demoRun(runId)}/complete`, {
    method: "POST", body: JSON.stringify({ confirm_end_active_review: true }),
  });
}

export function listDemoMissedCases(
  runId: string, limit = 100, offset = 0, signal?: AbortSignal,
): Promise<DemoMissedCasePage> {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  return request<DemoMissedCasePage>(`${demoRun(runId)}/missed-cases?${query}`, { signal, cache: "no-store" });
}

/** Refused by the server until the review has ended. */
export function getDemoDebrief(runId: string, signal?: AbortSignal): Promise<Debrief> {
  return request<Debrief>(`${demoRun(runId)}/debrief`, { signal, cache: "no-store" });
}

export function getDebrief(replayId: string, signal?: AbortSignal): Promise<Debrief> {
  return request<Debrief>(`/replays/${encodeURIComponent(replayId)}/debrief`, { signal });
}

export function referenceReplay(replayId: string, signal?: AbortSignal): Promise<Replay> {
  return request<Replay>("/replays", {
    method: "POST", body: JSON.stringify({ replay_id: replayId }), signal,
  });
}

export function getRunSummary(replayId: string, signal?: AbortSignal): Promise<RunSummaryRecord> {
  return request<RunSummaryRecord>(`/replays/${encodeURIComponent(replayId)}/summary`, { signal });
}

export function listCases(
  replayId: string, limit: number, offset: number, signal?: AbortSignal,
): Promise<CasePage> {
  const query = new URLSearchParams({ replay_id: replayId, limit: String(limit), offset: String(offset) });
  return request<CasePage>(`/cases?${query}`, { signal });
}

export function getCase(
  replayId: string, recommendationId: string, signal?: AbortSignal,
): Promise<CaseItem> {
  const query = new URLSearchParams({ replay_id: replayId });
  return request<CaseItem>(`/cases/${encodeURIComponent(recommendationId)}?${query}`, { signal });
}

export function advanceReplay(
  replayId: string, expectedCursor: number, targetCursor: number,
): Promise<Replay> {
  return request<Replay>(`/replays/${encodeURIComponent(replayId)}/advance`, {
    method: "POST",
    body: JSON.stringify({ expected_cursor: expectedCursor, target_cursor: targetCursor }),
  });
}

export function completeReplay(replayId: string): Promise<CompletionReceipt> {
  return request<CompletionReceipt>(`/replays/${encodeURIComponent(replayId)}/complete`, {
    method: "POST", body: JSON.stringify({ confirm_end_active_review: true }),
  });
}

export function listMissedCases(
  replayId: string, limit = 100, offset = 0, signal?: AbortSignal,
): Promise<MissedCasePage> {
  const query = new URLSearchParams({ limit: String(limit), offset: String(offset) });
  return request<MissedCasePage>(
    `/replays/${encodeURIComponent(replayId)}/missed-cases?${query}`, { signal },
  );
}

export function getWorkflowState(
  replayId: string, recommendationId: string, signal?: AbortSignal,
): Promise<WorkflowState> {
  const query = new URLSearchParams({ replay_id: replayId });
  return request<WorkflowState>(
    `/cases/${encodeURIComponent(recommendationId)}/workflow-state?${query}`,
    { signal },
  );
}

export function getRevealedOutcome(
  replayId: string, recommendationId: string, signal?: AbortSignal,
): Promise<RevealedOutcome> {
  const query = new URLSearchParams({ replay_id: replayId });
  return request<RevealedOutcome>(
    `/cases/${encodeURIComponent(recommendationId)}/revealed-outcome?${query}`,
    { signal },
  );
}

export function saveDecision(
  recommendationId: string, serializedBody: string, idempotencyKey: string,
  signal?: AbortSignal,
): Promise<DecisionReceipt> {
  return request<DecisionReceipt>(
    `/cases/${encodeURIComponent(recommendationId)}/decisions`,
    { method: "POST", body: serializedBody, headers: { "Idempotency-Key": idempotencyKey }, signal },
  );
}

export function revealOutcome(
  recommendationId: string, serializedBody: string, idempotencyKey: string,
  signal?: AbortSignal,
): Promise<RevealedOutcome> {
  return request<RevealedOutcome>(
    `/cases/${encodeURIComponent(recommendationId)}/reveal`,
    { method: "POST", body: serializedBody, headers: { "Idempotency-Key": idempotencyKey }, signal },
  );
}
