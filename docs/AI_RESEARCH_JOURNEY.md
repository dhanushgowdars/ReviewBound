# AI research journey

25 December 2026, with the held-out results added on 26 December 2026 and wording revised on 1 January 2027. This document follows the research from the first baseline to the selection of N3. Reading time is about five minutes.

**Summary.** The review capacity is 1% of payments. Within it, the best simple model found 384 labelled frauds on development days and the LightGBM baseline, A0, found 542. After 377 controlled training runs, the candidate **N3 found 599, with 57 fewer false positives.** These are development results. In the held-out evaluation of 26 December 2026, N3 did not meet the two predefined acceptance criteria, so it stays inactive and A0 remains the baseline ([report](results/final-test/S5_REPORT.md)).

| Read next | For |
|---|---|
| [ML_RESEARCH_SUMMARY.md](ML_RESEARCH_SUMMARY.md) | Data, inputs, experiments and the held-out result in one place |
| [MODEL_COMPARISON.md](MODEL_COMPARISON.md) | All models at equal capacity |
| [REPRODUCIBILITY.md](REPRODUCIBILITY.md) | Verification and rebuilding |
| [Evidence index](research/evidence/README.md) | Files, hashes and commits for each phase |

## 1. Research question

A merchant has far more payments than reviewers. The research therefore measures **how many labelled frauds a method finds within the available reviews**, not overall accuracy.

One rule applies throughout: 1% of each day's payments are selected after the day closes, and every model receives the same number of reviews.

**Data:** the public IEEE-CIS set, 590,540 payments in time order. 60% for training, 20% for development validation, 20% held out for one final evaluation, which ran on 26 December 2026 and is closed.

## 2. Baseline development

Simple models were evaluated first, so that additional complexity had to be justified by results.

| Same 1,143 reviews, development validation | Frauds found |
|---|---:|
| Amount rule | 65 |
| Best logistic regression | 372 |
| Best shallow tree | 384 |
| **LightGBM, A0** | **542** |

A0 was selected because it exceeded all seven simpler trained models with intervals above zero, and met the development limits on precision and false positives.

**Observed limitations.** A0 depends strongly on masked card numbers, and its results vary between periods. At 5% capacity, its advantage over logistic regression is not conclusive.

## 3. Point-in-time inputs

A history input that includes a single later payment invalidates the evaluation. The following controls prevent this.

- Every history input uses only payments from **earlier seconds.** Payments in the same second never see each other.
- No input uses a fraud label.
- Changing later payments or labels does not change an earlier input. Automated tests verify this.
- The training file holds training rows only. The reader stops before the first later byte.

## 4. Behavioural feature engineering

**Hypothesis.** A0's four history inputs cover the entire past and cannot represent a recent change. M2 therefore added 23 inputs about **recent** behaviour, using columns that were already permitted:

| Family | Example |
|---|---|
| **Velocity** | Payments on this card group in the last hour, day and week |
| **Amount** | This amount compared with the usual one |
| **Change** | First time this card group uses this email domain |
| **Sharing** | Same amount charged across many cards in a day |
| **Time** | Hour within the dataset's day |

A second calculator, sharing no code, gave the same answer for 165,600 values. Seventeen planted bugs were all caught.

## 5. Controlled experiments

| Experiment | Observed result on the research windows, 1,848 reviews |
|---|---|
| **Treat cards as categories (A2)** | 1,115 frauds against 1,002 |
| **Choose the tree count automatically** | No reliable gain |
| **Add behaviour inputs (N2)** | No gain with all fitting days. 681 against 606 with the last 28 days removed |
| **Add one family at a time** | No single family gave an established gain |
| **Repeat with five random seeds** | Five setups exceeded A0 for every seed. One earlier high result, 255 in one window, was not repeated |

**Error analysis.** A2's entire gain came from cards that already had a known fraud. On first frauds it found fewer than A0, 12 against 31. Later phases therefore report first frauds separately.

