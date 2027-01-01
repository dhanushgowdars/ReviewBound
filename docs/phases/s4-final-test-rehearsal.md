# Stage 2: final-test command, identity reader and rehearsal (S4)

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).


**Status:** **approved by the project owner, 26 December 2026,** subject to full compliance with D-008, D-019, D-020 and D-023, with the decisions in section 8. Part 1 and part 2 are in the same pull request.
**Implementation:** The cloud AI agent writes the code and tests it on invented data. LC-6 and the final run itself happen only on the project owner's computer (D-022).
**Authority:** D-008, D-016, D-019, D-020, D-022, D-024. **Covers:** S4 and the script for LC-6. **Does not cover:** S5, the final run, which needs its own approval after a passed rehearsal (D-019, point 7). **Size:** part 1 is small; part 2 is 3 to 5 agent hours.

## 1. Goal

One command that can run the final test exactly once, and a rehearsal that proves it works **without opening the final period**. After this stage the command is merged and rehearsed, but it has never read a final row or label. S5 is then a single approved run of that command.

**N3 stays inactive.** Nothing here adds a route, screen or replay that uses N3.

## 2. Existing components

| Part | State | Reuse |
|---|---|---|
| `experiments/m4b.py` | Closed M4B runner. Stages in separate processes, `freeze` before `open-labels`, hash checks before any data, real stages refuse after one run | The pattern, the queue rule (`queue`), `daily_counts`, `result_rules`, the publish step |
| `experiments/supervisor.py` | Runs each stage as a limited worker, and handles interruption | As it is |
| `experiments/rehearsal.py` | Invented payments shaped like the raw file | Rehearsal steps 1 and 3 |
| `pipeline/bootstrap.py` | `bootstrap_paired_day_metrics`, 2,000 day draws, seed 20261126 | As it is |
| `api/model_loader.py` | Loads A0 or N3 only after every hash and the data source match (S2, verified) | Scoring |
| `core/rules.py` | `rank_rule`, version `amount-relative-v1` | The amount comparison |
| `pipeline/identity_presence.py` | **New in part 1.** D-020's reader | Identity subgroups |

M4B's own `_identity_members` is not reused: it needs the identity file in payment order, which no record shows, and it stops at day 140. The final run has no such stop, so the new reader reads one column of the whole file and keeps only eligible IDs.

**No second hash list, feature calculator, bootstrap or queue rule is added.**

## 3. Two pull requests

### Part 1: records, this file, identity reader

- Stage 1 records: LC-5 passed, S2 verified, and N3 still not active.
- This task file, for the owner to approve or change.
- `pipeline/identity_presence.py` and its tests, on invented files only. It refuses the real identity file unless its caller says it runs inside the approved final run. The real file is never hashed or opened in the cloud.

### Part 2: the final-test command

`experiments/final_test.py`, stages in this order, each its own process under the supervisor:

| Stage | Reads | Writes |
|---|---|---|
| `check` | Hash pins only: both models (D-019 table), code, setup, software. **Stops before any data if one differs** | Nothing |
| `extract` | Raw payments for history and days 142 to 181. **Label column not read.** Days 141 and 182 dropped | Payment file and its counts |
| `score` | Extracted payments, through `load_model` for A0 and N3, and `rank_rule` | Scores and the three 1% queues |
| `freeze` | Scores and queues | One frozen record of every hash and count. The owner commits it |
| `open-labels` | Labels for the frozen payments only. **Refuses unless the frozen record is committed and unchanged** | Labels file |
| `evaluate` | Frozen record, labels, identity presence | Result: N3 against D-008 (precision lower end at least 40%, false positives per 1,000 upper end at most 6), A0 and the amount rule beside it, subgroups with and without identity |

