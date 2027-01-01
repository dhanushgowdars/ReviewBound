# Phase 2 reproducibility and gate report

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](ML_RESEARCH_SUMMARY.md).

**Status (27 November 2026): Phase 2 technical gate passed; owner review and the phase pull request remain pending. Final-test labels remain unopened.**

**Later held-out evaluation.** The held-out evaluation took place after this report. In it, neither evaluated model met both acceptance criteria. See the [ML research summary](ML_RESEARCH_SUMMARY.md).

## Scope and evidence boundary

Phase 2 compared four fixed shallow trees, a prespecified 16-configuration CPU LightGBM search, four feature variants across three earlier rolling windows plus P-006 validation, and paired day-bootstrap uncertainty against three logistic and four tree references. The selected output remains an uncalibrated **risk score** for the IEEE-CIS dataset fraud label. Nothing here is a production guarantee, prospective label-delay simulation, verified identity model, financial-savings measurement, or final-test result.

Project owner decision D-008 was made **after development-validation results were inspected**. It freezes the retrospective demonstration at `floor(0.01 * daily transaction count)`, with no hard 30-review cap. The conservative validation guardrails are precision interval lower bound `>= 0.40` and false-positives-per-1,000 interval upper bound `<= 6`. The eventual final-test report must apply those exact criteria and publish pass or failure without changing them after label access. Capacities 0.5%, 2% and 5% remain policy-lab comparisons.

## Clean-checkout reproduction

The source checkout was clean and synchronized at `10c026bb9ba35c6b43ed6d9c8af2cb9cb92551f0`. A detached worktree under ignored `data/processed/p2-t5-clean/` used CPython 3.14.7 and a separate `.venv`. Raw data and the frozen Phase 1/P2-T1/P2-T2/P2-T3 artifact directories were exposed through local junctions. The existing P2-T4 checkpoint was deliberately not linked, so the verification had to reload all eight frozen rankers, rescore validation once, allocate queues, recompute metrics and bootstrap intervals, and reapply the selection gate. It performed zero model fits.

The exact setup and primary commands were:

```powershell
$root = (Get-Location).Path
$clean = Join-Path $root 'data/processed/p2-t5-clean'
git worktree add --detach $clean 10c026bb9ba35c6b43ed6d9c8af2cb9cb92551f0
New-Item -ItemType Directory -Force -Path "$clean/data", "$clean/artifacts"
New-Item -ItemType Junction -Path "$clean/data/raw" -Target "$root/data/raw"
foreach ($name in @('p1_t5_full', 'p2_t1_tree_full', 'p2_t2_lightgbm_full', 'p2_t3_stability_full')) {
    New-Item -ItemType Junction -Path "$clean/artifacts/$name" -Target "$root/artifacts/$name"
}
Set-Location $clean
uv venv --python C:\Python314\python.exe .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe -m pipeline.select_policy
uv pip freeze --python .venv\Scripts\python.exe
git status --short --branch
```

The final repository gates used:

```powershell
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe -m compileall -q core pipeline scripts tests
Get-FileHash docs/blueprint.md -Algorithm SHA256
git diff --check
git check-ignore -v -- data/raw/train_transaction.csv data/raw/train_identity.csv artifacts/p2_t2_lightgbm_full/lightgbm_selected.joblib artifacts/p2_t3_stability_full/evaluation_report.json
git ls-files -- data/raw data/processed artifacts .venv
```

Every individual command completed in under 30 minutes. Environment creation and installation took 10.5 seconds, the 74-test suite took 0.845 seconds, and independent P2-T4 reconstruction took 82.027605 seconds. No timeout, checkpoint recovery or restart occurred. The isolated environment contained exactly the eight `requirements.txt` pins.

**Technical issues resolved.** The initial sandboxed `uv venv` attempt could not read the user-level uv cache; a retry with cache access succeeded without changing requirements. Two attempts to format report tables failed because PowerShell stripped quotes from a Python `-c` f-string, and native `ConvertFrom-Json` was used instead. No pipeline command, test, evidence file or model was rerun because of those formatting failures.

