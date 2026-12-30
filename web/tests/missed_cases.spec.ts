import { expect, test, type Page } from "@playwright/test";
import { Client } from "pg";

/** The replay form sits in the closed Operator section once the demo check has finished. */
async function openOperator(page: Page) {
  await expect(page.getByText(/checking for a review you already started/i)).toHaveCount(0);
  const input = page.getByLabel(/prepared replay id/i);
  if (!(await input.isVisible())) await page.locator("summary", { hasText: "Open a prepared historical run" }).click();
}


const databaseUrl = process.env.REVIEWBOUND_P3_T8_DATABASE_URL;
const replayId = process.env.REVIEWBOUND_P3_T8_REPLAY_ID;
if (!databaseUrl || !replayId) {
  throw new Error("REVIEWBOUND_P3_T8_DATABASE_URL and REVIEWBOUND_P3_T8_REPLAY_ID are required");
}

let database: Client;

test.describe.configure({ mode: "serial" });
test.beforeAll(async () => {
  database = new Client({ connectionString: databaseUrl });
  await database.connect();
});
test.afterAll(async () => { await database.end(); });

test("active review stays outcome-free, then completion releases a separate durable screen", async ({ page, request }) => {
  await page.goto("/");
  await openOperator(page);
  await page.getByLabel(/prepared replay id/i).fill(replayId!);
  await page.getByRole("button", { name: /open prepared run|change run/i }).click();
  await expect(page.getByText(/payments played/i)).toBeVisible();
  await expect(page.getByRole("heading", { level: 1, name: /(selected|reviewed).* found, .* missed\./ })).toHaveCount(0);

  const activeRelease = await request.get(`/api/replays/${replayId}/missed-cases`);
  expect(activeRelease.status()).toBe(409);
  const activeBody = JSON.stringify(await activeRelease.json()).toLowerCase();
  for (const restricted of ["historical_outcome", "missed", "positive", "count"]) {
    expect(activeBody).not.toContain(restricted);
  }

  const replay = (await database.query(
    "SELECT playback_cursor,expected_event_count FROM replay_runs WHERE replay_id=$1", [replayId],
  )).rows[0];
  for (let cursor = replay.playback_cursor; cursor < replay.expected_event_count; cursor += 1) {
    const advanced = await request.post(`/api/replays/${replayId}/advance`, {
      data: { expected_cursor: cursor, target_cursor: cursor + 1 },
    });
    expect(advanced.status()).toBe(200);
  }

  await page.reload();
  await openOperator(page);
  await page.getByRole("button", { name: /open prepared run|change run/i }).click();
  await expect(page.getByRole("heading", { name: /end this review/i })).toBeVisible();
  // Payments without a decision keep this part folded.
  await expect(page.getByRole("definition").first()).toBeVisible();
  const confirm = page.getByLabel(/confirm that this review is ending/i);
  if (!(await confirm.isVisible())) await page.getByRole("heading", { name: /end this review/i }).click();
  await confirm.check();
  await page.getByRole("button", { name: "End the review" }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^62 selected, 3 decided\. 42 labelled frauds found, 160 missed\.$/ })).toBeVisible();
  await expect(page.locator(".data-label")).toContainText("Historical replay");
  await expect(page.getByText(/an uncalibrated ordering score, not a chance of fraud/).first()).toBeVisible();
  await expect(page.getByText(/they are not the held-out test/i)).toBeVisible();
  await expect(page.getByRole("button", { name: /record decision|reveal|play|reopen/i })).toHaveCount(0);

  const duplicate = await request.post(`/api/replays/${replayId}/complete`, {
    data: { confirm_end_active_review: true },
  });
  expect(duplicate.status()).toBe(200);
  const aggregate = (await database.query(`
    SELECT rr.replay_state,rr.playback_cursor,rr.expected_event_count,
           (SELECT count(*)::int FROM audit_events
             WHERE replay_id=$1 AND event_type='replay_completed') AS completion_audits,
           (SELECT count(*)::int FROM idempotency_requests
             WHERE replay_id=$1 AND operation='complete') AS completion_requests
      FROM replay_runs rr WHERE rr.replay_id=$1
  `, [replayId])).rows[0];
  expect(aggregate).toMatchObject({
    replay_state: "completed", completion_audits: 1, completion_requests: 1,
  });
  expect(aggregate.playback_cursor).toBe(aggregate.expected_event_count);

  const released = await request.get(`/api/replays/${replayId}/missed-cases?limit=100&offset=0`);
  expect(released.status()).toBe(200);
  const body = await released.json();
  expect(body.reconciliation.selected_rows).toBe(
    body.reconciliation.decided_selected_rows + body.reconciliation.undecided_selected_rows,
  );
  expect(body.reconciliation).not.toHaveProperty("selected_positive_rows");
  expect(body.reconciliation).not.toHaveProperty("total_positive_rows");
  expect(body.items.every((item: { historical_outcome: number }) => item.historical_outcome === 1)).toBe(true);

  await page.reload();
  await openOperator(page);
  await page.getByRole("button", { name: /open prepared run|change run/i }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^62 selected, 3 decided\. 42 labelled frauds found, 160 missed\.$/ })).toBeVisible();
});

