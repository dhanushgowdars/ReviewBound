import { mkdirSync } from "node:fs";
import { join } from "node:path";
import { expect, test, type Browser, type BrowserContext, type Page } from "@playwright/test";

// Step 1 part C: the whole demo journey on the real API, started by `scripts/local_app.py demo`.
// Every value on screen is invented. Screenshots go to REVIEWBOUND_DEMO_SCREENSHOTS for CI.

const screens = process.env.REVIEWBOUND_DEMO_SCREENSHOTS ?? "node_modules/.cache/demo-screens";
mkdirSync(screens, { recursive: true });
const CONTEXT = "Synthetic demo: invented payments";

async function shot(page: Page, name: string) {
  await page.screenshot({ path: join(screens, `${name}.png`), fullPage: true });
}

/** The start page offers the same action in its header, its first section and its footer. */
const entryButton = (page: Page, name: string) => page.locator(".lead").getByRole("button", { name });
/** Its demo parts. The research section below them is labelled historical. */
const DEMO_PARTS = ".hero, .preview, .lock";

/** No demo view names the public dataset, its model, or fraud. */
async function expectSyntheticWording(page: Page, parts = "body") {
  await expect(page.locator(".context-badge", { hasText: CONTEXT }).first()).toBeVisible();
  const text = (await page.locator(parts).allInnerTexts()).join("\n");
  expect(text).not.toMatch(/IEEE|LightGBM|fraud|historical/i);
}

async function session(context: BrowserContext, page: Page) {
  const answer = await context.request.get(new URL("/api/demo/session", page.url()).toString());
  expect(answer.ok()).toBe(true);
  return answer.json() as Promise<{
    status: string; can_start_again: boolean;
    current_run: { replay_id: string; run_number: number; state: string } | null;
    earlier_runs: unknown[];
  }>;
}

async function startDemo(page: Page) {
  await page.goto("/");
  await entryButton(page, "Start reviewing").click();
  await expect(page.getByRole("heading", { name: "Review queue" })).toBeVisible();
}

const queueItems = (page: Page) => page.locator(".queue button[data-transaction]");
const caseHeading = (page: Page) => page.locator(".sheet h1");
const receipt = (page: Page) => page.getByRole("group", { name: "Recorded decision" });
const outcome = (page: Page) => page.locator(".outcome .told");

/** Opens a payment from the queue and waits for its own evidence. */
async function openItem(page: Page, index: number) {
  const item = queueItems(page).nth(index), transaction = await item.getAttribute("data-transaction");
  await item.click();
  await expect(page.locator(".sheet")).toHaveAttribute("data-transaction", transaction!);
  return transaction!;
}

async function noSidewaysScroll(page: Page) {
  const overflow = await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
  expect(overflow).toBeLessThanOrEqual(1);
}

async function newPage(browser: Browser, width: number, height: number) {
  const context = await browser.newContext({ viewport: { width, height } });
  return { context, page: await context.newPage() };
}

