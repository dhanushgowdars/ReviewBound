# Phase 4 Policy Lab development-validation analysis

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](README.md).
>
> **Later outcome.** In the subsequent held-out evaluation the same LightGBM model (A0) did not meet the D-008 acceptance limits ([held-out report](results/final-test/S5_REPORT.md)).

**Task:** P4-T6
**Decision boundary:** D-009 Choice A
**Result kind:** development-validation analysis — never final performance

## Fixed scope

This release uses only complete relative days 102–140: 39 days, 115,790 eligible rows, 4,551 positive labels and 111,239 negative labels. It compares `historical_amount_rule` (`core.rules.rank_rule`, `amount-relative-v1`, allocated by `core.review_policy.allocate_daily`) with the frozen `lightgbm_selected_626` LightGBM 4.6.0 model at exactly 626 iterations. Capacities are fixed at 0.5%, 1%, 2% and 5%. The active `daily-top-share-v1` replay policy remains 1%.

The ignored immutable release is `artifacts/p4_t6_policy_lab/release.json`, with canonical artifact digest `5dab9b3dd0001f6406dff81feb03aff09e3f6d02c255f6258810ab39a8d9afd9`. It contains no row/recommendation IDs, scores, selected membership, selected-ID digests, raw rows, raw draws, daily label cells, final-test fields or Test Mode/provider evidence.

## Measured results

All intervals are 95% day-block bootstrap intervals over the preserved 39-day sampled-day matrix (2,000 draws, seed `20261126`). Frozen LightGBM intervals were reused. Rule and paired LightGBM-minus-rule intervals were derived from already fixed daily selections without refitting or reallocating a queue.

| Ranker | Capacity | Reviewed | TP | FP | Precision (95% interval) | Recall | FP/1,000 (95% interval) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Historical rule | 0.5% | 562 | 33 | 529 | 5.872% (3.950%–7.851%) | 0.725% | 4.569 (4.465–4.670) |
| LightGBM 626 | 0.5% | 562 | 290 | 272 | 51.601% (45.520%–57.735%) | 6.372% | 2.349 (2.053–2.646) |
| Historical rule | 1% | 1,143 | 65 | 1,078 | 5.687% (4.425%–7.037%) | 1.428% | 9.310 (9.172–9.440) |
| LightGBM 626 | 1% | 1,143 | 542 | 601 | 47.419% (42.650%–52.170%) | 11.909% | 5.190 (4.723–5.658) |
| Historical rule | 2% | 2,299 | 118 | 2,181 | 5.133% (4.167%–6.137%) | 2.593% | 18.836 (18.631–19.029) |
| LightGBM 626 | 2% | 2,299 | 869 | 1,430 | 37.799% (34.302%–41.339%) | 19.095% | 12.350 (11.643–13.043) |
| Historical rule | 5% | 5,773 | 329 | 5,444 | 5.699% (4.913%–6.531%) | 7.229% | 47.016 (46.598–47.408) |
| LightGBM 626 | 5% | 5,773 | 1,558 | 4,215 | 26.988% (24.544%–29.525%) | 34.234% | 36.402 (35.142–37.624) |

At the frozen 1% capacity, LightGBM-minus-historical-rule precision is **+41.732 percentage points** (95% interval **+37.401 to +45.914**), recall is **+10.481 percentage points** (95% interval **+9.337 to +11.666**), and false positives per 1,000 is **−4.120** (95% interval **−4.528 to −3.696**). These are development-validation differences, not held-out final-test results.

The 1% LightGBM precision interval lower bound is 42.650%, and its FP/1,000 interval upper bound is 5.658. This satisfies the frozen D-008 development-validation thresholds of at least 40% and at most 6, respectively. It does not pre-announce or substitute for the separately scoped future final-test pass/failure.

## Dataset-USD amount coverage

All 4,551 positive rows have a finite known `TransactionAmt`; the cohort-positive associated amount is 784,716.658 dataset USD and the missing count is zero. At 1%, the historical rule found 39,162.361 dataset USD across 65 positive rows, while LightGBM found 106,352.060 dataset USD across 542 positive rows. For every cell, known found-positive plus known missed-positive amount reconciles exactly using Decimal arithmetic to the cohort-positive amount, and the matching known/missing counts reconcile. Missing values are counted and never treated as zero.

These are associated historical dataset amounts. They are not verified loss, prevented loss, observed savings, real merchant cost or provider currency. Assumption-based scenario arithmetic remains P4-T7/P4-T8 work and must preserve that separation.

## Provenance and release gates

Before label access, the builder verified D-009 acceptance and the exact frozen hashes for the P1 rules report, P2 LightGBM report, P2 analysis, checkpoint, manifest and configuration content, transaction and identity sources, model, preprocessor, stability report and bootstrap sample identity. Both rankers then reproduced all four frozen selected-ID digests and all confusion counts. The public schema allowlist, amount/count reconciliation, fixed bootstrap identity, canonical artifact digest, immutable existing-file behavior and same-directory atomic replace all passed.

### Technical challenges and resolutions

The first builder attempt stopped before publication because the LightGBM report contains an additional prevalence-reference field; the cohort check was corrected to compare every D-009 cohort field exactly. The next attempt stopped on amount total floating-point accumulation order; amount validation was corrected to exact Decimal reconciliation before public numeric serialization. A later queue gate stopped because the initial implementation called the classifier's label-returning `predict`; it was corrected to the frozen evaluator's `model.booster_.predict`, after which every queue digest and count matched. No failed attempt published an artifact.

## Limitations and preserved boundaries

- Fixed aggregate counts, exact amounts and capacity/ranker differences may enable inference when combined with external knowledge. API/UI separation is not a privacy guarantee.
- No model was fitted, tuned or calibrated. No queue was reallocated inside bootstrap draws.
- No final-test row or label was accessed.
- No replay, active 1% policy, database, API, frontend, migration, dependency, Test Mode resource, Razorpay resource or unrelated resource changed.
- P4-T7 was not started.
