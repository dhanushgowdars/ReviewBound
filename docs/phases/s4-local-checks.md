# Stage 2 (S4): laptop check LC-6, rehearsal step 2

**Status:** ready once the pull request with `experiments/final_test.py` is merged. Part of [stage 2](s4-final-test-rehearsal.md).
**Runs on:** the owner's computer, by the owner alone or with local Claude Code. **It never runs in the cloud.**
**Authority:** D-008, D-019, D-022. **Branch for results:** `local/s4-rehearsal-check`.

**Goal:** show that the final test's counting and decision code gives M4B's published totals and intervals from M4B's saved scores and labels. Nothing is fitted and no payment after day 140 is read.

**Which days: M4B's days 102 to 140, approved by the owner on 26 December 2026,** with the exact frozen A0 and N3 files and M4B's saved results, in place of research window W3 (days 81 to 100). W3's saved scores come from research fits, not from these two models.

**Rehearsal, not evaluation.** LC-6 checks the final-test code against results that are already published. It is not a held-out evaluation and gives no new evidence about N3 or A0. Its lines are never reported as, or beside, the final test's result.

**Rules**

- Read-only on private files. No training, no M4B rerun, no N3 activation, no payment after day 140.
- On any `REFUSED` or `FAIL`: stop, copy the line, change nothing.

## 1. Before starting

- [ ] Clean checkout of `dev-main`, equal to `dev/main`, with the merged command
- [ ] The project's own Python, as for LC-1 to LC-5: write `.venv\Scripts\python.exe` where a command says `python`
- [ ] Python 3.14.7, LightGBM 4.6.0, numpy 2.5.5
- [ ] `data/processed/m4b/` still holds `payments/`, `score-n3-1/`, `score-a0-1/` and `labels/`, unchanged since M4B

## 2. The check

```powershell
cd <your ReviewBound-dev folder>
git switch dev-main
git pull --ff-only
git status --short
.venv\Scripts\python.exe -m experiments.final_test replay-m4b
echo "exit $LASTEXITCODE"
git status --short
```

| Line | Pass |
|---|---|
| `REHEARSAL ONLY: M4B days 102 to 140, already published. Not a held-out result` | First line, always |
| `PASS day totals of N3 and A0 equal M4B's published ones: 39 days` | Every day's counts for both models equal `m4b_result.json` |
| `PASS N3's precision and false-positive intervals equal M4B's` | The same 2,000 day draws with seed 20261126 give the same two intervals |
| `precision lower 0.474434, false positives per 1,000 upper 5.190108` | M4B's published values, rounded to six places |
| `exit 0` | |

`git status --short` prints nothing, before and after.

- [ ] Both lines PASS, exit 0, working tree clean

## 3. Record the results

Paste only the printed lines and the exit code to Duet. Never record payment IDs, rows, scores or local paths with a user name. Duet then sets LC-6 to **Passed** and S4 to **Verified** in [REQUIREMENTS.md](../REQUIREMENTS.md).

## 4. After this check

S4 is verified. **This does not open the final test.** S5 needs its own approval: the owner approves an exact protocol file, whose hash is then set in `experiments/final_test.py`, and the run happens once, stage by stage, on this computer.
