# Stage 1 (S2): local verification of N3 feature and score parity

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).


**Status when written:** ready. Results are recorded in the [requirements register](../REQUIREMENTS.md). Part of [stage 1](s2-runtime-integration.md). **Section 2 can run as soon as S0 is merged.** Section 3 waits for the parity script, and section 5 for the loader.
**Runs on:** the project owner's computer, by the owner, with or without the local AI agent (Claude Code). **The checks never run in the cloud.**
**Script:** `scripts/n3_parity.py`, written by the cloud AI agent as part 1 of stage 1.
**Authority:** D-012, D-014, D-022. **Branch for results:** `local/s2-n3-checks`.

**Goal:** show that the real N3 files and the product's real feature values match the M4B research. No parity claim is made before these checks pass.

**Rules**

- Read-only on private files, apart from creating `artifacts/n3_package/`.
- No training, no M4B rerun, no N3 activation. **No payment after day 140 is read.** D-023 does not change that.
- On any `REFUSED` or `FAIL`: stop, copy the line, change nothing.

## 1. Prerequisites

- [ ] Clean checkout of `dev-main`, equal to `dev/main`
- [ ] Commands run from the repository folder, with the project's own Python: write `.venv\Scripts\python.exe` where a command below says `python`
- [ ] Python 3.14.7, LightGBM 4.6.0, numpy 2.5.5
- [ ] `data/processed/m4b/fit-1/` has only `model.txt`, `encoder.json`, `meta.json`
- [ ] `data/processed/m4b/payments/` has `payments.csv`, `manifest.json`
- [ ] `artifacts/n3_package` does **not** exist
- [ ] About 2 GB of free memory. Mains power connected and sleep disabled

## 2. B1.2: LC-2 and LC-3

These commands exist. Expected hashes are in the [B1.2 report, section 8.3](../research/b1-2-model-packaging/B1_2_REPORT.md#83-expected-hashes). The code checks them itself.

| Order | Command | Pass |
|---|---|---|
| 1 | `python scripts/n3_package.py package` | `PASS N3 n3-lightgbm-4.6.0-626`, exit 0 |
| 2 | `python scripts/n3_package.py verify` | The same line, exit 0 |
| 3 | `python scripts/n3_package.py check-scores` | `PASS 115790 scored payments`, three equal pairs, exit 0 |

- [ ] Step 1 passed
- [ ] Step 2 passed
- [ ] Step 3 passed

## 3. B1.1: LC-1

**Correction to the method in the B1.1 report.** That report specifies a comparison with "M4B's saved research rows". M4B saved payments, scores and reasons, **but no feature rows**. Two comparisons together establish the same result:

| Check | Compare | Pass |
|---|---|---|
| **A. Values** | The product's 38 values against the research table, rebuilt from the same payments with `experiments.table.build_table` | The 28 numeric columns are equal byte for byte, and the 10 category columns are equal as text. Every payment from the first training payment to day 140 |
| **B. Scores** | Scores from the product's values, through the verified package | The digest, scores and raw scores for the 115,790 payments of days 102 to 140 equal M4B's **saved** ones, by the same three hashes as `check-scores` |

Check B ties the product's own values to saved M4B evidence. Check A shows where a difference is, if there is one.

**Prerequisite script:** `scripts/n3_parity.py`, not yet written at the time of this plan.

- It reads payments only, through the same readers as `check-scores`. No label is read as data.
- It feeds the product one second at a time, through `N3FeatureReplay`, from the first training payment. It fills fixed arrays, so memory stays bounded.
- It reuses the hashes in `scripts/n3_package.py`. It repeats none.
- It prints counts, `PASS` or `FAIL`, and the name of the first differing column. **It never prints a payment ID or a row.**
- It gets a test on invented payments, including a value changed on purpose that must fail.
- It is written as the first part of S2, on branch `duet/s2-parity-script`. It is reviewed and merged like any code, then run locally from the merged commit.

After the script is merged, and after step 1 of section 2 made the package:

| Command | Pass |
|---|---|
| `python scripts/n3_parity.py features` | `PASS N3 n3-lightgbm-4.6.0-626`, then `PASS A values: 472006 payments, 38 inputs (28 numeric byte for byte, 10 categories as text)`, then `PASS B scores: 115790 scored payments` and three lines whose two hashes are equal, exit 0 |

472,006 is the 354,324 training payments, the 1,892 history payments and the 115,790 scored payments. On `FAIL A`, the next lines give the first differing column and, per column, how many payments differ. Copy those lines. On `REFUSED`, copy the line.

- [ ] Script reviewed and merged. Then run `python scripts/n3_parity.py features`
- [ ] Check A passed
- [ ] Check B passed

## 4. Full Windows run: LC-4

```text
python scripts/run_tests.py
```

- [ ] No failure and **no skip**. It runs the 21 private-file tests and 4 Windows-only tests that CI skips
- [ ] It ran after step 1 above, so the real-package test had its files

A failure caused only by the local machine is recorded. The test is not changed.

## 5. B1.3: LC-5

After the loader is merged, run `python scripts/n3_parity.py loader`. It needs the package from section 2 and A0's files in `artifacts/p2_t2_lightgbm_full`.

| Command | Pass |
|---|---|
| `python scripts/n3_parity.py loader` | `PASS loaded A0 lightgbm-4.6.0-626`, `PASS loaded N3 n3-lightgbm-4.6.0-626`, then `PASS A0 through the loader: 115790 scored payments` and `PASS N3 through the loader: 115790 scored payments`, each with two lines whose two hashes are equal, exit 0 |

On `REFUSED amount_not_accepted`, copy the line with its count: an amount N3 does not accept (D-023) stopped the run before any score.

- [ ] A0, through the loader, gives its recorded score digest for the 115,790 payments of days 102 to 140: `4f601332…`
- [ ] N3, through the loader, gives its own: `008a3a8f…`

The full values are in the [D-019 table](../DECISIONS.md#d-019-p-027-the-final-test). If A0 differs, **stop**: its scores must not change.

## 6. Record the results

Only the printed PASS or FAIL lines, counts and hashes leave the local machine. They are committed in a documentation pull request, prepared by the cloud AI agent when the owner runs the checks alone:

| Record | Never record |
|---|---|
| Commit, date, versions | Payment IDs, rows, amounts, scores |
| PASS or FAIL per check | Model or category files |
| Counts and hashes | Local paths with a user name |
| Run time and peak memory | Screenshots of private data |

Then set LC-1 to LC-5 in [REQUIREMENTS.md](../REQUIREMENTS.md#11-laptop-checks-still-open), and B1.1, B1.2 and B1.3 to **Verified** as their checks pass. Before that pull request, check that `git status` shows no private file.

## 7. Completion

When LC-1 to LC-5 pass, B1.1 to B1.3 are **Verified** and stage 1 is finished. Stage 2, the rehearsal, may then start with the owner's approval. **These checks do not open the final test.**
