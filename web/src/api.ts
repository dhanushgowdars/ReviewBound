import type { CaseItem, CasePage, Replay } from "./types";

const API_ROOT = "/api";

export class ApiError extends Error {
  constructor(public readonly status: number) {
    super(`Request failed (${status}).`);
    this.name = "ApiError";
  }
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
