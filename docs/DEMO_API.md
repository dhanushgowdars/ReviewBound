# Demo API and visitor sessions

This reference describes how a visitor receives a private demo run, and what the `/demo` API accepts and returns. The API was built in T2b under D-010, and the released website uses it. For the demo's data and scoring, see [SYNTHETIC_DEMO.md](SYNTHETIC_DEMO.md).

## Design

- One API uses two databases. Historical routes use `REVIEWBOUND_DATABASE_URL`. Every `/demo` route uses `REVIEWBOUND_DEMO_DATABASE_URL`. Without the second one, `/demo` answers `demo_unavailable` and everything else works as before.
- `api/services/demo_sessions.py` decides who may use which run and how runs begin. Reading cases, deciding, revealing and completing use the same services as historical runs. No review rule is duplicated.
- Migration 0006 adds `demo_sessions`, `demo_session_tokens` and `demo_runs`. None can be deleted, and a run can only be marked ready, once.
- Historical routes answer 404 for every run if their database holds demo runs. A wrong setting therefore cannot open demo runs without a session.

## Lifecycle

| Session status | Meaning |
|---|---|
| `not_started` | No cookie, or an unknown one |
| `active` | Has a current run |
| `expired` | 24 hours have passed since the start, or one hour with no saved decision (TB-1). Its runs can no longer be opened, but the records stay. |

| Run state | Meaning |
|---|---|
| `preparing` | Creation was interrupted. Calling `POST /demo/start` again finishes it. |
| `in_review` | Both cases are released |
| `ready_to_complete` | Both decisions and both reveals are saved |
| `completed` | Finished, with a completion receipt |

A new run always has 200 payments, two released cases, no decisions, no reveals and the 1% policy.

## Requests

The website sends these to `/api/demo/...`; the API sees `/demo/...`. Every response has `Cache-Control: no-store`, including the framework's own 422, 405 and 500 answers on `/demo` paths (fixed 28 December 2026).

| Request | Body and headers | Returns |
|---|---|---|
| `GET /demo/session` | none | `DemoSession`. Always 200 while the demo is available. |
| `POST /demo/start` | `{}`, header `Start-Key` | `DemoSession`. Starts or resumes. Sets the cookie when a session is created. |
| `POST /demo/start-again` | `{"after_replay_id", "confirm_new_run": true}` | `DemoSession` with the new run |
| `GET /demo/runs/{run}` | none | `DemoRun`: counts, state and receipts |
| `GET /demo/runs/{run}/cases` | `limit`, `offset` | `CasePage` |
| `GET /demo/runs/{run}/cases/{case}` | none | `CaseResponse` with evidence and explanation |
| `GET /demo/runs/{run}/cases/{case}/workflow-state` | none | Saved decision and reveal receipt, without the outcome |
| `POST /demo/runs/{run}/cases/{case}/decisions` | `{"action", "reason"}`, header `Idempotency-Key` | `DecisionResponse`. The reason is required, at most 2,000 characters. |
| `POST /demo/runs/{run}/cases/{case}/reveal` | `{}`, header `Idempotency-Key` | `DemoOutcome` |
| `GET /demo/runs/{run}/cases/{case}/revealed-outcome` | none | `DemoOutcome`, only after the reveal |
| `POST /demo/runs/{run}/complete` | `{"confirm_end_active_review": true}` | `DemoRun` with its completion receipt |
| `GET /demo/runs/{run}/missed-cases` | `limit`, `offset` | `DemoMissedCasePage`, only after completion |
| `GET /demo/runs/{run}/cases/{case}/investigation` | none | `InvestigationResponse`: facts with their status, reasons, behaviour, checks, the evidence brief, earlier payments on the card in this run, and the case's own history. Never an outcome. Added in step 3 |
| `GET /demo/runs/{run}/next-case` | `after` (optional case ID) | `NextCaseResponse`: the next case with no decision, in queue order, or `none_left`. Added in step 3 |
| `GET /demo/runs/{run}/debrief` | none | `DemoDebriefResponse`, only after completion: invented positives found, reviews not needed and positives missed, a few examples of each, and the counts at the four budgets. Added in step 4 |

