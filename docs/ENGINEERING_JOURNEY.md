# Engineering journey and evidence index

30 December 2026. How ReviewBound was built, from 26 November to 30 December 2026: each phase, what worked, what failed, and where the proof is. **Made from existing records only.** No experiment was repeated and no result was recreated. Missing evidence is named in [section 4](#4-evidence-that-is-missing).

**About the codes.** Short codes such as `8b0e2c2` are Git commits. Those up to `5e36dc2` (3 December 2026) and pull requests 1 to 8 are in the public repository. Later ones, and pull requests marked "dev", are in the private working repository. They are labels: **every report, file and test linked here is in this repository.**

## 1. The journey in one picture

```mermaid
flowchart LR
    P0["26 Nov<br/>Data and rules"] --> P1["26 to 27 Nov<br/>Models"]
    P1 --> P2["27 to 30 Nov<br/>Review workflow"]
    P2 --> P3["30 Nov to 3 Dec<br/>Policy Lab, Test Mode"]
    P3 --> P4["23 to 25 Dec<br/>Model research"]
    P4 --> P5["26 Dec<br/>Final test: failed"]
    P5 --> P6["27 Dec<br/>Back to the core"]
    P6 --> P7["27 to 28 Dec<br/>Demo, evidence, checks"]
    P7 --> P8["29 Dec<br/>New frontend"]
    P8 --> P9["30 Dec<br/>Release candidate"]
```

## 2. Phase by phase

### Phase 0: data and rules, 26 November

| | |
|---|---|
| **Goal** | Know the data and fix the rules before any model |
| **Done** | File hashes and counts, a split by time, the list of allowed inputs, equal-capacity evaluation |
| **Why it mattered** | Every later result rests on rules written before it |
| **Proof** | [Inventory](DATA_INVENTORY.md), [evaluation contract](EVALUATION_CONTRACT.md), [input contract](FEATURE_CONTRACT.md); [`test_split`](../tests/test_split.py), [`test_cohort`](../tests/test_cohort.py); pull requests 1 to 4, `8b0e2c2` |

### Phases 1 and 2: from a simple rule to A0, 26 to 27 November

| | |
|---|---|
| **Tried** | Amount rule, three logistic regressions, four shallow trees, 16 LightGBM settings |
| **Worked** | LightGBM found 542 labelled frauds in 1,143 reviews on development days, against 384 for the best simple model |
| **Did not** | At 5% capacity it is not clearly better than logistic regression. Results change a lot between periods |
| **Decided** | A0, at 1% capacity, with two acceptance limits (D-008) |
| **Proof** | [Phase 1](PHASE_1_RESULTS.md), [phase 2](PHASE_2_RESULTS.md); [`pipeline/`](../pipeline); `053619a`, `437b9c4`, `a5b2984`, `10c026b`; pull requests 5 and 6 |

### Phase 3: a review workflow with a sealed outcome, 27 to 30 November

| | |
|---|---|
| **Built** | PostgreSQL storage, a replay in time order, saved reasons, decide-then-reveal, missed cases |
| **Problem found** | A slow answer for one run could appear inside another. Fixed with one owner for each opened run (`a45a257`) |
| **Proof** | [Phase 3 report](PHASE_3_RESULTS.md); [`test_decision_reveal_api`](../tests/test_decision_reveal_api.py), [`test_phase3_integration`](../tests/test_phase3_integration.py); `7acf4bc`, `0d874a7`, `9135c0d`; pull request 7 |

### Phase 4: Policy Lab and Razorpay Test Mode, 30 November to 3 December

| | |
|---|---|
| **Built** | A comparison at four capacities, and a separate receiver for signed Test Mode events |
| **Worked** | One real Test Mode order gave two signed events. Both were received, checked and kept apart from the model |
| **Failed** | A cleanup deleted the model files (see section 3) |
| **Proof** | [Phase 4 report](PHASE_4_RESULTS.md), [Test Mode](RAZORPAY_TEST_MODE.md); [`test_test_mode_webhooks`](../tests/test_test_mode_webhooks.py); `50100e4`, `18f1212`; pull request 8, `5e36dc2` |

### Model research: 377 training runs, 23 to 25 December

| | |
|---|---|
| **Built** | 23 recent-behaviour inputs and a runner that refuses an unapproved plan |
| **Worked** | Five setups beat A0 for every one of five random seeds, on days inside the training period |
| **Did not** | Automatic tree counts, single input families, three of five written predictions |
| **Stopped** | CatBoost, before any training on our data |
| **Decided** | N3 as the only candidate (D-012, D-019) |
| **Proof** | [Research summary](ML_RESEARCH_SUMMARY.md), [file by file index](research/evidence/README.md); [`experiments/`](../experiments); `f49c8e3`, `4f04d0e`, `c368dd4`, `6bedf97`, `054cf7e`, `0d40270` |

### The final test, 26 December

| | |
|---|---|
| **Asked** | Does the development result repeat on 40 days never used to train, choose or evaluate a model? |
| **Answer** | **No.** N3 found 404 of 3,823 labelled frauds in 1,106 reviews and missed both limits |
| **Decided** | Publish it, keep N3 out, close the test (D-019) |
| **Proof** | [Report](results/final-test/S5_REPORT.md), [protocol](phases/s5-final-test-protocol.md); [`test_final_test`](../tests/test_final_test.py); dev pull requests 8, 10, 12 and 16, `f8ad55f` |

### A merchant desk, then back to the core, 25 to 27 December

| | |
|---|---|
| **Built** | Backend for paid orders, a live queue, refund confirmation, reviewer sign-in. Rules rank it, not a model |
| **Learned** | It moved the product away from the measured model that Track 02 asks for. On development days, the desk rules that could be tested found 69 frauds, and A0 found 542 in the same reviews |
| **Decided** | Freeze the desk, keep its code and tests, return to the trained ranking engine (D-028) |
| **Proof** | [Bridge test](phases/s3-bridge-local-check.md#4-result-26-december-2026), [decision](DECISIONS.md#d-028-ml-first-reviewbound); dev pull requests 6, 9, 11, 13, 14, 18, 19 and 21, `c536272` |

### Demo, evidence and hard checks, 27 to 28 December

| | |
|---|---|
| **Built** | One-command synthetic demo, readable reasons, debrief, review economics, research evidence from committed files |
| **Checked** | A0 gave its 115,790 saved scores again through the product's own code |
| **Found** | Six defects, by trying to break it. All were fixed (`31ff777`). The main ones are in section 3 |
| **Proof** | [Demo](SYNTHETIC_DEMO.md), [reproducibility](REPRODUCIBILITY.md); [`test_synthetic_demo`](../tests/test_synthetic_demo.py), [`test_restart_journey`](../tests/test_restart_journey.py), [`test_investigation_binding`](../tests/test_investigation_binding.py); dev pull requests 22 to 35: `97fbc3c`, `75405a7`, `09a8a94`, `79a8572`, `ac8c5e7`, `31ff777`, `a29c3de` |

### The new frontend and both journeys, 29 to 30 December

| | |
|---|---|
| **Built** | The approved design on the real API: entry, review, debrief, Policy Lab, research |
| **Checked** | The synthetic journey in CI, and the historical journey on the owner's data with restarts |
| **Decided** | Frontend accepted, scope frozen, the new Test Mode preview deferred (D-030) |
| **Proof** | [Coverage of 91 features](FRONTEND_COVERAGE.md), [both journeys](results/journeys/2026-12-29-journeys.md); [`demo_journey.spec.ts`](../web/tests/demo_journey.spec.ts); dev pull requests 37 to 43: `e625db0`, `a9889de`, `2fcbf63`, `3077d97`, `f27f46a`, `197ed97`, `a3b66e5` |

## 3. What broke, how we found out, what we did

| What broke | How it was noticed, and the cause | What we did | Proof |
|---|---|---|---|
| **The candidate model failed** | The one final test. Fewer frauds in the period and a weaker ranking, as far as the totals can tell | Published both failures. N3 stays off. No second try | [S5 report](results/final-test/S5_REPORT.md) |
| **Trained models were deleted** | Files were gone after removing a test copy of the project. The copy held folder links, and the removal followed them into the real folders | Rebuilt from the same code and data. A0's model came back identical to the byte. Later cleanups check for links first | [Phase 4, incident](PHASE_4_RESULTS.md#boundary-and-incident); byte comparison in the [evidence index](research/evidence/README.md) and the [model audit](research/model-improvement-audit/M1_MODEL_AUDIT.md), which corrects the first report |
| **One helper file did not match** | Its hash differed after the rebuild. A later code version had added one list to it | Removing that list gives the exact original fingerprint | [M4A](research/m4-model-selection/M4A_REPORT.md), `24bb1bd` |
| **A library could leak labels** | Tests with planted errors, before any training. CatBoost's time setting does not separate payments in the same second | Not trained. Nothing is claimed about it | [Safety report](research/m3c2-catboost/SAFETY_REPORT.md), `7e99163` |
| **A choice made after the results** | Review of our own report: the first pick, L5, used a tie-break written afterwards | Withdrawn. The order agreed earlier decided | [M4A, section 3](research/m4-model-selection/M4A_REPORT.md) |
| **A good result did not repeat** | Five random seeds instead of one | The single high point was dropped as evidence | [M3c-1](research/m3c1-seed-stability/M3C1_REPORT.md) |
| **CI failed on Linux** | The first run on GitHub. Skip reasons the runner did not accept, and a race in a timing test | Exact skip rules, and a clock the test controls. No product code changed | [D1 report](research/d1-linux-ci/D1_REPORT.md), dev pull request 1 |
| **An edited result file was accepted** | We changed 404 to 454 on purpose, and the API served it | Each file's hash is checked before it is read | `31ff777`, [`test_research_evidence`](../tests/test_research_evidence.py) |
| **A missing or copied reason passed the checks** | We removed the strongest reason, and swapped reasons between cases | Reasons are worked out again and compared. History counts are compared between cases | `31ff777`, [`test_investigation_binding`](../tests/test_investigation_binding.py) |
| **A debrief could be incomplete** | We removed saved rows, and it still answered | It refuses unless every payment is there once | `31ff777`, [`test_debrief_reconciliation`](../tests/test_debrief_reconciliation.py) |
| **The product drifted** | A corrective review compared the work with the Track 02 text | Merchant features frozen, the model back at the centre | D-028, `c536272` |
| **An ended session looked like a lost answer** | A new browser test on the real demo | The page now says the session ended | dev pull request 43 |
| **Real data showed what invented data hid** | The first run on real rows: an invisible button, a dark number on a dark panel, a queue that pushed the open case off a phone screen | Fixed, and the whole journey run again | [Journeys](results/journeys/2026-12-29-journeys.md) |

**What we would do differently:** never link real folders into a temporary copy; back up models on the first day; and run the final test before building features around a candidate.

## 4. Evidence that is missing

| Missing | Why | What remains |
|---|---|---|
| Most original files of phases 1 and 2 | Deleted by the cleanup above | Rebuilt files that match the recorded results, and the written reports |
| The original stability report file | Not recovered | A rebuilt one with the same tables |
| The two real Razorpay Test Mode events | Their database kept nothing after it stopped | The written record and older screenshots. The screen was last checked with events signed locally |
| Models of an early rough test | Never saved | Scripts and printed output |
| Models, scores and labels of all runs | Private, because of the dataset's rules | Hashes and totals in the [evidence index](research/evidence/README.md) |
| A full backend run on the owner's computer after 28 December | One test of 951 failed on Windows and was then fixed alone. The owner accepted that | CI runs the public tests on each change |
| A run by a person who has never seen the project | Not arranged yet | A clean copy with no private file was tested on the same computer |

## 5. Find it fast

| I want to see | Open |
|---|---|
| That the model cannot see the future | [`core/features.py`](../core/features.py), [`test_feature_timeline`](../tests/test_feature_timeline.py) |
| That every method gets equal reviews | [`core/review_policy.py`](../core/review_policy.py), [`test_review_policy`](../tests/test_review_policy.py) |
| The final test's locked command | [`experiments/final_test.py`](../experiments/final_test.py) |
| The rule for picking N3 | [M4A](research/m4-model-selection/M4A_REPORT.md) |
| The decide-then-reveal rule | [`api/services/case_workflow.py`](../api/services/case_workflow.py) |
| Owner decisions | [DECISIONS.md](DECISIONS.md) |
| Every requirement and its state | [REQUIREMENTS.md](REQUIREMENTS.md) |
| The daily log | [PROGRESS.md](PROGRESS.md) |