## Exact agreement

| Item | Reproduced evidence | Agreement |
| --- | --- | --- |
| Transaction source | `3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642` | Exact |
| Identity source | `b63c725d8377be90a995268d97f347c17d456b95db45807adcf9f59cd603c37c` | Exact |
| Preprocessor artifact | `849525aaf44237bfc9dfb7045d182bb23d41d0540a6692b07cc553c2d3107e52` | Exact |
| Selected model artifact | `0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234` | Exact |
| 115,790 selected-model scores with ordered IDs | `4f601332e2a68c024177ca064c0a5f19f58d1f1040189f35d422df9a22d10822` | Exact bytes, tolerance `0` |
| Aggregate checkpoint | `20d11d49b176448290fd4832ef030307883062af9841cf527332fa1bdb9c7d77` | Byte-for-byte exact |
| Aggregate results and all queue-ID hashes | Recomputed checkpoint object | Exact |
| 2,000-draw bootstrap object | Recomputed analysis object | Exact |
| Selection verdict | `retain_complex`, `lightgbm_selected_626`, capacity `0.01` | Exact |

The direct reload check found 115,790 finite scores with minimum `0.00017090614391035238`, maximum `0.9438228758785727`, AP `0.24563781686773736`, and Brier `0.03331202661047502`. The score digest exactly matches the full-feature P-006 score digest recorded by P2-T3. Since reload and independent reconstruction were exact, a fresh 626-iteration fit was unnecessary and was not run. Serialized model bytes were verified by hash; no artifact was overwritten.

The clean run manifest records `working_tree_dirty=false`, the current feature/evaluation contracts and code hashes, all frozen artifact hashes, seed `20261126`, four capacities, 39 validation days, 2,000 bootstrap draws, and `no_training=true` / `no_bootstrap_reallocation=true`.

## P2-T1 shallow-tree results

All trees used training-only preprocessing, sparse inputs, seed `20261126`, Gini, and `class_weight=None`. AP and uncalibrated Brier are constant across capacity rows.

| Tree | AP | Brier | Capacity | Reviewed | TP | FP | Precision | Recall | FP / 1,000 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Depth 3 / leaf 100 | .129332 | .035632 | 0.5% | 562 | 182 | 380 | .323843 | .039991 | 3.281803 |
| Depth 3 / leaf 100 | .129332 | .035632 | 1% | 1,143 | 381 | 762 | .333333 | .083718 | 6.580879 |
| Depth 3 / leaf 100 | .129332 | .035632 | 2% | 2,299 | 696 | 1,603 | .302740 | .152933 | 13.844028 |
| Depth 3 / leaf 100 | .129332 | .035632 | 5% | 5,773 | 1,101 | 4,672 | .190715 | .241925 | 40.348908 |
| Depth 3 / leaf 500 | .133964 | .035565 | 0.5% | 562 | 185 | 377 | .329181 | .040650 | 3.255894 |
| Depth 3 / leaf 500 | .133964 | .035565 | 1% | 1,143 | 384 | 759 | .335958 | .084377 | 6.554970 |
| Depth 3 / leaf 500 | .133964 | .035565 | 2% | 2,299 | 689 | 1,610 | .299696 | .151395 | 13.904482 |
| Depth 3 / leaf 500 | .133964 | .035565 | 5% | 5,773 | 1,092 | 4,681 | .189156 | .239947 | 40.426634 |
| Depth 4 / leaf 100 | .137630 | .035478 | 0.5% | 562 | 164 | 398 | .291815 | .036036 | 3.437257 |
| Depth 4 / leaf 100 | .137630 | .035478 | 1% | 1,143 | 372 | 771 | .325459 | .081740 | 6.658606 |
| Depth 4 / leaf 100 | .137630 | .035478 | 2% | 2,299 | 698 | 1,601 | .303610 | .153373 | 13.826755 |
| Depth 4 / leaf 100 | .137630 | .035478 | 5% | 5,773 | 1,192 | 4,581 | .206478 | .261920 | 39.563002 |
| Depth 4 / leaf 500 | .147475 | .035435 | 0.5% | 562 | 174 | 388 | .309609 | .038233 | 3.350894 |
| Depth 4 / leaf 500 | .147475 | .035435 | 1% | 1,143 | 322 | 821 | .281715 | .070754 | 7.090422 |
| Depth 4 / leaf 500 | .147475 | .035435 | 2% | 2,299 | 656 | 1,643 | .285341 | .144144 | 14.189481 |
| Depth 4 / leaf 500 | .147475 | .035435 | 5% | 5,773 | 1,175 | 4,598 | .203534 | .258185 | 39.709820 |

