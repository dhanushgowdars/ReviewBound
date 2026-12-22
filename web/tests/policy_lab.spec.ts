import { expect, test, type Page } from "@playwright/test";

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

async function mockPolicyLab(page: Page) {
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

test("inspects the fixed comparison, provenance and assumption scenario", async ({ page }) => {
  await mockPolicyLab(page);

  await page.goto("/");
  await page.getByRole("button", { name: "Policy Lab" }).click();
  await expect(page.getByRole("heading", { name: "Policy Lab" })).toBeVisible();
  await page.getByRole("tab", { name: "Evaluation details" }).click();
  await expect(page.getByText(/equal-slot check.*1,143 rows/i)).toBeVisible();
  await page.getByRole("tab", { name: "Methodology" }).click();
  await page.getByText(/full release provenance and limitations/i).click();
  await expect(page.getByText("5dab9b3dd0001f6406dff81feb03aff09e3f6d02c255f6258810ab39a8d9afd9").first()).toBeVisible();
  await page.getByRole("tab", { name: "Evaluation details" }).click();
  await page.getByRole("button", { name: "2%" }).click();
  await expect(page.getByText(/equal-slot check.*2,299 rows/i)).toBeVisible();
  await page.getByRole("tab", { name: "Scenarios" }).click();
  await expect(page.getByLabel(/scenario capacity/i)).toHaveValue("0.01");
  await page.getByLabel(/review cost/i).fill("3");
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
  await page.getByRole("button", { name: "Menu" }).click();
  await page.getByRole("button", { name: "Policy Lab" }).click();
  await page.getByRole("tab", { name: "Evaluation details" }).click();
  const chart = page.getByRole("img", { name: /precision and recall across approved capacities/i });
  await expect(chart).toBeVisible();
  for (const label of ["0.5%", "1%", "2%", "5%"]) await expect(chart.getByText(label, { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Recall" }).focus();
  await page.keyboard.press("Enter");
  await expect(page.getByRole("button", { name: "Recall" })).toHaveAttribute("aria-pressed", "true");
  await page.getByRole("tab", { name: "Scenarios" }).click();
  await expect(page.getByText("Illustrative assumptions", { exact: true })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});
