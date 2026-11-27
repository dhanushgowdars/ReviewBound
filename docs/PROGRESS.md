# Progress

**Phase:** 2 — model improvement and policy evidence. **Next task:** P2-T4 paired day-bootstrap comparisons, error analysis and documented model/policy selection. **Code status:** P2-T3 completed all 128 frozen rolling-origin/ablation/ranker results and identity slices; material temporal and feature sensitivity is documented, but no model or operating capacity is selected. Final-test labels remain unopened.
**Working branch:** `phase2/model-improvement`. Use one commit per Phase 2 task and one pull request at the phase gate.

## Done

- P2-T3 recovered the uninterrupted full run launched as `.venv\Scripts\python.exe -m pipeline.evaluate_stability --mode full` under parent/worker PIDs `23436` / `27668`. It exited successfully after `4,691.043760` seconds; no restart or selective recomputation occurred. The ignored full report and manifest reconcile all 128 planned results (four cohorts × four feature variants × eight frozen rankers), both exact source hashes, all four capacities, identity slices and zero convergence warnings. The report SHA-256 is `09301f7d95e0fe5aac950a904ec26c74ab2c8b09b0846b6dfe2af27dcd92f671`. Earlier-window results are retrospective stability checks using later-established settings, not historical model-selection simulations, and remain subject to the documented label-delay limitation.
- P2-T2 pinned CPU `lightgbm==4.6.0` while preserving all existing requirements. The chronological search used a 283,459-row prefix and 70,865-row tail with the timestamp boundary `6,918,131 < 6,918,138`; search preprocessing fit the prefix only. All 16 prespecified configurations completed and were retained. The frozen tail-AP rule selected 31 leaves, depth 8, learning rate 0.07 and `min_child_samples=100` at 626 iterations (tail AP `0.19258062096864453`). Preprocessing and the model were then refit on all 354,324 training rows using exactly 626 estimators, with no validation-label input to search, preprocessing, stopping or refit. On P-006 validation the risk score reached AP `0.24563781686773736` and uncalibrated Brier `0.03331202661047502`; this does not select a final model or establish calibration. Saved artifacts reloaded 115,790 scores with maximum absolute difference `0.0` at `rtol=0`, `atol=1e-12`.
- P2-T1 trained exactly four sparse shallow-tree references (`max_depth={3,4}` × `min_samples_leaf={100,500}`, seed `20261126`, Gini, `class_weight=None`) after fitting the existing preprocessor only on 354,324 training rows. All used the P-006 115,790-row validation cohort and shared allocator at the Phase 1 capacity grid. The new label-aware oracle ceiling runs only after each queue is frozen, validates exact daily slot counts, and reports ceiling recall plus actual-found / maximum-found. Smoke and full artifacts are separate from Phase 1 under ignored `artifacts/p2_t1_tree_*`; the full report embeds the preserved Phase 1 aggregate reference without overwriting it. No final model/capacity selection, LightGBM run or final-test label access occurred.
- The restored raw inputs were verified before P2-T1 resumed: transaction SHA-256 `3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642` and identity SHA-256 `b63c725d8377be90a995268d97f347c17d456b95db45807adcf9f59cd603c37c`, both matching `docs/DATA_INVENTORY.md`; both remain ignored and untracked.
- Phase 2 planning began from clean `main` at `d9cbc014204912492d78a426e50846d6a3595c2c`, exactly matching `origin/main` after Phase 1 PR #5 merged. `docs/phases/phase-2.md` freezes five bounded tasks, the four-tree reference, the 16-configuration CPU LightGBM search, chronological training-tail early stopping/refit protocol, exact rolling folds and ablations, paired-day selection evidence, budget prerequisite, calibration boundary and stop rule before experiments run.
- Phase 1 owner-review preparation inspected the complete branch diff against `origin/main`: 24 expected Phase 1 source, test, contract/decision, dependency and documentation files; no deleted or weakened tests, tracked ignored-path content, raw data or generated artifacts. The existing aggregate coefficient audit had zero excluded-field matches. Its largest magnitudes were masked `card1` one-hot associations, documented in `docs/PHASE_1_RESULTS.md` as possible sparse proxy memorization/instability, not verified identity or causal evidence. No training was rerun and no transaction row was exported.
- P1-T6 closed the integration and provenance gaps. A synthetic CSV acceptance test now exercises the real `stream_run_data` path with explicit fixture contracts, spies on actual label-access calls, proves chronological history across the train/validation boundary and complete timestamp groups, excludes boundary-day validation labels before loader invocation, and observes no final-test label access. Production hash/count checks remain unchanged.
- P1-T6 manifests now hash all 13 participating source/contract/dependency files, record Python runtime details, and hash the serialized preprocessor and three models. Reloading those files reproduced all validation decision-function risk scores exactly (`max_abs_difference=0.0`, `rtol=0`, `atol=1e-12`).
- P1-T6 clean-checkout reproduction at `f5c18a1b3a59ce4834f4fbe5c5a8ea1d08317713` used a separate CPython 3.14.7 environment with all seven exact `requirements.txt` pins. All 46 tests passed and the full 115,790-row validation comparison, including every selected-ID hash, matched the prior deterministic P1-T5 result exactly. Full evidence and commands are in `docs/PHASE_1_RESULTS.md`. No PR, merge or tag was created.

