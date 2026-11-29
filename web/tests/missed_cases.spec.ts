import { expect, test } from "@playwright/test";
import { Client } from "pg";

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
  await page.getByLabel(/prepared replay id/i).fill(replayId!);
  await page.getByRole("button", { name: /open replay/i }).click();
  await expect(page.getByText(/events persisted/i)).toBeVisible();
  await expect(page.getByRole("heading", { name: /completed-period historical outcomes/i })).toHaveCount(0);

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
  await page.getByRole("button", { name: /open replay/i }).click();
  await expect(page.getByRole("heading", { name: /end active review/i })).toBeVisible();
  await page.getByLabel(/confirm active review is ending/i).check();
  await page.getByRole("button", { name: /complete declared period/i }).click();
  await expect(page.getByRole("heading", { name: /completed-period historical outcomes/i })).toBeVisible();
  await expect(page.getByText("IEEE-CIS historical replay").first()).toBeVisible();
  await expect(page.getByText("uncalibrated risk score").first()).toBeVisible();
  await expect(page.getByText(/separate from active investigator decisions/i)).toBeVisible();
  await expect(page.getByRole("button", { name: /save decision|reveal|advance|reopen|payment/i })).toHaveCount(0);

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
  expect(body.reconciliation.total_positive_rows).toBe(
    body.reconciliation.selected_positive_rows + body.reconciliation.missed_positive_rows,
  );
  expect(body.reconciliation.selected_rows).toBe(
    body.reconciliation.decided_selected_rows + body.reconciliation.undecided_selected_rows,
  );
  expect(body.items.every((item: { historical_outcome: number }) => item.historical_outcome === 1)).toBe(true);

  await page.reload();
  await page.getByRole("button", { name: /open replay/i }).click();
  await expect(page.getByRole("heading", { name: /completed-period historical outcomes/i })).toBeVisible();
});
