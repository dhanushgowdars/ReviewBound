# Experiment plan

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](../../ML_RESEARCH_SUMMARY.md).

Part of [the M1 audit](M1_MODEL_AUDIT.md). **No experiment had been run when this plan was written.** The rules were fixed first so that results could not change them. **M2 replaced the experiment table below** with [a new matrix](../m2-feature-engineering/EXPERIMENT_MATRIX.md), which lists each change.

## Data windows

| Window | Train | Test | Reviews at 1% | Current model finds |
|---|---|---|---:|---:|
| W1 | Days 1–40 | 41–60 | 564 | 331 (58.7%) |
| W2 | Days 1–60 | 61–80 | 609 | 400 (65.7%) |
| W3 | Days 1–80 | 81–100 | 675 | 271 (40.1%) |
| **All three** | | 60 days | **1,848** | **1,002 (54.2%)** |
| Checkpoint | Full training period | 102–140 | 1,143 | 542 (47.4%) |
| Final | | 142–181 | Closed | Closed until T6 |

Windows grow over time, which matches how the final model is trained. Every fill, category and frequency is learned again inside each window.

**Limitation:** these windows were used in earlier work, so they are development data. They are not independent proof.

## Experiments

Run in order. Each step starts from the best kept setup, called "the leader".

| ID | Change | Settings | Keep when |
|---|---|---:|---|
| **X0** | Nothing. Frozen settings and existing code. | 1 | Finds exactly 331, 400 and 271. **Otherwise stop.** |
| **X1** | Same 16 inputs, no scaling, missing values left as they are. (a) LightGBM categories. (b) Categories for small fields; `card1`, `card2` and `addr1` as numbers plus training frequency. | 2 | Family rule |
| **X2** | Add A, inputs 1–10 | 1 | Family rule |
| **X3** | Add B, inputs 11–15 | 1 | Family rule |
| **X4** | Add C and D, inputs 16–22 | 1 | Family rule |
| **X5** | Add E, input 23 | 1 | Family rule |
| **X6** | All kept families, then remove each in turn, including the four old history inputs | 5 | Drop any family whose removal does not hurt |
| **X7** | Small search on the X6 leader | 12 | Final rule |
| **X8** | CatBoost, same inputs, default settings apart from trees and depth | 1 | Must beat the leader by the final rule |
| **X9** | LightGBM ranking objective, one group per day. Optional. Check its limit on group size first. | 1 | Same as X8 |
| **R1–R3** | Research only: leader plus `D1`–`D3`, plus `C`, plus both | 3 | **Cannot be adopted without a new owner decision** |

**X7 limits:** leaves 15, 31 or 63; learning rate .03–.10; minimum leaf rows 50–400; feature share .6–1.0; row share .7–1.0; L2 0–20. Twelve random draws from a fixed seed. Tree count is the middle of the three windows' best counts, up to 1,000, then fixed.

## Decision rules

**Main measure:** fraud payments found at `floor(1%)` per day over all 60 test days. Reviews are the same for every model, so this equals precision and recall in different units.

**Family rule (X1–X5):** keep when the total is higher **and** at least two of three windows are not worse. The threshold is deliberately low: it only decides what goes forward.

**Final rule,** for replacing the current model. All must hold:

1. At least **3 precision points** more overall, which is about 55 more payments out of 1,848.
2. The paired 95% interval for extra payments is above zero, resampling whole days, 2,000 draws, seed 20261126.
3. No window loses more than 2 points.
4. Five seeds (20261126 to 20261130) all gain overall.
5. The gain is still positive when the last 28 days of training are removed.
6. Average precision is not lower by more than .01.

**Basis for the 3-point threshold.** Smaller gains do not justify new features, a rebuilt replay and a new Policy Lab release. Similar comparisons had a half-width near 4 points on this many days, so rule 2 may need more than 3. Closely related models usually vary less.

**M4 checkpoint, once:**

- Choose one finalist and write down its hashes. Then open validation once.
- It must beat the current model with a paired interval above zero.
- It must also pass the limits in D-008: precision interval above 40%, and false positives per 1,000 below 6.
- If it fails, **keep the current model**. Do not return to tuning.
- If `C` or `D` is approved, it replaces the finalist. It is not a second try.

**Keep the current LightGBM when** X0 fails, no candidate passes the final rule, the finalist fails the checkpoint, reasons no longer add up, or the stop date arrives.

## Protection against selection effects

- About 28 setups are tried. The best of many looks better than it is.
- Every setup is logged, including failures, with a reason.
- For the finalist, also report an interval that compares it with *all* tried setups at once.
- Validation has already been used for eight models, four budgets and the policy choice. The report must say so.
- Nothing is chosen from published scores for the last part of this dataset.

## Other measures, reported but not used to choose

| Measure | Why |
|---|---|
| Average precision: the area under the precision-recall steps over all scores | Quality beyond the queue |
| Results at 0.5%, 2% and 5% | Whether the gain holds at other budgets |
| False positives, missed payments, false positives per 1,000 | Reviewer workload |
| Daily precision, days better and worse | Stability |
| By product, amount, history and identity presence | Which groups gain and which lose. Product W and identity-missing rows matter most. |
| Different K keys among found payments | Separates many frauds from one card counted many times |
| Gap of 0, 14 and 28 days before the test window | Effect of late labels |

## Leakage controls

| Control | Check |
|---|---|
| Training-only extract | Built by time alone, stops at the training cut, hash recorded. The runner refuses any other file. |
| Time order | Change a future row: earlier features stay identical |
| Labels | Change any label: all features stay identical |
| Same second | Reorder or change a same-second row: no effect |
| Missing keys | Two rows with a missing key share nothing |
| Batch and step by step | Exactly equal values |
| Window fitting | A category seen only in the test window has no code |
| Final period | No code path accepts a time after the training cut until M4, or after day 140 in M4 |

## Reasons, missing data and reproducibility

- Contributions must add up to the raw score within 0.00000001, as today.
- Compare the top three reasons across five seeds. Report how often they agree.
- Blank each optional field in turn and record the loss.
- Run the finalist twice. The model file and score digest must match.
- Record the code commit, data hash, feature version, settings, seed, library versions, time and memory for every run.

## Compute limit

| Work | Fits | Estimate |
|---|---:|---|
| X0–X7, X9, R1–R3 | about 85 | 15–25 min |
| Seeds and label gaps | about 30 | 5–10 min |
| CatBoost | 9 | 20–60 min, unmeasured |
| Features and bootstraps | | 10–15 min |

One job at a time, 4 threads, output on D:. **Stop and report after 4 hours of machine time.** CatBoost goes in a separate environment, so the project's pinned packages do not change until a model is chosen.

## Milestones

| Milestone | Work | Ends with |
|---|---|---|
| **M2** | Contract amendment, training-only file, 23 features, tests, runner. No training. | Owner review |
| **M3** | X0 to X9 and R1 to R3 | Full log and one proposed finalist, or none |
| **M4** | One validation checkpoint, frozen files, owner's model decision | Decision recorded by the owner |
| **B1** | Only if the model changes: loader, replay, reasons, Policy Lab release | Old and new both readable |

The exact M2 scope is in [the audit, section 18](M1_MODEL_AUDIT.md#18-exact-proposed-m2-scope).
