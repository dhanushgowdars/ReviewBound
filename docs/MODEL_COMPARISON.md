# Model comparison

25 December 2026, with the held-out results added on 26 December 2026 and wording revised on 1 January 2027. This document compares every evaluated model at equal review capacity. All figures come from saved results. Model names are defined in [section 5](#5-model-names).

The results cover three separate sets of days: development validation, research windows and the held-out evaluation. **Figures from different sets are not comparable.** The release decision rests on the held-out evaluation in section 3, where N3 did not meet the acceptance criteria. Neither model is approved for live payments.

## 1. Development validation

Days 102 to 140. 115,790 payments, 4,551 with a fraud label. **Every model receives the same 1,143 reviews,** 1% of each day.

![Frauds found in 1,143 reviews: amount rule 65, best logistic regression 372, best shallow tree 384, A0 542, N3 599](research/evidence/equal_workload.svg)

| Model | Frauds found | False positives | Precision | Recall |
|---|---:|---:|---:|---:|
| Amount rule | 65 | 1,078 | 5.7% | 1.4% |
| Logistic regression, C = 0.1 | 370 | 773 | 32.4% | 8.1% |
| Logistic regression, C = 1 | 372 | 771 | 32.5% | 8.2% |
| Logistic regression, C = 10 | 359 | 784 | 31.4% | 7.9% |
| Tree, depth 3, leaf 100 | 381 | 762 | 33.3% | 8.4% |
| Tree, depth 3, leaf 500 | 384 | 759 | 33.6% | 8.4% |
| Tree, depth 4, leaf 100 | 372 | 771 | 32.5% | 8.2% |
| Tree, depth 4, leaf 500 | 322 | 821 | 28.2% | 7.1% |
| **A0, historical baseline** | **542** | **601** | **47.4%** | **11.9%** |
| **N3, evaluated, not adopted** | **599** | **544** | **52.4%** | **13.2%** |

At this capacity, a perfect ranking would reach 25.1% recall, because 1,143 reviews cannot cover 4,551 labelled frauds.

### N3 against A0

| | A0 | N3 | Difference, 95% interval |
|---|---:|---:|---:|
| Precision | 47.4% | 52.4% | +5.0 points [+0.6, +9.5] |
| Recall | 11.9% | 13.2% | +1.3 points [+0.2, +2.3] |
| False positives per 1,000 payments | 5.19 | 4.70 | −0.49 [−0.93, −0.06] |
| Average precision | 0.246 | 0.286 | +0.040, no interval |

| Budget | Reviews | A0 found | N3 found |
|---|---:|---:|---:|
| 0.5% | 562 | 290 | 345 |
| **1%** | 1,143 | 542 | 599 |
| 2% | 2,299 | 869 | 966 |
| 5% | 5,773 | 1,558 | 1,632 |

![N3 minus A0 by group: earlier fraud +42, first observed positive +15, card proxy not seen in training +6, region missing −56, product C −59](research/evidence/n3_groups.svg)

**Interpretation**

- These days contributed to the selection of A0, so this is **not an independent evaluation.**
- The interval of the gain extends from about 7 to about 105 labelled frauds.
- Most of the gain, +47 of +57, is in the first half of the period. With 7-day blocks, the interval touches zero.
- 95% of the frauds N3 finds are on a card proxy with an earlier fraud. It finds 28 of 271 first observed positives.

Source: [M4B report](research/m4-model-selection/M4B_REPORT.md), [Phase 1](PHASE_1_RESULTS.md), [Phase 2](PHASE_2_RESULTS.md).

## 2. Research windows

Days 41 to 100, inside the training period. 187,435 payments, 7,371 frauds, 1,848 reviews. The same days were used repeatedly, so the best setups are likely to look slightly better than they are.

![Mean frauds found over five seeds, with all fitting days and with the last 28 removed](research/evidence/research_windows.svg)

| Setup | Inputs | One run, all rows | Five-seed mean | Last 28 days removed: one run | Five-seed mean | First observed positives, of 588 |
|---|---:|---:|---:|---:|---:|---:|
| **A0** | 16 | 1,002 | 992.6 | 535 | 530.8 | 32.6 |
| **A2** | 16 | 1,115 | 1,110.8 | 606 | 605.6 | 15.0 |
| **B4** | 19 | 1,128 | 1,113.6 | 622 | 622.2 | 19.8 |
| **L5** | 38 | 1,124 | 1,110.6 | 648 | 651.6 | 21.2 |
| **N2** | 39 | 1,100 | 1,120.0 | 681 | 656.2 | 20.0 |
| **N3** | 38 | 1,075 | 1,067.2 | 647 | **666.6** | **40.0** |
| P1, reference only | 37 | 1,025 | 1,020.8 | 710 | 713.2 | 55.4 |

- **Selection rule, agreed before the five-seed run:** among setups that pass all six promotion rules, the result without the last 28 fitting days comes first.
- **With all fitting days,** N3 found about 43 to 53 fewer labelled frauds than the other four candidates.
- **N3, N2 and L5 are not statistically distinguishable on the selection measure.** Every interval includes zero.
- **Removing 28 fitting days is a sensitivity test.** The dataset does not say when a fraud was reported, so this does not measure real delays.
- First observed positives: five-seed means with all fitting days.

Complete results for all setups, including those not selected: [M3a](research/m3a-encoding-and-iterations/M3A_REPORT.md), [M3b](research/m3b-diagnostics-and-behaviour/M3B_REPORT.md), [M3b-2](research/m3b2-family-attribution/M3B2_REPORT.md), [M3c-1](research/m3c1-seed-stability/M3C1_REPORT.md).

## 3. Held-out evaluation

Days 142 to 181. **Run once, on 26 December 2026, and closed.** 112,780 payments, 3,823 fraud labels, 1,106 reviews for each method. Intervals, identity groups and hashes: [S5 report](results/final-test/S5_REPORT.md).

| Method | Frauds found | Precision | Recall | False positives per 1,000 |
|---|---:|---:|---:|---:|
| N3, candidate | 404 | 36.53% | 10.57% | 6.22 |
| A0, historical baseline | 381 | 34.45% | 9.97% | 6.43 |
| Amount rule | 45 | 4.07% | 1.18% | 9.41 |

- **Comparison with the rule:** both trained models find eight to nine times as many labelled frauds as the amount rule.
- **Acceptance decision:** N3 met neither criterion (precision interval at least 40% at its lower end; false positives per 1,000 at most 6 at its upper end). N3 stays inactive. A0 remains the existing baseline. It would not have met the criteria either.
- **N3 against A0:** every interval of the difference includes zero, so an improvement over A0 is not established.

## 4. Interpretation boundaries

| Topic | Boundary |
|---|---|
| **Financial effect** | Finding a labelled fraud does not establish that a review would have prevented a loss |
| **Data source** | The labels come from a public, anonymised dataset, not from Razorpay |
| **Scores** | Scores rank payments. They are not probabilities |
| **Card groups** | `card1` is a masked number. One value can cover many cards |

## 5. Model names

| Name | Meaning |
|---|---|
| **A0** | LightGBM with 16 inputs and one-hot categories. The historical baseline |
| **A2** | A0 with LightGBM's own category handling |
| **B4** | A2 plus three "sharing" inputs, such as how many regions one card group used |
| **N2** | A2 plus all 23 recent-behaviour inputs |
| **L5** | N2 without the time input |
| **N3** | N2 without the raw `card1` number |
| **P1** | N3 also without `card2`. Fails three promotion rules |
| **First observed positive** | The first fraud on a `card1` value in this dataset. Earlier fraud may exist outside it |
