# Stage 4: the bridge test, once, on the owner's computer

**Status:** **ran once, 26 December 2026**, on the owner's computer; result in section 4. The method was approved by the owner and the rules were frozen on 26 December 2026 ([stage 4 task file](s3-behaviour-rules.md), tables A, B and E). **It runs once.** A second run is refused because the result file already exists.
**Runs on:** the owner's computer only. **Reads:** M4B's saved payments, labels and scores for days up to 140. **No payment after day 140 is read**, and the final test (S5) is not touched.

**What it is:** development evidence that the testable part of the frozen rules has signal on real labels. It is **never** a final-test result, and historical proxy results do not establish real merchant effectiveness.

## 1. Before starting

- [ ] `dev-main` equals private `main` with pull request 9 merged; working tree clean
- [ ] The project's Python, as for LC-6: write `.venv\Scripts\python.exe` where a command says `python`
- [ ] `data/processed/m4b/` unchanged since M4B (the command checks three of its hashes)
- [ ] `docs/results/bridge-test/` does not exist

## 2. The run

```powershell
cd <your ReviewBound-dev folder>
git switch dev-main
git pull --ff-only
git status --short
Test-Path docs\results\bridge-test
.venv\Scripts\python.exe -m experiments.bridge_test run
echo "exit $LASTEXITCODE"
git status --short
```

| Line | Meaning |
|---|---|
| `git status --short` (first) | Prints nothing |
| `Test-Path` | `False` |
| `DONE bridge test, days 102 to 140, 115790 payments` | It ran on the expected payments |
| `at 1%: rules found …, amount rule …, A0 …, N3 …, chance …` | Frauds found at the 1% budget, against the frozen comparisons and chance |
| `shows signal: True` or `False` | The success wording fixed before the run |
| `The testable part of our rules was measured on real labels. The rest was not.` | Always printed |
| `written to docs/results/bridge-test/bridge_result.json, sha256 …` | The one result file |
| `exit 0` | |
| `git status --short` (last) | Only `docs/results/bridge-test/` is new |

On any `REFUSED` line: stop, copy the line, change nothing.

## 3. Record the result

Commit only `docs/results/bridge-test/bridge_result.json` on a branch, `local/s4-bridge-result`, and open a pull request, or paste the printed lines to Duet. It holds totals and intervals only, never payment IDs, rows or scores. Duet then writes the short report and sets FA-20 to **Done**, whatever the result shows.

## 4. Result, 26 December 2026

The owner ran it once at `a384159`. Exit code 0. The result file is [`docs/results/bridge-test/bridge_result.json`](../results/bridge-test/bridge_result.json), SHA-256 `618c2afef798e1a45affc83f16a4a2b42ba3989eca6508e9d8f86daa916a5b27`. Days 102 to 140, 115,790 payments, fraud rate 3.93%. Rules `behaviour-rules-v1`, unchanged; nothing was tuned on these days.

**At the 1% budget, 1,143 reviews (ranges are 95% bootstrap intervals, 2,000 draws):**

| | Frauds found | Precision | False positives per 1,000 |
|---|---|---|---|
| Testable rules (BR-2, BR-3, BR-5 stand-in) | 69 | 6.0% (4.1% to 8.2%) | 9.3 (9.1 to 9.5) |
| Amount rule | 65 | 5.7% (4.4% to 7.0%) | 9.3 (9.2 to 9.4) |
| A0 | 542 | 47.4% (42.7% to 52.2%) | 5.2 (4.7 to 5.7) |
| N3 | 599 | 52.4% (47.4% to 57.4%) | 4.7 (4.2 to 5.2) |
| Chance | 44.92 | | |

**What it shows:**
- **Signal, by the wording fixed before the run:** yes. The lower end of the rules' precision, 4.1%, is above the fraud rate, 3.9%, though only just.
- **Against the amount rule:** 4 more frauds at 1%, a difference inside its range (recall difference −0.5 to +0.7 points). At 2% the rules found 162 against 118, and the range of that difference starts at zero. At 5%, 385 against 329, again inside the range. The rules do about as well as the amount rule, perhaps slightly better at larger budgets; this test does not show a clear gain.
- **Against the models:** far below A0 and N3 at every budget.
- **Groups:** the rules found no fraud among first-observed positive cards (97 reviews) and reviewed no card unseen in training, because BR-2 and BR-3 need earlier payments of the same card group.

**Limits:** BR-1 (failed attempts), BR-4 (disputes) and BR-6 (data problems) could not be tested on this data; BR-5 used a weak stand-in. Development evidence only, never a final-test result, and historical proxy results do not establish real merchant effectiveness. The bridge test is closed: a second run is refused.