- Prepared the ReviewBound starter pack from the owner's locked final blueprint, without changing the blueprint text.
- Saved the approved ReviewBound roadmap in `docs/ROADMAP.md` and recorded the name and scope decisions (P0-T0).
- Defined Phase 0 and Phase 1 tasks and checks. Dataset access, model quality, and payment integration have not been verified.
- Documented the official IEEE-CIS source, owner acceptance requirement, local storage and acquisition steps in `docs/DATA_ACCESS.md`.
- Checked current Razorpay Test Mode/webhook documentation and wrote the separate integration boundary in `docs/RAZORPAY_TEST_MODE.md` (P0-T5 documentation). Account-specific event receipt is pending.
- Added a local-only aggregate dataset inventory script with three passing synthetic fixture tests (P0-T3 implementation).
- Initialized the local ReviewBound Git repository on `main` for the P0-T1 local setup. Verified the blueprint checksum and ignore rules for raw data, processed data, `.env`, and artifacts.
- P0-T1 starter commit `89f40614e5411d4f9fcba7e472b3bc2e4c4dc9f7` was pushed to `origin/main`; a fresh fetch showed `main...origin/main` at `0 0` before P0-T1a branched.
- P0-T1a replaced the inventory tests' Windows-unwritable temporary directories with automatically cleaned directories under ignored `data/processed/`; all three assertions remain unchanged. Task commit: `fix: use writable inventory test fixtures` on `phase0/fix-inventory-tempdir` (hash from `git rev-parse HEAD` after commit).
- PR #1 was merged into `main` as `711aa02ed0d92f117d5b40fafc49a70856e7fe65`. A fresh fetch found local `main` and `origin/main` identical before branching for P0-T2.
- P0-T2 access gate passed as of 26 November 2026: the owner reports accepting the IEEE-CIS terms through Kaggle's Late Submission flow, and both required training CSV paths exist locally. Both are ignored and untracked. No CSV contents were opened in this task. Task commit reference: `docs: record IEEE-CIS data access gate` on `phase0/data-access-gate`.
- PR #2 was merged into `main` as `47a2b8f748482a08fa6214d8ee674c0915822e79`. A fresh fetch found local `main` and `origin/main` identical before branching for P0-T3.
- P0-T3 real-data inventory completed on 26 November 2026 with the existing script. The ignored local manifest reports 590,540 transaction rows, 144,233 identity rows, 446,307 transactions without identity (75.576%), and 20,663 rows with the dataset fraud label. Source hashes, schema, join counts, and relative time bounds are in `docs/DATA_INVENTORY.md`. No raw rows or credentials were committed. Task commit reference: `docs: record real IEEE-CIS inventory` on `phase0/real-data-inventory`.
- PR #3 was merged into `main` as `56aabd41134ec0321ceb3061380d5aff50d8030c`. A fresh fetch showed clean local `main` equal to `origin/main` (`0 0`) before branching for P0-T4.
- P0-T4 defined scoring-time provenance, allowed fields, missing-identity and time-tie rules, chronological 60/20/20 boundaries, daily review policy, equal-capacity evaluation, uncertainty, and a frozen final-test procedure in `docs/FEATURE_CONTRACT.md` and `docs/EVALUATION_CONTRACT.md`. A read-only `TransactionDT` aggregate scan found cuts at 8,745,772 and 12,192,842 relative seconds (354,324 / 118,108 / 118,108 rows). The 120-day negative-label window makes this a retrospective benchmark, not a historical live-training claim. Task commit reference: `docs: define Phase 0 feature and evaluation contracts` on `phase0/finish-feasibility`.
- At the owner's request, recorded Buildathon participant lessons in `docs/PROPOSALS.md`: merchant-impact wording within F8/F10, a required F11 graceful-failure walkthrough example with an audit record, and rehearsal of a missed case and unnecessary review with evidence limits. Return-risk modeling, real abuse-ring claims from masked fields, and Slack alerts remain deferred proposals, not added features. Documentation commit reference: `docs: retain Buildathon feedback lessons` on `phase0/finish-feasibility`.
- P0-T5: the owner confirmed on 26 November 2026 that Test Mode is enabled and the API keys, Webhooks, and Capture and refund settings links are visible in the dashboard. Current official Razorpay webhook setup and endpoint restrictions were checked and recorded in `docs/RAZORPAY_TEST_MODE.md`. This verifies settings access, not key values, capture policy, webhook setup, or event handling. Task commit reference: `docs: record Test Mode feasibility boundary` on `phase0/finish-feasibility`.
- PR #4 merged the Phase 0 branch into `main` as `8b0e2c202b18ca8c38b1a350cd005f44496ad80f`. A fresh fetch found clean local `main` equal to `origin/main` (`0 0`) before branching for Phase 1.
- P1-T1 implemented `pipeline/split.py` and six meaningful split tests. The split uses only relative `TransactionDT`, keeps all equal-time rows in one period, checks the frozen source hash against the written inventory and split boundaries/counts against the evaluation contract, and writes only an aggregate manifest under ignored `data/processed/`. The permitted local run returned 354,324 train, 118,108 validation, and 118,108 final-test rows with disjoint time ranges. No real-file `isFraud` values were used or inspected. Task commit reference: `feat: add frozen temporal split manifest` on `phase1/evidence-core`.
- P1-T2 implemented `core/features.py` with `FeatureReplay.process_timestamp(complete_group)` and `batch_features(rows)`. Both use the same current-row allowlist and strictly earlier transaction history for nonmissing `card1` and complete `(card1, addr1, P_emaildomain)` keys. A whole timestamp group scores against one history snapshot; batch output is returned in input order after deterministic time/ID ordering. Missing keys have missing history; a present key with no prior rows has count 0 and mean missing; prior missing amounts increment transaction count without affecting the observed-amount mean, while a real zero amount yields mean 0.0. Seven synthetic timeline tests passed. No labels, identity fields, raw time, or transaction IDs enter model features. Task commit reference: `feat: add point-in-time feature replay` on `phase1/evidence-core`.
- P1-T3 implemented `fit_preprocessor(train_rows)` and a reusable `FittedPreprocessor.transform(rows)` using the P1-T2 current-field allowlist plus its four history fields. Numeric median imputation, standard scaling, all-column missing indicators, and one-hot category encoding are fitted on training vectors only; all-missing numeric training columns use a stable zero fill, and numeric-looking masked card/address values remain categorical. Unknown categories are ignored with the same output schema; extra labels, IDs, raw times, and identity fields are never read. Output is CSR sparse. `rank_rule(vector)` returns a deterministic amount-relative score and actual-value reasons, with proxy observed mean preferred over card1 observed mean and no fitted threshold. The owner permitted one dependency manifest; `requirements.txt` pins the seven packages actually installed into ignored `.venv` on Python 3.14.7, and the P1-T3 allowed-files line was amended accordingly. Task commit reference: `feat: add train-fitted preprocessing and rule baseline` on `phase1/evidence-core`.

- P1-T4 implemented `allocate_daily(rows, capacity, *, closed_before)` in `core/review_policy.py` and `evaluate_selection(selected_ids, cohort_ids, evaluation_labels)` in `pipeline/metrics.py`. The allocator validates the entire cohort, requires every included relative day to have closed, uses exact rational slot arithmetic from decimal capacity spelling, and orders by descending score / ascending time / numeric ID. Immutable selections retain the unchanged score, day, time, rank, capacity, `daily-top-share-v1` policy version and readable reason. Rule and alternative synthetic scores use this same allocator. Labels are never read by allocation. The separate metrics API validates unique IDs, exact label/cohort correspondence and binary labels, returns counts plus found/missed positive IDs, and represents undefined ratios as `None`. Synthetic hand-worked example: 8 rows, positives 1/3/4, selected 1/2/4 at capacity 0.375; reviewed 3, TP 2, FP 1, FN 1, TN 4, precision and recall 2/3, FP per 1,000 = 125. No training, cost calculation, real benchmark evaluation or final-test label access. Task commit reference: `feat: add shared daily review policy and label metrics` on `phase1/evidence-core` (resolve hash with `git log -1 --format=%H --grep='feat: add shared daily review policy and label metrics'`).
- P1-T4a implemented owner-approved P-006 as D-007. `pipeline/cohort.py` constructs validation days 102–140 and final-test days 142–181 from `TransactionID` and `TransactionDT` only, preserves the frozen split, validates exact eligible and boundary-day exclusion counts, exposes only eligible IDs to a supplied label loader, and writes aggregate `data/processed/cohort_manifest.json` without row membership. Excluded rows remain usable only as earlier unlabeled history. The real aggregate scan reconciled validation `115,790 + 1,892 + 426 = 118,108` and final test `112,780 + 2,574 + 2,754 = 118,108`; no real label was accessed. Task commit reference: `feat: add approved complete-day evaluation cohort` on `phase1/evidence-core` (resolve hash with `git log -1 --format=%H --grep='feat: add approved complete-day evaluation cohort'`).
- P1-T5 streamed the required CSV fields through complete timestamp groups and the existing `FeatureReplay`, stopping after exactly 472,432 train-plus-validation rows without reading a final-test row. Preprocessing fit only the 354,324 training vectors (342,336 label 0; 11,988 label 1), producing 12,967 sparse features. The predefined L2/liblinear grid (`C=0.1, 1, 10`, balanced class weights, seed 20,261,126, tolerance `1e-4`, maximum 1,000 iterations) converged in 17 / 26 / 32 iterations with no warnings. All candidates, the historical-amount rule and amount-only ranking were evaluated through the same allocator on 115,790 eligible validation rows. Aggregate reports and fitted artifacts are ignored under `artifacts/p1_t5_*`; no row-level prediction file was written. Task commit reference: `feat: train and evaluate logistic validation baselines` on `phase1/evidence-core` (resolve hash with `git log -1 --format=%H --grep='feat: train and evaluate logistic validation baselines'`).