All rankers received identical review counts at each capacity. The label-aware ceiling was computed only after queues were frozen.

## P2-T2 LightGBM search and frozen result

The chronological training-prefix/tail search completed all 16 predefined configurations with no failures. Preprocessing fit only the 283,459-row prefix; the 70,865-row tail selected the highest AP with frozen tie-breakers. No validation label influenced search or iteration count.

| Leaves | Depth | Rate | Min child | Best iteration | Tail AP |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 15 | 4 | .03 | 100 | 693 | .180544903 |
| 15 | 4 | .03 | 500 | 323 | .180919778 |
| 15 | 4 | .07 | 100 | 523 | .181478951 |
| 15 | 4 | .07 | 500 | 188 | .181668308 |
| 15 | 8 | .03 | 100 | 491 | .181847803 |
| 15 | 8 | .03 | 500 | 194 | .187384433 |
| 15 | 8 | .07 | 100 | 209 | .182113740 |
| 15 | 8 | .07 | 500 | 133 | .188855468 |
| 31 | 4 | .03 | 100 | 59 | .166295965 |
| 31 | 4 | .03 | 500 | 356 | .179475939 |
| 31 | 4 | .07 | 100 | 202 | .176167015 |
| 31 | 4 | .07 | 500 | 132 | .178704060 |
| 31 | 8 | .03 | 100 | 261 | .185583835 |
| 31 | 8 | .03 | 500 | 193 | .180021055 |
| **31** | **8** | **.07** | **100** | **626** | **.192580621** |
| 31 | 8 | .07 | 500 | 176 | .180619728 |

The selected configuration was refit once on all 354,324 training rows at exactly 626 iterations. Its P-006 validation results are:

| Capacity | Reviewed | TP | FP | FN | TN | Precision | Recall | FP / 1,000 | Ceiling efficiency |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.5% | 562 | 290 | 272 | 4,261 | 110,967 | .516014 | .063722 | 2.349080 | .516014 |
| 1% | 1,143 | 542 | 601 | 4,009 | 110,638 | .474191 | .119095 | 5.190431 | .474191 |
| 2% | 2,299 | 869 | 1,430 | 3,682 | 109,809 | .377990 | .190947 | 12.349944 | .377990 |
| 5% | 5,773 | 1,558 | 4,215 | 2,993 | 107,024 | .269877 | .342342 | 36.402107 | .349562 |

The cohort has 4,551 positive and 111,239 negative labels (3.930391% prevalence). The prevalence-only Brier reference is `0.03775911473639994`; raw LightGBM Brier is `0.03331202661047502`. A lower Brier than prevalence alone does not establish reliable probabilities. No calibrator was fitted, and the outputs must remain labelled risk scores.

Recorded P2-T2 resource time was 12.795150 seconds streaming, 63.711627 seconds search, 11.592714 seconds full refit, and 9.768211 seconds evaluation. Available physical memory at the recorded stages ranged from approximately 3.42 to 3.48 GB.

## P2-T3 retrospective rolling and ablation evidence