- **Plans:** `invented` (steps 1 and 3), `w3` (step 2, local), and `real`. The `real` plan refuses unless an owner-approved protocol hash is set in the code, the tree is clean, and no completed result exists. After one real run, every real stage refuses permanently, as M4B does.
- **Restart rule (D-019, point 6):** a stage that stops is started again from its own beginning. No setting changes. A finished stage is never redone.
- **Results are published pass or fail.** Small identity groups show counts only (D-020, point 4).

## 4. Rehearsal steps (M4A section 7)

| Step | Data | Must show | Where |
|---|---|---|---|
| **1** | Invented payments | The whole command runs. A failed hash check stops it before data. An interruption and a second start give the same files | CI |
| **2** | M4B's days 102 to 140, with the frozen A0 and N3 files and saved results (owner, 26 December 2026, in place of W3) | The command gives the recorded totals. No fitting. A rehearsal, never a held-out result | The project owner's computer, LC-6 |
| **3** | An invented file with fake final days | Labels cannot load before the frozen record. Days 141 and 182 are left out | CI |
| **4** | Counts already published | 112,780 payments, 40 days, and the expected review count. No final row is read | CI |

## 5. Files

| Part | May change |
|---|---|
| 1 | `pipeline/identity_presence.py`, `tests/test_identity_presence.py`, this file, `docs/PROGRESS.md`, `docs/REQUIREMENTS.md` |
| 2 | `experiments/final_test.py`, `tests/test_final_test.py`, [`docs/phases/s4-local-checks.md`](s4-local-checks.md) for LC-6, this file, `docs/PROGRESS.md`, `docs/REQUIREMENTS.md` |

Protected in both: `docs/DECISIONS.md`, every model and score file, `experiments/m4b.py`, every released result.

## 6. Out of scope

The final run (S5). Any fit or new model. Any change to D-008 limits, the budget, the tie rule or the seed. Merchant rules as a comparison, because none are frozen (D-019, point 3). N3 activation. Screens.

## 7. Accepted when

1. Both pull requests pass CI on their final commits, and `git diff` shows no protected file.
2. Steps 1, 3 and 4 pass in CI. Step 2 passes on the project owner's computer as LC-6.
3. No test, log or file shows that a final row or label was read. The real identity file was never opened.
4. The owner has merged both. S4 is then **Verified** after LC-6, and S5 may be asked for.

**If a step fails:** stop. Report which check failed. Do not change a hash, a limit or a test to make it pass.

## 8. Owner decisions, 26 December 2026

1. **This file is approved,** subject to full compliance with D-008, D-019, D-020 and D-023.
2. **The full transaction file is hashed only during the separately authorized real run,** after the model checks pass and before evaluation. In the code: the `check` stage hashes the source files only after every model hash matches, and only in the real plan, which is locked until S5.
3. **M4B's daily 1% allocation, ranking, rounding and tie-breaking are kept exactly.** In the code: `m4b.queue`, which calls `core.review_policy.allocate_daily`, unchanged.

**Unchanged:** the frozen models and comparisons, the metrics, the 2,000 day draws with seed 20261126, the D-008 limits, the time order and the one-run rule. **Merchant rules are not part of the final test:** none were frozen before this rehearsal (D-019, point 3).

## 9. Contents of part 2

- `experiments/final_test.py`: the seven stages of section 3, plus `receipt`, which writes the hashes of every file the result rests on, once. Day 141 is history only, as D-007 allows; no row after day 181 is kept.
- **Interruption:** each stage runs under a lock, writes its folder completely or not at all, and may be tried once more after a stop, from its own beginning, inside a shared time budget. A third try is refused. The budget, 60 minutes and 8 GB, is proposed for the S5 protocol.
- **Step 2 (LC-6) uses M4B's days 102 to 140, not W3: approved by the owner on 26 December 2026.** W3's saved scores come from research fits, not from the exact N3 and A0. Rehearsal results stay separate from held-out evaluation results: the command prints that they are a rehearsal, and they are never reported as the final test. [Local procedure](s4-local-checks.md).
