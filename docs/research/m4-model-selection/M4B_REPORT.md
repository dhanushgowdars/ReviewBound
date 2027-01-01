# M4B report: single confirmation of N3 on development validation

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](../../ML_RESEARCH_SUMMARY.md).
>
> **Later outcome.** N3 did not meet the predefined acceptance criteria in the subsequent held-out evaluation and was not adopted ([held-out report](../../results/final-test/S5_REPORT.md)).

25 December 2026. **N3 passed every rule in the [protocol](M4B_PROTOCOL.md) and may be considered by the owner. Nothing is promoted. A0 is still the released model.**

**Update, same day:** the owner approved N3 for integration preparation and as the final-evaluation candidate (D-012). It is still not active. [Draft amendments](N3_AMENDMENTS.md). The M4B runner is closed and cannot run again.

Full numbers: [m4b_result.json](m4b_result.json). Evidence frozen before labels: [m4b_frozen.json](m4b_frozen.json).

## 1. Result

| 1,143 reviews, days 102 to 140 | A0 | N3 | Difference |
|---|---:|---:|---:|
| **Frauds found,** of 4,551 | 542 | **599** | **+57** |
| **Precision** | 47.42% [42.65, 52.17] | **52.41%** [47.44, 57.37] | +4.99 points [+0.61, +9.49] |
| **Recall** | 11.91% [10.65, 13.22] | **13.16%** [11.95, 14.42] | +1.25 points [+0.16, +2.32] |
| **False positives** | 601 | **544** | −57 |
| **False positives per 1,000 payments** | 5.19 [4.72, 5.66] | **4.70** [4.21, 5.19] | −0.49 [−0.93, −0.06] |
| **Average precision** | 0.2456 | **0.2859** | +0.0403, no interval calculated |

Brackets are 95% intervals from 2,000 paired day draws. The paired precision and false-positive differences were not part of a rule. They were calculated afterwards from the published daily totals, with the same draws.

**The gain is sufficient to pass, but its size is uncertain.** The interval runs from about 7 to 105 extra frauds.

## 2. The run

| Item | Result |
|---|---|
| **Status** | Valid and complete. Nine stages, each finished on its first try |
| **Running time** | 6 minutes 39 seconds of the 30 allowed |
| **Fits** | 56 and 48 seconds for the whole commands, of 300 allowed. Learning itself took 14 and 10 seconds |
| **Peak memory in use** | 0.66 GB while fitting, 1.28 GB while scoring |
| **Data** | Two reads, both stopping at day 140. Labels of days 102 to 140 were read once. The identity file and the final period were not opened |
| **Order** | Approval `4945350`, frozen evidence `19a00cf`, then labels |

## 3. Checks before labels

| Check | Result |
|---|---|
| **P1. Same code, packages and protocol** | Pass |
| **P2. Both fits identical** | Pass, byte for byte |
| **P3. Both N3 scoring runs identical** | Pass, byte for byte |
| **P4. A0 reproduced** | Pass: scores and lists at all four budgets |
| **P5. Same days, payments and reviews** | Pass |
| **P6. Reasons add up** | Pass: largest error 0.000000000000035, limit 0.00000001 |
| **P7. Speed and memory** | Pass: 2.9 seconds of 60, and 1.28 GB of 2 |

## 4. Rules

| Rule | Needed | Result | |
|---|---|---|---|
| **R1. Beats A0** | Lower end above 0 | +0.16 points | Pass, narrowly |
| **R2. Precision** | Lower end at least 40% | 47.44% | Pass |
| **R3. False positives per 1,000** | Upper end at most 6 | 5.19 | Pass |
| **R4. Beats all seven simpler models** | Each lower end above 0 | Smallest is +3.20 points | Pass |
| **R5. Both halves** | At least 271 and 249 frauds | 329 and 270 | Pass |
| **R6. Average precision** | At least 0.2356 | 0.2859 | Pass |

The gain is above the 35 frauds the protocol calls small.

### Against the seven simpler models

