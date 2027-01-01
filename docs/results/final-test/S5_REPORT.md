# S5 final test: report

**Evaluation completed. The candidate acceptance gate failed.** N3 did not meet either D-008 limit. Following D-019 point 5, the failure is published, A0 stays as the existing historical baseline without being called the gate winner, and N3 stays inactive.

Run once, locally, on 26 December 2026, under the protocol approved at SHA-256 `cdf20350b2e6c31fa154ba0c89b37a62f1662a4415c552ec2efe3ad679638e0e`. Nothing was retrained, rerun or changed after the labels opened. This report is aggregate only: no payment ID, row, score or label is published.

## 1. Files and hashes

| File | SHA-256 | Checked |
|---|---|---|
| `final_frozen.json` | `80ddd0618b22f3b1584cb33158fc160b5a73d2a3cf2afc15c9cfb5df3086608a` | Equals `frozen_sha256` in the result (canonical form) and the receipt's entry |
| `final_result.json` | `8067976acc64a6cfab76e64f082bbe93e5ef9f6351fedb7be3abd8224f1a934a` | Equals the receipt's entry. `COMPLETED_RESULT_SHA256` now holds it, so every real stage refuses |
| `final_receipt.json` | `acbf6841de7560b90c2666afa3afbf87cadce04faceaa05fa7930d5e1d6fe5ba` | Its code hashes equal the code at the result commit; its N3 hashes equal D-019 |

The pass and fail decision and every interval were recomputed from the published day totals with the committed `judge` code, and match the result exactly. The commit that sets `COMPLETED_RESULT_SHA256` changes `experiments/final_test.py`, so that one file's hash now differs from the receipt. This is intentional, as with M4B.

## 2. Scope

| Item | Value |
|---|---|
| Days | 40 complete days, 142 to 181 |
| Payments scored | 112,780, with 3,823 fraud labels |
| Review budget | 1% of each day's payments: 1,106 reviews for each method |
| Intervals | 2,000 day draws, seed 20261126, 2.5th and 97.5th percentiles. No draw was undefined |

## 3. N3 against the limits (decides)

| Measure | Result | 95% interval | Limit | Met |
|---|---:|---|---|---|
| Precision | 36.53% | 32.23% to 40.54% | Lower end at least 40% | **No** |
| False positives per 1,000 | 6.22 | 5.84 to 6.64 | Upper end at most 6 | **No** |
| Recall (reported, does not decide) | 10.57% | 9.39% to 11.74% | None | |

**Outcome sentence, as written by the run:** "N3 failed. The failure is published and A0 stays, without being called the winner."

## 4. Comparisons (never decide)

| Method | Frauds found | Precision | Recall | False positives per 1,000 |
|---|---:|---|---|---|
| N3, candidate | 404 | 36.53% (32.23 to 40.54) | 10.57% (9.39 to 11.74) | 6.22 (5.84 to 6.64) |
| A0, historical baseline | 381 | 34.45% (30.58 to 38.44) | 9.97% (8.92 to 11.01) | 6.43 (6.03 to 6.80) |
| Amount rule | 45 | 4.07% (2.82 to 5.31) | 1.18% (0.82 to 1.55) | 9.41 (9.28 to 9.53) |

| Paired difference | Precision | Recall | False positives per 1,000 |
|---|---|---|---|
| N3 minus A0 | +2.08 points (−1.74 to +5.81) | +0.60 points (−0.50 to +1.69) | −0.20 (−0.57 to +0.17) |
| N3 minus amount rule | +32.46 points (+28.10 to +36.67) | +9.39 points (+8.20 to +10.56) | −3.18 (−3.60 to −2.75) |

- N3 found 23 more frauds than A0 in the same 1,106 reviews, but every N3 minus A0 interval includes zero. **This test does not show N3 better than A0.**
- A0 would not have met the D-008 limits either: its precision lower end is 30.58% and its false-positive upper end is 6.80. A0 stays because D-019 keeps the existing baseline when the candidate fails, not because it passed.
- Both models clearly beat the amount rule.
- Results on these held-out days are lower than on the development days (N3 52.4% and A0 47.4% precision there). The development figures helped choose the models; these do not.

## 5. Identity groups (D-020, never decide)

| Group | Payments | Frauds | Method | Found in its reviews | Precision | False positives per 1,000 |
|---|---:|---:|---|---|---|---|
| With an identity record | 22,798 | 2,099 | N3 | 328 of 902 | 36.36% (31.63 to 40.58) | 25.18 (22.94 to 27.56) |
| | | | A0 | 340 of 934 | 36.40% (32.16 to 40.71) | 26.05 (23.25 to 29.16) |
| | | | Amount rule | 30 of 334 | 8.98% (5.92 to 12.17) | 13.33 (11.73 to 15.01) |
| Without one | 89,982 | 1,724 | N3 | 76 of 204 | 37.25% (28.02 to 47.12) | 1.42 (1.14 to 1.71) |
| | | | A0 | 41 of 172 | 23.84% (13.23 to 35.60) | 1.46 (1.13 to 1.83) |
| | | | Amount rule | 15 of 772 | 1.94% (1.19 to 2.78) | 8.41 (8.05 to 8.79) |

