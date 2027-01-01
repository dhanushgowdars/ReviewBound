# M1: AI/ML audit and improvement plan

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](../../ML_RESEARCH_SUMMARY.md).

**Date:** 23 December 2026. **Status at that date:** complete, awaiting review by the project owner. **The recommendations are proposals, not approved work.**

No model was trained. No model, feature, backend, screen or database was changed. The final evaluation period was not opened.

| File | Contents |
|---|---|
| This file | Findings and recommendations |
| [FEATURE_CANDIDATES.md](FEATURE_CANDIDATES.md) | Every feature family, with formula, risk and cost |
| [EXPERIMENT_PLAN.md](EXPERIMENT_PLAN.md) | Experiments, acceptance rules, leakage controls, exact M2 scope |
| [SOURCES.md](SOURCES.md) | External research, dates, and what each source is good for |
| [`limits.py`](limits.py), [output](limits_output.txt) | Recall limits and daily stability, from saved results only |
| [`column_timing.py`](column_timing.py), [output](column_timing_output.txt) | Whether the unused columns look backwards only. Training days 1–100, no labels |

**How to read the tags:** **Fact** was checked in this audit. **Reported** comes from earlier project results. **Research** comes from outside. **Hypothesis** is untested. **Proposal** needs approval. **Open** is unresolved.

## 0. Summary

1. **The baseline is verified.** All eight reported numbers match the saved evidence.
2. **Recall of 11.9% must be read against the capacity limit.** At a 1% budget no model can exceed 25.1%. The model finds 47.4% of what is possible.
3. **The improvement opportunity is precision inside the same 1,143 reviews.** 601 of them found nothing. Each extra precision point finds about 11 more fraud payments.
4. **The current history features contribute little measurable signal.** They count all past activity and never expire. They may add little. Recent-activity features are the best-supported replacement, and need no new source column.
5. **The card-field encoding appears inefficient.** 11,735 columns are created and 234 are used. An earlier rough test hints that a simpler encoding alone could help. This is the cheapest experiment.
6. **The 86.7% and 96.6% figures came mostly from the masked `C` columns.** Those columns behave as if they look mostly backwards, but this cannot be proved. Using them is an owner decision, not an engineering one.
7. **Keep LightGBM.** Features are the constraint, not the algorithm. Test one challenger, CatBoost. No deep learning, graph network or language model.
8. **P-010 is a file-identity problem.** All available evidence says the two preprocessors behave the same.
9. **17 commits had no remote copy at the time of the audit.** This was the most urgent practical risk.

## 1. Verified repository state

| Check | Result |
|---|---|
| Starting point | `v1/t2b-demo-sessions` at `9695135`, clean, no stash, no newer work. **Fact** |
| This work | Branch `v1/m1-model-audit`, documentation only |
| GitHub, read with `git ls-remote` | `main` `5e36dc2`; `backup/local-latest` `1f8a1d4`. **Fact** |
| **Backup** | **The 17 commits `f894d8a` to `9695135` (all of T1, T2a and T2b) are on no remote.** No private backup was found. **Fact** |
| `blueprint.md`, `DECISIONS.md` | Unchanged |

The GitHub repository is public, so pushing there publishes the work. Nothing was pushed. A private remote or a `git bundle` copied to another device would remove the risk. See section 20.

Documents that did not match the code or evidence:

- `PHASE_4_RESULTS.md` says files were restored "without retraining". The reconstruction's own manifest records a full search and refit. The result was byte-identical, so no number is affected.
- `DEMO_API.md` and the T2c work order placed hosting work under T6. T6 is only the protected final evaluation. **Corrected in this milestone.** Public hosting needs its own owner decision.
- `REMAINING_DELIVERY_ROADMAP.md` already used the names M1 to M7 for older delivery work. A note now separates them from this model work.

## 2. Independent review of T2b

**Verdict:** no high-severity problem. Isolation, completion and outcome hiding hold. Correct TB-1 and TB-2 before any public hosting.

This was a fresh read of the code, plus two direct checks that used no database. The suite was not rerun, because it creates and drops databases and no code changed.

| Area | Finding |
|---|---|
| Isolation | Sound. Every run route checks session and run together. Another visitor's run, the base run and an unknown ID give the same 404. |
| Start and start again | Sound. A lock covers the limits. A repeated request returns the same run. |
| Lost first response | Sound. The same start key returns the same run with a new cookie, for 10 minutes and at most 10 cookies. |
| Cookies | Sound. HttpOnly, `SameSite=Strict`, Secure by default. Only hashes are stored. |
| Database separation | Sound. The name and source are checked once per process. |
| Completion | Sound. The service and a database rule both require the reveals. |
| Outcome leakage | None found. Outcomes appear only after a decision and reveal, or in missed cases after completion. |

