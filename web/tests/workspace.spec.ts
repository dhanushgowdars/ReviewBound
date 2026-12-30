import { expect, test, type Page, type Route } from "@playwright/test";
import fixtures from "../src/test/demoFixtures.json" with { type: "json" };

// Part 5.2: the investigation workspace on prepared API answers. The same journey on the real API is in demo_entry.spec.ts.

const RUN = fixtures.session.current_run.replay_id, A = fixtures.case.recommendation_id, B = fixtures.case2.recommendation_id;
const [NUMBER_A, NUMBER_B] = [fixtures.case, fixtures.case2].map((item) => String(item.transaction_id));
const item = (page: Page, transaction: string) => page.locator(`.queue button[data-transaction="${transaction}"]`);
const sheet = (page: Page) => page.locator(".sheet");
const reason = (page: Page) => page.getByLabel("Reason");
const sections = (page: Page) => page.getByRole("navigation", { name: "Evidence sections" });
const NOT_FOUND = { status: 404, json: { detail: "Not Found" } };

/** A small demo server: it keeps decisions and reveals, and it never gives an outcome before its reveal. */
async function demo(page: Page, change: { investigation?: (route: Route, id: string) => unknown } = {}) {
  const state = { asked: [] as string[], saved: {} as Record<string, object>, revealed: {} as Record<string, object>, sent: [] as { body: string | null; key: string | undefined }[], lose: 0 };
  await page.route("**/api/**", async (route) => {
    const request = route.request(), url = new URL(request.url()), path = url.pathname.replace("/api", "");
    state.asked.push(`${request.method()} ${path}`);
    if (path === "/demo/session") return route.fulfill({ json: { ...fixtures.session, current_run: run() } });
    if (path === `/demo/runs/${RUN}`) return route.fulfill({ json: run() });
    if (path === `/demo/runs/${RUN}/cases`) return route.fulfill({ json: { ...fixtures.cases, items: fixtures.cases.items.map((entry) => ({ ...entry,
      decision_saved: entry.recommendation_id in state.saved, outcome_revealed: entry.recommendation_id in state.revealed })) } });
    if (path === `/demo/runs/${RUN}/next-case`) {
      const waiting = [A, B].filter((id) => !(id in state.saved)), after = url.searchParams.get("after");
      const next = waiting.find((id) => id !== after) ?? null;
      return route.fulfill({ json: { replay_id: RUN, recommendation_id: next, queue_position: next ? [A, B].indexOf(next) + 1 : null, released_cases: 2, undecided_cases: waiting.length, none_left: waiting.length === 0 } });
    }
    const [, id, what] = path.match(/\/cases\/([^/]+)(?:\/(.+))?$/) ?? [];
    if (!id) return route.fulfill(NOT_FOUND);
    if (!what) return route.fulfill({ json: id === A ? fixtures.case : fixtures.case2 });
    if (what === "workflow-state") return route.fulfill({ json: { replay_id: RUN, recommendation_id: id, decision: state.saved[id] ?? null, reveal: state.revealed[id] ?? null } });
    if (what === "investigation") return change.investigation ? change.investigation(route, id) : route.fulfill({ json: { ...fixtures.investigation, recommendation_id: id } });
    if (what === "decisions") {
      const body = request.postData();
      state.sent.push({ body, key: request.headers()["idempotency-key"] });
      if (state.lose > 0) { state.lose -= 1; return route.abort("failed"); }
      state.saved[id] = { ...fixtures.decision, recommendation_id: id, ...JSON.parse(body!) };
      return route.fulfill({ json: state.saved[id] });
    }
    if (what === "reveal" || what === "revealed-outcome") {
      if (!(id in state.saved)) return route.fulfill({ status: 409, json: { detail: "decision required" } });
      if (what === "reveal") state.revealed[id] = { ...fixtures.reveal, recommendation_id: id };
      return route.fulfill({ json: { ...fixtures.reveal, recommendation_id: id } });
    }
    return route.fulfill(NOT_FOUND);
  });
  const run = () => ({ ...fixtures.session.current_run, decisions_recorded: Object.keys(state.saved).length, outcomes_revealed: Object.keys(state.revealed).length,
    state: Object.keys(state.saved).length === 2 ? "ready_to_complete" : fixtures.session.current_run.state });
  await page.goto("/lab");
  await page.locator(".lead").getByRole("button", { name: "Continue reviewing" }).click();
  await expect(sheet(page)).toHaveAttribute("data-transaction", NUMBER_A);
  await expect(reason(page)).toBeEnabled();
  return state;
}