Most reviews from both models go to payments with an identity record, where frauds are concentrated. The groups describe where the lists went; they decide nothing.

## 6. What this means

- **S5 is closed.** No second run, other candidate, or change to the limits, budget, seed or days is permitted under this approval.
- **N3 stays inactive.** S11 (the N3 lab) depended on N3 activation after S5; how to proceed with it is the owner's decision.
- **The product keeps A0** as the existing historical baseline, described as such and never as the gate winner.
- The intervals describe variation within this historical period. They are not production uncertainty and say nothing about real merchants.
- **LC-6 was a rehearsal on days already published, not a held-out result.**

## 7. Addendum, 27 December 2026: how to read the two failures

Added after the run, on the owner's instruction ([D-027](../../DECISIONS.md)). **Sections 1 to 6 are unchanged.** No number, limit, interval or outcome is altered. Nothing was rerun, retrained or reopened. Everything below is arithmetic on totals already published here and in the committed development reports.

### 7.1 Both failures stand, and they are closely related

N3 missed both D-008 limits, as section 3 records. Both stay on the record.

At a fixed review budget the two measures move together. Every review that does not find a fraud is a false positive, so:

```text
false positives per 1,000 payments = reviews per 1,000 payments × (1 − precision)
```

Here 1,106 reviews in 112,780 payments is 9.81 reviews per 1,000 payments. So false positives per 1,000 is about 9.81 × (1 − precision). Check: 9.81 × (1 − 0.3653) = 6.22, the published figure. The two published intervals mirror each other in the same way, approximately.

| Point | Meaning |
|---|---|
| At this budget, 6 false positives per 1,000 is the same as a precision of about 38.8% | The precision limit (lower end at least 40%) is slightly the stricter of the two |
| A model that misses one limit by a clear margin will usually miss the other | The two failures are two views of one shortfall. They are not two independent pieces of evidence |
| The gate still had two written limits | Both are reported as failed. Neither is dropped or merged |

### 7.2 Where the limits came from

D-008 says the owner approved the limits "after inspecting development-validation results", and that they are "not evidence of a real merchant analyst budget". So the gate asked one question: does the level seen on the development days repeat on later days? It did not. The limits were never a cost threshold for a merchant.

### 7.3 Likely reasons for the drop (not proven)

| | Development days 102 to 140 | Held-out days 142 to 181 |
|---|---:|---:|
| Payments | 115,790 | 112,780 |
| Fraud labels | 4,551 (3.93%) | 3,823 (3.39%) |
| N3: frauds found | 599 | 404 |
| N3: precision | 52.4% | 36.53% |
| N3: recall | 13.2% | 10.57% |
| N3: precision divided by the fraud rate | 13.3 | 10.8 |
| A0: frauds found | 542 | 381 |
| A0: precision | 47.4% | 34.45% |
| A0: recall | 11.9% | 9.97% |
| A0: precision divided by the fraud rate | 12.1 | 10.2 |

Development figures: [M4B report](../../research/m4-model-selection/M4B_REPORT.md) and [M1 audit](../../research/model-improvement-audit/M1_MODEL_AUDIT.md). Held-out figures: sections 2 and 4 above. The development recall and the two ratios are divisions of those published totals.

Two things changed between the periods.

1. **There were fewer frauds to find.** The fraud rate fell from 3.93% to 3.39%. Had N3 kept the same ratio (13.3 times the fraud rate), its precision would have been about 45%. That accounts for about 7 of the 16 points lost.
2. **The ranking was weaker.** This accounts for the other 9 points, approximately. N3's ratio fell from 13.3 to 10.8 and its recall from 13.2% to 10.57%, about a fifth lower. A0 fell by a similar share.

A likely cause of the second point is the age of the fitting data. Both models were fitted once, on the same 354,324 training payments (D-019), and were never refitted. The held-out days are further from that data than the development days. The research had already seen this kind of sensitivity: with the last 28 days of fitting history removed, every model lost 30% to 47% of its finds ([AI research journey](../../AI_RESEARCH_JOURNEY.md)). The loss here is smaller than that. The two are not a matched comparison.

**This is an explanation that fits the published totals. No experiment tested it, and none is permitted on these days.**

### 7.4 What does not change

- The outcome: the candidate acceptance gate failed. N3 stays inactive. A0 stays as the existing historical baseline and is not called the winner.
- Every N3 minus A0 interval includes zero. This test does not show N3 better than A0.
- No limit, day, seed or budget is revised. This addendum is not a second reading of the gate.
