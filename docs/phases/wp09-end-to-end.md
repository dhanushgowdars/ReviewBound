# Step 6: verify both journeys

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).


**Status: done,** merged in pull request 43 (`a3b66e5`) and accepted on 30 December 2026 (D-030). Items 2 and 3 merged early, by the project owner's exception, in pull request 28 (`938cac5`). Items 1, 4 and 5 are done on 29 December 2026 ([record](../results/journeys/2026-12-29-journeys.md)), on `duet/s6-acceptance`, by the local AI agent (Claude Code), together with the final frontend checks the owner asked for. **Authority:** D-028, [release plan 11.10, the two journeys](../V1_RELEASE_PLAN.md#1110-correction-of-27-december-2026-d-028).

| | |
|---|---|
| **Task ID** | WP-9 |
| **Branches, owners** | `duet/s6-journeys`, the cloud AI agent, for the tests. `local/s6-laptop-run`, the owner with the local AI agent, for the LC-12 record (documents only) |
| **Starts from** | Private `main` after step 5 is merged |
| **Step** | 6 of D-028 |
| **Rows** | FA-49, LC-12, and TB-3, TB-9 and TB-11 as a hosting check |
| **Needs first** | Steps 1 to 5 |

## 1. Work

| # | Item | Done when |
|---|---|---|
| 1 | **The public synthetic journey, in CI,** from a clean copy, in a real browser, with no private data and no keys | Points B1 to B6 of release plan 11.10 pass |
| 2 | **What a hosted demo must not serve** | A test starts the application as it would be hosted for the synthetic demo. Every merchant, Test Mode, historical-run and documentation route is absent or refused. The demo routes and the committed evidence still answer |
| 3 | **Restart** | The API is stopped and started during the synthetic journey. No decision, reveal or completion is lost or doubled |
| 4 | **The local historical model journey (LC-12),** by the owner, on the project owner's computer with the private data | Points A1 to A10 of release plan 11.10 pass. The record holds totals, hashes and PASS or FAIL only. Screenshots with real dataset rows stay out of Git |
| 5 | **Demonstration scenarios,** noted for step 8 | A found fraud and an unnecessary review, each decided before the reveal. The missed cases. Data of the wrong kind refused by the model. The held-out table with both failures |

## 2. Allowed files

`web/` browser tests, `tests/`, `.github/workflows/ci.yml` (one job), `docs/REPRODUCIBILITY.md`, one new record file under `docs/results/`, and, last, `docs/PROGRESS.md` and `docs/REQUIREMENTS.md`.

## 3. Out of scope

New features. Fixing a failure inside this step: a failure is reported, then fixed in its own small pull request. Hosting itself. Any held-out row, label or score. Any Razorpay key or provider key.

## 4. Checks

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
```

and the website checks in `web/`. The journey job passes in CI.

## 5. Completion records

`docs/REQUIREMENTS.md`: FA-49 "Verified" only after LC-12 passes. Until then "Merged. Laptop check open".

---

## Superseded specification (D-027)

**Superseded by the text above.** The original scope and acceptance criteria are retained so that deferred work can be reopened without being specified again. Names and wording were edited for publication; where the two texts differ, the text above applies.

**Package 9: end-to-end verification**

**Status: waits for packages 6 and 7.** **Authority:** D-027, [release plan 11.9, end-to-end points](../V1_RELEASE_PLAN.md#119-amendment-of-27-december-2026-d-027), release plan 11.3 (stages 8 and 10).

| | |
|---|---|
| **Task ID** | WP-9 |
| **Branches, owners** | `duet/s10-end-to-end`, the cloud AI agent, for the journey test. `local/s10-laptop-run`, the owner with the local AI agent, for the LC-12 record (documents only) |
| **Starts from** | Private `main` after packages 6 and 7 are merged |
| **Stage** | 10 |
| **Rows** | FA-49, LC-12 |
| **Needs first** | Packages 6 and 7. For points that use Test Mode keys: session B passed |

### 1. Work

| # | Item | Done when |
|---|---|---|
| 1 | **Journey test in CI,** on the containers and the seed of package 6, in a real browser | Points 1 to 8 and 10 to 12 of release plan 11.9 pass on invented data. Point 9 passes with the fake transport, and shows "not sent" when sending is off |
| 2 | **Restart test** | Each service is stopped and started during the journey. No decision, lock, refund intent or event is lost or doubled |
| 3 | **LC-12, on the project owner's computer,** from a clean copy | All twelve points, with screenshots. Point 9 with Test Mode keys only if sending was switched on after session B |
| 4 | **Failure demonstrations,** recorded for the demonstration | A second reviewer refused. A decision refused after an order changed. A note with an instruction changes nothing. A repeated refund creates nothing. The provider off, and the template shown |

### 2. Allowed files

`web/` browser tests, `tests/`, `.github/workflows/ci.yml` (one job), `docs/REPRODUCIBILITY.md`, a new record file under `docs/results/`, and, last, `docs/PROGRESS.md` and `docs/REQUIREMENTS.md`.

### 3. Out of scope

New features. Fixing a failure inside this package: a failure is reported, and fixed in its own small pull request. Hosting. Private data. Any live key.

### 4. Checks

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
```

and the frontend checks in `web/`. The journey job passes in CI.

### 5. Completion records

`docs/REQUIREMENTS.md`: FA-49 "Verified" only after LC-12 passes. Until then "Merged. Laptop check open".
