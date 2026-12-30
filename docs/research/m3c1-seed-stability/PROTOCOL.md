# M3c-1 protocol

**Committed before any M3c-1 training.** Earlier results were already known, and the same three windows are used again. Everything here is exploratory.

**List hash:** `a0d2528276851b26083f99ab6ec415cc3cd561134bfc80afc218c1783aad4234`. Code: [`experiments/m3c1.py`](../../../experiments/m3c1.py). Run name: `m3c1`.

## Setups

| Setup | Encoding | Inputs | Can be recommended? |
|---|---|---|---|
| **A0** | One-hot, as released | The 16 original inputs | It is the baseline |
| **A2** | Native categories | The same 16 | Yes |
| **B4** | Native | A2 + sharing (3) = 19 | Yes |
| **L5** | Native | A2 + velocity (10), amount (5), change (4), sharing (3) = 38 | Yes |
| **N2** | Native | L5 + time (1) = 39 | Yes |
| **N3** | Native | N2 without raw `card1` = 38 | Yes |
| **P1** | Native | N2 without raw `card1` and `card2` = 37 | **No, reference only.** It already failed rules 1 and 2. |

The 16 inputs are the payment amount, `ProductCD`, `card1` to `card6`, `addr1`, `addr2`, both email domains and four history inputs. The 23 behaviour inputs are listed in [the M2 reference](../m2-feature-engineering/FEATURE_REFERENCE.md).

## Runs: 7 × 5 × 2 × 3 = 210 fits

- **Seeds:** 20261126, 20261127, 20261128, 20261129 and 20261130.
- **Labels:** *full* uses every fitting day. *Late* removes the last 28 fitting days. Removed rows are never turned into negatives.
- **Windows:** fit on days 1–40, 1–60 and 1–80. Score days 41–60, 61–80 and 81–100.
- **Reviews:** `floor(1%)` of each day's payments, 1,848 in total. Ties: earlier time, then smaller ID. Other budgets: 0.5%, 2% and 5%.
- **Data:** the training-only file, 354,324 payments and 11,988 frauds.

**Settings:** LightGBM 4.6.0, 626 trees, 31 leaves, depth 8, rate 0.07, at least 100 rows per leaf, no L1 or L2, all columns, 4 threads. The only change from the earlier runs is **90% row sampling for every tree**: `bagging_fraction=0.9`, `bagging_freq=1`. The seed sets the model, bagging, data, feature and drop seeds.

**Sampling is checked inside every trained model.** The runner stops if the sampling, seeds or any setting above differ, or if the number of sampled rows does not change from tree to tree. A test shows that one seed samples the same rows whatever the inputs. The run records a fingerprint for each model so this can be confirmed on the real ones.

## What each result means

These fits show how much a setup moves when its training rows change slightly. **They do not replace the unsampled results, and five seeds are not five datasets.**

## Promotion rules

Unchanged. All against A0.

| Rule | Decided by |
|---|---|
| 1. At least 56 more frauds (3 points) | Unsampled, full labels |
| 2. Lower end of the whole-day interval above zero | Unsampled, full labels |
| 3. No window loses more than 2 points | Unsampled, full labels |
| 4. More frauds than A0 for **all five** seeds. A tie fails. | **This run, full labels** |
| 5. More frauds than A0 with late labels | Unsampled, late labels |
| 6. Average precision falls by at most 0.01 | Unsampled, full labels |

Late-label seed gains are also reported. They decide no rule.

## Choosing between setups that pass all six

1. **Order:** the mean number of frauds found with late labels, over five seeds. Highest first.
2. **Level with the leader:** the 95% interval of the seed-averaged difference includes zero. Then we say the data cannot separate them.
3. **Shortlist for M3c-2:** the leader, plus every level setup that beats the leader on mean full-label frauds or mean first frauds.
4. If none passes, A0 stays.

Nothing is promoted in M3c-1.

## Questions fixed now

| Question | Answer is yes if |
|---|---|
| Is N2's late-label lead stable? | N2 beats A2 **and** L5 in at least 4 of 5 seeds |
| Is N2's W2 result (255, late) reproduced? | Its mean over seeds in W2 is nearer 255 than A2's 217, and it beats A2 in W2 in at least 4 seeds |
| Is P1's late-label lead (710) stable? | P1 beats N2 **and** N3 in at least 4 of 5 seeds |
| Does a gain depend on one window? | It is no longer above zero when that window is left out |

## Uncertainty

- **Days:** average the daily differences over the five seeds first, then resample whole days (2,000 draws, seed 20261126). Each payment counts once, not five times.
- **Blocks:** the same with 3, 7 and 14-day blocks inside each window, for setups against A0, A2 and N2.
- **Seeds:** mean, standard deviation, lowest, highest and median. Reported apart from day variation.
- **Leave one window out:** arithmetic on finished results. Descriptive only.

## Limits and failures

- One fit at a time, and at most 4 hours.
- A failed fit is recorded and its cause found. Only the identical setup is tried again.
- Finished setups are sealed with hashes. A resumed run reuses them after checking.
- No setup, seed, rule or question is added after results are seen.

## Changes after training started

None.
