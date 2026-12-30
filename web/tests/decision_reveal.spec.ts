import { expect, test, type Page } from "@playwright/test";
import { Client } from "pg";

/** The replay form sits in the closed Operator section once the demo check has finished. */
async function openOperator(page: Page) {
  await expect(page.getByText(/checking for a review you already started/i)).toHaveCount(0);
  const input = page.getByLabel(/prepared replay id/i);
  if (!(await input.isVisible())) await page.locator("summary", { hasText: "Open a prepared historical run" }).click();
}


const databaseUrl = process.env.REVIEWBOUND_P3_T7_DATABASE_URL;
const replayId = process.env.REVIEWBOUND_P3_T7_REPLAY_ID;
if (!databaseUrl || !replayId) {
  throw new Error("REVIEWBOUND_P3_T7_DATABASE_URL and REVIEWBOUND_P3_T7_REPLAY_ID are required");
}

const provenanceIdentities = {
  historical: {
    model_hash: "0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234",
    preprocessor_hash: "849525aaf44237bfc9dfb7045d182bb23d41d0540a6692b07cc553c2d3107e52",
  },
  reconstructed: {
    model_hash: "0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234",
    preprocessor_hash: "e093cf2bd4ca0fdbac256d83928f58660438836e9ad94b9e81f7a3dbbbb92cce",
  },
} as const;

const requestedProvenanceMode = process.env.REVIEWBOUND_BROWSER_PROVENANCE_MODE;
if (requestedProvenanceMode !== undefined
  && requestedProvenanceMode !== "historical"
  && requestedProvenanceMode !== "reconstructed") {
  throw new Error(
    "REVIEWBOUND_BROWSER_PROVENANCE_MODE must be historical or reconstructed when set",
  );
}
const provenanceMode = requestedProvenanceMode ?? "historical";
// The model is byte-identical; the functionally identical preprocessor was serialized
// differently after the tracked preprocessing representation change.
const expectedProvenance = provenanceIdentities[provenanceMode];

type CaseTarget = { recommendation_id: string; transaction_id: string };
let database: Client;
let targets: CaseTarget[];

test.describe.configure({ mode: "serial" });

test.beforeAll(async () => {
  database = new Client({ connectionString: databaseUrl });
  await database.connect();
  const result = await database.query<CaseTarget>(`
    SELECT cr.recommendation_id::text, cr.transaction_id::text
      FROM case_recommendations cr
      JOIN replay_transactions rt
        ON rt.replay_id=cr.replay_id AND rt.transaction_id=cr.transaction_id
     WHERE cr.replay_id=$1 AND rt.relative_day=102
     ORDER BY cr.daily_rank, cr.transaction_id
     LIMIT 3
  `, [replayId]);
  targets = result.rows;
  expect(targets).toHaveLength(3);
});

test.afterAll(async () => { await database.end(); });

async function counts(recommendationId: string) {
  const result = await database.query(`
    SELECT
      (SELECT count(*)::int FROM analyst_decisions
        WHERE replay_id=$1 AND recommendation_id=$2) AS decisions,
      (SELECT count(*)::int FROM outcome_reveals
        WHERE replay_id=$1 AND recommendation_id=$2) AS reveals,
      (SELECT count(*)::int FROM audit_events
        WHERE replay_id=$1 AND recommendation_id=$2
          AND event_type='decision_saved') AS decision_audits,
      (SELECT count(*)::int FROM audit_events
        WHERE replay_id=$1 AND recommendation_id=$2
          AND event_type='outcome_revealed') AS reveal_audits
  `, [replayId, recommendationId]);
  return result.rows[0] as {
    decisions: number; reveals: number; decision_audits: number; reveal_audits: number;
  };
}

async function openCase(page: Page, target: CaseTarget) {
  await page.goto("/");
  await openOperator(page);
  await page.getByLabel(/prepared replay id/i).fill(replayId!);
  await page.getByRole("button", { name: /open prepared run|change run/i }).click();
  await expect(page.getByText(/payments played/i)).toBeVisible();
  await page.locator(`.queue button[data-transaction="${target.transaction_id}"]`).click();
  await expect(page.locator(".sheet")).toHaveAttribute("data-transaction", target.transaction_id);
  await expect(page.getByLabel("Reason")).toBeEnabled();
    await expect(page.getByRole("note", { name: "Data on this page" })).toContainText("Historical replay");
    await expect(page.locator(".sheet")).toContainText(/ranking score/i);
}

