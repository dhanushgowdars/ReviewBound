# Phase 2 — model improvement and policy evidence

**Entry:** Phase 1 technical gate passed and PR #5 merged. All work remains on the frozen temporal split, P-006/D-007 complete-day cohorts, point-in-time feature contract, shared allocator and dataset-label metrics. Final-test labels remain closed throughout Phase 2.

## Frozen experiment and selection protocol

- Record every configuration, seed, fit cohort, preprocessing fit cohort, dependency version, runtime and available-memory observation. Generated models, predictions and reports stay under ignored `artifacts/` or `data/processed/`; no transaction rows or row-level predictions enter Git.
- Validation capacities remain `0.5%, 1%, 2%, 5%`. Every ranker uses the existing daily allocator and identical eligible IDs. Labels may enter metrics, slices, capacity ceilings, bootstrap calculations and error analysis only after label-free scores and queues are frozen.
- Outputs remain **risk scores**. Continue reporting Brier score and reliability evidence where a score has probability semantics, including the prevalence-only reference. Calibration fitting is deferred in this phase; do not call any score a fraud probability.
- Search stops after the configurations below. Any further search requires a concrete failure or evidence gap documented in `docs/PROGRESS.md` before it runs.
- Greater complexity is retained only under P2-T4's prespecified paired-day evidence rule. Validation results must be reported even when they are unfavorable. No final-test label is opened and no final model or policy is frozen before P2-T4.
- Use a separate commit for each task and one pull request only after the Phase 2 gate.

## P2-T1 — shallow tree reference and capacity ceiling

- **Allowed files:** new `pipeline/evaluate_tree.py`, new `tests/test_tree_baseline.py`, new `tests/test_capacity_ceiling.py`, existing `pipeline/metrics.py`, and `docs/PROGRESS.md`.
- **Predefined search:** exactly four `DecisionTreeClassifier` candidates from `max_depth ∈ {3, 4}` × `min_samples_leaf ∈ {100, 500}`, with `random_state=20261126`, `class_weight=None`, default Gini criterion and no other tuned parameter. Preserve sparse transformed inputs.
- **Acceptance tests:** training preprocessing is fitted only on training rows; all four parameter combinations and only those combinations run; repeated fits produce identical scores/queues; all rankers receive identical per-capacity review counts; a hand-calculated multi-day fixture proves the oracle capacity ceiling and explicit undefined ratios.
- **Acceptance run:** smoke first, then full P-006 validation. Compare every tree with the preserved Phase 1 candidates at the same daily capacity grid. Report parameters, provenance, runtime, memory, average precision, confusion metrics, capacity ceiling recall and actual-found / maximum-found. Phase 1 artifacts are read-only and P2-T1 artifacts use a separate ignored path.
- **Out of scope:** LightGBM, calibration fitting, feature ablations, bootstrap selection, analyst-budget selection, final model selection, final-test labels, SHAP, UI work or financial savings.

## P2-T2 — bounded CPU LightGBM comparison

- **Allowed files:** new `pipeline/train_lightgbm.py`, new `pipeline/evaluate_lightgbm.py`, new `tests/test_lightgbm_contract.py`, `requirements.txt` for one pinned CPU LightGBM dependency, and `docs/PROGRESS.md`.
- **Predefined search (16 configurations):** Cartesian product `num_leaves ∈ {15, 31}`, `max_depth ∈ {4, 8}`, `learning_rate ∈ {0.03, 0.07}`, and `min_child_samples ∈ {100, 500}`. Fixed settings: CPU `gbdt`, binary objective, average-precision early-stopping metric, `n_estimators=2000`, early-stopping patience 100, `subsample=1`, `colsample_bytree=1`, no class weighting, seed and all LightGBM seeds `20261126`, deterministic mode, forced column-wise learning and a recorded CPU thread count. No more than these 16 configurations may run.
- **Chronological early stopping:** within the frozen 354,324-row training period, place the last approximately 20% of rows into a training-tail assessment while keeping a timestamp group whole. Choose the last prefix whose complete-group cumulative count is at most `floor(0.8 × 354324)`; the following group starts the tail. Fit preprocessing on the earlier prefix only, transform the tail without refitting, and use tail labels only for early stopping/configuration assessment.
- **Configuration rule:** report all 16 tail average-precision results and best iterations. Select the highest tail average precision; exact ties break by fewer boosting iterations, fewer leaves, shallower depth, larger `min_child_samples`, then lower learning rate. Refit preprocessing on all 354,324 training rows and refit the chosen configuration on all training rows using the chosen iteration count, without validation early stopping.
- **Acceptance tests:** no tail row fits preprocessing; timestamp groups do not cross the prefix/tail boundary; exactly 16 fixed configurations run; selection and tie-breaking are deterministic; the full-training refit uses the selected iteration count; validation and final-test labels cannot enter search/refit.
- **Acceptance run:** compare the refitted LightGBM risk score with all Phase 1 and P2-T1 references on P-006 validation at the same capacities, reporting ceiling efficiency, AP, runtime, memory and convergence/stopping evidence.
- **Out of scope:** GPU training, more than 16 configurations, Bayesian/random search, SHAP, calibration fitting, ablations, capacity selection, final-test labels or claiming complexity is retained.

## P2-T3 — rolling-origin checks and feature ablations