| Model | Found | N3 finds more | Recall gain, points |
|---|---:|---:|---|
| Logistic regression, C = 0.1 | 370 | +229 | +5.03 [3.92, 6.21] |
| Logistic regression, C = 1 | 372 | +227 | +4.99 [4.02, 6.04] |
| Logistic regression, C = 10 | 359 | +240 | +5.27 [4.29, 6.33] |
| Tree, depth 3, leaf 100 | 381 | +218 | +4.79 [3.28, 6.33] |
| Tree, depth 3, leaf 500 | 384 | +215 | +4.72 [3.20, 6.28] |
| Tree, depth 4, leaf 100 | 372 | +227 | +4.99 [3.43, 6.56] |
| Tree, depth 4, leaf 500 | 322 | +277 | +6.09 [4.76, 7.54] |

## 5. Stability of the gain

These figures are descriptive and did not decide the result.

- **By day:** N3 found more on 25 days, the same on 2 and fewer on 12.
- **By half:** +47 on days 102 to 120, only +10 on days 121 to 140. The later half gives little evidence of a gain on its own.
- **In longer blocks:** with 3-day blocks the gain is +8 to +114. **With 7-day blocks it just touches zero,** 0 to +114. If neighbouring days are alike, the evidence is weaker than the main interval suggests.

| Budget | A0 found | N3 found | Difference |
|---|---:|---:|---:|
| 0.5% | 290 | 345 | +55 |
| **1%** | 542 | 599 | +57 |
| 2% | 869 | 966 | +97 |
| 5% | 1,558 | 1,632 | +74 |

## 6. Results by group

Found frauds, with reviews spent in brackets. Groups overlap and have no intervals.

| Group | Frauds | A0 | N3 |
|---|---:|---:|---:|
| **First observed positives** | 271 | 13 (31) | **28 (72)** |
| **`card1` with an earlier fraud** | 4,280 | 529 (1,112) | **571 (1,071)** |
| The same, with labels known after 28 days | 3,880 | 517 (1,099) | **551 (1,045)** |
| **`card1` not seen in training** | 77 | 2 (3) | **8 (24)** |
| **Product C** | 1,951 | **301 (735)** | 242 (555) |
| **Region missing** | 1,920 | **298 (706)** | 242 (551) |

- **N3 finds 59 fewer frauds in product C** and 56 fewer where the region is missing. It spends fewer reviews there, and a larger share of them are fraud: 43.6% against 41.0% in product C.
- **N3 still depends on card history.** 571 of its 599 frauds, 95%, are on `card1` values with an earlier fraud. For A0 it is 98%.
- **First observed positives remain difficult to find.** N3 finds 28 of 271.
- **The lists differ a lot:** 570 of 1,143 reviews are the same. Investigators would see many different cases.
- **Scores are not probabilities,** although they are fairly close. For example, payments scored near 0.55 were fraud 46% of the time. Brier score: 0.0325 against 0.0333, lower is better.

Labels of day 101 were not read, so they count as unknown in these groups.

## 7. Limits

- **This is not an independent test.** These days already helped choose A0 and set the D-008 numbers. Only the final period can give independent evidence.
- **Passing R2 and R3 does not meet D-008,** which is about the final period.
- **"First observed" means first in this dataset,** not a customer's first fraud.
- **Late labels were not tested here.** They cut every model's results in M3.
- **One model and one seed.** The second fit only shows that the result repeats.
- **Results with and without identity data are missing,** because that file was not opened. This stays a requirement: P-024.
- **Linux, PostgreSQL 17 and GitHub CI were not run.**

## 8. Recommendation

**Consider promoting N3,** with the held-out evaluation as the deciding evidence. It found more frauds with fewer false positives at the same workload, it is stronger at every budget, and it beats every simpler model clearly.

**Arguments against promotion:** the margin over A0 is narrow, the later half adds little, product C gets worse, and N3 needs the [B1 work](M4A_REPORT.md#6-b1-work-only-if-m4b-passes-and-the-owner-promotes-n3) before the product can use it.

**Before the product uses N3, the owner must decide:**

1. Promotion, P-025. It changes the model named in D-008 and the evaluation contract.
2. Using the 23 behaviour inputs in the product. P-011 allows them for experiments only.
3. A new Policy Lab release. D-009 allows one, with A0's hashes.

A0 stays installed as the fallback.
