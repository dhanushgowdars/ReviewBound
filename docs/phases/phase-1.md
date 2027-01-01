# Phase 1 — reproducible evidence core

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).


**Entry:** Phase 0 gate passed. All benchmark work uses permitted local data and the frozen `docs/FEATURE_CONTRACT.md` and `docs/EVALUATION_CONTRACT.md`.

## P1-T1 — temporal split manifest

- **Allowed files:** `pipeline/split.py`, `tests/test_split.py`, `docs/PROGRESS.md`.
- **Acceptance:** contiguous train/validation/test windows by `TransactionDT`, no overlap and explicit tie policy; actual boundaries and counts saved in a manifest; fixed seed where applicable; test rows never used for selection.
- **Out of scope:** random split, training, final test results.

## P1-T2 — point-in-time features

- **Allowed files:** `core/features.py`, `tests/test_feature_timeline.py`, `docs/PROGRESS.md`.
- **Acceptance:** future-row and future-label mutation do not change earlier features; same-time tie handling follows contract; missing identity remains missing; a tiny event stream gives the same output in chronological replay and batch processing.
- **Out of scope:** target encoding with future labels, undocumented masked fields, graph identities.

## P1-T3 — preprocessing and rule baseline

- **Allowed files:** `pipeline/preprocess.py`, `core/rules.py`, `tests/test_preprocess.py`, `tests/test_rules.py`, `docs/PROGRESS.md`, and one minimal dependency manifest (`requirements.txt`) for the approved preprocessing stack.
- **Acceptance:** encoders and imputers fit on train only; validation uses frozen transforms; fixed rule ranking is reproducible; tests cover missing identity and unseen categories.
- **Out of scope:** LightGBM, calibration, final test tuning.

## P1-T4 — evaluation metrics at equal capacity

- **Allowed files:** `pipeline/metrics.py`, `core/review_policy.py`, `tests/test_metrics.py`, `tests/test_review_policy.py`, `docs/PROGRESS.md`.
- **Acceptance:** hand-computed fixture checks confusion matrix, precision, recall, false positives per 1,000, top-share daily capacity, deterministic ties; rules and ML use identical capacity; after-close batch allocation does not alter transaction scores.
- **Out of scope:** presenting scenario costs as observed savings.

## P1-T4a — approved complete-day evaluation cohort

- **Allowed files:** `pipeline/cohort.py`, `tests/test_cohort.py`, `docs/DECISIONS.md`, `docs/PROPOSALS.md`, `docs/EVALUATION_CONTRACT.md`, `docs/phases/phase-1.md`, `docs/PROGRESS.md`.
- **Acceptance:** preserve the frozen split boundaries and 354,324 / 118,108 / 118,108 counts; construct validation eligibility for days 102–140 (115,790 rows) and final-test eligibility for days 142–181 (112,780 rows) from transaction IDs and relative times only; reconcile excluded boundary-day counts exactly; filter IDs before label access; write an aggregate ignored manifest without row exports; tests cover boundary inclusion, whole-day membership, unchanged split assignment, reconciliation and pre-label filtering; real final-test labels remain unopened.
- **Out of scope:** moving split boundaries, weakening the allocator's complete-day requirement, training, calibration, metric evaluation, opening final-test labels, or exporting raw rows.

## P1-T5 — logistic baseline and validation report

- **Allowed files:** `pipeline/train_baseline.py`, `pipeline/evaluate_validation.py`, `tests/test_training_contract.py`, `docs/PROGRESS.md`.
- **Acceptance:** repeatable training with frozen preprocessing; validation comparison of rules and logistic regression at equal capacity; manifests record input hash, split, code revision, features, score schema and policy. Metrics are validation only and labeled as such.
- **Out of scope:** opening the final test, asserting model superiority without numbers, web UI.

## P1-T6 — integration check and phase gate

- **Allowed files:** `docs/PHASE_1_RESULTS.md`, `docs/PROGRESS.md`, existing source/tests only to fix evidenced defects.
- **Acceptance:** fresh checkout plus authorized data can repeat Phase 1 validation metrics; all timeline and capacity tests pass; a diff review confirms no blueprint change, weakened test, leaked data or unapproved dependency; commit and tag the phase gate after review.
- **Out of scope:** proceeding to Phase 2 when the evidence core is not reproducible.

## Phase 1 gate

Point-in-time tests pass, rule and logistic baselines produce reproducible validation metrics under the same review capacity, and the final test remains unopened.
