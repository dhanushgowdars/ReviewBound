# M4B protocol: one confirmation of N3 on development validation

**Prepared 24 December 2026, safety rules tightened after independent review on 25 December. It gives no permission by itself.** Approval is recorded in the code: `APPROVED_PROTOCOL_SHA256` in [experiments/m4b.py](../../../experiments/m4b.py) must equal the SHA-256 of this file. Until then every real command refuses. Any edit to this page locks them again. The model, the acceptance limits and the number of runs did not change in the 25 December revision.

**Question:** trained on the whole training period, does N3 beat the released model (A0) on days 102 to 140?

**This is not an independent test.** These days already helped choose A0, compare eight models and set the D-008 numbers. Only the closed final period can give independent evidence.

## 1. Candidate and fallback

| | |
|---|---|
| **Candidate** | **N3 only.** It leads the order agreed in P-019. See [the report](M4A_REPORT.md#3-which-candidate) |
| **Fallback** | **A0, the released model, only** |
| **If N3 fails** | A0 stays. L5, N2, B4 and A2 are not tried on these days |
| **If N3 passes** | The owner decides. Nothing is promoted automatically |

## 2. The model

| Item | Fixed value |
|---|---|
| **Setup hash** | `56489a0878386536395e92fbc3388ba2cc8d809a9945b02c5b1556bf0fe07b13` |
| **Software** | Python 3.14.7, LightGBM 4.6.0, scikit-learn 1.9.1, numpy 2.5.5, scipy 1.18.1, joblib 1.6.0 |
| **Settings** | 626 trees, 31 leaves, depth 8, learning rate 0.07, at least 100 rows per leaf, no L1 or L2, binary objective, deterministic mode, 4 threads for fitting and scoring |
| **Sampling** | None: every row and every input for every tree |
| **Seed** | 20261126 |
| **Categories** | LightGBM's own handling. Missing is code 0. A value not seen in training gets its own code |
| **Codes learned from** | Training payments only, without labels |
| **Fitted on** | 354,324 payments, 11,988 frauds, `TransactionDT <= 8,745,772` |
| **Training payments file** | `2fd39bafdc079c042ca4843c7c9e365bcf08c6e72a344e682017b7a7666c85eb` |
| **Training labels file** | `510c94b41de2a6c61621c1ff3b8a552fb435b14360ca7914bf86c2ea848aa2ed` |

### The 38 inputs

| Group | Inputs |
|---|---|
| **Released numbers, 5** | `TransactionAmt`, `card1_prior_count`, `card1_prior_mean_amount`, `proxy_prior_count`, `proxy_prior_mean_amount` |
| **Released categories, 10** | `ProductCD`, `card2`, `card3`, `card4`, `card5`, `card6`, `addr1`, `addr2`, `P_emaildomain`, `R_emaildomain` |
| **Velocity, 10** | `k_count_1h`, `k_count_24h`, `k_count_7d`, `p_count_1h`, `p_count_24h`, `p_count_7d`, `k_amount_sum_24h`, `k_amount_sum_7d`, `k_seconds_since_last`, `p_seconds_since_last` |
| **Amount, 5** | `k_amount_ratio`, `k_amount_distance`, `k_same_amount_24h`, `k_same_amount_7d`, `amount_decimal_part` |
| **Change, 4** | `k_new_payer_domain`, `cards_new_region`, `k_new_product`, `k_speed_up` |
| **Sharing, 3** | `k_payer_domains_7d`, `cards_regions_7d`, `same_charge_cards_24h` |
| **Time, 1** | `relative_hour` |

- **Left out:** the raw `card1` value as a model input.
- **Still used:** `card1` is part of the history keys, so N3 still depends on card history. It also keeps `card2`.
- **Never an input:** payment ID, raw time, labels, identity data, and the C, D, M and V columns.
- **History:** strictly earlier seconds only. Payments in the same second never see each other. Windows cover the last hour, day and 7 days.

## 3. Data access

**The original labelled file is never given to training or scoring.** Only two commands open it, and both stop at the last byte of day 140.

| Period | Rows in file order | Use |
|---|---:|---|
| Training, up to 8,745,772 | 354,324 | Already isolated. The raw copy is only compared with it |
| Day 101, from 8,745,798 | 1,892 | Earlier history without labels. Never scored |
| **Days 102 to 140**, 8,812,800 up to but not including 12,182,400 | **115,790** | Scored. 4,551 frauds on record |
| Day 141, both parts | – | **Not read** |
| Final period, from 12,192,900 | – | **Not read** |

**How the reader stops in time.** The file is in time order, and the counts above are frozen. So exactly 472,006 rows are needed. A row has at least one byte per column, so the reader asks only for bytes that must still belong to those rows. It never asks for one byte more. The training-only file was made the same way.

**Why the first 472,006 rows are the allowed ones.** This is settled before the file is opened, not by noticing a wrong row later:

| Evidence | What it shows |
|---|---|
| **P0-T4 scan, 26 November,** in [PROGRESS](../../PROGRESS.md) | The whole file is in time order, and its first 472,432 rows end the validation period |
| **Frozen split and cohort manifests** | Validation has 118,108 rows: 1,892 on day 101, 115,790 on days 102 to 140 and 426 on day 141 |
| **The sum** | 472,432 − 426 = 354,324 + 1,892 + 115,790 = **472,006** |
| **Same file** | Same size, and last written at 16:48 on 26 November, before those scans. The manifests' own hashes are fixed in the code |

**What this rests on:** the size and the time of last writing show that the file did not change. They are not a hash. A full hash would read the final period, so it is not made. If any of this disagrees, nothing is opened.

**What cannot be avoided:** the label sits inside each raw line, so its characters pass through memory when payments are extracted. The program does not look at, keep, count or print them. A test puts unreadable text there and nothing changes.

| Risk | Protection |
|---|---|
| **Wrong source file** | Same size, and its training rows must rebuild the approved payments file hash. The whole file is **not** hashed, because that reads the final period |
| **Final-period row** | The boundary above comes first. Then the training rows are read alone and must match the approved file before a later row is requested. As a last check, each row must be on the day its place in the file implies |
| **Part-days** | Day 101 and days 102 to 140 must match their recorded counts |
| **Labels in scoring** | The payments folder has no label. A label file does not exist until everything is frozen |
| **Labels of day 101** | Never read |
| **Later payments changing earlier inputs** | Payments are replayed in time order. Tested |
| **Identity data** | **Not opened.** No record shows that this file is in payment order, so a safe stopping point cannot be shown. The split with and without identity data is left out. It never decided anything |
| **Repeated payment** | A repeated ID rejects the whole extraction |
| **Raw file changed between the two reads** | When labels open, every scored payment must still equal the saved one |

An isolated validation file does not exist today, so it has to be made. The private folder is `data/processed/m4b`, which Git ignores.

## 4. Commands, in order

Each line starts a new worker process under fixed limits (section 9). Every stage saves its output completely or not at all, and never overwrites one. Real stages refuse to run without these limits, with uncommitted code, or with other package versions.

| Step | Command | Reads |
|---:|---|---|
| **0** | Record the approval: set `APPROVED_PROTOCOL_SHA256` and commit only that line | – |
| **1** | `python -m experiments.m4b extract-payments` | Raw file to day 140, no labels. The training part is read twice |
| **2** | `python -m experiments.m4b fit 1` | Training only |
| **3** | `python -m experiments.m4b fit 2` | Training only |
| **4** | `python -m experiments.m4b score n3 1` | Payments only |
| **5** | `python -m experiments.m4b score n3 2` | Payments only |
| **6** | `python -m experiments.m4b score a0 1` | Payments only |
| **7** | `python -m experiments.m4b freeze`, then commit `m4b_frozen.json` | Saved scores |
| **8** | `python -m experiments.m4b open-labels` | Raw file to day 140, **labels of days 102 to 140, once**. The training part is read twice |
| **9** | `python -m experiments.m4b evaluate` | Saved scores and labels |

**Total: 2 fits, 2 N3 scoring runs and 1 A0 scoring run.** The repeats only prove the same result comes out twice. They are not extra evidence that N3 is better.

A0 is scored once, never fitted. That proves the new data is the same as before, and allows group comparisons.

## 5. Checks before labels

All must hold. If one fails, labels stay closed and A0 stays.

| Check | Must hold | Tolerance |
|---|---|---|
| **P1** | Same code, packages, setup and protocol in every stage | Exact |
| **P2** | Both fits give the same model file and category codes | Exact bytes |
| **P3** | Both N3 scoring runs give the same scores and raw scores | Exact bytes |
| **P4** | A0's 115,790 scores match `4f601332e2a68c024177ca064c0a5f19f58d1f1040189f35d422df9a22d10822`, and its lists at all four budgets match the record | Exact |
| **P5** | N3 and A0 have the same days, payments and number of reviews each day as the record, at all four budgets | Exact |
| **P6** | For all 1,143 payments N3 selects, 38 saved contributions plus the base add up to the raw score. They are added up again from the saved file | 0.00000001 in log-odds |
| **P7** | Loading the saved N3 model, encoding and scoring 115,790 payments takes at most 60 seconds, and the process uses at most 2 GB | As stated |

**Also stops the run:** a missing or infinite score, raw score or contribution, wrong LightGBM settings, seeds or thread count, inputs other than the 38, or a model that scores differently after saving.

**Files are hashed again, not trusted.** `freeze`, `open-labels` and `evaluate` each hash every saved file: payments, both models, both sets of category codes, both N3 score, raw-score and contribution files, A0's scores and each stage's own record. They also check that each score file belongs to its model and payments, that A0's released files and the training files are unchanged, and that the review lists come out the same.

**Frozen and committed before labels:** hashes of data, code, model, category codes, scores and every review list, plus the results of P1 to P7.

## 6. Pass or fail

**Review rule:** after each day closes, `floor(1% of that day's payments)` reviews. Highest score first, then earlier time, then lower payment ID. In all 1,143 reviews. A0 found 542 frauds.

| Rule | Must hold | Source |
|---|---|---|
| **R1. Beats A0** | Lower end of the 95% interval for recall(N3) − recall(A0) is **above 0**. A tie fails | [M4 plan](../model-improvement-audit/EXPERIMENT_PLAN.md) |
| **R2. Precision** | Lower end of N3's 95% interval is **at least 40%** | D-008 number |
| **R3. False positives** | Upper end of N3's 95% interval is **at most 6** per 1,000 scored payments | D-008 number |
| **R4. Beats every simpler model** | As R1, against each of the seven below | Evaluation contract |
| **R5. Both halves** | N3's precision is at most 2 points below A0's in each half | M3 rule 3 |
| **R6. Average precision** | At least **0.23563781686773736**, which is A0's 0.24563781686773736 minus 0.01 | M3 rule 6 |

**N3 passes only if P1 to P7 and R1 to R6 all hold.** A missing or undefined value is not a pass, and neither is an interval with even one undefined draw.

**Before any comparison:** exactly these seven simpler models and A0 must be present. Each must have days 102 to 140 in order, with the same payments, frauds and reviews each day. The reviews must equal the budget. Otherwise there is no verdict.

**The halves, fixed now:**

| Half | Reviews | A0 found | N3 needs at least |
|---|---:|---:|---:|
| Days 102 to 120, 19 days | 576 | 282 | 271 |
| Days 121 to 140, 20 days | 567 | 260 | 249 |

**The seven simpler models.** Their saved daily counts are used. They are not scored again.

| Model | Found in 1,143 | Model file, start of SHA-256 |
|---|---:|---|
| Logistic regression, C = 0.1 | 370 | `689033f88eca18cf` |
| Logistic regression, C = 1 | 372 | `a4f16279427b8b7c` |
| Logistic regression, C = 10 | 359 | `be0c6748e970f407` |
| Tree, depth 3, leaf 100 | 381 | `2c04ea90044d3343` |
| Tree, depth 3, leaf 500 | 384 | `b72cc09848a2af3c` |
| Tree, depth 4, leaf 100 | 372 | `c9c451b271b73605` |
| Tree, depth 4, leaf 500 | 322 | `73ab45378a7cc1a8` |

Their daily counts come from `daily_checkpoint.json`, SHA-256 `5df57c1b272e46e02a2e528107c25cf850982c04bcfe2a10eb26cb06eb8677b3`.

**Uncertainty:** draw 39 whole days with replacement, 2,000 times, seed 20261126. The same draws are used for every model, so each comparison is paired. The interval runs from the 2.5th to the 97.5th percentile. The draws must match `77f494b2a146908ec1bf780df53b7574b9003dc4a1b2b763cee403132ee06014`.

**After labels, before any rule is applied:** A0's daily counts at all four budgets must equal the record, and its average precision must match within 0.000000000001. This proves the same payments, labels and budgets.

**R2 and R3 borrow the D-008 numbers. Passing them here does not meet D-008,** which is about the final period. The owner chose those numbers after seeing results on these same days.

**Gain below 35 frauds (3 points):** reported as small even if R1 holds. The owner then decides whether it is worth the B1 work.

## 7. What to expect

- **N3's gain on research days, scaled to this check:** about +45 frauds, roughly +1 to +89.
- **So R1 is close to a coin toss,** about 50%, even if that gain is fully real. It is probably a little too high, because those days helped choose the candidate.
- **A fail would not prove N3 is worse.** It would mean the evidence is not strong enough to replace A0.

## 8. Reported, not deciding

- Budgets of 0.5%, 2% and 5%
- First observed positives, `card1` values unseen in training, product C, missing region
- Share of found frauds on `card1` values with an earlier fraud, with labels known at once and after 28 days
- Daily totals, overlap of the two lists, 3 and 7-day blocks, Brier score and score bins

For these groups, labels of day 101 count as unknown, because they are never read.

## 9. If something goes wrong

| Case | What happens |
|---|---|
| **A stage stops before labels** | It leaves no folder. Record the cause and run the same command again, once |
| **A check P1 to P7 fails** | Stop. Labels stay closed. A0 stays |
| **`open-labels` is interrupted** | It leaves no label file. Run the same command again. If it finished, it refuses a second time. It also gets one repeat only |
| **`evaluate` is interrupted** | It leaves no result. Run the same command again |
| **`evaluate` has a fault in its code** | Stop and report. Changed code is refused after freezing, so a correction needs the owner's approval. No new fit, score or list |
| **Anything frozen has changed** | Stop and report. No labels, or no result |
| **A rule fails** | **A0 stays.** No tuning, other seed, other candidate, changed rule or second try |
| **A0's record is not reproduced** | Stop and report. No verdict on N3 |
| **A limit is reached** | The worker is ended and its unfinished files are removed. This counts as an interruption |

**Limits, enforced by the runner:** 30 minutes of running time in all stages together, 5 minutes for each `fit` command, and 6 GB of reserved memory for every stage. Time between commands does not count. Windows ends the worker even if the supervisor itself is killed. Only one stage can run at a time. Real runs work on Windows only.

## 10. Saved evidence

- **Private, never in Git:** payments, labels, models, category codes, scores
- **In Git:** `m4b_frozen.json` with hashes and `m4b_result.json` with totals, pass or fail
- **Never published:** a payment, card value, ID or single score

## 11. Conflicts with approved decisions

| Decision | Conflict | When it matters |
|---|---|---|
| **P-011** | N3's 23 behaviour inputs are approved for isolated experiments only | Before product use |
| **D-008, evaluation contract** | Name A0 as the retained model | Before promotion |
| **D-009** | Allows one Policy Lab release, with A0's exact hashes | Before a new release |

None of them blocks this check.