for (const [width, height] of [[1440, 900], [390, 844]] as const) {
  test(`one click to a case, refresh after every step, finish and start again at ${width}x${height}`, async ({ browser }) => {
    test.setTimeout(180_000);
    const { context, page } = await newPage(browser, width, height);
    const name = (step: string) => `${width}x${height}-${step}`;

    await page.goto("/");
    await expect(entryButton(page, "Start reviewing")).toBeVisible();
    await expectSyntheticWording(page, DEMO_PARTS);
    await expect(page.locator(".found li").first()).toContainText("404 of 1,106");
    await shot(page, name("1-entry"));
    await entryButton(page, "Start reviewing").click();
    await expect(queueItems(page)).toHaveCount(2);
    await expect(page.getByRole("button", { name: /play the next payment/i })).toHaveCount(0);
    const started = await session(context, page);
    expect(started.current_run?.run_number).toBe(1);
    await expectSyntheticWording(page);
    await shot(page, name("2-queue"));

    await page.reload();
    await expect(queueItems(page)).toHaveCount(2);
    expect((await session(context, page)).current_run?.replay_id).toBe(started.current_run?.replay_id);

    const actions = ["Investigate", "Dismiss"] as const;
    for (const [index, action] of actions.entries()) {
      await openItem(page, index);
      const heading = await caseHeading(page).textContent();
      await expect(page.getByLabel("Reason")).toBeEnabled();
      await page.reload();
      await expect(caseHeading(page)).toHaveText(heading!);

      await expect(outcome(page)).toHaveCount(0);
      await expect(page.getByText("Outcome sealed")).toBeVisible();
      await expect(page.getByRole("button", { name: /^reveal/i })).toHaveCount(0);
      await expect(page.getByLabel("Reason")).toBeEnabled();
      await page.locator(".decide label", { hasText: action }).first().click();
      await expect(page.getByRole("radio", { name: action })).toBeChecked();
      await page.getByLabel("Reason").fill(`Browser check: ${action.toLowerCase()} this payment.`);
      await page.getByRole("button", { name: "Record decision" }).click();
      await expect(receipt(page)).toBeVisible();
      await expect(outcome(page)).toHaveCount(0);
      await page.reload();
      await expect(caseHeading(page)).toHaveText(heading!);
      await expect(receipt(page)).toBeVisible();
      await expect(outcome(page)).toHaveCount(0);

      await page.getByRole("button", { name: "Reveal the outcome" }).click();
      await expect(outcome(page)).toContainText(/Invented outcome\s*(No problem|Problem)/);
      await expectSyntheticWording(page);
      await shot(page, name(`3-case-${index + 1}-revealed`));
      await page.reload();
      await expect(caseHeading(page)).toHaveText(heading!);
      await expect(outcome(page)).toContainText(/Invented outcome\s*(No problem|Problem)/);
    }

    await page.getByLabel("I am ready to finish this review").check();
    await page.getByRole("button", { name: "Finish the review" }).click();
    await expect(page.getByRole("heading", { level: 1, name: /^2 reviewed\. \d problems? found, \d missed\.$/ })).toBeVisible();
    await expect(page.locator(".squares i[data-rank]")).toHaveCount(200);
    const missed = Number((await page.locator(".tri dd").nth(2).textContent())!);
    expect(missed).toBeGreaterThan(0);
    await expect(page.locator(".case-list details")).toHaveCount(missed);
    // Both saved reasons, both reveals and the ending are in the record, in order.
    await expect(page.locator(".log li")).toHaveCount(5);
    await expect(page.locator(".log blockquote")).toHaveCount(2);
    await expectSyntheticWording(page);
    await shot(page, name("4-finished"));
    await page.reload();
    await expect(page.getByRole("heading", { level: 1, name: /^2 reviewed\. \d problems? found, \d missed\.$/ })).toBeVisible();

    // A finished payment opens again, and nothing can be saved in it.
    await page.getByRole("button", { name: /^Open case/ }).first().click();
    await expect(receipt(page)).toBeVisible();
    await expect(outcome(page)).toBeVisible();
    await expect(page.getByRole("button", { name: /record decision|^reveal|finish the review/i })).toHaveCount(0);
    await page.goBack();

    const again = page.getByRole("button", { name: "Start again" });
    await expect(again).toBeDisabled();
    await expect(page.locator(".onward")).toContainText("This finished run stays saved.");
    await page.getByLabel("I want to start a new run").check();
    await again.click();
    await expect(page.locator(".queue")).toContainText(/run 2/i);
    await expect(queueItems(page)).toHaveCount(2);
    const second = await session(context, page);
    expect(second.current_run?.run_number).toBe(2);
    expect(second.earlier_runs).toHaveLength(1);
    await shot(page, name("5-second-run"));
    await context.close();
  });
}

test("two tabs and a double-click give one run", async ({ browser }) => {
  const context = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const first = await context.newPage(), second = await context.newPage();
  await Promise.all([first.goto("/"), second.goto("/")]);
  await expect(entryButton(first, "Start reviewing")).toBeEnabled();
  await expect(entryButton(second, "Start reviewing")).toBeEnabled();
  await Promise.all([
    entryButton(first, "Start reviewing").dblclick(),
    entryButton(second, "Start reviewing").click(),
  ]);
  await expect(queueItems(first)).toHaveCount(2);
  await expect(queueItems(second)).toHaveCount(2);
  const shared = await session(context, first);
  expect(shared.current_run?.run_number).toBe(1);
  expect(shared.earlier_runs).toHaveLength(0);
  const third = await context.newPage();
  await third.goto("/");
  await entryButton(third, "Continue reviewing").click();
  await expect(queueItems(third)).toHaveCount(2);
  expect((await session(context, third)).current_run?.replay_id).toBe(shared.current_run?.replay_id);
  await context.close();
});

test("starts the demo and opens a case with the keyboard only", async ({ browser }) => {
  const { context, page } = await newPage(browser, 1440, 900);
  await page.goto("/");
  await expect(entryButton(page, "Start reviewing")).toBeEnabled();
  const focusOn = async (pattern: RegExp) => {
    for (let step = 0; step < 40; step += 1) {
      await page.keyboard.press("Tab");
      const label = await page.evaluate(() => document.activeElement?.textContent?.trim() ?? "");
      if (pattern.test(label)) return;
    }
    throw new Error(`Tab never reached ${pattern}`);
  };
  await focusOn(/^Start reviewing$/);
  await page.keyboard.press("Enter");
  await expect(queueItems(page)).toHaveCount(2);
  const second = await queueItems(page).nth(1).getAttribute("data-transaction");
  for (let step = 0; step < 40; step += 1) {
    await page.keyboard.press("Tab");
    if (await page.evaluate(() => (document.activeElement as HTMLElement).dataset.transaction) === second) break;
  }
  await page.keyboard.press("Enter");
  await expect(page.locator(".sheet")).toHaveAttribute("data-transaction", second!);
  // The same keys then lead to a decision, without the mouse.
  await expect(page.getByLabel("Reason")).toBeEnabled();
  await page.keyboard.press("2");
  await expect(page.getByRole("radio", { name: "Investigate" })).toBeChecked();
  await context.close();
});