## P1-T5 validation results

These are retrospective **validation** results for complete relative days 102–140, not final-test or production results. The cohort contains 4,551 positive dataset labels and 111,239 negative labels (3.930391% prevalence). Logistic outputs remain **risk scores**; their Brier scores assess uncalibrated outputs and do not establish calibration. No operating capacity is selected.

| Ranker | Average precision | Uncalibrated Brier |
| --- | ---: | ---: |
| Logistic `C=0.1` | 0.184523766 | 0.177350280 |
| Logistic `C=1` | 0.183934417 | 0.173399001 |
| Logistic `C=10` | 0.180226402 | 0.174469585 |
| Historical-amount rule | 0.051386328 | undefined |
| Amount only | 0.047935658 | undefined |

| Ranker | Capacity | Reviewed | TP | FP | FN | TN | Precision | Recall | FP / 1,000 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Logistic `C=0.1` | 0.5% | 562 | 194 | 368 | 4,357 | 110,871 | 0.345196 | 0.042628 | 3.178167 |
| Logistic `C=0.1` | 1% | 1,143 | 370 | 773 | 4,181 | 110,466 | 0.323710 | 0.081301 | 6.675879 |
| Logistic `C=0.1` | 2% | 2,299 | 706 | 1,593 | 3,845 | 109,646 | 0.307090 | 0.155131 | 13.757665 |
| Logistic `C=0.1` | 5% | 5,773 | 1,421 | 4,352 | 3,130 | 106,887 | 0.246146 | 0.312239 | 37.585284 |
| Logistic `C=1` | 0.5% | 562 | 191 | 371 | 4,360 | 110,868 | 0.339858 | 0.041969 | 3.204076 |
| Logistic `C=1` | 1% | 1,143 | 372 | 771 | 4,179 | 110,468 | 0.325459 | 0.081740 | 6.658606 |
| Logistic `C=1` | 2% | 2,299 | 688 | 1,611 | 3,863 | 109,628 | 0.299261 | 0.151176 | 13.913119 |
| Logistic `C=1` | 5% | 5,773 | 1,438 | 4,335 | 3,113 | 106,904 | 0.249091 | 0.315975 | 37.438466 |
| Logistic `C=10` | 0.5% | 562 | 189 | 373 | 4,362 | 110,866 | 0.336299 | 0.041529 | 3.221349 |
| Logistic `C=10` | 1% | 1,143 | 359 | 784 | 4,192 | 110,455 | 0.314086 | 0.078884 | 6.770878 |
| Logistic `C=10` | 2% | 2,299 | 671 | 1,628 | 3,880 | 109,611 | 0.291866 | 0.147440 | 14.059936 |
| Logistic `C=10` | 5% | 5,773 | 1,413 | 4,360 | 3,138 | 106,879 | 0.244760 | 0.310481 | 37.654374 |
| Historical-amount rule | 0.5% | 562 | 33 | 529 | 4,518 | 110,710 | 0.058719 | 0.007251 | 4.568616 |
| Historical-amount rule | 1% | 1,143 | 65 | 1,078 | 4,486 | 110,161 | 0.056868 | 0.014283 | 9.309958 |
| Historical-amount rule | 2% | 2,299 | 118 | 2,181 | 4,433 | 109,058 | 0.051327 | 0.025928 | 18.835823 |
| Historical-amount rule | 5% | 5,773 | 329 | 5,444 | 4,222 | 105,795 | 0.056989 | 0.072292 | 47.016150 |
| Amount only | 0.5% | 562 | 24 | 538 | 4,527 | 110,701 | 0.042705 | 0.005274 | 4.646343 |
| Amount only | 1% | 1,143 | 57 | 1,086 | 4,494 | 110,153 | 0.049869 | 0.012525 | 9.379048 |
| Amount only | 2% | 2,299 | 209 | 2,090 | 4,342 | 109,149 | 0.090909 | 0.045924 | 18.049918 |
| Amount only | 5% | 5,773 | 475 | 5,298 | 4,076 | 105,941 | 0.082280 | 0.104373 | 45.755247 |

## P2-T1 shallow-tree validation results

These are additional retrospective **validation risk-score** references on the same P-006 cohort, not a selected model. The prevalence-only Brier reference remains `0.03775911473639994`.

| Tree | Average precision | Uncalibrated Brier |
| --- | ---: | ---: |
| Depth 3, leaf 100 | 0.129332283 | 0.035632327 |
| Depth 3, leaf 500 | 0.133964092 | 0.035565186 |
| Depth 4, leaf 100 | 0.137630328 | 0.035478137 |
| Depth 4, leaf 500 | 0.147475245 | 0.035434735 |

