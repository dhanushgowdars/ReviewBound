# M4A report: research closure and selection of one candidate

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](../../ML_RESEARCH_SUMMARY.md).
>
> **Later outcome.** N3 did not meet the predefined acceptance criteria in the subsequent held-out evaluation and was not adopted ([held-out report](../../results/final-test/S5_REPORT.md)).

24 December 2026, revised the same day after independent review. [Safety corrections](#10-safety-corrections-25-december-2026) added on 25 December. **No model was fitted on project data. Validation and the final period stayed closed. Nothing is promoted.**

**Update, 25 December 2026:** M4B was approved and run. N3 passed: [M4B report](M4B_REPORT.md). The text below is the state before that.

## 1. Summary

| Topic | Position |
|---|---|
| **Research** | Closed. CatBoost on project data and masked C/D columns are deferred and not authorised |
| **Candidate for one check** | **N3,** by the order the owner agreed in P-019 |
| **If the check fails** | A0, the released model, stays. No other candidate is tried |
| **P-010** | **Resolved.** The historical file is reproduced with its exact hash. The owner accepted the wording, recorded as D-011 |
| **M4B** | [Protocol](M4B_PROTOCOL.md) and runner ready for review. **Locked** until the owner approves |
| **Product support for N3** | Possible with the B1 work in section 6. The current code refuses N3, which is the safe behaviour |

**Changed by the review:** the first version of this report recommended L5. That used a tie-break written after the results were known. It is withdrawn. See section 3.

## 2. Research closure

- **M3c-2A is accepted.** The first CatBoost protocol was rejected because it broke the same-second rule.
- **M3c-2B is deferred.** Fitting on one payment per second is not approved, and P-021 stays unauthorised.
- **CatBoost was never fitted on project data,** so its performance on this dataset is unknown.
- **M3c-3 is deferred.** Masked C and D columns stay unauthorised.
- **Kept:** the CatBoost environment, tests and documents. It is not a product dependency.
- **New algorithms or input families** need separate approval and strong evidence.

## 3. Which candidate?

**Full table: [evidence.md](evidence.md).** Short version, from 60 reused training days and 1,848 reviews:

| | A0 | A2 | B4 | L5 | N2 | **N3** |
|---|---:|---:|---:|---:|---:|---:|
| Inputs | 16 | 16 | 19 | 38 | 39 | **38** |
| Full, unsampled | 1,002 | 1,115 | 1,128 | 1,124 | 1,100 | **1,075** |
| Late, unsampled | 535 | 606 | 622 | 648 | 681 | **647** |
| Full, mean of 5 seeds | 992.6 | 1,110.8 | 1,113.6 | 1,110.6 | 1,120.0 | **1,067.2** |
| Late, mean of 5 seeds | 530.8 | 605.6 | 622.2 | 651.6 | 656.2 | **666.6** |
| First observed positives, full | 32.6 | 15.0 | 19.8 | 21.2 | 20.0 | **40.0** |
| First observed positives, late | 27.8 | 6.2 | 6.4 | 8.8 | 6.8 | **27.8** |
| Worst window against A0, any seed, points | – | +0.89 | +0.71 | −2.13 | −3.01 | **−1.06** |

"Late" means the last 28 fitting days were removed. It shows sensitivity to missing recent training data, not real reporting delays.

### The rule: P-019

**Proposed wording:** "Decide which case picks the model: labels at once, or 28 days late. Suggested: late labels decide, and full labels must not get worse than A0."

**Owner's decision, 23 December 2026:** "among setups that pass all six rules, the late-label result comes first."

| When | What was fixed |
|---|---|
| 23 December, 20:41 | P-019 proposed, commit `c368dd4` |
| 23 December, 21:26 | Agreed by the owner, commit `6bedf97` |
| 23 December, 21:59 | [M3c-1 protocol](../m3c1-seed-stability/PROTOCOL.md) committed before its results: order by mean frauds with late labels over five seeds, "**highest first**" |
| 23 December, 23:18 | Results reported: **N3 666.6**, N2 656.2, L5 651.6, B4 622.2, A2 605.6 |

The approval is recorded in `PROPOSALS.md`, from the owner's M3b-2 brief. `DECISIONS.md` has no entry for it.

**N3 is first, so there is no conflict.** It passes all six rules, and with full labels it beats A0 for all five seeds. Neither text gives a tie-break. The M3c-1 protocol only says to report that level setups cannot be separated.

### Strength of the evidence

- **N3's late lead is inconclusive:** −10 for N2 (−44 to +22) and −15 for L5 (−50 to +19). Not finding a difference does not prove they are equal.
- **N3 is clearly weaker with full labels:** 53 fewer frauds than N2 (−87 to −21) and 43 fewer than L5 (−77 to −11).
- **N3 finds more first observed positives:** 40 with full labels against 21 for L5 and 20 for N2. It spends 98 reviews on them, against 34 and 32.
- **N3 stayed inside the 2-point window limit for every sampled seed.** N2 and L5 each broke it once.
- **Dropping the raw `card1` value does not remove card history.** N3 still uses card counts and `card2`. 96% of the frauds it finds are on `card1` values with an earlier fraud, or 91% if labels take 28 days.

**The cost of choosing N3:** validation uses full labels, where N3 is weaker. Scaled from the research days, its gain would be about +45 (+1 to +89), so the chance of passing the main rule is about even. For L5 it would be about +75 (+33 to +118). These are rough estimates, and probably too high for both.

### Decision for each candidate

| Setup | Decision | Why |
|---|---|---|
| **N3** | **Nominated** | First in the agreed order, and the most first observed positives |
| **L5, N2** | Eligible, not tried | Cannot be separated from N3 on late labels, stronger with full labels, but not first in the agreed order |
| **A2, B4** | Eligible, not tried | Clearly behind N3 on late labels. Much simpler to build |
| **P1** | Reference only | Fails rules 1, 2 and 4 |

### Withdrawn: the first recommendation, L5

The first version added two steps after the late result: then the full result, then the fewest inputs. That gave L5. Both steps were written after the results were known, and the owner never approved them. The [calculation is retained](evidence.md#6-the-agreed-order-and-a-withdrawn-tie-break).

### Results on other data

A0's published validation result is 542 frauds in 1,143 reviews (47.4%). It covers different days and cannot be compared with the table above. No challenger has a validation result.

## 4. P-010: solved

**The historical file is reproduced byte for byte.** Run `python docs/research/m4-model-selection/p010.py`. It works on a copy in memory and writes nothing. Two separate processes gave the same output.

| | SHA-256 | Size |
|---|---|---:|
| **Recorded in D-009 and in the Phase 2 freeze** (commit `10c026b`) | `849525aaf44237bfc9dfb7045d182bb23d41d0540a6692b07cc553c2d3107e52` | – |
| **Reproduced historical bytes** | `849525aaf44237bfc9dfb7045d182bb23d41d0540a6692b07cc553c2d3107e52` | 449,336 |
| **Current file** | `e093cf2bd4ca0fdbac256d83928f58660438836e9ad94b9e81f7a3dbbbb92cce` | 449,571 |

**Exactly two edits are made:**

1. The last stored entry, `input_fields`, is taken out: 235 bytes.
2. The length of the block that held it is corrected. Two bytes of that number change.

**Cause:** commit `0b8bfb8` added `input_fields` to the code on 26 November. The original file was made before that. The reconstruction was made after it, on 2 December.

**Versions:** Python 3.14.7, scikit-learn 1.9.1, numpy 2.5.5, scipy 1.18.1, joblib 1.6.0, LightGBM 4.6.0.

### Effect of `input_fields`

The code uses it in one place: to pick and order the 16 inputs before transforming. When it is absent, the default is the same 16 names in the same order.

| Aspect | Result |
|---|---|
| **Order and choice of inputs** | Same. Reordered or extra keys make no difference |
| **Input checks** | Same. Text and infinite amounts are refused by both |
| **Missing or absent fields** | Same |
| **Unknown categories** | Same: all zeros |
| **Data type and output** | Same bytes, 12,967 columns, 64-bit numbers |
| **Model scores** | Same bytes from the released model |

This was tested on 505 generated payments, in three ways: current file with current code, reproduced bytes with current code, and **reproduced bytes with the original November code**.

### Levels of evidence

| Level | Status |
|---|---|
| **Same file as today's** | No. The two edits above explain the whole difference |
| **Historical bytes reproduced** | **Yes,** checked against the full recorded hash |
| **Same transformation and scores** | Yes, for the tested inputs, code and packages. Earlier evidence agrees: same scores and all 32 saved review lists |
| **Original physical file** | **Not recovered.** No copy exists in the project, the reconstruction folder or the backups |
| **Other package versions** | Not tested |

**Not separate evidence:** the `p2-t5-clean` folder seems to hold a copy, but it is a link to the current file.

### Wording for the owner to accept (P-023)

**Accepted on 25 December 2026, recorded as D-011.**

> The historical preprocessor serialization was reproduced byte-for-byte as verified against its recorded full SHA-256 fingerprint. The identified difference is the later-added `input_fields` metadata attribute. Transformation and prediction equivalence are supported within the tested inputs, code and dependency conditions. The original physical artifact was not recovered, and compatibility across untested runtime versions is not established.

**The checks support this wording.** One detail to keep beside it: removing the attribute also needs the block length corrected.

**Rule for later files:** record both the file hash and a fingerprint of the learned values, here `c48e447943b3d0a8680373a24ca056453db4cb6132f67e237eebb3d5bbb2f3c2`. Save new category codes as JSON and new models as LightGBM text. Never replace an identity silently.

## 5. Product support for N3

| Part | Current state | For N3 |
|---|---|---|
| **Existing 16 inputs** `core/features.py` | Released | **Unchanged.** N3 uses 15 of them, all but raw `card1` |
| **23 behaviour inputs,** `relative_hour` included | Research code only | **New product module** with the same strict time rule |
| **History while replaying** | Card totals only | **Extend:** also keep the last hour, day and week |
| **Preprocessor** | 12,000 one-hot columns | **New:** category codes from JSON |
| **Model loading** `api/model_runtime.py` | Fixed to A0's file names, hashes and versions | **New version-aware loader.** Keep A0's checks |
| **Scoring** | Probability from LightGBM | Same call, new input table |
| **Reasons** `core/explanations.py` | Expects one-hot column names | **Extend.** See below |
| **Saved case facts** | 12 payment fields as JSON | **Unchanged.** New inputs appear as reasons with their values |
| **Case wording** | Names for 16 inputs | **Add plain wording** for 23 |
| **Daily review list** `core/review_policy.py` | Released | **Unchanged** |
| **Database** | Stores versions and hashes as text | **No migration expected.** Confirm with a test |
| **Replay preparation** | Uses A0's loader | **Extend.** New replays only. Old ones keep A0 |
| **Policy Lab** builder, API and website | A0's name and hashes are fixed in code | **New release.** Needs a decision like D-009 |
| **Decisions, reveal, audit, Razorpay, synthetic demo** | Released | **Unchanged** |

**Raw `card1` stays in the saved case facts,** because history still needs it. It must not be shown as a reason, because N3 does not use the value itself. **`relative_hour`** comes from time since the dataset began, so the wording must not claim a real clock time.

L5 would need the same work.

### Reasons for native categories

- **LightGBM gives one exact contribution per input,** categories included, so `card2` is one number instead of many columns to add up.
- **They add up to the raw score, in log-odds.** They are not parts of a probability.
- **Today's code refuses these column names** instead of guessing.
- **The existing arithmetic works** once each column is mapped to its input.

Six tests on generated payments show this: [test_native_explanations.py](../../../tests/test_native_explanations.py).

**How to show them:** the input, its real value and its effect on the score. Show "not seen in training" for unknown values. Never show the internal code number, a cause or a label.

## 6. B1 work, only if M4B passes and the owner promotes N3

| Step | Work | Done when |
|---|---|---|
| **B1.1** | Amend the feature contract. Move the 23 inputs into the product. Leave raw `card1` out of the model | Batch, replay and research code give identical values. Same-second and future-payment tests pass |
| **B1.2** | Category codes in JSON and the model as text, with a manifest | Loading changes no score. Changed or missing files are refused |
| **B1.3** | Loader that knows both models | A0 works exactly as before. Mixing A0 and N3 parts is refused before loading |
| **B1.4** | Reasons and plain wording for 38 inputs | They add up on every selected case. Raw `card1` never appears as a reason. Unknown and missing values are tested |
| **B1.5** | New replay with N3 | Review list equals M4B's saved list. Old replays unchanged |
| **B1.6** | New Policy Lab release, API and website labels | A separate owner decision. Mixed evidence is refused |
| **B1.7** | Switch and fallback | A0 stays installed. One setting returns to it. Tested both ways |

A0 stays the current model until promotion is approved separately.

## 7. T6A: rehearse the final run without opening it

**Needs first:** the owner's model decision, P-010 wording, and B1.1 to B1.3 if N3 is promoted. If M4B fails, T6A uses A0.

| Step | Data | Checks |
|---|---|---|
| **1** | Generated payments | The whole command, including a failed check, an interruption and a second start |
| **2** | Research window W3, saved A0 and N3 scores | The command gives the recorded totals. No fitting |
| **3** | Generated file with fake "final" days | Labels cannot load before the hashes are frozen. Excluded days 141 and 182 are left out |
| **4** | Counts already published | 112,780 payments, 40 days, expected review count rule. No final row is read |

**Kept as they are:** 1% daily budget, D-008 limits, tie rule, 2,000 day draws with seed 20261126, one run, published pass or fail.

**The final run compares** the chosen model, A0 and the amount rule on the same payments and budget.

**T6B, the real final run, needs its own explicit approval.** Nothing for it was built here. The M4B runner cannot read past day 140.

## 8. Checks and limits

| Item | Status |
|---|---|
| **Fits on project data** | None |
| **Generated data** | M4B ran from start to finish at full size: 472,006 invented payments. 10 minutes, at most 1.3 GB, both fits and both scoring runs identical byte for byte |
| **Tests on 24 December** | 191 focused tests in 23 files pass, none skipped, 13 of them new for M4B. The full suite was not run again, because no application code changed. |
| **14 released files** | Unchanged |
| **Linux, PostgreSQL 17, GitHub CI** | Not run |
| **Artefacts outside Git** | 833 MB of M3c-1 models and scores, earlier research files, released models and data |
| **Website work** | Deferred. All 22 findings are retained |

**Protocol correction:** the first version checked the hash of the whole raw file, which would have read the final period. The revised version never does.

## 9. Decisions requested from the project owner

1. **M4B:** approve [the protocol](M4B_PROTOCOL.md) for N3: 2 fits, 2 N3 scoring runs, 1 A0 scoring run and one opening of validation labels?
2. **Data:** allow two reads of the original file, both stopping at the end of day 140? The second one reads the labels of days 102 to 140.
3. ~~Identity file.~~ **No longer needed.** It is not read. See section 10.
4. ~~P-023.~~ **Accepted,** recorded as D-011.

Later, only after a pass: promotion, the feature contract amendment and a new Policy Lab release.

## 10. Safety corrections, 25 December 2026

An independent review asked for six corrections before M4B may run. The candidate, settings, limits and number of runs did not change. **No model was fitted, no raw row was read and M4B stays locked.**

| Area | Found | Now |
|---|---|---|
| **1. Saved files** | **Gap.** Models and category codes were compared through their records only. A changed model file could reach the freeze | Every private file is hashed again at freeze, label opening and evaluation. Each score must belong to its model and payments |
| **2. Rules** | **Gap.** R4 accepted any one simpler model. Undefined draws were ignored | Exactly the seven named models. Same days, payments, frauds and reviews. A missing, invalid or undefined value gives no pass |
| **3. Raw file** | Reading stopped safely, but the page did not show why the first 472,006 rows are the right ones | The boundary is proved first from recorded evidence. Training rows must match before a later row is requested |
| **3. Identity file** | **Cannot be justified.** No record shows its order, so a final-period row could be read before the error is seen | **Not read.** The reader is stricter and tested, but the real plan does not use it |
| **4. Approved settings** | **Partly checked.** Versions had to be equal between stages, not equal to the approved ones | Exact versions, setup hash, five seeds, 4 threads, 38 inputs and finite values are enforced |
| **5. Limits** | **Missing.** The three limits were only written down | A Windows supervisor enforces them. No worker survives, even if the supervisor is killed |
| **6. Labels** | One opening after a committed freeze was already enforced. **Gap:** changed code was allowed after labels and only noted | Changed files, rules or code give no result. Labels are tied to one frozen record and to A0's recorded result |

**The seven simpler models and A0 pass the new day, payment and budget checks** on their published daily counts.

**Tests:** 33 M4B tests, 20 of them new, and 105 other experiment tests pass. All use generated payments, except checks of already published totals.

**Limits of this work:**

- **The full-size rehearsal was not repeated.** The fitting, scoring and rule calculations did not change. The first full-size run under the new supervisor would therefore be the real one. It took about 10 minutes before. Extraction and label opening now read the training part twice.
- **The memory limit counts reserved memory,** which is more than the memory in use. The packages alone reserve about 0.8 GB. A full-size fit was not measured this way.
- **A person with full control of the machine** could still change code and files together before the freeze. After it, the committed record shows any change.
