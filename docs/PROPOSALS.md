# Proposed changes — not approved

The blueprint remains authoritative. Add proposals here with the problem, evidence, impact on scope, and an explicit owner decision when one arrives.

| ID | Proposal | Evidence needed | Status |
| --- | --- | --- | --- |
| P-001 | Add an evidence-sufficiency indicator and measure performance on records with missing identity data. | Validation results by missing-identity cohort; demonstrable reviewer action. | Proposed only; do not build without owner acceptance. |
| P-002 | Rename public-facing product from the working name ChargeShield. | Owner's preferred name plus a basic collision check; no code work depends on the name. | Accepted as ReviewBound; recorded in D-005. |
| P-006 | Evaluate daily-capacity policies only on complete relative days inside each frozen split period. | Aggregate `TransactionDT` counts at both split boundaries and the source endpoint. | Accepted by owner; recorded as D-007 and implemented in P1-T4a. |
| P-007 | Freeze a 1% daily-share demonstration policy, conservative validation guardrails and the P2-T4 model-selection result. | Saved paired-day intervals, rolling/ablation evidence, identity slices and reviewable aggregate error groups. | Accepted by owner after development-validation inspection; recorded as D-008 and enforced in P2-T4. |

## P-007 — retrospective demonstration policy and selection

The owner approved `floor(0.01 * daily transaction count)` as the demonstration capacity, not a hard 30-review cap. The conservative validation guardrails use the precision interval's lower bound (at least 40%) and the false-positives-per-1,000 interval's upper bound (at most 6). The approval occurred after development-validation results were inspected, so this is a retrospective scenario choice rather than independent prespecification or a real merchant budget.

At 1%, frozen LightGBM precision is `.474191 [.426504, .521704]` and false positives per 1,000 are `5.190431 [4.723290, 5.658220]`; both conservative bounds pass. All seven paired LightGBM-minus-reference recall intervals have lower bounds above zero (`.022424` to `.036435`). Earlier rolling checks retain higher AP and 1% recall than every simpler reference in every window. Absolute variation, masked-card proxy dependence, daily deterioration and the identity-present/missing gap remain accepted limitations, not verified identities or causal findings.

The existing complexity gate therefore retains the frozen 626-iteration LightGBM candidate for this demonstration at 1%. The 0.5%, 2% and 5% capacities remain visible comparisons in the policy lab. The eventual final-test report must apply exactly the frozen 1% policy and guardrails and publish pass or failure without revising thresholds after final-test access.

## P-006 — complete-day evaluation within the frozen split

### Problem and aggregate evidence

The frozen split is row-based at distinct timestamps, while the review allocator requires a complete relative day before it can calculate `floor(capacity * daily volume)`. Relative day is `TransactionDT // 86400`. A read-only scan of the `TransactionDT` column produced these aggregate counts; no label or other transaction field was read.

| Relative day | Full relative-time interval | Frozen boundary interaction | Aggregate rows |
| ---: | --- | --- | ---: |
| 101 | 8,726,400–8,812,799 | Train ends at 8,745,772 (offset 19,372): 608 rows are train and 1,892 are validation. | 2,500 |
| 141 | 12,182,400–12,268,799 | Validation ends at 12,192,842 (offset 10,442): 426 rows are validation and 2,574 are final test. | 3,000 |
| 182 | 15,724,800–15,811,199 | The last observed source timestamp is 15,811,131 (offset 86,331), 69 seconds before the next day boundary. Source timestamps alone do not prove observation through the close of day 182. | 2,754 final-test rows |

Allocating the validation fragment of day 101 or either fragment of day 141 would calculate capacity from less than that day's full volume. Combining a day across periods would contaminate period isolation. Passing day 182 to the allocator would require an unsupported `closed_before=15,811,200` attestation unless separate source evidence establishes that observation continued through that boundary.

### Approved reproducible policy

Keep the frozen split rules and membership unchanged. Derive a separate complete-day evaluation cohort for each period:

