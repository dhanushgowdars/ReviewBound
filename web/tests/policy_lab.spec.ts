import { expect, test, type Page } from "@playwright/test";
import answers from "../src/test/policyAnswers.json" with { type: "json" };

// The Policy Lab of part 5.4 on prepared answers. `policyAnswers.json` is what the public routes answered; the
// real API is asked in demo_entry.spec.ts. The full private release keeps its earlier tests at the end.

const capacities = ["0.005", "0.01", "0.02", "0.05"];
const rankers = ["historical_amount_rule", "lightgbm_selected_626"];
const interval = (point: number) => ({ point, lower: point - 0.01, upper: point + 0.01, defined_draws: 2000 });
const coverage = (count: number) => ({ known_count: count, missing_count: 0,
  known_amount_sum_dataset_usd: count * 10 });

const release = {
  schema_version: 1, release_id: "p4-t6-development-validation-v1",
  result_kind: "development_validation_analysis", analysis_release_choice: "D-009-choice-A",
  artifact_digest: "5dab9b3dd0001f6406dff81feb03aff09e3f6d02c255f6258810ab39a8d9afd9",
  cohort: { first_day: 102, last_day: 140, day_count: 39, eligible_rows: 115790,
    positive_labels: 4551, negative_labels: 111239 }, capacities,
  rankers: rankers.map((ranker_id) => ({ ranker_id,
    implementation: ranker_id === rankers[0] ? "core.rules.rank_rule" : "LightGBM 4.6.0",
    version: ranker_id === rankers[0] ? "amount-relative-v1" : "626 iterations" })),
  cohort_positive_amount_coverage: coverage(4551),
  cells: rankers.flatMap((ranker_id, rankerIndex) => capacities.map((capacity, index) => {
    const reviewed = [562, 1143, 2299, 5773][index];
    const tp = (rankerIndex ? [290, 542, 869, 1558] : [33, 65, 118, 329])[index];
    return { ranker_id, capacity, eligible_rows: 115790, reviewed, tp, fp: reviewed - tp,
      fn: 4551 - tp, tn: 111239 - (reviewed - tp), precision: interval(tp / reviewed),
      recall: interval(tp / 4551), false_positives_per_1000: interval((reviewed - tp) / 115.79),
      capacity_ceiling: { maximum_found: reviewed, ceiling_recall: reviewed / 4551,
        actual_found_divided_by_maximum: tp / reviewed },
      amount_coverage: { cohort_positives: coverage(4551), found_positives: coverage(tp),
        missed_positives: coverage(4551 - tp), unnecessary_reviews: coverage(reviewed - tp) } };
  })),
  adjacent_capacity_marginals: rankers.flatMap((ranker_id) => capacities.slice(0, 3).map((from_capacity, index) => ({
    ranker_id, from_capacity, to_capacity: capacities[index + 1], incremental_reviews: 581,
    incremental_tp: 30, incremental_fp: 551, marginal_precision: 30 / 581,
    incremental_known_found_positive_amount_dataset_usd: 300,
    incremental_missing_found_positive_amount_count: 0,
  }))),
  ranker_comparisons: capacities.map((capacity) => ({ capacity, reference: rankers[0], challenger: rankers[1],
    difference: { precision: interval(.4), recall: interval(.1), false_positives_per_1000: interval(-4) } })),
  bootstrap: { draws: 2000, seed: 20261126, unique_days: 39,
    method: "paired 39-day block bootstrap over frozen daily confusion counts",
    sample_indices_sha256: "7".repeat(64), reused_lightgbm_intervals: true,
    derived_rule_and_paired_intervals: true },
  provenance: { code_sha256: { builder: "b".repeat(64), metrics: "m".repeat(64) },
    configuration_sha256: "c".repeat(64), input_sha256: { p1_rules_report: "1".repeat(64) },
    model_sha256: "d".repeat(64), policy_sha256: "e".repeat(64),
    preprocessor_sha256: "f".repeat(64), source_sha256: { transaction: "t".repeat(64), identity: "i".repeat(64) } },
  limitations: ["development-validation analysis; never final performance",
    "fixed aggregates can permit inference when combined with outside knowledge"],
};

/** The public routes. `calculator` sees every request body; a path in `failing` answers 503. */
async function publicPolicy(page: Page, failing = new Set<string>(), calculator: (body: { fraud_share?: { low: number } }) => object = () => answers.economics) {
  const sent: string[] = [];
  await page.route("**/api/**", (route) => {
    const path = new URL(route.request().url()).pathname.replace("/api", "");
    if ([...failing].some((part) => path.endsWith(part))) return route.fulfill({ status: 503, json: { detail: "unavailable" } });
    if (path === "/policies/budget-comparison") return route.fulfill({ json: answers.comparison });
    if (path === "/policies/review-economics") { sent.push(route.request().postData()!); return route.fulfill({ json: calculator(route.request().postDataJSON()) }); }
    return route.fulfill({ status: 404, json: { detail: "Not Found" } });
  });
  return sent;
}
const cell = (capacity: string, rule: boolean) => answers.comparison.cells.find((item) => item.capacity === capacity && (item.ranker_id === "historical_amount_rule") === rule)!;