- **Allowed files:** new `pipeline/evaluate_stability.py`, existing `pipeline/preprocess.py` only for explicit predictor-subset support, new `tests/test_stability_ablation.py`, and `docs/PROGRESS.md`.
- **Rolling origins:** three prespecified complete-day checks entirely before the frozen validation cohort: train relative days 1–40 / evaluate 41–60; train 1–60 / evaluate 61–80; train 1–80 / evaluate 81–100. Earlier rows may update unlabeled history. Each fold refits preprocessing/model on its stated training days and uses the same allocator/capacity grid on its evaluation days.
- **Ablations:** (1) **full permitted** keeps `TransactionAmt`, `ProductCD`, `card1`–`card6`, `addr1`, `addr2`, both email domains and all four history fields; (2) **no history** removes `card1_prior_count`, `card1_prior_mean_amount`, `proxy_prior_count`, and `proxy_prior_mean_amount`; (3) **no masked-card fields** removes current-row `card1`–`card6` but deliberately retains all four derived history fields; (4) **no masked-card fields or derived history** removes current-row `card1`–`card6` and all four history fields. All other permitted predictors remain.
- **Identity slices:** evaluate the same frozen scores/queues separately for rows with and without a matching identity-file row. Identity presence and identity columns are evaluation-only slice keys and never predictors, grouping keys or allocation inputs. Undefined slice metrics remain explicit.
- **Acceptance tests:** exact predictor names removed by each variant; no excluded predictor reaches preprocessing; folds are chronological, nonoverlapping at their train/evaluation boundary and complete-day; identity mutations cannot change scores/queues; slices reconcile to the parent cohort.
- **Acceptance run:** report every variant across all three rolling origins and P-006 validation for the model references carried forward from P2-T2. Do not tune from individual folds.
- **Out of scope:** new feature families, identity predictors, alternate rolling windows, search expansion, calibration fitting, bootstrap/model selection, final-test labels or causal interpretations.

## P2-T4 — paired day bootstrap, errors and model/policy selection

- **Allowed files:** new `pipeline/bootstrap.py`, new `pipeline/select_policy.py`, new `tests/test_bootstrap_selection.py`, new `docs/PHASE_2_SELECTION.md`, and `docs/PROGRESS.md`.
- **Bootstrap:** paired resampling of the 39 P-006 validation days with replacement, retaining every row from each sampled day; seed `20261126`, exactly 2,000 draws and percentile 95% intervals. Report precision, recall, false positives per 1,000 and paired candidate-minus-reference differences, plus unique-day and undefined-replicate counts.
- **Capacity prerequisite:** selection requires an explicit owner-provided analyst-budget assumption, recorded as a scenario assumption rather than a real merchant budget. Map it transparently to one of the prespecified validation capacities and show the implied daily review-count distribution. If no assumption is supplied, leave capacity and model unselected and mark the task gate blocked rather than inventing one.
- **Complexity rule:** retain a more complex model only if its paired day-bootstrap 95% interval for recall improvement over the selected simpler reference is above zero at the budget-compatible capacity, its precision/false-positive guardrails are acceptable under the same stated assumption, rolling/ablation evidence does not reveal an unresolved instability, and reviewed errors are explainable. Otherwise retain the simpler reference and report the unfavorable or inconclusive result.
- **Error analysis:** aggregate and privacy-safe summaries of false positives, false negatives, found cases and ceiling misses; no raw transaction export and no identity claims from masked attributes.
- **Acceptance tests:** paired days remain paired across candidates; repeated seed is deterministic; percentile and undefined-replicate handling are hand checked; selection fails closed without a budget assumption or when any complexity condition fails.
- **Out of scope:** inventing a merchant budget, financial-savings claims, new hyperparameter searches, calibration fitting, final-test labels, production policy or UI work.

## P2-T5 — reproducibility report and phase gate

- **Allowed files:** new `docs/PHASE_2_RESULTS.md`, `docs/PROGRESS.md`, and existing Phase 2 source/tests only to fix evidenced integration defects.
- **Acceptance:** a clean checkout and separate pinned environment reproduce the selected Phase 2 aggregate results and selected-ID hashes from permitted local data; all tests pass; manifests cover source, contracts, dependencies, code, feature variants, rolling folds, search results, budget assumption and selection rule; serialized artifacts reload within a stated tolerance; blueprint checksum and ignore/tracking checks pass.
- **Gate report:** include every planned tree and LightGBM result, all rolling origins/ablations/slices, bootstrap intervals, error summaries, calibration assessment, resource observations, limitations and the reason complexity was retained or rejected. Explicitly state whether P2-T4 selected nothing because a budget assumption was unavailable.
- **Stop rule:** stop after the experiments prespecified in P2-T1 through P2-T4. Further searches require a concrete documented reason and a new bounded task or owner-approved amendment.
- **Out of scope:** opening final-test labels, recalibration, unplanned searches, Phase 3 implementation, PR merge or phase tag before owner review.

## Phase 2 gate

All prespecified comparisons are reproducible at identical daily capacity; rolling/ablation and paired-day evidence support retaining greater complexity or transparently reject it; capacity is tied to an explicit owner-stated assumption or remains unselected; calibration is assessed while outputs remain risk scores; and final-test labels remain unopened.
