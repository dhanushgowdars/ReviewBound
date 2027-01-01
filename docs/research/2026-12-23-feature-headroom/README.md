# Feature headroom: origin of the 86.7% and 96.6% figures

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](../../ML_RESEARCH_SUMMARY.md).

**Status:** exploratory evidence for P-009. **Not** a ReviewBound performance result, and not to be quoted as one.

## Summary

Both figures are precision at a 1% daily budget, from two exploratory experiments run on 23 December 2026 at about 00:35 to 00:39 IST (22 December, 19:05 to 19:09 UTC). They used **training-period rows only**. The objective was to find out whether the excluded columns carry useful signal.

| Trained on | Tested on | Reviews | Current inputs | With added columns |
| --- | --- | ---: | ---: | ---: |
| Days 1 to 80 | Days 81 to 100 | 675 | 315 found, 46.7% | 585 found, **86.7%** |
| Days 1 to 60 | Days 61 to 80 | 609 | 446 found, 73.2% | 588 found, **96.6%** |

## Conditions

- **Data:** 353,716 rows, days 1 to 100. Reading stopped at `TransactionDT` 8,726,400, before the training period ends at 8,745,772. No validation or final-test row or label was read.
- **Budget:** `floor(1%)` of each day, highest score first.
- **Model:** LightGBM 4.6.0, 400 trees, 31 leaves, depth 8, learning rate 0.07, seed 20261126. This is **not** the frozen 626-tree model or its preprocessor.
- **Current inputs (16):** the 12 permitted fields and 4 history features.
- **Added columns (41):** `C1`–`C14`, `D1`–`D15`, `dist1`–`dist2`, `M1`–`M9` and hour of day.

## Contribution by column group

| Inputs | Days 81–100 | Days 61–80 |
| --- | ---: | ---: |
| Current | 46.7% | 73.2% |
| Current plus `M` | 46.8% | 66.0% |
| Current plus `D` | 65.8% | 78.8% |
| Current plus `C` | 81.6% | 91.8% |
| Amount, product, `C`, `D`, `dist` and `M` only | 82.5% | 88.5% |
| Everything | 86.7% | 96.6% |

The `C` columns carry most of the gain.

## Validity limits

1. **A preparation flaw in the 61–80 test.** Category codes were built from days 1 to 80 before the split was moved to day 60. The model could therefore tell apart category values first seen in the test days. No labels leaked. The effect is probably small, but it was not measured. It affects the 96.6% figure and its 73.2% comparison, not the 86.7% figure.
2. **The middle rows of the table are not exactly comparable.** "Current" and "Everything" declared category columns to LightGBM. The other rows did not.
3. **Only two test windows, with no uncertainty intervals.**
4. **No gap for late labels.** Real fraud labels arrive weeks later. Here, training ran right up to the test period.
5. **The meaning of `C`, `D` and `M` is masked.** `FEATURE_CONTRACT.md` excludes them until their meaning and availability at decision time are shown. If any is filled in after the payment, the gain is not real.
6. **The two windows differ a lot.** The current inputs alone move from 73.2% to 46.7%, so neither window predicts the later period.

## Files

- [`headroom.py`](headroom.py): current inputs against everything, days 81–100.
- [`ablate.py`](ablate.py): column groups. Argument `0` tests days 81–100, `1` tests days 61–80.
- [`original-output.txt`](original-output.txt): the printed results.

Both scripts are unedited copies and are kept as evidence, not as project code.

## Follow-up

**Update:** the project owner moved this work forward. The follow-up is [the M1 audit](../model-improvement-audit/M1_MODEL_AUDIT.md#7-the-867-and-966-experiments). Original text:

After T5, write a separate model-improvement proposal that fixes these flaws, settles the feature contract first and uses the project's own evaluation code. See P-009 in [PROPOSALS.md](../../PROPOSALS.md).
