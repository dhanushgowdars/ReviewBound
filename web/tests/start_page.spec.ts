import { expect, test, type Page } from "@playwright/test";
import fixtures from "../src/test/demoFixtures.json" with { type: "json" };

// Part 5.1: the start page on prepared API answers. The real journey is in demo_entry.spec.ts.
// The research figures here are not the real ones, so a figure written into the page would fail.

const interval = (point: number, lower: number, upper: number) => ({ point, lower, upper });
const method = (key: string, name: string, status: string, found: number) => ({
  method: key, name, status, found, precision: interval(0.3, 0.25, 0.35), recall: interval(0.2, 0.1, 0.3),
  false_positives_per_1000: interval(7, 6.5, 7.5),
});
const EVIDENCE = { evidence_kind: "historical", label: "Historical research", held_out: {
  label: "Held-out", day_count: 12, payments: 34567, reviews_per_method: 600,
  limits_set_in_advance: { precision_lower_end_at_least: 0.4, false_positives_per_1000_upper_end_at_most: 6, deciding_model: "n3" },
  passed: false,
  failures: [{ limit: "precision", met: false, sentence: "First limit sentence from the API." }, { limit: "false_positives", met: false, sentence: "Second limit sentence from the API." }],
  methods: [method("n3", "N3", "evaluated_not_adopted", 300), method("a0", "A0", "historical_research_baseline", 280), method("amount_rule", "Amount rule", "comparison_rule", 50)],
} };
const NOT_STARTED = { ...fixtures.session, status: "not_started", expires_at: null, current_run: null, earlier_runs: [], can_start_again: false };
const withRun = (changes: object) => ({ ...fixtures.session, current_run: { ...fixtures.session.current_run, ...changes } });
const RUN = fixtures.session.current_run.replay_id;

interface Prepared { session?: object; start?: { status: number; json: object; headers?: Record<string, string> }; evidence?: number; }

async function open(page: Page, { session = NOT_STARTED, start, evidence = 200 }: Prepared = {}) {
  const state = { session, start, evidence, starts: [] as (string | null)[], opened: 0 };
  await page.route("**/api/**", (route) => route.fulfill({ status: 404, json: { detail: "Not Found" } }));
  await page.route("**/api/evaluations/research-evidence", (route) => route.fulfill(
    state.evidence === 200 ? { json: EVIDENCE } : { status: state.evidence, json: { detail: "not ready" } }));
  await page.route("**/api/demo/session", (route) => route.fulfill({ json: state.session }));
  await page.route("**/api/demo/start", (route) => {
    state.starts.push(route.request().postData());
    if (!state.start) { state.session = fixtures.session; return route.fulfill({ json: fixtures.session }); }
    return route.fulfill(state.start);
  });
  await page.route(`**/api/demo/runs/${RUN}`, (route) => route.fulfill({ json: fixtures.session.current_run }));
  await page.route(`**/api/demo/runs/${RUN}/cases?**`, (route) => route.fulfill({ json: fixtures.cases }));
  await page.route("**/api/replays", (route) => { state.opened += 1; return route.fulfill({ status: 404, json: { detail: "replay not found" } }); });
  await page.goto("/lab");
  return state;
}

const hero = (page: Page) => page.getByRole("region", { name: /200 payments today/ });
const action = (page: Page, name: string) => hero(page).locator(".lead").getByRole("button", { name });

test("the first section says what the product does, labels its example and never names the historical dataset", async ({ page }) => {
  await open(page);
  await expect(page.getByRole("heading", { level: 1 })).toHaveText(/200 payments today\. *Time to review two\./);
  await expect(hero(page).getByText("Synthetic demo: invented payments")).toBeVisible();
  await expect(hero(page).getByText(/^Example: the demo’s invented payments/)).toBeVisible();
  await expect(hero(page).locator(".through li")).toHaveCount(2);
  for (const id of ["entry-title", "preview-title", "lock-title"]) {
    expect(await page.locator(`section[aria-labelledby=${id}]`).innerText()).not.toMatch(/IEEE|LightGBM|fraud|historical/i);
  }
});

test("another capacity is a preview, and the practice session stays at two payments", async ({ page }) => {
  await open(page);
  for (const [share, places, word] of [["0.5%", 1, "one"], ["2%", 4, "four"], ["5%", 10, "ten"]] as const) {
    await hero(page).getByRole("radio", { name: new RegExp(`^${share.replace(".", "\\.")}`) }).check({ force: true });
    await expect(hero(page).locator(".through li")).toHaveCount(places);
    await expect(page.getByRole("heading", { level: 1 })).toContainText(`${word}.`);
    await expect(hero(page).getByText("Preview only. Practice stays at 1%.")).toBeVisible();
  }
  await expect(page.getByRole("contentinfo")).toContainText("Two payments are selected.");
});