## 6. Sensitivity to recent history

Fraud labels often arrive with a delay. This dataset does not record the delay, so its effect cannot be measured directly.

As a sensitivity test, the last 28 days of fitting history were removed. **Every model lost 30% to 47% of its finds.** This effect was larger than the difference between the leading models.

![Mean frauds found over five seeds, with all fitting days and with the last 28 removed](research/evidence/research_windows.svg)

## 7. First frauds on a card group

"First observed positive" means the first fraud on a masked card number in this dataset.

- N3 finds the most among the eligible setups: 40 of 588 on average, against 33 for A0 and 15 for A2.
- **This corresponds to 7%.** All evaluated models mainly find repeated fraud.
- N3 omits the raw card number. It still uses card history and therefore retains information about card identity.

## 8. CatBoost safety assessment

CatBoost was considered as an alternative. A safety assessment on synthetic data identified two conflicts with the point-in-time rule before any training:

- Its time setting lets one payment's label influence another payment in the same second.
- One of its default inputs counts later payments.

A safe setup exists, but it drops 3% to 4% of the fitting payments and changes the comparison. The work was deferred. **CatBoost was not trained on project data, so its predictive performance is unknown.**

## 9. Model selection

Five setups passed all six promotion rules. The order between them was agreed **before** the five-seed results: the result without the last 28 fitting days comes first.

This order selected **N3, with 666.6.** N2 had 656.2 and L5 had 651.6. The three are not statistically distinguishable, so the selection follows the agreed rule and does not establish N3 as the strongest model.

An earlier draft recommended L5 by a tie-break written after the results. It was withdrawn to preserve the agreed procedure.

## 10. Artefact reconstruction

The original model files were lost in a cleanup incident and rebuilt. A0's model was byte-identical to the original. One preprocessing file had a different hash.

M4A identified the cause: a later version of the code had added one list to the file. Removing that list gives **exactly the original fingerprint.** The original file itself was not recovered.

## 11. Development check of N3 against A0

1. Limits, code and hashes were fixed, reviewed and committed.
2. N3 was trained twice. Both files were identical.
3. The private score files were fixed by SHA-256, and the hashes were committed to Git **before** any label was opened.
4. Labels were opened once.

![Frauds found in 1,143 reviews: amount rule 65, best logistic regression 372, best shallow tree 384, A0 542, N3 599](research/evidence/equal_workload.svg)

| | A0 | N3 | Difference, 95% interval |
|---|---:|---:|---|
| Precision | 47.4% | 52.4% | +5.0 points [+0.6, +9.5] |
| Recall | 11.9% | 13.2% | +1.3 points [+0.2, +2.3] |
| False positives | 601 | 544 | −57 |

**N3 met every rule of this development check.** The interval of the gain extends from about 7 to about 105 labelled frauds. The second half of the period contributes 10, and N3 finds 59 fewer labelled frauds in one product group.

## 12. Held-out outcome and boundaries

- **Held-out evaluation** (26 December 2026). N3 found 404 labelled frauds in 1,106 reviews (36.5% precision), A0 found 381 (34.4%) and the amount rule found 45. N3 met neither acceptance criterion, and an improvement over A0 is not established ([report](results/final-test/S5_REPORT.md)).
- **Release decision.** N3 is not part of the product and stays inactive.
- **Development figures.** The days in section 11 contributed to model choices and are not independent evidence.
- **Results with and without identity data** were published with the final test ([report, section 5](results/final-test/S5_REPORT.md#5-identity-groups-d-020-never-decide)).
- **Real reporting delays, real merchants and real savings** are not measured by any of this.

## 13. Research practice

- Rules were fixed before results, and results were reported when they contradicted the plan.
- Unsupported hypotheses remain documented: automatic tree counts, individual feature families, three of five predictions, and one withdrawn recommendation.
- All 377 training runs can be verified file by file with one command, where the private files are available.
