import { expect, test, type Page, type Response } from "@playwright/test";

// Step 6, the public synthetic journey (FA-49, B1 to B6) on the real API and database. Faults are made on the way
// to the browser only: the server does its own work, so what it saved is what these tests read back.
const start = (page: Page, name: string) => page.locator(".lead").getByRole("button", { name });
const items = (page: Page) => page.locator(".queue button[data-transaction]");
const caseHeading = (page: Page) => page.locator(".sheet h1");
const receipt = (page: Page) => page.getByRole("group", { name: "Recorded decision" });
const told = (page: Page) => page.locator(".outcome .told");
const menu = (page: Page) => page.getByRole("navigation", { name: "Main" });
const h1 = (page: Page) => page.getByRole("heading", { level: 1 });
const FINISHED = /^2 reviewed\. \d problems? found, \d missed\.$/;

async function begin(page: Page) {
  await page.goto("/");
  await start(page, "Start reviewing").click();
  await expect(items(page)).toHaveCount(2);
  await expect(page.getByLabel("Reason")).toBeEnabled();
}
async function current(page: Page) {
  const answer = await (await page.request.get("/api/demo/session")).json();
  return answer.current_run as { run_id: string; replay_id: string; decisions_recorded: number; outcomes_revealed: number; state: string };
}
async function choose(page: Page, action: string, reason: string) {
  await page.locator(".decide label", { hasText: action }).first().click();
  await page.getByLabel("Reason").fill(reason);
}
async function decide(page: Page, action: string, reason: string) {
  await choose(page, action, reason);
  await page.getByRole("button", { name: "Record decision" }).click();
  await expect(receipt(page)).toContainText(action);
}
async function reveal(page: Page) {
  await page.getByRole("button", { name: "Reveal the outcome" }).click();
  await expect(told(page)).toContainText("Invented outcome");
}
async function finish(page: Page) {
  await page.getByLabel("I am ready to finish this review").check();
  await page.getByRole("button", { name: "Finish the review" }).click();
  await expect(h1(page)).toHaveText(FINISHED);
}
/** The next POST that ends like this is done by the server, and its answer is lost on the way back. */
async function loseAnswer(page: Page, ending: string) {
  const sent: { key: string | undefined; body: string | null }[] = [];
  await page.route((url) => url.pathname.endsWith(ending), async (route) => {
    if (route.request().method() !== "POST") return route.continue();
    sent.push({ key: route.request().headers()["idempotency-key"], body: route.request().postData() });
    if (sent.length > 1) return route.continue();
    await route.fetch();
    return route.abort("connectionreset");
  });
  return sent;
}

test("the whole journey, with Back and Forward, and no outcome before it is due", async ({ page }) => {
  test.setTimeout(120_000);
  const early: string[] = [], errors: string[] = [];
  let due = false;
  page.on("pageerror", (error) => errors.push(String(error)));
  page.on("response", async (response: Response) => {
    if (due || !response.url().includes("/api/demo/")) return;
    if (/reveal|outcome|missed|debrief/.test(new URL(response.url()).pathname)) early.push(response.url());
    else if (/"(is_fraud|is_problem|outcome_label|labelled_fraud)"\s*:\s*(true|false|[01])/.test(await response.text().catch(() => ""))) early.push(response.url());
  });
  await begin(page);
  const first = await caseHeading(page).textContent();
  await choose(page, "Escalate", "Someone else should look at this.");
  // Away and back by the browser's own buttons, through every page, with nothing saved yet.
  for (const [link, title] of [["Debrief", "The debrief opens when the review is finished"], ["Policy Lab", /^More reviews find more fraud/], ["Research", /^N3 far outperformed/]] as const) {
    await menu(page).getByRole("link", { name: link }).click();
    await expect(h1(page)).toHaveText(title);
    await expect(h1(page)).toBeFocused();
  }
  await page.goBack(); await expect(h1(page)).toHaveText(/^More reviews find more fraud/);
  await page.goBack(); await expect(h1(page)).toHaveText("The debrief opens when the review is finished");
  await page.goBack(); await expect(caseHeading(page)).toHaveText(first!);
  await expect(page.getByLabel("Reason")).toHaveValue("Someone else should look at this.");
  await expect(page.getByRole("radio", { name: "Escalate" })).toBeChecked();
  await page.getByRole("button", { name: "Record decision" }).click();
  await expect(receipt(page)).toContainText("Escalate");
  expect(early).toEqual([]);
  due = true;
  await reveal(page);
  await page.locator(".dock .next").click();
  await expect(caseHeading(page)).not.toHaveText(first!);
  await expect(page.getByText("Outcome sealed")).toBeVisible();
  await decide(page, "Dismiss", "The amount is usual for this card.");
  await reveal(page);
  await finish(page);
  await page.locator(".onward").getByRole("link", { name: "Open the Policy Lab" }).click();
  await expect(h1(page)).toHaveText(/^More reviews find more fraud/);
  await menu(page).getByRole("link", { name: "Research" }).click();
  await expect(page.locator("#result")).toContainText("0 of 2");
  await page.goBack(); await page.goBack();
  await expect(h1(page)).toHaveText(FINISHED);
  await menu(page).getByRole("link", { name: "Start" }).click();
  await expect(start(page, "Open your debrief")).toBeVisible();
  expect(errors).toEqual([]);
});

