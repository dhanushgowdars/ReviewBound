import { expect, test } from "@playwright/test";

const receiptId = "11111111-1111-4111-8111-111111111111";
const item = {
  receipt_id: receiptId, environment: "test", evidence_source: "local_fixture",
  event_type: "payment.authorized", event_id_digest: "a".repeat(64),
  provider_reference: "payment:fixtureabcd1234", provider_state: null,
  provider_state_source_time: null, receipt_time: "2026-11-30T12:00:00Z",
  processing_state: "unresolved_terminal", evidence_status: "unresolved",
  duplicate_disposition: "new_only", latest_audit: null,
};

test("keeps Test Mode evidence separate and appends an idempotent human note", async ({ page }) => {
  let noteKey = "";
  await page.route("**/api/test-mode/events?**", async (route) => route.fulfill({
    contentType: "application/json", body: JSON.stringify({ total: 1, limit: 25, offset: 0, items: [item] }),
  }));
  await page.route(`**/api/test-mode/events/${receiptId}`, async (route) => route.fulfill({
    contentType: "application/json", body: JSON.stringify({ ...item, audit_provenance: [], human_notes: [] }),
  }));
  await page.route(`**/api/test-mode/events/${receiptId}/notes`, async (route) => {
    noteKey = route.request().headers()["idempotency-key"];
    await route.fulfill({ status: 201, contentType: "application/json", body: JSON.stringify({
      note_id: "22222222-2222-4222-8222-222222222222", note_text: "fixture reviewed",
      created_at: "2026-11-30T12:01:00Z", audit_event_id: 4,
      audit_recorded_at: "2026-11-30T12:01:00Z", exact_retry: false,
    }) });
  });
  await page.goto("http://127.0.0.1:4173");
  await page.getByRole("button", { name: "Evidence" }).click();
  await page.getByText("Source and scope").click();
  await expect(page.getByText(/trusted local fixture — not provider delivery/i)).toBeVisible();
  await expect(page.getByText("Unresolved").first()).toBeVisible();
  await page.getByRole("button", { name: /payment.authorized receipt 1/i }).click();
  await page.getByText("Technical identifiers and audit").click();
  await expect(page.getByText("Not verified")).toBeVisible();
  await page.getByText("Human notes", { exact: true }).click();
  await page.getByLabel("Append human note").fill("fixture reviewed");
  await page.getByRole("button", { name: "Append note" }).click();
  expect(noteKey).toBeTruthy();
  await expect(page.getByText(/ieee-cis historical replay/i)).not.toBeVisible();
});
