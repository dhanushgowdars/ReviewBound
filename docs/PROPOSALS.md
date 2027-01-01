# Change proposals and their outcomes

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](README.md).

The blueprint remains authoritative. Each proposal states the problem, the evidence and the impact on scope, and records the project owner's explicit decision. A proposal is in force only when its status says that it was accepted or approved. The accepted text is in [DECISIONS.md](DECISIONS.md).

**Contents**

- Early proposals, directly below
- [Proposals from the initial audit](#proposals-from-the-t0-audit-23-december-2026) and [from the model audit](#proposals-from-the-m1-audit-23-december-2026)
- [Direction and scope proposals](#s0-proposals-25-december-2026) and the [direction amendment](#direction-amendment-27-december-2026)
- [P-007: demonstration policy](#p-007--retrospective-demonstration-policy-and-selection) and [P-006: complete-day evaluation](#p-006--complete-day-evaluation-within-the-frozen-split)
- [Presentation refinements](#presentation-refinements-for-planned-features) and [deferred proposals](#deferred-proposals)

| ID | Proposal | Evidence needed | Status |
| --- | --- | --- | --- |
| P-001 | Add an evidence-sufficiency indicator and measure performance on records with missing identity data. | Validation results by missing-identity cohort; demonstrable reviewer action. | Proposed only; do not build without owner acceptance. |
| P-002 | Rename public-facing product from the working name ChargeShield. | Owner's preferred name plus a basic collision check; no code work depends on the name. | Accepted as ReviewBound; recorded in D-005. |
| P-006 | Evaluate daily-capacity policies only on complete relative days inside each frozen split period. | Aggregate `TransactionDT` counts at both split boundaries and the source endpoint. | Accepted by owner; recorded as D-007 and implemented in P1-T4a. |
| P-007 | Freeze a 1% daily-share demonstration policy, conservative validation guardrails and the P2-T4 model-selection result. | Saved paired-day intervals, rolling/ablation evidence, identity slices and reviewable aggregate error groups. | Accepted by owner after development-validation inspection; recorded as D-008 and enforced in P2-T4. |

## Proposals from the T0 audit, 23 December 2026

The owner answered all three on 23 December 2026. Evidence is in [V1_RELEASE_PLAN.md](V1_RELEASE_PLAN.md).

| ID | Proposal | Impact | Status |
| --- | --- | --- | --- |
| P-008 | Add a labelled synthetic replay type through migration 0005, with a points-based demo scorer and a separate disposable demo database. | Enables the one-click demo, decision breakdown and missed-case comparison. Historical replay rules stay unchanged. | **Accepted by owner; recorded as D-010.** Work starts in T2a. |
| P-009 | Choose the model route before the final test is opened: keep the current model, or run a time-limited improvement first. | Opening the final test uses up the only clean holdout. A richer model would also need a new feature contract. | **Investigation brought forward by the owner on 23 December 2026 and completed in [M1](research/model-improvement-audit/M1_MODEL_AUDIT.md). No model change is approved.** M2 to M4 need separate approval. Earlier status: deferred until after T5. Keep the 626-iteration model, preprocessor, evaluation contracts and Policy Lab release. No retraining or further experiments. After T5, write a separate model-improvement proposal. The earlier 86.7% and 96.6% figures are explained in [the experiment note](research/2026-12-23-feature-headroom/README.md). |
| P-010 | State which preprocessor identity the final test uses. The local file is the reconstructed `e093cf2b…`. D-009 lists the historical `849525aa…`. | The evaluation contract requires frozen hashes before any final label is read. | **Solved in [M4A](research/m4-model-selection/M4A_REPORT.md#4-p-010-solved), 24 December 2026.** The files differ only by one stored list of input names, and the historical file can be rebuilt with its exact hash. The owner accepted the wording: see P-023 and D-011. |

## Proposals from the M1 audit, 23 December 2026

Evidence is in [M1_MODEL_AUDIT.md](research/model-improvement-audit/M1_MODEL_AUDIT.md).

| ID | Proposal | Impact | Status |
| --- | --- | --- | --- |
| P-011 | Amend the feature contract to allow 23 recent-behaviour inputs built from columns already permitted, plus hour of day. Then run M2. | A second feature version beside the current one. No new source column. | **Approved by the owner for isolated experiments only**, 23 December 2026. Built in [M2](research/m2-feature-engineering/M2_REPORT.md). Using it in the product needs another decision. |
| P-012 | Allow `D1`–`D3` and `C1`–`C14` in M3 as a research-only track on training days. | Shows what the contract costs. Adoption would need another decision and a public statement that their timing is assumed. | **Deferred by the owner, 24 December 2026. Not authorised.** Never built. |
| P-013 | Fix the experiment acceptance rules before any run. Allow CatBoost in a separate environment as the only challenger. | Stops results from changing the rules. | **CatBoost approved as the planned M3 challenger.** The [six rules](research/m2-feature-engineering/EXPERIMENT_MATRIX.md#promotion-rules) are agreed. |
| P-014 | In M3b, first repeat A0 and A2 without the last 28 fitting days. | A2 depends on cards with recent known fraud. Six short fits show whether it is a safe base. | **Approved and run in M3b.** A2 still leads, 606 to 535: [result](research/m3b-diagnostics-and-behaviour/M3B_REPORT.md#7-late-labels). Reason: [M3a, section 6](research/m3a-encoding-and-iterations/M3A_REPORT.md#6-the-main-risk-recent-labels). |
| P-015 | Show first finds and repeat finds separately in the evidence. | Most finds are repeats on known cards. One precision number hides this. | **Proposed, not approved.** Evidence: [M3b](research/m3b-diagnostics-and-behaviour/M3B_REPORT.md). |
| P-016 | Show how results change when labels arrive late. | Late labels cut every model's results by 38% to 47%. | **Proposed, not approved.** Evidence: [M3b](research/m3b-diagnostics-and-behaviour/M3B_REPORT.md). |
| P-017 | Keep a promotion record: each rule, its result and its evidence. | Shows why a model was or was not adopted. | **Proposed, not approved.** Evidence: [M3b](research/m3b-diagnostics-and-behaviour/M3B_REPORT.md). |
| P-018 | Show the cost of review capacity with its uncertainty. | Helps choose a budget without false precision. | **Proposed, not approved.** Evidence: [M3b](research/m3b-diagnostics-and-behaviour/M3B_REPORT.md). |
| P-019 | Decide which case picks the model: labels at once, or 28 days late. Suggested: late labels decide, and full labels must not get worse than A0. | A2 leads in one case and N2 in the other. | **Agreed by the owner, 23 December 2026:** among setups that pass all six rules, the late-label result comes first. Evidence: [M3b](research/m3b-diagnostics-and-behaviour/M3B_REPORT.md). |
| P-020 | Add P1, without raw `card1` and `card2`, to the five-seed check as a reference that cannot be promoted. | It has the best late-label and a strong first-fraud result, but fails rules 1 and 2. | **Approved by the owner as a reference only,** 23 December 2026, and run in [M3c-1](research/m3c1-seed-stability/M3C1_REPORT.md#8-p1-research-only). Its late-label result is stable, but it still fails rules 1, 2 and 4. It cannot be promoted. |
| P-021 | Run one CatBoost challenger on the N3 and L5 inputs, under a [revised protocol](research/m3c2-catboost/PROPOSED_PROTOCOL.md). **It leaves out 3% to 4% of fitting payments, so that each second has one.** | Settles the one open algorithm question before M4. 12 main fits, at most 58 in total, 4 hours. | **Deferred by the owner, 24 December 2026. Training on project data is not authorised,** and using one payment per second is not approved. Installation and tests on made-up data are done (M3c-2A). CatBoost was never fitted on project data. Evidence: [safety report](research/m3c2-catboost/SAFETY_REPORT.md). |
| P-022 | Confirm one candidate, **N3**, on development validation under a [fixed protocol](research/m4-model-selection/M4B_PROTOCOL.md). A0 stays if it fails. | 2 fits, 2 N3 scoring runs, 1 A0 scoring run, one opening of validation labels. Two reads of the original file, both stopping at day 140. | **Approved by the owner and run, 25 December 2026.** N3 passed every rule: 599 frauds against 542. [Report](research/m4-model-selection/M4B_REPORT.md). First proposed with L5, changed to N3 after independent review, because P-019 puts N3 first. |
| P-023 | Accept the [P-010 wording](research/m4-model-selection/M4A_REPORT.md#wording-for-the-owner-to-accept-p-023): the historical preprocessor was reproduced byte for byte, and matches the current one within the tested conditions. | Closes P-010 before T6. No file changes. | **Accepted by owner, 25 December 2026; recorded as D-011.** Proof: [p010.py](research/m4-model-selection/p010.py). |
| P-024 | Report N3 and A0 with and without identity data in a later authorized evaluation. | M4B left this out, because no record shows a safe stopping point in the identity file. Needs a safe way to read only the permitted IDs. | **Required by the owner, 25 December 2026. Not yet authorised to run.** **Wording approved by the owner, 25 December 2026, recorded as D-020.** The reader may be built. The real file is read only in the approved final run. |
| P-025 | Promote N3 in place of A0, with A0 kept as the way back. | Needs a decision on D-008 and the evaluation contract, on P-011 for product use, and on a new Policy Lab release beside D-009. Then B1. | **Approved for integration preparation and as the final-evaluation candidate only,** 25 December 2026, recorded as D-012. Not activated. Evidence: [M4B](research/m4-model-selection/M4B_REPORT.md). |
| P-026 | Feature contract version 2 for N3: use the 23 behaviour inputs in the product. | Lets B1 start. Version 1 stays for A0. | **Approved by the owner,** 25 December 2026, recorded as D-014. In force for B1: [version 2](FEATURE_CONTRACT_V2.md). N3 is still not active. |
| P-027 | Test N3 in the final evaluation in place of A0, with the D-008 limits unchanged. | Names the exact model before T6A. Also asks what happens if N3 passes but finds fewer frauds than A0. | **Draft, not approved.** [Text](research/m4-model-selection/N3_AMENDMENTS.md#5-draft-for-p-027-d-008-and-the-evaluation-contract). **Approved by the owner, 25 December 2026, recorded as D-019,** with the open question answered. The final test itself is not approved. |
| P-028 | A second Policy Lab release with N3, beside the D-009 one. | Needed for B1.6. | **Draft, not approved.** [Text](research/m4-model-selection/N3_AMENDMENTS.md#6-draft-for-p-028-a-second-policy-lab-release). **S0, 25 December 2026:** still pending. The reconciliation recommends deferral. |
| P-029 | Copy the repository to a separate private GitHub repository for work by the cloud AI agent. | Source, documents and tests leave the project owner's computer. No data or models. | **Approved by the owner,** 25 December 2026, recorded as D-013. Handover. |
| P-030 | Fix N3's supported amount domain: missing, or a finite, non-negative amount with at most six decimals, as source text. Decide what the product does with a payment N3 refuses: for example stop the replay, score it with A0 and label it, or leave it out and count it. | The restriction already exists in the frozen research calculator and feature reference, so N3 was trained and confirmed under it. A0 accepts negative and long amounts. No approved contract says how an active product handles a refused payment. [B1.1 report, section 11.2](research/b1-1-production-features/B1_1_REPORT.md#112-where-the-amount-restrictions-come-from). | **Draft, not approved. Needed before N3 is activated.** Nothing is rounded or replaced meanwhile, and N3 code is not used by the product. **Approved by the owner, 25 December 2026, recorded as D-023.** It gives no access to final-period data. |

## S0 proposals, 25 December 2026

From the direction reconciliation. Exact wording: [DECISIONS.md](DECISIONS.md#s0-decisions-d-015-to-d-023). P-024, P-027 and P-030 were settled at the same time as D-020, D-019 and D-023.

| ID | Proposal | Status |
| --- | --- | --- |
| P-031 | Direction, target customers, scope and steps S0 to S13. | **Approved by the owner,** 25 December 2026, recorded as D-015. |
| P-032 | Where A0, N3 and merchant rules may be used. | **Approved by the owner,** 25 December 2026, recorded as D-016. |
| P-033 | One tested AI case assistant instead of the F14 plan. | **Approved by the owner,** 25 December 2026, recorded as D-017. |
| P-034 | A live queue within the review minutes available. | **Approved by the owner,** 25 December 2026, recorded as D-018. |
| P-035 | Test Mode events in the desk, and one Test Mode refund. | **Approved by the owner,** 25 December 2026, recorded as D-021. |
| P-036 | The local and cloud development workflow. | **Approved by the owner,** 25 December 2026, recorded as D-022. |
| P-037 | The ten-stage order of work. | **Approved by the owner,** 25 December 2026, recorded as D-024. |

## Direction amendment, 27 December 2026

From the independent review of 27 December 2026, made read-only at private `main` `aa8b4b5` and pull request 19 at `c9133ae`. The owner accepted the direction as [D-027](DECISIONS.md#d-027-p-038-finish-the-roadmap-with-targeted-improvements). The detail below was drafted by the AI agent (Claude) for the owner's review.

| ID | Proposal | Evidence | Impact on scope | Status |
| --- | --- | --- | --- | --- |
| P-038 | Finish the ten-stage roadmap with targeted improvements: new rows FA-40 to FA-50, TB-7 to TB-13 and LC-8 to LC-13, the packages and gates in [release plan, section 11.9](V1_RELEASE_PLAN.md#119-amendment-of-27-december-2026-d-027), B1.4 and B1.5 deferred (B1.6 and P-028 kept as they were), and an addendum to the S5 report. | Read in the code: the desk stores five facts for each Razorpay payment; a first-time buyer cannot reach the strong band; the queue does not read decisions; no route calls the brief; refund sending is not written. Pull request 19 read line by line. Razorpay and Groq documentation read on 27 December 2026. | Adds about 77 to 111 agent hours and 41 to 57 owner hours of remaining work. Removes nothing. The N3 replay waits. | **Direction approved by the owner,** 27 December 2026, recorded as D-027. The row wording, package order and gates were accepted by the owner on 27 December 2026, with all 210 tracked IDs. The estimates stay estimates. |

**Not checked by a run:** the queue defect (TB-7), pull request 19's tests, and every Test Mode behaviour. They are listed in section 11.9.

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

## Presentation refinements for planned features

These notes refine ReviewBound features that were already planned. They do not add product scope or claim implementation.

| Existing feature | Refinement to carry forward | Evidence boundary |
| --- | --- | --- |
| F8 case view and F10 policy lab | Explain merchant impact in plain language: the transaction's amount in dataset USD and whether its dataset fraud label was found or missed are measured from the benchmark. Review time/cost, customer friction, fees, and the fraction of loss a review could prevent are stated assumptions for a scenario, not observed savings. Show the inputs beside any estimate. | No real merchant fee, intervention outcome, or prevented loss is present in IEEE-CIS. |
| F11 Test Mode adapter | Demonstrate one graceful failure: reject an invalidly signed webhook or safely ignore a duplicate, and show the corresponding audit record. | Use Test Mode evidence only; the audit must not expose webhook secrets or raw payment data. This demonstrates integration handling, not fraud detection. |
| F8 case view and F10 policy lab | Show a missed dataset-fraud-label case and an unnecessary review in merchant terms: what the queue did, what a reviewer could inspect, and where the evidence stops. | Historical labels do not prove a review would have prevented loss or that a real merchant would see the same outcomes. |

## Deferred proposals

| ID | Deferred idea | Why deferred | Status |
| --- | --- | --- | --- |
| P-003 | Return-risk model | Returns are a different loss class; this benchmark has no return outcomes. It would require a permitted labeled source, separate target and evaluation, and owner scope approval. | Deferred; not part of F1–F11. |
| P-004 | Real abuse-ring claim from masked attributes | Masked card, address, and email-domain values are proxy attributes, not verified identities. Their linkage cannot substantiate a real-person or real-ring claim. The existing optional F12 is synthetic and explicitly labeled as such. | Deferred; no real-ring claim. |
| P-005 | Slack alerts | External notification adds credentials, delivery/privacy handling, and workflow scope without improving the Phase 0 evidence or core reviewer decision. Reconsider only after the measured core and audit workflow work. | Deferred; no integration approved. |
