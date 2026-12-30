import { expect, test, type Page } from "@playwright/test";
import fixtures from "../src/test/demoFixtures.json" with { type: "json" };
import { demoDebrief, demoMissed, historicalCases, historicalDebrief, historicalMissed, historicalRun, historicalState, HISTORICAL_RUN } from "../src/test/debriefAnswers";

// Part 5.3: the debrief on prepared, invented API answers. The real demo journey is in demo_entry.spec.ts.

const RUN = fixtures.session.current_run.replay_id, A = fixtures.case.recommendation_id, B = fixtures.case2.recommendation_id;
const NOT_FOUND = { status: 404, json: { detail: "Not Found" } };
const at = "2026-12-29T08:30:00Z";
const title = (page: Page) => page.getByRole("heading", { level: 1 });
const parts = (page: Page) => page.getByRole("navigation", { name: "Debrief sections" });

/** A finished demo run. `failing` paths answer 500 until they are taken out of the set. */
async function demo(page: Page, { completed = true, failing = new Set<string>() } = {}) {
  const asked: string[] = [];
  const receipt = (id: string, first: number, action: string) => ({ recommendation_id: id, daily_rank: first === 11 ? 1 : 2,
    decision: { ...fixtures.decision, recommendation_id: id, action, reason: `Reason for record ${first}.`, audit_event_id: first }, reveal: { ...fixtures.reveal, recommendation_id: id, audit_event_id: first + 1 } });
  const run = completed ? { ...fixtures.session.current_run, state: "completed", decisions_recorded: 2, outcomes_revealed: 2,
    cases: [receipt(A, 11, "investigate"), receipt(B, 13, "dismiss")], completion: { completed_at: at, audit_event_id: 15, audit_recorded_at: at } } : { ...fixtures.session.current_run, decisions_recorded: 1, outcomes_revealed: 0 };
  await page.route("**/api/**", (route) => {
    const url = new URL(route.request().url()), path = url.pathname.replace("/api", "");
    asked.push(path);
    if ([...failing].some((part) => path.endsWith(part))) return route.fulfill({ status: 500, json: { detail: "failed" } });
    if (path === "/demo/session") return route.fulfill({ json: { ...fixtures.session, can_start_again: completed, current_run: run } });
    if (path === `/demo/runs/${RUN}`) return route.fulfill({ json: run });
    if (path === `/demo/runs/${RUN}/debrief`) return completed ? route.fulfill({ json: demoDebrief(RUN, [A, B]) }) : route.fulfill({ status: 409, json: { detail: "Complete the demo first.", code: "debrief_not_ready" } });
    if (path === `/demo/runs/${RUN}/missed-cases`) return route.fulfill({ json: demoMissed(RUN, Number(url.searchParams.get("limit")), Number(url.searchParams.get("offset"))) });
    if (path === `/demo/runs/${RUN}/cases`) return route.fulfill({ json: { ...fixtures.cases, items: fixtures.cases.items.map((item) => ({ ...item, decision_saved: true, outcome_revealed: true })) } });
    const [, id, what] = path.match(/\/cases\/([^/]+)(?:\/(.+))?$/) ?? [];
    if (id && !what) return route.fulfill({ json: id === A ? fixtures.case : fixtures.case2 });
    if (what === "investigation") return route.fulfill({ json: { ...fixtures.investigation, recommendation_id: id } });
    if (what === "workflow-state") { const one = run.cases.find((item) => item.recommendation_id === id)!; return route.fulfill({ json: { replay_id: RUN, recommendation_id: id, decision: one.decision, reveal: one.reveal } }); }
    if (what === "revealed-outcome") return route.fulfill({ json: { ...fixtures.reveal, recommendation_id: id } });
    return route.fulfill(NOT_FOUND);
  });
  await page.goto("/lab");
  await page.locator(".lead").getByRole("button", { name: completed ? "Open your debrief" : "Continue reviewing" }).click();
  if (!completed) await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Debrief" }).click();
  return asked;
}

