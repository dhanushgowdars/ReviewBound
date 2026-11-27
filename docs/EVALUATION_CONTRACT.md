# P0-T4 retrospective evaluation contract

**Status (27 November 2026): split and complete-day cohorts are frozen; development validation selected the retrospective demonstration policy below; final-test labels remain unopened.** Positive means the IEEE-CIS **dataset fraud label** `isFraud=1`, not every confirmed chargeback. Use the source hashes and aggregate inventory in [DATA_INVENTORY.md](DATA_INVENTORY.md). Amounts are dataset USD; `TransactionDT` is relative seconds.

## Frozen chronological cohort and split

Use the 590,540 labeled training transaction rows, with the optional identity left join preserving every transaction. A read-only aggregate scan of `TransactionDT` selected the first distinct timestamp at which cumulative count reached 60% and 80%. No raw row was printed or persisted by this scan. Sort by `(TransactionDT, numeric TransactionID)` for deterministic processing, and keep every equal-time batch in one period.

| Period | Inclusive relative-time rule | Rows | Share |
| --- | --- | ---: | ---: |
| Train | `TransactionDT <= 8,745,772` | 354,324 | 60% |
| Validation | `8,745,772 < TransactionDT <= 12,192,842` | 118,108 | 20% |
| Final test | `TransactionDT > 12,192,842` | 118,108 | 20% |

The observed range is 86,400–15,811,131 relative seconds, a span of about 182 days. Both cut timestamps have one transaction, so no timestamp tie crosses a boundary. Recompute and assert the row counts, ordered boundaries, nonoverlap, and source hashes before any run; fail closed if the source changes. The competition's unlabeled test files are not this evaluation holdout. No period is assigned a calendar date.

## Approved complete-day evaluation cohorts

The frozen split boundaries and counts above do not move. Because both split cuts fall inside relative days, daily allocation and all evaluation calculations use deterministic complete-day subsets:

| Period | Eligible rule | Eligible | Excluded from frozen period | Boundary-day reconciliation |
| --- | --- | ---: | ---: | --- |
| Validation | Days 102–140; `8,812,800 <= TransactionDT < 12,182,400` | 115,790 | 2,318 | Day 101: 1,892; day 141: 426; `115,790 + 1,892 + 426 = 118,108` |
| Final test | Days 142–181; `12,268,800 <= TransactionDT < 15,724,800` | 112,780 | 5,328 | Day 141: 2,574; day 182: 2,754; `112,780 + 2,574 + 2,754 = 118,108` |

Construct these cohorts from `TransactionID` and `TransactionDT` only and record the source hash, rules, counts and reconciliation in an aggregate manifest. Filter eligible IDs before loading or joining evaluation labels. Excluded rows retain their frozen split assignment and may contribute only as strictly earlier unlabeled transaction history. They do not enter selection, calibration fitting or assessment, model selection, metric denominators, score-wide metrics or day-block bootstrap samples. Report original, eligible and excluded counts together. Do not export row-level cohort membership.

## Labels and the 120-day delay

