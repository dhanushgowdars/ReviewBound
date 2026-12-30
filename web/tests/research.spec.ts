import { expect, test, type Page } from "@playwright/test";
import answer from "../src/test/researchAnswer.json" with { type: "json" };

// Research (part 5.5) on the answer of the public route, saved as it was. The changed answers below show that
// the page reads every result from the server. The real API is asked in demo_entry.spec.ts.
type Answer = typeof answer;
async function research(page: Page, give: Answer | number = answer) {
  const state = { give };
  await page.route("**/api/**", (route) => {
    if (!route.request().url().endsWith("/evaluations/research-evidence")) return route.fulfill({ status: 404, json: { detail: "Not Found" } });
    return typeof state.give === "number" ? route.fulfill({ status: state.give, json: { detail: "unavailable" } }) : route.fulfill({ json: state.give });
  });
  return state;
}
const copy = () => JSON.parse(JSON.stringify(answer)) as Answer;
const percent = (value: number) => `${(value * 100).toFixed(1)}%`;

test("the held-out result shows both failures, every value and no winner", async ({ page }) => {
  await research(page);
  await page.goto("/evidence");
  await expect(page.getByRole("heading", { level: 1 })).toHaveText("N3 far outperformed a simple rule. It failed both limits, so it was not adopted.");
  await expect(page.locator(".data-label")).toContainText("Historical research");
  const result = page.locator("#result");
  for (const failure of answer.held_out.failures) await expect(result.getByText(failure.sentence)).toBeVisible();
  await expect(result.getByText(answer.held_out.both_failures_stand)).toBeVisible();
  for (const method of answer.held_out.methods) {
    const row = result.getByRole("row", { name: new RegExp(`^${method.name}`) });
    await expect(row).toContainText(`${method.found}`);
    await expect(row).toContainText(`${percent(method.precision.lower)} to ${percent(method.precision.upper)}`);
    await expect(row).toContainText("0 of 2");
  }
  await expect(page.locator("#compare")).toContainText("The test does not show it. Every N3 minus A0 interval includes zero.");
  await expect(page.locator("#compare .diff", { hasText: "N3 minus A0" }).filter({ hasText: "includes zero" })).toHaveCount(3);
  await expect(page.locator("body")).not.toContainText(/(?<!not )approved for live|(?<!not )money saved|winner is|production ready|best model/i);
});

test("the limits are drawn at their values", async ({ page }) => {
  await research(page);
  await page.goto("/evidence");
  const chart = page.getByRole("img", { name: /^Limit 40%\. N3: 36\.5%, 95% interval 32\.2% to 40\.5%\. Not met\. A0: .* Not met\. Amount rule: .* Not met\.$/ });
  await expect(chart).toBeVisible();
  const drawn = await chart.locator(".lane[data-m=n3] > div").evaluate((lane) => {
    const box = lane.getBoundingClientRect(), of = (name: string) => { const part = lane.querySelector(name)!.getBoundingClientRect(); return [(part.left - box.left) / box.width, (part.right - box.left) / box.width]; };
    return { band: of(".iv"), limit: of(".at"), pass: of(".ok") };
  });
  const n3 = answer.held_out.methods[0].precision;
  for (const [seen, value] of [[drawn.band[0], n3.lower], [drawn.band[1], n3.upper], [drawn.limit[0], 0.4], [drawn.pass[0], 0.4], [drawn.pass[1], 0.6]]) expect(Math.abs(seen * 0.6 - value)).toBeLessThan(0.004);
});

test("another answer gives another page: no result is written into it", async ({ page }) => {
  const other = copy();
  other.held_out.methods[0].found = 333; other.held_out.fraud_labels = 2222;
  other.development.budgets[1].methods.find((item) => item.method === "a0")!.found = 444;
  other.held_out.paired_differences[0].recall = { point: 0.02, lower: 0.01, upper: 0.03, defined_draws: 2000 };
  await research(page, other);
  await page.goto("/evidence");
  await expect(page.locator("#result")).toContainText("N3 found 333 and A0 381");
  await expect(page.locator("#result")).toContainText("2,222 labelled frauds");
  await expect(page.locator("#compare")).not.toContainText("Every N3 minus A0 interval includes zero");
  await page.getByRole("tab", { name: "First models" }).click();
  await expect(page.locator(".ladder")).toContainText("LightGBM, A0444");
  await page.getByRole("tab", { name: "Final checks" }).click();
  await expect(page.locator("#method")).toContainText("N3 found 333 frauds and A0 381, in 1,106 reviews each");
});

