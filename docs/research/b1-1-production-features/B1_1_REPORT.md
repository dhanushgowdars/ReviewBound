# B1.1: the 38 N3 inputs in the product

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../../README.md).

25 December 2026. Branch `duet/b1-1-production-features`, from `main` at `df1f79f` (the D1 merge). Done by the cloud AI agent. **N3 is not active. A0 is unchanged and stays the current model.**

**Later status:** the local checks listed below as pending passed later, as recorded in the [progress record](../../PROGRESS.md).

Governed by [feature contract 2](../../FEATURE_CONTRACT_V2.md) (D-014). Defined by the [M4B protocol](../m4-model-selection/M4B_PROTOCOL.md#the-38-inputs) and the [feature reference](../m2-feature-engineering/FEATURE_REFERENCE.md). Neither was changed.

## 1. Result

- **New:** [`core/n3_features.py`](../../../core/n3_features.py) gives the 38 N3 inputs for each payment, step by step or as a batch, plus the 28 numeric inputs as the `float32` matrix the research encoder gave the model.
- **Tests:** [`tests/test_n3_features.py`](../../../tests/test_n3_features.py), 30 tests on invented payments: the 29 reviewed ones, unchanged, and one added at closure that pins the supported amount domain (section 11).
- **Not connected to anything yet.** No route, replay, score or screen uses it. B1.3 and B1.5 will.
- **No database migration.** The module stores nothing.
- **No new package.** It uses only what `requirements.txt` already pins.

## 2. How it works

The product does not compute any input itself. It runs the two calculators that made N3's training and scoring rows, the same pair [`experiments/table.py`](../../../experiments/table.py) ran in M4B:

| Inputs | Calculator | Why this one |
|---|---|---|
| 15 released: 5 numbers, 10 categories | `core.features.FeatureReplay` | A0's own calculator. Its file is already pinned by A0's runtime |
| 23 recent behaviour | `experiments.features.RecentBehaviour` | The research calculator N3 was trained and confirmed with |

**Why reuse and not copy:** contract rule 7 asks for identical values. A copy would be a second calculator that has to be proved equal forever. Both files are frozen by hash in the [M4B record](../m4-model-selection/m4b_frozen.json). `verify_sources()` refuses to go on if either file changes, and a test checks the module's hashes against that record.

The product then:

1. puts the 38 values in the frozen M4B order,
2. drops raw `card1`, which still groups earlier payments,
3. refuses any payment that carries the `isFraud` label, as the research table did,
4. stops a replay for good if one of the two calculators refuses a second, so the two can never fall out of step.

Categories come out as cleaned text. Their numeric codes come from N3's saved code table, which is B1.2. Nothing here invents a code, including the one for an unseen value.

## 3. The 38 inputs

In model order. Every name and position equals `n3.inputs` in the frozen M4B record, and a test checks it.

| # | Inputs | Source | Missing when |
|---|---|---|---|
| 1–5 | `TransactionAmt`, `card1_prior_count`, `card1_prior_mean_amount`, `proxy_prior_count`, `proxy_prior_mean_amount` | A0 calculator, unchanged | Amount missing; `card1` missing; any of `card1`, `addr1`, `P_emaildomain` missing. Means are missing with no earlier amount |
| 6–15 | `ProductCD`, `card2`, `card3`, `card4`, `card5`, `card6`, `addr1`, `addr2`, `P_emaildomain`, `R_emaildomain` | Payment's own fields, trimmed text | Blank or absent |
| 16–25 | `k_count_1h`, `k_count_24h`, `k_count_7d`, `p_count_1h`, `p_count_24h`, `p_count_7d`, `k_amount_sum_24h`, `k_amount_sum_7d`, `k_seconds_since_last`, `p_seconds_since_last` | Research calculator | As the feature reference says |
| 26–30 | `k_amount_ratio`, `k_amount_distance`, `k_same_amount_24h`, `k_same_amount_7d`, `amount_decimal_part` | Research calculator | As the feature reference says |
| 31–34 | `k_new_payer_domain`, `cards_new_region`, `k_new_product`, `k_speed_up` | Research calculator | As the feature reference says |
| 35–37 | `k_payer_domains_7d`, `cards_regions_7d`, `same_charge_cards_24h` | Research calculator | As the feature reference says |
| 38 | `relative_hour` | Research calculator | Never |

**Left out:** raw `card1`. **Never read:** payment ID and raw time as inputs, labels, analyst decisions, identity data, and the `C`, `D`, `M`, `V` and `dist` columns. Only `TransactionID`, `TransactionDT` and the 12 fields of feature contract 1 are looked at.

## 4. Contract compliance

| Rule of contract 2 | How it is met | Proof |
|---|---|---|
| **1.** Version 1 still governs A0 | `core/features.py`, `api/model_runtime.py` and `FEATURE_CONTRACT.md` are unchanged. A0's batch values are the same before and after N3 runs | `A0RegressionTests`, and every existing A0 test in the full suite |
| **2.** The 38 inputs of the M4B protocol, as the feature reference defines them | Same names and order as the frozen record. Values come from the same calculators | `test_the_38_inputs_are_the_frozen_n3_inputs_in_order`, `ParityTests` |
| **3.** Strictly earlier seconds; one second never affects itself; no label | Both calculators score a whole second against one snapshot, then add it. A label is refused. Other fields are never read | `TimeSafetyTests`, `LabelTests`, section 6 |
| **4.** Raw `card1` is not an input; it may group; never a reason | Not in the vector. Still part of the history keys | `test_raw_card1_groups_history_but_is_never_an_input`. **Reasons are B1.4** |
| **5.** `relative_hour` counts from the dataset start, not a clock | `floor(t / 3600) mod 24`, an integer, never missing. The module text says it is not a clock time | `test_relative_hour_is_a_dataset_cycle_and_never_missing`. **Display wording is B1.4 and T3a** |
| **6.** No new source column | Only the contract 1 fields, time and ID are read. Adding `C`, `D`, `M`, `V`, `dist` and identity fields changes nothing | `test_only_permitted_source_fields_are_read` |
| **7.** Batch, replay and research give identical values | Batch equals step-by-step replay. Product equals the research matrix byte for byte | `ParityTests`. **Real payments: local check, section 8** |

## 5. Synthetic parity

All on invented payments from [`tests/experiment_fixtures.py`](../../../tests/experiment_fixtures.py), with few cards and coarse times, so shared seconds and exact window edges happen often. A test checks that they do.

| Comparison | Size | Result |
|---|---|---|
| Product matrix against the research path (`build_table`, then the native encoder without `card1` and with all five families) | 6 sets of 160 payments, all 38 columns | **Identical bytes.** Numbers equal the `float32` research columns, and category text through the research code table gives the same codes |
| Released inputs against A0's `batch_features` | 10 sets of 140 payments | Identical |
| Behaviour inputs against `recent_behaviour` | 10 sets of 140 payments | Identical, same Python types |
| Behaviour inputs against the slow independent calculator in `tests/reference_recent_behaviour.py` | 46,000 values | Equal within 1e-12; missing matches missing exactly |
| Batch against step-by-step replay, with rows shuffled inside each second | 10 sets of 140 payments | Identical |
| Repeated runs, and fresh processes with three hash seeds | 200 payments | Identical bytes |

**This is not real-data parity.** It shows the product and research code agree on invented payments. Equality with the saved research values needs the private files, section 8.

## 6. Time safety and test sensitivity

The same four checks run against the product and against broken calculators:

- **Future:** payments at or after a second, removed or changed, change nothing before it.
- **Same second:** changing or removing one payment changes nothing for another payment in its second.
- **Order:** shuffling rows, and reversing IDs inside each second, changes nothing.
- **Labels and outcomes:** `isFraud` is refused or ignored. Analyst decision, outcome, score and chargeback fields change nothing.

Plus a window-edge check: a payment exactly 1 hour, 24 hours or 7 days earlier counts, one a second older does not, one in the same second does not.

**Six deliberately broken calculators, each caught:**

| Broken rule | Caught by |
|---|---|
| Counts payments in the same second | same second, window edge |
| Counts earlier IDs in the same second | same second, order, window edge |
| Counts future payments | future, same second, window edge |
| Reads the label | labels |
| Reads an analyst decision | labels |
| Leaves out a payment exactly one window ago | window edge |

**Ten changes to copies of the real code, each failing at least one test.** Run outside the repository on a throwaway copy; the repository was never changed.

| Change | Tests failed |
|---|---:|
| Raw `card1` kept as an input | 7 |
| Two inputs swapped | 3 |
| Label refusal removed | 1 |
| Results returned in time order, not input order | 1 (6 checks) |
| Behaviour values shifted by one row | 5 (16 checks) |
| Matrix kept as `float64` | 2 |
| Missing written as zero in the matrix | 2 |
| A replay that rejected a second stays usable | 1 |
| Research window edge made exclusive | 4 |
| A0 calculator lets a payment see its own second | 12 |

## 7. Differences between product and research

| Point | Detail |
|---|---|
| **Values** | None differ. The product runs the research calculators |
| **Outputs** | Research kept behaviour values in a `float32` table. The product returns the calculator's own values, and `numeric_matrix` gives the same `float32` columns the research encoder gave the model |
| **History start** | A value depends on every earlier payment the replay has seen. M4B replayed from the first payment of the training file. **B1.5 must replay from the same first payment**, or history inputs will differ from M4B's |
| **Amounts** | The research calculator refuses negative amounts, amounts with more than six decimals and text that is not a number. A0 accepts negative amounts. So the N3 product refuses some payments A0 accepts. Callers should pass the amount as the source text, as M4B did. A binary float such as `0.1 + 0.2` is refused. Traced to its source in section 11.2 |
| **Labels** | Only `isFraud` is refused by name, as in the research table. Every other field outside the 14 read is ignored |
| **Categories** | Cleaned text. Codes, including the code for an unseen value, come from N3's saved table in B1.2 |
| **M4B code record** | M4B recorded the hash of every file in `core/`, `pipeline/` and `experiments/`. A new file in `core/` means M4B's own identity check would now report a change at this commit. **The frozen record itself is unchanged, and M4B must not run again.** The exact commits are in section 11.3 |

Nothing in the contract was ambiguous enough to need a new definition.

## 8. Remaining local checks with private files

1. **Real-data parity (B1.1's own local check):** replay the M4B payments, from the training file's first row to day 140, through `batch_n3_features` and `numeric_matrix`. The 38 values must equal M4B's saved research rows exactly. Needs the private files. No label is needed.
2. **Full Windows run with private artifacts, still outstanding from D1:** `python scripts/run_tests.py`, where no skip is allowed. It is the only run that executes the 24 tests skipped in CI. It now also runs the 29 new tests.

## 9. Checks run

- `tests.test_n3_features`: 29 tests pass at `03d9c09`; 30 after closure.
- Full public suite before the change, at `df1f79f` plus the new untracked module, which nothing imported: 425 tests in 48 modules. 401 executed and passed, 24 authorized skips (20 private, 4 platform), 0 failures.
- Full public suite with B1.1: 454 tests in 49 modules. 430 executed and passed, 24 authorized skips (20 private, 4 platform), 0 failures, 0 unexpected skips.
- GitHub CI on the pull request: backend on PostgreSQL 17, and the frontend type check, unit tests, build and browser tests. The frontend was not changed.
- **At closure:** 455 tests in 49 modules. 431 executed and passed, 24 authorized skips (20 private, 4 platform), 0 failures, 0 unexpected skips. The ten code mutations were run again against the closure tree and each still fails at least one test.
- Python 3.14.7 (the `actions/python-versions` build CI uses) and PostgreSQL 16.16 here. GitHub CI is the PostgreSQL 17 and browser check.

## 10. B1.2 to B1.7: what they need from B1.1

| Step | Needs from B1.1 | Still to do |
|---|---|---|
| **B1.2** | `N3_INPUTS`, `CATEGORY_INPUTS` | Category codes as JSON and the model as text with a manifest. Map category text to codes, including unseen values |
| **B1.3** | `verify_sources`, `FEATURE_VERSION`, `numeric_matrix` | Loader that knows A0 and N3 and refuses mixed parts |
| **B1.4** | The 38 names; `card1` excluded | Reasons for 38 inputs. Never `card1`. `relative_hour` never shown as a clock time |
| **B1.5** | `N3FeatureReplay`, history start (section 7) | Replay with N3 from the first training payment. Review list equals M4B's |
| **B1.6** | Nothing new | Needs P-028 first |
| **B1.7** | Nothing new | Switch and way back. Activation is a separate approval |

Unchanged and still open: the 22 frontend findings, TB-1 to TB-5, the pending constraints file for transitive packages, P-027, P-028, N3 activation, T6A and T6B.

## 11. Closure review, 25 December 2026

The owner conditionally accepted B1.1 on 25 December 2026 and asked for three points to be resolved before merging.

### 11.1 History must start at the first training payment: a B1.5 acceptance requirement

**Accepted by the owner.** Exact M4B parity needs history that starts with the first approved training payment. M4B built every N3 row by replaying from row 1 of the training file (`experiments/m4b.py` passes the whole training stream, then day 101 and the scored days, to `build_table`). A0's replay preparation already does the same (`pipeline/prepare_replay.py` updates unlabelled history from the first row and only keeps eligible days).

**B1.5 must meet all of these before it may say its N3 values or scores match M4B:**

1. **Time origin:** `TransactionDT` stays the dataset's own relative seconds, unchanged. `relative_hour` is counted from dataset time 0.
2. **Complete history:** every payment from the first approved training payment up to the scored day is replayed, with none skipped, filtered or sampled. That includes day 101, which is never scored.
3. **Same second:** each second is given whole, and scored against earlier seconds only.
4. **Order:** seconds in strictly increasing time. A late or repeated second stops the replay, as it does now.
5. **Boundaries:** scoring starts and stops on whole dataset days. Payments before the first scored day are history only. Nothing at or after the last allowed boundary is read.
6. **No silent claim:** a replay that starts later, misses history or was stopped must say it does not match M4B. It must never produce scores described as M4B-equivalent.

B1.1 implements none of B1.5. These are recorded in the handover plan and the [release plan](../../V1_RELEASE_PLAN.md).

### 11.2 Where the amount restrictions come from

| Restriction | Source | Kind |
|---|---|---|
| Not a number: refused | `experiments/features.py` `_units`, and A0's `core/features.py` `_amount` | Frozen research code, and contract 1 code. Both pinned by hash |
| Infinite or NaN: refused | Both calculators. Text like `1e400` passes the research check but A0's turns it into infinity and refuses it | Frozen research code, and contract 1 code |
| **Negative: refused** | `experiments/features.py` `_units`, written into the frozen [feature reference](../m2-feature-engineering/FEATURE_REFERENCE.md#rules-for-every-input): "Negative, infinite or over-precise amounts are refused" | **Frozen research semantics.** Contract 2 adopts the feature reference |
| **More than six decimals: refused** | Same function and line. Amounts are kept as whole millionths so running totals stay exact | **Frozen research semantics** |
| Missing: allowed | Both calculators | Both contracts |

- **The B1.1 adapter adds no amount rule of its own.** It passes the research refusal on, and stops the replay so the two calculators cannot fall out of step.
- **A0 is unchanged.** It accepts negative and long amounts, as before. A test proves it.
- **Contract 1** says only "dataset USD; preserve missingness". **Contract 2** says nothing more about amounts than the feature reference. The API's `PermittedFacts` field is `float | None` for display. The Test Mode tables hold provider amounts in their own non-negative column, which never reaches N3.
- **Saved evidence:** M4B ran the research calculator over all 472,006 payments up to day 140, and every stage passed (`m4b_frozen.json`, checks P1 to P7). So no payment in that window was refused. M2 recorded refused amounts only for invented values with rounding noise. The final period was never read, so whether it holds an amount outside the domain is not known.
- **Nothing is rounded, cut, replaced or sent to A0.** The new test `test_the_supported_amount_domain_is_refused_exactly_never_rounded` pins this.

**Proposed N3 input domain, for owner approval (P-030):** missing, or a finite, non-negative amount with at most six decimals, given as the source text, or as a number whose text form is such an amount. Anything else is refused for the whole second, and the replay stops.

**Left open for the owner, before activation:** what the product does with a payment N3 refuses. For example, stop that replay, score that day with A0 and label it, or leave the payment out and count it. No such policy exists in an approved contract. It is safely isolated: nothing outside the tests imports `core/n3_features.py`, and N3 is not active.

### 11.3 The frozen M4B fingerprint

| Commit | What it is | Fingerprint at that commit |
|---|---|---|
| `49453501dadbb916d7a9c41469da05e64cd6b560` | Owner's approval of the M4B protocol. **M4B ran once from this commit**, as `experiments/m4b.py` states | 40 files in `core/`, `pipeline/`, `experiments/`: **all equal the frozen `code_sha256`**. Protocol hash equal |
| `19a00cf2536e9ca2a946d7bc0353eed6a2950441` | Freezes `m4b_frozen.json` before labels | Same 40 files, all equal. Only the record was added |
| `0d402704af897b09a8f858a0392d72743977c363` | Adds `m4b_result.json` | Same 40 files, all equal |
| `8aeccde195eaddcfb54396e0980c49cd923c5cb2` | Closes M4B: `COMPLETED_RESULT_SHA256` set, every real stage refuses | `experiments/m4b.py` differs from the fingerprint, on purpose |
| `df1f79f`, `main` before B1.1 | D1 merge | `experiments/m4b.py` differs, from the closure |
| B1.1 | This work | Also adds `core/n3_features.py`. Nothing else in the 40 files changed |

- **Historical fingerprint against product code:** `m4b_frozen.json` records the code M4B ran with, at `4945350`. It describes that experiment, not the product. Product code in `core/` and `pipeline/` keeps changing through B1. **The fingerprint already differed at `main` before B1.1**, because the closure edited `experiments/m4b.py`.
- **Unchanged by B1.1:** `m4b_frozen.json`, `m4b_result.json` and `M4B_PROTOCOL.md` are byte for byte the same as at `0d40270`. `experiments/m4b.py`, with its code checks and closure, is the same as at the closure commit `8aeccde`.
- **A rerun is still refused, by two separate locks:**
  1. **Closure:** `COMPLETED_RESULT_SHA256` equals the committed result's hash, so `_approved` refuses every real stage, before reading any file. `test_the_finished_study_cannot_run_again_even_without_its_private_files` runs all 9 commands, as worker and supervisor, and checks that all 18 refuse, start nothing and open nothing. It passes at B1.1.
  2. **Fingerprint:** even with the closure removed, the label-opening and evaluation steps compare today's code with the frozen fingerprint, and today's code differs.
- **To re-check the record:** check out `4945350` and compare. The fingerprint matches there exactly.
