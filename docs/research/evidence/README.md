# Research evidence index

25 December 2026. One entry per phase: what was asked, what was run, what came out, and where the proof is.

**Commit codes** in this index are from the private working repository. **Updated 30 December 2026** in one row only: the final test has been run. For the work after 25 December, see the [engineering journey](../../ENGINEERING_JOURNEY.md).

**For the story, read [AI_RESEARCH_JOURNEY.md](../../AI_RESEARCH_JOURNEY.md). For the numbers side by side, [MODEL_COMPARISON.md](../../MODEL_COMPARISON.md). To repeat the work, [REPRODUCIBILITY.md](../../REPRODUCIBILITY.md).**

**How this was checked:** [`inventory.py`](inventory.py) opened every saved result, model and score of M3a to M4B, compared each with its recorded hash, counted the trees in each model, added up the frauds again and compared the seven five-seed setups with the published numbers. Output: [inventory.json](inventory.json). It trains nothing.

## 1. How many models were trained?

| Phase | Fits on project data | Proof today |
|---|---:|---|
| **M3a** | 27 | 18 saved models. The other 9 only chose a tree count, and their result is recorded |
| **M3b** | 51 | 51 saved models |
| **M3b-2** | 87 | 87 saved models |
| **M3c-1** | 210 | 210 saved models |
| **M4B** | 2 | 2 saved models, identical |
| **Total, M3a to M4B** | **377** | **Verified:** 368 saved models + 9 tree-count fits |

**Not in the 377:**

