# M3c-1 report: stability of the gains over five seeds

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](../../ML_RESEARCH_SUMMARY.md).

**23 December 2026.** Branch `v1/m3c1-seed-stability`. 210 fits, none failed or retried.

| Topic | Finding |
|---|---|
| Challengers against A0 | **Ahead on these training days.** A2, B4, L5, N2 and N3 beat it for all five seeds, with full and late labels. All five pass all six rules. |
| Ranking with late labels | **N3 by the average (667), but N2 (656) and L5 (652) are level with it.** The data cannot separate them. |
| Stability of N2's lead | **Stable over A2 (5 of 5 seeds), not stable over L5 (3 of 5).** The predefined test required both, so it fails. |
| Repetition of N2's 255 in W2 | **Not repeated.** Sampled runs find 218 to 230. N2 still beats A2 there for every seed. |
| Stability of P1's 710 | **Stable:** 713 on average. It still fails the rules with full labels, so it stays a reference. |
| Shortlist | **N3, N2 and L5** |

**No model is promoted.** Validation and the final period stayed closed.

| Read next | For |
|---|---|
| [PROTOCOL.md](PROTOCOL.md) | The plan, committed before training |
| [results.md](results.md) | Every seed, metric, window and interval |
| [Section 15](#15-evidence-closure-24-december-2026) | Later checks: rule sources, actual rows, direct comparisons and corrections |

**Names.** *Full labels*: fitted on all fitting days. *Late labels*: the last 28 fitting days removed, inputs and labels together. This measures sensitivity to missing recent history, not real reporting delays ([definition](#definition-of-the-28-day-test)). *Sampled*: this run, where each tree sees a random 90% of the rows. *Unsampled*: the earlier runs, which see all rows. Every count is out of 1,848 reviews.

## 1. Setups

All use LightGBM 4.6.0 with 626 trees, 31 leaves, depth 8 and rate 0.07. The five seeds are 20261126 to 20261130.

| Setup | What it is | Inputs |
|---|---|---:|
| **A0** | The released settings, one-hot | 16 |
| **A2** | Native categories | 16 |
| **B4** | A2 + sharing | 19 |
| **L5** | A2 + velocity, amount, change and sharing | 38 |
| **N2** | L5 + time | 39 |
| **N3** | N2 without raw `card1` | 38 |
| **P1** (reference only) | N2 without raw `card1` and `card2` | 37 |

**Sampling verification.** All 210 models contain `bagging_fraction=0.9`, `bagging_freq=1` and the planned seed. The number of rows sampled for each of the 626 trees is identical across all seven setups within each seed, window and condition. A test on generated data gives the same result. [Section 15](#15-evidence-closure-24-december-2026) checks the actual rows.

## 2. Full labels

| Setup | Five seeds | Mean ± sd | Precision | Average precision | Unsampled |
|---|---|---:|---:|---:|---:|
| **N2** | 1127 / 1111 / 1132 / 1116 / 1114 | **1,120.0** ± 9.0 | 60.6% | **0.329** | 1,100 |
| **B4** | 1117 / 1120 / 1113 / 1100 / 1118 | 1,113.6 ± 8.0 | 60.3% | 0.316 | 1,128 |
| **A2** | 1104 / 1116 / 1098 / 1113 / 1123 | 1,110.8 ± 9.9 | 60.1% | 0.311 | 1,115 |
| **L5** | 1104 / 1113 / 1127 / 1110 / 1099 | 1,110.6 ± 10.6 | 60.1% | 0.327 | 1,124 |
| **N3** | 1076 / 1068 / 1065 / 1051 / 1076 | 1,067.2 ± 10.3 | 57.7% | 0.316 | 1,075 |
| **P1** | 1021 / 1005 / 1040 / 1025 / 1013 | 1,020.8 ± 13.2 | 55.2% | 0.306 | 1,025 |
| **A0** | 986 / 1006 / 991 / 988 / 992 | 992.6 ± 7.9 | 53.7% | 0.279 | 1,002 |

**N2, B4, A2 and L5 cannot be ranked.** Their order changes between runs: N2 was last of the four in the unsampled runs and is first now. **N3 is clearly behind them,** by 53 against N2 (21 to 87).

## 3. Late labels

| Setup | Five seeds | Mean ± sd | Precision | Average precision | Unsampled | Fall from full |
|---|---|---:|---:|---:|---:|---:|
| **P1** (reference) | 716 / 697 / 718 / 708 / 727 | **713.2** ± 11.3 | 38.6% | 0.189 | 710 | −30% |
| **N3** | 648 / 702 / 653 / 671 / 659 | **666.6** ± 21.6 | 36.1% | 0.178 | 647 | −38% |
| **N2** | 669 / 643 / 652 / 668 / 649 | 656.2 ± 11.7 | 35.5% | 0.179 | 681 | −41% |
| **L5** | 634 / 663 / 649 / 663 / 649 | 651.6 ± 12.1 | 35.3% | 0.176 | 648 | −41% |
| **B4** | 629 / 628 / 608 / 619 / 627 | 622.2 ± 8.9 | 33.7% | 0.165 | 622 | −44% |
| **A2** | 613 / 611 / 587 / 614 / 603 | 605.6 ± 11.3 | 32.8% | 0.158 | 606 | −46% |
| **A0** | 542 / 515 / 542 / 539 / 516 | 530.8 ± 14.0 | 28.7% | 0.142 | 535 | −47% |

**N3's first place rests on one seed.** Seed 20261127 gives it 702. Without that seed, N3 averages 658 and N2 averages 660. This check was made after seeing the results and changes nothing in the written order.

**Every model loses 30% to 47% when labels are late.** That is a much larger effect than the choice between these setups.

## 4. First frauds and new cards

"First fraud" means the first **observed** positive on a `card1` value since the data began. Earlier fraud may exist outside the data. Means over five seeds. "Known-risk" means a card with an earlier known fraud.

| Setup | First frauds, full (588) | First frauds, late | Unseen `card1`, full (182) | Unseen `card1`, late | Top 10 proxies' share, late | Reviews on known-risk cards, late |
|---|---:|---:|---:|---:|---:|---:|
| **P1** (reference) | **55.4** | **51.2** | **26.8** | **16.0** | **30%** | 89% |
| **N3** | **40.0** | **27.8** | 19.2 | 11.6 | 44% | 94% |
| **A0** | 32.6 | 27.8 | **20.0** | **12.0** | 46% | 94% |
| **L5** | 21.2 | 8.8 | 12.0 | 7.2 | 47% | 99% |
| **N2** | 20.0 | 6.8 | 10.6 | 7.4 | 48% | 99% |
| **B4** | 19.8 | 6.4 | 13.2 | 5.2 | 49% | 99% |
| **A2** | 15.0 | 6.2 | 12.4 | 4.8 | 50% | 99% |

**N3 is the only eligible setup that does not lose first frauds against A0.** N2, L5, B4 and A2 find fewer first frauds and fewer frauds on new cards than A0 does. Even N3 finds only 7% of first frauds.

Missing-region results are almost the same as product C, because nearly all of those payments are product C.

## 5. Against A0, same seed

| Setup | Full, by seed | Full, mean (95% over days) | Late, by seed | Late, mean (95% over days) |
|---|---|---|---|---|
| **A2** | +118 / +110 / +107 / +125 / +131 | +118 (+69 to +169) | +71 / +96 / +45 / +75 / +87 | +75 (+30 to +121) |
| **B4** | +131 / +114 / +122 / +112 / +126 | +121 (+73 to +171) | +87 / +113 / +66 / +80 / +111 | +91 (+51 to +135) |
| **L5** | +118 / +107 / +136 / +122 / +107 | +118 (+67 to +170) | +92 / +148 / +107 / +124 / +133 | +121 (+79 to +166) |
| **N2** | +141 / +105 / +141 / +128 / +122 | +127 (+76 to +177) | +127 / +128 / +110 / +129 / +133 | +125 (+82 to +169) |
| **N3** | +90 / +62 / +74 / +63 / +84 | +75 (+29 to +120) | +106 / +187 / +111 / +132 / +143 | +136 (+93 to +180) |
| **P1** | +35 / **−1** / +49 / +37 / +21 | +28 (−18 to +76) | +174 / +182 / +176 / +169 / +211 | +182 (+130 to +240) |

The five eligible setups win every seed. P1 loses one with full labels.

## 6. Stability of N2

Late labels, same seed.

| N2 against | By seed | Mean (95% over days) | Seeds won |
|---|---|---|---:|
| **A2** | +56 / +32 / +65 / +54 / +46 | +51 (+19 to +80) | **5 of 5** |
| **B4** | +40 / +15 / +44 / +49 / +22 | +34 (+3 to +64) | **5 of 5** |
| **L5** | +35 / −20 / +3 / +5 / 0 | +5 (−19 to +27) | **3 of 5**, one tie |
| **N3** | +21 / −59 / −1 / −3 / −10 | −10 (−44 to +22) | 1 of 5 |
| **P1** | −47 / −54 / −66 / −40 / −78 | −57 (−118 to +4) | 0 of 5 |

**The behaviour inputs help with late labels on these days.** N2, L5 and N3 each beat A2 for all five seeds. **The time input shows no clear gain:** L5, which leaves it out, cannot be told apart from N2.

### The 255 in W2

| W2, late labels | Unsampled | Five sampled seeds | Mean |
|---|---:|---|---:|
| **N2** | **255** | 222 / 220 / 230 / 227 / 218 | 223.4 |
| **A2** | 217 | 197 / 200 / 186 / 207 / 206 | 199.2 |
| **L5** | 208 | 219 / 240 / 227 / 219 / 214 | 223.8 |
| **N3** | 236 | 231 / 251 / 229 / 230 / 237 | 235.6 |

- **The level of 255 is not repeated,** so the predefined test is not met. The mean is nearer A2's old 217 than 255.
- **The lead in W2 is repeated.** N2 beats A2 there for all five seeds, by 24 on average.
- **What this shows:** 255 is unusually high for this setup when its rows change slightly. It does not show that 255 was an error or a chance result. That model saw all the rows, these saw 90%, and it was not retrained here.

**Where N2's +51 over A2 comes from:**

| Part | Extra | Days better / worse / level | Without its best 5 days | Top 5 proxies |
|---|---:|---|---:|---:|
| **All** | +50.6 | 40 / 19 / 1 | +26.8 | +33.6 |
| **W1** | +22.4 | 14 / 6 / 0 | +5.4 | +18.2 |
| **W2** | +24.2 | 15 / 4 / 1 | +2.2 | +20.2 |
| **W3** | +4.0 | 11 / 9 / 0 | −8.6 | +10.2 |

- **By card:** the ten best proxies account for all of the net gain. The rest cancel out.
- **By label:** +47.6 of the +50.6 is on cards whose fraud was already known 28 days earlier.
- **By product:** C gives +21.8, R +19.8 and W +11.0. In W2, C gives +20.2 of the +24.2.
- **By window:** W3 adds almost nothing.

So the gain is stable across seeds and spread over days, but **narrow across cards.**

## 7. Leaving out one window

Mean extra frauds. No new training.

| Labels | Pair | All | W1 + W2 | W1 + W3 | W2 + W3 |
|---|---|---:|---:|---:|---:|
| Full | A2 against A0 | +118 | +51 | +83 | +102 |
| Full | B4 against A0 | +121 | +49 | +86 | +107 |
| Full | L5 against A0 | +118 | +48 | +79 | +108 |
| Full | N2 against A0 | +127 | +53 | +84 | +118 |
| Full | N3 against A0 | +75 | +24 | +61 | +65 |
| Full | P1 against A0 | +28 | **−14** | +33 | +38 |
| Full | N2 against L5 | +9 | +5 | +5 | +10 |
| Late | A2 against A0 | +75 | +63 | +50 | +37 |
| Late | B4 against A0 | +91 | +73 | +65 | +46 |
| Late | L5 against A0 | +121 | +99 | +71 | +72 |
| Late | N2 against A0 | +125 | +110 | +76 | +65 |
| Late | N3 against A0 | +136 | +115 | +74 | +83 |
| Late | P1 against A0 | +182 | +110 | +114 | +140 |
| Late | N2 against L5 | +5 | +11 | +5 | **−7** |

- **No eligible setup depends on one window** for its gain over A0.
- **Without W2, N2 moves just ahead of N3** with late labels: 433, 431 and 428 for N2, N3 and L5. That is a tie, and another sign that these three cannot be ranked.
- **Most of the full-label gain is in W3.**

## 8. P1, research only

| Effect of removing raw `card1` and `card2` | Against N2 | Against N3 |
|---|---|---|
| Late-label results | **Improved in 5 of 5 seeds:** +57 (−4 to +118) | **Improved in 4 of 5:** +47 (−12 to +107) |
| First frauds found, late | 51 against 7 | 51 against 28 |
| Found on unseen cards, late | 16 against 7 | 16 against 12 |
| Fall when labels are late | 30% against 41% | 30% against 38% |
| Spread over cards, late | 204 proxies against 112 | 204 against 141 |
| Cost with full labels | **−99** (−147 to −53) | **−46** (−82 to −9) |

- **P1's result is stable,** by the test written beforehand. The intervals over days still just include zero.
- **The gain is in W3:** +57 of the +57 over N2. W1 is −18 and W2 is +19.
- **It stays a reference.** It fails rules 1, 2 and 4.

**For a later, separate decision only:** if real labels usually arrive weeks late, rules based on full labels may prefer the wrong model. That is a question for the rules of a future experiment. It does not change these rules.

## 9. Uncertainty

| Against A0 | Spread between seeds, full / late | Spread between days, full / late |
|---|---:|---:|
| A2 | 10 / 19 | 26 / 23 |
| B4 | 8 / 20 | 25 / 22 |
| L5 | 12 / 22 | 26 / 23 |
| N2 | 15 / 9 | 26 / 23 |
| N3 | 12 / 32 | 23 / 21 |
| P1 | 19 / 17 | 24 / 28 |

- **Which days are tested usually matters more than the seed.** N3 with late labels is the exception.
- **Seeds are averaged before days are resampled,** so each payment counts once.
- **3, 7 and 14-day blocks agree** on every lead over A0 for the five eligible setups. The 14-day intervals look narrow only because few blocks fit in 20 days.
- **Five seeds are not five datasets.** They share the same payments and days. They cannot show how a model does on new months.
- **The leading result is probably optimistic.** These days have been used to compare many setups. The intervals do not correct for that.

## 10. The six rules

Rule 4 uses this run. The others use the unsampled runs, as written before training.

| Setup | 1. At least +56 | 2. Lower end above 0 | 3. No window below −2 points | 4. All five seeds | 5. Late labels | 6. Average precision | Eligible |
|---|---|---|---|---|---|---|---|
| **A2** | Pass, +113 | Pass, +48 | Pass, +2.84 / +6.73 / +8.30 | Pass, lowest +107 | Pass, +71 | Pass, +0.028 | **Yes** |
| **B4** | Pass, +126 | Pass, +69 | Pass, +4.96 / +6.40 / +8.74 | Pass, lowest +112 | Pass, +87 | Pass, +0.035 | **Yes** |
| **L5** | Pass, +122 | Pass, +67 | Pass, +0.53 / +8.21 / +10.22 | Pass, lowest +107 | Pass, +113 | Pass, +0.042 | **Yes** |
| **N2** | Pass, +98 | Pass, +35 | Pass, −0.89 / +5.75 / +10.07 | Pass, lowest +105 | Pass, +146 | Pass, +0.040 | **Yes** |
| **N3** | Pass, +73 | Pass, +13 | Pass, +1.06 / +2.96 / +7.26 | Pass, lowest +62 | Pass, +112 | Pass, +0.036 | **Yes** |
| **P1** | **Fail,** +23 | **Fail,** −34 | Pass, −0.89 / +0.66 / +3.56 | **Fail,** lowest −1 | Pass, +175 | Pass, +0.024 | **No,** reference |

**Eligible means "worth testing further".** It does not replace the released model.

## 11. Shortlist

| Order | Setup | Late | Full | First frauds, full | For | Against |
|---:|---|---:|---:|---:|---|---|
| 1 | **N3** | 666.6 | 1,067.2 | **40.0** | Highest late average, most first frauds, no raw `card1` column (it still uses `card1` history) | 43 to 53 fewer frauds than the other four with full labels, most seed variation, smallest margin on rule 2 |
| 2 | **N2** | 656.2 | **1,120.0** | 20.0 | Best with full labels, steady over A0 with late labels | One more input than L5 for no clear gain |
| 3 | **L5** | 651.6 | 1,110.6 | 21.2 | Level with N2 without the time input | Finds fewer first frauds than A0 |

- **A2 and B4 pass every rule but leave the shortlist.** N3 is clearly ahead of both with late labels: +61 (+23 to +101) and +44 (+8 to +81).
- **The engineering preference is to carry N3 and L5 forward.** This is not a statistical result: see [section 15](#15-evidence-closure-24-december-2026). No winner is declared.

## 12. Time, memory and size

| Setup | Seconds per fit | Seconds to score a window | Peak memory | Model size |
|---|---:|---:|---:|---:|
| A0 | 6.9 | 0.37 | 881 MB | 2.1 to 2.3 MB |
| A2 | 7.4 | 0.62 | 654 MB | 3.4 to 5.8 MB |
| B4 | 6.3 | 0.57 | 663 MB | 3.3 to 5.5 MB |
| L5 | 9.3 | 0.57 | 708 MB | 3.3 to 5.2 MB |
| N2 | 11.9 | 0.62 | 730 MB | 3.3 to 5.3 MB |
| N3 | 10.5 | 0.46 | 721 MB | 2.4 to 2.5 MB |
| P1 | 7.9 | 0.41 | 701 MB | 2.2 to 2.3 MB |

**Total:** 210 fits in 74 minutes, one at a time. Private files take 833 MB, outside Git.

## 13. Tests

| Check | Result |
|---|---|
| Backend tests, Windows | **351 of 351**, none skipped |
| New tests | Seeds, real sampling, matched rows, setup identity, averaging, all six rules, resume and changed files |
| Database | Temporary PostgreSQL 18, removed afterwards. The project normally uses 17. |
| Linux, website and GitHub CI | Not run |
| Released files | All 14 unchanged |
| Data | Training-only file: 354,324 payments, 11,988 frauds |

Training ran from commit `7f3f025`.

```powershell
.venv\Scripts\python.exe -m experiments run-m3c1 --name m3c1 --confirm-plan a0d2528276851b26083f99ab6ec415cc3cd561134bfc80afc218c1783aad4234
```

```powershell
.venv\Scripts\python.exe docs/research/m3c1-seed-stability/analyse.py
```

## 14. Recommended M3c-2 work order: CatBoost

Replaced by the fuller [proposed protocol](../m3c2-catboost/PROPOSED_PROTOCOL.md). It is not approved.

## 15. Evidence closure, 24 December 2026

Done from saved files, with no training. Tables: [closure.md](closure.md). Scripts: [closure.py](closure.py) and [verify.py](verify.py).

### Checkpoint

| Check | Result |
|---|---|
| Protocol, run code and tests | Unchanged since commit `7f3f025`, made before the first fit |
| Fits | 70 setups × 3 windows = 210, each present once, none missing, extra or failed |
| Settings inside every model | `bagging_fraction=0.9`, `bagging_freq=1`, and the planned seed |
| Training file and 14 released files | Hashes unchanged |

**Settings alone do not prove which rows were used,** and LightGBM saves only how many rows each tree sampled. So the rows were rebuilt from the seed, using LightGBM's own random stream:

| Check of actual rows | Result |
|---|---|
| Rebuilt sample has the saved size | All 131,460 trees |
| Rebuilt rows land in every leaf in the saved numbers, 4 trees per model | 839 of 840 |
| The same leaf check with the sample shifted by one row | 0 of 840 match, so the check can tell samples apart |

The setups therefore used the same rows for the same seed, window and condition. The leaf check covers 4 of the 626 trees in each model. The size check covers all of them. Output: [verification.md](verification.md).

**The one difference:** in one A0 tree (seed 20261128, W2, full labels), 19 of 201,375 rows sit in another leaf. The sample is right, because every split above that point matches. The rows part at one split on a rare one-hot `card3` value. The likely cause is that LightGBM packs rare one-hot columns together and [allows a few overlaps](https://github.com/microsoft/LightGBM/blob/v4.6.0/src/io/dataset.cpp). We did not inspect the packing itself. Saved scores and results are unaffected.

### Source of each rule's measurement

**The mix is deliberate, and was written in the protocol before training.** There is no calculation error. Rules 1, 2, 3, 5 and 6 test the model that would be used, which sees all rows. Rule 4 tests whether the gain survives small changes in the training rows.

| Rule | Runs used | Fitting days | Measure | Combined how |
|---|---|---|---|---|
| **1** | Unsampled, one run | All | Extra frauds. At least 3% of 1,848 reviews, rounded up: 56 | Sum of 3 windows |
| **2** | Unsampled, one run | All | Lower end of the 95% interval of extra frauds | 60 paired days, 2,000 draws of whole days |
| **3** | Unsampled, one run | All | Extra frauds ÷ that window's reviews: 564, 609, 675 | Each window alone. The worst decides. |
| **4** | **Sampled, five runs** | All | Extra frauds, same seed | Each seed alone. All five must be above zero. |
| **5** | Unsampled, one run | Last 28 removed | Extra frauds | Sum of 3 windows |
| **6** | Unsampled, one run | All | Change in average precision, all payments | Plain mean of 3 windows |

So A2's +113 (rule 1) and +118 (five-seed mean) are different measurements. The same is true for N2's +98 and +127, and L5's +122 and +118.

| Setup | Worst window (rule 3) | Average precision change, W1 / W2 / W3 (rule 6) | Mean |
|---|---|---|---:|
| A2 | W1, +2.84 | +0.008 / +0.033 / +0.042 | +0.028 |
| B4 | W1, +4.96 | +0.017 / +0.037 / +0.051 | +0.035 |
| L5 | W1, +0.53 | +0.022 / +0.048 / +0.057 | +0.042 |
| N2 | W1, −0.89 | +0.010 / +0.041 / +0.068 | +0.040 |
| N3 | W1, +1.06 | +0.033 / +0.032 / +0.043 | +0.036 |
| P1 | W1, −0.89 | +0.021 / +0.026 / +0.027 | +0.024 |

**Additional finding: the rule 3 margin is narrow for N2 and L5.** If the unsampled rules are applied to each sampled run, for information only, both would fail rule 3 for seed 20261127: N2 at −3.01 points and L5 at −2.13, both in W1. A2, B4 and N3 would pass for every seed. The written rules do not use this, so eligibility does not change.

### Direct comparison of N3, N2 and L5

Differences in frauds found.

| Labels | Pair | By seed | Seed mean (95% over days) | 7-day blocks | Unsampled run (95% over days) |
|---|---|---|---|---|---|
| Full | N3 − N2 | −51 / −43 / −67 / −65 / −38 | **−53** (−87 to −21) | −84 to −32 | −25 (−62 to +14) |
| Full | N3 − L5 | −28 / −45 / −62 / −59 / −23 | **−43** (−77 to −11) | −69 to −19 | −49 (−87 to −10) |
| Full | N2 − L5 | +23 / −2 / +5 / +6 / +15 | +9 (−11 to +28) | +2 to +26 | −24 (−53 to +7) |
| Late | N3 − N2 | −21 / +59 / +1 / +3 / +10 | +10 (−22 to +44) | −4 to +43 | −34 (−76 to +11) |
| Late | N3 − L5 | +14 / +39 / +4 / +8 / +10 | +15 (−19 to +50) | −8 to +65 | −1 (−53 to +51) |
| Late | N2 − L5 | +35 / −20 / +3 / +5 / 0 | +5 (−19 to +27) | −15 to +35 | +33 (−8 to +75) |

| Seed mean without one window | Full: W1+W2 / W1+W3 / W2+W3 | Late: W1+W2 / W1+W3 / W2+W3 |
|---|---|---|
| N3 − N2 | −29 / −23 / −53 | +5 / −2 / +18 |
| N3 − L5 | −24 / −19 / −44 | +16 / +3 / +11 |
| N2 − L5 | +5 / +5 / +10 | +11 / +5 / −7 |

**What the evidence supports**

- **Full labels: N3 finds fewer frauds than N2 and L5.** The sign holds for every seed, block length and pair of windows. In the unsampled runs, the gap to N2 is smaller (−25) and its interval includes zero.
- **Late labels: the three cannot be ranked.** Every whole-day interval includes zero. The unsampled runs even reverse N3 and N2.
- **N2 and L5 cannot be ranked in either condition.** Two block intervals lean to N2 with full labels, but the unsampled run leans to L5.

| Frauds found, seed mean | N3 | N2 | L5 | N3 − N2 (95%) | N3 − L5 (95%) |
|---|---:|---:|---:|---|---|
| First observed positive, full | 40.0 | 20.0 | 21.2 | **+20** (+13 to +27) | **+19** (+11 to +26) |
| First observed positive, late | 27.8 | 6.8 | 8.8 | **+21** (+13 to +30) | **+19** (+12 to +27) |
| Unseen `card1`, full | 19.2 | 10.6 | 12.0 | **+9** (+3 to +16) | **+7** (+1 to +14) |
| Unseen `card1`, late | 11.6 | 7.4 | 7.2 | +4 (−1 to +10) | +4 (−1 to +10) |
| Earlier known positive, full | 1,027 | 1,100 | 1,089 | **−73** (−106 to −42) | **−62** (−94 to −31) |
| Earlier known positive, late | 639 | 649 | 643 | −11 (−40 to +19) | −4 (−36 to +28) |
| Product C, full | 421 | 433 | 423 | −12 (−43 to +17) | −2 (−31 to +27) |
| Product C, late | 358 | 349 | 347 | +9 (−20 to +40) | +11 (−15 to +36) |

Missing-region differences are the same as product C. N3 finds more first observed positives but spends more reviews on them: 98 against 32 (N2) and 34 (L5) with full labels. **All three still find at least 95% of their frauds on cards with an earlier known positive.** This assumes every label is known at once. With a 28-day delay it is at least 90%. [Exact definition](../m3c2-catboost/SAFETY_REPORT.md#8-the-95-figure-explained).

**Engineering preferences, not statistical results**

- L5 over N2: one input fewer, and no clear loss.
- N3 for finding new fraud: the slice evidence supports it, at a cost with full labels.
- N3 and L5 as the two input sets for CatBoost: they differ the most in what they rely on.

**No winner is declared.**

### N3 still depends on card history

N3 removes one column, the raw `card1` code. Card information stays in through:

- **raw `card2`,** which takes 22% to 24% of N3's gain, against about 4% in N2
- **`card1_prior_count` and `card1_prior_mean_amount`,** still built per `card1` value: 8% to 10%
- **most behaviour inputs,** which group payments by card fields

N3 therefore relies less on remembering a single card value. It is not independent of card history.

### Definition of the 28-day test

It is a **sensitivity experiment on the supervised fitting history:** the last 28 fitting days are removed, inputs and labels together. The dataset does not record when a fraud was reported, so this does **not** show real reporting delays, and 28 days is an assumption. "Late labels" in this report is only a short name for it.

### Corrections to this report

| First version | Now |
|---|---|
| Rule 4's source was given in one sentence | Every rule's source is listed above |
| Matched sampling rested on settings and sample sizes | Actual rows were rebuilt and checked |
| "The challengers really beat A0" | They beat it on these reused training days |
| The earlier order of N2, B4, A2 and L5 "was noise" | The order changes between runs, so it cannot be used to rank them |
| "The time input does not" help | No clear gain was found |
| "The real choice is N3 or L5" | An engineering preference, not a result |
| Late labels described as a stress test | Described exactly, above |
| Rule 3 weakness of N2 and L5 was not reported | Reported above |

### Items not verified

- **Linux and GitHub CI:** not run for M3c-1 or for this closure.
- **Tests:** the full suite was not run again, because no tested code changed since 351 of 351 passed. 43 tests in four experiment modules were run and pass. One of them fits a 30-tree model on invented rows. No model was fitted on project data.
- **PostgreSQL 17:** tests used a temporary PostgreSQL 18. The project normally uses 17.
- **Private artefacts:** the 833 MB of models and scores are not in Git. They can only be rebuilt by training again.