test("the first waiting payment opens by itself, and its outcome is not asked for before the reveal", async ({ page }) => {
  const state = await demo(page);
  await expect(page.getByText("Outcome sealed")).toBeVisible();
  await page.keyboard.press("2");
  await reason(page).fill("The amount is far above this card’s usual.");
  await page.getByRole("button", { name: "Record decision" }).click();
  await expect(page.getByRole("group", { name: "Recorded decision" })).toContainText("Investigate");
  await expect(page.getByText("Ready to reveal")).toBeVisible();
  expect(state.asked.filter((line) => /reveal|outcome|missed/.test(line))).toEqual([]);
  await page.getByRole("button", { name: "Reveal the outcome" }).click();
  await expect(page.locator(".outcome .told")).toContainText("Invented outcome");
  expect(state.asked.filter((line) => line.startsWith("POST") && line.endsWith("/reveal"))).toHaveLength(1);
  await page.locator(".dock .next").click();
  await expect(sheet(page)).toHaveAttribute("data-transaction", NUMBER_B);
  await expect(page.getByText("Outcome sealed")).toBeVisible();
  await expect(reason(page)).toHaveValue("");
});

test("a lost answer is checked first, then the same decision is sent again with the same key", async ({ page }) => {
  const state = await demo(page);
  state.lose = 1;
  await page.keyboard.press("3");
  await reason(page).fill("  Needs a second look.  ");
  await page.getByRole("button", { name: "Record decision" }).dblclick();
  await expect(page.getByText("Not sure it was recorded")).toBeVisible();
  await expect(reason(page)).toBeDisabled();
  await page.getByRole("button", { name: "Check what is saved" }).click();
  await expect(page.getByText("It was not recorded")).toBeVisible();
  await page.getByRole("button", { name: "Send the same decision again" }).click();
  await expect(page.getByRole("group", { name: "Recorded decision" })).toContainText("Escalate");
  expect(state.sent).toHaveLength(2);
  expect(state.sent[1]).toEqual(state.sent[0]);
  expect(JSON.parse(state.sent[0].body!)).toEqual({ action: "escalate", reason: "Needs a second look." });
});

test("another payment starts at the top, and an unsaved choice and reason wait for the way back", async ({ page }) => {
  await demo(page);
  await page.keyboard.press("1");
  await reason(page).fill("Half written");
  await sections(page).getByRole("link", { name: "Audit" }).click();
  await expect.poll(() => sheet(page).evaluate((node) => node.scrollTop)).toBeGreaterThan(300);
  await expect(sections(page).getByRole("link", { name: "Audit" })).toHaveAttribute("aria-current", /.+/);
  await item(page, NUMBER_B).click();
  await expect(sheet(page)).toHaveAttribute("data-transaction", NUMBER_B);
  expect(await sheet(page).evaluate((node) => node.scrollTop)).toBe(0);
  await expect(sections(page).getByRole("link", { name: "Overview" })).toHaveAttribute("aria-current", /.+/);
  await expect(reason(page)).toHaveValue("");
  await page.reload();
  await expect(sheet(page)).toHaveAttribute("data-transaction", NUMBER_B);
  await item(page, NUMBER_A).click();
  await expect(reason(page)).toHaveValue("Half written");
  await expect(page.getByRole("radio", { name: "Dismiss" })).toBeChecked();
});

test("a failed record check is said, opened and does not stop the decision", async ({ page }) => {
  const checks = fixtures.investigation.checks.map((check, index) => (index === 1 ? { ...check, passed: false, detail: "Prepared failure for this test." } : check));
  await demo(page, { investigation: (route, id) => route.fulfill({ json: { ...fixtures.investigation, recommendation_id: id, checks, consistent: false } }) });
  await expect(page.locator("#audit").getByRole("alert")).toContainText("Parts of this record disagree");
  await expect(page.getByText("Prepared failure for this test.")).toBeVisible();
  await expect(page.locator("#audit")).toContainText(`${checks.length - 1} of ${checks.length} record checks passed`);
  await expect(reason(page)).toBeEnabled();
});

test("when the behaviour and the checks do not load, the rest works and they can be asked for again", async ({ page }) => {
  let broken = true;
  await demo(page, { investigation: (route, id) => route.fulfill(broken ? { status: 503, json: { detail: "x" } } : { json: { ...fixtures.investigation, recommendation_id: id } }) });
  const lost = page.locator("#behaviour").getByRole("alert");
  await expect(lost).toBeVisible();
  await expect(page.locator("#facts [data-field=TransactionAmt]")).toContainText("₹24,999");
  await page.keyboard.press("1");
  await reason(page).fill("The facts are enough here.");
  await page.getByRole("button", { name: "Record decision" }).click();
  await expect(page.getByRole("group", { name: "Recorded decision" })).toBeVisible();
  broken = false;
  await lost.getByRole("button", { name: "Try again" }).click();
  await expect(lost).toHaveCount(0);
  await expect(page.locator("#audit")).toContainText("record checks passed");
});

