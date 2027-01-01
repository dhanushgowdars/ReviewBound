# D1: Linux CI corrections

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../../README.md).

25 December 2026. D1A was diagnostic only. D1B makes the corrections on `duet/d1b-linux-ci`, and D1C hardens two tests after the owner's verification gate. All three were approved by the owner on the same day. The work was done by the cloud AI agent in a cloud environment, not on the project owner's computer.

**Result:** both failures of the first GitHub CI run on `main` (`70aba0e`, run 51745551653) were in the tests, not in product code. No production file changed.

## 1. Starting point

- `main` at `70aba0e0544dc4144dbfca49cbd0d98ba676aea1`, clean.
- CI run 51745551653: frontend passed. Backend: 407 tests in 47 modules, 2 modules failed: `test_experiment_m4b` and `test_test_mode_webhooks`.

## 2. Environment used in the cloud task

| Item | CI | Cloud task |
|---|---|---|
| Python | 3.14.7 | **3.14.7**, the same `actions/python-versions` build that `setup-python` uses |
| Packages | `requirements.txt`, resolved by pip | Same file. Every version matched CI's install log, including the unpinned `anyio 4.16.0`, `starlette 1.11.2` and `pydantic-core 2.50.5` |
| PostgreSQL | 17.11 container | **16.16.** PostgreSQL 17 could not be installed: its package site is blocked in this environment and Docker has no daemon. **No result here is a PostgreSQL 17 result.** |
| Node | 24.19.0 | **24.19.0**, official tarball, checksum verified |
| Playwright Chromium | installed by CI | **Not available.** The browser download is blocked in this environment, so the browser tests were not run here |

## 3. Failure 1: `test_experiment_m4b` skips

**Cause.** In `--public` mode, `scripts/run_tests.py` accepted only two skip reasons. `test_experiment_m4b.py` skipped one test with its own text, "needs the private released record", instead of the project helper `requires_private`. It also skipped the whole `SupervisorTests` class with "the limits are enforced on Windows only", a reason the runner had no category for. On the owner's Windows computer with private files present, none of the six skip, which is why this was first seen on Linux CI.

**Reproduced** by applying the runner's own filter to CI's output: 6 skips, 6 unexpected.

**Correction.**

- `tests/test_experiment_m4b.py`
  - The private-record test uses `requires_private(m4b.CHECKPOINT, m4b.ANALYSIS)`, the same helper `test_policy_lab_artifact.py` already uses for the same file.
  - `SupervisorTests` uses the new `windows_only` decorator.
  - `test_a_worker_without_a_supervisor_does_nothing` moved to a new class, `UnsupervisedWorkerTests`. It uses no Windows feature. It starts the M4B command, which refuses at its first step, before any stage. Linux CI now checks this safety guard.
- `tests/platform_skips.py` (new): one fixed reason, "platform not supported: needs Windows job objects".
- `scripts/run_tests.py`
  - New pure function `classify_skips`.
  - A platform skip is accepted only when all three hold: the reason is that exact text, the test id is one of the four listed in `AUTHORIZED_PLATFORM_SKIPS`, and the run is public on a system that is not Windows.
  - Private-file skips are still accepted only in public runs. A full local run still fails on any skip.
  - Each skip is read with its test id. If unittest's skip total differs from the number of lines that could be read, the module fails, so output the runner cannot parse never lets a skip through.

**New tests.**

- `tests/test_run_tests.py`: 15 tests on invented unittest output. They cover every accepted and every rejected condition: private and platform skips in public and full runs, on Windows and elsewhere; unlisted ids; altered reasons; the old m4b text; unreadable lines; missing totals; failed modules; docstring lines; mixed skips. They also check that the runner's reasons match the helpers' reasons.
- `test_off_windows_the_supervisor_refuses_and_starts_nothing`: no job object and no process is created. It runs on every platform, so the Windows full run still has no skip.

## 4. Failure 2: `test_body_and_synchronous_storage_delays_share_one_request_budget`