async function mockPolicyLab(page: Page) {
  await publicPolicy(page);
  await page.route("**/api/evaluations/p4-t6-development-validation-v1", (route) => route.fulfill({
    contentType: "application/json", body: JSON.stringify(release),
  }));
  await page.route("**/api/policies/simulate", async (route) => {
    const request = route.request().postDataJSON();
    await route.fulfill({ contentType: "application/json", body: JSON.stringify({
      release_id: request.release_id, ranker_id: request.ranker_id, capacity: request.capacity,
      assumptions: { review_cost: request.review_cost, false_positive_friction: request.false_positive_friction,
        prevention_fraction: request.prevention_fraction },
      measured: { reviewed: request.capacity === "0.01" ? 1143 : 2299, unnecessary_reviews: 1800,
        found_positive_amount_coverage: { known_count: 500, missing_count: 0,
          known_amount_sum_dataset_usd: "10000" } },
      formula_terms: { prevention_fraction_times_known_found_positive_amount_dataset_usd: "5000",
        review_cost_times_reviews: "6900", false_positive_friction_times_unnecessary_reviews: "3600" },
      estimated_scenario_value_dataset_usd: "-5500", estimate_status: "complete",
      scenario_label: "assumption_based_scenario_estimate",
      marginal_break_even: [{ from_capacity: "0.01", to_capacity: "0.02", incremental_reviews: 1157,
        incremental_unnecessary_reviews: 900, incremental_assumed_cost_dataset_usd: "5271",
        amount_coverage: { status: "complete", known_amount_sum_dataset_usd: "10000", missing_count: 0,
          missing_amount_treatment: "not_imputed_as_zero" }, state: "calculated",
        break_even_prevention_fraction: "0.5271" }],
      limitations: { scenario_basis: "supplied_assumptions_not_observed_savings", amount_units: "dataset USD",
        amount_interpretation: "associated_amount_not_loss_or_prevented_loss",
        missing_amount_treatment: "not_imputed_or_extrapolated",
        inference_boundary: "published_aggregates_may_enable_inference_no_privacy_guarantee" },
    }) });
  });
}

test("every capacity shows the measured counts of both methods, with the same number of reviews", async ({ page }) => {
  await publicPolicy(page);
  await page.goto("/lab/policy");
  await expect(page.getByRole("heading", { level: 1, name: "More reviews find more fraud, and more of them find nothing" })).toBeVisible();
  await expect(page.locator(".warn")).toContainText("This is not final performance");
  for (const [capacity, name] of [["0.005", "0.5%"], ["0.01", "1%"], ["0.02", "2%"], ["0.05", "5%"]]) {
    await page.locator(".cap-pick label", { hasText: new RegExp(`^${name.replace(".", "\\.")}`) }).click();
    const a0 = cell(capacity, false), rule = cell(capacity, true), n = (value: number) => value.toLocaleString("en-US");
    expect(a0.reviewed).toBe(rule.reviewed);
    await expect(page.getByRole("heading", { name: `What ${n(a0.reviewed)} reviews found` })).toBeVisible();
    await expect(page.locator(".yield li").nth(0)).toContainText(`${n(a0.tp)} fraud${n(a0.fp)} not fraud`);
    await expect(page.locator(".yield li").nth(1)).toContainText(`${n(rule.tp)} fraud${n(rule.fp)} not fraud`);
    // The bar is the share of the reviews that found fraud.
    await expect.poll(() => page.locator(".yield li").nth(0).evaluate((row) => { const bar = row.querySelector("u")!, all = row.querySelector("i")!; return Math.round((bar.getBoundingClientRect().width / all.getBoundingClientRect().width) * 100); })).toBe(Math.round((a0.tp / a0.reviewed) * 100));
  }
  await expect(page.locator(".pol-view .say")).toHaveText("From 2% to 5%, A0 needs 3,474 more reviews. They find 689 more frauds, and 2,785 of them find none.");
});