The saved stability artifact has SHA-256 `09301f7d95e0fe5aac950a904ec26c74ab2c8b09b0846b6dfe2af27dcd92f671`. P2-T5 verified, but did not rerun, its 128 parent results: four cohorts x four variants x eight frozen rankers. The manifest and report agree on all settings; every confusion matrix and identity-present/missing slice reconciles, every defined numeric result is finite, and there are zero convergence warnings. Its original runtime was 4,691.043760 seconds, with 4,346,089,472 available physical bytes at completion.

These are **relative advantages over simpler models in retrospective windows**, not simulations of historical model selection. The full saved artifact retains all eight rankers, four capacities, Brier scores, confusion counts, queue hashes, ceiling metrics and slices. The selected LightGBM summaries are:

| Evaluation days | Variant | AP | Brier | Precision at 1% | Recall at 1% | FP / 1,000 at 1% |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 41-60 | Full | .292487 | .034325 | .586879 | .139193 | 4.055207 |
| 41-60 | No history | .293104 | .034462 | .574468 | .136249 | 4.177037 |
| 41-60 | No cards | .231665 | .036048 | .455674 | .108074 | 5.343126 |
| 41-60 | No cards/history | .191675 | .036923 | .397163 | .094197 | 5.917469 |
| 61-80 | Full | .353530 | .032980 | .656814 | .154143 | 3.388017 |
| 61-80 | No history | .351550 | .033190 | .663383 | .155684 | 3.323175 |
| 61-80 | No cards | .262828 | .035750 | .453202 | .106358 | 5.398133 |
| 61-80 | No cards/history | .168484 | .037885 | .285714 | .067052 | 7.051615 |
| 81-100 | Full | .191423 | .031234 | .401481 | .113011 | 5.915947 |
| 81-100 | No history | .185235 | .031351 | .370370 | .104254 | 6.223459 |
| 81-100 | No cards | .149163 | .032137 | .321481 | .090492 | 6.706692 |
| 81-100 | No cards/history | .132428 | .032682 | .281481 | .079233 | 7.102065 |
| 102-140 | Full | .245638 | .033312 | .474191 | .119095 | 5.190431 |
| 102-140 | No history | .247006 | .033331 | .447069 | .112283 | 5.458157 |
| 102-140 | No cards | .201413 | .034531 | .373578 | .093826 | 6.183608 |
| 102-140 | No cards/history | .172446 | .035125 | .314961 | .079103 | 6.762242 |

Full-feature LightGBM had higher AP and 1% recall than every simpler reference in each earlier window. Absolute AP nevertheless ranged from `.191423` to `.353530`. Removing current `card1`-`card6` reduced LightGBM AP in every cohort by about 18%-26%; removing both current cards and derived history reduced it by about 30%-52%. This is material dependence on masked attributes/proxies, not evidence of verified cardholder identity or causation.

On P-006, the same parent scores and queue split into 22,744 identity-present rows (2,516 positives; AP `.333500`; 1% recall `.169714`) and 93,046 identity-missing rows (2,035 positives; AP `.124512`; 1% recall `.056511`). Identity presence is evaluation-only and never a predictor, history key, or separate allocator input.

## P2-T4 paired uncertainty, errors and selection

The clean reconstruction exactly reproduced the 2,000 shared-day bootstrap draws and every queue-ID hash. At the selected 1% capacity:

| Metric | Point estimate | 95% day-bootstrap interval | Frozen guardrail |
| --- | ---: | ---: | --- |
| Precision | .474191 | [.426504, .521704] | lower bound `>= .40`: pass |
| Recall | .119095 | [.106513, .132224] | reported, no threshold |
| FP / 1,000 | 5.190431 | [4.723290, 5.658220] | upper bound `<= 6`: pass |

Every 1% paired LightGBM-minus-reference recall interval is above zero:

