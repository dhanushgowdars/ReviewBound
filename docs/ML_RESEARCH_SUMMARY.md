# ML research summary

30 December 2026, revised 1 January 2027. This document summarises the machine learning research behind ReviewBound: dataset, features, experiments, model selection and evaluation. Every figure is taken from a linked report. No experiment was run or repeated to write it.

**Principal result.** On 40 held-out days, with 1,106 reviews for each method, the trained candidate N3 found 404 labelled frauds, the trained baseline A0 found 381 and an amount rule found 45. N3 did not meet the two acceptance criteria fixed before the evaluation and was not adopted. A0 remains the research baseline. Neither model is approved for live payments.

| Section | Contents |
|---|---|
| [1. Research question](#1-research-question) | Ranking under a fixed review capacity, with metric definitions |
| [2. Dataset](#2-dataset-and-preparation) | Source, class imbalance, chronological separation, excluded columns |
| [3. Features](#3-feature-engineering-and-leakage-prevention) | Point-in-time inputs and their verification |
| [4. Experiments](#4-experiments) | Baselines, 377 training runs, hypotheses and outcomes |
| [5. Development validation](#5-development-validation) | Results used for model choices |
| [6. Held-out evaluation](#6-held-out-evaluation) | Independent evaluation and the release decision |
| [7. Evaluation boundaries](#7-evaluation-boundaries) | What the results support |
| [8. Explanation method](#8-explanation-method) | How a ranking is explained |
| [9. Lessons learned](#9-lessons-learned) | Conclusions for further work |
| [10. Verification](#10-verification) | How to check the results |

## 1. Research question

**How many labelled frauds can a ranking method find within a fixed number of reviews?**

About 3.5% of payments carry the fraud label. A model that labels every payment legitimate would be about 96.5% accurate and find no fraud, so accuracy is not used. The [evaluation contract](EVALUATION_CONTRACT.md) gives every method the same capacity. For a day $d$ with $n_d$ payments and a review share $c$:

```math
k_d = \lfloor c \cdot n_d \rfloor
```

The primary share is $c = 0.01$. After the day closes, the $k_d$ highest scores are selected. Ties go to the earlier payment, then the lower identifier. With true positives $TP$, false positives $FP$, all labelled frauds $P$ and all payments $N$ over the evaluated days:

```math
\text{precision} = \frac{TP}{TP + FP} \qquad \text{recall} = \frac{TP}{P} \qquad \text{false positives per 1,000} = 1000 \cdot \frac{FP}{N}
```

**Uncertainty** is measured with a day-block bootstrap: whole days are drawn with replacement 2,000 times, and the 2.5th and 97.5th percentiles form the 95% interval. Methods are compared on the same draws.

## 2. Dataset and preparation

| Property | Value |
|---|---|
| **Source** | Labelled training files of the public [IEEE-CIS Fraud Detection](https://www.kaggle.com/competitions/ieee-fraud-detection/data) competition. The anonymised data may not be redistributed and is not included here ([data access](DATA_ACCESS.md)) |
| **Size** | 590,540 payments over about 182 days, with 394 transaction columns. 144,233 payments have an identity record |
| **Class imbalance** | 20,663 payments (3.499%) carry the fraud label |
| **Label definition** | Reported chargebacks and payments linked to them. The label is not a confirmed merchant loss |
| **Integrity** | SHA-256 hashes, row counts, schema, duplicate keys and join totals are recorded and checked before use ([inventory](DATA_INVENTORY.md)) |

**Chronological separation.** A random split would allow a model to learn from later payments. The data is therefore divided by time:

| Period | Payments | Evaluated days | Purpose |
|---|---:|---|---|
| Training | 354,324 | Three research windows inside it, days 41 to 100 | Model fitting and comparison of setups |
| Development | 118,108 | 102 to 140: 115,790 payments | Selection of A0, then one check of N3 |
| Held out | 118,108 | 142 to 181: 112,780 payments | One final evaluation |

Both boundaries fall inside a day. Only complete days are evaluated, which keeps each day's capacity correct. Payments on the boundary days still count as earlier history.

**Preprocessing.** Encodings and imputation values are learned from training payments only. A category that first appears later is treated as unknown. A missing value stays identifiable as missing and never joins a shared "unknown" history.

**Excluded columns.**

| Columns | Reason |
|---|---|
| `V`, `C`, `D`, `M` and distance columns | The dataset does not document when their values became available, so they could contain later information. An exploratory check suggested that some carry signal ([note](research/2026-12-23-feature-headroom/README.md)). That check is not a ReviewBound result |
| Device and identity columns | No recorded availability time. Used only to report results by group |
| Payment identifier and raw time | Used for ordering only. N3 includes the hour of the day |

## 3. Feature engineering and leakage prevention

**A0 uses 16 inputs:** the amount, the product, six masked card fields, two address fields, two email domains, and four history values. The history values are the count and the average amount of earlier payments for two card groups.

**N3 uses 38 inputs:** A0's inputs without the raw card number, plus 23 behavioural features ([feature reference](research/m2-feature-engineering/FEATURE_REFERENCE.md)).

| Family | Inputs | Example |
|---|---:|---|
| Velocity | 10 | Payments by this card group in the last hour, day and week |
| Amount | 5 | This amount compared with the group's usual amount |
| Change | 4 | First use of this email domain by the card group |
| Sharing | 3 | The same amount charged across many cards in a day |
| Time | 1 | Hour within the dataset's day |

**Point-in-time rule.** For a payment $i$ at second $t_i$, a history feature uses only earlier seconds:

```math
x_i = f(\{\, j : t_j < t_i \,\})
```

Payments in the same second never contribute to each other, and no feature uses a label.

| Verification | Result |
|---|---|
| Independent calculator that shares no code with the first | 165,600 values equal |
| Later payments added or changed, and labels changed | Earlier inputs unchanged |
| 17 planted implementation errors | All detected |
| N3's 38 inputs rebuilt in the product code | Equal for 472,006 payments |

Code: [`core/features.py`](../core/features.py), [`core/n3_features.py`](../core/n3_features.py), [`experiments/features.py`](../experiments/features.py). Tests: [`test_feature_timeline.py`](../tests/test_feature_timeline.py), [`test_experiment_features.py`](../tests/test_experiment_features.py). Report: [M2](research/m2-feature-engineering/M2_REPORT.md).

## 4. Experiments

```mermaid
flowchart LR
    B["Baselines<br/>rule, logistic, trees"] --> A0["A0<br/>LightGBM, 16 inputs"]
    A0 --> M2["M2<br/>23 features, rules fixed"]
    M2 --> M3A["M3a, 27 runs<br/>encoding, tree count"]
    M3A --> M3B["M3b, 51 runs<br/>source of the gain"]
    M3B --> M3B2["M3b-2, 87 runs<br/>feature families"]
    M3B2 --> M3C["M3c-1, 210 runs<br/>seed stability"]
    M3C --> M4["M4, 2 runs<br/>N3 selected, checked"]
    M4 --> S5["Held-out<br/>evaluation"]
```

### 4.1 Baseline development

Simple methods were evaluated first, so that additional complexity had to be justified: an amount rule, three logistic regressions, four shallow decision trees and then LightGBM. Sixteen LightGBM configurations were compared on the last 20% of the training period. The selected model, **A0**, has 626 trees, 31 leaves, a maximum depth of 8 and a learning rate of 0.07. It exceeded all seven simpler trained models at the 1% capacity with intervals above zero. Reports: [phase 1](PHASE_1_RESULTS.md), [phase 2](PHASE_2_RESULTS.md), [selection](PHASE_2_SELECTION.md).

### 4.2 The 377 training runs

Each phase began with a written protocol. All runs were fitted on training payments. M3a to M3c-1 were evaluated on days 41 to 100, with 1,848 reviews for each setup. Because these days were used repeatedly, the best setups are likely to look slightly better than they are. M4B was evaluated on the development days, with 1,143 reviews.

| Phase | Objective | Runs | Observed result | Decision |
|---|---|---:|---|---|
| [M3a](research/m3a-encoding-and-iterations/M3A_REPORT.md) | Effect of categorical encoding and tree count | 27 | Native categories found 1,115 labelled frauds against 1,002 for A0. Automatic selection of the tree count gave no reliable gain | Native categories become the base. 626 trees are kept |
| [M3b](research/m3b-diagnostics-and-behaviour/M3B_REPORT.md) | Source of the encoding gain, and its sensitivity to missing recent history | 51 | The gain came from cards with an earlier fraud. First frauds on a card fell from 31 to 12. Behavioural features helped when recent fitting days were removed | Report first frauds separately and study the feature families |
| [M3b-2](research/m3b2-family-attribution/M3B2_REPORT.md) | Contribution of each behavioural family | 87 | No single family gave an established gain | Carry six setups and one reference into the stability study |
| [M3c-1](research/m3c1-seed-stability/M3C1_REPORT.md) | Stability over five random seeds | 210 | Five setups exceeded A0 for every seed. One earlier high result was not repeated | Apply the selection order fixed in advance |
| [M4B](research/m4-model-selection/M4B_REPORT.md) | One check of N3 on development days | 2 | N3 found 599 against 542 for A0. Both fits produced identical files | Nominate N3 for the held-out evaluation |
| **Total** | | **377** | 368 saved models, and 9 runs that only determined a tree count ([evidence index](research/evidence/README.md)) | |

### 4.3 Hypotheses and outcomes

Hypotheses were recorded before training. Unsupported ones are retained because they determined later decisions.

| Hypothesis | Method | Outcome | Interpretation and consequence |
|---|---|---|---|
| Native categories find more fraud than one-hot columns | M3a, equal tree count | **Supported:** +113, interval +48 to +174 | The effect also includes unfilled missing values and unscaled numbers, which the design cannot separate |
| A tree count chosen by early stopping improves the ranking | M3a, three encodings | **Not supported:** −32, −25 and +7 | Selected counts ranged from 82 to 1,656. One short stopping period is an unreliable guide |
| Grouping rare values reduces noise | M3a | **Not supported at 1%:** −39 against A2 | It had the best average precision and may suit a larger capacity |
| Velocity is the most useful family | M3b-2 | **Not supported** | No single family explained the gain, so the families were kept together |
| Sharing features help to find first frauds | M3b-2 | **Not supported:** the effect was small | First frauds remain the main detection gap |
| Families help more when recent labels are missing | M3b-2 | **Supported** for the families as a group | Led to the emphasis on recent-history sensitivity |
| The time feature adds little | M3b-2 | **Supported** | |
| Without card codes, the model relies on region and email | M3b-2 | **Not supported** | The model moved to behavioural features instead |

### 4.4 CatBoost safety assessment

- **Objective:** determine whether CatBoost can respect the rule that only earlier seconds count.
- **Method:** 16 tests with planted errors, on synthetic payments only.
- **Result:** the `has_time` setting lets one payment's label influence another in the same second, and a default counter includes later payments. A safe configuration exists, but it drops 3% to 4% of the fitting payments.
- **Decision:** CatBoost was not trained on project data. Its predictive performance is unknown here ([report](research/m3c2-catboost/SAFETY_REPORT.md)).

### 4.5 Model selection

Six promotion rules were fixed before training. They cover the gain in precision, its interval, each window, each seed, recent-history sensitivity and average precision ([definitions](research/m2-feature-engineering/EXPERIMENT_MATRIX.md#promotion-rules)). The order between setups that pass all six was also fixed before the five-seed results: the result with the last 28 fitting days removed comes first.

| Setup | Mean labelled frauds, last 28 fitting days removed |
|---|---:|
| **N3** | **666.6** |
| N2 | 656.2 |
| L5 | 651.6 |

This order selected N3. The three setups are not statistically distinguishable, and N3's position depends on one of the five seeds: without it, N3 averages 658 and N2 660. With all fitting days, N3 was not the strongest setup. An earlier draft recommended L5 by a tie-break written after the results. That recommendation was withdrawn to preserve the agreed procedure ([M4A](research/m4-model-selection/M4A_REPORT.md)).

## 5. Development validation

Days 102 to 140: 115,790 payments, 4,551 labelled frauds and **1,143 reviews for each method**. These days contributed to the selection of A0, so they are not an independent evaluation and are not comparable with section 6.

![Labelled frauds found in 1,143 reviews on development days: amount rule 65, best logistic regression 372, best shallow tree 384, A0 542, N3 599](research/evidence/equal_workload.svg)

| Method | Labelled frauds found | False positives | Precision | Recall |
|---|---:|---:|---:|---:|
| Amount rule | 65 | 1,078 | 5.7% | 1.4% |
| Best logistic regression | 372 | 771 | 32.5% | 8.2% |
| Best shallow tree | 384 | 759 | 33.6% | 8.4% |
| A0, LightGBM | 542 | 601 | 47.4% | 11.9% |
| N3, LightGBM | 599 | 544 | 52.4% | 13.2% |

- At this capacity, a perfect ranking would reach 25.1% recall.
- N3 minus A0: recall +1.3 points (95% interval +0.2 to +2.3). Most of the gain is in the first half of the period.
- 95% of the frauds N3 finds are on a card group with an earlier fraud. It finds 28 of 271 first frauds.

Four capacities and all models: [model comparison](MODEL_COMPARISON.md).

## 6. Held-out evaluation

Days 142 to 181: 112,780 payments, 3,823 labelled frauds and **1,106 reviews for each method**. The evaluation ran once, on 26 December 2026.

**Evaluation controls.** The protocol, acceptance criteria, code and model hashes were approved first. Both models were scored first. The hashes of the private score files and the aggregate review counts were committed to Git before any label was opened ([committed record](results/final-test/final_frozen.json)). The labels were opened once, and the code refuses a second run.

| Method | Labelled frauds found | Precision (95%) | Recall (95%) | False positives per 1,000 (95%) |
|---|---:|---|---|---|
| N3, candidate | 404 | 36.53% (32.23 to 40.54) | 10.57% (9.39 to 11.74) | 6.22 (5.84 to 6.64) |
| A0, baseline | 381 | 34.45% (30.58 to 38.44) | 9.97% (8.92 to 11.01) | 6.43 (6.03 to 6.80) |
| Amount rule | 45 | 4.07% (2.82 to 5.31) | 1.18% (0.82 to 1.55) | 9.41 (9.28 to 9.53) |

| Acceptance criterion, fixed before the evaluation | N3 | Met |
|---|---|---|
| Precision interval, lower end at least 40% | 32.23% | **No** |
| False positives per 1,000, upper end at most 6 | 6.64 | **No** |

**Findings**

- **Learned ranking against the rule.** Both trained models clearly exceed the amount rule. For N3, the interval of the difference in recall is +8.2 to +10.6 points.
- **N3 against A0.** Every interval of the difference includes zero, so the evaluation does not establish an improvement over A0.
- **Relationship between the criteria.** At a fixed number of reviews, precision and false positives determine each other. The two results describe one shortfall.

**Release decision.** N3 was not adopted and stays inactive. A0 would not have met the criteria either. It remains the research baseline because the protocol keeps the existing baseline when a candidate is not accepted.

**Difference from development results.** The label was less frequent (3.39% against 3.93%), and the ranking was weaker further from the training period. This interpretation is consistent with the published totals. It was not tested experimentally, and the protocol permits no further use of these days.

Report: [held-out evaluation](results/final-test/S5_REPORT.md). Data: [frozen record](results/final-test/final_frozen.json), [result](results/final-test/final_result.json), [receipt](results/final-test/final_receipt.json). Code: [`experiments/final_test.py`](../experiments/final_test.py).

![The Research page: data separation, input construction and the experiments](screenshots/research-methodology.webp)

## 7. Evaluation boundaries

| Topic | Boundary |
|---|---|
| **Acceptance criteria** | Chosen after inspecting development results and before the held-out evaluation. They test whether that level is maintained. They are not a merchant's cost threshold |
| **Population** | One public dataset, one period and masked fields. Performance on Razorpay data, other merchants or other years was not measured |
| **Label timing** | The dataset does not record when fraud was reported, so real reporting delays cannot be measured. In a sensitivity test without the last 28 fitting days, every setup lost 30% to 47% of its finds |
| **Known and new cards** | Detection is concentrated on card groups with earlier fraud. First frauds are found rarely |
| **Score meaning** | Scores rank payments. They are not calibrated probabilities |
| **Financial effect** | A labelled fraud found is not a measured saving |
| **Refitting** | Both models were fitted once. The effect of regular refitting was not tested |

## 8. Explanation method

For historical cases prepared with explanations, LightGBM's native contribution output assigns a signed value to every encoded column. ReviewBound groups these into readable input groups $g$ and verifies that they reproduce the model's raw score $s$ within a tolerance of $10^{-8}$:

```math
s = b + \sum_{g} \phi_g
```

Here $b$ is the base value, and a positive $\phi_g$ raises the ranking. The values describe associations within the model, not causes of fraud. Code: [`core/explanations.py`](../core/explanations.py).

## 9. Lessons learned

- **Fix the selection rules first.** Written hypotheses, promotion rules and a selection order prevented a later preference from deciding the candidate.
- **Use several seeds.** One strong result from a single run was not repeated over five seeds.
- **Separate repeated from first fraud.** The overall gain from native categories concealed weaker detection of first frauds.
- **Recent history matters.** Removing 28 fitting days had a larger effect than the choice between the leading setups.
- **Development results need independent confirmation.** The held-out evaluation gave lower results than the days used for selection.

**Further work** would require new data with recorded label times, evaluation with regular refitting, and validation on a merchant's own payments.

## 10. Verification

| Available material | Possible verification |
|---|---|
| This repository | Read all aggregate results, run the public tests, redraw the charts |
| The dataset as well | Rebuild the inputs and the historical replay ([guide](REPRODUCIBILITY.md)) |

Research narrative: [AI research journey](AI_RESEARCH_JOURNEY.md). Files, hashes and commits for each phase: [evidence index](research/evidence/README.md).