test("a decision that was saved, with its answer lost, is found again and never doubled", async ({ page }) => {
  await begin(page);
  const sent = await loseAnswer(page, "/decisions");
  await choose(page, "Investigate", "Far above the usual amount.");
  await page.getByRole("button", { name: "Record decision" }).dblclick();
  await expect(page.getByText("Not sure it was recorded")).toBeVisible();
  await expect(page.getByLabel("Reason")).toBeDisabled();
  await page.getByRole("button", { name: "Check what is saved" }).click();
  await expect(receipt(page)).toContainText("Investigate");
  await expect(receipt(page)).toContainText("Far above the usual amount.");
  expect(sent).toHaveLength(1);
  expect((await current(page)).decisions_recorded).toBe(1);
});

test("a reveal with a lost answer is read back, and one saved reveal is on record", async ({ page }) => {
  await begin(page);
  await decide(page, "Dismiss", "Nothing unusual here.");
  await loseAnswer(page, "/reveal");
  await page.getByRole("button", { name: "Reveal the outcome" }).click();
  await expect(told(page)).toHaveCount(0);
  await page.reload();
  await expect(receipt(page)).toBeVisible();
  await expect(told(page)).toContainText("Invented outcome");
  expect((await current(page)).outcomes_revealed).toBe(1);
});

test("a finish with a lost answer closes the review once, and the debrief opens", async ({ page }) => {
  await begin(page);
  await decide(page, "Dismiss", "Nothing unusual here.");
  await reveal(page);
  await page.locator(".dock .next").click();
  await expect(page.getByLabel("Reason")).toBeEnabled();
  await decide(page, "Investigate", "Worth a second look.");
  // The demo is finished only after both outcomes are seen.
  await expect(page.getByRole("button", { name: "Finish the review" })).toHaveCount(0);
  await reveal(page);
  await loseAnswer(page, "/complete");
  await page.getByLabel("I am ready to finish this review").check();
  await page.getByRole("button", { name: "Finish the review" }).click();
  // The page reads the run back by itself, finds it finished and opens the debrief.
  await expect(h1(page)).toHaveText(FINISHED);
  expect((await current(page)).state).toBe("completed");
  await expect(page.getByLabel("I want to start a new run")).toBeEnabled();
  await page.reload();
  await expect(h1(page)).toHaveText(FINISHED);
  // Two decisions, two reveals and one ending.
  await expect(page.locator(".log li")).toHaveCount(5);
});

test("two tabs that decide the same payment keep one decision, and the second tab is told", async ({ page, context }) => {
  await begin(page);
  const other = await context.newPage();
  await other.goto("/");
  await start(other, "Continue reviewing").click();
  await expect(other.getByLabel("Reason")).toBeEnabled();
  await expect(caseHeading(other)).toHaveText((await caseHeading(page).textContent())!);
  await choose(other, "Dismiss", "Decided in the second tab.");
  await decide(page, "Investigate", "Decided in the first tab.");
  await other.getByRole("button", { name: "Record decision" }).click();
  await expect(other.locator(".dock")).toContainText("It may already be saved from another tab.");
  await expect(receipt(other)).toHaveCount(0);
  await other.getByRole("button", { name: "Check what is saved" }).click();
  await expect(receipt(other)).toContainText("Decided in the first tab.");
  expect((await current(page)).decisions_recorded).toBe(1);
});

test("when the session is gone, the page says so, shows no old evidence and offers a new start", async ({ page, context }) => {
  await begin(page);
  await choose(page, "Dismiss", "Typed before the session ended.");
  await context.clearCookies();
  await page.getByRole("button", { name: "Record decision" }).click();
  await expect(receipt(page)).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Start reviewing" }).first()).toBeVisible();
  await expect(page.locator(".sheet")).toHaveCount(0);
});

test("the server gives another browser nothing, and gives no debrief before the end", async ({ page, browser }) => {
  await begin(page);
  const run = await current(page), base = `/api/demo/runs/${run.replay_id}`;
  for (const path of ["debrief", "missed-cases"]) expect((await page.request.get(`${base}/${path}`)).status()).toBeGreaterThanOrEqual(400);
  const cases = await (await page.request.get(`${base}/cases`)).json(), id = cases.items[0].recommendation_id;
  expect((await page.request.get(`${base}/cases/${id}/revealed-outcome`)).status()).toBeGreaterThanOrEqual(400);
  const stranger = await browser.newContext({ baseURL: new URL(page.url()).origin });
  for (const path of ["cases", `cases/${id}`, "debrief"]) expect([401, 403, 404]).toContain((await stranger.request.get(`${base}/${path}`)).status());
  await stranger.close();
});

test("when the queue fails, the page says so and reads it again when asked", async ({ page }) => {
  await begin(page);
  let broken = true;
  await page.route(/\/api\/demo\/runs\/[^/]+\/cases(\?.*)?$/, (route) => (broken ? route.fulfill({ status: 503, json: { detail: "x" } }) : route.continue()));
  await page.reload();
  const alert = page.locator(".queue").getByRole("alert");
  await expect(alert).toBeVisible();
  await expect(items(page)).toHaveCount(0);
  broken = false;
  await page.locator(".queue").getByRole("button", { name: /try again|again/i }).first().click();
  await expect(items(page)).toHaveCount(2);
});

test("the demo server answers no merchant, Test Mode, historical-run or documentation route", async ({ page }) => {
  await page.goto("/");
  for (const path of ["/api/replays/2a70a3f6-7fdf-566b-ad89-3e6c7ef99702", "/api/integrations/razorpay/events", "/api/docs", "/api/openapi.json", "/api/reviewer/session", "/api/merchant/orders", "/api/desk/session"]) {
    expect((await page.request.get(path)).status(), path).toBe(404);
  }
});
