# ML research summary

30 December 2026. For judges, engineers and recruiters. Every number is copied from a committed report, linked beside it. Nothing was trained or run again to write this page.

**In short:** with the same 1,106 reviews on 40 held-out days, the trained candidate N3 found 404 labelled frauds, the trained baseline A0 found 381, and a simple amount rule found 45. **N3 still failed both limits set before the test, so it was not adopted.** A0 stays as a research baseline. Neither model is approved for live payments.

| Section | |
|---|---|
| [1. The question](#1-the-question) | Why capacity, not accuracy |
| [2. Data](#2-data-and-how-it-was-prepared) | Source, time order, what was left out |
| [3. Inputs](#3-inputs-that-never-look-ahead) | Feature engineering and its checks |
| [4. Experiments](#4-experiments) | Baselines, 377 fits, what did not work |
| [5. Development results](#5-development-results) | The days that helped choose the models |
| [6. Held-out result](#6-held-out-result) | The only independent test |
| [7. Limits](#7-limits) | What this does not show |

## 1. The question

A team can review a fixed number of payments. So a model is judged by **how many frauds it finds in that number of reviews**, not by accuracy. About 3.5% of payments carry the fraud label, so a model that calls everything honest would be 96.5% accurate and find nothing.

**The rule for every method:** after a day closes, take the top `floor(1% × that day's payments)`. Ties go to the earlier payment. Every method uses the same allocation code. [Evaluation contract](EVALUATION_CONTRACT.md).

## 2. Data, and how it was prepared

| | |
|---|---|
| **Source** | The labelled training files of the public [IEEE-CIS Fraud Detection](https://www.kaggle.com/competitions/ieee-fraud-detection/data) competition. The data is anonymised and may not be shared, so it is not in this repository ([access](DATA_ACCESS.md)) |
| **Size** | 590,540 payments over about 182 days. 20,663 carry the fraud label (3.499%). 144,233 have an identity record |
| **Label** | The dataset's own fraud label. It covers reported chargebacks and payments linked to them. It is not a confirmed merchant loss |
| **Checks** | SHA-256 of both files, row counts, schema, duplicate keys and join totals are recorded and checked again before each run ([inventory](DATA_INVENTORY.md)) |

**Split by time, never at random.** A random split would let a model learn from the future.

| Period | Payments | Scored days | Used for |
|---|---:|---|---|
| Training | 354,324 | None | Fitting. Three windows inside it (days 41 to 100) compared the setups |
| Development | 118,108 | 102 to 140: 115,790 payments | Choosing A0, then checking N3 once |
| Held out | 118,108 | 142 to 181: 112,780 payments | One final test |

The two cuts fall inside a day. Only complete days are scored, so each day's capacity is right. The cut-off payments still count as earlier history.

**Left out on purpose:**

| Columns | Why |
|---|---|
| `V`, `C`, `D`, `M` and distance columns | The dataset does not say when their values became known. A rough, exploratory test suggested that some of them carry signal. It is not a ReviewBound result. **They stay out, because an input whose timing is unknown may look ahead** ([note](research/2026-12-23-feature-headroom/README.md)) |
| Device and identity columns | No recorded time. Used only to split results into two groups |
| Payment ID, raw time | Order only. A time input was tried in N3 as the hour of the day |

## 3. Inputs that never look ahead

**A0 uses 16 inputs:** the amount; the product, six masked card fields, two address fields and two email domains; and four history values, which are the count and the average amount of earlier payments on two card groups.

**N3 uses 38 inputs:** A0's without the raw card number, plus 23 about recent behaviour ([reference](research/m2-feature-engineering/FEATURE_REFERENCE.md)):

| Family | Inputs | Example |
|---|---:|---|
| Velocity | 10 | Payments on this card group in the last hour, day and week |
| Amount | 5 | This amount against the group's usual one |
| Change | 4 | First time this card group uses this email domain |
| Sharing | 3 | The same amount charged across many cards in a day |
| Time | 1 | Hour within the dataset's day |

**Rules:**

- A history value counts only payments from **earlier seconds**. Payments in the same second never see each other.
- No input uses a label.
- A missing value stays missing. It never joins a shared "unknown" history.
- Encodings are learned from training payments only. A value first seen later is treated as unknown.

**How this was checked:**

| Check | Result |
|---|---|
| A second calculator that shares no code with the first | 165,600 values equal |
| Later payments added or changed, labels changed | Earlier inputs did not move |
| 17 bugs planted on purpose | All caught |
| N3's 38 inputs rebuilt in the product code | Equal for 472,006 payments |

Code: [`core/features.py`](../core/features.py), [`core/n3_features.py`](../core/n3_features.py), [`experiments/features.py`](../experiments/features.py). Tests: [`test_feature_timeline.py`](../tests/test_feature_timeline.py), [`test_experiment_features.py`](../tests/test_experiment_features.py). Report: [M2](research/m2-feature-engineering/M2_REPORT.md).

## 4. Experiments

### Simple models first

An amount rule, three logistic regressions, four shallow trees, then LightGBM. The 16 LightGBM settings were compared on the last 20% of the training period. The chosen one, **A0,** has 626 trees, 31 leaves, depth 8 and a learning rate of 0.07. Reports: [phase 1](PHASE_1_RESULTS.md), [phase 2](PHASE_2_RESULTS.md).

### Then 377 controlled training runs

Every run was fitted on training payments only. M3a to M3c-1 were scored on days 41 to 100, with 1,848 reviews for each setup. Those days were used many times, so the best setups look a little better than they are. M4B was scored on the development days, with 1,143 reviews.

| Phase | Question | Runs | Answer |
|---|---|---:|---|
| [M3a](research/m3a-encoding-and-iterations/M3A_REPORT.md) | Do encoding or tree count matter? | 27 | Treating card fields as categories found 1,115 frauds against 1,002. Choosing the tree count automatically did not help |
| [M3b](research/m3b-diagnostics-and-behaviour/M3B_REPORT.md) | Is that gain real? | 51 | It came from cards with a known fraud. On a card's first fraud, the new encoding was worse: 12 against 31 |
| [M3b-2](research/m3b2-family-attribution/M3B2_REPORT.md) | Which behaviour family helps? | 87 | No single family is a proven gain. Three of five written predictions were wrong |
| [M3c-1](research/m3c1-seed-stability/M3C1_REPORT.md) | Do the gains hold with other random seeds? | 210 | Five setups beat A0 for every seed. One earlier high point did not repeat |
| [M4B](research/m4-model-selection/M4B_REPORT.md) | Does the one candidate beat A0 on development days? | 2 | Yes, narrowly. Both runs gave the same file |
| **Total** | | **377** | 368 saved models, and 9 runs that only chose a tree count ([inventory](research/evidence/README.md)) |

**CatBoost was never trained on this data.** A safety test on invented payments showed that its time setting lets one payment's label affect another in the same second, and that a default input counts later payments. Nothing is claimed about how good it would be ([report](research/m3c2-catboost/SAFETY_REPORT.md)).

### How N3 was chosen

The order between setups was agreed **before** the five-seed results: among those that pass six promotion rules, the result without the last 28 training days comes first. That put N3 ahead, with a mean of 666.6 frauds against 656.2 and 651.6. The three cannot be separated statistically, and N3's first place rests on one of the five seeds: without it, N3 averages 658 and N2 660. It is a rule being followed, not proof that N3 is best. With all training days, N3 was not the best setup. An earlier draft picked another setup with a tie-break written after the results. It was withdrawn for that reason ([M4A](research/m4-model-selection/M4A_REPORT.md)).

## 5. Development results

Days 102 to 140. 115,790 payments, 4,551 labelled frauds, **1,143 reviews for each method.** These days helped choose A0, so they are not an independent test. **Do not compare them with section 6.**

![Frauds found in 1,143 reviews on development days: amount rule 65, best logistic regression 372, best shallow tree 384, A0 542, N3 599](research/evidence/equal_workload.svg)

| Method | Frauds found | False positives | Precision | Recall |
|---|---:|---:|---:|---:|
| Amount rule | 65 | 1,078 | 5.7% | 1.4% |
| Best logistic regression | 372 | 771 | 32.5% | 8.2% |
| Best shallow tree | 384 | 759 | 33.6% | 8.4% |
| A0, LightGBM | 542 | 601 | 47.4% | 11.9% |
| N3, LightGBM | 599 | 544 | 52.4% | 13.2% |

1,143 reviews cannot reach 4,551 frauds. A perfect ranking would reach 25.1% recall.

- N3 minus A0: recall +1.3 points (95% interval +0.2 to +2.3). Most of the gain is in the first half of the period.
- 95% of the frauds N3 finds are on a card group with an earlier fraud. It finds 28 of 271 first ones.

More, with four capacities and all models: [model comparison](MODEL_COMPARISON.md).

## 6. Held-out result

Days 142 to 181. 112,780 payments, 3,823 labelled frauds, **1,106 reviews for each method.** Run once, on 26 December 2026.

**How it was protected.** The protocol, limits, code and model hashes were fixed and approved first. All scores were frozen in Git before any label was opened. The labels were opened once. The code now refuses a second run.

| Method | Frauds found | Precision (95%) | Recall (95%) | False positives per 1,000 (95%) |
|---|---:|---|---|---|
| N3, candidate | 404 | 36.53% (32.23 to 40.54) | 10.57% (9.39 to 11.74) | 6.22 (5.84 to 6.64) |
| A0, baseline | 381 | 34.45% (30.58 to 38.44) | 9.97% (8.92 to 11.01) | 6.43 (6.03 to 6.80) |
| Amount rule | 45 | 4.07% (2.82 to 5.31) | 1.18% (0.82 to 1.55) | 9.41 (9.28 to 9.53) |

| Limit, set before the test | N3 | Met |
|---|---|---|
| Precision interval, lower end at least 40% | 32.23% | **No** |
| False positives per 1,000, upper end at most 6 | 6.64 | **No** |

- **N3 failed. It stays inactive.** A0 would not have met the limits either. It stays because the rule keeps the existing baseline when a candidate fails, not because it passed.
- **The test does not show N3 better than A0.** Every interval of the difference includes zero.
- **Both trained models clearly beat the simple rule.** For N3, the whole interval of the difference is above zero: +8.2 to +10.6 points of recall.
- **The two failures are one shortfall seen twice.** At a fixed number of reviews, false positives and precision move together.

**Why it was lower than on development days, as far as we can tell:** fewer frauds to find (3.39% against 3.93%), and a weaker ranking further from the training period. This fits the published totals. No experiment tested it, and none is allowed on these days.

Report: [S5](results/final-test/S5_REPORT.md). Files: [frozen](results/final-test/final_frozen.json), [result](results/final-test/final_result.json), [receipt](results/final-test/final_receipt.json). Intervals: 2,000 draws of whole days. Code: [`experiments/final_test.py`](../experiments/final_test.py).

The website shows the same method and results from the committed files:

![The Research page: how the data was split, how inputs were made, and what was tried](screenshots/research-methodology.webp)

## 7. Limits

- **The limits were chosen after seeing development results.** They asked whether that level would repeat. They are not a cost threshold of a real merchant.
- **One dataset, one period, masked fields.** Nothing here measures Razorpay data, another merchant or another year.
- **The dataset does not record when a fraud was reported.** Real reporting delays cannot be measured. As a stress test, the last 28 training days were removed, and every setup lost 30% to 47% of its finds.
- **Mostly repeated fraud.** New fraud on unseen cards is found rarely.
- **Scores are not probabilities,** and a found label is not money saved.
- **Both models were fitted once.** A model like this would probably need regular refitting. That was not tested.

## 8. Check it yourself

| You have | You can |
|---|---|
| This repository | Read every aggregate result, run the public tests, redraw the charts |
| The dataset too | Rebuild the inputs and the replay ([steps](REPRODUCIBILITY.md)) |

The story in five minutes: [AI research journey](AI_RESEARCH_JOURNEY.md). Each phase with files and commits: [evidence index](research/evidence/README.md).