| Tree | Capacity | Reviewed | TP | FP | FN | TN | Precision | Recall | FP / 1,000 | Maximum found | Ceiling recall | Actual / maximum |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Depth 3, leaf 100 | 0.5% | 562 | 182 | 380 | 4,369 | 110,859 | 0.323843 | 0.039991 | 3.281803 | 562 | 0.123489 | 0.323843 |
| Depth 3, leaf 100 | 1% | 1,143 | 381 | 762 | 4,170 | 110,477 | 0.333333 | 0.083718 | 6.580879 | 1,143 | 0.251154 | 0.333333 |
| Depth 3, leaf 100 | 2% | 2,299 | 696 | 1,603 | 3,855 | 109,636 | 0.302740 | 0.152933 | 13.844028 | 2,299 | 0.505164 | 0.302740 |
| Depth 3, leaf 100 | 5% | 5,773 | 1,101 | 4,672 | 3,450 | 106,567 | 0.190715 | 0.241925 | 40.348908 | 4,457 | 0.979345 | 0.247027 |
| Depth 3, leaf 500 | 0.5% | 562 | 185 | 377 | 4,366 | 110,862 | 0.329181 | 0.040650 | 3.255894 | 562 | 0.123489 | 0.329181 |
| Depth 3, leaf 500 | 1% | 1,143 | 384 | 759 | 4,167 | 110,480 | 0.335958 | 0.084377 | 6.554970 | 1,143 | 0.251154 | 0.335958 |
| Depth 3, leaf 500 | 2% | 2,299 | 689 | 1,610 | 3,862 | 109,629 | 0.299696 | 0.151395 | 13.904482 | 2,299 | 0.505164 | 0.299696 |
| Depth 3, leaf 500 | 5% | 5,773 | 1,092 | 4,681 | 3,459 | 106,558 | 0.189156 | 0.239947 | 40.426634 | 4,457 | 0.979345 | 0.245008 |
| Depth 4, leaf 100 | 0.5% | 562 | 164 | 398 | 4,387 | 110,841 | 0.291815 | 0.036036 | 3.437257 | 562 | 0.123489 | 0.291815 |
| Depth 4, leaf 100 | 1% | 1,143 | 372 | 771 | 4,179 | 110,468 | 0.325459 | 0.081740 | 6.658606 | 1,143 | 0.251154 | 0.325459 |
| Depth 4, leaf 100 | 2% | 2,299 | 698 | 1,601 | 3,853 | 109,638 | 0.303610 | 0.153373 | 13.826755 | 2,299 | 0.505164 | 0.303610 |
| Depth 4, leaf 100 | 5% | 5,773 | 1,192 | 4,581 | 3,359 | 106,658 | 0.206478 | 0.261920 | 39.563002 | 4,457 | 0.979345 | 0.267444 |
| Depth 4, leaf 500 | 0.5% | 562 | 174 | 388 | 4,377 | 110,851 | 0.309609 | 0.038233 | 3.350894 | 562 | 0.123489 | 0.309609 |
| Depth 4, leaf 500 | 1% | 1,143 | 322 | 821 | 4,229 | 110,418 | 0.281715 | 0.070754 | 7.090422 | 1,143 | 0.251154 | 0.281715 |
| Depth 4, leaf 500 | 2% | 2,299 | 656 | 1,643 | 3,895 | 109,596 | 0.285341 | 0.144144 | 14.189481 | 2,299 | 0.505164 | 0.285341 |
| Depth 4, leaf 500 | 5% | 5,773 | 1,175 | 4,598 | 3,376 | 106,641 | 0.203534 | 0.258185 | 39.709820 | 4,457 | 0.979345 | 0.263630 |

## P2-T2 LightGBM search and validation results

The search below ran only on the chronological training prefix/tail. Every configuration used CPU GBDT, binary objective, average-precision early stopping, at most 2,000 estimators, patience 100, four threads, seed `20261126` for all LightGBM seeds, `subsample=1`, `colsample_bytree=1`, no class weighting, deterministic mode and forced column-wise learning.

| Leaves | Depth | Learning rate | Min child | Status | Best iteration | Tail AP |
| ---: | ---: | ---: | ---: | --- | ---: | ---: |
| 15 | 4 | 0.03 | 100 | OK | 693 | 0.180544903 |
| 15 | 4 | 0.03 | 500 | OK | 323 | 0.180919778 |
| 15 | 4 | 0.07 | 100 | OK | 523 | 0.181478951 |
| 15 | 4 | 0.07 | 500 | OK | 188 | 0.181668308 |
| 15 | 8 | 0.03 | 100 | OK | 491 | 0.181847803 |
| 15 | 8 | 0.03 | 500 | OK | 194 | 0.187384433 |
| 15 | 8 | 0.07 | 100 | OK | 209 | 0.182113740 |
| 15 | 8 | 0.07 | 500 | OK | 133 | 0.188855468 |
| 31 | 4 | 0.03 | 100 | OK | 59 | 0.166295965 |
| 31 | 4 | 0.03 | 500 | OK | 356 | 0.179475939 |
| 31 | 4 | 0.07 | 100 | OK | 202 | 0.176167015 |
| 31 | 4 | 0.07 | 500 | OK | 132 | 0.178704060 |
| 31 | 8 | 0.03 | 100 | OK | 261 | 0.185583835 |
| 31 | 8 | 0.03 | 500 | OK | 193 | 0.180021055 |
| **31** | **8** | **0.07** | **100** | **Selected** | **626** | **0.192580621** |
| 31 | 8 | 0.07 | 500 | OK | 176 | 0.180619728 |

The refitted candidate remains an uncalibrated **risk score**. The P-006 validation cohort contains 4,551 positive and 111,239 negative dataset labels; AP is `0.24563781686773736`, Brier is `0.03331202661047502`, and the prevalence-only Brier reference is `0.03775911473639994`.

| Capacity | Reviewed | TP | FP | FN | TN | Precision | Recall | FP / 1,000 | Maximum found | Ceiling recall | Actual / maximum |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.5% | 562 | 290 | 272 | 4,261 | 110,967 | 0.516014 | 0.063722 | 2.349080 | 562 | 0.123489 | 0.516014 |
| 1% | 1,143 | 542 | 601 | 4,009 | 110,638 | 0.474191 | 0.119095 | 5.190431 | 1,143 | 0.251154 | 0.474191 |
| 2% | 2,299 | 869 | 1,430 | 3,682 | 109,809 | 0.377990 | 0.190947 | 12.349944 | 2,299 | 0.505164 | 0.377990 |
| 5% | 5,773 | 1,558 | 4,215 | 2,993 | 107,024 | 0.269877 | 0.342342 | 36.402107 | 4,457 | 0.979345 | 0.349562 |

The preserved Phase 1 and P2-T1 reports loaded by hash. LightGBM has higher AP and recall at every reported capacity than those references, but greater complexity is not retained until P2-T3 stability/ablation and P2-T4 paired-day evidence and budget requirements are satisfied.

## P2-T3 retrospective stability and ablation results

Every cell below is `average precision / recall at 1% daily capacity`. `L0.1`, `L1` and `L10` are the three frozen logistic configurations; `T3/100`, `T3/500`, `T4/100` and `T4/500` are the four frozen shallow trees; `GBM` is the P2-T2 LightGBM configuration at exactly 626 iterations. The ignored full report retains every Brier score, all confusion counts, precision, recall, false positives per 1,000, ceiling efficiency and both identity slices at 0.5%, 1%, 2% and 5%. Earlier folds reuse settings established later and are retrospective stability checks, not historical model-selection simulations.