test("the preview works with the arrow keys and holds no outcome", async ({ page }) => {
  await open(page);
  const tabs = page.getByRole("tablist", { name: "Preview" }).getByRole("tab");
  await tabs.first().focus();
  await page.keyboard.press("ArrowDown");
  await expect(tabs.nth(1)).toBeFocused();
  await expect(page.getByRole("tabpanel")).toContainText("Circle area is amount.");
  await page.keyboard.press("Control+Home");
  await expect(tabs.nth(1)).toHaveAttribute("aria-selected", "true");
  await page.keyboard.press("End");
  await expect(page.getByRole("tabpanel")).toContainText("This outcome is not in the page.");
  await expect(page.getByRole("tabpanel").getByRole("button", { name: "Make the decision" })).toBeEnabled();
});

test("a double click starts one review and opens it", async ({ page }) => {
  const state = await open(page);
  await action(page, "Start reviewing").dblclick();
  await expect(page).toHaveURL(/\/lab\/practice$/);
  expect(state.starts).toHaveLength(1);
});

test("a review in progress can be continued, and a finished one leads to its debrief", async ({ page }) => {
  const state = await open(page, { session: withRun({ decisions_recorded: 1, outcomes_revealed: 1 }) });
  await expect(hero(page).getByText("Run 1: 1 of 2 decisions saved.")).toBeVisible();
  await expect(page.getByRole("contentinfo")).toContainText("One payment is still waiting for you.");
  await expect(action(page, "Continue reviewing")).toBeEnabled();
  state.session = withRun({ state: "completed", decisions_recorded: 2, outcomes_revealed: 2,
    completion: { completed_at: "2026-12-27T08:30:00Z", audit_event_id: 9, audit_recorded_at: "2026-12-27T08:30:00Z" } });
  // Another tab finished it. Coming back to this one reads the session again.
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await expect(action(page, "Open your debrief")).toBeEnabled();
  await action(page, "Open your debrief").click();
  await expect(page).toHaveURL(/\/lab\/debrief$/);
  expect(state.starts).toHaveLength(0);
});

test("preparing, then ready", async ({ page }) => {
  // As the real API: a run that is being prepared has no cases yet.
  const preparing = withRun({ state: "preparing", cases: [], released_cases: 0, decisions_recorded: 0, outcomes_revealed: 0 });
  const state = await open(page, { start: { status: 202, json: preparing } });
  await action(page, "Start reviewing").click();
  await expect(action(page, "Preparing 200 payments")).toBeDisabled();
  await expect(page.getByRole("contentinfo")).toContainText("Two payments are selected. Neither is reviewed.");
  state.session = fixtures.session;
  await expect(page).toHaveURL(/\/lab\/practice$/);
});

test("an ended session says so and offers a new start", async ({ page }) => {
  await open(page, { session: { ...NOT_STARTED, status: "expired" } });
  await expect(hero(page).getByText(/Your earlier demo has ended/)).toBeVisible();
  await expect(action(page, "Start reviewing")).toBeEnabled();
});

for (const [code, status, words] of [
  ["demo_full", 503, "The demo is full right now"], ["too_many_starts", 429, "Too many demos were started"],
  ["run_limit_reached", 409, "used all five of its demo runs"],
] as const) {
  test(`a refused start is explained beside the button that was pressed: ${code}`, async ({ page }) => {
    await open(page, { start: { status, json: { detail: "no", code }, headers: { "Retry-After": "60" } } });
    const footer = page.getByRole("contentinfo");
    await footer.getByRole("button", { name: "Start reviewing" }).click();
    await expect(footer.getByRole("alert")).toContainText(words);
    await expect(page.getByRole("alert")).toHaveCount(1);
  });
}

test("a refusal in the preview is still seen after choosing another step", async ({ page }) => {
  await open(page);
  let refuse!: () => void;
  const held = new Promise<void>((resolve) => { refuse = resolve; });
  await page.route("**/api/demo/start", async (route) => { await held; await route.fulfill({ status: 503, json: { detail: "no", code: "demo_full" } }); });
  const tabs = page.getByRole("tab");
  await tabs.nth(2).click();
  await page.getByRole("button", { name: "Make the decision" }).click();
  await tabs.nth(0).click();
  refuse();
  await expect(page.getByRole("tabpanel").getByRole("alert")).toContainText("The demo is full right now");
});

