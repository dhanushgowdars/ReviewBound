import "@testing-library/jest-dom/vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import * as api from "../api";
import TestModeView from "./TestModeView";
import type { TestModeEvidenceDetail, TestModeEvidenceItem } from "../types";

vi.mock("../api", () => ({
  listTestModeEvidence: vi.fn(), getTestModeEvidence: vi.fn(), appendTestModeNote: vi.fn(),
}));

const item = (id: string, status: TestModeEvidenceItem["evidence_status"]): TestModeEvidenceItem => ({
  receipt_id: id, environment: "test", evidence_source: "local_fixture",
  event_type: "payment.authorized", event_id_digest: "a".repeat(64),
  provider_reference: `payment:${id}`, provider_state: status.startsWith("verified") ? "authorized" : null,
  provider_state_source_time: null, receipt_time: "2026-11-30T12:00:00Z",
  processing_state: status === "unresolved" ? "unresolved_terminal" : status === "pending" ? "received" : "applied",
  evidence_status: status, duplicate_disposition: "new_only", latest_audit: null,
});
const detail = (value: TestModeEvidenceItem): TestModeEvidenceDetail => ({
  ...value, audit_provenance: [], human_notes: [],
});

function deferred<T>() {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((done) => { resolve = done; });
  return { promise, resolve };
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(api.listTestModeEvidence).mockResolvedValue({
    total: 3, limit: 25, offset: 0,
    items: [item("one", "verified_applied"), item("two", "pending"), item("three", "unresolved")],
  });
});
afterEach(cleanup);

describe("Test Mode evidence workspace", () => {
  it("separates fixture provenance and renders verified, pending and unresolved states", async () => {
    render(<TestModeView />);
    expect(await screen.findByText(/trusted local fixture — not provider delivery/i)).toBeInTheDocument();
    expect(screen.getByText("Verified applied")).toBeInTheDocument();
    expect(screen.getByText("Pending")).toBeInTheDocument();
    expect(screen.getByText("Unresolved")).toBeInTheDocument();
    expect(screen.queryByText(/risk score|fraud|precision|recall|label|capture|refund|hold|fulfil/i)).not.toBeInTheDocument();
  });

  it("isolates stale detail responses when selection changes", async () => {
    const first = deferred<TestModeEvidenceDetail>();
    vi.mocked(api.getTestModeEvidence).mockImplementation((id) =>
      id === "one" ? first.promise : Promise.resolve(detail(item("two", "pending"))));
    const user = userEvent.setup();
    render(<TestModeView />);
    await user.click(await screen.findByRole("button", { name: /payment:one/i }));
    await user.click(screen.getByRole("button", { name: /payment:two/i }));
    await screen.findByText(/evidence detail: payment:two/i);
    first.resolve(detail(item("one", "verified_applied")));
    await waitFor(() => expect(screen.queryByText(/evidence detail: payment:one/i)).not.toBeInTheDocument());
  });

  it("retries an uncertain note with the identical body and idempotency key", async () => {
    vi.mocked(api.getTestModeEvidence).mockResolvedValue(detail(item("one", "verified_applied")));
    vi.mocked(api.appendTestModeNote)
      .mockRejectedValueOnce(new Error("private network body"))
      .mockResolvedValueOnce({ note_id: "note-1", note_text: "checked", created_at: "now",
        audit_event_id: 7, audit_recorded_at: "now", exact_retry: true });
    const user = userEvent.setup();
    render(<TestModeView />);
    await user.click(await screen.findByRole("button", { name: /payment:one/i }));
    await user.type(await screen.findByLabelText(/append human note/i), "checked");
    await user.click(screen.getByRole("button", { name: /append note/i }));
    expect(await screen.findByText(/note result is unknown/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /retry exact note/i }));
    expect(api.appendTestModeNote).toHaveBeenCalledTimes(2);
    expect(vi.mocked(api.appendTestModeNote).mock.calls[0].slice(0, 3))
      .toEqual(vi.mocked(api.appendTestModeNote).mock.calls[1].slice(0, 3));
    expect(screen.queryByText(/private network body/i)).not.toBeInTheDocument();
  });
});