| Evaluation days | Variant | L0.1 | L1 | L10 | T3/100 | T3/500 | T4/100 | T4/500 | GBM |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 41–60 | Full | .187098 / .092094 | .182422 / .089151 | .174855 / .087468 | .147632 / .086207 | .150878 / .084525 | .151780 / .087889 | .162193 / .085786 | .292487 / .139193 |
| 41–60 | No history | .191315 / .092935 | .185572 / .091253 | .177905 / .085366 | .147632 / .086207 | .150878 / .084525 | .151780 / .087889 | .162193 / .085786 | .293104 / .136249 |
| 41–60 | No cards | .110820 / .028175 | .111153 / .026913 | .111446 / .027754 | .124176 / .053827 | .123625 / .054247 | .132280 / .073591 | .144695 / .077376 | .231665 / .108074 |
| 41–60 | No cards/history | .109557 / .029857 | .109863 / .027754 | .109994 / .027334 | .129236 / .077376 | .128056 / .080320 | .121807 / .062658 | .143041 / .076114 | .191675 / .094197 |
| 61–80 | Full | .153448 / .069364 | .161975 / .075915 | .165626 / .074759 | .108940 / .077457 | .127066 / .083622 | .125442 / .086705 | .154910 / .101734 | .353530 / .154143 |
| 61–80 | No history | .163171 / .071676 | .169283 / .081310 | .172041 / .077071 | .108940 / .077457 | .127066 / .083622 | .125442 / .086705 | .154910 / .101734 | .351550 / .155684 |
| 61–80 | No cards | .102068 / .017341 | .103246 / .021195 | .103735 / .025048 | .117673 / .065125 | .117454 / .059345 | .156023 / .082852 | .153878 / .081696 | .262828 / .106358 |
| 61–80 | No cards/history | .108499 / .033141 | .108429 / .034297 | .108552 / .034297 | .115241 / .073988 | .115760 / .065896 | .130963 / .065896 | .132927 / .063198 | .168484 / .067052 |
| 81–100 | Full | .121833 / .070058 | .113176 / .073812 | .122654 / .076731 | .086347 / .050459 | .100400 / .069224 | .102010 / .082569 | .119569 / .072143 | .191423 / .113011 |
| 81–100 | No history | .135452 / .075897 | .124740 / .078816 | .137249 / .078399 | .086347 / .050459 | .106690 / .083820 | .096979 / .069224 | .129095 / .088407 | .185235 / .104254 |
| 81–100 | No cards | .088811 / .020434 | .091715 / .030025 | .094478 / .032110 | .100891 / .067973 | .096670 / .060884 | .105103 / .069641 | .106435 / .068807 | .149163 / .090492 |
| 81–100 | No cards/history | .101995 / .041284 | .106063 / .043369 | .108715 / .045455 | .087392 / .057548 | .102383 / .062135 | .096514 / .071726 | .118667 / .081318 | .132428 / .079233 |
| 102–140 | Full | .184524 / .081301 | .183934 / .081740 | .180226 / .078884 | .129332 / .083718 | .133964 / .084377 | .137630 / .081740 | .147475 / .070754 | .245638 / .119095 |
| 102–140 | No history | .191851 / .084157 | .191068 / .082619 | .187621 / .082839 | .129332 / .083718 | .133964 / .084377 | .137630 / .081740 | .154093 / .087893 | .247006 / .112283 |
| 102–140 | No cards | .130370 / .035597 | .131383 / .036695 | .131839 / .037354 | .124907 / .059328 | .124830 / .059328 | .140763 / .070534 | .136993 / .066359 | .201413 / .093826 |
| 102–140 | No cards/history | .142552 / .056691 | .144532 / .058668 | .145485 / .058009 | .129327 / .074269 | .129327 / .074269 | .140962 / .075148 | .137699 / .074050 | .172446 / .079103 |

The LightGBM risk-score details make the main findings explicit:

| Evaluation days | Variant | AP | Brier | Precision at 1% | Recall at 1% | FP / 1,000 at 1% | Ceiling efficiency at 1% |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 41–60 | Full | .292487 | .034325 | .586879 | .139193 | 4.055207 | .586879 |
| 41–60 | No history | .293104 | .034462 | .574468 | .136249 | 4.177037 | .574468 |
| 41–60 | No cards | .231665 | .036048 | .455674 | .108074 | 5.343126 | .455674 |
| 41–60 | No cards/history | .191675 | .036923 | .397163 | .094197 | 5.917469 | .397163 |
| 61–80 | Full | .353530 | .032980 | .656814 | .154143 | 3.388017 | .656814 |
| 61–80 | No history | .351550 | .033190 | .663383 | .155684 | 3.323175 | .663383 |
| 61–80 | No cards | .262828 | .035750 | .453202 | .106358 | 5.398133 | .453202 |
| 61–80 | No cards/history | .168484 | .037885 | .285714 | .067052 | 7.051615 | .285714 |
| 81–100 | Full | .191423 | .031234 | .401481 | .113011 | 5.915947 | .401481 |
| 81–100 | No history | .185235 | .031351 | .370370 | .104254 | 6.223459 | .370370 |
| 81–100 | No cards | .149163 | .032137 | .321481 | .090492 | 6.706692 | .321481 |
| 81–100 | No cards/history | .132428 | .032682 | .281481 | .079233 | 7.102065 | .281481 |
| 102–140 | Full | .245638 | .033312 | .474191 | .119095 | 5.190431 | .474191 |
| 102–140 | No history | .247006 | .033331 | .447069 | .112283 | 5.458157 | .447069 |
| 102–140 | No cards | .201413 | .034531 | .373578 | .093826 | 6.183608 | .373578 |
| 102–140 | No cards/history | .172446 | .035125 | .314961 | .079103 | 6.762242 | .314961 |

Material instability is present. Full-feature LightGBM AP varies from `.191423` to `.353530` across the earlier windows, with 1% recall from `.113011` to `.154143`; the P-006 values are `.245638` and `.119095`. Removing history alone has small, mixed effects and does not establish a stable benefit. Removing current masked-card fields reduces LightGBM AP in every cohort by roughly 18%–26% relative to full features; removing both cards and derived history reduces it by roughly 30%–52%. This sensitivity is a review concern because the masked attributes are not verified identities and may be unstable proxies; it is association evidence, not causation.

On P-006, the same full-feature LightGBM scores and parent queues split into 22,744 identity-present rows (2,516 positives; AP `.333500`; 1% parent-queue recall `.169714`) and 93,046 identity-missing rows (2,035 positives; AP `.124512`; recall `.056511`). All identity-slice row, reviewed and confusion counts reconcile exactly to their parent result at every capacity. Identity presence never enters a predictor, history grouping or allocator; the disparity is retrospective slice heterogeneity and does not justify an identity feature.

## Next

1. Run P2-T4's prespecified paired day-bootstrap comparisons, error analysis and documented model/policy selection when assigned; require the explicit analyst-budget assumption before choosing capacity.
2. Continue to treat every output as a risk score and defer calibration fitting while retaining calibration assessment.
3. Keep final-test labels unopened; no model or capacity is selected before P2-T4's evidence and explicit budget prerequisite.

## Open blockers

- P1-T5 validation is complete, but the owner's analyst budget and acceptable false-positive load remain unresolved. No final operating capacity or final model is selected here; that decision must be reviewed and frozen before final-test evaluation.
- The dataset has eventual labels but no per-row report or label-availability times. A 120-day negative-label rule cannot establish historical training-label availability; no prospective or live-retraining result may be claimed from this retrospective split.
- Test Mode dashboard access is confirmed, but no key value, selected capture policy, accepted public endpoint, configured webhook, test order/payment, or received event has been verified. F11 integration correctness remains unproven.

## Phase 0 gate assessment

| Written criterion | Assessment |
| --- | --- |
| Remote repository contains exact blueprint and Phase 0 artifacts | Verified and merged to `main` through PR #4. |
| Permitted dataset access confirmed or blocked explicitly | Confirmed by owner and local ignored-file checks (P0-T2). |
| Data inventory reproducible | Real aggregate run, source hashes, consistent counts, and three fixture tests (P0-T3). |
| Feature/evaluation contracts reviewable | Written with relative split boundaries and the 120-day label-availability limit (P0-T4); analyst capacity and costs remain unresolved for later selection. |
| Test Mode boundary documented | P0-T5 note distinguishes settings access from unverified webhook and payment behavior; no fraud ground truth or pre-capture claim. |

