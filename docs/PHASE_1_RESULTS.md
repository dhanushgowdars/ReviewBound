# Phase 1 results — reproducible evidence core

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](ML_RESEARCH_SUMMARY.md).

**Gate run:** 26 November 2026 on clean detached checkout `f5c18a1b3a59ce4834f4fbe5c5a8ea1d08317713`.

**Evidence boundary:** retrospective IEEE-CIS dataset-label validation only. Final-test labels were not accessed. Logistic outputs are uncalibrated **risk scores**, not fraud probabilities. No model or operating capacity is selected here.

## Reproduction setup

The gate used the locally held, Git-ignored `data/raw/train_transaction.csv` through a directory junction. The checkout, virtual environment, generated models and reports all remained below ignored paths. From the repository root in PowerShell:

```powershell
git worktree add --detach data/processed/p1-t6-clean f5c18a1
$clean = Join-Path (Resolve-Path .) 'data/processed/p1-t6-clean'
New-Item -ItemType Directory -Force -Path (Join-Path $clean 'data') | Out-Null
New-Item -ItemType Junction -Path (Join-Path $clean 'data/raw') -Target (Join-Path (Resolve-Path .) 'data/raw') | Out-Null
Set-Location $clean
uv venv --python C:\Python314\python.exe .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe -m pipeline.evaluate_validation --mode full
```

The environment was CPython 3.14.7 with the exact pins `cloudpickle==3.1.3`, `joblib==1.6.0`, `narwhals==2.29.0`, `numpy==2.5.5`, `scikit-learn==1.9.1`, `scipy==1.18.1`, and `threadpoolctl==3.8.0`. An initial offline installation failed because `cloudpickle` was absent from the local cache; the normal pinned installation then resolved and installed exactly these seven packages. The roadmap names Python 3.12 as the selected stack, so this run is evidence of compatibility with Python 3.14.7 on one machine, not a change to that selection.

## Cohort and fixed training procedure

- Transaction source SHA-256: `3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642`.
- Preprocessing and models fit on exactly 354,324 training rows: 342,336 label 0 and 11,988 label 1.
- Validation used only the 115,790 D-007-eligible rows on complete relative days 102–140: 4,551 label 1, 111,239 label 0, prevalence `0.0393039122549443`.
- The prevalence-only constant-score Brier reference is `0.03775911473639994`. It is shown only as a validation reference; it is not a deployable fitted model.
- All 472,432 train-plus-validation rows were streamed in chronological complete timestamp groups. The 2,318 ineligible validation-boundary rows could update unlabelled history but their labels were not loaded.
- All candidates used sparse L2 logistic regression with `liblinear`, seed `20261126`, tolerance `0.0001`, 1,000 maximum iterations and balanced class weights. The predefined grid remained `C = [0.1, 1.0, 10.0]`.
- Every ranker used the same after-close allocator at daily shares 0.5%, 1%, 2% and 5%, producing respectively 562, 1,143, 2,299 and 5,773 reviews.

## Validation comparison

Average precision is score-wide on the eligible validation cohort. Brier is reported only for the uncalibrated logistic output; the rule and amount-only rankings do not claim probability semantics.

| Candidate | Average precision | Uncalibrated Brier | Convergence |
| --- | ---: | ---: | --- |
| Logistic `C=0.1` | 0.1845237656517487 | 0.1773502802408211 | 17 iterations; no warnings |
| Logistic `C=1.0` | 0.18393441681499983 | 0.17339900143742792 | 26 iterations; no warnings |
| Logistic `C=10.0` | 0.18022640162343237 | 0.17446958505053367 | 32 iterations; no warnings |
| Historical-amount rule | 0.05138632753504346 | Undefined | Not fitted |
| Amount-only ranking | 0.04793565806044074 | Undefined | Not fitted |
| Prevalence-only reference | Not a ranker | 0.03775911473639994 | Label-rate reference only |

