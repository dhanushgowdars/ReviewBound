# M3 experiment matrix

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](../../ML_RESEARCH_SUMMARY.md).

Part of [the M2 report](M2_REPORT.md). **Stages A to C are milestone [M3a](../m3a-encoding-and-iterations/PROTOCOL.md). Later stages need approval.** [M3a results](../m3a-encoding-and-iterations/M3A_REPORT.md) are in. [M3b](../m3b-diagnostics-and-behaviour/PROTOCOL.md), [M3b-2](../m3b2-family-attribution/PROTOCOL.md) and [M3c-1](../m3c1-seed-stability/PROTOCOL.md) ran their own fixed lists, not stages D to H. It replaces the experiment table in [the M1 plan](../model-improvement-audit/EXPERIMENT_PLAN.md); the changes are listed below.

Plan `m3-plan-v2`, hash `8f304c1dcc1a34cfa74d0ad9ed95df8c68b3469f33f74412930488e646375a52`. Any edit to [`experiments/plan.py`](../../../experiments/plan.py) changes the hash, and old results are then refused.

## Windows

All inside the training period. Validation and the final period are not reachable from the runner.

| Window | Fit | Choose tree count (revised training only) | Score | Reviews at 1% | Released model finds |
|---|---|---|---|---:|---:|
| W1 | Days 1–40 | Last fifth of the fitting rows | Days 41–60 | 564 | 331 |
| W2 | Days 1–60 | Last fifth of the fitting rows | Days 61–80 | 609 | 400 |
| W3 | Days 1–80 | Last fifth of the fitting rows | Days 81–100 | 675 | 271 |

**Partitions stay apart.** With revised training, the first 80% of fitting rows teach, the last 20% choose the tree count, then the model is fitted again on all of them. Scoring days are used only to count results. Categories and fill-in values are learned again in each step.

## Arms

"Leader" is the best setup kept so far. It starts as A0.