**Cause, confirmed against the real test.**

- The route (`api/routes/webhooks.py`) wraps storage in `asyncio.wait_for(..., timeout=budget)` and runs it with `anyio.to_thread.run_sync(..., abandon_on_cancel=True)`.
- When the budget expires before AnyIO's new worker thread has taken the job, AnyIO cancels the job and never runs it (`WorkerThread.run` checks `future.cancelled()` first; this is the same in anyio 4.15.1 and 4.16.0).
- The test then waited for a storage call that never began, so `blocked.finished.wait(timeout=0.5)` failed. The 503 assertions before it passed, exactly as in CI.
- Each request uses a new event loop, so a new worker thread, and the budget is 0.05 s. A busy machine can take longer than that to start the thread.

**Evidence.**

- The unchanged real test passed 30 of 30 runs and 50 of 50 probed runs under normal load.
- Under CPU contention it failed 1 of 120 runs (three parallel processes sharing one database) and 1 of 40 runs (one process on one busy core).
- In both failures, instrumentation showed `receive` was never entered.

**Verdict.** A test race, triggered by the environment. Not an implementation defect.

- Not storing after the deadline is the intended fail-closed result.
- A storage call that does start late is still bounded by `TestModeService.receive`'s own deadline checks.
- A late commit is recovered on redelivery.
- A longer wait could not have helped, because the awaited event was never going to be set.

**Correction (tests only).**

- New `ManualClockLoop`: the route's deadline is an asyncio timer, so the test controls when it fires. Real time, threads and the database are unchanged.
- The failing test keeps its body-delay half as it was. Its storage half now:
  - waits until storage has visibly started
  - checks that the request is still pending
  - moves the clock past the budget
  - checks the 503 and detail, answered within 0.15 s of the deadline
  - releases storage and checks it finished within 0.5 s, the original assertion
- New `test_deadline_before_storage_begins_stores_nothing_and_redelivery_recovers`:
  - holds the storage dispatch, as a worker that has not taken the job
  - checks 503 within 0.15 s
  - checks the held dispatch was cancelled by the route, then lets a "late worker" arrive in the same event loop
  - checks that storage was never called and no receipt was written
  - checks that redelivery then gives 201 `new`, then 200 `exact_duplicate`
- New `test_deadline_after_storage_begins_answers_once_and_redelivery_recovers`, with the real service:
  - waits until storage started, then checks the request is pending
  - moves the deadline past, then checks 503 and exactly one storage call
  - releases the worker after the real deadline, so the service refuses with `ReceiptDeadline`
  - checks that no receipt was written and that redelivery gives 201, then 200

**Checks that the new tests can fail.**

- With the worker thread started 60 ms late, the old race, the rewritten and the started-storage tests still pass. Scheduling no longer decides the result.
- With storage never dispatched, both started-storage tests fail. They cannot pass merely because storage never started.
- With a mutated route that lets storage continue after the deadline, the before-storage test fails.

**Repeated runs of the whole webhook module (12 tests), after the change:**

- 100 runs at normal load: no failure.
- 120 runs under contention, three processes with separate databases: one failure, in the unchanged `test_committed_late_acknowledgement_recovers_exactly_on_redelivery` (see section 6).
- 20 runs on one busy core: no failure.

## 5. Results in the cloud task

- **Backend, `python scripts/run_tests.py --public`, Python 3.14.7, PostgreSQL 16.16:** 425 tests in 48 modules: 401 executed and passed, 24 skipped, 0 failed.
  - Before: 407 tests in 47 modules. The new tests are 15 for the runner, 1 supervisor refusal and 2 webhook outcome tests.
  - 24 skips, all accepted: 20 private-file skips and 4 platform skips (`SupervisorTests`).
  - 0 unexpected skips.
- **Frontend, Node 24.19.0:** `npm ci`, `npm run typecheck`, `npm test` (63 of 63) and `npm run build` passed. Browser tests not run here (section 2).
- GitHub CI on the pull request is the PostgreSQL 17 and browser check.