`action` is `dismiss`, `investigate` or `escalate`.

Example of `DemoSession`, shortened:

```json
{
  "evidence_source": "synthetic",
  "context": "Synthetic demo: invented payments",
  "status": "active",
  "expires_at": "2026-12-24T10:00:00Z",
  "can_start_again": false,
  "current_run": {
    "replay_id": "…", "run_number": 1, "state": "in_review", "active_budget": "0.01",
    "payments": 200, "released_cases": 2, "decisions_recorded": 1, "outcomes_revealed": 0,
    "cases": [{"recommendation_id": "…", "daily_rank": 1, "decision": {"…": "…"}, "reveal": null}],
    "completion": null
  },
  "earlier_runs": []
}
```

**Outcome naming.** The database and historical API call the answer `historical_outcome`. Demo responses call it `synthetic_outcome` and add `"outcome_basis": "invented_for_demo"`. The historical contract did not change.

## Error responses

Every refusal has `{"detail", "code"}`. Use `code` in the website, not the text. A badly formed request is 422 with only `detail`.

| Status | Code | Expected client behaviour |
|---|---|---|
| 401 | `session_required` | Show Start |
| 401 | `session_expired` | Say the session ended, and show Start |
| 403 | `wrong_origin` | Configuration error. Not expected for a visitor. |
| 404 | `not_found` | Reload the session. Same answer for another visitor's run, the base run and an unknown ID. |
| 409 | `run_preparing` | Call start again to finish preparation |
| 200 | `state: preparing` on start | Another click of this visitor is preparing the run. Read the session again in a moment, and repeat start after a few seconds |
| 409 | `run_not_finished` | Reload the run and show what is left |
| 409 | `debrief_not_ready` | The run is not completed yet. Show what is left, then complete it |
| 409 | `confirmation_required` | Ask for confirmation |
| 409 | `run_superseded` | A newer run exists. Reload the session. |
| 409 | `run_limit_reached` | Say this session has used its five runs |
| 409 | `start_key_used` | Make a new key and retry once |
| 409 | `conflict` | Reload the case's workflow state and show what is saved |
| 411, 413 | `length_required`, `too_large` | Not expected from the website |
| 429 | `too_many_starts` | Say to wait. `Retry-After` is 60 seconds. Sent when the whole demo, or this address, has started too many demos, or when no preparation slot is free within 5 seconds |
| 503 | `demo_full` | Say the demo is full and to try later |
| 503 | `demo_unavailable` | Say it is unavailable, and offer Retry. A preparation that took too long also ends here; the next start finishes it |

## Retries and lost responses

**First start, before a cookie exists.** The browser makes a random `Start-Key` (32 to 128 letters, digits, `-` or `_`) and keeps it until a start succeeds. All tabs must share it, so store it in `localStorage`. Requests with the same key reach the same session and run. Each response gives a different working cookie, so it does not matter which one the browser keeps.

The key works for 10 minutes and can issue at most 10 cookies. During that time it can open the session, so treat it like a password: never put it in a URL or a log, and delete it after success. Only its hash is stored.

**Interrupted creation.** The session and run are reserved first, in one transaction. The payments, explanations and release of the day follow, and each step can be repeated. The run is marked ready last.

**Simultaneous clicks (TB-2).** A request first takes the visitor's run row lock, without waiting. If another request of the same visitor holds it, this one answers at once with 200 and `state: preparing`, and uses no preparation slot. Only the holder then waits up to `PREPARATION_SLOT_WAIT_SECONDS` for one of the `MAX_PARALLEL_STARTS` slots, so one visitor's clicks use at most one slot and other visitors can still prepare. Every statement and lock wait of a preparation ends after `PREPARATION_SECONDS`; the visitor sees `demo_unavailable`, and the next start finishes the run.