The [competition host's label explanation](https://www.kaggle.com/competitions/ieee-fraud-detection/discussion/100304) says a transaction is assigned `isFraud=0` if no qualifying chargeback or linked fraud is found after **120 days**; reported chargebacks and transactions linked to affected attributes contribute to `isFraud=1`. This describes eventual labels, not per-row report or label-availability timestamps. The positive-report timing is unknown.

At the validation cut (relative second 8,745,772), even the earliest observed row is less than 120 days old. At the final-test cut (12,192,842), only 86,931 of 354,324 training rows (24.534%) have a relative age of at least 120 days; their exact label-availability times are still not recorded. Thus training on **all** finalized train labels and evaluating later periods is a retrospective, time-ordered benchmark of frozen scores and review allocation. It cannot establish that the fitted model, negative labels, calibration, or retraining schedule existed when those historical transactions occurred. The replay's point-in-time claim applies to transaction inputs and unlabeled history only. Do not present this run as a prospective deployment or a verified delayed-label simulation.

## Daily review policy and equal-capacity comparison

Define relative day as `floor(TransactionDT / 86400)`. Score each transaction at its own time; after each day closes, rank that day's scores descending, then break equal-score ties by ascending `TransactionDT` and numeric `TransactionID`. For day volume `n` and review share `c`, allocate exactly `floor(c*n)` slots, including zero slots on tiny days. Use the same daily slots, tie rule, cohort, and label reveal for rules and ML; rules may use only the scoring-time feature contract. No selected case exceeds its day's cap. Preserve score, rank, selection reason, feature/model/policy versions, and timestamps.

On validation, report the capacity grid `c ∈ {0.005, 0.01, 0.02, 0.05}` and compare rules, logistic regression, and any justified stronger model at each equal capacity. The primary comparison is **dataset-fraud-label recall at the frozen daily capacity**, with precision and false positives per 1,000 as guardrails. Retain a more complex model only when its validation recall gain over every preserved simpler reference has a paired day-block 95% interval above zero, the conservative guardrails pass, rolling/ablation evidence shows no unresolved relative instability, and its errors are reviewable. Otherwise block selection rather than inventing a fallback that fails the approved guardrails.

For the retrospective demonstration, D-008 freezes `c=0.01`: exactly `floor(0.01 * daily transaction count)` reviews after each complete day closes, with no hard 30-review cap. The validation precision interval lower bound must be at least `0.40`, and the false-positives-per-1,000 interval upper bound must be at most `6`. The owner chose these assumptions **after inspecting development-validation results**; they are neither an independent validation protocol nor a real merchant budget. The 0.5%, 2% and 5% comparisons remain in the future policy lab. No financial-savings claim follows from this scenario.

The P2-T4 gate retains the frozen 626-iteration LightGBM risk score at 1%, subject to the recorded retrospective limitations. Before any final-test label is accessed, freeze its model/preprocessor hashes, feature schema, capacity, tie rule and guardrails. The eventual final-test report must assess exactly the 1% policy, precision lower-bound threshold and false-positive upper-bound threshold above, publish pass or failure, and must not revise them after final-test access.

## Metrics, uncertainty, and freeze

At each capacity report the original frozen period size, eligible complete-day cohort size, excluded boundary-day counts, dataset-label prevalence on eligible rows, reviewed count, true positives (reviewed `isFraud=1`), false positives (reviewed `isFraud=0`), false negatives (unreviewed `isFraud=1`), true negatives, precision, recall, false positives per 1,000 eligible transactions, and found/missed labeled cases. Also report average precision (PR AUC) on eligible frozen scores, score calibration by reliability bins and Brier score if interpreting scores as probabilities, and identity-present/missing slices. If calibration fails, call the output a **risk score**. Report proxy-history inclusion/exclusion and earlier rolling-window stability; compare rules and ML on identical eligible IDs at identical daily capacity. Undefined metrics for a zero-denominator slice must be marked undefined, never zero-filled.

Use a prespecified 95% day-block bootstrap for precision, recall, false positives per 1,000, and the rules-minus-model differences: resample relative days with replacement within the evaluation period, retain all rows from each sampled day, recalculate the statistics, and record seed, 2,000 draws, and percentile bounds. Report the number of unique days and any undefined replicate count. These intervals describe variation within this historical period, not production uncertainty or a guarantee. Use earlier rolling windows only for development stability, never to tune on the final test.

Before the single final-test evaluation, freeze and record source hashes, split rules, feature schema, preprocessing fit, rule/model/calibrator versions, capacity, tie/rounding policy, metrics, bootstrap seed, and any stated cost assumptions. Fit preprocessing and the model on train; use validation for selection and calibration without final-test labels. Run the frozen pipeline once on final test and publish the full comparison, calibration outcome, slices, mistakes, and limits, including an unfavorable result. Historical labels remain hidden in the replay until a human decision; no reviewer action rewrites them.

Measured counts and associated dataset amounts stay separate from assumptions about analyst cost, legitimate-order friction, and preventable loss. Any scenario result is an assumption-based estimate, never observed money saved. Razorpay Test Mode events and synthetic demonstrations never enter these benchmark metrics.
