# S5: the final test, once (protocol for approval)

**Status: final, for the owner's approval. Not approved yet.** Written on 26 December 2026, after LC-6 passed, without opening any sealed data. This file is the protocol: once the owner approves it by its SHA-256, any change to it locks the command again and needs a new approval.
**Authority:** D-007, D-008, D-019, D-020, D-022, D-023. **Runs on:** the owner's Windows computer only, because the limited worker needs Windows job objects.

## 1. Where things stand

- **The final period is still sealed.** No stage of the final test has run. LC-1 to LC-6 read no payment after day 140. Days 141 to 182 and their labels have never been read for evaluation.
- **The rehearsal is finished.** S4 is verified: steps 1, 3 and 4 pass in CI, and step 2 (LC-6) passed on the owner's computer at `955b9b6`. LC-6 was a rehearsal on days already published, not a held-out result.
- **The command is locked.** `experiments/final_test.py` refuses every real stage until `APPROVED_PROTOCOL_SHA256` holds this file's hash.

## 2. How approval unlocks one run

1. This file is merged to `main` unchanged.
2. The owner approves it in writing, quoting its SHA-256 (section 8).
3. Duet opens a pull request that sets `APPROVED_PROTOCOL_SHA256` to that hash and changes nothing else. CI must pass. The owner merges it.
4. The owner runs section 4 on the laptop. After the result, a last pull request sets `COMPLETED_RESULT_SHA256`, and every real stage refuses for good.

## 3. Prerequisites, all true before section 4

| Check | How |
|---|---|
| `dev-main` equals private `main`, with the hash commit from section 2, and CI green on it | `git log -1` shows that merge |
| Working tree clean | `git status --short` prints nothing |
| Python 3.14.7, LightGBM 4.6.0, scikit-learn 1.9.1, numpy 2.5.5, scipy 1.18.1, joblib 1.6.0 | The `check` stage refuses any other version |
| A0's files in `artifacts\p2_t2_lightgbm_full`, the N3 package in `artifacts\n3_package` | Present since LC-5 |
| `data\raw\train_transaction.csv` and `data\raw\train_identity.csv` present and unchanged | The `check` stage compares their hashes with the recorded ones, after the model hashes pass |
| `data\processed\final_test` and `docs\results\final-test` do not exist | `Test-Path` prints `False` for both |
| About 8 GB of free memory, on power, sleep off, other heavy programs closed | Owner |
| About 60 minutes free, uninterrupted | Owner |

## 4. Exact commands, in order

Run in PowerShell from the repository folder. Each `final_test` command starts one limited stage; wait for it to end before the next.

```powershell
cd <your ReviewBound-dev folder>
git switch dev-main
git pull --ff-only
git status --short
Test-Path data\processed\final_test, docs\results\final-test

.venv\Scripts\python.exe -m experiments.final_test check
.venv\Scripts\python.exe -m experiments.final_test extract
.venv\Scripts\python.exe -m experiments.final_test score
.venv\Scripts\python.exe -m experiments.final_test freeze

git add docs/results/final-test/final_frozen.json
git commit -m "S5: frozen record before labels"

.venv\Scripts\python.exe -m experiments.final_test open-labels
.venv\Scripts\python.exe -m experiments.final_test evaluate
.venv\Scripts\python.exe -m experiments.final_test receipt

git add docs/results/final-test/final_result.json docs/results/final-test/final_receipt.json
git commit -m "S5: final test result and receipt"
git status --short
```

The first `git status --short` and the last print nothing. `Test-Path` prints `False` twice.