**Decision and reveal.** Repeat the same request with the same `Idempotency-Key` to get the saved result. A different answer for a decided case gets 409, and the saved one stays.

**Completion and start again.** Repeating either returns the same result. `after_replay_id` names the run the visitor just finished, so a double-click adds one run, not two.

## Security

- The cookie holds a random 256-bit token. It is `HttpOnly`, `SameSite=Strict` and `Path=/`. Only its SHA-256 is stored, and it never appears in a URL, body or log.
- By default the cookie is `Secure` and named `__Host-reviewbound_demo`. `REVIEWBOUND_DEMO_COOKIE_SECURE=false` allows plain HTTP, but then the API serves only `localhost`, `127.0.0.1` and `::1`. A deployed site cannot use the weaker setting by mistake.
- Every write needs an `Origin` that matches `Host`, or one listed in `REVIEWBOUND_DEMO_ALLOWED_ORIGINS`. A missing `Origin` is refused. A reverse proxy must pass on the original `Host`.
- Every run and case request checks ownership in the database first.
- **Addresses (TB-1).** Starts are counted per address in memory only: never saved, never logged, and the oldest are dropped beyond `MAX_TRACKED_ADDRESSES`. The address is the direct connection's. **`X-Forwarded-For` is not trusted**, because which proxy to trust is decided at hosting (stage 10). Behind a proxy, every visitor shares the proxy's address until then. The API runs as one process, so the counts are that process's.
- **Unexpected errors (TB-4)** are logged with the exception type and the file, line and function in ReviewBound's own code where it happened. Never the message, which can hold a token, key, reason, address or ID. The visitor sees `demo_unavailable`.
- **Historical routes (TB-3)** answer 503 `historical runs are unavailable` with no data when their own check of the main database fails. The failure is not remembered, so the next request checks again.
- Completion needs both reveals. The shared completion service checks it, and so does a database trigger, so no other route can get around it. Historical completion is unchanged.

## Measured performance and configured limits

Measured on the development machine with `scripts/measure_demo.py`, which uses a throwaway database:

| Measurement | Result |
|---|---|
| Start, one visitor | median 0.44 s, max 0.51 s |
| Start, 12 at once | median 1.81 s, max 1.98 s, 6.5 per second |
| Read a session | median 196 ms, mostly opening new database connections |
| Storage | about 227 KB per run after compaction |

| Setting (`REVIEWBOUND_DEMO_…`) | Default | Why |
|---|---|---|
| `SESSION_SECONDS` | 86,400 | One day to finish a review of a few minutes |
| `MAX_ACTIVE_SESSIONS` | 200 | Above the expected number of evaluators |
| `MAX_STORED_RUNS` | 1,000 | About 221 MB |
| `MAX_RUNS_PER_SESSION` | 5 | About 1.1 MB per visitor |
| `MAX_STARTS_PER_MINUTE` | 30 | Far below the measured 6.5 per second |
| `MAX_PARALLEL_STARTS` | 4 | Each start uses several database connections |
| `MAX_STARTS_PER_ADDRESS_PER_MINUTE` | 6 | Allows repeated clicks by one person and restricts scripts (TB-1) |
| `MAX_STARTS_PER_ADDRESS_PER_HOUR` | 20 | Enough to show the demo to a small group from one network |
| `MAX_TRACKED_ADDRESSES` | 10,000 | Bounds the memory the counts use |
| `UNUSED_SESSION_SECONDS` | 3,600 | A session with no saved decision gives up its place after an hour. One with a decision keeps the full day |
| `PREPARATION_SECONDS` | 60 | A start takes about 0.5 s alone and 2 s when busy, so a minute means it is stuck (TB-2) |
| `PREPARATION_SLOT_WAIT_SECONDS` | 5 | How long a start waits for a free slot before `too_many_starts` |
| `START_KEY_SECONDS` | 600 | Long enough to retry, short enough to limit a leaked key |

`DATABASE_URL`, `DATABASE_NAME` (default `reviewbound_demo`), `COOKIE_SECURE` and `ALLOWED_ORIGINS` use the same prefix.