| Reference | Recall difference 95% interval |
| --- | ---: |
| Logistic C=.1 | [.026231, .049845] |
| Logistic C=1 | [.025700, .049276] |
| Logistic C=10 | [.029161, .051955] |
| Tree 3/100 | [.023071, .048415] |
| Tree 3/500 | [.022424, .047829] |
| Tree 4/100 | [.024458, .051241] |
| Tree 4/500 | [.036435, .062380] |

The complete 32 absolute intervals and all paired intervals at 0.5%, 1%, 2% and 5% remain in [PHASE_2_SELECTION.md](PHASE_2_SELECTION.md). The 5% comparison with logistic C=1 is unfavourable: it crosses zero for recall, precision and FP/1,000, so greater complexity is not claimed to dominate at every capacity.

LightGBM improved total TP against every reference at every capacity, but not every day: at 1% it deteriorated on 2-7 of 39 days depending on reference, with a worst LightGBM-minus-logistic day of `-7` TP. Error summaries also show product W receives only 165 of 1,143 reviews while containing 1,979 positives, product C receives 735 reviews and 434 false positives, low-amount rows have the largest amount-group FP/1,000, and card-only-history rows have much higher FP/1,000 than rows with both card and proxy history. These are descriptive masked-data associations, not causes.

The fail-closed selection tests verify missing-assumption rejection, conservative use of the precision lower bound and FP upper bound, exact coverage of all seven simpler references, and rejection when paired gain, stability, reviewability, or either guardrail fails. Stability is resolved only in the narrow retrospective sense that the relative advantage did not disappear or reverse in the prespecified rolling checks.

## Frozen model and policy identifiers

- Model: LightGBM 4.6.0 CPU GBDT, binary objective, 31 leaves, depth 8, learning rate `.07`, `min_child_samples=100`, 626 iterations, seed `20261126`, four threads, no class weights.
- Model SHA-256: `0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234`.
- Preprocessor SHA-256: `849525aaf44237bfc9dfb7045d182bb23d41d0540a6692b07cc553c2d3107e52`.
- Feature engine SHA-256: `a0b3f45c0d457dfe0c32ace3e49180e7a885c73f55a7abe81feee733be0b4a08`; frozen feature-contract SHA-256: `d91cee1e80c1a7a091ae5e87b6df3963b6648205300920021fbee22f21c4fbee`.
- Policy: `daily-top-share-v1`, `floor(0.01 * daily volume)` after a complete day closes; rank descending risk score, then ascending `TransactionDT`, then numeric `TransactionID`.
- Guardrails: precision interval lower bound `>= .40`; FP/1,000 interval upper bound `<= 6`.

## Supported claims and evaluation boundaries

**Supported.** The model has a reproducible relative advantage over the preserved logistic and shallow-tree references at the same 1% daily review share on the complete-day development-validation cohort. The same frozen artifacts, scores, queues, metrics, bootstrap intervals and selection verdict were independently reconstructed from a clean checkout with exact agreement.

**Not supported.** This evidence does not establish calibrated fraud probabilities, causal signals, verified customer/card identities, prospective performance, historical label availability, production behaviour, universal daily improvement, observed financial savings, or final-test performance. The IEEE-CIS data is masked, not Indian merchant production data, and its amounts are dataset USD. The identity-missing gap, masked-card dependence, rolling absolute variation and daily deteriorations are material limitations.

## Phase 2 gate assessment

The technical gate passes:

- all planned bounded experiments completed without search expansion;
- identical daily capacity and tie policy were applied across rankers;
- the retained complexity has positive paired 1% recall intervals against every simpler reference and passes both approved conservative guardrails;
- rolling evidence shows relative advantage in all retrospective windows while ablation and slice limitations remain explicit;
- the clean checkout exactly reproduced scores, queue-ID hashes, metrics, bootstrap output and selection;
- the 128-result stability report was hash/configuration/reconciliation verified without repeating its fits;
- tests, provenance, blueprint checksum and ignored-data/artifact controls pass; and
- final-test labels remain closed.

No gate item is unmet. At this date the project owner's review and the single Phase 2 pull request were still pending.