test("both side panels fold, are remembered, and the evidence takes their room", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 900 });
  await demo(page);
  await reason(page).fill("Kept while folded");
  const width = async () => (await sheet(page).boundingBox())!.width, before = await width();
  await page.getByRole("button", { name: "Collapse the queue" }).click();
  await page.getByRole("button", { name: "Collapse the decision panel" }).click();
  await expect.poll(width).toBeGreaterThan(before + 300);
  await expect(item(page, NUMBER_B)).toHaveAccessibleName(/₹68,500, rank 2, needs a decision/);
  await page.reload();
  await expect(page.getByRole("button", { name: "Expand the queue" })).toBeVisible();
  await page.getByRole("button", { name: /expand the decision panel/i }).click();
  await expect(page.getByRole("button", { name: "Collapse the decision panel" })).toBeFocused();
  await expect(reason(page)).toHaveValue("Kept while folded");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: /expand the decision panel/i })).toBeFocused();
});

test("the keys can be turned off, and then they do nothing", async ({ page }) => {
  await demo(page);
  await page.keyboard.press("j");
  await expect(sheet(page)).toHaveAttribute("data-transaction", NUMBER_B);
  await page.keyboard.press("k");
  await expect(sheet(page)).toHaveAttribute("data-transaction", NUMBER_A);
  await expect(reason(page)).toBeEnabled();
  await reason(page).fill("jk123");
  await expect(sheet(page)).toHaveAttribute("data-transaction", NUMBER_A);
  await page.getByRole("switch", { name: "Keyboard shortcuts" }).click();
  await page.reload();
  await expect(reason(page)).toHaveValue("jk123");
  await expect(page.getByRole("switch", { name: "Keyboard shortcuts" })).not.toBeChecked();
  await page.locator("body").press("2");
  await page.locator("body").press("j");
  await expect(page.getByRole("radio", { name: "Investigate" })).not.toBeChecked();
  await expect(sheet(page)).toHaveAttribute("data-transaction", NUMBER_A);
});

test("the score reads as a drawing or as bars, and both come to the same total", async ({ page }) => {
  await demo(page);
  const analysis = page.locator("#analysis"), total = String(fixtures.case.risk_score);
  await expect(analysis).toContainText(total);
  await expect(analysis).toContainText(/not a trained model/i);
  const bars = analysis.getByRole("button", { name: "Bar chart" });
  await bars.click();
  await expect(bars).toHaveAttribute("aria-pressed", "true");
  await expect(analysis).toContainText(total);
  await expect(analysis.locator("[data-kind=up], [data-kind=down]").first()).toBeVisible();
  expect(await page.locator(".desk").innerText()).not.toMatch(/IEEE|LightGBM|fraud|historical/i);
});

for (const [name, width, height] of [["a phone", 390, 844], ["320 px", 320, 640], ["200% zoom", 720, 450]] as const) {
  test(`on ${name} the parts follow each other and the decision is one press away`, async ({ page }) => {
    await page.setViewportSize({ width, height });
    await demo(page);
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(1);
    // The floating button waits for the case, so it covers neither the queue nor the section links.
    // Opening the first case may still be moving the page, so this asks until it holds.
    await expect(async () => { await page.evaluate(() => scrollTo(0, 0)); await expect(page.locator(".jump")).toBeHidden({ timeout: 700 }); }).toPass({ timeout: 8000 });
    await item(page, NUMBER_B).click();
    await expect(page.locator(".sheet h1")).toBeInViewport();
    await page.getByRole("link", { name: "Go to the decision" }).click();
    await expect(page.locator("#dock-title")).toBeInViewport();
    await expect(page.locator(".decide label").first()).toBeInViewport();
    expect((await page.locator(".decide label").first().boundingBox())!.height).toBeGreaterThanOrEqual(44);
  });
}

test("with reduced motion nothing in the workspace keeps moving", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await demo(page);
  await page.waitForTimeout(400);
  expect(await page.evaluate(() => document.getAnimations().filter((one) => one.playState === "running").length)).toBe(0);
});