test("development results are marked, and stay out of the held-out table", async ({ page }) => {
  await research(page);
  await page.goto("/evidence");
  const development = page.locator("#development");
  await expect(development.locator(".warn")).toHaveText(answer.development.label);
  await development.getByRole("button", { name: "Recall" }).click();
  const n3 = answer.development.budgets[1].methods.find((item) => item.method === "n3")!;
  await expect(development.getByRole("row", { name: /^1%/ })).toContainText(percent(n3.recall.point));
  await expect(page.locator("#result")).not.toContainText(/\b599\b|52\.4%/);
  await expect(page.locator("#rules")).toContainText("BR-1 not testable");
  await expect(page.locator("#rules").getByRole("row", { name: /^1%/ })).toContainText("1,143696545542599");
  for (const line of answer.model_limits.statements) await expect(page.locator("#bounds")).toContainText(line);
  for (const file of answer.source_files) await expect(page.locator("#sources")).toContainText(file.sha256);
});

test("the six steps work with the keyboard, each with its drawing, details and records", async ({ page }) => {
  await research(page);
  await page.goto("/evidence");
  const method = page.locator("#method"), names = ["Question", "Time order", "Inputs", "First models", "Better inputs", "Final checks"];
  await method.getByRole("tab", { name: names[0] }).focus();
  for (const [index, name] of names.entries()) {
    if (index) { await method.getByRole("tab", { name: names[index - 1], exact: true }).focus(); await page.keyboard.press("ArrowRight"); }
    await expect(method.getByRole("tab", { name, exact: true })).toBeFocused();
    await expect(method.getByRole("tab", { name, exact: true })).toHaveAttribute("aria-selected", "true");
    await expect(method.locator(".drawn > *").first()).toBeVisible();
    await expect(method.locator(".from")).toContainText("docs/");
    for (const part of await method.locator(".more-list summary").all()) await part.click();
    await expect(method.locator(".more-list details:not([open])")).toHaveCount(0);
  }
  await method.getByRole("tab", { name: names[5] }).focus();
  await page.keyboard.press("Home");
  await method.getByRole("button", { name: "Next: Time order" }).click();
  await expect(method.getByRole("heading", { name: "Learn on the past, test on the future" })).toBeFocused();
  await method.getByRole("tab", { name: "Better inputs" }).click();
  await method.getByText("CatBoost was never trained on this data").click();
  await expect(method).toContainText("Nothing is claimed about its results.");
});

test("a failed answer shows no figure, still says that N3 failed, and can be asked again", async ({ page }) => {
  const state = await research(page, 503);
  await page.goto("/evidence");
  await expect(page.getByRole("alert")).toContainText("no figure is shown");
  await expect(page.locator("main")).toContainText("N3 missed both acceptance limits, so it was not adopted.");
  await expect(page.locator("main")).not.toContainText(/\d{3}|\d%/);
  state.give = answer;
  await page.getByRole("button", { name: "Try again" }).click();
  await expect(page.locator("#result")).toBeVisible();
});

for (const [width, height] of [[1440, 900], [1180, 760], [720, 450], [390, 844], [320, 640]]) test(`every step fits at ${width} px, and section titles are not covered`, async ({ page }) => {
  await page.setViewportSize({ width, height });
  await research(page);
  await page.goto("/evidence");
  for (const tab of await page.getByRole("tab").all()) { await tab.click(); expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1); }
  const nav = page.getByRole("navigation", { name: "Research sections" });
  for (const name of ["How it was built", "Development", "Behaviour rules"]) {
    await nav.getByRole("link", { name }).click();
    await page.waitForTimeout(900);
    const [title, bar] = [await page.locator(`section[aria-labelledby]:has(#${{ "How it was built": "method", Development: "development", "Behaviour rules": "rules" }[name]}-title) h2`).boundingBox(), await nav.boundingBox()];
    expect(title!.y).toBeGreaterThanOrEqual(bar!.y + bar!.height - 1);
  }
});