async function historical(page: Page) {
  const cases = historicalCases(fixtures.case as never), asked: string[] = [];
  await page.route("**/api/**", (route) => {
    const url = new URL(route.request().url()), path = url.pathname.replace("/api", ""), limit = Number(url.searchParams.get("limit")), offset = Number(url.searchParams.get("offset"));
    asked.push(path + url.search);
    if (path === "/replays") return route.fulfill({ json: historicalRun() });
    if (path === `/replays/${HISTORICAL_RUN}/debrief`) return route.fulfill({ json: historicalDebrief });
    if (path === `/replays/${HISTORICAL_RUN}/missed-cases`) return route.fulfill({ json: historicalMissed(limit, offset) });
    if (path === "/cases") return route.fulfill({ json: { replay_id: HISTORICAL_RUN, playback_cursor: 4000, total: cases.length, limit, offset, items: cases.slice(offset, offset + limit) } });
    const [, index, what] = path.match(/^\/cases\/case-(\d+)(?:\/(.+))?$/) ?? [];
    if (index && !what) return route.fulfill({ json: cases[Number(index)] });
    if (what === "workflow-state") return route.fulfill({ json: historicalState(Number(index)) });
    if (what === "revealed-outcome") return route.fulfill({ json: { ...historicalState(Number(index)).reveal, historical_outcome: Number(index) % 2 ? 0 : 1 } });
    return route.fulfill(NOT_FOUND);
  });
  await page.goto("/lab");
  const input = page.getByLabel(/prepared replay id/i);
  await expect(page.getByRole("button", { name: "Checking…" })).toHaveCount(0);
  if (!(await input.isVisible())) await page.getByText("Open a prepared historical run").click();
  await input.fill(HISTORICAL_RUN);
  await page.getByRole("button", { name: "Open prepared run" }).click();
  return asked;
}

test("a finished demo shows every payment in its place, and each capacity gives the server's own counts", async ({ page }) => {
  await demo(page);
  await expect(title(page)).toHaveText("2 reviewed. 1 problem found, 3 missed.");
  await expect(page.locator(".squares i[data-rank]")).toHaveCount(200);
  const kinds = async () => Object.fromEntries(await Promise.all(["found", "unnecessary", "missed"].map(async (kind) => [kind, await page.locator(`.squares i[data-k=${kind}]`).count()])));
  for (const budget of demoDebrief(RUN, [A, B]).budgets) {
    await page.locator(".cap-pick label", { hasText: new RegExp(`^${Number(budget.budget) * 100}%`) }).click();
    expect(await kinds()).toEqual({ found: budget.found, unnecessary: budget.unnecessary, missed: budget.missed });
    await expect(page.locator(".tri dd")).toHaveText([budget.found, budget.unnecessary, budget.missed].map(String));
  }
  await expect(page.locator("#capacity .say")).toContainText("Your finished review does not change.");
  for (const word of ["IEEE", "LightGBM", "fraud", "historical"]) await expect(page.locator("body")).not.toContainText(word, { ignoreCase: false });
});

test("the capacity is chosen with the arrow keys, and a square says its rank", async ({ page }) => {
  await demo(page);
  await page.getByRole("radio", { name: /^1%/ }).focus();
  await page.keyboard.press("ArrowRight");
  await expect(page.getByRole("radio", { name: /^2%/ })).toBeChecked();
  await page.locator('.squares [data-rank="9"]').hover();
  await expect(page.locator(".peek")).toHaveText("Rank 9: not reviewed, invented problem.");
});

test("the record keeps both reasons in order, and a missed payment opens its facts", async ({ page }) => {
  await demo(page);
  await expect(page.locator(".log b")).toHaveText(["Investigate recorded", "Outcome revealed", "Dismiss recorded", "Outcome revealed", "Review finished"]);
  await expect(page.locator(".log blockquote")).toHaveText(["Reason for record 11.", "Reason for record 13."]);
  const missed = page.locator(".case-list details").first();
  await missed.locator("summary").click();
  await expect(missed.getByText("Billing region")).toBeVisible();
  await expect(missed.getByRole("button", { name: "Copy formula hash" })).toBeVisible();
});

test("a finished payment opens read-only and leads back to the debrief", async ({ page }) => {
  await demo(page);
  await page.getByRole("button", { name: /^Open case/ }).nth(1).click();
  await expect(page).toHaveURL(/\/lab\/practice$/);
  await expect(page.getByRole("group", { name: "Recorded decision" })).toBeVisible();
  await expect(page.getByRole("button", { name: /record decision|^reveal|finish the review/i })).toHaveCount(0);
  await page.getByRole("link", { name: "Back to the debrief" }).click();
  await expect(title(page)).toHaveText("2 reviewed. 1 problem found, 3 missed.");
});