// The historical replay on prepared, invented answers. It checks the wording and the paging, not the dataset or the model.
const REPLAY = "00000000-0000-4000-8000-0000000000aa";
const historicalCase = (index: number) => ({
  ...fixtures.case, replay_id: REPLAY, recommendation_id: `case-${index}`, transaction_id: 5000 + index, event_ordinal: index + 1,
  transaction_dt: 102 * 86400 + index * 60, relative_day: 102, daily_rank: index + 1, daily_capacity: 12, risk_score: 0.9 - index / 100,
  risk_score_interpretation: "uncalibrated risk score", selection_reason: "Prepared selection sentence.", explanation: null, attached_explanation_version: null,
  permitted_facts: { ...fixtures.case.permitted_facts, TransactionAmt: 40 + index, ProductCD: "W", card1: "1000" }, missing_fields: [],
  context: "IEEE-CIS historical replay", decision_saved: index < 11, outcome_revealed: false,
});

type Hold = (path: string, offset: number) => Promise<void> | void;
async function historical(page: Page, done = false, hold: Hold = () => {}) {
  const state = { cursor: 100, lose: false, advances: 0, queueFails: false, completed: false }, all = Array.from({ length: 12 }, (_, index) => historicalCase(index));
  const replay = () => ({ replay_id: REPLAY, replay_key: "prepared", replay_kind: "smoke", declared_start_day: 102, declared_end_day: 103, expected_day_count: 2,
    expected_event_count: 200, expected_scored_row_count: 200, intake_sealed: true, playback_cursor: state.cursor, replay_state: state.completed ? "completed" : "active", context: "IEEE-CIS historical replay" });
  await page.route("**/api/**", async (route) => {
    const url = new URL(route.request().url()), path = url.pathname.replace("/api", "");
    await hold(path, Number(url.searchParams.get("offset")));
    if (path === "/replays") return route.fulfill({ json: replay() });
    if (path === `/replays/${REPLAY}/advance`) {
      state.advances += 1; state.cursor += 1;
      if (state.lose) { state.lose = false; return route.abort("failed"); }
      return route.fulfill({ json: replay() });
    }
    if (path === "/cases/next-undecided") return route.fulfill({ json: { replay_id: REPLAY, recommendation_id: done ? null : "case-11", queue_position: done ? null : 12, released_cases: 12, undecided_cases: done ? 0 : 1, none_left: done } });
    if (path === "/cases" && state.queueFails) return route.fulfill({ status: 500, json: { detail: "failed" } });
    if (path === "/cases") { const offset = Number(url.searchParams.get("offset")); return route.fulfill({ json: { replay_id: REPLAY, playback_cursor: state.cursor, total: 12, limit: 10, offset, items: all.slice(offset, offset + 10) } }); }
    const [, index, what] = path.match(/^\/cases\/case-(\d+)(?:\/(.+))?$/) ?? [];
    if (index && !what) return route.fulfill({ json: all[Number(index)] });
    if (what === "decisions") return route.fulfill({ status: 409, json: { detail: "refused" } });
    if (what === "workflow-state") return route.fulfill({ json: { replay_id: REPLAY, recommendation_id: `case-${index}`, decision: null, reveal: null } });
    return route.fulfill(NOT_FOUND);
  });
  await page.goto("/lab");
  const input = page.getByLabel(/prepared replay id/i);
  await expect(page.getByRole("button", { name: "Checking…" })).toHaveCount(0);
  if (!(await input.isVisible())) await page.getByText("Open a prepared historical run").click();
  await input.fill(REPLAY);
  await page.getByRole("button", { name: "Open prepared run" }).click();
  await expect(page.getByRole("heading", { name: "Review queue" })).toBeVisible();
  return state;
}

test("a historical run opens its next waiting payment on the page where it is", async ({ page }) => {
  await historical(page);
  await expect(sheet(page)).toHaveAttribute("data-transaction", "5011");
  await expect(item(page, "5011")).toHaveAttribute("aria-pressed", "true");
  await expect(page.locator(".pages")).toContainText("11 to 12 of 12");
  await expect(item(page, "5000")).toHaveCount(0);
});

test("on a phone a long queue folds to the open payment, and opens again", async ({ page }) => {
  await page.setViewportSize({ width: 320, height: 640 });
  await historical(page);
  const rows = page.locator(".queue button[data-transaction]:visible");
  await page.getByRole("button", { name: "Previous page" }).click();
  await expect(rows).toHaveCount(10);
  await item(page, "5003").click();
  await expect(rows).toHaveCount(1);
  await expect(rows).toHaveAttribute("data-transaction", "5003");
  await page.getByRole("button", { name: "Show all 10 payments of this page" }).click();
  await expect(rows).toHaveCount(10);
  await page.getByRole("button", { name: "Show only the open payment" }).click();
  await expect(rows).toHaveCount(1);
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1);
});

