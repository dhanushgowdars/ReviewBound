# M3a report: categorical encoding and tree count

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](../../ML_RESEARCH_SUMMARY.md).

**Date:** 23 December 2026. **Branch:** `v1/m3a-encoding-and-iterations`.

| | |
|---|---|
| **Objective** | Measure whether, with the model inputs held fixed, the categorical encoding or the tree count changes how many frauds a fixed review capacity finds |
| **Hypotheses** | Native categories find more frauds than one-hot columns. A fixed tree count may be too high or too low in each window. Rare card values may add noise |
| **Method** | Three encodings, each with a fixed and a chosen tree count, compared on the same rolling windows inside the training period. The rules were committed before training |
| **Result** | Giving LightGBM the card and email fields as native categories (A2) finds **1,115 frauds in 1,848 reviews, against 1,002** for the released settings. That is 60.3% precision against 54.2%. A2 is better in all three windows |
| **Principal risk** | Almost all of A2's reviews go to `card1` values that had a fraud in the last 28 days. Real labels arrive late, so the gain may shrink. This report does not test that effect; the [M3b report](../m3b-diagnostics-and-behaviour/M3B_REPORT.md) does |
| **Decision** | The predefined rule selects A2 as the base for M3b. This is development evidence, and **no model is promoted** |

| Document | Content |
|---|---|
| [PROTOCOL.md](PROTOCOL.md) | The rules, committed before training |
| [results.md](results.md) | Every table, written by [`analyse.py`](analyse.py) |

## 1. Reconciliation with the M2 column counts

| Number | What it is |
|---|---|
| 12,967 columns | The 16 inputs, fitted on **all** 354,324 training rows (days 1–101): 10 number columns and 12,957 categories |
| 12,238 columns | The 16 inputs **plus 23 new ones**, fitted on the largest window's 285,426 rows (days 1–80): 12,215 + 23 |

**The two counts are consistent.** Fewer fitting rows contain fewer card values. All setups in a window use the same rows.

**Reviews:** 564 + 609 + 675 = 1,848. Each is `floor(1%)` of a complete day's payments, over 60 days. The 187,435 scored payments are all different.

## 2. Exact reproduction of the baseline

A0 found 331, 400 and 271, as recorded in Phase 2. The agreement is exact: **every score, every ordered queue at all four budgets, and average precision are identical.** The saved report has no daily counts, but identical queues imply identical daily results.

## 3. Results for all six setups

1,848 reviews each. "Extra" compares frauds found.

| Setup | Encoding | Trees | Found | Precision | Recall | Mean AP | Extra vs A0 (95%) | Extra vs A1 (95%) | Days won / lost / tied vs A0 |
|---|---|---|---:|---:|---:|---:|---|---|---|
| **A0** | One-hot | 626 | 1,002 | 54.2% | 13.6% | .279 | | +32 (−2 to +67) | |
| **A1** | One-hot | Chosen | 970 | 52.5% | 13.2% | .271 | −32 (−67 to +2) | | 19 / 27 / 14 |
| **A2** | Native | 626 | **1,115** | **60.3%** | 15.1% | .307 | **+113 (+48 to +174)** | +145 (+86 to +208) | 39 / 14 / 7 |
| **A3** | Native | Chosen | 1,090 | 59.0% | 14.8% | .303 | +88 (+27 to +148) | +120 (+62 to +179) | 36 / 16 / 8 |
| **A4** | Grouped | 626 | 1,076 | 58.2% | 14.6% | **.310** | +74 (+17 to +133) | +106 (+47 to +165) | 31 / 18 / 11 |
| **A5** | Grouped | Chosen | 1,083 | 58.6% | 14.7% | .309 | +81 (+21 to +141) | +113 (+55 to +173) | 33 / 19 / 8 |

The intervals compare several setups on the same days. They are exploratory, not independent proof.

**Frauds found in each window, with trees in brackets**