test("each measure is drawn to scale, explained and written out with its interval", async ({ page }) => {
  await publicPolicy(page);
  await page.goto("/lab/policy");
  const plain = { Recall: "Of all fraud, the share that was reviewed", Precision: "Of the reviewed payments, the share that was fraud", "False positives per 1,000": "Reviewed payments that were not fraud, for each 1,000 payments" };
  for (const [name, key] of [["Recall", "recall"], ["Precision", "precision"], ["False positives per 1,000", "false_positives_per_1000"]] as const) {
    await page.getByRole("button", { name, exact: true }).click();
    await expect(page.getByRole("heading", { name: plain[name] })).toBeVisible();
    await page.waitForTimeout(700);
    // Read the axis from its own labels, then check that every point sits at its value.
    const drawn = await page.locator(".trend svg").evaluate((svg) => {
      const ticks = [...svg.querySelectorAll("text[text-anchor=end]")].map((text) => ({ value: parseFloat(text.textContent!) / (text.textContent!.includes("%") ? 100 : 1), y: Number(text.getAttribute("y")) - 4 }));
      const [low, high] = [ticks[0], ticks[ticks.length - 1]];
      return Object.fromEntries([...svg.querySelectorAll("[data-m]")].map((group) => [group.getAttribute("data-m"), [...group.querySelectorAll("circle")].map((dot) => ((low.y - parseFloat(getComputedStyle(dot).cy)) / (low.y - high.y)) * high.value)]));
    });
    for (const [method, rule] of [["a0", false], ["amount_rule", true]] as const) answers.comparison.capacities.forEach((capacity, index) => {
      const value = cell(capacity, rule)[key].point;
      expect(Math.abs(drawn[method][index] - value)).toBeLessThan(value * 0.02 + 0.002);
    });
  }
  await page.locator(".trend .hit").nth(2).hover();
  await expect(page.locator(".readout")).toContainText("A0 at 2%12.35 11.64 to 13.04");
  await expect(page.getByRole("table", { name: "Every value, with its 95% interval" }).getByRole("row")).toHaveCount(9);
});

test("the calculator sends the typed numbers, keeps them apart from the research and claims nothing", async ({ page }) => {
  const sent = await publicPolicy(page, new Set(), (body) => ({ ...answers.economics, fraud_share: body.fraud_share ?? null, net_per_review: body.fraud_share ? { low: -15.6, high: 42.2, label: "Your assumptions" } : null }));
  await page.goto("/lab/policy");
  const worth = page.locator("#worth");
  await expect(worth.locator(".big")).toHaveText(answers.economics.sentence);
  await expect(worth).toContainText("Example numbers. Put in your own");
  await page.getByLabel("Cost of one review, high").fill("1,6");
  await expect(worth.getByRole("alert")).toContainText("has a comma in an unclear place. Use a point for decimals");
  await page.getByLabel("Cost of one review, high").fill("160");
  await page.getByLabel("Your fraud share").fill("6");
  await expect(worth.locator(".net")).toContainText("−₹16 to ₹42 for each review");
  expect(JSON.parse(sent[sent.length - 1])).toEqual({ assumptions: { net_loss_per_fraud: { low: 1000, high: 2000 }, catch_rate: { low: 0.8, high: 0.8 }, stoppable_rate: { low: 0.9, high: 0.9 }, review_cost: { low: 40, high: 160 }, good_order_cost: { low: 5, high: 20 } }, fraud_share: { low: 0.06, high: 0.06 } });
  await expect(page.locator(".even b")).toHaveCount(1);
  for (const line of answers.economics.limitations) await expect(worth).toContainText(line);
  await expect(page.locator("body")).not.toContainText(/money saved|fraud prevented|revenue|guaranteed/i);
  await worth.getByRole("button", { name: "Back to the example numbers" }).click();
  await expect(page.getByLabel("Your fraud share")).toHaveValue("");
});

test("wrong numbers are named beside their field and are never sent", async ({ page }) => {
  const sent = await publicPolicy(page);
  await page.goto("/lab/policy");
  await expect(page.locator("#worth .big")).toBeVisible();
  const before = sent.length, alarm = page.locator("#worth [role=alert]");
  for (const [field, text, message] of [["Loss when a fraud gets through, low", "", "needs a low and a high number"], ["Loss when a fraud gets through, low", "-5", "needs a number of zero or more"],
    ["Loss when a fraud gets through, low", "3000", "the low number is above the high one"]]) {
    await page.getByLabel(field).fill(text);
    await expect(alarm).toContainText(`Loss when a fraud gets through: ${message}.`);
    await expect(page.getByLabel(field)).toHaveAttribute("aria-invalid", "true");
  }
  await page.getByLabel("Loss when a fraud gets through, low").fill("1000");
  await page.getByLabel("Frauds your reviewer recognises, high").fill("120");
  await expect(alarm).toContainText("Frauds your reviewer recognises: cannot be above 100%.");
  await page.waitForTimeout(400);
  expect(sent.length).toBeLessThanOrEqual(before + 1);
});