for (const [index, action] of (["dismiss", "investigate", "escalate"] as const).entries()) {
  test(`${action} decision, explicit reveal and restart recovery`, async ({ page, request }) => {
    const target = targets[index];
    expect(await counts(target.recommendation_id)).toEqual({
      decisions: 0, reveals: 0, decision_audits: 0, reveal_audits: 0,
    });
    const cursorBefore = (await database.query(
      "SELECT playback_cursor FROM replay_runs WHERE replay_id=$1", [replayId],
    )).rows[0].playback_cursor;
    await openCase(page, target);

    const direct = await request.post(
      `/api/cases/${target.recommendation_id}/reveal`,
      { data: { replay_id: replayId }, headers: { "Idempotency-Key": `direct-${action}` } },
    );
    expect(direct.status()).toBe(409);
    expect(JSON.stringify(await direct.json())).not.toContain("historical_outcome");
    const ordinary = await request.get(
      `/api/cases/${target.recommendation_id}?replay_id=${replayId}`,
    );
    expect(JSON.stringify(await ordinary.json())).not.toContain("historical_outcome");
    await expect(page.getByText("Outcome sealed")).toBeVisible();
    await expect(page.getByRole("button", { name: /^reveal/i })).toHaveCount(0);

    await page.locator(".decide label", { hasText: new RegExp(`^${action}`, "i") }).click();
    await expect(page.getByRole("radio", { name: new RegExp(action, "i") })).toBeChecked();
    await page.getByLabel("Reason").fill(`  ${action} synthetic review  `);
    let decisionPosts = 0;
    page.on("request", req => {
      if (req.method() === "POST" && req.url().endsWith("/decisions")) decisionPosts += 1;
    });
    if (action === "escalate") {
      await page.route("**/api/cases/*/decisions", async route => {
        await route.fetch();
        await route.abort("failed");
      }, { times: 1 });
      await page.getByRole("button", { name: "Record decision" }).click();
      await expect(page.getByText(/not sure it was recorded/i)).toBeVisible();
      await page.getByRole("button", { name: "Check what is saved" }).click();
    } else if (action === "investigate") {
      await page.getByRole("button", { name: "Record decision" }).click({ clickCount: 2 });
    } else {
      await page.getByRole("button", { name: "Record decision" }).click();
    }
    await expect(page.getByRole("group", { name: "Recorded decision" })).toBeVisible();
    await expect(page.getByRole("group", { name: "Recorded decision" }).getByText(`${action} synthetic review`)).toBeVisible();
    expect(decisionPosts).toBe(1);
    expect(await counts(target.recommendation_id)).toEqual({
      decisions: 1, reveals: 0, decision_audits: 1, reveal_audits: 0,
    });

    if (action === "escalate") {
      await page.route("**/api/cases/*/reveal", async route => {
        await route.fetch();
        await route.abort("failed");
      }, { times: 1 });
      await page.getByRole("button", { name: "Reveal the outcome" }).click();
      await expect(page.getByText(/not sure it was revealed/i)).toBeVisible();
      await page.getByRole("button", { name: "Check what is saved" }).click();
    } else {
      await page.getByRole("button", { name: "Reveal the outcome" }).click();
    }
    await expect(page.locator(".outcome .told")).toContainText(/Recorded in the dataset as\s*(Not fraud|Fraud)/);
    expect(await counts(target.recommendation_id)).toEqual({
      decisions: 1, reveals: 1, decision_audits: 1, reveal_audits: 1,
    });
    const cursorAfter = (await database.query(
      "SELECT playback_cursor FROM replay_runs WHERE replay_id=$1", [replayId],
    )).rows[0].playback_cursor;
    expect(cursorAfter).toBe(cursorBefore);

    await page.reload();
    await openOperator(page);
    await page.getByRole("button", { name: /open prepared run|change run/i }).click();
    await page.locator(`.queue button[data-transaction="${target.transaction_id}"]`).click();
  await expect(page.locator(".sheet")).toHaveAttribute("data-transaction", target.transaction_id);
    await expect(page.getByRole("group", { name: "Recorded decision" })).toBeVisible();
    await expect(page.locator(".outcome .told")).toContainText(/Recorded in the dataset as\s*(Not fraud|Fraud)/);
    await expect(page.getByRole("note", { name: "Data on this page" })).toContainText("Historical replay");
    await expect(page.locator(".sheet")).toContainText(/ranking score/i);
  });
}

test("fresh application processes recover the same cursor, provenance and receipts", async ({ page, request }) => {
  const cursorBefore = (await database.query(
    "SELECT playback_cursor FROM replay_runs WHERE replay_id=$1", [replayId],
  )).rows[0].playback_cursor;

  for (const target of targets) {
    await page.goto("/");
    await openOperator(page);
  await page.getByLabel(/prepared replay id/i).fill(replayId!);
    await page.getByRole("button", { name: /open prepared run|change run/i }).click();
    await page.locator(`.queue button[data-transaction="${target.transaction_id}"]`).click();
  await expect(page.locator(".sheet")).toHaveAttribute("data-transaction", target.transaction_id);
    await expect(page.getByRole("group", { name: "Recorded decision" })).toBeVisible();
    await expect(page.locator(".outcome .told")).toContainText(/Recorded in the dataset as\s*(Not fraud|Fraud)/);
    await expect(page.getByRole("note", { name: "Data on this page" })).toContainText("Historical replay");
    await expect(page.locator(".sheet")).toContainText(/ranking score/i);

    const ordinary = await request.get(
      `/api/cases/${target.recommendation_id}?replay_id=${replayId}`,
    );
    expect(ordinary.status()).toBe(200);
    const ordinaryBody = await ordinary.json();
    expect(JSON.stringify(ordinaryBody)).not.toContain("historical_outcome");
    expect(ordinaryBody.provenance).toMatchObject({
      model_hash: expectedProvenance.model_hash,
      preprocessor_hash: expectedProvenance.preprocessor_hash,
      policy_version: "daily-top-share-v1",
    });
  }

  const aggregate = (await database.query(`
    SELECT
      (SELECT count(*)::int FROM analyst_decisions WHERE replay_id=$1) AS decisions,
      (SELECT count(*)::int FROM outcome_reveals WHERE replay_id=$1) AS reveals,
      (SELECT count(*)::int FROM audit_events
        WHERE replay_id=$1 AND event_type='decision_saved') AS decision_audits,
      (SELECT count(*)::int FROM audit_events
        WHERE replay_id=$1 AND event_type='outcome_revealed') AS reveal_audits,
      (SELECT playback_cursor FROM replay_runs WHERE replay_id=$1) AS playback_cursor
  `, [replayId])).rows[0];
  expect(aggregate).toEqual({
    decisions: 3, reveals: 3, decision_audits: 3, reveal_audits: 3,
    playback_cursor: cursorBefore,
  });
});