| ID | Severity | Finding | Recommended correction |
|---|---|---|---|
| TB-1 | Medium, before hosting | Limits are global. At 30 starts a minute, one client can take all 200 places in about 7 minutes and hold them for a day. Already documented. | Per-address limits at the proxy, and a shorter idle expiry |
| TB-2 | Medium, before hosting | `_prepare_current` takes one of four preparation slots **before** waiting for the visitor's row lock. Repeated clicks by one visitor can hold every slot, with no timeout. Found by reading, not reproduced. | Lock the row first without waiting and answer "preparing". Add a timeout. |
| TB-3 | Low | `historical_only` lets the request continue when its own check fails. **Confirmed by a direct call.** It matters only if the main database is wrongly set to the demo one and the failure is brief. | Answer 503 instead |
| TB-4 | Low | Every unexpected error in `/demo` becomes 503 with only its type logged. A real bug would look like an outage. | Log the location, still without values |
| TB-5 | Low | The database rule alone would allow a synthetic run with zero cases to complete. The service refuses it. | Add the zero case to the rule in the next migration |

**Effect of switching off the route guard in two tests:** coverage is not weakened. Those tests check what the shared layer returns, and keep every assertion. The guard has its own test. Its list was compared with the application: it covers **all 12** historical run routes, on a normal app and on a deliberately misconfigured one. The gap is TB-3, which no test covers.

These corrections are small. They are recommended before hosting and were not made here.

## 3. Current AI/ML architecture

```text
590,540 IEEE-CIS payments, sorted by time
  → 16 inputs per payment: 12 current fields + 4 history values (strictly earlier rows only)
  → preprocessor fitted on training rows: median fill, scaling, missing flags, one-hot → 12,967 columns
  → LightGBM, 626 trees → raw score, used only for ranking
  → each day, after it closes: top floor(1%) → cases with reasons → human decision → outcome
```

| Part | Current state | Assessment |
|---|---|---|
| Split | Train 354,324 rows; validation days 102–140; final days 142–181, closed | Strong. Keep unchanged. |
| Time safety | Rows in the same second share one snapshot, then enter history together | Strong. Tested both ways, batch and step by step. |
| Missing values | Median plus a flag. A missing key gives missing history. | Correct but indirect. LightGBM handles missing values itself. |
| Encoding | One-hot, including 11,735 `card1` columns | Weak. See 4.2. |
| Scaling | Applied to trees | Harmless, no benefit |
| Imbalance | No class weight | Reasonable for ranking. Weighting distorts scores and is not expected to help much. |
| Search | 16 settings, one validation tail inside training | Weak. Scores ranged only .166–.193 and the best tree count ranged 59–693, so it mostly measured noise. |
| Early stopping | Average precision on that single tail | Weak for the same reason. 626 trees is not a well-determined number. |
| Selection | Paired day-block bootstrap, 2,000 draws, against every simpler model | Strong |
| Policy | `daily-top-share-v1`, ties by time then ID | Strong. Keep. |
| Reasons | Exact contributions that add up to the raw score | Strong. Associations, not causes. |
| Calibration | Checked, not applied. Scores are not probabilities. | Accurately stated. Needed only for money-based ranking. |
| Reproducibility | Fixed seed, hashes, byte-identical model on refit | Very strong |
| Serving | Checks hashes, tree count and version names before loading | Strong, but the values are fixed in code. See section 14. |

**Label timing, Reported:** labels were finalised after 120 days. Training up to the day before evaluation is a retrospective test. A live system would not have those labels yet. No earlier experiment measured the effect.

## 4. Exact feature inventory

All 16 are available when the payment is scored. "Share" is this model's share of total gain and of splits. It shows use, not proven value: gain favours fields with many categories.

