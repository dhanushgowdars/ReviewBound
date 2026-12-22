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

const item = (id: string, status: TestModeEvidenceItem["evidence_status"],
  evidence_source: TestModeEvidenceItem["evidence_source"] = "local_fixture"): TestModeEvidenceItem => ({
  receipt_id: id, environment: "test", evidence_source,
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
  vi.mocked(api.getTestModeEvidence).mockImplementation((id) =>
    Promise.resolve(detail(item(id, id === "one" ? "verified_applied" : "pending"))));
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
    expect(screen.getAllByText("Verified applied").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Pending").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Unresolved").length).toBeGreaterThan(0);
    expect(screen.queryByText(/risk score|fraud|precision|recall|label|capture|refund|hold|fulfil/i)).not.toBeInTheDocument();
  });

  it("isolates stale detail responses when selection changes", async () => {
    const first = deferred<TestModeEvidenceDetail>();
    vi.mocked(api.getTestModeEvidence).mockImplementation((id) =>
      id === "one" ? first.promise : Promise.resolve(detail(item("two", "pending"))));
    const user = userEvent.setup();
    render(<TestModeView />);
    await user.click(await screen.findByRole("button", { name: /payment.authorized receipt 1/i }));
    await user.click(screen.getByRole("button", { name: /payment.authorized receipt 2/i }));
    await waitFor(() => expect(screen.getByTestId("selected-evidence-detail")).toHaveAttribute("data-receipt-id", "two"));
    first.resolve(detail(item("one", "verified_applied")));
    await waitFor(() => expect(screen.getByTestId("selected-evidence-detail")).toHaveAttribute("data-receipt-id", "two"));
  });

  it("retries an uncertain note with the identical body and idempotency key", async () => {
    vi.mocked(api.getTestModeEvidence).mockResolvedValue(detail(item("one", "verified_applied")));
    vi.mocked(api.appendTestModeNote)
      .mockRejectedValueOnce(new Error("private network body"))
      .mockResolvedValueOnce({ note_id: "note-1", note_text: "checked", created_at: "now",
        audit_event_id: 7, audit_recorded_at: "now", exact_retry: true });
    const user = userEvent.setup();
    render(<TestModeView />);
    await user.click(await screen.findByRole("button", { name: /payment.authorized receipt 1/i }));
    await user.type(await screen.findByLabelText(/append human note/i), "checked");
    await user.click(screen.getByRole("button", { name: /append note/i }));
    expect(await screen.findByText(/note result is unknown/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /retry exact note/i }));
    expect(api.appendTestModeNote).toHaveBeenCalledTimes(2);
    expect(vi.mocked(api.appendTestModeNote).mock.calls[0].slice(0, 3))
      .toEqual(vi.mocked(api.appendTestModeNote).mock.calls[1].slice(0, 3));
    expect(screen.queryByText(/private network body/i)).not.toBeInTheDocument();
  });

  it("does not let a delayed note response for A reopen or alter selected receipt B", async () => {
    const noteResponse = deferred<{
      note_id: string; note_text: string; created_at: string;
      audit_event_id: number; audit_recorded_at: string; exact_retry: boolean;
    }>();
    vi.mocked(api.getTestModeEvidence).mockImplementation((id) =>
      Promise.resolve(detail(item(id, id === "one" ? "verified_applied" : "pending"))));
    vi.mocked(api.appendTestModeNote).mockReturnValue(noteResponse.promise);
    const user = userEvent.setup();
    render(<TestModeView />);

    await user.click(await screen.findByRole("button", { name: /payment.authorized receipt 1/i }));
    await waitFor(() => expect(screen.getByTestId("selected-evidence-detail")).toHaveAttribute("data-receipt-id", "one"));
    await user.type(screen.getByLabelText(/append human note/i), "note for A");
    await user.click(screen.getByRole("button", { name: /append note/i }));

    await user.click(screen.getByRole("button", { name: /payment.authorized receipt 2/i }));
    await waitFor(() => expect(screen.getByTestId("selected-evidence-detail")).toHaveAttribute("data-receipt-id", "two"));
    await user.clear(screen.getByLabelText(/append human note/i));
    await user.type(screen.getByLabelText(/append human note/i), "note for B");
    noteResponse.resolve({ note_id: "note-a", note_text: "note for A", created_at: "now",
      audit_event_id: 8, audit_recorded_at: "now", exact_retry: false });

    await waitFor(() => expect(screen.getByTestId("selected-evidence-detail")).toHaveAttribute("data-receipt-id", "two"));
    expect(screen.getByLabelText(/append human note/i)).toHaveValue("note for B");
    expect(api.getTestModeEvidence).toHaveBeenCalledTimes(3);
    expect(api.getTestModeEvidence).toHaveBeenLastCalledWith("two", expect.any(AbortSignal));
  });

  it("renders local fixture source as non-provider delivery", async () => {
    render(<TestModeView />);
    expect(await screen.findByText(/trusted local fixture — not provider delivery/i)).toBeInTheDocument();
    expect(screen.queryByText(/classification alone proves actual provider delivery/i)).not.toBeInTheDocument();
  });

  it("renders provider test mode as configuration classification without claiming delivery", async () => {
    vi.mocked(api.listTestModeEvidence).mockResolvedValue({
      total: 1, limit: 25, offset: 0,
      items: [item("provider", "pending", "provider_test_mode")],
    });
    vi.mocked(api.getTestModeEvidence).mockResolvedValue(
      detail(item("provider", "pending", "provider_test_mode"))
    );
    const user = userEvent.setup();
    render(<TestModeView />);
    expect((await screen.findAllByText(/configured provider test mode source/i)).length).toBeGreaterThan(0);
    expect(screen.getByText(/classification alone does not prove actual provider delivery/i)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: /payment.authorized receipt 1/i }));
    expect((await screen.findAllByText(/configured provider test mode source/i)).length).toBeGreaterThan(0);
    expect(screen.queryByText(/provider delivery established|provider delivered/i)).not.toBeInTheDocument();
  });
});
