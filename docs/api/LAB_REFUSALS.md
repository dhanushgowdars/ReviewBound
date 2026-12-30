# Lab refusals, by screen

Every refusal of the historical lab answers and the Policy Lab and research evidence answers, with its status and its exact `detail` text. The synthetic demo's refusals, with their `code`, are in [DEMO_API.md](../DEMO_API.md). Release plan 11.4 asks for the error codes and states of each screen before the lab contract freeze; this file is that list for the lab. `tests/test_lab_refusals.py` checks that every refusal in the lab routes is listed here.

Every answer below has the body `{"detail": "<text>"}` and no other field.

## Any lab route

| Route | Status | Detail | When |
|---|---|---|---|
| Any | 422 | `request validation failed` | A malformed request, or a value outside a typed field's limits (such as a reason over 2,000 characters, an Idempotency-Key over 200, or a list page's `limit` outside 1 to 100 or a negative `offset`) |
| Any | 500 | `request failed` | An unexpected error; no internals are returned |
| Any `/replays` or `/cases` route | 503 | `historical runs are unavailable` | The check that the database holds no demo runs could not run (`historical_only`) |
| Any `/replays` or `/cases` route | 404 | `replay not found` | The database holds demo runs, so the historical routes are hidden |

## Lab practice: the replay, the review list and the case (screen 9)

| Route | Status | Detail | When |
|---|---|---|---|
| `POST /replays`, `GET /replays/{id}/summary`, `GET /replays/{id}/events`, `POST /replays/{id}/advance`, `POST /replays/{id}/complete`, `GET /cases`, `GET /cases/next-undecided` | 404 | `replay not found` | No such run, or the database holds demo runs (the historical routes are hidden then) |
| `POST /replays`, `GET /replays/{id}/events`, `GET /cases`, `GET /cases/next-undecided`, `GET /cases/{id}`, `GET /cases/{id}/investigation` | 409 | `replay is unavailable` | The run is not in a state that allows this answer |
| `POST /replays/{id}/advance` | 409 | `playback advancement conflict` | The expected cursor is not the current one, or the target is not the next payment |
| `POST /replays/{id}/advance` | 503 | `playback advancement unavailable` | The database could not take the step; safe to repeat with the same body |
| `POST /replays/{id}/complete` | 409 | `replay cannot be completed` | The run is not active, or the confirmation is missing |
| `POST /replays/{id}/complete` | 503 | `replay completion unavailable` | Safe to repeat |
| `GET /cases/{id}`, `GET /cases/{id}/investigation`, `POST /cases/{id}/decisions`, `POST /cases/{id}/reveal` | 404 | `case not found` | No such released case in this run |
| `GET /cases/{id}/workflow-state`, `GET /cases/{id}/revealed-outcome` | 404 | `case workflow not found` | No such case in this run |
| `GET /cases/{id}/workflow-state` | 409 | `case workflow unavailable` | The run is not readable now |
| `GET /cases/{id}/revealed-outcome` | 409 | `revealed outcome unavailable` | No decision and reveal saved yet |
| `POST /cases/{id}/decisions`, `POST /cases/{id}/reveal` | 413 | `request too large` | The body is over 16 KB; nothing is saved |
| `POST /cases/{id}/decisions`, `POST /cases/{id}/reveal` | 422 | `Idempotency-Key is required` | The header is missing or blank |
| `POST /cases/{id}/decisions` | 409 | `decision conflict` | A decision is already saved, the key was used with another body, or the run is not active |
| `POST /cases/{id}/decisions` | 503 | `decision unavailable` | Safe to repeat with the same key and body |
| `POST /cases/{id}/reveal` | 409 | `reveal conflict` | No decision saved yet, or the key was used with another body |
| `POST /cases/{id}/reveal` | 503 | `reveal unavailable` | Safe to repeat with the same key and body |

## Lab debrief: missed cases and the debrief (screen 10)

| Route | Status | Detail | When |
|---|---|---|---|
| `GET /replays/{id}/missed-cases`, `GET /replays/{id}/debrief` | 404 | `replay not found` | As above |
| `GET /replays/{id}/missed-cases` | 409 | `completed-period review is unavailable` | The run is not completed |
| `GET /replays/{id}/debrief` | 409 | `the debrief opens only after the run is completed` | The run is not completed; no outcome is read |
| `GET /replays/{id}/debrief` | 503 | `debrief unavailable` | The rows read do not reconcile with the run's declared and saved counts (a payment without its score or outcome, a payment, recommendation or decision outside the declaration, or a day's review list that is not the policy's share); nothing is served |

## Policy Lab with the cost calculator (screen 11)

| Route | Status | Detail | When |
|---|---|---|---|
| `GET /evaluations/{release_id}`, `POST /policies/simulate` | 404 | `release not found` | Unknown release |
| `GET /evaluations/{release_id}`, `POST /policies/simulate` | 503 | `policy lab release unavailable` | The private D-009 release file is not on this computer, or fails its check. Always so in the public demo |
| `POST /policies/simulate` | 422 | `invalid policy scenario` | A value outside the allowed ranges |
| `POST /policies/simulate`, `POST /policies/review-economics` | 413 | `request too large` | The body is over 16 KB |
| `GET /policies/budget-comparison` | 503 | `policy lab comparison unavailable` | The committed result file is missing, malformed, or not the recorded file |
| `POST /policies/review-economics` | 422 | A fixed reason from `core/review_economics.py`, such as `review_cost must be zero or more`, or `these assumptions are outside the range the calculator handles` | Assumptions out of range; the reason names the input, never a value |

## Evidence (screen 7)

| Route | Status | Detail | When |
|---|---|---|---|
| `GET /evaluations/research-evidence` | 503 | `research evidence unavailable` | A committed result file is missing, malformed, or not the recorded file (its SHA-256 differs) |