| # | Input | Meaning | Calculation | Missing | Gain / splits |
|---|---|---|---|---|---|
| 1 | `TransactionAmt` | Amount, dataset USD | Current row | Median + flag | 11.9% / 17.4% |
| 2 | `ProductCD` | Product code, 5 values | Current row | Own category | 5.4% / 3.0% |
| 3 | `card1` | Masked card attribute. **Not a card number.** | Current row, one-hot | Never missing | 10.9% / 13.3% |
| 4 | `card2` | Masked card attribute | One-hot | Own category, 1–2% | 8.4% / 9.3% |
| 5 | `card3` | Masked card attribute | One-hot | Own category | 10.3% / 1.2% |
| 6 | `card4` | Card network | One-hot | Own category | 0.4% / 0.7% |
| 7 | `card5` | Masked card attribute | One-hot | Own category, 1–2% | 2.2% / 2.7% |
| 8 | `card6` | Card type | One-hot | Own category | 5.0% / 1.2% |
| 9 | `addr1` | Masked region | One-hot | Own category, 8–14% | 8.5% / 7.9% |
| 10 | `addr2` | Masked country | One-hot | Own category, 8–14% | 2.9% / 0.2% |
| 11 | `P_emaildomain` | Payer email domain | One-hot | Own category, 14–18% | 6.4% / 6.5% |
| 12 | `R_emaildomain` | Recipient email domain | One-hot | Own category, **61–85%** | 9.3% / 4.4% |
| 13 | `card1_prior_count` | Earlier payments, same `card1` | Strictly earlier rows | Missing if key is missing | 7.2% / 13.4% |
| 14 | `card1_prior_mean_amount` | Mean of those amounts | Strictly earlier rows | Missing if none | 4.4% / 8.8% |
| 15 | `proxy_prior_count` | Earlier payments, same `card1` + `addr1` + payer domain | Strictly earlier rows | Missing if any part is missing | 3.6% / 5.5% |
| 16 | `proxy_prior_mean_amount` | Mean of those amounts | Strictly earlier rows | Missing if none | 3.1% / 4.8% |

### 4.1 Limited contribution of the history features

The history features are central to the product idea, so their measured contribution matters.

| Period | Found at 1% with history | Without history | Difference |
|---|---:|---:|---:|
| Days 41–60 | 331 | 324 | +7 |
| Days 61–80 | 400 | 404 | −4 |
| Days 81–100 | 271 | 250 | +21 |
| Validation, 102–140 | 542 | 511 | +31 |

**Reported.** Average precision on validation was slightly *higher* without them (.2470 against .2456). No paired interval was saved for this comparison. A difference of 31 is smaller than the ±52 to 56 seen for other comparisons, so benefit is not established.

Reasons for the limited contribution:

- **They never expire.** Ten payments in ten minutes and ten in three months look the same.
- **They grow with time.** The model scores later days with counts larger than it saw in training.
- **`card1` alone is broad.** 11,731 values cover 353,716 payments. It is not a customer.
- **The useful comparison is missing.** The model gets the amount and the mean, but not "how many times larger than usual". The hand-written rule does.

### 4.2 Inefficient card encoding

| Field | Columns created | Columns the model ever uses |
|---|---:|---:|
| `card1` | 11,735 | 234 |
| `card2` | 500 | 132 |
| `addr1` | 309 | 56 |

**Fact.** LightGBM requires 100 training rows on each side of a split, so rare values can never be used alone. A value first seen after training is ignored. LightGBM's documentation says its own category handling often beats one-hot, and suggests treating very large categories as numbers ([source](https://lightgbm.readthedocs.io/en/stable/Advanced-Topics.html)).

## 5. Interpretation of the baseline

**Verified** from `artifacts/p2_t4_selection/daily_checkpoint.json`:

| Measure | Value |
|---|---|
| Trees | 626 |
| Eligible payments / positives | 115,790 / 4,551 (3.93%) |
| Reviewed at 1% | 1,143 |
| True positives / false positives | 542 / 601 |
| Missed | 4,009 |
| Precision | 47.42%, interval 42.65–52.17 |
| Recall | 11.91%, interval 10.65–13.22 |
| Average precision | .2456 |

A random queue would be 3.9% precise, so the model is about 12 times better than chance.

**Performance varies by segment, Reported:**

- Product W has 1,979 positives but gets 165 reviews. Product C gets 735 reviews and produces 434 of the 601 false positives.
- Recall is 17.0% where identity data exists and 5.7% where it does not. Identity is never a model input.
- Precision was 58.7%, 65.7% and 40.1% in three earlier windows. A single number hides this movement.

## 6. Theoretical limits

```text
recall = precision × reviews ÷ positives        best recall = reviews ÷ positives
```

Because each day has its own budget, the exact limit adds up `min(slots, positives)` for each day.

| Budget | Reviews | Best possible recall | Current recall | Share of best |
|---:|---:|---:|---:|---:|
| 0.5% | 562 | 12.4% | 6.4% | 51.6% |
| **1%** | **1,143** | **25.1%** | **11.9%** | **47.4%** |
| 2% | 2,299 | 50.5% | 19.1% | 37.8% |
| 5% | 5,773 | 97.9% | 34.2% | 35.0% |