test("a session read that answers late never replaces the review that was opened", async ({ page }) => {
  await open(page, { session: fixtures.session });
  await expect(action(page, "Continue reviewing")).toBeEnabled();
  let answer!: () => void;
  const held = new Promise<void>((resolve) => { answer = resolve; });
  await page.route("**/api/demo/session", async (route) => { await held; await route.fulfill({ json: NOT_STARTED }); });
  const asked = page.waitForRequest("**/api/demo/session");
  await page.evaluate(() => window.dispatchEvent(new Event("focus")));
  await asked;
  await action(page, "Continue reviewing").click();
  await expect(page.getByRole("heading", { name: "Review queue" })).toBeVisible();
  const answered = page.waitForResponse("**/api/demo/session");
  answer();
  await answered;
  await page.waitForTimeout(200);
  await expect(page.getByRole("heading", { name: "Review queue" })).toBeVisible();
});

test("the footer leads back to the top, and to the top of another screen", async ({ page }) => {
  await open(page);
  const menu = page.getByRole("contentinfo").getByRole("navigation", { name: "Main" });
  await menu.getByRole("link", { name: "Start" }).click();
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
  await expect(page.getByRole("heading", { level: 1 })).toBeFocused();
  await menu.getByRole("link", { name: "Research" }).click();
  expect(await page.evaluate(() => window.scrollY)).toBe(0);
});

test("without a demo server the page still explains itself and can try again", async ({ page }) => {
  await open(page);
  await page.route("**/api/demo/session", (route) => route.abort());
  await page.reload();
  await expect(hero(page).getByRole("alert")).toContainText("could not reach its server");
  await page.route("**/api/demo/session", (route) => route.fulfill({ json: NOT_STARTED }));
  await action(page, "Try again").click();
  await expect(action(page, "Start reviewing")).toBeEnabled();
});

test("the research figures and both failed limits come from the API", async ({ page }) => {
  await open(page);
  const research = page.locator("#research");
  await expect(research.getByRole("heading", { level: 2 })).toHaveText(/found six times as many labelled fraud cases as a simple rule\. It still failed our limits\./);
  await expect(research.locator(".data-label")).toContainText("Historical research");
  await expect(research).toContainText("12 days and 34,567 historical payments");
  await expect(research.locator(".found li").first()).toContainText("300 of 600");
  for (const sentence of ["First limit sentence from the API.", "Second limit sentence from the API."]) await expect(research.getByText(sentence)).toBeVisible();
  await expect(research.getByRole("img", { name: /^Limit 40%\. N3: 30\.0%, 95% interval 25\.0% to 35\.0%\. Not met\.$/ })).toBeVisible();
});

test("without the research answer no figure is shown, the failed result is still said, and it can be loaded again", async ({ page }) => {
  const state = await open(page, { evidence: 503 });
  const research = page.locator("#research");
  await expect(research.getByText(/could not be loaded from the server/)).toBeVisible();
  await expect(research).toContainText("N3 missed both limits, so it was not adopted.");
  await expect(research.locator(".found")).toHaveCount(0);
  state.evidence = 200;
  await research.getByRole("button", { name: "Load the results again" }).click();
  await expect(research.locator(".found li")).toHaveCount(3);
});

test("a prepared historical run opens only by its ID, and a missing one is explained", async ({ page }) => {
  const state = await open(page);
  const historical = page.locator("#historical");
  await expect(historical.getByLabel("Prepared replay ID")).toBeHidden();
  await historical.getByText("Open a prepared historical run").click();
  await expect(historical).toContainText("Nothing here is a live prediction.");
  await historical.getByLabel("Prepared replay ID").fill("no-such-run");
  await historical.getByRole("button", { name: "Open prepared run" }).click();
  await expect(historical.getByRole("alert")).toContainText("A public demo server has none.");
  expect(state.opened).toBe(1);
  await expect(page).toHaveURL(/\/lab$/);
});

for (const [width, height] of [[1440, 900], [768, 1024], [390, 844], [320, 720]] as const) {
  test(`fits at ${width} px in every preview, and its links are easy to press`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await open(page);
    await expect(page.locator(".found li")).toHaveCount(3);
    for (const tab of await page.getByRole("tab").all()) {
      await tab.click();
      expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(1);
    }
    if (width < 721) for (const link of await page.getByRole("navigation", { name: "On this page" }).getByRole("link").all()) {
      expect((await link.boundingBox())!.height).toBeGreaterThanOrEqual(44);
    }
  });
}

test("with reduced motion the final picture is there at once", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await open(page);
  await expect(hero(page).locator(".through li").first()).toBeVisible();
  expect(await page.evaluate(() => document.getAnimations().filter((item) => item.playState === "running").length)).toBe(0);
  const picture = () => page.locator(".weave canvas").first().evaluate((canvas: HTMLCanvasElement) => canvas.toDataURL());
  const first = await picture();
  await page.waitForTimeout(500);
  expect(await picture()).toBe(first);
});