test("either half still works when the other does not answer, and both can be asked again", async ({ page }) => {
  const failing = new Set(["/budget-comparison", "/review-economics"]);
  await publicPolicy(page, failing);
  await page.goto("/lab/policy");
  await expect(page.locator("#capacity")).toContainText("The comparison did not load, so no figure is shown.");
  await expect(page.locator("#worth")).toContainText("The calculator did not answer. Your numbers are still here.");
  await expect(page.locator("#capacity")).not.toContainText(/\d,\d{3}|%/);
  failing.clear();
  await page.locator("#worth").getByRole("button", { name: "Try again" }).click();
  await expect(page.locator("#worth .big")).toBeVisible();
  await page.locator("#capacity").getByRole("button", { name: "Try again" }).click();
  await expect(page.locator(".trend svg")).toBeVisible();
});

test("a public copy is complete, and says plainly that the full release is private", async ({ page }) => {
  await publicPolicy(page);
  const asked: string[] = [];
  page.on("request", (request) => { if (/evaluations|simulate/.test(request.url())) asked.push(request.url()); });
  await page.goto("/lab/policy");
  await expect(page.locator(".trend svg")).toBeVisible();
  expect(asked).toEqual([]);
  await page.locator("#release summary").click();
  await expect(page.locator("#release [role=alert]")).toContainText("a public copy does not have it");
});

for (const [width, height] of [[1440, 900], [1180, 760], [720, 450], [390, 844], [320, 640]]) test(`the page fits at ${width} px`, async ({ page }) => {
  await page.setViewportSize({ width, height });
  await publicPolicy(page);
  await page.goto("/lab/policy");
  await expect(page.locator(".trend svg")).toBeVisible();
  await expect(page.locator(".even")).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(1);
});

/** The full release sits in a closed block of the page. */
const openRelease = (page: Page) => page.locator("#release > details > summary").click();

test("inspects the fixed comparison, provenance and assumption scenario", async ({ page }) => {
  await mockPolicyLab(page);

  await page.goto("/");
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Policy Lab" }).click();
  await openRelease(page);
  await expect(page.getByRole("tablist", { name: "Policy Lab sections" })).toBeVisible();
  await page.getByRole("tab", { name: "Evaluation details" }).click();
  await expect(page.getByText(/equal-slot check.*1,143 rows/i)).toBeVisible();
  await page.getByRole("tab", { name: "Methodology" }).click();
  await page.getByText(/full release provenance and limitations/i).click();
  await expect(page.getByText("5dab9b3dd0001f6406dff81feb03aff09e3f6d02c255f6258810ab39a8d9afd9").first()).toBeVisible();
  await page.getByRole("tab", { name: "Evaluation details" }).click();
  await page.locator("#release").getByRole("button", { name: "2%" }).click();
  await expect(page.getByText(/equal-slot check.*2,299 rows/i)).toBeVisible();
  await page.getByRole("tab", { name: "Scenarios" }).click();
  await expect(page.getByLabel(/scenario capacity/i)).toHaveValue("0.01");
  await page.locator("#release").getByLabel(/review cost/i).fill("3");
  // White words need their dark button behind them.
  await expect(page.getByRole("button", { name: /calculate scenario/i })).toHaveCSS("background-color", "rgb(26, 38, 88)");
  await page.getByRole("button", { name: /calculate scenario/i }).click();
  await expect(page.getByText(/-5,500\.00/)).toBeVisible();
  await page.getByText("Exact calculation and amount coverage").click();
  await expect(page.getByText(/prevention fraction × known found-positive amount/i)).toBeVisible();
  await page.getByText(/amount and interpretation limits/i).click();
  await expect(page.getByText(/associated transaction amounts are not observed losses or savings/i)).toBeVisible();
  await page.getByRole("tab", { name: "Methodology" }).click();
  await page.getByText(/full release provenance and limitations/i).click();
  await expect(page.getByText(/separately published aggregates may allow inference/i)).toBeVisible();
  await page.getByRole("tab", { name: "Summary" }).click();
  await expect(page.getByText(/active replay remains fixed at 1%/i)).toBeVisible();
});

test("keeps the chart and essential controls usable at a narrow viewport", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await mockPolicyLab(page);
  await page.goto("/");
  await page.getByRole("navigation", { name: "Main" }).getByRole("link", { name: "Policy Lab" }).click();
  await openRelease(page);
  await page.getByRole("tab", { name: "Evaluation details" }).click();
  const chart = page.getByRole("img", { name: /precision and recall across approved capacities/i });
  await expect(chart).toBeVisible();
  for (const label of ["0.5%", "1%", "2%", "5%"]) await expect(chart.getByText(label, { exact: true })).toBeVisible();
  await page.locator("#release").getByRole("button", { name: "Recall" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.locator("#release").getByRole("button", { name: "Recall" })).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("tab", { name: "Scenarios" }).click();
  await expect(page.getByText("Illustrative assumptions", { exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});