| Arm | Stage | Hypothesis | Inputs | Training | Compared with | Keep when | Otherwise | Fits |
|---|---|---|---|---|---|---|---|---:|
| **A0** | A | The new runner reproduces the released model's recorded results | 16 released inputs, one_hot | original: 626 trees | Recorded P2-T3 results | Finds exactly 331, 400 and 271 with 564, 609 and 675 reviews | Any difference stops the whole plan | 3 |
| **B1** | B | One-hot columns waste splits on card values | 16 released inputs, native | original: 626 trees | A0 | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. The best passing arm becomes the leader | Rejected: keep the leader and go on | 3 |
| **B2** | B | Rare card values add noise; how common a value is matters more | 16 released inputs, native_grouped | original: 626 trees | A0 | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. The best passing arm becomes the leader | Rejected: keep the leader and go on | 3 |
| **C1** | C | 626 trees is not the right count for every window | 16 released inputs, one_hot | revised: tree count chosen inside the fitting days | A0 | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. The best passing arm becomes the leader | Rejected: keep the leader and go on | 6 |
| **C2** | C | Native categories need a different tree count | 16 released inputs, native | revised: tree count chosen inside the fitting days | A0 | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. The best passing arm becomes the leader | Rejected: keep the leader and go on | 6 |
| **C3** | C | Grouped categories need a different tree count | 16 released inputs, native_grouped | revised: tree count chosen inside the fitting days | A0 | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. The best passing arm becomes the leader | Rejected: keep the leader and go on | 6 |
| **D1** | D | Fraud comes in bursts on one set of card details | leader + velocity | leader | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse | Rejected: keep the leader and go on | 3–6 |
| **E1** | E | Fraud amounts look unusual for the card, or repeat exactly | leader + amount | leader | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse | Rejected: keep the leader and go on | 3–6 |
| **F1** | F | A new contact, region or spread of cards signals fraud | leader + change + sharing | leader | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse | Rejected: keep the leader and go on | 3–6 |
| **G1** | G | Fraud share changes through the 24-hour cycle | leader + time | leader | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse | Rejected: keep the leader and go on | 3–6 |
| **H0** | H | Families that are weak alone help together | leader + all five families | leader | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse | Rejected: keep the leader and go on | 3–6 |
| **H1** | H | velocity is not needed | leader - velocity | leader | leader | Drop velocity if total frauds found do not fall | Skipped if the leader does not use it | 0–6 |
| **H2** | H | amount is not needed | leader - amount | leader | leader | Drop amount if total frauds found do not fall | Skipped if the leader does not use it | 0–6 |
| **H3** | H | change is not needed | leader - change | leader | leader | Drop change if total frauds found do not fall | Skipped if the leader does not use it | 0–6 |
| **H4** | H | sharing is not needed | leader - sharing | leader | leader | Drop sharing if total frauds found do not fall | Skipped if the leader does not use it | 0–6 |
| **H5** | H | time is not needed | leader - time | leader | leader | Drop time if total frauds found do not fall | Skipped if the leader does not use it | 0–6 |
| **H6** | H | released_history is not needed | leader - released_history | leader | leader | Drop released_history if total frauds found do not fall | Skipped if the leader does not use it | 0–6 |
| **T01** | H | Settings suit the new inputs better | leader | 31 leaves, rate 0.061, leaf rows 275, features 0.87, rows 0.72, L2 5.8 | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. Only the best passing draw is kept | Skipped if the leader is still A0 | 6 |
| **T02** | H | Settings suit the new inputs better | leader | 63 leaves, rate 0.046, leaf rows 300, features 0.72, rows 0.82, L2 4.9 | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. Only the best passing draw is kept | Skipped if the leader is still A0 | 6 |
| **T03** | H | Settings suit the new inputs better | leader | 15 leaves, rate 0.068, leaf rows 275, features 0.94, rows 0.82, L2 7.4 | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. Only the best passing draw is kept | Skipped if the leader is still A0 | 6 |
| **T04** | H | Settings suit the new inputs better | leader | 31 leaves, rate 0.044, leaf rows 375, features 0.63, rows 0.92, L2 14.2 | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. Only the best passing draw is kept | Skipped if the leader is still A0 | 6 |
| **T05** | H | Settings suit the new inputs better | leader | 15 leaves, rate 0.055, leaf rows 275, features 1.0, rows 0.78, L2 7.3 | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. Only the best passing draw is kept | Skipped if the leader is still A0 | 6 |
| **T06** | H | Settings suit the new inputs better | leader | 15 leaves, rate 0.059, leaf rows 50, features 0.67, rows 0.8, L2 2.7 | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. Only the best passing draw is kept | Skipped if the leader is still A0 | 6 |
| **T07** | H | Settings suit the new inputs better | leader | 15 leaves, rate 0.096, leaf rows 175, features 0.92, rows 0.95, L2 9.3 | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. Only the best passing draw is kept | Skipped if the leader is still A0 | 6 |
| **T08** | H | Settings suit the new inputs better | leader | 31 leaves, rate 0.058, leaf rows 350, features 1.0, rows 0.93, L2 8.6 | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. Only the best passing draw is kept | Skipped if the leader is still A0 | 6 |
| **T09** | H | Settings suit the new inputs better | leader | 31 leaves, rate 0.08, leaf rows 50, features 0.8, rows 0.88, L2 12.0 | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. Only the best passing draw is kept | Skipped if the leader is still A0 | 6 |
| **T10** | H | Settings suit the new inputs better | leader | 63 leaves, rate 0.044, leaf rows 400, features 0.82, rows 0.83, L2 15.4 | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. Only the best passing draw is kept | Skipped if the leader is still A0 | 6 |
| **T11** | H | Settings suit the new inputs better | leader | 63 leaves, rate 0.071, leaf rows 375, features 0.8, rows 0.84, L2 8.6 | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. Only the best passing draw is kept | Skipped if the leader is still A0 | 6 |
| **T12** | H | Settings suit the new inputs better | leader | 31 leaves, rate 0.058, leaf rows 275, features 0.98, rows 0.93, L2 5.3 | leader | Family rule: more frauds found in total, and at least 2 of 3 windows not worse. Only the best passing draw is kept | Skipped if the leader is still A0 | 6 |
| **P1** | H | The gain is not luck of the sample | leader and A0 | 90% row sampling for every tree, seed 20261126 | A0, same sampling and seed | Promotion rule 4 | Skipped if the leader is still A0 | 6–9 |
| **P2** | H | The gain is not luck of the sample | leader and A0 | 90% row sampling for every tree, seed 20261127 | A0, same sampling and seed | Promotion rule 4 | Skipped if the leader is still A0 | 6–9 |
| **P3** | H | The gain is not luck of the sample | leader and A0 | 90% row sampling for every tree, seed 20261128 | A0, same sampling and seed | Promotion rule 4 | Skipped if the leader is still A0 | 6–9 |
| **P4** | H | The gain is not luck of the sample | leader and A0 | 90% row sampling for every tree, seed 20261129 | A0, same sampling and seed | Promotion rule 4 | Skipped if the leader is still A0 | 6–9 |
| **P5** | H | The gain is not luck of the sample | leader and A0 | 90% row sampling for every tree, seed 20261130 | A0, same sampling and seed | Promotion rule 4 | Skipped if the leader is still A0 | 6–9 |
| **P6** | H | The gain survives labels arriving 28 days late | leader and A0 | last 28 fitting days removed from both | A0, same gap | Promotion rule 5 | Skipped if the leader is still A0 | 6–9 |
| **I1** | I | CatBoost handles many card values better | leader inputs as native categories, rows in time order (has_time) | CatBoost 1.2.10, separate environment | leader | All six promotion rules, against the leader | Approved for a later stage. First check has_time, row order, same-second rows, label timing and separation from scoring days | 6 |
| **J1** | J | Provider columns C and D add signal | leader + C or D columns | leader | leader | Research only. Cannot be adopted (P-012) | Locked. The columns are not in the training-only source | 0 |

