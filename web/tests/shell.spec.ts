import { expect, test, type Page } from "@playwright/test";

// Part 5.0: the shell on synthetic API answers. The real journey is in demo_entry.spec.ts.

const CONTEXT = "Synthetic demo: invented payments";
const ADDRESSES = [
  ["/lab", "Start", CONTEXT],
  ["/lab/practice", "Review", CONTEXT],
  ["/lab/debrief", "Debrief", CONTEXT],
  ["/lab/policy", "Policy Lab", "Historical research and your assumptions"],
  ["/evidence", "Research", "Historical research"],
] as const;

async function answers(page: Page) {
  let testModeAsked = 0;
  await page.route("**/api/**", (route) => route.fulfill({ status: 404, json: { detail: "Not Found" } }));
  await page.route("**/api/test-mode/**", (route) => {
    testModeAsked += 1;
    return route.fulfill({ status: 404, json: { detail: "Not Found" } });
  });
  await page.route("**/api/demo/session", (route) => route.fulfill({ json: {
    evidence_source: "synthetic", context: CONTEXT, status: "not_started", expires_at: null,
    current_run: null, earlier_runs: [], can_start_again: false,
  } }));
  return () => testModeAsked;
}

const start = (page: Page) => page.locator(".lead").getByRole("button", { name: "Start reviewing" });
const menu = (page: Page) => page.getByRole("navigation", { name: "Main" });

test("each address opens its screen, names its source and survives a refresh", async ({ page }) => {
  await answers(page);
  for (const [path, name, source] of ADDRESSES) {
    await page.goto(path);
    await expect(menu(page).getByRole("link", { name })).toHaveAttribute("aria-current", "page");
    await expect(menu(page).locator("[aria-current]")).toHaveCount(1);
    await expect(page.locator(path === "/lab" ? ".hero .context-badge" : ".data-label")).toContainText(source);
    await expect(page.getByRole("main")).toHaveCount(1);
    await expect(page.getByRole("heading", { level: 1 })).toHaveCount(1);
    await page.reload();
    await expect(page).toHaveURL(new RegExp(`${path}$`));
  }
});

test("the old address and an unknown one lead to the start", async ({ page }) => {
  await answers(page);
  for (const path of ["/", "/no-such-page"]) {
    await page.goto(path);
    await expect(page).toHaveURL(/\/lab$/);
    await expect(start(page)).toBeVisible();
  }
});

test("Back and Forward move between screens, and focus goes to the new title", async ({ page }) => {
  await answers(page);
  await page.goto("/lab");
  await menu(page).getByRole("link", { name: "Research" }).click();
  await expect(page.getByRole("heading", { level: 1, name: "Research" })).toBeFocused();
  await expect(page).toHaveTitle("Research | ReviewBound");
  await page.goBack();
  await expect(page).toHaveURL(/\/lab$/);
  await expect(page.getByRole("heading", { level: 1, name: /^200 payments today/ })).toBeFocused();
  await page.goForward();
  await expect(page).toHaveURL(/\/evidence$/);
});

test("Test Mode has a link only where the API serves it", async ({ page }) => {
  const asked = await answers(page);
  await page.goto("/lab");
  await expect(start(page)).toBeVisible();
  await expect.poll(asked).toBeGreaterThan(0);
  await expect(page.getByRole("link", { name: "Test Mode" })).toHaveCount(0);
  await page.route("**/api/test-mode/events?**", (route) => route.fulfill({ json: { total: 0, limit: 1, offset: 0, items: [] } }));
  await page.reload();
  await expect(page.getByRole("link", { name: "Test Mode" })).toBeVisible();
});

test("the Policy Lab says so when its measured figures are not on the server", async ({ page }) => {
  await answers(page);
  await page.goto("/lab");
  await menu(page).getByRole("link", { name: "Policy Lab" }).click();
  await expect(page.locator("#capacity [role=alert]")).toBeVisible();
  await expect(page.locator(".yield, .trend, #capacity table")).toHaveCount(0);
  await expect(page.getByRole("heading", { level: 1, name: "More reviews find more fraud, and more of them find nothing" })).toBeFocused();
});

for (const width of [390, 320]) {
  test(`all five screens are in reach at ${width} px, without sideways scrolling`, async ({ page }) => {
    await page.setViewportSize({ width, height: 780 });
    await answers(page);
    for (const [path] of ADDRESSES) {
      await page.goto(path);
      await expect(menu(page).getByRole("link")).toHaveCount(5);
      for (const link of await menu(page).getByRole("link").all()) {
        const box = await link.boundingBox();
        expect(box!.x).toBeGreaterThanOrEqual(0);
        expect(box!.x + box!.width).toBeLessThanOrEqual(width);
        expect(box!.height).toBeGreaterThanOrEqual(44);
      }
      expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth)).toBeLessThanOrEqual(1);
    }
  });
}

test("the skip link is the first stop and moves past the menu", async ({ page }) => {
  await answers(page);
  await page.goto("/lab/policy");
  await expect(menu(page)).toBeVisible();
  await page.keyboard.press("Tab");
  await expect(page.getByRole("link", { name: "Skip to the content" })).toBeFocused();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("main")).toBeFocused();
});

test("with reduced motion the menu marker moves at once", async ({ page }) => {
  await page.emulateMedia({ reducedMotion: "reduce" });
  await answers(page);
  await page.goto("/lab/practice");
  await expect(page.locator(".rail-mark")).toBeVisible();
  await menu(page).getByRole("link", { name: "Research" }).click();
  const apart = await page.evaluate(() => {
    const mark = document.querySelector(".rail-mark")!.getBoundingClientRect();
    const link = document.querySelector("nav[aria-label=Main] [aria-current]")!.getBoundingClientRect();
    return Math.abs(mark.top - link.top) + Math.abs(mark.left - link.left);
  });
  expect(apart).toBeLessThan(1);
});