| Setup | W1, 564 reviews | W2, 609 | W3, 675 | Worst window vs A0 |
|---|---:|---:|---:|---:|
| A0 | 331 (626) | 400 (626) | 271 (626) | |
| A1 | 297 (82) | 405 (1,656) | 268 (384) | −6.0 points |
| **A2** | 347 (626) | 441 (626) | 327 (626) | **+2.8 points** |
| A3 | 325 (205) | 442 (586) | 323 (522) | −1.1 points |
| A4 | 349 (626) | 424 (626) | 303 (626) | +3.2 points |
| A5 | 345 (201) | 436 (463) | 302 (767) | +2.5 points |

A2 also leads A0 at every other budget: +83 at 0.5%, +152 at 2% and +118 at 5%.

## 4. Findings by research question

**1. Effect of categorical encoding: positive.** Native categories add 113 with 626 trees and 120 with chosen trees. The measured effect also includes leaving missing numbers unfilled and numbers unscaled. This plan cannot separate the three.

**2. Effect of choosing the tree count: not supported.** It lost 32 for one-hot and 25 for native, and gained 7 for grouped. The chosen counts ranged from 82 to 1,656, so a single short stopping period is an unreliable guide.

**3. Effect of grouping rare values: not supported at 1%.** A4 found 39 fewer than A2 (−79 to −2). It has the best average precision, and at 5% it leads A2 by 55, so it could suit a larger review team.

**4. Stability of the gain: mostly stable.** A2 wins all three windows and 39 of 60 days. Without its five best days it still leads by 68. The gain differs by window: +16, +41, +56.

**5. Agreement with the earlier 44–46 gain: about the same.**

| Window | Early experiment | A2 | A3 |
|---|---:|---:|---:|
| W2 | +46 | +41 | +42 |
| W3 | +44 | +56 | +52 |

The early experiment used 400 trees and contained a small category error in W2. The controlled runs do not contain it.

**6. Base for M3b: A2.** The rule fixed before training selects it. All four category setups qualified, and A2 found the most.

**Possible advantage of 626 trees for A0 in W3.** There is little sign of one. A1 lost only 3 there. Its largest loss was in W1, which had no overlap.

## 5. Interpretation: how A2 changes the queue

**A2 changes much of the queue.** Only 58% of its reviews match A0's.

| A2 against A0 | Count |
|---|---:|
| Frauds kept | 697 |
| New frauds found | 418 |
| Frauds lost | 305 |
| **Net gain** | **+113** |
| New false positives, and old ones removed | 363 and 476 |

**A2 moves reviews from product C to product W,** and is more precise on both.

| Frauds found / reviews | A0 | A2 |
|---|---:|---:|
| Product C | 559 / 1,189 (47%) | 455 / 890 (51%) |
| Product W | 227 / 348 (65%) | 468 / 668 (70%) |
| Card and email proxy with earlier payments | 315 / 479 | 496 / 708 |
| `card1` under 100 fitting rows | 234 / 367 | 329 / 492 |

**Segments where A2 finds fewer frauds:**

| Frauds found | A0 | A2 |
|---|---:|---:|
| `card1` never seen while fitting | 19 of 182 | 8 of 182 |
| Region missing | 559 | 455 |
| Payments under 50 | 472 | 443 |

Day 58 was the worst day, at −12. Most of that was product C: 4 frauds found, against 15.

**`card1` carries 45% of A2's model gain in W3,** against 10% for A0. "Gain" is how much a field improves the fit. A `card1` value is a masked proxy, not a known customer.

## 6. The main risk: recent labels

This check is descriptive. It was added after the results, to explain them.

| `card1` history in the fitting days | Payments | A0 found / reviews | A2 found / reviews |
|---|---:|---:|---:|
| A fraud 1 to 28 days ago | 100,747 | 909 / 1,687 | 1,054 / **1,738** |
| A fraud over 28 days ago | 21,727 | 46 / 83 | 48 / 91 |
| No fraud | 64,961 | 47 / 78 | 13 / **19** |

- **A2 spends 94% of its reviews on cards with a recent fraud,** and 1% on cards with none. A0 shows the same concentration, at 91%.
- One `card1` value gives 176 of A2's 1,115 frauds, and 167 of A0's.
- LightGBM groups categories by how the fitting labels behave. No input column is built from labels, but the model does learn which cards had fraud.
- In real use, fraud labels often arrive weeks later. **Removing the last 28 days, promotion rule 5, is the test that matters most.**