**B and C form a complete grid:** three encodings by two training methods. Reading across shows the effect of training alone, and reading down shows encoding alone.

**T and P arms belong to stage H.** T tunes the leader. P checks the leader for promotion.

## Cost and stopping

- 150 to 219 LightGBM fits. **About 1 to 1¼ hours, estimated.** Larger tree counts take longer.
- One job at a time, 4 threads. The runner stops before a new setup once 4 hours of machine time are used.
- Everything stops if A0 is not reproduced exactly.
- If no arm beats A0, the plan ends and the released model stays.

## Promotion rules

Agreed by the owner on 23 December 2026. Replacing the released model needs **all six**.

**Notation.** `F(m)` is the frauds model `m` finds in the 1,848 reviews, and `Fw(m)` in window `w`, which has `Rw` reviews. `C` is the finalist. **`A0` is the historical baseline: the released settings, which are what a finalist would replace.** Every rule compares with A0.

| # | Rule | Definition | In numbers |
|---:|---|---|---|
| 1 | At least 3 precision points better | `F(C) − F(A0) ≥ ceil(0.03 × 1,848)` | At least 56 more: 1,058 or more, against 1,002. At 1,143 validation reviews: 577 or more, against 542. |
| 2 | Interval above zero | The 2.5th percentile of `F(C) − F(A0)` over 2,000 draws of whole days, seed 20261126, is above 0 | |
| 3 | No window loses more than 2 points | `Fw(C) − Fw(A0) ≥ −0.02 × Rw` for each window | W1 −11, W2 −12, W3 −13 at most |
| 4 | Every seed gains | `F(C) − F(A0) > 0` for seeds 20261126 to 20261130, with 90% row sampling for every tree (`subsample=0.9`, `subsample_freq=1`) on **both** models. The seed sets the model, data, feature, bagging and drop seeds. | |
| 5 | Gain with late labels | `F(C) − F(A0) > 0` with the last 28 fitting days removed from both | |
| 6 | Average precision holds | Mean over windows of `AP(C) − AP(A0) ≥ −0.01` | |

**A1, the matched baseline,** has the same inputs and encoding as A0, but a tree count chosen like the challengers'. It decides no promotion rule. It shows how much of a gain comes from the tree count alone. A finalist that does not beat A1 should lose to A1, because A1 is simpler.

**Rule 4 is a separate check.** Row sampling is not added to the main comparison.

**Family rule, for going forward only:** more frauds in total, and at least two of three windows not worse.

No result is promised.

## Changes from the M1 plan

| M1 | Now | Why |
|---|---|---|
| X1(b) used `card1`, `card2` and `addr1` as numbers | Common values are categories, rare ones share one category, and a column gives how common the value was | Codes are not quantities |
| Tree count from the three scoring windows | Tree count from inside the fitting rows | Scoring days must not guide training |
| Encoding tested alone | Encoding by training grid | Separates the two effects |
| X9, a ranking objective | Not in this plan | It is not in the agreed stages. It can be proposed later. |

## Limits of this design

- The same three windows choose the leader and test it, over up to 39 setups. The best of many looks better than it is. M4 is the independent check.
- The released tree count, 626, was chosen on days 80 to 101. That overlaps W3, so A0 has a small unfair advantage there. It makes the test stricter, not easier.