test("a run without explanations says so, and shows a ranking score, never points or a chance", async ({ page }) => {
  await historical(page);
  await expect(page.locator("#analysis")).toContainText("No saved explanation for this run");
  await expect(page.locator("#analysis svg.steps, #analysis svg.flow")).toHaveCount(0);
  await expect(sheet(page)).toContainText("Ranking score");
  await expect(sheet(page).locator(".top")).toContainText("0.790");
  await expect(page.getByRole("note", { name: "Data on this page" })).toContainText("did not meet the acceptance limits");
  expect(await sheet(page).innerText()).not.toMatch(/\bpoints\b|invented|\d%/i);
});

test("an unknown playback result is read back, and the payment is not played twice", async ({ page }) => {
  const state = await historical(page);
  state.lose = true;
  await page.getByRole("button", { name: "Play the next payment" }).click();
  await page.getByRole("button", { name: "Check the position again" }).click();
  await expect(page.locator(".play")).toContainText("101 of 200 payments played");
  expect(state.advances).toBe(1);
});

test("when every released payment is decided, the page says how more arrive", async ({ page }) => {
  await historical(page, true);
  await expect(page.locator(".sheet h1")).toHaveText("Every payment here is decided");
  await expect(sheet(page)).toContainText("Play the run on to release the next day");
  await expect(page.getByRole("button", { name: /next to decide/i })).toHaveCount(0);
});

/** An answer that waits until the test lets it go. */
function gate() {
  let open = () => {};
  const wait = new Promise<void>((done) => { open = done; });
  return { wait, open: () => open() };
}

test("asking for the page that is already on its way does not leave the queue loading", async ({ page }) => {
  const second = gate();
  await historical(page, false, (path, offset) => (path === "/cases" && offset === 10 ? second.wait : undefined));
  await expect(sheet(page)).toHaveAttribute("data-transaction", "5011");
  await expect(page.locator(".pages")).toContainText("1 to 10 of 12");
  await page.getByRole("button", { name: "Next page" }).click();
  second.open();
  await expect(page.locator(".pages")).toContainText("11 to 12 of 12");
  await expect(page.getByRole("button", { name: "Refresh the queue" })).toBeEnabled();
});

test("a late first payment does not move a person away from the page they chose", async ({ page }) => {
  const first = gate();
  await historical(page, false, (path) => (path === "/cases/next-undecided" ? first.wait : undefined));
  await page.getByRole("button", { name: "Next page" }).click();
  await expect(page.locator(".pages")).toContainText("11 to 12 of 12");
  await page.getByRole("button", { name: "Previous page" }).click();
  await expect(item(page, "5000")).toBeVisible();
  first.open();
  await expect(page.getByRole("button", { name: /next to decide/i })).toBeVisible();
  await expect(page.locator(".pages")).toContainText("1 to 10 of 12");
  await expect(page.locator(".queue button[aria-pressed=true]")).toHaveCount(0);
});

test("the day squares never show a place on another page as undecided", async ({ page }) => {
  await historical(page);
  await expect(page.locator(".pages")).toContainText("11 to 12 of 12");
  await expect(page.locator(".places i[data-else]")).toHaveCount(10);
  await expect(page.locator(".places")).toContainText("Outlined ones are on another page");
});

test("a folded queue still says that it could not be read", async ({ page }) => {
  const state = await historical(page);
  await expect(sheet(page)).toHaveAttribute("data-transaction", "5011");
  state.queueFails = true;
  await page.getByRole("button", { name: "Refresh the queue" }).click();
  await expect(page.locator(".queue .problem")).toBeVisible();
  await page.getByRole("button", { name: "Collapse the queue" }).click();
  await expect(page.locator(".queue .problem")).toBeHidden();
  await page.locator(".fold-problem").click();
  state.queueFails = false;
  await page.getByRole("button", { name: "Load the queue again" }).click();
  await expect(page.locator(".queue .problem")).toHaveCount(0);
});

test("a review that ended in another tab is said after the check, and the form does not go in circles", async ({ page }) => {
  const state = await historical(page);
  await expect(reason(page)).toBeEnabled();
  state.completed = true;
  await page.keyboard.press("1");
  await reason(page).fill("Looks usual.");
  await page.getByRole("button", { name: "Record decision" }).click();
  await expect(page.getByText("The server did not accept it")).toBeVisible();
  await page.getByRole("button", { name: "Check what is saved" }).click();
  await expect(page.locator("#reason")).toHaveCount(0);
  await expect(page.getByRole("link", { name: /debrief/i }).first()).toBeVisible();
});