## 7. Encoding checks in every window

| Check | Result |
|---|---|
| Categories learned from fitting rows only | Yes. Changing later payments or labels leaves the model file identical, tested with real fits on invented rows. |
| LightGBM treats them as categories | Yes. The runner reads this from each fitted model and stops if it is wrong. |
| Unseen values | Own code (A2) or "rare" (A4). For `card1`, 1.6% to 2.4% of later payments. Under 0.2% for `card2`, `addr1` and payer email. |
| Rare limit | 100 fitting rows, fixed in M2. In A4, 30% to 38% of later payments have a rare or unseen `card1`. |
| Used by LightGBM | About half of A2's `card1` values. LightGBM drops the rarest values itself. |

## 8. Promotion rules, A2 against A0

| Rule | Status |
|---|---|
| 1. At least 56 more | +113 |
| 2. Interval above zero | Lower end +48 |
| 3. No window loses over 2 points | Smallest change is +2.8 |
| 4. Five sampled seeds | **Not run** |
| 5. Gain with late labels | **Not run** |
| 6. Average precision holds | +.028 |

A2 is not promoted on this evidence. The finalist may change, and M4 is still required.

## 9. Resource use

27 fits took **7.5 minutes**, one at a time on 4 threads. None failed.

| Setup | Total | Fitting | Choosing trees | Scoring payments | Peak memory | Models | Largest input |
|---|---:|---:|---:|---:|---:|---:|---:|
| A0 | 60 s | 17 s | | 1.1 s | 773 MB | 2.2 MB each | 69 MB |
| A1 | 104 s | 19 s | 27 s | 1.2 s | 821 MB | 0.4–5.5 MB | 69 MB |
| A2 | 59 s | 20 s | | 1.6 s | 588 MB | 4.6–5.6 MB | 22 MB |
| A3 | 84 s | 15 s | 20 s | 1.2 s | 617 MB | 1.8–4.9 MB | 22 MB |
| A4 | 56 s | 18 s | | 1.2 s | 602 MB | 2.2–2.3 MB | 26 MB |
| A5 | 85 s | 16 s | 21 s | 0.9 s | 621 MB | 0.7–2.8 MB | 26 MB |

Private scores and models use 62 MB in `artifacts/experiments/m3a/`, outside Git. CPU time is in [results.md](results.md).

## 10. Verification

| Run | Result |
|---|---|
| All backend tests, Windows | 322 of 322 |
| Experiment tests, clean Linux container | 64 of 64 |
| Website tests | Not run. The website was unchanged. |
| GitHub CI | Not run. The branch had not been pushed. |

**Technical issues resolved.** One new test failed at first because it freed memory faster than the sampler could observe; the test now holds the memory for longer. The first version of the added card check was too slow and was rewritten.

## 11. Observed limitations

- The same three windows compared six setups, so the result of the best one is probably slightly optimistic.
- These windows were also used in Phase 2.
- Only one seed was used.
- A2's file would need new reason codes and replay work before any use in the product (B1).

## 12. Recommended next experiments (M3b)

**Start from A2, with 626 trees,** and continue to report A0 and A1 beside it.

| Order | Test | Why |
|---:|---|---|
| **0** | A0 and A2 with the last 28 fitting days removed | 6 fits, about 2 minutes. If the gain disappears, A2 is not a suitable base. **This brings rule 5 forward, so it requires the project owner's approval.** |
| 1 | Velocity | Could catch bursts without needing a known fraud |
| 2 | Amount | Same reason as velocity |
| 3 | Change and sharing | Could help cards with no fraud history |
| 4 | Time | Smallest expected effect |
| 5 | All together, then remove one at a time | As planned |

**Report "cards with no known fraud" for every test.** This is the group where A2 is weakest.

## 13. Reproduction commands

```powershell
.venv\Scripts\python.exe -m experiments run --name m3a --through C --confirm-plan 8f304c1dcc1a34cfa74d0ad9ed95df8c68b3469f33f74412930488e646375a52
```

```powershell
.venv\Scripts\python.exe docs/research/m3a-encoding-and-iterations/analyse.py
```

The first command reuses finished results only while the code is unchanged. Training ran from commit `41c299c`.