| Work | Fits on project data | Proof today |
|---|---:|---|
| Phase 1, logistic regression | At least 9: three models, in three recorded full runs | Reports. The original files are lost, see [section 4](#4-missing-incomplete-or-unprotected) |
| Phase 2, shallow trees | 4 | Reports |
| Phase 2, LightGBM search and final fit | 17 | Reports |
| Phase 2, stability check | 128 | Reports |
| Rebuild after the file loss, 2 December | 155, repeating the work above | Saved models and reports |
| P-009 rough test, 23 December | 14 | Printed output and scripts only. No model was saved |

- "At least" because the log mentions an earlier Phase 1 run that was repeated after a code correction. Its fits were not counted.
- Small trial runs on part of the data ("smoke") are left out. Some are saved, but they were never counted.
- **On invented payments only:** the M4B rehearsal (2 full-size fits), the CatBoost safety work and the unit tests. No total was recorded for the last two. CatBoost was never fitted on project data.

## 2. The three data windows, never mixed

| Name used here | Days | Payments | Frauds | Reviews at 1% | Role |
|---|---|---:|---:|---:|---|
| **Research windows** | 41–100, inside training | 187,435 | 7,371 | 1,848 | Used again and again to compare setups |
| **Development validation** | 102–140 | 115,790 | 4,551 | 1,143 | Chose A0, then checked N3 once |
| **Final test** | 142–181 | 112,780 | 3,823 | 1,106 | The only independent test. Run once on 26 December 2026, after this index was made, and closed ([report](../../results/final-test/S5_REPORT.md)) |

## 3. Phase by phase

"Development evidence" means the days were also used to make choices.

### Phase 1 and 2: the released model, A0

| | |
|---|---|
| **Question** | Does a trained model beat a simple rule at the same number of reviews? Is a complex model worth it? |
| **Setups** | Amount rule. Logistic regression with C = 0.1, 1, 10. Four shallow trees. LightGBM, 16 settings searched. 16 inputs, one-hot |
| **Method** | Fit on 354,324 training payments. LightGBM settings chosen on the last 20% of training. Then one comparison at equal daily budgets. 2,000 day draws |
| **Data** | Training, then development validation. Three rolling windows inside training |
| **Results, of 1,143 reviews** | Rule 65, logistic 370 / 372 / 359, trees 381 / 384 / 372 / 322, **LightGBM 542** |
| **Uncertainty** | Precision 47.4% [42.7, 52.2]. Recall 11.9% [10.7, 13.2]. False positives per 1,000: 5.19 [4.72, 5.66] |
| **Did not work** | At 5%, LightGBM is not clearly better than logistic C = 1. It was worse than each simpler model on 2 to 7 of 39 days. Results differ a lot between windows |
| **Rule and decision** | All seven recall gains above zero, precision floor 40%, false positives at most 6. Passed: **D-008** |
| **Limits** | D-008's limits were set after seeing these results |
| **Reports** | [Phase 1](../../PHASE_1_RESULTS.md), [Phase 2](../../PHASE_2_RESULTS.md), [selection](../../PHASE_2_SELECTION.md) |
| **Commits** | `053619a`, `f5c18a1` (Phase 1); `086c6b2`, `437b9c4`, `0b8bfb8`, `a5b2984`, `9edb46b`, `10c026b` (Phase 2) |
| **Files** | `artifacts/p1_t5_full`, `p2_t2_lightgbm_full`, `p2_t3_stability_full`, `p2_t4_selection`. Hashes: [released.sha256](released.sha256) |
| **Repeat** | Commands in the Phase 1 and 2 reports |
| **Status** | A0 verified. Its scores were reproduced again in M4B. Most original files are lost, see section 4 |

### P-009 rough test

| | |
|---|---|
| **Question** | Do the columns we leave out carry signal? |
| **Setups** | LightGBM with 400 trees, with and without the masked `C`, `D`, `M`, distance and hour columns |
| **Data** | Training days 1–100. Tested on days 61–80 (609 reviews) and 81–100 (675) |
| **Results** | Current inputs 446 and 315. With the masked columns 588 and 585 |
| **Limits** | No intervals. A category mistake in one window. **Not a ReviewBound result:** the columns' timing is unproved, so they stay excluded |
| **Report and commit** | [Note](../2026-12-23-feature-headroom/README.md), `c7331a1` |
| **Status** | Scripts and printed output kept. No models were saved |

### M1: audit

| | |
|---|---|
| **Question** | Is A0 sound, and what should be tried? |
| **Method** | Reading, saved results, published research, and a timing check of unused columns on training days. **No fits** |
| **Findings** | At this budget no model can pass 25.1% recall. Features limit the result more than the algorithm. Card encoding looked wasteful |
| **Report and commit** | [Audit](../model-improvement-audit/M1_MODEL_AUDIT.md), [plan](../model-improvement-audit/EXPERIMENT_PLAN.md), `5ad42f5` |
| **Status** | Complete. Accepted |

### M2: features and runner

| | |
|---|---|
| **Question** | Can recent-behaviour inputs be built without looking ahead? |
| **Built** | 23 inputs in five families, three encodings, an isolated training file and a locked runner. **No fits** |
| **Checks** | 165,600 values match an independent calculator. 17 planted bugs were all caught. The old inputs come out identical |
| **Rules set** | [Six promotion rules](../m2-feature-engineering/EXPERIMENT_MATRIX.md#promotion-rules), before any training |
| **Report and commits** | [Report](../m2-feature-engineering/M2_REPORT.md), `757c103`, `4964937`, `f49c8e3`, `8b916ea`, `02d6826` |
| **Files** | `data/processed/m2-training-only`: payments `2fd39baf…`, labels `510c94b4…` |
| **Status** | Complete. Accepted |

### M3a: encoding and tree count

| | |
|---|---|
| **Question** | With the same 16 inputs, do encoding or tree count matter? |
| **Setups** | A0 to A5: three encodings, each with 626 or a chosen number of trees. 27 fits |
| **Data** | Research windows, 1,848 reviews |
| **Results** | A0 1,002, A1 970, **A2 1,115**, A3 1,090, A4 1,076, A5 1,083. A2 against A0: +113 [+48, +174] |
| **Did not work** | Choosing the tree count lost 32 and 25 frauds in two of three cases. Grouping rare values lost 39 against A2 |
| **Decision** | A2 becomes the base for M3b. Not promoted |
| **Report and commits** | [Report](../m3a-encoding-and-iterations/M3A_REPORT.md), [protocol](../m3a-encoding-and-iterations/PROTOCOL.md) and code `41c299c`, report `4f04d0e` |
| **Files** | `artifacts/experiments/m3a`, 44 files, 65 MB, list hash `1160d486…` |
| **Status** | Verified. In the private copy |

### M3b: where the gain comes from

| | |
|---|---|
| **Question** | Is A2's gain real, and does it survive when recent fitting days are missing? |
| **Setups** | A0 and A2 with 7, 14 or 28 fitting days removed. N1 to N4: with and without raw `card1` and behaviour. 51 fits |
| **Results, all days** | A0 1,002, A2 1,115, N1 1,078, N2 1,100, N3 1,075, N4 1,043 |
| **Results, last 28 days removed** | A0 535, A2 606, N1 600, N2 681, N3 647 |
| **Findings** | A2's gain is on cards with a known fraud. A2 finds fewer first observed positives than A0: 12 against 31. Behaviour inputs help only when recent days are missing: +75 [+33, +118] |
| **Did not work** | No behaviour setup clearly beat A2 with all days. Without the ten card proxies that helped most, A2's gain is no longer clear |
| **Report and commits** | [Report](../m3b-diagnostics-and-behaviour/M3B_REPORT.md), protocol `97cde8c`, code `e926e4a`, report `c368dd4` |
| **Files** | `artifacts/experiments/m3b`, 120 files, 193 MB, list hash `aca0b1b5…` |
| **Status** | Verified. In the private copy |

### M3b-2: which behaviour inputs matter

| | |
|---|---|
| **Question** | Does one family explain the gain? How much depends on card codes? |
| **Setups** | Five families added one at a time (B), removed one at a time (L), two combinations (C), two without card codes (P). 87 fits |
| **Results, all days / 28 removed** | B4 1,128 / 622. L5 1,124 / 648. P1 1,025 / 710. P2 972 / 682 |
| **Did not work** | No single family is a proven gain. Three of five written predictions were wrong. P1 and C3 fail promotion rules |
| **Decision** | A0, A2, B4, L5, N2 and N3 go to five seeds. P1 as a reference only |
| **Report and commits** | [Report](../m3b2-family-attribution/M3B2_REPORT.md), [all setups](../m3b2-family-attribution/results.md), protocol and code `d386db6`, report `6bedf97` |
| **Files** | `artifacts/experiments/m3b2`, 205 files, 411 MB, list hash `c59cc2cd…` |
| **Status** | Verified. In the private copy |

### M3c-1: five seeds, and its closure

| | |
|---|---|
| **Question** | Do the gains hold when each tree sees a random 90% of the rows? |
| **Setups** | A0, A2, B4, L5, N2, N3 and P1, five seeds, with and without the last 28 days. 210 fits |
| **Results, five-seed means** | All days: N2 1,120.0, B4 1,113.6, A2 1,110.8, L5 1,110.6, N3 1,067.2, P1 1,020.8, A0 992.6. 28 days removed: P1 713.2, **N3 666.6**, N2 656.2, L5 651.6, B4 622.2, A2 605.6, A0 530.8 |
| **Findings** | Five setups beat A0 for every seed. **N3, N2 and L5 cannot be told apart with recent days removed** |
| **Did not work** | N2's lead over L5 does not repeat. P1 fails rules 1, 2 and 4 |
| **Closure** | The sampled rows were rebuilt from the seeds: sizes match in all 131,460 trees, leaf counts in 839 of 840 checks |
| **Report and commits** | [Report and closure](../m3c1-seed-stability/M3C1_REPORT.md), protocol and code `7f3f025`, report `054cf7e`, closure `6936cf5` |
| **Files** | `artifacts/experiments/m3c1`, 492 files, 872 MB, list hash `e5f2b998…` |
| **Status** | Verified. In the private copy |

### M3c-2A: is CatBoost safe here?

| | |
|---|---|
| **Question** | Can CatBoost follow our rule that only earlier seconds count? |
| **Method** | 16 tests with planted errors, **on invented data only** |
| **Findings** | `has_time=True` lets one payment's label affect another in the same second. The default counter uses later payments. A safe setup exists, but drops 3% to 4% of fitting payments |
| **Decision** | Training on project data deferred, not authorised (P-021) |
| **Report and commit** | [Report](../m3c2-catboost/SAFETY_REPORT.md), `7e99163` |
| **Status** | Complete. Says nothing about how well CatBoost would do |

### M4A: choosing one candidate, and P-010

| | |
|---|---|
| **Question** | Which single setup should be checked? What was the old preprocessor file? |
| **Method** | Saved results only. **No fits on project data** |
| **Findings** | P-019 puts N3 first. The old preprocessor, `849525aa…`, was rebuilt byte for byte from today's file by removing one later-added list |
| **Withdrawn** | A first recommendation of L5, because its tie-break was written after the results |
| **Limits** | The original physical file was not recovered |
| **Report and commits** | [Report](../m4-model-selection/M4A_REPORT.md), [proof](../m4-model-selection/p010.py), `7b31a5c`, `24bb1bd`, safety corrections `8712bdd`. D-011 |
| **Status** | Complete. The proof was run again today and passes |

### M4B: one check of N3

| | |
|---|---|
| **Question** | Does N3 beat A0 on days 102–140? |
| **Method** | Protocol and limits fixed first. Two identical fits, all evidence frozen in Git, then labels opened once |
| **Results, of 1,143 reviews** | **N3 599, A0 542.** Recall +1.25 points [+0.16, +2.32]. Precision 52.4% [47.4, 57.4]. False positives 544 against 601. |
| **Weak spots** | Only +10 in the second half. With 7-day blocks the interval touches zero. 59 fewer frauds in product C |
| **Decision** | All rules passed. **D-012: approved for preparation and nomination, not active** |
| **Report and commits** | [Report](../m4-model-selection/M4B_REPORT.md), protocol `8712bdd`, run `4945350`, frozen evidence `19a00cf`, result `0d40270` |
| **Files** | `data/processed/m4b`. Hashes in [m4b_frozen.json](../m4-model-selection/m4b_frozen.json) |
| **Status** | Verified. In the private copy. **Closed: it cannot run again** |

## 4. Missing, incomplete or unprotected

| Item | State |
|---|---|
| **Original Phase 1 and 2 files** | **Lost** on or before 2 December, when a cleanup followed folder links. The models, metrics and review lists were rebuilt and match. A0's model file is byte-identical |
| **Three original files that survived** | The clean-checkout P2-T4 results in `data/processed/p2-t5-clean`. Now in the private copy |
| **Original stability report** `09301f7d…` | **Not recoverable.** The rebuilt one is `7a624b99…`. Its results match the published tables |
| **Original preprocessor file** | Not recovered. Its exact bytes can be rebuilt (D-011) |
| **Logistic and tree models** | Exist only as rebuilt files, in the folder `ReviewBound-Reconstruction` beside the repository. Now in the private copy |
| **9 tree-count fits in M3a** | By design, only the chosen count was kept |
| **P-009 models and scores** | Never saved. The scripts can repeat them, with approval |
| **Trained CatBoost test models** | Not kept as evidence. The tests can be run again |
| **Saved review databases (PostgreSQL)** | **In no backup.** They hold replays, decisions and reveals. Not touched in this task |
| **Razorpay Test Mode receipts** | Their temporary database is gone. Screenshots and the written record remain |
| **Raw dataset** | In no backup, on purpose. It can be downloaded again and checked by hash |
| **Settings files (`.env`)** | In no backup, on purpose |

## 5. Private files

Never in Git. Full steps: REPRODUCIBILITY.md.

| Group | Contents | Size |
|---|---|---:|
| M4B | N3 model, category codes, scores, reasons, payments, labels, time log | 21 MB |
| Released A0 | Model, preprocessors, reports, Policy Lab release | 9 MB |
| Research models | 366 models with scores, settings, metrics and hashes | 1.5 GB |
| Rebuilt baselines | Logistic, tree and LightGBM models and reports | 15 MB |
| Training-only file | Payments and labels of the training period | 32 MB |
| Screens with dataset rows | T1 audit images | 16 MB |

**Copied today:** 1,005 files, 1.64 GB, to `ReviewBound-Backups/private/20261225-121631`. Every file was read back and matches. **It is on the same disk, so it protects against accidents, not against losing the laptop.**
