# How the model was built and tested

25 December 2026. For judges, engineers and recruiters. About five minutes to read.

**In short:** a fraud team can check only 1% of its payments. The best simple model finds 384 frauds in that budget. The LightGBM baseline, A0, finds 542. After 377 controlled training runs, ending in one locked check, a new model, **N3, finds 599 with 57 fewer false alarms.** **The final test has since been run once, on 26 December 2026: on the held-out days N3 failed both acceptance limits, so A0 stays as the baseline and N3 stays inactive** ([report](results/final-test/S5_REPORT.md)). The figures in this document are development results.

| Read next | For |
|---|---|
| [ML_RESEARCH_SUMMARY.md](ML_RESEARCH_SUMMARY.md) | Data, inputs, experiments and the held-out result in one place |
| [MODEL_COMPARISON.md](MODEL_COMPARISON.md) | All numbers side by side |
| [REPRODUCIBILITY.md](REPRODUCIBILITY.md) | How to check or repeat the work |
| [Evidence index](research/evidence/README.md) | Every phase, commit, file and gap |

## 1. The problem

A merchant has far more payments than people to check them. So the useful question is not "how accurate is the model?" but **"how many frauds does the team find in the reviews it can afford?"**

Everything here uses one fixed rule: 1% of each day's payments, chosen after the day closes. Every model gets exactly the same number of reviews.

**Data:** the public IEEE-CIS set, 590,540 payments in time order. 60% for training, 20% for development validation, 20% kept apart for the final test, which was run once on 26 December 2026 and is now closed.

## 2. The baseline

Simple models came first, so that a complex one had to earn its place.

| Same 1,143 reviews, development validation | Frauds found |
|---|---:|
| Amount rule | 65 |
| Best logistic regression | 372 |
| Best shallow tree | 384 |
| **LightGBM, A0** | **542** |

A0 was kept because it beat all seven simpler models with intervals above zero, and passed limits on precision and false positives.

**Weak points were written down too.** A0 leans heavily on masked card numbers, changes a lot between periods, and is not clearly better than logistic regression at a 5% budget.

## 3. Inputs that never look ahead

A history input is easy to get wrong: one later payment in the count and the result is fiction.

- Every history input uses only payments from **earlier seconds.** Payments in the same second never see each other.
- No input uses a fraud label.
- Changing later payments or labels does not change an earlier input. Tests prove it.
- The training file holds training rows only. The reader stops before the first later byte.

## 4. Describing recent behaviour

A0's four history inputs count everything since the start and never forget. M2 added 23 inputs about **recent** behaviour, from columns already allowed:

| Family | Example |
|---|---|
| **Velocity** | Payments on this card group in the last hour, day and week |
| **Amount** | This amount against the usual one |
| **Change** | First time this card group uses this email domain |
| **Sharing** | Same amount charged across many cards in a day |
| **Time** | Hour within the dataset's day |

A second calculator, sharing no code, gave the same answer for 165,600 values. Seventeen planted bugs were all caught.

## 5. Finding out what really helps

| Step | Result on the research windows, 1,848 reviews |
|---|---|
| **Treat cards as categories (A2)** | 1,115 frauds against 1,002 |
| **Choose the tree count automatically** | Did not help |
| **Add behaviour inputs (N2)** | No gain with all fitting days. 681 against 606 with the last 28 days removed |
| **Add one family at a time** | No single family is a proven gain |
| **Five random seeds** | Five setups beat A0 for every seed. One earlier high point, 255 in one window, did not repeat |

**The uncomfortable finding:** A2's whole gain came from cards that already had a known fraud. It was *worse* than A0 at finding a card's first one, 12 against 31.

## 6. What happens without recent training days?

Fraud labels often arrive late in real life. This dataset does not record when, so real delays cannot be measured here.

As a stress test, the last 28 days of fitting history were removed. **Every model lost 30% to 47% of its finds.** That matters more than the choice between models.

![Mean frauds found over five seeds, with all fitting days and with the last 28 removed](research/evidence/research_windows.svg)

## 7. New fraud and new cards

"First observed positive" means the first fraud on a masked card number in this dataset.

- N3 finds the most among the eligible setups: 40 of 588 on average, against 33 for A0 and 15 for A2.
- **That is still only 7%.** All these models mainly find repeated fraud.
- N3 does it by leaving out the raw card number. It still uses card history, so it is not free of card identity.

## 8. Why CatBoost was not trained

CatBoost was the planned rival. A safety check on invented data found two problems first:

- Its time setting lets one payment's label influence another payment in the same second.
- One of its default inputs counts later payments.

A safe setup exists, but it drops 3% to 4% of the fitting payments and changes the comparison. The work was put aside. **CatBoost never saw project data, so nothing is claimed about how good it would be.**

## 9. Choosing one model, by a rule set in advance

Five setups passed all six promotion rules. The order between them had been agreed **before** the five-seed results: the result without the last 28 days comes first.

That put **N3 first, with 666.6.** N2 had 656.2 and L5 had 651.6. The three cannot be separated statistically, so this is a rule being followed, not proof that N3 is best.

A first draft recommended L5 with a tie-break written after the results. **It was withdrawn for that reason.**

## 10. An old file, proved

A cleanup accident had destroyed the original model files. They were rebuilt, and A0's model came back identical to the byte. One helper file did not.

M4A found why: a later version of the code had added one list to it. Removing that list gives a file with **exactly the original fingerprint.** The original file itself was not recovered.

## 11. One locked check: N3 against A0

1. Limits, code and hashes were fixed, reviewed and committed.
2. N3 was trained twice. Both files were identical.
3. All scores were frozen in Git **before** any label was opened.
4. Labels were opened once.

![Frauds found in 1,143 reviews: amount rule 65, best logistic regression 372, best shallow tree 384, A0 542, N3 599](research/evidence/equal_workload.svg)

| | A0 | N3 | Difference, 95% interval |
|---|---:|---:|---|
| Precision | 47.4% | 52.4% | +5.0 points [+0.6, +9.5] |
| Recall | 11.9% | 13.2% | +1.3 points [+0.2, +2.3] |
| False positives | 601 | 544 | −57 |

**N3 passed every rule.** The margin is narrow: the true gain could be about 7 frauds or about 105. The second half of the period adds only 10, and N3 finds 59 fewer frauds in one product group.

## 12. What is still open

- **The final test is done and closed** (26 December 2026). On the held-out days N3 found 404 frauds in 1,106 reviews (36.5% precision) and A0 found 381 (34.4%). N3 failed both acceptance limits, and the test does not show N3 better than A0 ([report](results/final-test/S5_REPORT.md)). Development validation helped choose the models, so the figures above are not independent proof.
- **N3 is not in the product and stays inactive,** after failing the final-test limits. Using it would need a new owner decision, new reason texts and a new replay.
- **Results with and without identity data** were published with the final test ([report, section 5](results/final-test/S5_REPORT.md#5-identity-groups-d-020-never-decide)).
- **Real reporting delays, real merchants and real savings** are not measured by any of this.

## What this shows about the work

- Rules before results, and results reported when they disagreed with the plan.
- Failed ideas are kept: automatic tree counts, single input families, three wrong predictions, one withdrawn recommendation.
- 377 training runs can be checked file by file with one command.