The written Phase 0 evidence gate was reviewed and merged through PR #4. It does not establish a working F11 adapter or authorize a claim of live payment intervention.

## Last checks

- P2-T3 recovery and final verification: the original full command exited `0` after `4,691.043760` seconds and was not restarted. Its report/manifest parsed successfully; the report hash matched the manifest, all 15 recorded source/contract/dependency hashes matched the current files, and exact settings were three rolling folds, four predictor sets, three logistic models, four trees, LightGBM at 626 iterations and four capacities. A structural audit reconciled all 128 parent results, identical per-cohort review counts, every confusion matrix and every identity-present/missing row/review/confusion split; every defined score/metric was finite and there were zero convergence warnings. The transaction and identity hashes remained `3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642` and `b63c725d8377be90a995268d97f347c17d456b95db45807adcf9f59cd603c37c`.
- P2-T3 tests/checks: `.venv\Scripts\python.exe -m unittest discover -s tests -p test_stability_ablation.py -v` ran 8 tests (`OK`), including a real synthetic CSV stream proving the final-test sentinel label never reaches label access. `.venv\Scripts\python.exe -m unittest discover -s tests` ran all 67 tests in 1.049 seconds (`OK`); focused `compileall`, `git diff --check` and the exact frozen-array audit passed. Blueprint SHA-256 remained `e5a09f0bb58feaa93be523e84c58a23b51d252dbffa373872caf723112f7e53b`. The complete task diff contains only the four P2-T3-authorized files; raw CSVs and smoke/full artifacts remain ignored and untracked.
- P2-T2 final verification: `.venv\Scripts\python.exe -m unittest discover -s tests -p test_lightgbm_contract.py` ran 7 tests in 0.058 seconds (`OK`); `.venv\Scripts\python.exe -m unittest discover -s tests` ran all 59 repository tests in 0.616 seconds (`OK`). Focused `compileall` and `git diff --check` passed. The blueprint SHA-256 remained `e5a09f0bb58feaa93be523e84c58a23b51d252dbffa373872caf723112f7e53b`; only the five P2-T2-authorized files changed, and raw CSVs plus smoke/full artifacts remained ignored and untracked.
- P2-T2 input/dependency gate: branch `phase2/model-improvement` began clean and synchronized (`0 0`). Transaction and identity SHA-256 values matched `docs/DATA_INVENTORY.md`; both raw paths remained ignored and untracked. `lightgbm==4.6.0` was installed into ignored `.venv`, preserving the other seven pins.
- P2-T2 test-first: `.venv\Scripts\python.exe -m unittest discover -s tests -p test_lightgbm_contract.py -v` initially failed because `pipeline.train_lightgbm` did not exist. After implementation, the focused tests cover the complete timestamp boundary, prefix-only preprocessing, exactly 16 unique configurations, deterministic AP/tie selection, all-row refit at the selected iteration count, absence of validation labels from the training interface, and fail-closed final-test label access.
- P2-T2 smoke: `.venv\Scripts\python.exe -m pipeline.evaluate_lightgbm --mode smoke` ran all 16 configurations with zero failures on a 16,000-row prefix / 4,000-row tail, selected 15 leaves / depth 8 / rate 0.07 / min child 100 at 477 iterations, and refit on all 20,000 smoke-training rows. Stream / search / refit / evaluation took 1.163891 / 4.814518 / 0.646195 / 0.564676 seconds. Reloaded artifacts reproduced all 7,503 smoke risk scores exactly.
- P2-T2 full: `.venv\Scripts\python.exe -m pipeline.evaluate_lightgbm --mode full` ran all 16 configurations with zero failures on the frozen 283,459-prefix / 70,865-tail split, selected the configuration and 626 iterations recorded above, refit on 354,324 rows and evaluated 115,790 P-006 rows. Stream / search / refit / evaluation took 12.795150 / 63.711627 / 11.592714 / 9.768211 seconds; available physical memory after those stages was 3,475,918,848 / 3,471,052,800 / 3,477,393,408 / 3,423,055,872 bytes. Reloaded artifacts reproduced all validation scores with maximum difference `0.0`.
- P2-T1 restored-input gate: both raw-file SHA-256 values matched `docs/DATA_INVENTORY.md`; `git check-ignore` matched `.gitignore:11:data/raw/` for both and `git ls-files` returned neither path.
- P2-T1 smoke: `.venv\Scripts\python.exe -m pipeline.evaluate_tree --mode smoke` used 20,000 training rows (19,438 label 0 / 562 label 1) and 7,503 separate smoke rows. Stream / fit / evaluation took 1.158532 / 0.659972 / 1.302094 seconds. All four trees completed and the Phase 1 reference loaded; smoke outputs are isolated under ignored `artifacts/p2_t1_tree_smoke/`.
- P2-T1 full: `.venv\Scripts\python.exe -m pipeline.evaluate_tree --mode full` used 354,324 training rows, 12,967 sparse features and 115,790 P-006 validation rows. Stream / fit / evaluation took 12.847385 / 16.892106 / 23.596207 seconds; available physical memory after those stages was 2,947,002,368 / 2,914,959,360 / 2,862,792,704 bytes. The preserved Phase 1 report loaded by hash and P2-T1 outputs were written separately under ignored `artifacts/p2_t1_tree_full/`.
- P2-T1 final verification: `.venv\Scripts\python.exe -m unittest discover -s tests -v` ran 52 tests in 0.527 seconds (`OK`); focused compileall and `git diff --check` passed. All four trees and all five preserved Phase 1 rankers had exact shared review counts of 562 / 1,143 / 2,299 / 5,773. Blueprint SHA-256 remained `e5a09f0bb58feaa93be523e84c58a23b51d252dbffa373872caf723112f7e53b`; raw CSVs and P2-T1 artifacts remained ignored and untracked.
- P2-T1 test-first: the new ceiling and tree test modules initially failed to import missing `evaluate_capacity_ceiling` and `pipeline.evaluate_tree`. After implementation, 3 ceiling tests and 3 tree tests passed. Before restoration, the first real smoke command failed only because `data/raw/train_transaction.csv` was absent and stopped before any source row or label access; after both restored hashes matched, the smoke and full runs above passed.
- P1-T6 test-first: after adding the new acceptance imports, `.venv\Scripts\python.exe -m unittest discover -s tests -p test_training_contract.py -v` initially failed because `verify_saved_artifacts` did not exist. After implementation, 6 focused tests passed in 0.264 seconds. The new CSV integration test patches only fixture `SplitContract`/`CohortRule` bindings and calls the real streamer; it observes 3 train, 3 eligible-validation, 2 ineligible-validation and 0 final-test label-access calls.
- P1-T6 working-tree verification: `.venv\Scripts\python.exe -m unittest discover -s tests -v` ran 46 tests in 0.394 seconds (`OK`); `.venv\Scripts\python.exe -m compileall -q core pipeline scripts tests` and `git diff --check` passed.
- P1-T6 clean-checkout setup used `git worktree add --detach data/processed/p1-t6-clean f5c18a1`, a raw-data junction to the permitted ignored local source, `uv venv --python C:\Python314\python.exe .venv`, and `uv pip install --python .venv\Scripts\python.exe -r requirements.txt`. The offline install attempt failed closed because `cloudpickle` was not cached; the normal install produced exactly the seven requirements pins without changing the manifest.
- P1-T6 clean checkout `.venv\Scripts\python.exe -m unittest discover -s tests -v`: 46 tests passed in 0.598 seconds. `.venv\Scripts\python.exe -m pipeline.evaluate_validation --mode full` converged all three candidates in 17 / 26 / 32 iterations with zero warnings. Streaming, fit/transform and evaluation took 12.872229 / 67.013066 / 36.469733 seconds; available memory was 2,497,974,272 / 2,467,672,064 / 2,485,256,192 bytes after streaming/training/evaluation.
- P1-T6 clean report comparison: all five ranker reports, 20 capacity result blocks and 20 selected-ID hashes were exactly equal to P1-T5; cohort core values were exactly equal. The new prevalence-only Brier reference is `0.03775911473639994`. Reloaded preprocessing/models reproduced 115,790 validation risk scores for each `C` with maximum absolute difference `0.0` at `rtol=0`, `atol=1e-12`. The checkout remained clean and recorded `working_tree_dirty=false`.