- Every day has more positives than slots (61–194 against 20–42). So at 1%, **precision and share of best recall are the same number**.
- Daily rounding costs 14 slots against one pooled queue. It is not worth changing.

**What a better model would mean with the same 1,143 reviews.** These are arithmetic, not targets.

| Precision | Found | Extra | Recall |
|---:|---:|---:|---:|
| 47.4% now | 542 | | 11.9% |
| 55% | 629 | +87 | 13.8% |
| 60% | 686 | +144 | 15.1% |
| 70% | 800 | +258 | 17.6% |
| 80% | 914 | +372 | 20.1% |
| 100% | 1,143 | +601 | 25.1% |

**Consequence for reporting:** state the share of the best possible result, 47%, next to recall, 11.9%. High recall is not achievable at a 1% budget.

**Smallest detectable gain.** On validation, paired comparisons had a 95% half-width of about 52–56 payments, or 4.5–5 precision points. Smaller gains may be real but cannot be shown there. Daily precision ranged from 17% to 87%, so single days mean little.

## 7. The 86.7% and 96.6% experiments

**Not official performance.** Full conditions are in [the earlier note](../2026-12-23-feature-headroom/README.md).

| Question | Answer |
|---|---|
| Metric | Precision at a 1% daily budget |
| Data | Training rows, days 1–100 only |
| 86.7% | Train 1–80, test 81–100: 585 of 675, against 315 with current inputs |
| 96.6% | Train 1–60, test 61–80: 588 of 609, against 446 |
| Added | `C1–C14`, `D1–D15`, `dist1–2`, `M1–M9`, hour |
| Preparation flaw | Category codes for the 61–80 test were built from days 1–80. No label leaked. It affects 96.6% and its 73.2% comparison, not 86.7%. |
| Comparable with 47.4%? | **No.** Different days, model, tree count, encoding and preparation |
| Main driver | `C` alone: 81.6% and 91.8%. `D` alone: 65.8% and 78.8%. `M`: nothing. |

### Encoding comparison on the same days

The official pipeline was also measured on those same days, with the same training days, review counts and 16 inputs:

| Test days | Official pipeline | Rough experiment, same 16 inputs | Difference |
|---|---:|---:|---:|
| 61–80 | 400 of 609 (65.7%) | 446 (73.2%) | +46 |
| 81–100 | 271 of 675 (40.1%) | 315 (46.7%) | +44 |

The rough version used LightGBM's own category handling and 400 trees. The coding flaw does not affect days 81–100. **Hypothesis:** simpler encoding alone may add several points, with no new data and no contract question. It is two windows without intervals, so it needs the proper test in X1.

### Timing evidence for the `C` and `D` columns

**Fact**, from training days 1–100, without labels:

| Test | Result | Suggests |
|---|---|---|
| Whether `D3` matches the gap to the previous payment of the same proxy card | 93.5% of 99,817 pairs. For the next payment: 19.6% | `D3` looks backwards |
| Whether `C` values follow earlier or later activity | `C13`: +.42 earlier, +.09 later. `C1`: +.18 and +.06 | Mostly backwards |
| Whether first-payment `C` values are larger for cards that later become busy | Medians are all 1. The `C13` mean rises from 7.7 to 17.9 | Weak sign of something else, perhaps shared attributes |
| Stability over time | Not stable. `D11` missing falls from 71% to 38%; `D10` from 30% to 6% | Drift risk |

**Conclusion.** No sign of strong future leakage, but no proof of safety. The provider has not published when they are calculated or what they count. They may also echo how labels were linked: the host says payments linked to affected attributes were also labelled fraud.

**Keep:** the direction, and the encoding hypothesis. **Discard:** the numbers as evidence of performance.

## 8. External research

Full list with dates and links: [SOURCES.md](SOURCES.md).