test("fresh application processes recover completion and reject saved mutation retries", async ({ page, request }) => {
  await page.goto("/");
  await openOperator(page);
  await page.getByLabel(/prepared replay id/i).fill(replayId!);
  await page.getByRole("button", { name: /open prepared run|change run/i }).click();
  await expect(page.getByRole("heading", { level: 1, name: /^62 selected, 3 decided\. 42 labelled frauds found, 160 missed\.$/ })).toBeVisible();
  await expect(page.locator(".data-label")).toContainText("Historical replay");
  await expect(page.getByText(/an uncalibrated ordering score, not a chance of fraud/).first()).toBeVisible();

  const replay = (await database.query(
    "SELECT playback_cursor,expected_event_count FROM replay_runs WHERE replay_id=$1", [replayId],
  )).rows[0];
  const advance = await request.post(`/api/replays/${replayId}/advance`, {
    data: { expected_cursor: replay.expected_event_count - 1, target_cursor: replay.expected_event_count },
  });
  expect(advance.status()).toBe(409);

  const mutations = (await database.query<{
    recommendation_id: string; operation: "decision" | "reveal";
    idempotency_key: string; request_payload: Record<string, unknown>;
  }>(`
    SELECT recommendation_id::text,operation,idempotency_key,request_payload
      FROM idempotency_requests
     WHERE replay_id=$1 AND operation IN ('decision','reveal')
     ORDER BY operation,idempotency_key
  `, [replayId])).rows;
  expect(mutations).toHaveLength(6);
  for (const mutation of mutations) {
    const suffix = mutation.operation === "decision" ? "decisions" : "reveal";
    const exactPayload = mutation.operation === "decision"
      ? { replay_id: replayId, ...mutation.request_payload }
      : { replay_id: replayId };
    const retried = await request.post(
      `/api/cases/${mutation.recommendation_id}/${suffix}`,
      { data: exactPayload, headers: { "Idempotency-Key": mutation.idempotency_key } },
    );
    expect(retried.status()).toBe(409);
  }

  const durable = (await database.query(`
    SELECT rr.replay_state,rr.playback_cursor,
           (SELECT count(*)::int FROM analyst_decisions WHERE replay_id=$1) AS decisions,
           (SELECT count(*)::int FROM outcome_reveals WHERE replay_id=$1) AS reveals,
           (SELECT count(*)::int FROM audit_events
             WHERE replay_id=$1 AND event_type='replay_completed') AS completion_audits
      FROM replay_runs rr WHERE rr.replay_id=$1
  `, [replayId])).rows[0];
  expect(durable).toEqual({
    replay_state: "completed", playback_cursor: replay.expected_event_count,
    decisions: 3, reveals: 3, completion_audits: 1,
  });

  const released = await request.get(`/api/replays/${replayId}/missed-cases?limit=1&offset=0`);
  expect(released.status()).toBe(200);
  const reconciliation = (await released.json()).reconciliation;
  expect(reconciliation).not.toHaveProperty("selected_positive_rows");
  expect(reconciliation).not.toHaveProperty("total_positive_rows");
  expect(reconciliation.selected_rows).toBe(
    reconciliation.decided_selected_rows + reconciliation.undecided_selected_rows,
  );
});
