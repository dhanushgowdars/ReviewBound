# Engineering journey

30 December 2026, revised 1 January 2027. This document describes how ReviewBound was developed between 26 November and 30 December 2026: requirements, research, architecture, implementation, verification and release. It is compiled from existing records, and each phase links to its evidence.

**References.** Short codes such as `8b0e2c2` are Git commits. Commits up to `5e36dc2` (3 December 2026) and pull requests 1 to 8 are in the public repository. Later commits, and pull requests marked "dev", belong to the private development repository and are kept as labels. Every report, source file and test linked here is included in this repository.

| Section | Contents |
|---|---|
| [1. Timeline](#1-timeline) | Development at a glance |
| [2. Development phases](#2-development-phases) | Objective, work, result, decision and evidence for each phase |
| [3. Technical challenges and resolutions](#3-technical-challenges-and-resolutions) | Cause, resolution and verification |
| [4. Engineering decisions](#4-engineering-decisions) | Principal trade-offs |
| [5. Evidence availability](#5-evidence-availability) | Records that are incomplete or private |
| [6. Source guide](#6-source-guide) | Where to find each subject |

## 1. Timeline

```mermaid
flowchart LR
    P0["26 Nov<br/>Requirements,<br/>data, rules"] --> P1["26 to 27 Nov<br/>Baselines<br/>and A0"]
    P1 --> P2["27 to 30 Nov<br/>Backend and<br/>historical replay"]
    P2 --> P3["30 Nov to 3 Dec<br/>Policy Lab,<br/>Test Mode"]
    P3 --> P4["23 to 25 Dec<br/>Model research,<br/>377 runs"]
    P4 --> P5["26 Dec<br/>Held-out<br/>evaluation"]
    P5 --> P6["27 to 28 Dec<br/>Demo, evidence,<br/>fault testing"]
    P6 --> P7["29 Dec<br/>Concept D<br/>frontend"]
    P7 --> P8["30 Dec<br/>Release 1.0.0"]
```

## 2. Development phases

### 2.1 Requirements, feasibility and data, 26 November

| | |
|---|---|
| **Objective** | Define the product for Track 02 and establish whether the public dataset supports it |
| **Work** | Original [project plan](PLANNING_SUMMARY.md), access and licence review, file hashes and counts, separation by time, permitted inputs, and the equal-capacity evaluation method |
| **Result** | 590,540 payments documented, and the evaluation rules fixed before any model was trained |
| **Evidence** | [Inventory](DATA_INVENTORY.md), [evaluation contract](EVALUATION_CONTRACT.md), [feature contract](FEATURE_CONTRACT.md); [`test_split`](../tests/test_split.py), [`test_cohort`](../tests/test_cohort.py); pull requests 1 to 4, `8b0e2c2` |

### 2.2 Baselines and A0, 26 to 27 November

| | |
|---|---|
| **Objective** | Determine whether a trained model improves on simple methods with the same number of reviews |
| **Work** | An amount rule, three logistic regressions, four shallow trees and 16 LightGBM configurations |
| **Result** | LightGBM found 542 labelled frauds in 1,143 development reviews. The strongest simpler model found 384 |
| **Observed limitations** | At 5% capacity, the advantage over logistic regression was not conclusive. Results varied between periods |
| **Decision** | A0 at 1% capacity, with two acceptance criteria (D-008) |
| **Evidence** | [Phase 1](PHASE_1_RESULTS.md), [phase 2](PHASE_2_RESULTS.md), [selection](PHASE_2_SELECTION.md); [`pipeline/`](../pipeline); `053619a`, `437b9c4`, `a5b2984`, `10c026b`; pull requests 5 and 6 |

### 2.3 Backend, historical replay and analyst workflow, 27 to 30 November

| | |
|---|---|
| **Objective** | Let an analyst examine past payments in time order, without access to their outcomes |
| **Work** | PostgreSQL schema, sealed replays, stored explanations, decisions with written reasons, outcome release, missed cases and audit records |
| **Result** | The server releases an outcome only after a stored decision. Database triggers protect completed records |
| **Evidence** | [Phase 3 report](PHASE_3_RESULTS.md); [`test_decision_reveal_api`](../tests/test_decision_reveal_api.py), [`test_phase3_integration`](../tests/test_phase3_integration.py); `7acf4bc`, `0d874a7`, `9135c0d`, `a45a257`; pull request 7 |

### 2.4 Policy Lab and Razorpay Test Mode, 30 November to 3 December

| | |
|---|---|
| **Objective** | Compare review capacities, and process payment events safely and separately from model evidence |
| **Work** | Comparison at four capacities, economic scenarios, and a receiver for signed Test Mode events |
| **Result** | One real Test Mode order produced two signed events. Both were received, verified and kept apart from the model |
| **Evidence** | [Phase 4 report](PHASE_4_RESULTS.md), [Policy Lab](PHASE_4_POLICY_LAB_RESULTS.md), [Test Mode](RAZORPAY_TEST_MODE.md); [`test_test_mode_webhooks`](../tests/test_test_mode_webhooks.py); `50100e4`, `18f1212`; pull request 8, `5e36dc2` |

### 2.5 Model research, 23 to 25 December

| | |
|---|---|
| **Objective** | Improve the ranking with point-in-time behavioural features and controlled experiments |
| **Work** | 23 features, a runner that accepts only an approved plan, and 377 training runs in five phases |
| **Result** | Five setups exceeded A0 for all five random seeds on days inside the training period |
| **Unsupported hypotheses** | Automatic tree counts, individual feature families, and three of five written predictions |
| **Decision** | N3 as the single candidate (D-012, D-019). CatBoost was assessed for leakage and not trained |
| **Evidence** | [Research summary](ML_RESEARCH_SUMMARY.md), [evidence index](research/evidence/README.md); [`experiments/`](../experiments); `f49c8e3`, `4f04d0e`, `c368dd4`, `6bedf97`, `054cf7e`, `0d40270` |

### 2.6 Held-out evaluation, 26 December

| | |
|---|---|
| **Objective** | Establish whether the development result is maintained on 40 days never used to train, choose or evaluate a model |
| **Work** | Approved protocol, frozen scores and one controlled opening of the labels |
| **Result** | N3 found 404 of 3,823 labelled frauds in 1,106 reviews. The amount rule found 45. N3 did not meet either acceptance criterion |
| **Decision** | Publish the complete result, keep N3 inactive and close the evaluation (D-019) |
| **Evidence** | [Report](results/final-test/S5_REPORT.md), [protocol](phases/s5-final-test-protocol.md); [`test_final_test`](../tests/test_final_test.py); dev pull requests 8, 10, 12 and 16, `f8ad55f` |

### 2.7 Merchant desk exploration, 25 to 27 December

| | |
|---|---|
| **Objective** | Explore the same review principles for paid orders before dispatch |
| **Work** | Backend for orders, a live queue, refund confirmation and reviewer sign-in, ranked by published rules |
| **Result** | In a development comparison, the desk rules that could be tested found 69 labelled frauds. A0 found 542 in the same number of reviews |
| **Decision** | Return the trained ranking engine to the centre of the product. Retain the desk's code and tests without further extension (D-028) |
| **Evidence** | [Bridge test](phases/s3-bridge-local-check.md#4-result-26-december-2026), [decision](DECISIONS.md#d-028-ml-first-reviewbound); dev pull requests 6, 9, 11, 13, 14, 18, 19 and 21, `c536272` |

### 2.8 Practice demo, explanations and integrity testing, 27 to 28 December

| | |
|---|---|
| **Objective** | Make the workflow available without private data, and verify the evidence chain |
| **Work** | One-command synthetic demo, readable explanations, debrief, review economics and hash-checked research evidence |
| **Result** | The product code reproduced A0's 115,790 saved scores. Fault testing identified six defects, and all were corrected (`31ff777`) |
| **Evidence** | [Demo](SYNTHETIC_DEMO.md), [reproducibility](REPRODUCIBILITY.md); [`test_synthetic_demo`](../tests/test_synthetic_demo.py), [`test_restart_journey`](../tests/test_restart_journey.py), [`test_investigation_binding`](../tests/test_investigation_binding.py); dev pull requests 22 to 35: `97fbc3c`, `75405a7`, `09a8a94`, `79a8572`, `ac8c5e7`, `31ff777`, `a29c3de` |

### 2.9 Concept D frontend and production integration, 29 to 30 December

| | |
|---|---|
| **Objective** | Implement the approved Concept D design on the production API |
| **Work** | Entry page, investigation workspace, debrief, Policy Lab and research pages, with a shared design system |
| **Performance** | Pages load on demand. The initial script fell from 625 KB to 229 KB, plus 218 KB for React |
| **Verification** | The synthetic journey runs in CI. The historical journey was verified on the private dataset, including restarts |
| **Evidence** | [Coverage of 91 features](FRONTEND_COVERAGE.md), [design contract](FRONTEND_DESIGN_ADDENDUM.md), [journey record](results/journeys/2026-12-29-journeys.md); [`demo_journey.spec.ts`](../web/tests/demo_journey.spec.ts); dev pull requests 37 to 43: `e625db0`, `a9889de`, `2fcbf63`, `3077d97`, `f27f46a`, `197ed97`, `a3b66e5` |

### 2.10 Release engineering, 30 December

| | |
|---|---|
| **Objective** | Publish a complete, reproducible release without private or restricted material |
| **Work** | Licence review, an audited snapshot, document and secret checks, CI on the release commit, and a demo run from a fresh public clone |
| **Result** | Version 1.0.0. The development scope is frozen (D-032) |
| **Evidence** | [Decisions D-030 to D-032](DECISIONS.md), [third-party notices](../THIRD_PARTY_NOTICES.md), [`check_docs.py`](../scripts/check_docs.py), [CI](../.github/workflows/ci.yml) |

## 3. Technical challenges and resolutions

| Challenge | Root cause | Resolution | Verification |
|---|---|---|---|
| **The candidate did not maintain its development result** | The label was less frequent in the held-out period and the ranking was weaker, according to the published totals | N3 was not adopted. The full result was published and the evaluation closed | [Held-out report](results/final-test/S5_REPORT.md) |
| **Loss of trained model files** | Cleanup of a temporary project copy followed directory links into the original folders | Files were rebuilt from the same code and data. Later cleanup procedures check for links first | A0's model was byte-identical. [Incident record](PHASE_4_RESULTS.md#boundary-and-incident), [evidence index](research/evidence/README.md), [model audit](research/model-improvement-audit/M1_MODEL_AUDIT.md) |
| **Different hash of a rebuilt preprocessor** | A later code version had added one list to the file | The added list was identified and removed in a controlled reconstruction | The exact original fingerprint was obtained. [M4A](research/m4-model-selection/M4A_REPORT.md), `24bb1bd` |
| **Possible label leakage in a candidate library** | CatBoost's time setting does not separate payments in the same second | The library was not trained on project data | 16 tests with planted errors. [Safety report](research/m3c2-catboost/SAFETY_REPORT.md), `7e99163` |
| **Selection influenced by results** | A draft recommendation used a tie-break written after the results | The recommendation was withdrawn, and the order fixed earlier was applied | [M4A, section 3](research/m4-model-selection/M4A_REPORT.md) |
| **Unstable single-run result** | One random seed gave an unusually high result in one window | Five seeds became the basis for comparison | [M3c-1](research/m3c1-seed-stability/M3C1_REPORT.md) |
| **Responses from one run displayed in another** | A delayed response was not tied to the run that requested it | Each opened run has one owner, and stale responses are discarded | `a45a257`, [phase 3 report](PHASE_3_RESULTS.md) |
| **CI differences on Linux** | Unrecognised skip reasons and a race in a timing test | Exact skip rules and a test-controlled clock. Product code was unchanged | [D1 report](research/d1-linux-ci/D1_REPORT.md), dev pull request 1 |
| **A modified result file was accepted** | The API did not compare published files with their recorded hashes | Each file's hash is verified before it is read | A deliberate change from 404 to 454 is refused. `31ff777`, [`test_research_evidence`](../tests/test_research_evidence.py) |
| **Missing or exchanged reasons were accepted** | The checks covered the saved reasons, not their completeness or owner | Reasons are recalculated and compared, and history counts are compared between cases | `31ff777`, [`test_investigation_binding`](../tests/test_investigation_binding.py) |
| **Incomplete debrief** | Missing rows were not detected | The debrief requires every payment exactly once | `31ff777`, [`test_debrief_reconciliation`](../tests/test_debrief_reconciliation.py) |
| **An ended session was reported as a lost response** | The interface did not distinguish the two conditions | The page states that the session has ended | Browser test on the running demo, dev pull request 43 |
| **Display problems with historical data** | Synthetic data did not exercise all value ranges and lengths | Contrast, button visibility and mobile queue layout were corrected | The complete historical journey was repeated. [Journey record](results/journeys/2026-12-29-journeys.md) |
| **Product scope moved away from the trained model** | Merchant features expanded before the final evaluation | The trained engine returned to the centre, and merchant work was frozen | D-028, `c536272` |

**Lessons learned.** Temporary copies should never contain links to original data. Model artefacts need an independent backup from the first day. The final evaluation should precede product features that depend on a candidate.

## 4. Engineering decisions

| Decision | Alternative | Rationale |
|---|---|---|
| Rank within a fixed capacity | Classify with a score threshold | Represents the team's real constraint and gives every method equal workload |
| Score offline and store the results | Run a model for each request | Historical evidence stays reproducible, and the application needs no model file |
| Enforce the decision order on the server | Hide the outcome in the interface | The rule holds for every client |
| Protect records with database triggers | Rely on application code | The protection also applies to access outside the application code |
| Use a separate synthetic demo with a points formula | Publish dataset rows or model scores | The dataset may not be redistributed |
| Publish one held-out evaluation in full | Revise the candidate and repeat | Repeated use would remove the independence of the held-out days |

All accepted decisions: [decision log](DECISIONS.md).

## 5. Evidence availability

| Record | Status | Available evidence |
|---|---|---|
| Original files of phases 1 and 2 | Most were lost in the cleanup incident | Rebuilt files that match the recorded results, and the written reports |
| Original stability report file | Not recovered | A rebuilt report with the same tables |
| Two real Razorpay Test Mode events | Not retained, because their temporary database was not persistent | Written record and earlier screenshots. The screen was last verified with locally signed events |
| Models of an early exploratory test | Not saved | Scripts and printed output |
| Models, scores and labels of all runs | Private under the dataset's terms | Hashes and totals in the [evidence index](research/evidence/README.md) |
| Complete backend run on Windows after 28 December | One of 951 tests failed, was corrected and then passed when run alone. The project owner accepted this | CI runs the public suite for every change |
| Independent first-time user test | Not performed | A clean copy without private files was verified on the same computer |

## 6. Source guide

| Subject | Location |
|---|---|
| Point-in-time features | [`core/features.py`](../core/features.py), [`test_feature_timeline`](../tests/test_feature_timeline.py) |
| Review capacity allocation | [`core/review_policy.py`](../core/review_policy.py), [`test_review_policy`](../tests/test_review_policy.py) |
| Held-out evaluation procedure | [`experiments/final_test.py`](../experiments/final_test.py) |
| Selection of N3 | [M4A report](research/m4-model-selection/M4A_REPORT.md) |
| Decision and outcome order | [`api/services/case_workflow.py`](../api/services/case_workflow.py) |
| Requirements and their status | [Requirements register](REQUIREMENTS.md) |
| Chronological development log | [Progress log](PROGRESS.md) |