## 6. Follow-ups, not done in D1B

1. **Dependency reproducibility.** `requirements.txt` pins only direct packages. CI resolves the rest fresh, and the webhook timing depends on one of them (`anyio`). A constraints file would fix this. It was deliberately not added, and `ci.yml` was not changed, at the owner's instruction.
2. **Same race in a preserved test.** `test_committed_late_acknowledgement_recovers_exactly_on_redelivery` had the same race. It was left unchanged in D1B, as instructed, and corrected in D1C (section 8).
3. **Outstanding local verification gate, not done:** a full Windows run of `python scripts/run_tests.py` with the private artifacts present, where no skip is allowed. This is the only check that executes the 24 tests skipped in CI. PostgreSQL 17 locally is optional, since GitHub CI covers it.

## 7. D1 verification gate

Owner's gate of 25 December 2026, on commit `8218d1e`. Nothing was committed for the gate itself. Its two proposed fixes became D1C (section 8).

### 7.1 GitHub CI on pull request 1, run 51770258513

- **Backend:** passed on **PostgreSQL 17.11** (`postgres:17.11-alpine` service). 425 tests in 48 modules: 401 executed and passed, 24 skipped (20 private, 4 platform), 0 failed, 305 s. No unexpected skip. `pip check` passed. CI resolved the same `anyio 4.16.0` and `starlette 1.11.2` as the cloud task.
- **Frontend:** passed. Type check, 63 of 63 unit tests and the build. Playwright Chromium installed. Browser tests `policy_lab` and `test_mode`: 3 passed.

### 7.2 Diff review

10 files, 555 lines added and 25 removed. All of them are intended:

- 3 test files changed and 2 added
- `scripts/run_tests.py`
- 4 status lines and one new handover section, across `PROGRESS`, `DUET_HANDOVER`, `V1_RELEASE_PLAN` and `ROADMAP`
- this report

Only 3 existing documentation lines were removed; each was a status sentence that was replaced.

Two small differences, both stricter:

- `requires_private` checks `exists()` where the old skip checked `is_file()`. A folder at a private path now makes the test run and fail instead of skip.
- On Windows, the new refusal test briefly sets `os.name` to `"posix"` inside `supervise()` only.

### 7.3 Guarantees kept by the manual-clock tests

- **Deadline:** the route's own `asyncio.wait_for` timer still produces the 503. The test proves the request is pending before the budget passes and answered after it. The service's own deadline uses real `monotonic()` and is exercised for real: the started-storage test ends in `ReceiptDeadline`.
- **Cancellation:** the route's cancellation reaches a held dispatch (recorded as `cancelled`). A route that let storage continue was caught.
- **Storage completion:** exactly one call, and the abandoned worker finishes after release.
- **Recovery:** redelivery gives 201 then 200, and nothing extra is stored.
- **Real time:** the real-time bounds are kept where the original test had them, in the body-delay half and in the before-storage test.
- **Gap found:** if the route lost its deadline entirely, the three manual-clock tests and the before-storage test would wait forever instead of failing, because their final wait used the frozen clock. Fixed in D1C (section 8).

### 7.4 The late-commit test

`test_committed_late_acknowledgement_recovers_exactly_on_redelivery` (unchanged on the branch) is unreliable, for the same cause:

- **Normal load:** passed 50 of 50 runs.
- **Contention:** failed 2 of 300 runs, three processes with separate databases. Both times `receive` was never entered, so `committed.wait(timeout=0.2)` failed.
- **Deterministic:** with the worker thread started 60 ms late, it fails every time.

**Correction**, made in D1C (tests only):

- Run the request on `ManualClockLoop` and wait for the commit.
- Check the request is still pending.
- Move the clock past the 0.05 s budget, then keep the original 503 assertion.
- Release, then check `finished`.
- Keep the redelivery assertion `(200, "exact_duplicate")` exactly as it is.

**Checks on the correction:**