for (const [label, width, height] of [["320px", 320, 720], ["200-percent-zoom", 720, 450]] as const) {
  test(`fits without sideways scrolling at ${label}`, async ({ browser }) => {
    const { context, page } = await newPage(browser, width, height);
    await page.goto("/");
    const start = entryButton(page, "Start reviewing");
    await expect(start).toBeVisible();
    const box = await start.boundingBox();
    expect(box && box.x >= 0 && box.x + box.width <= width).toBe(true);
    await noSidewaysScroll(page);
    await shot(page, `${label}-1-entry`);
    await start.click();
    await expect(queueItems(page)).toHaveCount(2);
    await noSidewaysScroll(page);
    await openItem(page, 0);
    await expect(caseHeading(page)).toBeInViewport();
    await noSidewaysScroll(page);
    await shot(page, `${label}-2-case`);
    await context.close();
  });
}

test("each part has its own address, and moving between them loses nothing", async ({ browser }) => {
  const { context, page } = await newPage(browser, 1440, 900);
  const menu = page.getByRole("navigation", { name: "Main" });
  await startDemo(page);
  await expect(page).toHaveURL(/\/lab\/practice$/);
  await openItem(page, 0);
  const heading = await caseHeading(page).textContent();
  await page.getByLabel("Reason").fill("Half written");

  await menu.getByRole("link", { name: "Debrief" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "The debrief opens when the review is finished" })).toBeVisible();
  await expectSyntheticWording(page);
  await menu.getByRole("link", { name: "Policy Lab" }).click();
  const lab = page.getByRole("heading", { level: 1, name: "More reviews find more fraud, and more of them find nothing" });
  await expect(lab).toBeFocused();
  // The measured release is a private file. Without it, as in CI, its block must say so. The page itself is complete.
  await expect(page.locator(".trend svg")).toBeVisible();
  await page.locator("#release summary").first().click();
  await expect(page.locator(".frozen-headline").or(page.locator("#release [role=alert]"))).toBeVisible();
  await expect(page.locator(".data-label")).toContainText("Historical research and your assumptions");
  await page.goBack();
  await page.goBack();
  await expect(caseHeading(page)).toHaveText(heading!);
  await expect(page.getByLabel("Reason")).toHaveValue("Half written");

  await menu.getByRole("link", { name: "Start" }).click();
  await entryButton(page, "Continue reviewing").click();
  await expect(caseHeading(page)).toHaveText(heading!);
  await expect(page.getByLabel("Reason")).toHaveValue("Half written");

  await page.goto("/lab/debrief");
  await expect(page.getByRole("heading", { level: 1, name: "The debrief opens when the review is finished" })).toBeVisible();
  await expect(page).toHaveURL(/\/lab\/debrief$/);
  // The hosted set-up does not serve Test Mode, so the menu does not offer it.
  await expect(page.getByRole("link", { name: "Test Mode" })).toHaveCount(0);
  await context.close();
});

test("on a phone, coming back to a case puts the view and the focus on it", async ({ browser }) => {
  const { context, page } = await newPage(browser, 390, 844);
  const menu = page.getByRole("navigation", { name: "Main" });
  await startDemo(page);
  await openItem(page, 0);
  await expect(caseHeading(page)).toBeFocused();
  await menu.getByRole("link", { name: "Debrief" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "The debrief opens when the review is finished" })).toBeFocused();
  await page.goBack();
  await expect(caseHeading(page)).toBeFocused();
  await expect(caseHeading(page)).toBeInViewport();
  await context.close();
});

// CI has no private result file, so this shows that the public routes are enough.
test("the Policy Lab and its calculator work on the public API alone", async ({ page }) => {
  await page.goto("/lab/policy");
  await expect(page.locator(".trend svg")).toBeVisible();
  const comparison = await (await page.request.get("/api/policies/budget-comparison")).json();
  const a0 = comparison.cells.find((cell: { ranker_id: string; capacity: string }) => cell.ranker_id !== "historical_amount_rule" && cell.capacity === "0.01");
  await expect(page.locator(".yield li").first()).toContainText(`${a0.tp} fraud${a0.fp} not fraud`);
  await expect(page.locator("#worth .big")).toContainText("between 1 in 12 and 1 in 32");
  await page.getByLabel("Cost of one review, low").fill("0");
  await page.getByLabel("Cost of one review, high").fill("0");
  await page.getByLabel("Your fraud share").fill("10");
  await expect(page.locator("#worth .big")).not.toContainText("1 in 12 and 1 in 32");
  await expect(page.locator("#worth .net b")).toHaveText("₹54 to ₹140");
  await shot(page, "policy-lab");
});

test("Research shows what the public route answers", async ({ page }) => {
  await page.goto("/evidence");
  const evidence = await (await page.request.get("/api/evaluations/research-evidence")).json();
  await expect(page.locator("#result")).toContainText(evidence.held_out.failures[0].sentence);
  for (const method of evidence.held_out.methods) await expect(page.locator("#result .found")).toContainText(`${method.found} of 1,106`);
  await expect(page.locator("#sources li")).toHaveCount(evidence.source_files.length);
  await shot(page, "research");
});
