// Capture every populated screen and measure basic layout problems. Read-only: it never saves a
// decision, reveals an outcome or advances a run.
//   node scripts/capture_screens.mjs <output folder> <active replay ID> <completed replay ID>
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { chromium } from "@playwright/test";

const [output, active, completed] = process.argv.slice(2);
if (!completed) throw new Error("usage: capture_screens.mjs <folder> <active ID> <completed ID>");
const base = process.env.REVIEWBOUND_WEB_URL ?? "http://127.0.0.1:4173";
const sizes = {
  "1440x900": [1440, 900], "390x844": [390, 844], "320x800": [320, 800],
  "zoom200-720x450": [720, 450], // The layout a 1440x900 window gets at 200% zoom.
};

function measure() {
  const visible = [...document.querySelectorAll("body *")].filter((node) => {
    const box = node.getBoundingClientRect();
    return box.width > 0 && box.height > 0 && getComputedStyle(node).visibility !== "hidden";
  });
  const ownText = (node) => [...node.childNodes].filter((c) => c.nodeType === 3)
    .map((c) => c.textContent.trim()).join(" ").trim();
  const name = (node) => `${node.tagName.toLowerCase()}.${String(node.className?.baseVal ?? node.className).split(" ")[0]}`;
  const channels = (color) => (color.match(/[\d.]+/g) ?? [0, 0, 0, 0]).map(Number);
  const luminance = ([r, g, b]) => [r, g, b].map((v) => v / 255)
    .map((v) => (v <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4))
    .reduce((sum, v, i) => sum + v * [0.2126, 0.7152, 0.0722][i], 0);
  const background = (node) => {
    for (let at = node; at; at = at.parentElement) {
      const style = getComputedStyle(at), color = channels(style.backgroundColor);
      if (style.backgroundImage !== "none") return null; // Not measurable from a flat colour.
      if ((color[3] ?? 1) === 1) return color;
      if (color[3] > 0) return null;
    }
    return [255, 255, 255];
  };
  const small = {}, contrast = {}, targets = {};
  for (const node of visible) {
    const text = ownText(node), style = getComputedStyle(node), size = parseFloat(style.fontSize);
    if (text && size < 12) small[`${name(node)} ${size.toFixed(1)}px`] = text.slice(0, 40);
    if (text && !node.closest(":disabled")) {
      const back = background(node);
      if (back) {
        const [a, b] = [luminance(channels(style.color)), luminance(back)].sort((x, y) => y - x);
        const ratio = (a + 0.05) / (b + 0.05);
        const large = size >= 24 || (size >= 18.66 && Number(style.fontWeight) >= 700);
        if (ratio < (large ? 3 : 4.5)) contrast[`${name(node)} ${ratio.toFixed(2)}`] = text.slice(0, 40);
      }
    }
    if (node.matches("button, a, input, summary, select")) {
      const box = node.getBoundingClientRect();
      if (box.height < 24 || box.width < 24) targets[`${name(node)} ${Math.round(box.width)}x${Math.round(box.height)}`] = text.slice(0, 40);
    }
  }
  const width = document.documentElement.clientWidth;
  const overflow = visible.filter((node) => node.getBoundingClientRect().right > width + 1)
    .map(name).filter((v, i, all) => all.indexOf(v) === i).slice(0, 8);
  return {
    pageScrollsSideways: document.documentElement.scrollWidth > width, overflow, small, contrast, targets,
    pageHeight: document.documentElement.scrollHeight,
  };
}

mkdirSync(output, { recursive: true });
const browser = await chromium.launch({ channel: process.env.REVIEWBOUND_BROWSER_CHANNEL ?? "msedge" });
const report = {};
await Promise.all(Object.entries(sizes).map(async ([label, [width, height]]) => {
  const context = await browser.newContext({ viewport: { width, height } });
  const page = await context.newPage();
  const errors = [];
  let pending = 0;
  page.on("request", () => { pending += 1; });
  for (const done of ["requestfinished", "requestfailed"]) page.on(done, () => { pending -= 1; });
  // Settled means no request in flight and no loading message for 400 ms in a row.
  const settle = async () => {
    for (let quiet = 0, waited = 0; quiet < 4; waited += 1) {
      if (waited > 150) throw new Error("page did not settle");
      await page.waitForTimeout(100);
      // The run header is excluded: it says "Loading…" for as long as a completed run is open.
      const loading = await page.getByText(/^loading\b.*(…|\.\.\.)$/i)
        .and(page.locator(":not(.counts dd)")).count();
      quiet = pending <= 0 && loading === 0 ? quiet + 1 : 0;
    }
  };
  page.on("pageerror", (error) => errors.push(String(error)));
  page.on("console", (message) => message.type() === "error" && errors.push(message.text()));
  const shot = async (name, fullPage = true) => {
    await settle();
    report[`${name}-${label}`] = await page.evaluate(measure);
    await page.screenshot({ path: join(output, `${name}-${label}.png`), fullPage });
  };
  const workspace = async (name) => {
    await page.getByRole("link", { name, exact: true }).click();
    await settle();
  };
  const open = async (id) => {
    const input = page.getByLabel(/prepared replay id/i);
    if (!(await input.isVisible())) await page.locator("summary", { hasText: "Open a prepared historical run" }).click();
    await input.fill(id);
    await page.getByRole("button", { name: /open prepared run|change run/i }).click();
    await settle();
  };
  await page.goto(base);
  await shot("01-entry");
  await open("00000000-0000-4000-8000-000000000000");
  await shot("02-entry-not-found");
  await open(active);
  await shot("03-active-queue");
  const cases = page.locator(".queue button[data-transaction]");
  await cases.filter({ hasText: /needs a decision/i }).first().click();
  await shot("04-case-undecided");
  await shot("04-case-undecided-first-view", false);
  const all = page.getByRole("button", { name: /^show all \d+ payments/i }); // A phone folds the list.
  if (await all.isVisible()) await all.click();
  await cases.filter({ hasText: /revealed/i }).first().click();
  await shot("05-case-revealed");
  await workspace("Debrief");
  await shot("06-debrief-active");
  await workspace("Policy Lab");
  await shot("07-policy-lab");
  await page.locator("#release summary").first().click();
  await page.getByRole("tab").first().waitFor();
  const tabs = page.getByRole("tab");
  for (let index = 1; index < await tabs.count(); index += 1) {
    const tab = tabs.nth(index), name = (await tab.innerText()).toLowerCase().replace(/\W+/g, "-");
    await tab.click();
    await page.evaluate(() => scrollTo(0, 0));
    await shot(`08-policy-${name}`);
  }
  await workspace("Research");
  await shot("09-research");
  await workspace("Test Mode");
  await shot("09-test-mode");
  await workspace("Start");
  await open(completed);
  await shot("10-debrief-completed");
  report[`errors-${label}`] = errors;
  await context.close();
}));
await browser.close();
writeFileSync(join(output, "layout-report.json"), JSON.stringify(report, null, 1));