| Candidate | Daily share | Reviewed | TP | FP | FN | TN | Precision | Recall | FP per 1,000 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Logistic `C=0.1` | 0.5% | 562 | 194 | 368 | 4,357 | 110,871 | 0.345196 | 0.042628 | 3.178167 |
| Logistic `C=0.1` | 1% | 1,143 | 370 | 773 | 4,181 | 110,466 | 0.323710 | 0.081301 | 6.675879 |
| Logistic `C=0.1` | 2% | 2,299 | 706 | 1,593 | 3,845 | 109,646 | 0.307090 | 0.155131 | 13.757665 |
| Logistic `C=0.1` | 5% | 5,773 | 1,421 | 4,352 | 3,130 | 106,887 | 0.246146 | 0.312239 | 37.585284 |
| Logistic `C=1.0` | 0.5% | 562 | 191 | 371 | 4,360 | 110,868 | 0.339858 | 0.041969 | 3.204076 |
| Logistic `C=1.0` | 1% | 1,143 | 372 | 771 | 4,179 | 110,468 | 0.325459 | 0.081740 | 6.658606 |
| Logistic `C=1.0` | 2% | 2,299 | 688 | 1,611 | 3,863 | 109,628 | 0.299261 | 0.151176 | 13.913119 |
| Logistic `C=1.0` | 5% | 5,773 | 1,438 | 4,335 | 3,113 | 106,904 | 0.249091 | 0.315975 | 37.438466 |
| Logistic `C=10.0` | 0.5% | 562 | 189 | 373 | 4,362 | 110,866 | 0.336299 | 0.041529 | 3.221349 |
| Logistic `C=10.0` | 1% | 1,143 | 359 | 784 | 4,192 | 110,455 | 0.314086 | 0.078884 | 6.770878 |
| Logistic `C=10.0` | 2% | 2,299 | 671 | 1,628 | 3,880 | 109,611 | 0.291866 | 0.147440 | 14.059936 |
| Logistic `C=10.0` | 5% | 5,773 | 1,413 | 4,360 | 3,138 | 106,879 | 0.244760 | 0.310481 | 37.654374 |
| Historical-amount rule | 0.5% | 562 | 33 | 529 | 4,518 | 110,710 | 0.058719 | 0.007251 | 4.568616 |
| Historical-amount rule | 1% | 1,143 | 65 | 1,078 | 4,486 | 110,161 | 0.056868 | 0.014283 | 9.309958 |
| Historical-amount rule | 2% | 2,299 | 118 | 2,181 | 4,433 | 109,058 | 0.051327 | 0.025928 | 18.835823 |
| Historical-amount rule | 5% | 5,773 | 329 | 5,444 | 4,222 | 105,795 | 0.056989 | 0.072292 | 47.016150 |
| Amount only | 0.5% | 562 | 24 | 538 | 4,527 | 110,701 | 0.042705 | 0.005274 | 4.646343 |
| Amount only | 1% | 1,143 | 57 | 1,086 | 4,494 | 110,153 | 0.049869 | 0.012525 | 9.379048 |
| Amount only | 2% | 2,299 | 209 | 2,090 | 4,342 | 109,149 | 0.090909 | 0.045924 | 18.049918 |
| Amount only | 5% | 5,773 | 475 | 5,298 | 4,076 | 105,941 | 0.082280 | 0.104373 | 45.755247 |

## Coefficient audit

The existing local aggregate audit found no excluded-field name matches in any candidate. The largest positive association for every candidate was the one-hot indicator for one masked `card1` value, with coefficients `4.087027690104108`, `7.022342549060104` and `10.254239568425369` for `C=0.1`, `C=1` and `C=10`. The largest negative association was another masked `card1` value at `C=0.1` (`-1.9613774634774597`) and a third masked `card1` value at `C=1` and `C=10` (`-4.026247322048821` and `-6.970687734371005`).

These are dataset-specific associations with high-cardinality masked attributes, not verified cards, accounts, people or causal effects. Their dominance and increasing magnitude as regularisation weakens are points of concern: they may reflect sparse proxy memorisation and may be unstable outside this retrospective period. Phase 2 should compare a stronger baseline and examine stability/ablation evidence before retaining such signals. No transaction row or row-level prediction was exported for this audit.

## Integration and reproducibility evidence

The synthetic CSV integration test calls the real `stream_run_data` path with explicit fixture split and complete-day cohort contracts; production source-hash and count constants are not weakened. It spies on the actual `read_permitted_label` calls and verifies three training-label accesses, three eligible-validation accesses, two ineligible-validation checks whose loaders are not invoked, and zero final-test accesses. It also verifies that excluded boundary rows update unlabelled history, both rows in a timestamp tie receive the same prior-history snapshot, and history continues across the train/validation boundary.

The clean full report's five ranker blocks, 20 capacity blocks, aggregate values and 20 selected-ID SHA-256 values matched the existing P1-T5 run exactly. Cohort counts and prevalence also matched exactly. Runtime, timestamps, memory observations and the newly added prevalence-only Brier reference were excluded from that equality check. The clean checkout was still clean after tests and evaluation because its environment, local raw-data junction and artifacts were ignored.

The manifest records SHA-256 values for 13 inputs: all participating `core/` and `pipeline/` modules, `scripts/inspect_dataset.py`, `requirements.txt`, and both feature/evaluation contracts. It also records the Git revision, clean status, Python runtime, dependency versions, source hash, feature names, settings, runtimes, memory, and hashes of the preprocessor and three model files. Reloading the saved preprocessor and all three models reproduced each candidate's 115,790 logistic decision-function risk scores with maximum absolute difference `0.0`, using `rtol=0` and `atol=1e-12`.

The clean-checkout full suite ran 46 tests in 0.598 seconds and passed. The full run streamed in 12.872229 seconds, fit/transformed in 67.013066 seconds and evaluated in 36.469733 seconds. Available physical memory was 2,497,974,272 bytes after streaming, 2,467,672,064 after training and 2,485,256,192 after evaluation. Process working-set counters were unavailable in this Python/Windows run and are recorded as null rather than estimated.

## Gate assessment and limitations

The written P1-T6 gate is met: a clean checkout with a separate pinned environment and permitted local data reproduced the Phase 1 validation comparison; timeline, split, preprocessing, allocation, metrics and integration tests pass; model artifacts reload reproducibly; final-test labels remain unopened; and no raw data or generated artifact is tracked. At this date the project owner's review was still required before any pull request, merge or phase tag.

Observed limitations:

- This is a retrospective dataset-label benchmark, not prospective deployment evidence or a verified delayed-label simulation.
- The much lower prevalence-only Brier reference shows that the uncalibrated logistic outputs must remain risk scores; P1-T6 does not recalibrate them.
- No final candidate or daily capacity is selected because analyst budget and acceptable false-positive load remain unresolved.
- No LightGBM search, bootstrap interval, reliability analysis, rolling-window stability, ablation, identity slice, financial-savings estimate or final-test evaluation is performed here.
- IEEE-CIS amounts are dataset USD, masked fields are not verified identities, and associations are not causal claims.
