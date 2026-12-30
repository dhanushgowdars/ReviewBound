# M2 report: new features and the experiment runner

**23 December 2026.** Branch `v1/m2-feature-engineering`, local only.

- **Trained for M2:** nothing. The runner refuses real training until you approve it.
- **Final period:** no row, label or score was read. Validation was not opened either.
- **Released model, preprocessor and Policy Lab:** unchanged.

| Read next | For |
|---|---|
| [FEATURE_REFERENCE.md](FEATURE_REFERENCE.md) | Each of the 23 inputs |
| [EXPERIMENT_MATRIX.md](EXPERIMENT_MATRIX.md) | Every M3 experiment, promotion rules and three questions for you |
| [measure_output.txt](measure_output.txt) | Measured speed, memory and data quality |

## 1. What was built

| File in `experiments/` | Job |
|---|---|
| `source.py` | Cuts and checks the training-only file |
| `features.py` | The 23 inputs, in five families |
| `table.py` | Puts released and new inputs side by side |
| `encoding.py` | Three encodings |
| `plan.py` | The M3 matrix, its rules and the approval list |
| `scoring.py` | Fixed-workload results, paired comparison, promotion rules |
| `trainers.py` | A stand-in for tests, and LightGBM, which is locked |
| `runner.py` | Runs the plan, saves, resumes and stops safely |
| `rehearsal.py` | Invented payments for practice runs |

**Released and experimental code stay apart.** `experiments/` imports the released feature, encoding, queue, metric and bootstrap code. Nothing released imports `experiments/`. No released file changed.

## 2. The training-only file

`data/processed/m2-training-only/` holds payments and labels in **separate files**, plus a manifest. It is not in Git.

| Check | Result |
|---|---|
| Rows, fraud labels | 354,324 and 11,988, as in the evaluation contract |
| Time range | 86,400 to 8,745,772, the frozen training period |
| Columns | ID, time and the 12 permitted fields. No `C`, `D`, `M`, `V` or identity column. |
| Bytes read from the raw file | 409,999,285 of 683,351,067. Reading stopped at the last training row. |

**How later rows are avoided.** The raw file is in time order. Each row with 394 columns has at least 394 bytes. The reader therefore never asks for more bytes than the remaining training rows must contain. A test watches each request and confirms none passes the last training byte.

**The raw file was not hashed again,** because that would read later rows. The manifest says its hash comes from the earlier inventory. The size was checked. The new files' own hashes are fixed in the code.

The loader refuses a missing, extra, changed or unverified file, even if someone edits the manifest to match.

## 3. How history is calculated

- Three queues hold the last hour, day and week. Each payment enters and leaves each queue once.
- Running counts, sums and distinct values update as payments enter and leave.
- A whole second of payments is scored first, then added.
- Money is held as whole numbers, so totals never drift.

## 4. Encodings

| Encoding | Largest window, all inputs | Unknown value | Missing value |
|---|---:|---|---|
| `one_hot`, released | 12,238 columns, 130 MB | All zeros | Own column |
| `native` | 39 columns, 53 MB | Own code, never seen in fitting | Own code; numbers stay missing |
| `native_grouped` | 42 columns, 57 MB | Joins "rare" | Same as `native` |

Codes are declared to LightGBM as categories, so it never treats them as quantities. All learning uses fitting rows only. No encoder reads a label. **Fewer columns do not prove a better model.** M3 tests that.

## 5. Evidence that the features are correct

| Evidence | Result |
|---|---|
| **Independent calculator.** Scans every payment for every answer, and shares no code with the engine. | 165,600 values equal on 60 random sets, including over 1,000 pairs of payments exactly one window apart |
| Later payments added or changed | Earlier inputs unchanged |
| Labels or excluded columns changed | No input changed |
| Same-second payments reordered or changed | No effect on each other |
| Window edges, long gaps, missing keys, missing or zero amounts, too little history, duplicates, bad values | Tested one by one |
| All at once and second by second | Same values |
| Later categories changed | Learned encoding unchanged |
| Scoring labels flipped | Scores unchanged |
| **17 deliberate bugs**, one at a time in copies | All caught |