| Stage | What it does | Expected |
|---|---|---|
| `check` | Hashes of both models (D-019), the code and the packages; then, only if all match, the two source files | A record of hashes. Any mismatch: `Refused`, and nothing else is opened |
| `extract` | Payments up to the end of day 181; the label column is never kept | `"scored_rows": 112780` and 40 days, 142 to 181. Day 141 is kept as history only; no row after day 181 |
| `score` | N3, A0 and the amount rule, and the three daily 1% review lists | The same review count each day for all three |
| `freeze` | Hashes and counts of everything above | `docs\results\final-test\final_frozen.json`. **Commit it before `open-labels`**, which refuses otherwise |
| `open-labels` | Once: labels of the 112,780 scored payments only | Refused if the frozen record is not committed or any saved file changed |
| `evaluate` | D-008 for N3; A0 and the amount rule beside it; identity groups | `final_result.json` with `"passed"` true or false and the outcome sentence |
| `receipt` | The SHA-256 of every file the result rests on | `final_receipt.json` |

Then push the two commits on a branch, `local/s5-final-result`, and open a pull request. Duet adds the short report and the `COMPLETED_RESULT_SHA256` change.

## 5. Acceptance thresholds, fixed

| Item | Value |
|---|---|
| **Candidate, which decides** | N3, `n3-lightgbm-4.6.0-626`: `model.txt` `fdfd5999…`, `encoder.json` `d4d10855…` (full hashes in D-019) |
| **Comparisons, which never decide** | A0, `lightgbm_selected_626`: `lightgbm_selected.joblib` `0d1a1f6a…`, `full_preprocessor.joblib` `e093cf2b…`; the amount rule, `amount-relative-v1` |
| **Review budget** | 1% of each day's payments, M4B's daily list (`allocate_daily`): same share, ranking, rounding and ties |
| **Pass (D-008)** | Both: N3's precision interval at least **40%** at its lower end, **and** N3's false positives per 1,000 at most **6** at its upper end |
| **Intervals** | 2,000 day draws with seed 20261126, the 2.5th and 97.5th percentiles. A limit with any undefined draw is not met |
| **Outcome (D-019, point 5)** | Pass and at least as many frauds as A0: N3 may become the lab's main model. Pass with fewer: A0 stays and N3 is not called an improvement. Fail: the failure is published and A0 stays, not called the winner |
| **Identity groups (D-020)** | With and without an identity record. Counts always; intervals only where every draw is defined. They never decide anything |
| **Merchant rules** | Not part of this test: none were frozen before the rehearsal (D-019, point 3) |

## 6. Interruption safeguards

| Safeguard | What it does |
|---|---|
| **One stage at a time** | An operating-system lock in `data\processed\final_test` stops a second stage from starting |
| **All or nothing** | Each stage builds in a hidden folder and renames it only when complete. A stopped stage leaves nothing, and its half-built folder is removed before the next try |
| **Limits** | 60 minutes and 8 GB for all stages together, enforced by a Windows job object. The worker is ended at either limit |
| **One repeat** | A stage that stops may be run again once, from its own beginning, with the same settings (D-019, point 6). A third try is refused: stop and report |
| **Never twice** | A finished stage refuses to run again. Labels open once. Once the result exists, every stage refuses |
| **No silent change** | Every stage checks the code and packages against the `check` record, and each saved file against its own record. Scoring refuses a model that differs from the one checked. Opening labels refuses unless the source still holds exactly the scored payments. Any change stops the run |

**If a line says `Refused`:** stop, copy the line, change nothing, and report it. **If the power or the laptop stops:** run the same command again, once. Nothing may be changed to get a different outcome, before or after the result.

## 7. What is published

Pass or fail: the three files in `docs/results/final-test/`, and a short report with N3's result against both limits and its intervals, the outcome sentence, A0 and the amount rule labelled as comparisons, the identity groups labelled as not deciding anything, and a separate line saying that LC-6 was a rehearsal, not a held-out result. Payment IDs, rows, scores and labels are never published.

**Not covered by this approval:** N3 activation in the product, any second run or other candidate, any change to the limits, budget, seed or days, the merchant rules, and public hosting.

## 8. The owner's approval

> "I approve `docs/phases/s5-final-test-protocol.md` at SHA-256 {the hash given with the pull request} for one run of the final test on my computer."