| Evaluation period | Eligible relative days and interval | Eligible rows | Excluded frozen rows |
| --- | --- | ---: | ---: |
| Validation | Days 102–140, `8,812,800 <= TransactionDT < 12,182,400` | 115,790 across 39 days | 2,318: 1,892 from day 101 and 426 from day 141 |
| Final test | Days 142–181, `12,268,800 <= TransactionDT < 15,724,800` | 112,780 across 40 days | 5,328: 2,574 from day 141 and 2,754 from day 182 |

Use `closed_before=12,182,400` for validation allocation and `closed_before=15,724,800` for final-test allocation. Apply the same eligible transaction IDs to rules and every model at every capacity. Compute the comparison metrics, prevalence, score-wide metrics and day-block bootstrap only on that period's eligible cohort. Filter IDs before joining evaluation labels so excluded final-test labels remain unopened.

Excluded rows remain in their original train, validation or final-test split. They remain available as chronological, unlabeled transaction history for later point-in-time features, but they never enter daily allocation, metric denominators, model selection, calibration assessment or bootstrap blocks. Training still uses all 354,324 frozen train rows; this proposal does not refit the split or move a boundary.

Every evaluation manifest and report should show the frozen split count, eligible count and day range, excluded count by reason and relative day, and reconciliation back to the frozen count. For validation that is `115,790 + 1,892 + 426 = 118,108`; for final test it is `112,780 + 2,574 + 2,754 = 118,108`. Report exclusions as cohort construction, not model failures, and do not calculate label rates for excluded final-test rows.

This policy reduces the reported evaluation cohorts while preserving the existing frozen split: validation excludes 2,318 rows (1.963%) and final test excludes 5,328 rows (4.511%). The owner accepted this policy as D-007 before P1-T5. Any later change, including adding day 182, requires a new owner decision and must not be made after labels or results are inspected.

## Buildathon participant lessons retained at the owner's request

These are planning and walkthrough notes, not evidence that another participant's features caused selection. The first three refine already planned ReviewBound features; they do not add product scope or claim implementation.

| Existing feature | Refinement to carry forward | Evidence boundary |
| --- | --- | --- |
| F8 case view and F10 policy lab | Explain merchant impact in plain language: the transaction's amount in dataset USD and whether its dataset fraud label was found or missed are measured from the benchmark. Review time/cost, customer friction, fees, and the fraction of loss a review could prevent are stated assumptions for a scenario, not observed savings. Show the inputs beside any estimate. | No real merchant fee, intervention outcome, or prevented loss is present in IEEE-CIS. |
| F11 Test Mode adapter | Include one required graceful-failure example in the final walkthrough: reject an invalidly signed webhook or safely ignore a duplicate, and show the corresponding audit record. | Use Test Mode evidence only; the audit must not expose webhook secrets or raw payment data. This demonstrates integration handling, not fraud detection. |
| F8/F10 final walkthrough | Rehearse a missed dataset-fraud-label case and an unnecessary review in merchant terms: what the queue did, what a reviewer could inspect, and where the evidence stops. | Historical labels do not prove a review would have prevented loss or that a real merchant would see the same outcomes. |

## Future work proposed for later review

| ID | Deferred idea | Why deferred | Status |
| --- | --- | --- | --- |
| P-003 | Return-risk model | Returns are a different loss class; this benchmark has no return outcomes. It would require a permitted labeled source, separate target and evaluation, and owner scope approval. | Deferred; not part of F1–F11. |
| P-004 | Real abuse-ring claim from masked attributes | Masked card, address, and email-domain values are proxy attributes, not verified identities. Their linkage cannot substantiate a real-person or real-ring claim. The existing optional F12 is synthetic and explicitly labeled as such. | Deferred; no real-ring claim. |
| P-005 | Slack alerts | External notification adds credentials, delivery/privacy handling, and workflow scope without improving the Phase 0 evidence or core reviewer decision. Reconsider only after the measured core and audit workflow work. | Deferred; no integration approved. |
