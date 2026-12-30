# M3c-2B proposed protocol: one CatBoost challenger

**Status: proposal, revised 24 December 2026 after the [safety tests](SAFETY_REPORT.md). Not approved.** CatBoost has never seen project data. If approved, this page is committed as frozen before the first real fit.

**Deferred by the owner, 24 December 2026.** Training is not authorised, and using one payment per second is not approved. This page is kept as a record.

**Question:** on the same inputs, does CatBoost find clearly more frauds than LightGBM when recent fitting days are missing?

**What changed from the first version:**

| First version | Now | Why |
|---|---|---|
| Same-second payments used one after another, impact measured | **One fitting payment per second** | The first version breaks our time contract. [Test result](SAFETY_REPORT.md#4-payments-in-the-same-second) |
| CatBoost's default statistics | **Only label statistics in time order.** The default "Counter" is off | Counter describes a payment with counts that include later payments |
| Up to 86 fits | **At most 56, plus 2 identical retries** | 86 may not fit in 4 hours |

## 1. Owner decision needed first

**Approving this page means approving a protocol change:** CatBoost learns from 96.2% to 96.8% of the payments LightGBM learned from.

- **Rule:** in each second, keep the payment with the smallest ID and leave the others out of CatBoost fitting. Labels play no part.
- **Why it works:** with one payment per second, "earlier row" and "strictly earlier second" are the same.
- **What does not change:** our own inputs still count every payment. Every scoring payment is scored.
- **Cost:** 2.5% to 2.9% of fitting frauds are left out. This is a handicap for CatBoost, and LightGBM is not trained again to match it.

| Window | Full: allowed → used | Late: allowed → used |
|---|---:|---:|
| W1 | 166,281 → 160,083 | 47,430 → 45,851 |
| W2 | 223,738 → 216,068 | 139,708 → 134,375 |
| W3 | 285,426 → 276,191 | 201,183 → 194,049 |

## 2. Data and conditions

| Item | Value |
|---|---|
| **Data** | The training-only file: 354,324 payments, 11,988 frauds |
| **Windows** | W1: fit days 1–40, score 41–60. W2: 1–60, 61–80. W3: 1–80, 81–100 |
| **Reviews** | 564, 609 and 675: 1,848 in total, 1% of each day |
| **Full** | All fitting days |
| **Late** | Last 28 fitting days removed, inputs and labels. A sensitivity test, not a real reporting delay |
| **Never used** | The complete raw file, development validation, the final period, masked C and D columns |

## 3. Inputs

38 each, built by the committed M3c-1 code.

**Shared by N3 and L5 (37):**

- **Categories (10):** `ProductCD`, `card2`, `card3`, `card4`, `card5`, `card6`, `addr1`, `addr2`, `P_emaildomain`, `R_emaildomain`
- **Numbers (27):** `TransactionAmt`, `card1_prior_count`, `card1_prior_mean_amount`, `proxy_prior_count`, `proxy_prior_mean_amount`, `k_count_1h`, `k_count_24h`, `k_count_7d`, `p_count_1h`, `p_count_24h`, `p_count_7d`, `k_amount_sum_24h`, `k_amount_sum_7d`, `k_seconds_since_last`, `p_seconds_since_last`, `k_amount_ratio`, `k_amount_distance`, `k_same_amount_24h`, `k_same_amount_7d`, `amount_decimal_part`, `k_new_payer_domain`, `cards_new_region`, `k_new_product`, `k_speed_up`, `k_payer_domains_7d`, `cards_regions_7d`, `same_charge_cards_24h`

| | N3 | L5 |
|---|---|---|
| **Adds** | `relative_hour` (number) | `card1` (category) |
| **Setup hash, full** | `56489a0878386536` | `f48c6f52ac9029bb` |
| **Setup hash, late** | `45f03741e28db36e` | `f1b0c20e37070daa` |

- **Category codes** are learned from the allowed fitting rows only. Missing and unseen values keep their own codes.
- **Numbers** are float32. Missing numbers stay missing.
- **N2** is not given to CatBoost. It stays an eligible LightGBM candidate and is reported beside every result.

## 4. CatBoost settings

One setting, no search. The values are fixed in [worker.py](../../../experiments/catboost_lab/worker.py). Each is read back from the model and a difference stops the run.

| Setting | Value |
|---|---|
| Package | CatBoost 1.2.10, CPU, 4 threads |
| Loss, boosting, tree shape | `Logloss`, `Plain`, `SymmetricTree` |
| Depth, learning rate, L2 | 6, 0.07, 3 |
| `random_strength`, `rsm`, `border_count`, `model_size_reg` | 1, 1, 254, 0.5 |
| `boost_from_average` | `False` |
| Order | `has_time=True`, sorted by time. The CatBoost process refuses unsorted rows or a shared second |
| One-hot | Categories with up to 10 values |
| Other categories | `Borders` fraud rate, priors 0, 0.5 and 1, for single categories and pairs (`max_ctr_complexity=2`) |
| Missing numbers | `nan_mode=Min` |
| **Unsampled fits** | `bootstrap_type=No`, seed 20261126 |
| **Sampled fits** | `Bernoulli`, 90%, new sample for each tree, seeds 20261126 to 20261130 |
| Evaluation set | Never passed |

**Ranking:** raw score, highest first. Ties go by the project's existing rule. Each day's review count is fixed in advance.

## 5. Tree count

Chosen separately for every input set, window and condition: 2 × 3 × 2 = **12 choices, 12 fits**.

1. Take the fitting rows this window and condition may use. In late fits the removed 28 days are gone from here too.
2. Cut at 80% of the rows in time order. A second is never split.
3. Fit 1,000 trees on the earlier part, one payment per second, unsampled, seed 20261126.
4. Score every payment in the later part at 200, 400, 600, 800 and 1,000 trees, outside CatBoost.
5. Highest average precision wins. On a tie, fewer trees.
6. Fit again on all allowed rows, one per second, with that count.

| Window | Full: cut falls on day | Late: cut falls on day | Frauds in the later part, full / late |
|---|---:|---:|---:|
| W1 | 30 | 10 | 1,231 / 224 |
| W2 | 45 | 25 | 1,877 / 876 |
| W3 | 62 | 39 | 2,406 / 1,659 |

- **No leak between windows:** W2's fitting days include W1's scoring days, as in all earlier work. A count is therefore never shared or averaged across windows, and no W1, W2 or W3 score is read here.
- The same count is reused for the five sampled fits.
- If 1,000 wins, keep it. The range is not extended.
- **Weak spot:** late W1 has only 224 frauds to choose with.
- **Advantage to CatBoost:** LightGBM keeps its fixed 626 trees. The report must say so.

## 6. Stages and fits

| Stage | Fits | Runs if |
|---|---:|---|
| **1a.** Tree counts | 12 | Owner approval |
| **1b.** Main fits: 2 sets × 3 windows × 2 conditions | 12 | 1a completes |
| **1c.** Same-second check: keep the largest ID instead, W3 full, both sets | 2 | |
| **2.** Five seeds × 3 windows × 2 conditions, **one input set only** | 30 | The gate in section 8 |
| **Planned most** | **56** | |
| Identical retries | 2 | Only after a recorded failure |
| **Hard stop** | **58** | |

- **1c:** if the frauds found change by more than 13 (2 points of 675 reviews) for a set, that set stops.
- **If both sets pass the gate,** the one with the larger late gain over its own LightGBM twin goes on. On a tie, the larger full-label gain, then L5. The other is reported as not finished. It is not rejected.
- This choice makes the chosen set's stage 1 result look slightly too good. Stage 2 decides.

## 7. Comparators, fixed now

Saved M3c-1 results on identical payments, days and reviews. No LightGBM model is trained again.

| CatBoost on | Decides against | Also reported against |
|---|---|---|
| N3 inputs | **LightGBM N3** | N2, L5, A0 |
| L5 inputs | **LightGBM L5** | N2, N3, A0 |

| Frauds found, full / late | Unsampled run | Mean of five sampled seeds |
|---|---:|---:|
| A0 | 1,002 / 535 | 992.6 / 530.8 |
| N3 | 1,075 / 647 | 1,067.2 / 666.6 |
| L5 | 1,124 / 648 | 1,110.6 / 651.6 |
| N2 | 1,100 / 681 | 1,120.0 / 656.2 |

- Unsampled is compared only with unsampled, sampled only with sampled.
- **Seeds are not matched pairs.** The same seed number picks different rows in the two libraries. "Seeds won" is a consistency count.
- **A twin can be weak.** If CatBoost beats its twin but not the best LightGBM mean in the same condition, the report must say so in its first paragraph.

## 8. Rules

**Gate after stage 1 (screening, unsampled runs).** All must hold:

| Rule | N3 needs | L5 needs |
|---|---:|---:|
| Rules 1, 2, 3, 5 and 6 against A0 | full ≥ 1,058 | full ≥ 1,058 |
| At least 19 more than its twin, late | ≥ 666 | ≥ 667 |
| At most 19 fewer than its twin, full | ≥ 1,056 | ≥ 1,105 |

The late 95% interval against the twin is reported at this stage but does not decide.

**Final decision after stage 2.** All must hold:

| Rule | Evidence |
|---|---|
| **1.** At least 56 more than A0, full | Unsampled |
| **2.** 95% interval against A0 above zero, full | Unsampled |
| **3.** No window loses more than 2 points to A0 | Unsampled |
| **4.** Gain over A0 with full labels for all five seeds | Sampled, same seed number |
| **5.** Gain over A0, late | Unsampled |
| **6.** Mean average precision falls by at most 0.01 | Unsampled |
| **C1.** At least 19 above its twin, late | Five-seed mean: N3 ≥ 685.6, L5 ≥ 670.6 |
| **C2.** 95% interval of C1 above zero | Five-seed mean by day |
| **C3.** Ahead of its twin, late, for at least 4 of 5 seed numbers | Sampled |
| **C4.** At most 19 below its twin, full | Five-seed mean: N3 ≥ 1,048.2, L5 ≥ 1,091.6 |

- Rules 1 to 6 are unchanged from M2. C1 to C4 are the extra price of a second library. 19 is 1 point of 1,848 reviews: an engineering choice, not a statistical threshold.
- **Passing means "worth taking to M4 beside LightGBM".** It is not a promotion and names no winner.

**Uncertainty:** average the five seeds for each day first, then resample whole days inside the comparison: 2,000 draws, seed 20261126. Sensitivity: 3, 7 and 14-day blocks inside each window. If C2 holds for single days but fails for 7-day blocks, the report calls the gain fragile.

**Reported, not deciding:**

- first observed positives, unseen `card1`, product C and missing region
- share of found frauds on cards with an earlier known fraud, at 0 and 28 days' delay, with the [definition](SAFETY_REPORT.md#8-the-95-figure-explained) stated
- each window, and the total with one window left out
- model size, fitting and scoring time
- whether exact explanations still work. A category pair shares its credit between two inputs.

## 9. Limits and how they are enforced

| Limit | Value | Enforced by |
|---|---|---|
| Fits | 58, retries included | A ledger on disk, written **before** each fit starts. Tested |
| Total time | 4 hours | A fit starts only if a full 15 minutes is left. Tested |
| One fit | 15 minutes, process start to finish | The process and its children are killed. Tested |
| Memory | 6 GB: 5 for CatBoost, 1 for the project process | Windows stops CatBoost and its children at 5 GB. Tested. The project process is checked between fits; it peaked at 0.88 GB in M3c-1 |
| Disk | 3 GB new, start with 8 GB free on D: | Checked before start |
| Fits at once | 1 | |

- **The first project fit counts.** There is no free trial.
- **Early stop:** before stage 2, take the real time of the chosen set's six main fits × 5 × 1.2. If that does not fit in the time left, stop and ask. Nothing is dropped to make it fit.
- **Interruption:** an unfinished fit counts as one fit and a full 15 minutes.
- **Failure:** record it, find the cause, and repeat only the identical fit, once. A second failure of the same fit, or a third failure in all, stops the run.

## 10. Evidence kept for every fit

Privately, not in Git: scores, model, settings read back, time and peak memory. Each is recorded with hashes of the setup, input data, fitting IDs, scoring IDs, scores, model, code and package list.

**Still to build before the first fit:** the M3c-2B run script that applies this page, seals results and resumes safely. It will be tested on made-up data and committed together with the change that unlocks project data in `worker.py`.

## 11. Stop for good if

- a safety test fails
- no input set passes the gate
- a limit is reached
- the same-second check stops both sets

**Then there is no second setting, extra seed, new input set or other library.** LightGBM goes to M4.

## 12. Is this worth doing?

| For | Against |
|---|---|
| Tests one open idea: fraud rates per category and per category pair | LightGBM already has five setups that pass all six rules |
| One setting, at most 58 fits, roughly 1 to 2.5 hours if real data behaves like the made-up data | These 60 days have been used many times, so another "best" is likely to look too good |
| Settles the algorithm question before M4 | CatBoost leans on past labels. Our weak point is missing recent labels |
| | It adds a second library and drops 3% to 4% of fitting payments |

**Recommendation:** run it once if the owner accepts section 1. Otherwise stop here and choose a LightGBM candidate. **Skipping it is also reasonable.**