test("before the review ends nothing of the outcomes is asked for", async ({ page }) => {
  const asked = await demo(page, { completed: false });
  await expect(title(page)).toHaveText("The debrief opens when the review is finished");
  await expect(title(page)).toBeFocused();
  await expect(page.locator(".so-far dd")).toHaveText(["2", "1 of 2", "0 of 2"]);
  expect(asked.filter((path) => /debrief|missed|outcome/.test(path))).toEqual([]);
  await page.locator(".closed").getByRole("link", { name: "Continue reviewing" }).click();
  await expect(page).toHaveURL(/\/lab\/practice$/);
});

test("each part says when it did not load and can be asked for again", async ({ page }) => {
  const failing = new Set(["/debrief", "/missed-cases"]);
  await demo(page, { failing });
  await expect(title(page)).toHaveText("The debrief did not load");
  failing.delete("/debrief");
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(title(page)).toHaveText("2 reviewed. 1 problem found, 3 missed.");
  await expect(page.locator("#cases")).toContainText("The missed cases did not load.");
  failing.clear();
  await page.locator("#cases").getByRole("button", { name: "Try again" }).click();
  await expect(page.locator(".case-list details")).toHaveCount(3);
});

test("a run with thousands of payments is drawn from its totals, and its missed cases come in pages", async ({ page }) => {
  const asked = await historical(page);
  await expect(title(page)).toHaveText("40 selected, 12 decided. 15 labelled frauds found, 85 missed.");
  await expect(page.locator(".split [data-k=found]").first()).toHaveCSS("color", "rgb(255, 255, 255)");
  await expect(page.locator(".squares")).toHaveCount(0);
  // Both bars share one scale: the widest total at any capacity, 200 reviews here.
  const share = (row: number, kind: string) => page.locator(".split .track").nth(row).evaluate((track, k) => track.querySelector(`[data-k=${k}]`)!.getBoundingClientRect().width / track.getBoundingClientRect().width, kind);
  expect(await share(1, "missed")).toBeCloseTo(85 / 200, 2);
  await page.locator(".cap-pick label", { hasText: /^5%/ }).click();
  await expect.poll(() => share(0, "unnecessary")).toBeCloseTo(152 / 200, 2);
  await expect(page.locator(".case-list details")).toHaveCount(20);
  const pages = page.getByRole("navigation", { name: "Pages of missed cases" });
  await pages.getByRole("button", { name: "Next" }).click();
  await expect(pages).toContainText("21 to 40 of 85");
  await expect(page.locator(".case-list details").first()).toContainText("$140.00");
  expect(asked.filter((path) => path.includes("missed-cases")).every((path) => path.includes("limit=20"))).toBe(true);
  expect(await page.evaluate(() => document.querySelectorAll("*").length)).toBeLessThan(1500);
  await expect(page.locator(".data-label")).toContainText("a research baseline that did not meet the acceptance limits");
});

test("the examples and the saved decisions of a historical run are named as what they are", async ({ page }) => {
  await historical(page);
  await expect(page.locator("#cases")).toContainText("3 of 15, as examples");
  await expect(page.locator("#cases")).toContainText("28 selected payments have no decision.");
  await expect(page.locator(".log").first().locator("blockquote")).toHaveCount(10);
  await expect(page.locator(".log").first()).toContainText("Recorded in the dataset as: fraud");
  await page.getByRole("button", { name: /^Open case/ }).nth(3).click();
  await expect(page.locator(".queue li[data-on] button")).toHaveAttribute("data-transaction", "7003");
  await expect(page.locator(".play")).toHaveCount(0);
});

for (const [width, height] of [[1440, 900], [1180, 760], [720, 450], [390, 844], [320, 640]]) {
  test(`fits at ${width} px, and a section link never hides its title`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await page.emulateMedia({ reducedMotion: "reduce" });
    await demo(page);
    await expect(page.locator(".squares")).toBeVisible();
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1);
    for (const [name, id] of [["Cases", "cases-title"], ["Decision history", "decisions-title"], ["Audit evidence", "audit-title"]]) {
      await parts(page).getByRole("link", { name }).click();
      await page.waitForTimeout(120);
      const [bar, heading] = await Promise.all([parts(page).boundingBox(), page.locator(`#${id}`).boundingBox()]);
      expect(heading!.y).toBeGreaterThanOrEqual(bar!.y + bar!.height - 1);
      expect(heading!.y).toBeLessThan(height);
    }
  });
}
