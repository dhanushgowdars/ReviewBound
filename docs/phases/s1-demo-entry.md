# S1: one-click demo

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).


**Status: merged** in pull requests 22 and 23, 27 December 2026. The visual acceptance check is closed (30 December 2026, D-030). This is step 1 of [D-028](../V1_RELEASE_PLAN.md#1110-correction-of-27-december-2026-d-028): part A first, then parts B and C, then the [reproducible setup](wp06-demo-store-setup.md). Each part starts after the project owner's approval. Before D-028 the [ten-stage order](../V1_RELEASE_PLAN.md#111-the-ten-stages) put it later.

| Part | Stage | Branch | Can start |
|---|---|---|---|
| **A.** Backend: TB-1 to TB-4 | 8 | `duet/s1-demo-backend` | At once (D-028, step 1). No dependency |
| **B and C.** Website and its browser check | 9 | `duet/s1-demo-entry` | After part A is merged and the owner has recorded the demo API freeze in `docs/PROGRESS.md`. Under D-028 that freeze is [DEMO_API.md](../DEMO_API.md) as part A leaves it, by the rule of the [contract freeze](../V1_RELEASE_PLAN.md#114-contract-freeze-between-stages-8-and-9) |

**Implementation:** The cloud AI agent, from the current private `main`. **Authority:** D-010, D-022, D-028. **Replaces:** T2c. **Size:** 2.5 to 4 agent hours in all.

## 1. Goal

A new visitor reaches a labelled synthetic case with one action, can complete both cases, refresh at any point and start again. The same work prepares the demo backend for later hosting.

## 2. Reference documents

1. AGENTS.md and the workflow
2. [Release plan, section 7](../V1_RELEASE_PLAN.md#7-t2c-work-order): the detailed steps, states and "done when" list. **It is part of this task.** One line there is superseded: TB-1 to TB-4 require backend changes
3. [DEMO_API.md](../DEMO_API.md) and [SYNTHETIC_DEMO.md](../SYNTHETIC_DEMO.md)
4. [T1 audit](../research/2026-12-23-t1-frontend-audit.md#findings-tracker)

## 3. Scope

### Part A: backend, stage 8

| ID | Change | Done when |
|---|---|---|
| **TB-1** | A limit per address, beside the global ones. Unused sessions give up their place sooner | One address over its limit gets 429 `too_many_starts`, while another can still start. A session with no saved decision frees its place well before 24 hours. A visitor who has decided keeps the full day |
| **TB-2** | Take the visitor's row lock **before** a preparation slot, without waiting for it. Add time limits | Ten simultaneous clicks by one visitor use at most one slot, and another visitor can still prepare. A stuck preparation ends with `demo_unavailable`, and the next start finishes it |
| **TB-3** | `historical_only` in `api/main.py` answers 503 when its own check fails | No historical run route returns data when the check fails. Tested on every route it guards |
| **TB-4** | `demo_errors` logs where an unexpected error happened | The log has the exception type, file, line and function. A test proves it has no message, token, key, reason, address or ID. The visitor still sees 503 |

**Limits on the design**

- **No migration.** Session rows cannot be changed, so work out "unused" when reading. Number 0007 is reserved for stage 3.
- Count addresses in memory only. Never save or log one. The app runs as one API process.
- Use the address of the direct connection. **Do not trust `X-Forwarded-For`.** Which proxy to trust is decided at hosting, in stage 10. DEMO_API.md documents this.
- Bound the memory: old addresses must be dropped.
- New limits go in `DemoSettings`, with defaults and reasons in DEMO_API.md. Suggested: 6 starts a minute and 20 an hour per address, and 1 hour for an unused session.
- A second click may now get `state: preparing` with a 200. It is already in the API. If `test_first_clicks_at_the_same_moment_make_one_run` or a similar test needs changing for that, keep its guarantee, one session and one run, and name the change in the pull request.

### Part B: website, stage 9

Steps 1 to 11 of the release plan, section 7. In short:

- "Start demo" is the main action, or "Resume demo". The replay ID form moves into a closed "Operator" section.
- One set of review screens with two sources of calls. No copied `ReplayQueue` or `CasePanel`.
- Every state in the release plan's table has a screen.
- While `preparing`, read the session again at short intervals. After a few seconds, repeat start.
- Every demo view says it is synthetic. None says IEEE-CIS, LightGBM or fraud.

**Findings to fix**

| ID | Part in S1 |
|---|---|
| B1 | All |
| B9 | "Resume" step at 320 px |
| B10 | Shared colours |
| B11 | "Open prepared run" and "Change run" |
| P5 | Entry and queue wording |
| P7, P8, P9 | All |

### Part C: browser check in CI, stage 9

The cloud environment cannot install Chromium, and today's CI browser tests use prepared answers. So:

1. Add one CI job with PostgreSQL 17, the demo database from `local_app.py setup-demo` or its functions, the real API and the website.
2. Run one new Playwright file, `web/tests/demo_entry.spec.ts`, at 1440×900 and 390×844.
3. Save its screenshots as a CI artifact. They show invented data only.
4. Keep the existing two jobs as they are. No secret. Pin any new action by its full commit.

## 4. Files

| May change | Must not change |
|---|---|
| `web/src/`, `web/tests/`, `web/package.json` only if unavoidable | `core/`, `pipeline/`, `experiments/` |
| `api/routes/demo.py`, `api/services/demo_sessions.py`, `api/config.py`, `api/main.py` | `api/migrations/`, `api/schemas.py`, historical services |
| `api/demo_schemas.py`, only to describe an existing answer | Contracts, `blueprint.md`, `DECISIONS.md`, frozen evidence |
| `tests/test_demo_sessions.py`, one new test file if clearer | Any other existing test, unless named in the pull request |
| `.github/workflows/ci.yml`, one added job | `requirements.txt` |
| `scripts/local_app.py`, only if the CI job needs it | `scripts/n3_package.py` |
| `docs/DEMO_API.md`, T1 audit status, `REQUIREMENTS.md`, `PROGRESS.md`, release plan status | Everything else in `docs/` |

Any other change requires a task amendment.

## 5. Out of scope

- The debrief and four-budget comparison (S11), case reasons and the decision form (S6), TB-5 (S8).
- Merchant orders, rules, live queue or refunds.
- Hosting, HTTPS setup or a public address.
- Any model, N3, dataset, Razorpay or LLM call.
- A redesign. Keep the white and blue look and the four screens.

## 6. Tests

Write the failing tests first.

| Where | Must cover |
|---|---|
| Backend | Each "done when" of Part A, with real simultaneous requests for TB-1 and TB-2 |
| Vitest | Every state in the release plan's table, the start key's life, lost responses, labels, and button names for B11 |
| Playwright, real API | Start, both decisions and reveals, refresh after each step, complete, start again. Two tabs and a double-click give one run. A keyboard-only start |
| Existing | All backend, frontend and browser tests still pass |

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
cd web && npm run typecheck && npm test && npm run build
```

## 7. Accepted when

Part A alone: points 2, 3 (existing jobs), 5 and 6. Parts B and C: all of them.

1. Everything in "Done when" in the release plan, section 7, holds.
2. TB-1 to TB-4 pass their checks.
3. CI passes on the final commit, with the new job.
4. No outcome appears before its reveal, on any route or screen.
5. DEMO_API.md matches the new behaviour.
6. The pull request has the handoff note, and lists any changed test.

**Local browser check before merging, by the owner or the local AI agent:** run the app, open the demo at 1440×900, 390×844, 320 px and 200% zoom, and check that a historical replay still opens. Findings close only then, with date and screenshot. Screens with real dataset rows stay out of Git.

**Merge:** after independent review and the owner's approval. The active-work table is then updated. The next step needs a separate approval.