| Finding | Source | Use here |
|---|---|---|
| The winning approach built a card identity from `card1`, `addr1` and `D1`, then averaged other columns over it. Those averages used whole files, including **later** payments. | [NVIDIA with Chris Deotte, 2021](https://developer.nvidia.com/blog/leveraging-machine-learning-to-detect-fraud-tips-to-developing-a-winning-kaggle-solution) | The idea is useful. The method breaks our time rule. |
| Combining recent transactions helps in many cases, not all, and window length matters a lot | [Whitrow et al., 2009](https://eprints.bbk.ac.uk/7462) | Test several windows |
| Recency, frequency and amount over 1, 7 and 30 days is the standard starting point | [Fraud Detection Handbook](https://fraud-detection-handbook.github.io/fraud-detection-handbook/Chapter_3_GettingStarted/BaselineFeatureTransformation.html) | Basis for families A and B |
| Fraud systems should be judged by precision within the daily alerts investigators can check | [Dal Pozzolo et al., 2018](https://doi.org/10.1109/TNNLS.2017.2736643), [Handbook](https://fraud-detection-handbook.github.io/fraud-detection-handbook/Chapter_4_PerformanceMetrics/TopKBased.html) | Confirms our main metric |
| Leave a gap for late labels and move the window through time | [Handbook](https://fraud-detection-handbook.github.io/fraud-detection-handbook/Chapter_5_ModelValidationAndSelection/ValidationStrategies.html) | Adds a gap test |
| **Counter-evidence:** in an Amazon benchmark, adding count and age aggregates did not improve this dataset (CatBoost .923 to .923, LightGBM .921 to .917 ROC AUC) | [Grover et al., 2022](https://arxiv.org/abs/2208.14417) | Our gains may be small. Their inputs and metric differ. |
| On this dataset in time order, a complex ensemble gained nothing reliable over XGBoost, and a graph model did not beat its version without links | [arXiv 2604.14231, 2026](https://arxiv.org/abs/2604.14231) | Supports skipping both |
| Ranking objectives beat classification for expected precision under limited capacity, but not for average precision | [Vanderschueren et al., 2022](https://arxiv.org/abs/2202.04369) | One optional experiment |
| Adyen uses tree models for transaction fraud and saw no proof that deep learning is worth its cost there | [Adyen, 2024](https://www.adyen.com/knowledge-hub/how-adyen-does-ai) | Supports staying with trees |
| Stripe moved to a neural network, and removing XGBoost without a replacement would have cost 1.5% recall | [Stripe, 2023](https://stripe.com/blog/how-we-built-it-stripe-radar) | Their scale is not ours |
| Razorpay's own systems compute hundreds of features in real time and name card testing and velocity abuse as problems | [Ververica on Razorpay, 2020](https://www.ververica.com/blog/flink-powered-model-serving-real-time-feature-generation-at-razorpay), [AWS on Razorpay](https://aws.amazon.com/blogs/big-data/how-razorpay-built-real-time-anomaly-detection-with-amazon-msk/) | Velocity features match problems Razorpay has described publicly |

**Three cautions**

- Many published scores for this dataset use random splits, which mix the same cards into training and test. Do not compare them with ours.
- Papers that split it 60/20/20 by time probably test on the same rows as **our closed final period**. Their scores for that period are left out of this report and must not guide choices. See section 20.
- Kaggle's discussion pages could not be read automatically. The label rule comes from our existing `EVALUATION_CONTRACT.md`.

## 9. Ranked feature recommendations

Details: [FEATURE_CANDIDATES.md](FEATURE_CANDIDATES.md). Expected value is a judgement, not a measurement.

| Rank | Change | New source columns? | Expected value | Risk | Release |
|---:|---|---|---|---|---|
| 1 | Simpler encoding, same 16 inputs | No | Medium | Very low | V1 |
| 2 | **A. Recent activity:** counts and sums over 1 hour, 24 hours, 7 days; time since last payment | No | Medium | Low | V1 |
| 3 | **B. Amount behaviour:** ratio to usual, repeated amounts | No | Medium | Low | V1 |
| 4 | **C + D. Change and sharing:** first use of an email or region, many emails on one card, same amount across many cards | No | Low to medium | Low | V1 |
| 5 | **E. Hour of day** | No | Low | Clock offset is unknown | V1 test |
| 6 | **F1. `D1`–`D3`** | Yes | Medium | Best supported masked columns, still unproved | Owner decision |
| 7 | **F2. `C1`–`C14`** | Yes | **Probably largest** | Meaning and timing unproved | Owner decision |
| 8 | `V`, `dist`, `M`, other `D` | Yes | Unclear | Opaque, drifting, hard to explain | Not V1 |
| 9 | **G. Graph network** | No | Unproved | High cost | Not V1. Rank 4 captures the simple part. |
| — | Identity fields, past fraud per card | Yes | | Time unknown; built from labels | **Excluded** |

Ranks 2 to 5 use only permitted columns, but the feature contract lists its history features by name. **Adding any of them still needs a contract amendment** (P-011).

**Recommendation on `C` and `D`:** first find out what permitted columns can do. Then measure `C` and `D` as a separate research track on training days. If the gap is large, adopting them can be defended with a plain disclosure, because the provider supplies them with the payment. Any adoption must be disclosed.

## 10. Ranked model recommendations

| Rank | Model | Verdict | Why |
|---:|---|---|---|
| 1 | **LightGBM, improved** | Main path | Fast, reproducible to the byte, exact reasons, already integrated |
| 2 | **Current LightGBM** | Keep as the reference | Must be beaten to be replaced |
| 3 | **CatBoost** | One challenger, on the final features | Built for categories. Has exact contributions. Needs a 97 MB package. |
| 4 | Ranking objective in LightGBM | Optional, one run | Matches the budget. May weaken wider metrics and changes the score's meaning. |
| 5 | Logistic regression, shallow trees | Keep as references | Already saved. Simple reference baselines. |
| 6 | XGBoost | Skip unless CatBoost cannot run | Very similar to LightGBM, so it adds little information |
| 7 | Random forest | Skip | Large and slow, no expected advantage |
| 8 | Ensemble | Skip in V1 | Doubles serving and explanation work for small gains |
| 9 | Deep learning | Skip | Medium-sized tables favour trees ([Grinsztajn et al., 2022](https://arxiv.org/abs/2207.08815)). 11,988 positives, 4 GB GPU. |
| 10 | Graph network | Skip | Needs reliable identities, which this data lacks |
| — | Language model | No role in ranking | Would be decorative |

| | Fit per window | Package | Reasons | Scoring | Upkeep |
|---|---|---|---|---|---|
| LightGBM | about 5–15 s | Installed | Exact | Milliseconds | None added |
| CatBoost | about 2–6 min, unmeasured | 1.2.10 has a Python 3.14 Windows build, 97 MB | Exact | Milliseconds | One dependency |
| XGBoost | about 10–30 s, unmeasured | 3.5.0, 53 MB | Exact | Milliseconds | One dependency |
| Deep learning | 10–60 min, unmeasured | Over 1 GB | Approximate | Higher | High |

**Techniques**

| Technique | Decision |
|---|---|
| Class weights, sampling | No. The budget sets the workload, not a threshold. |
| Tuning | 12 settings, averaged over three windows instead of one tail |
| Early stopping | Choose the tree count from three windows, then fix it |
| Feature selection | By family, on training windows. No automatic selection. |
| Calibration | Only if money-based ranking is approved later |
| Drift | Report missing rates and score shifts by period. No automatic retraining. |

## 11. Experiment matrix

Full rules: [EXPERIMENT_PLAN.md](EXPERIMENT_PLAN.md). **None has been run.**

| ID | Question | Settings tried |
|---|---|---:|
| X0 | Do we reproduce 331, 400 and 271 exactly? | 1 |
| X1 | Does simpler encoding help on its own? | 2 |
| X2 | + recent activity | 1 |
| X3 | + amount behaviour | 1 |
| X4 | + change and sharing | 1 |
| X5 | + hour of day | 1 |
| X6 | Everything kept, then remove one family at a time | 5 |
| X7 | Small tuning search | 12 |
| X8 | CatBoost, same features | 1 |
| X9 | Ranking objective, optional | 1 |
| R1–R3 | Research only: `D1`–`D3`, `C`, both | 3 |

**Main rules, fixed before any run**

- Train and test inside days 1–100: test windows 41–60, 61–80 and 81–100. That is 1,848 reviews, and the baseline finds 1,002.
- A candidate must gain at least 3 precision points overall, with a paired interval above zero, without losing more than 2 points in any window.
- One finalist meets the current model on validation, once.
- If nothing passes, **the current model stays**. That is a valid result.

## 12. Leakage prevention

**Fact:** current features are safe. The model, preprocessor and history use only training rows and strictly earlier payments.

Proposed additions:

1. **A training-only file.** Experiments read a hashed extract that ends at the training cut. Later labels are then absent, not merely avoided.
2. Validation labels load only inside the single M4 comparison command.
3. Windows count strictly earlier seconds. Rows in the same second never see each other.
4. A missing key gives a missing value, never a shared "unknown customer".
5. Tests change a future row, a label and a same-second row, and require identical features.
6. No feature uses a label, including "past fraud on this card".
7. Category codes, frequencies and fills are learned inside each training window. This fixes the earlier flaw.
8. Every configuration tried is recorded, including failures.

**Validation has already been used** for eight models, four budgets and the choice of policy. A new win there is a checkpoint, not proof. Only the final period can confirm it.

## 13. P-010: the preprocessor identity

**Update, 24 December 2026:** this is now [solved](../m4-model-selection/M4A_REPORT.md#4-p-010-solved). The historical file can be rebuilt with its exact hash. The text below is the earlier state.

| | Historical | Reconstructed |
|---|---|---|
| SHA-256 | `849525aaf44237bfc9dfb7045d182bb23d41d0540a6692b07cc553c2d3107e52` | `e093cf2bd4ca0fdbac256d83928f58660438836e9ad94b9e81f7a3dbbbb92cce` |
| File | **Lost.** No copy in either project folder. | Present |
| Named in | D-009 | Current runtime and local release |

**Evidence that they behave the same, Fact:**

- All 8 model files trained on their output are byte-identical, including LightGBM (`0d1a1f6a…`).
- All 32 saved queues match: 8 models at 4 budgets. So do every daily count and interval.
- The recorded score digest `4f601332e2a6…` is the same in both.
- In a field-by-field comparison of the saved results, only hashes, timings, paths and similar run details differ.
- Loading and saving the *same* reconstructed object changes its hash to `2bd003fe…`. So this file format can change bytes without changing behaviour.

**What cannot be shown:** the historical file is gone, so its output cannot be compared directly. Agreement is proved for training and validation rows. For later rows it is a very strong inference.

**Proposed checks, before T6 and without final data:**

1. Fingerprint the *contents*: column order, categories, medians, means, scales. Use that as the identity instead of the file hash.
2. Refit from training rows and require the same fingerprint.
3. Transform the same rows with both the saved and the refitted object, and require equal values.
4. Recompute validation scores and require the recorded digest.

**Owner decision:** if the current model goes to T6, amend D-009 to accept the reconstructed identity with this evidence. If M4 picks a new model, it gets a new identity. P-010 then matters only for the comparison model. Neither file was changed or replaced.

## 14. Backend consequences of a new model

| Part | Change needed |
|---|---|
| Feature contract and engine | New version beside the old. The old one stays for the old model. |
| Runtime loader | `api/model_runtime.py` fixes 626 trees and version names in code. Read them from a manifest. |
| Preparation and scoring | New features need up to 7 days of payments in memory, about 25,000 rows. Small. |
| Policy and ranking | **No change** |
| Reasons | Same exact method. Simpler, because each field would be one column. |
| Case evidence | New values need names, units and plain wording |
| Database | Existing tables should hold a new run. Confirm in B1 before promising no migration. |
| Replay data | New prepared runs. Old runs stay readable with their own version. |
| Policy Lab | New release file. The current one stays as evidence. |
| Screens | 542 against 384 appears in planned text and fixed values. T5 must read it from the release. |
| Tests and docs | Fixed counts and hashes per model version |

**Keep both:** store each model under its own version folder with a manifest. Every run records which it used. Never overwrite the current files.

**Why the model comes before the screens:** T3a (reasons) and T5 (Policy Lab) show model-specific values. Building them first risks doing them twice. T2c and T4 do not depend on the model.

**Boundaries stay:** the demo uses the points scorer, historical replay uses the verified model, and Razorpay Test Mode proves integration. They never mix.

## 15. Product differentiation

The track asks for "measured precision and recall on a held-out test set" ([Razorpay](https://razorpay.com/buildathon)). **Without T6 the project does not meet the stated brief.**

**Position:** other public projects also rank under a daily budget. Budgeted ranking alone is not unique.

| Recommendation | Benefit | Evidence | Difficulty | Risk | When |
|---|---|---|---|---|---|
| Keep **Last Review Slot** as the signature | Evaluators experience the trade-off | Core idea, demo built in T2a and T2b | Done, needs T2c | Low | V1 |
| "47% of what this budget can find" | Puts recall in the context of the capacity limit | Section 6 | Very low | Must stay beside 11.9% | V1 |
| Reasons such as "4th payment in an hour, 6 times the usual amount" | Matches how reviewers think | Families A and B | Medium | Only if the features pass | V1 |
| Publish unsuccessful experiments | Uncommon, and credible with risk teams | Experiment log | Low | None | V1 |
| Equal-budget comparison with rules | Shows that the ML earns its place | Policy Lab | Done | Low | V1 |
| Group related payments into one review | More fraud covered for the same work | Fraud labels are linked by the host's rule | High | Masked keys are not people | Later |
| Money-based ranking | Closer to business loss | Needs calibrated scores | High | Results are easily overstated | Later |
| Language-model summary | Convenience | None yet | Medium | Looks decorative | Later |

## 16. Recommended final architecture

```text
12 permitted fields + TransactionDT
  → feature engine v2: 16 existing inputs + up to 23 recent-behaviour inputs
  → small, versioned encoder (categories and frequencies from training only)
  → LightGBM, one model, fixed tree count
  → same daily-top-share-v1 policy at 1%
  → same exact reasons, in plain words
  → same human decision → reveal → missed-case review
```

`C` and `D` join only by explicit owner decision. If no candidate passes, today's model goes to T6 unchanged.

## 17. Computing requirements

| Item | Estimate | Basis |
|---|---|---|
| Where | The local development computer. No cloud or GPU needed. | 354,324 rows |
| LightGBM experiments | About 130 fits, 20–40 min in total | Past refit: 12 s |
| CatBoost | 9 fits, 20–60 min | Unmeasured |
| Feature building | 1–3 min per version | Current 16 inputs: 14 s |
| Memory | Under 4 GB, one job at a time | 60 columns need about 85 MB before Python overhead |
| Disk | Under 2 GB, on D: | C: had 13 GB free |

Only 1.4 GB of memory was free when measured. **Docker and other applications should be stopped before M3.** Earlier stability work took 78–101 minutes because it repeated many models; this plan does not.

## 18. Exact proposed M2 scope

M2 builds and tests features. **It trains nothing.**

1. Owner approves the contract amendment (P-011).
2. Create the hashed training-only file.
3. Add a second feature engine beside the first, with the 23 inputs listed in [FEATURE_CANDIDATES.md](FEATURE_CANDIDATES.md#the-proposed-v2-set).
4. Prove time safety with the tests in section 12, in batch and step-by-step form.
5. Report availability, missing rates, drift, time and memory, without labels.
6. Build the experiment runner and prove X0 can call the existing code. X0 itself trains, so it belongs to M3.
7. Stop for review.

**Not in M2:** training, `C` or `D` columns, validation labels, the API, databases or screens. The current engine must stay byte-identical.

## 19. Documentation and commits

Updated: `PROGRESS.md`, `V1_RELEASE_PLAN.md`, `ROADMAP.md`, `REMAINING_DELIVERY_ROADMAP.md`, `PROPOSALS.md`, `FEATURES.md`, `DEMO_API.md` and the earlier experiment note. Not touched: `blueprint.md`, `DECISIONS.md` and all code.

**Order, set by the owner on 23 December 2026:** M1 → M2 → M3 → M4 → B1 → T2c → T3a → T4 → T5 → T3b → T6 → T7. All 22 screen findings and the T2c work order are kept.

## 20. Risks, uncertainties and owner decisions

**Risks**

| Risk | Response |
|---|---|
| T1, T2a, T2b and M1 exist in one place only | Make a private backup |
| No improvement is found | Keep the current model. The time limit below protects the deadline. |
| Repeated testing selects a result by chance | Fixed rules, logged attempts, one validation check |
| Screens slip behind model work | Set a stop date for M2 to B1 |
| Final-period information arrives indirectly | See below |

**Final-period disclosure.** No final row, label, score or prediction was read. Two indirect points remain:

- `DATA_INVENTORY.md` publishes the total number of positives. With the training and validation counts, the final count can be worked out by subtraction. The total is also public elsewhere. The final count was not calculated in this audit.
- One search result showed a published fraud count and model scores for the last 20% of this dataset. They are not recorded here and did not decide any recommendation. Published test-period results should not be used to choose our model.

**Unresolved**

- When `C` and `D` are calculated, and what they count.
- How much late labels would reduce live performance.
- Whether history features help at all.
- Submission deadline and exact judging criteria. The official page did not show them.

**Decisions needed**

| # | Decision | Recommendation |
|---|---|---|
| 1 | Back up the 17 commits, plus M1, privately | Yes, first |
| 2 | Approve M2 and the contract amendment for families A–E (P-011) | Yes |
| 3 | Allow `C` and `D` as a research-only track in M3 (P-012) | Yes. Adoption stays a later decision. |
| 4 | Accept the acceptance rules in the experiment plan | Yes, before any run |
| 5 | Allow CatBoost to be installed in M3 | Yes, in a separate environment |
| 6 | Set a stop date for model work | Yes. The deadline was not known at this date. |
| 7 | P-010 | Wait for M4 |
| 8 | Fix TB-1 to TB-5 | Before public hosting |