- P1-T5 test-first: `.venv\Scripts\python.exe -m unittest discover -s tests -p test_training_contract.py -v` initially failed with one import error because `pipeline.train_baseline` did not exist. After implementation, 4 tests passed (`OK`), proving train-only fitting, exclusion of IDs/times/labels and unrelated fields from predictors, eligible-validation filtering before label access, and a fail-closed final-test label guard.
- P1-T5 smoke reproduction: `.venv\Scripts\python.exe -m pipeline.evaluate_validation --mode smoke` used exactly the first 20,000 chronological training rows (19,438 label 0 / 562 label 1) and complete relative days 6–7 as a separate 7,503-row smoke slice. All `C=0.1 / 1 / 10` candidates converged without warnings in 7 / 8 / 9 iterations. Final recorded runtimes were 1.170126 seconds streaming, 0.882320 seconds fit/transform and 2.064866 seconds evaluation; 3,181,256,704 physical bytes were available after training. Outputs are labeled smoke and stored separately under ignored `artifacts/p1_t5_smoke/`.
- P1-T5 full reproduction: `.venv\Scripts\python.exe -m pipeline.evaluate_validation --mode full --repeat 2` processed exactly 472,432 train-plus-validation rows, fitted preprocessing on 354,324 training rows and evaluated 115,790 eligible validation rows. In run 1, streaming took 12.670959 seconds, fit/transform 66.973469 seconds and evaluation 36.409144 seconds; 2,435,067,904 physical bytes remained after training. Candidates converged without warnings in 17 / 26 / 32 iterations. Run 2 streaming and fit/transform took 12.812789 / 68.302883 seconds. Aggregate reports were exactly equal, maximum numeric difference `0.0` within the declared `1e-12` tolerance, and all selected-ID SHA-256 values matched. No row-level predictions were written.
- During the first full execution, review found that the new streamer inspected the first final-test timestamp solely to stop, without reading its label or features. Before finalizing, P1-T5 was tightened to stop at the frozen 472,432 train-plus-validation count instead; focused tests and both full repetitions above were rerun on the corrected code. No existing component or allowed-file scope changed.
- P1-T5 coefficient audit found zero excluded-field name matches for all candidates. The largest positive coefficient was the masked `card1=12473` indicator for each `C`; the largest negative was masked `card1=15651` for `C=0.1` and masked `card1=5465` for `C=1/10`. These are retrospective associations with masked attributes, not causal effects or verified identities.
- P1-T5 `.venv\Scripts\python.exe -m unittest discover -s tests -v`: all 44 repository tests passed (`OK`). `.venv\Scripts\python.exe -m compileall -q pipeline/train_baseline.py pipeline/evaluate_validation.py tests/test_training_contract.py` passed. The blueprint SHA-256 remained `e5a09f0bb58feaa93be523e84c58a23b51d252dbffa373872caf723112f7e53b`; raw data, processed manifests and all P1-T5 artifacts remained ignored and untracked. `git diff --check` passed with only the four P1-T5-authorized files changed.
- P1-T4a started clean on `phase1/evidence-core`; a fresh `git fetch origin phase1/evidence-core` succeeded and `git rev-list --left-right --count HEAD...origin/phase1/evidence-core` returned `0 0` before edits. The owner explicitly approved P-006, recorded as D-007.
- P1-T4a test-first: `.venv\Scripts\python.exe -m unittest discover -s tests -p test_cohort.py -v` initially failed with one import error because `pipeline.cohort` did not exist. After implementation, the same command passed 5 tests (`OK`) covering inclusive/exclusive boundaries, whole-day membership, unchanged frozen split assignment, exact reconciliation, ID/time-only source scanning, aggregate-only output, and exclusion before synthetic label access.
- P1-T4a local aggregate check: `.venv\Scripts\python.exe -m pipeline.cohort` succeeded and wrote ignored `data/processed/cohort_manifest.json`. Source SHA-256 matched `3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642`; frozen counts remained 354,324 / 118,108 / 118,108; validation reconciled 115,790 eligible + 1,892 day-101 + 426 day-141 excluded; final test reconciled 112,780 eligible + 2,574 day-141 + 2,754 day-182 excluded. The scan used only transaction IDs and relative times; no real label was read or exported.
- P1-T4a `.venv\Scripts\python.exe -m unittest discover -s tests -v`: all 40 repository tests passed (`OK`). `.venv\Scripts\python.exe -m compileall -q pipeline/cohort.py tests/test_cohort.py` passed. No model training or evaluation ran.
- P1-T4a blueprint SHA-256 remained `e5a09f0bb58feaa93be523e84c58a23b51d252dbffa373872caf723112f7e53b`, matching `docs/blueprint.sha256`; `git diff --check` passed. Only the seven authorized files changed. Raw files, `data/processed/cohort_manifest.json`, the split manifest and model artifacts matched ignore rules; `git ls-files -- data/raw data/processed artifacts` returned no output.
- Complete-day integration review (26 November 2026): a read-only `.venv\Scripts\python.exe -c ...` CSV scan accessed only `TransactionDT` and reconciled all 590,540 rows. Day 101 has 608 train and 1,892 validation rows; day 141 has 426 validation and 2,574 final-test rows; day 182 has 2,754 final-test rows and ends at the source maximum 15,811,131, 69 seconds before the next relative-day boundary. Proposed complete-day cohorts reconcile to the frozen periods: validation `115,790 + 1,892 + 426 = 118,108`; final test `112,780 + 2,574 + 2,754 = 118,108`. No labels or non-time columns were read, no model was trained, and final-test labels remain unopened. This evidence supported P-006, now accepted as D-007; split and allocator code remain unchanged.
- P1-T4 started with a clean worktree on `phase1/evidence-core`. The sandbox denied the initial fetch's `.git/FETCH_HEAD` write; the approved `git fetch origin phase1/evidence-core` succeeded and `git rev-list --left-right --count HEAD...origin/phase1/evidence-core` returned `0 0` before edits.
- P1-T4 test-first: `.venv\Scripts\python.exe -m unittest discover -s tests -p test_review_policy.py -v` and `.venv\Scripts\python.exe -m unittest discover -s tests -p test_metrics.py -v` each initially failed with one import error for the respective missing module. After implementation the same commands passed 7 policy tests and 4 metric tests (`OK`). Coverage includes multiple days, zero slots, fractional rounding, numeric-ID ties, shuffled input, label independence, increasing-capacity prefix stability, score immutability, shared rule/synthetic allocation, invalid inputs, day-close rejection, the hand-worked matrix and undefined denominators.
- P1-T4 `.venv\Scripts\python.exe -m unittest discover -s tests -v`: all 35 repository tests passed (`OK`, synthetic fixtures only). The hand-worked metric fixture also verifies an allocator-to-metrics round trip. No real final-test labels were opened.
- P1-T4 blueprint SHA-256 remained `e5a09f0bb58feaa93be523e84c58a23b51d252dbffa373872caf723112f7e53b`, matching `docs/blueprint.sha256`. `git diff --check` passed. `git check-ignore -v -- data/raw/train_transaction.csv data/raw/train_identity.csv data/processed/inventory.json data/processed/split_manifest.json artifacts/model.joblib .venv/Scripts/python.exe` matched ignore rules for all six paths; `git ls-files -- data/raw data/processed artifacts .venv` returned no output. Reviewed only the five allowed files; no dependency changes or existing test edits.
- `Get-FileHash -LiteralPath 'docs/blueprint.md' -Algorithm SHA256`: `e5a09f0bb58feaa93be523e84c58a23b51d252dbffa373872caf723112f7e53b`, matching `docs/blueprint.sha256`.
- `python -m unittest discover -s tests -p test_dataset_inventory.py -v`: 3 errors because Python 3.14 created temporary folders that could not be written under the default temp location. Repeating with `TEMP`, `TMP`, and `TMPDIR` inside `data/processed/test-temp` produced the same permission error. Investigation showed an ordinary directory there was writable while `tempfile.mkdtemp` directories were not.
- Ran the same three inventory tests with a runtime-only `TemporaryDirectory` shim that creates workspace temp directories with mode `0o777`: 3 tests, OK (synthetic fixtures only); no test source changed.
- After P0-T1a, `python -m unittest discover -s tests -p test_dataset_inventory.py -v`: 3 tests, OK, without a runtime monkeypatch (synthetic fixtures only).
- `python3 -m compileall -q scripts/inspect_dataset.py tests/test_dataset_inventory.py`: passed.
- `git check-ignore --no-index -v -- data/raw/train_transaction.csv data/processed/inventory.json .env artifacts/model.joblib`: all four ignored.
- P0-T2 `Test-Path -LiteralPath 'data/raw/train_transaction.csv' -PathType Leaf` and `Test-Path -LiteralPath 'data/raw/train_identity.csv' -PathType Leaf`: `True`, `True`.
- P0-T2 `git check-ignore -v -- data/raw/train_transaction.csv data/raw/train_identity.csv`: both matched `.gitignore:11:data/raw/`; `git ls-files --` for those paths returned no output; `git status --short` was empty before documentation edits.
- P0-T3 `python scripts/inspect_dataset.py --transactions data/raw/train_transaction.csv --identity data/raw/train_identity.csv --output data/processed/inventory.json`: succeeded, writing aggregate JSON under ignored `data/processed/`. Label, join, identity, fraction, and time-bound consistency checks all returned `True`.
- P0-T3 `python -m unittest discover -s tests -p test_dataset_inventory.py -v`: three synthetic fixture tests passed normally.
- P0-T4 read-only `TransactionDT` count scan: 590,540 rows, 573,349 distinct timestamps, input order monotonic; first cumulative 60% and 80% cuts were `(8,745,772, 354,324)` and `(12,192,842, 472,432)`. At the final-test cut, 86,931 training rows were at least 120 relative days old; at the validation cut, none were.
- Before the feedback documentation edit, `git fetch origin phase0/finish-feasibility` and `git rev-list --left-right --count phase0/finish-feasibility...origin/phase0/finish-feasibility` showed `0 0`, with a clean worktree.
- P0-T5 official [webhook setup](https://razorpay.com/docs/webhooks/setup-edit-payments), [overview](https://razorpay.com/docs/webhooks), and [validation/test guidance](https://razorpay.com/docs/webhooks/validate-test) checked on 26 November 2026: public URL, ports 80/443, direct localhost rejected, and blocked endpoint domains documented. No account configuration or payment action was performed.
- P0-T5 `python -m unittest discover -s tests -p test_dataset_inventory.py -v`: 3 tests passed (`OK`); blueprint SHA-256 matched `docs/blueprint.sha256`; `git diff --check` passed, with only `docs/RAZORPAY_TEST_MODE.md` and `docs/PROGRESS.md` changed.
- P1-T1 `python -m unittest discover -s tests -p test_split.py -v`: 6 tests passed, covering boundaries, ties, nonoverlap, changed source, contract drift, and label independence.
- P1-T1 `python -m pipeline.split`: wrote `data/processed/split_manifest.json`; source SHA-256 `3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642`, cutoffs 8,745,772 / 12,192,842, counts 354,324 / 118,108 / 118,108, and disjoint relative-time ranges. No row-level output.
- P1-T1 `python -m unittest discover -s tests -v`: all 9 repository tests passed. Blueprint checksum matched; both raw CSVs and the split manifest matched `.gitignore` and were untracked.
- P1-T2 test-first check: `python -m unittest discover -s tests -p test_feature_timeline.py -v` initially failed to import the missing `core.features` module; after implementation, all 7 timeline tests passed (`OK`). `python -m unittest discover -s tests -v`: all 16 repository tests passed (`OK`). Tests use synthetic in-memory rows only; no final-test labels were opened.
- P1-T3 test-first checks failed to import the missing `core.rules` module and missing SciPy dependency before implementation. `python -m venv .venv` could not complete `ensurepip` on this Windows machine; `uv venv --allow-existing --python C:\Python314\python.exe .venv` succeeded with a local cache. The sandbox proxy blocked the first package fetch; the approved retry installed only into `.venv`. `uv pip freeze --python .venv\Scripts\python.exe` matched all seven pins in `requirements.txt`.
- P1-T3 `.venv\Scripts\python.exe -m unittest discover -s tests -p test_preprocess.py -v`: 4 tests, `OK`; `.venv\Scripts\python.exe -m unittest discover -s tests -p test_rules.py -v`: 4 tests, `OK`; `.venv\Scripts\python.exe -m unittest discover -s tests -v`: all 24 repository tests, `OK`. These use synthetic rows only; no model was trained and no final-test labels were opened.
- P0-T1 remote is configured as `origin` at `https://github.com/dhanushgowdars/ReviewBound.git`; P0-T1a was merged through PR #1.
- Phase 0 and 1 task files exist; each task has allowed files, acceptance checks and out-of-scope items.
- The inventory report uses real permitted files; the three unit tests still use synthetic fixtures. No integration checks have run.