## Maintenance

Saved decisions, reveals and audit records cannot be deleted, so expired sessions keep using space. Nothing is ever cleared automatically.

When storage is full, new visitors see `demo_full`. Current visitors can still finish. To clear it, rebuild the whole demo database. **This permanently removes every visitor's demo record**, so confirm that it is not in use first:

```powershell
.venv\Scripts\python.exe scripts/local_app.py setup-demo --replace
```

That command only touches `reviewbound_demo`. A hosted equivalent belongs with public hosting, which requires a separate decision by the project owner.

## Known limitations

- Per-address limits count the direct connection only. Behind a proxy they count the proxy, until hosting decides which proxy to trust.
- A visitor who clears cookies loses access to their run. There is no login to recover it.
- After 24 hours a finished run can no longer be opened by its visitor, and after one hour if no decision was saved.
- The database is checked once per API process. Restart the API after pointing it at a different one.

## Contract changes after the freeze

The demo contract was frozen at `97fbc3c`. The main later changes are listed here.

**Change after the freeze (step 3 of D-028, WP-4 part A).** Two routes were added and nothing that existed changed, so every answer frozen at `97fbc3c` is still given in the same shape. Screens affected: the case screen (evidence brief, reasons, facts shown as missing or not recorded) and the queue (next undecided case). In an invented payment, `card2` to `card5` and `addr2` are not part of the data at all: the investigation answer marks them `not_recorded`, so only `missing_fields` count as missing. The case answer still returns them as `null`. Examples: [lab-examples.json](api/lab-examples.json).

**Change after the freeze (step 4 of D-028, WP-4 part B).** One route was added, `GET /demo/runs/{run}/debrief`, with one refusal code, `debrief_not_ready`. Nothing that existed changed. Screen affected: the debrief. It is refused until the run is completed, and another visitor's run gets the same 404 as any unknown ID. Its counts come only from the run's saved scores, saved review list and invented outcomes: for each budget (0.5%, 1%, 2%, 5%) the list holds `floor(budget × 200)` payments in the shared ranking order, so the figures equal the table in [SYNTHETIC_DEMO.md](SYNTHETIC_DEMO.md#what-each-budget-finds). Field names are neutral (`found`, `unnecessary`, `missed`); `wording` gives the words to show, which say synthetic, name the points formula and never say fraud. The historical lab has the same answer at `GET /replays/{run}/debrief`. The research evidence (`GET /evaluations/research-evidence`) and the Policy Lab chart and calculator (`GET /policies/budget-comparison`, `POST /policies/review-economics`) are historical or the reader's own assumptions, read only committed files, are labelled as such, and answer beside the demo.

**Hosting isolation (28 December 2026, `duet/s4-hardening`).** When the API runs as the synthetic demo (both database settings on the demo database, as `scripts/local_app.py demo` sets up), only the routes above, the research evidence and the Policy Lab answer. Every merchant, reviewer, Test Mode, historical-run and documentation route (`/docs`, `/redoc`, `/openapi.json`) answers 404 before any database read, under any root path. No demo route changed.

**Score label (28 December 2026, `duet/s4-demo-label`).** By decision of the project owner, `risk_score_interpretation` for the synthetic source reads "Demo points total" (before: "demo points total, not a probability"). Screens affected: the demo case, review list and missed cases. No field or route changed.

**Debrief reconciliation (28 December 2026, pull request 32).** `GET /demo/runs/{run}/debrief` answers `demo_unavailable` (503) if the run's saved rows do not reconcile with its declared counts. No field or route changed.

**Page limits (28 December 2026, pull request 33).** On `GET /demo/runs/{run}/cases` and `GET /demo/runs/{run}/missed-cases`, `limit` is 1 to 100 and `offset` is 0 or more, as the typed schema has said since phase 3; a value outside them now answers 422 `request validation failed`. The website asks for 10 cases a page and at most 100 missed cases, so it is not affected. No field or route changed.
