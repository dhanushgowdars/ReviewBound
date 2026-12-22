import type {
  CaseItem, CasePage, CompletionReceipt, DecisionReceipt, MissedCasePage,
  Replay, RevealedOutcome, WorkflowState, RunSummaryRecord,
  TestModeEvidenceDetail, TestModeEvidencePage, TestModeNoteReceipt,
  PolicyLabRelease, PolicyLabScenarioRequest, PolicyLabScenarioResponse,
} from "./types";

const API_ROOT = "/api";

export class ApiError extends Error {
  constructor(public readonly status: number) {
    super(`Request failed (${status}).`);
    this.name = "ApiError";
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
  } catch {
    throw new Error("Request could not be completed.");
  }
  if (!response.ok) throw new ApiError(response.status);
  return response.json() as Promise<T>;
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