- Passed 300 of 300 contended runs and 50 normal runs of the whole module.
- Passes with a 60 ms late worker.
- Fails when storage is never dispatched.

### 7.5 The 24 authorized skips, by reason

| Reason | Count | Tests |
|---|---|---|
| `private artifact not present: release.json` | 10 | `test_policy_lab_api` (9), `test_phase4_integration` (1) |
| `private artifact not present: daily_checkpoint.json` (4 of them also `evaluation_report.json`) | 8 | `test_policy_lab_artifact`, reconstruction compatibility tests |
| `private artifact not present: daily_checkpoint.json, analysis.json` | 1 | `test_experiment_m4b`, released record |
| `set REVIEWBOUND_P3_T5_ARTIFACT_DIRECTORY` | 1 | `test_model_contributions`, real frozen artifact |
| `platform not supported: needs Windows job objects` | 4 | `test_experiment_m4b.SupervisorTests` |

**Effect of the skips on failure detection.** Every skip is decided by a decorator before its test body runs, so a skipped test cannot hide a failure in its own body. Every module's unittest total matched the skip lines the runner read. Every skipped test is still untested in Linux CI, and needs the owner's Windows run with private files.

**Compared with main:** the 19 private skips that CI already accepted are unchanged. The m4b private skip is the same test as before, now with the standard reason. The 4 platform skips are the same tests as before, minus the refusal test that now runs.

### 7.6 Protected material

No change under any of these:

- `docs/blueprint.md`, `FEATURE_CONTRACT*.md`, `EVALUATION_CONTRACT.md`, `M4B_PROTOCOL.md`, `DECISIONS.md`, `PROPOSALS.md`
- `docs/research/evidence`, every model research folder
- `experiments/`, `pipeline/`, `core/`, `api/`, `web/`
- `.github/`, `requirements.txt`, `.gitattributes`

No artifact is tracked in Git (`artifacts/` is ignored), and the cloud task has none. The B1–T7 table, the 22 frontend findings, TB-1 to TB-5 and the open questions in the handover are unchanged.

## 8. D1C: final test hardening

Approved by the owner on 25 December 2026, on the same branch and pull request. Only `tests/test_test_mode_webhooks.py` changed, plus documents.

**Changes**

- **Late-commit test** (`test_committed_late_acknowledgement_recovers_exactly_on_redelivery`):
  - The request runs on `ManualClockLoop`, and the test waits until the commit has happened.
  - It checks the request is still pending, then moves the clock past the 0.05 s budget.
  - Every original assertion is kept: the 503 "receipt deadline exceeded", the worker finishing after release, and redelivery giving `(200, "exact_duplicate")`.
- **`finish_within(task, 2)`:** every response wait that relied on the manual clock is bounded in real time. On timeout it cancels the request and waits for that, bounded by 1 s of real time, so nothing waits forever.
- **`release_on_cleanup`:** every held worker (the original test's `BlockingService`, `CountingStorage` and the late-commit service) is released when the test ends, even after a failed assertion. The cleanup then waits up to 5 s for the worker to finish, so it cannot touch the database during the next test.

**Checks**

- **Route with no deadline at all:** 5 tests fail, the whole module takes 7.0 s, and no AnyIO worker thread is left running. Before D1C, the same mutation hung.
- **Earlier mutation checks, all still holding:**
  - A worker starting 60 ms late passes the original, the started-storage and the late-commit tests.
  - When storage is never dispatched, all three fail.
  - A route that lets storage run after the deadline fails the before-storage test.
- **Repeated runs of the whole module (12 tests):**
  - 50 normal runs and 120 contended runs (three processes, separate databases, 12 busy processes): no failure.
  - The 300 contended runs of the late-commit correction from section 7.4 still apply, because its logic is unchanged.
- **Full public backend suite**, Python 3.14.7 and PostgreSQL 16.16: 425 tests in 48 modules. 401 executed and passed, 24 authorized skips (20 private, 4 platform), 0 failures and 0 unexpected skips. GitHub CI is the PostgreSQL 17 and browser check.