**A second split into two batches is refused,** not silently accepted.

## 6. Baseline compatibility

This is as close as possible without training:

- For all three windows, the row counts, fraud counts and names of all 10,410 to 12,215 model columns match the recorded results.
- On all 354,324 training rows, the new path gives output **identical** to the released preprocessor: 12,967 columns and 5,925,724 stored values.
- The LightGBM settings are equal, value by value.

**Not proved yet:** that a retrained baseline finds 331, 400 and 271. That is M3's first step, and a mismatch stops everything.

## 7. Speed and memory, measured on this laptop

| Work | Time | Peak memory |
|---|---:|---:|
| Check, replay both feature sets and load | 36 s | 585 MB |
| New engine alone | 25 s, about 70 µs a payment | 239 MB |
| Learn and convert, largest window | 5 to 9 s | 501 to 710 MB |
| Score one window at four budgets | 8 s | |

Time per payment does not keep rising as history grows. **Estimated for M3:** about 1 to 1¼ hours, and under 2 GB. LightGBM's own memory was not measured.

To measure memory, the script asked LightGBM to group values into bins, **without labels**. That is preparation, not training.

## 8. The runner

- `plan` lists everything and opens no data. `rehearse` follows the whole plan with invented payments and made-up scores.
- There is **no option for a data path or another period**. Windows past day 100 cannot be created.
- Real training needs a reviewed edit to `AUTHORISED_STAGES` and the exact plan hash.
- The trainer never receives labels for scoring days.
- Results are sealed with a hash. Changed or damaged results are refused, as are results from other code, data or plans.
- An interrupted run continues where it stopped. Two runs cannot share a folder.
- Results go only to `artifacts/experiments/`. Released artifact folders are refused.

## 9. Tests

| Run | Result |
|---|---|
| New tests | 57, all pass |
| All backend tests, Windows, throwaway databases | 314 of 314. One documentation test was added afterwards and passes. |
| Clean copy without private files, Windows | 295 pass, 19 skip. All skips are older tests that need private files. |
| New tests in a clean Linux container | 56 of 56, before the same last test was added |
| Website and browser tests | Not run. Nothing in the website or API changed. |
| GitHub CI | Not run. Nothing was pushed. |

**Failures during the work, all fixed:** invented amounts with rounding noise, which the engine correctly refused; made-up scores above 1; and one wrong file pattern in a test.

Some older regression tests fit tiny models on invented rows, as they always have. No model was fitted on project data.

## 10. Limits

- Whether any new input helps is **unknown**. That is the point of M3.
- Keys are proxies and can mix different people.
- Early days have less history, so some inputs are missing more often there.
- M1 saw published totals for the last part of this dataset in a search result. They were not recorded and influenced nothing here.
- The backup is on the same laptop.

## 11. Backup

Verified Git bundles are in `ReviewBound-Backups`, beside the repository: one from before M2 and one from after. Each covers all branches and history. Test restores matched every branch and every file.

**Not covered, because they are private or large.** Copy these yourself to another disk:

- `.env`
- `artifacts/`, which holds the released model
- `data/raw/` and `data/processed/`
- The PostgreSQL volumes

**Neither copy survives losing this laptop.**

## 12. M3 commands, after approval

1. Edit `AUTHORISED_STAGES` in `experiments/plan.py` to `frozenset("ABCDEFGH")` and commit it.
2. Check the data and read the plan hash:

```powershell
.venv\Scripts\python.exe -m experiments check-source
```

```powershell
.venv\Scripts\python.exe -m experiments plan
```

3. Run. Use the same command to continue after a stop.

```powershell
.venv\Scripts\python.exe -m experiments run --name m3-first --confirm-plan PLAN_HASH
```

Stage I needs a CatBoost adapter and a separate environment. Stage J stays locked.
