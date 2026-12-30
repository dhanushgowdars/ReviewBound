# M3a protocol

**Written and committed before any M3a model was trained,** 23 December 2026. Plan `m3-plan-v2`, hash `8f304c1dcc1a34cfa74d0ad9ed95df8c68b3469f33f74412930488e646375a52`.

**Question:** with the same 16 inputs, does the encoding or the tree count change how many frauds a 1% review budget finds?

All results are development evidence. M4 is a controlled confirmation, and T6 is the only independent test.

## Configurations

| Name | Runner ID | Encoding | Trees | Setup hash |
|---|---|---|---|---|
| **A0** | A0 | `one_hot` | 626, fixed | `33d05f16f4a690dd` |
| **A1** | C1 | `one_hot` | Chosen inside the fitting days | `8dffb76b38772ee0` |
| **A2** | B1 | `native` | 626, fixed | `c8ebbe321a10dbe9` |
| **A3** | C2 | `native` | Chosen inside the fitting days | `3252b80ab6507bc1` |
| **A4** | B2 | `native_grouped` | 626, fixed | `9c1c16a226e10a85` |
| **A5** | C3 | `native_grouped` | Chosen inside the fitting days | `6d9eccd4fd357fde` |

**The same for all six:** 31 leaves, depth 8, learning rate 0.07, at least 100 rows per leaf, no sampling, no class weights, seed 20261126, 4 threads, deterministic mode.

- **A0 is the historical baseline.** It repeats the released settings.
- **A1 is the matched baseline.** It has the released inputs and encoding, but its tree count is chosen as fairly as the challengers'.

## Hypotheses

1. **Encoding (A2, A4 against A0; A3, A5 against A1).** One-hot turns `card1` into thousands of columns, most too rare to use. Categories should find more.
2. **Tree count (A1 against A0, A3 against A2, A5 against A4).** 626 may be too many or too few in each window.
3. **Rare grouping (A4 against A2, A5 against A3).** Rare card values may add noise.

## Data

Only `data/processed/m2-training-only/`: 354,324 payments, 11,988 frauds.

| Window | Fit | Inner fit, then stop | Score | Reviews |
|---|---|---|---|---:|
| W1 | Days 1–40 | First 80% of fitting rows, then last 20% | Days 41–60 | 564 |
| W2 | Days 1–60 | Same | Days 61–80 | 609 |
| W3 | Days 1–80 | Same | Days 81–100 | 675 |

The inner split never divides one second. Scoring days do not overlap, so the 1,848 reviews are 1,848 different payments. Fitting days do overlap between windows.

## Choosing the tree count (A1, A3, A5)

1. Learn the encoding and fit on the inner fitting rows, up to 2,000 trees.
2. Stop after 100 trees without a better average precision on the inner stopping rows. Keep the best count.
3. Learn the encoding again and refit on **all** fitting rows with that count.

This is the method that chose 626 for the released model. Scoring labels are never given to a trainer.

## Measures

- **Main:** frauds found in `floor(1% × daily volume)` reviews per complete day. Order: score high to low, then time, then transaction ID. Days with no slot count as zero.
- **Also:** the same at 0.5%, 2% and 5%, precision, recall, average precision, false positives, missed frauds, and days won, lost and tied.
- **Uncertainty:** whole days resampled together, 2,000 draws, seed 20261126, 95% interval. The same windows compare several setups, so an interval above zero is **not** independent proof.

## Rules fixed now

**Reproduction.** A0 must find 331, 400 and 271 in 564, 609 and 675 reviews. The saved fingerprints of every score and queue are compared too. If the counts differ, the run stops before A1.

**M3b anchor.** A setup qualifies if, against **both** A0 and A1, it:
- finds more frauds in total,
- is not worse in at least two of three windows, and
- loses no more than 2 precision points in any window.

The most frauds found wins. Ties go to higher average precision, then the earlier name. If nothing qualifies, A0 stays. The owner makes the final choice.

**No promotion.** M3a cannot replace the released model.

**Analysis planned now:**
- queue overlap with A0
- days won and lost, and how much of the gain the best five days give
- `card1` seen or unseen, common or rare (under 100 fitting rows)
- first payment for `card1` or for the card and email proxy, or not
- product, amount band, missing region, missing payer email

## Differences that native categories force

| | One-hot | Native |
|---|---|---|
| Missing number | Median plus a missing flag | Stays missing |
| Number scale | Standardised | Unchanged, 32-bit |
| Splits on categories | One value at a time | Groups of values, with LightGBM's default smoothing |

So the encoding effect includes all three. This plan cannot separate them.

## Limits and failures

- One fit at a time. The runner stops before a new setup after 4 hours of machine time.
- A failed fit is recorded and stops the run. The same command continues it.
- Results are never overwritten. Scores and models stay in `artifacts/experiments/`, which Git ignores.
- **Any later change must be listed here with its reason.**

## Known bias

626 was chosen on days 80 to 101, which overlap W3. A0, A2 and A4 therefore have a small unfair advantage in W3.

## Changes made to the M2 plan before training

| Change | Why |
|---|---|
| The seed check now uses 90% row sampling for every tree, on both models | Owner decision |
| The anchor rule also compares with A1 | Owner asked for a matched baseline |
| Runs can stop after stage C | M3a covers only this grid |
| Scores, models, time and memory are saved for each fit | Needed for the analysis |

## Changes after training started

**The design, runs and rules did not change.** Two descriptive checks were added after the results were seen, to explain them. They decide nothing:

- reviews spent, not only frauds found, in each slice
- how much each setup relies on `card1` values that had a fraud in the fitting days, and what happened on day 58, the worst day
