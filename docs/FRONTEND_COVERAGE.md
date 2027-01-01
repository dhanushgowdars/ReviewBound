# Frontend coverage register

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](README.md).

**Scope.** This register maps every backend feature and API route to its place in the website, with the check that verified it. It was maintained through parts 5.0 to 5.5 and step 6, and set up before part 5.0 at the project owner's request of 29 December 2026 ([D-029](DECISIONS.md#d-029-concept-d-and-the-frontend-acceptance-contract)). The design is in the [addendum](FRONTEND_DESIGN_ADDENDUM.md), the task in [WP-7](phases/wp07-desk-frontend.md), and the requirements in [REQUIREMENTS](REQUIREMENTS.md).

## 1. Rules

1. No row is deleted. A row that is not shown keeps its reason.
2. A row is **Integrated** only when the new screen works with the real API, and the evidence column names the check. A test with prepared answers is not enough.
3. Leaving a feature off a screen removes nothing from the backend. Its code, results and tests stay.
4. Each part updates its rows before its pull request is ready.
5. Before the frontend is called complete, all 91 features, all 56 routes and the ten points of section 2 are checked again, on the synthetic and on the historical journey.

| Kind | Meaning |
|---|---|
| User-facing | A person sees or uses it |
| Research-only | Shown as research, never as a live feature |
| Internal | Works behind the screens |
| Disabled | Built and switched off. Needs the project owner's approval |
| Frozen | Merchant desk, kept as built (D-028) |
| Deferred | Not built, not adopted or replaced |

| Integration | Meaning |
|---|---|
| Not started | No screen uses it yet |
| On the present screen | It works today with the real API, in the look before the part named in the row |
| Integrated | The approved screen uses it with the real API, with evidence |
| Not needed | No screen is planned. The row says why |

## 2. Required explanations in the frontend

| # | Point | Where | Part | State |
|---:|---|---|---|---|
| 1 | The Track 02 problem and the solution | Entry | 5.1 | Done. Accepted by the owner on 29 December 2026 |
| 2 | The complete review workflow | Entry, Workspace, Debrief | 5.1 to 5.3 | Done on the demo: entry (5.1), review of a payment (5.2), debrief (5.3), all on the real demo API. The real historical run: passed (step 6) |
| 3 | Dataset, features and model research | Research, methodology | 5.5 | Done: six steps with drawings, details and records (5.5) |
| 4 | Historical investigations ranked by the model | Workspace, historical run | 5.1, 5.2 | Done (5.1, 5.2). The real historical run: passed (step 6) |
| 5 | Explainable ranking and evidence | Workspace | 5.2 | Accepted by the owner on 29 December 2026, subject to the recorded limits. The real historical run: passed (step 6) |
| 6 | Human decisions and permanent audit records | Workspace, Debrief | 5.2, 5.3 | Accepted by the owner on 29 December 2026, subject to the recorded limits. The debrief lists every decision with its receipt (5.3) |
| 7 | Capacity trade-offs and the cost of false positives | Debrief, Policy Lab | 5.3, 5.4 | Done: four capacities of the finished run (5.3), four capacities on development days and the cost of a review (5.4), all on the real API |
| 8 | Held-out precision, recall, comparisons and uncertainty | Research | 5.5 | Done: from the API (5.5) |
| 9 | Both failed acceptance limits, and the decisions that followed | Entry, Research | 5.1, 5.5 | Done: entry (5.1) and Research (5.5) |
| 10 | Synthetic practice, historical research and Test Mode kept apart | Every view | 5.0 to 5.5 | Done: every view names its source, and no page mixes two (5.0 to 5.5, checked in step 6) |

## 3. The 91 backend features

Source: the backend feature inventory made for the design work at `d56bbdf`. "Data" is what the API or the committed documents can really give.

| ID | Feature | Requirement | Backend | API | Data | Page and component | Part | Kind | Integration | Evidence |
|---|---|---|---|---|---|---|---|---|---|---|
| BF-01 | Dataset intake and inventory | F1, FA-01 | Built, internal | – | Aggregate counts only: 590,540 payments, 20,663 fraud labels | Research: methodology, dataset | 5.5 | Research-only | Integrated | 5.5: the first step of the methodology: counts, fraud share, source. `methodology.test.tsx` compares it with the committed record |
| BF-02 | Chronological split | F2, FA-01 | Built, internal | – | Day ranges (development 102 to 140, held-out 142 to 181) | Research: methodology, time order. Policy Lab: day range | 5.4, 5.5 | Research-only | Integrated | 5.4: development days. 5.5: the three periods on one line of days, to scale. `methodology.test.tsx` compares it with the committed record |
| BF-03 | Complete-day cohorts | F5, F6, FA-01 | Built, internal | – | 39 development days, 40 held-out days | Research and Policy Lab: day range beside each result | 5.4, 5.5 | Research-only | Integrated | 5.4 and 5.5: the day range beside each result, and why some days are not scored |
| BF-04 | Point-in-time features for A0 | F2, FA-01 | Built, internal | – | History values appear inside `behaviour` and `explanation` | Research: methodology. Workspace: the values inside Behaviour | 5.2, 5.5 | Research-only | Integrated | 5.2: the values in Behaviour. 5.5: a drawing of what a payment may use, and the inputs by group. `methodology.test.tsx` compares it with the committed record |
| BF-05 | N3 features (38 inputs) | B1.1, FA-03 | Built, research | – | Nothing in the product | None for a case. Research: methodology names it as an experiment | 5.5 | Research-only | Integrated | 5.5: how values are prepared, and what was left out and why, in the methodology |
| BF-06 | Preprocessing | F2 | Built, internal | – | Version and hash in `provenance` | Workspace, Audit: version and hash | 5.2 | Internal | Integrated | 5.2: version and hash in the technical evidence of each case, real demo API |
| BF-07 | Amount rule baseline | F3, FA-27 | Built, internal | – | Its results at 4 budgets and on the held-out days | Policy Lab: comparison. Research: held-out result | 5.4, 5.5 | Research-only | Integrated | 5.4 and 5.5: its results at four capacities and on the held-out days, from the API |
| BF-08 | Logistic regression and shallow tree baselines | F4 | Built, research | – | Totals exist in `docs/MODEL_COMPARISON.md` only. No route returns them | Research: methodology, in words. No route gives its figures, so none is typed | 5.5 | Research-only | Integrated | 5.5: all seven simple models, found and false positives. `methodology.test.tsx` compares it with the committed record |
| BF-09 | LightGBM training and selection (A0) | F4, FA-01 | Built, internal | – | Model name and version | Research: methodology and held-out result. Workspace: model name | 5.2, 5.5 | Research-only | Integrated | 5.2: model name. 5.5: the 16 settings, how one was chosen, weak points and the held-out result. The real prepared run: step 6 |
| BF-10 | Stability, ablation and identity slices | F6, FA-01 | Built, research | – | None in the product | Research: methodology, in words. No route | 5.5 | Research-only | Integrated | 5.5: weak points of A0 and the identity groups, in words. No route |
| BF-11 | Evaluation at a fixed review budget | F6, FA-27 | Built, internal | – | All measured figures in Policy Lab and Evidence | Policy Lab: comparison. Research: evaluation | 5.4, 5.5 | Research-only | Integrated | 5.4 and 5.5: the same number of reviews for each method, from the API |
| BF-12 | Uncertainty intervals (paired day bootstrap) | F6, P6 | Built, internal | – | 95% interval for each measure and each difference | Policy Lab and Research: interval marks and tables | 5.4, 5.5 | Research-only | Integrated | 5.4 and 5.5: interval marks to scale, every interval in a table, and how they are made |
| BF-13 | Held-out final test (S5) | FA-02, F7, S5 | Built, internal | Served by `GET /evaluations/research-evidence` | N3 404, A0 381, amount rule 45 found in 1,106 reviews each. N3 failed both limits | Research: held-out result, both failures. Entry: research section | 5.1, 5.5 | Research-only | Integrated | 5.1: entry. 5.5: all three methods, both failed limits, every interval, the differences and the closed test, from the API |
| BF-14 | Bridge test of simple behaviour rules | FA-20, FA-01 | Built, internal | Served by `GET /evaluations/research-evidence` | At 1%: rules 69, amount rule 65, A0 542, N3 599, chance about 45 | Research: behaviour rules | 5.5 | Research-only | Integrated | 5.5: tested rules, rules that could not be tested, four capacities, chance, and the fixed wording, from the API |
| BF-15 | Model research harness (M2, M3, M4B) | FA-01 | Built, research | Its M4B totals are served in `development` | N3 against A0 on development days | Research: development results and methodology | 5.5 | Research-only | Integrated | 5.5: development results from the API; setups, seeds, settings and CatBoost (never trained) in the methodology. `methodology.test.tsx` compares it with the committed record |
| BF-16 | CatBoost laboratory | F4 | Built, research | – | Nothing | None. It was never trained on project data | None | Research-only | Not needed | – |
| BF-17 | N3 package and checks | B1.2, FA-01 | Built, research | – | Status words only: "evaluated, not adopted" | Research: the words "evaluated, not adopted" | 5.5 | Research-only | Integrated | 5.5: "Evaluated, not adopted" and "It stays inactive" |
| BF-18 | Verified model loader and catalogue | FA-08, B1.3 | Built, internal | – | The refusal sentence: "No trained model is available for this payment." | None. The web API never opens a model file | None | Internal | Not needed | – |
| BF-19 | Offline A0 scoring and replay preparation | F8, FA-03 | Built, internal | – | All historical scores the API returns | Workspace: the prepared historical scores | 5.2 | Internal | Integrated | 5.2: saved scores as a "ranking score", "Scored offline by A0". Seen on the real API with invented rows in the historical format. 6: passed on the [real run, step 6](results/journeys/2026-12-29-journeys.md) |
| BF-20 | Model explanations for a case | F8, FA-14, T3a | Built | `GET /cases/{id}` (`explanation`) | Strongest inputs that raised or lowered the score | Workspace: score flow and bar chart | 5.2 | User-facing | Integrated | 5.2: flow and bar chart from the saved parts on the real demo API. Historical steps and "No saved explanation" with invented rows. 6: passed on the [real run, step 6](results/journeys/2026-12-29-journeys.md) |
| BF-21 | Daily 1% review policy | F5 | Built | Result in `daily_rank`, `daily_capacity`, `selection_reason` | Rank 4 of 31, and why it was chosen | Workspace: queue and rank. Entry: review capacity | 5.1, 5.2 | User-facing | Integrated | 5.1: 1% session kept apart from the preview. 5.2: rank, places of the day, the 1% line and the saved selection sentence, real demo API |
| BF-22 | Open a prepared replay | F8 | Built | `POST /replays` | Kind, days, payments, position, state | Entry: open a prepared run | 5.1 | User-facing | Integrated | 5.1: opening by ID, and the 404 of a demo server explained in a browser. 6: passed on the [real run, step 6](results/journeys/2026-12-29-journeys.md) |
| BF-23 | Play payments forward | F8 | Built | `POST /replays/{id}/advance` | Position out of total | Workspace: play the next payment (historical) | 5.2 | User-facing | Integrated | 5.2: play, lost answer, conflict. Unit tests, `workspace.spec.ts` (prepared answers), and the real API with invented rows. 6: passed on the [real run, step 6](results/journeys/2026-12-29-journeys.md) |
| BF-24 | List all prepared payments of a replay | F8 | Built, API only | `GET /replays/{id}/events` | 12 facts, missing fields, score, day | None, by the accepted answer 9 | None | Internal | Not needed | – |
| BF-25 | Released review list | F8, FA-14 | Built | `GET /cases` | Rank, score, day, amount, status | Workspace: queue with pages | 5.2 | User-facing | Integrated | 5.2: queue with three states, `demo_entry.spec.ts` on the real demo API. Pages and 16 decisions over two pages with invented rows. 6: passed on the [real run, step 6](results/journeys/2026-12-29-journeys.md) |
| BF-26 | Case detail | F8, FA-14 | Built | `GET /cases/{id}` | All case fields except the outcome | Workspace: Overview | 5.2 | User-facing | Integrated | 5.2: overview, `demo_entry.spec.ts` on the real demo API. 6: passed on the [real run, step 6](results/journeys/2026-12-29-journeys.md) |
| BF-27 | Next undecided case | T3b | Built, API only | `GET /cases/next-undecided`; `GET /demo/runs/{id}/next-case` | Cases left, or "none left" | Workspace: next payment | 5.2 | User-facing | Integrated | 5.2: next payment in the queue and after a reveal, both routes called, `demo_entry.spec.ts` on the real demo API; across pages in `workspace.spec.ts` (prepared answers) and with invented rows |
| BF-28 | Fact status (present, missing, not recorded) | FA-14, P1 | Built | `GET /cases/{id}/investigation` (`facts`, `missing_count`) | Missing and Not recorded marks | Workspace: Transaction facts | 5.2 | User-facing | Integrated | 5.2: recorded, missing and never recorded kept apart, with counts, real demo API and unit tests |
| BF-29 | Readable reasons | FA-14, P1 | Built, shown in part | `GET /cases/{id}/investigation` (`reasons`) | Reason sentence, value, direction | Workspace: raised and lowered reasons | 5.2 | User-facing | Integrated | 5.2: raised, lowered and no effect, each with its saved value, before any raw fact |
| BF-30 | Behaviour values | FA-14 | Built, API only | `GET /cases/{id}/investigation` (`behaviour`) | "This amount is 11.7 times the usual earlier amount" | Workspace: Behaviour, comparisons | 5.2 | User-facing | Integrated | 5.2: comparison with the usual amount, last hour, card history, region, real demo API |
| BF-31 | Earlier payments on the same card value | FA-14 | Built, API only | `GET /cases/{id}/investigation` (`card_history`) | Time, amount, product for each earlier payment | Workspace: Behaviour, earlier payments | 5.2 | User-facing | Integrated | 5.2: drawing on one time axis, and a table, real demo API |
| BF-32 | Case history | F9, FA-17 | Built, API only | `GET /cases/{id}/investigation` (`case_history`) | Decision saved, outcome revealed, times | Workspace: Audit, case history | 5.2 | User-facing | Integrated | 5.2: selected, decided, revealed, with times and record numbers, real demo API |
| BF-33 | 12 record checks | FA-14 | Built, shown in part | `GET /cases/{id}/investigation` (`checks`, `consistent`) | All passed, or which failed | Workspace: Audit, record checks | 5.2 | User-facing | Integrated | 5.2: all checks in three groups; a failed one is said and opened (`workspace.spec.ts` (prepared answers)). A really failed check was seen with invented rows |
| BF-34 | Evidence brief | FA-14, T3a | Built | `GET /cases/{id}/investigation` (`brief`) | The brief | Workspace: Overview | 5.2 | User-facing | Integrated | 5.2: "Worth checking" in view and the whole brief, word for word, one press away |
| BF-35 | Blind decision | F9, FA-28, T3a | Built | `POST /cases/{id}/decisions` | Saved action, reason, time, receipt | Workspace: decision panel | 5.2 | User-facing | Integrated | 5.2: `demo_entry.spec.ts` on the real demo API; keys, limit, double click, lost answer in `workspace.spec.ts` (prepared answers). 6: passed on the [real run, step 6](results/journeys/2026-12-29-journeys.md) |
| BF-36 | Outcome reveal | F9, FA-28, B11 | Built | `POST /cases/{id}/reveal`; `GET /cases/{id}/revealed-outcome` | Recorded outcome | Workspace: sealed outcome and reveal | 5.2 | User-facing | Integrated | 5.2: no outcome is asked for before the reveal (`workspace.spec.ts` (prepared answers)); `demo_entry.spec.ts` on the real demo API. 6: passed on the [real run, step 6](results/journeys/2026-12-29-journeys.md) |
| BF-37 | Safe repeat and saved-state recovery | F9 | Built | `GET /cases/{id}/workflow-state` | "Not sure it was saved. Checking." | Workspace: "not sure it was saved" and its recovery | 5.2 | User-facing | Integrated | 5.2: lost answer, same key and same body, two tabs, ended session: unit tests, browser and real demo API |
| BF-38 | Permanent audit trail | F9, FA-17 | Built, internal | Seen through `case_history` and receipts; no route returns the whole log | Receipt numbers and times | Workspace and Debrief: receipts and case history. No route gives the whole log | 5.2, 5.3 | Internal | Integrated | 5.2: receipts and case history in the workspace. 5.3: decisions, reveals and the end of the review with their receipt numbers, real demo API |
| BF-39 | Finish the period | F8, T4 | Built | `POST /replays/{id}/complete` | Finished at, receipt | Workspace: finish the review | 5.2 | User-facing | Integrated | 5.2: ending asks first and stays folded while payments wait. `missed_cases.spec.ts` with invented rows: 2 of 2. 6: passed on the [real run, step 6](results/journeys/2026-12-29-journeys.md) |
| BF-40 | Missed cases | FA-29, T4, B2 | Built | `GET /replays/{id}/missed-cases` | Facts, score, day, counts | Debrief: missed cases, pages of 20 | 5.3 | User-facing | Integrated | 5.3: pages of 20 with the facts of each payment. `demo_entry.spec.ts` on the real demo API; `missed_cases.spec.ts` on the real API with invented rows. 6: passed on the [real run, step 6](results/journeys/2026-12-29-journeys.md) |
| BF-41 | Debrief | FA-29, T4 | Built, API only | `GET /replays/{id}/debrief`; `GET /demo/runs/{id}/debrief` | Totals, decisions by action, examples, wording | Debrief: totals, examples, decisions by action | 5.3 | User-facing | Integrated | 5.3: totals, examples, decisions against outcomes, and the list worked out again. Real demo API, and invented rows for the historical form. 6: passed on the [real run, step 6](results/journeys/2026-12-29-journeys.md) |
| BF-42 | Four-budget comparison of a run | FA-29, T4 | Built, API only | `budgets` in the debrief answer | Reviewed, found, unnecessary, missed | Debrief: four-capacity grid and table | 5.3 | User-facing | Integrated | 5.3: single payments only where every place is known, otherwise two bars from the totals, and a table. Counts compared with the API answer in `debrief.spec.ts` |
| BF-43 | Run summary | T4, B4, B5 | Built | `GET /replays/{id}/summary` | Released, decided, revealed, position | Debrief: summary of an unfinished run | 5.3 | User-facing | Integrated | 5.3: saved so far, for an unfinished run. Unit tests, and the real API with invented rows. 6: passed on the [real run, step 6](results/journeys/2026-12-29-journeys.md) |
| BF-44 | Invented demo payments | FA-04, T2a | Built, invented data | Seen through the demo routes | Amount in invented rupees, product, card, region, email provider | Entry and Workspace, always labelled invented | 5.1, 5.2 | User-facing | Integrated | 5.1: labelled example on the entry. 5.2: the workspace, labelled once, real demo API |
| BF-45 | Demo points formula | FA-04, T2a | Built, invented data | `risk_score` and `explanation` in demo cases | "Demo points total" and what added or took points | Workspace: score analysis, as points | 5.2 | User-facing | Integrated | 5.2: points, start and total, "not a trained model or a probability", real demo API |
| BF-46 | One-click demo start and private sessions | FA-04, S1, T2b | Built | `GET /demo/session`, `POST /demo/start` | Status, run, decisions so far | Entry: start and resume | 5.1 | User-facing | Integrated | 5.1: `demo_entry.spec.ts` on the real demo API: start, resume, two tabs, double click, finish, start again |
| BF-47 | Demo run progress | FA-04, T2b | Built | `GET /demo/runs/{id}` | Counts and state | Workspace: Selected, Decided, Revealed. Debrief | 5.2, 5.3 | User-facing | Integrated | 5.2: Selected, Decided, Revealed. 5.3: the same counts before and after the end, real demo API |
| BF-48 | Demo review with the shared services | FA-28, T2b | Built | The 10 routes under `/demo/runs/{id}/…` for cases, next case, investigation, decision, reveal, outcome, missed cases and debrief | As the lab, with invented outcomes | Workspace and Debrief, the same components as the historical run | 5.2, 5.3 | User-facing | Integrated | 5.2 and 5.3: the same components as the historical run, `demo_entry.spec.ts` on the real demo API |
| BF-49 | Finish and start again | FA-04, T2b | Built | `POST /demo/runs/{id}/complete`, `POST /demo/start-again` | Receipt, runs left | Workspace: finish. Debrief: start again | 5.2, 5.3 | User-facing | Integrated | 5.2: finish. 5.3: start again asks first and keeps the finished run, `demo_entry.spec.ts` on the real demo API |
| BF-50 | Demo limits and clear refusals | FA-04, TB-1 to TB-4 | Built | All `/demo` routes: `code`, `Retry-After` | Full, too many starts, unavailable | Entry: full, too many starts, five runs, session ended, offline | 5.1 | User-facing | Integrated | 5.1: `start_page.spec.ts` for full, too many, five runs, ended, offline (prepared answers); refusal codes as before |
| BF-51 | Policy Lab release | F10 | Built | `GET /evaluations/{id}` | Counts, intervals, amounts, limits | Policy Lab: closed "Full release" block, private set-up only | 5.4 | User-facing | Integrated | 5.4: in the closed block, read only when it is opened. Seen with the real private release file on the project owner's machine. `policy_lab.spec.ts` with prepared answers |
| BF-52 | Cost scenario on measured counts | F10 | Built | `POST /policies/simulate` | Estimate in dataset USD and its parts | Policy Lab: closed "Full release" block, private set-up only | 5.4 | User-facing | Integrated | 5.4: in the closed block, with its assumptions named. Unit tests and `policy_lab.spec.ts`; the block seen on the real private file |
| BF-53 | Budget comparison from committed results | FA-27, T5 | Built, API only | `GET /policies/budget-comparison` | Reviewed, found, false positives, measures with intervals | Policy Lab: four capacities with intervals | 5.4 | User-facing | Integrated | 5.4: four capacities, three measures, intervals and a table. `demo_entry.spec.ts` on the real public API, in CI, where no private file exists |
| BF-54 | Review economics from the user's assumptions | FA-19, S12, T5 | Built, API only | `POST /policies/review-economics` | A range and a sentence, labelled "Your assumptions" | Policy Lab: review economics | 5.4 | User-facing | Integrated | 5.4: each input and output explained, own fraud share, wrong numbers named. `demo_entry.spec.ts` on the real public API |
| BF-55 | Research evidence | FA-01, S12 | Built, API only | `GET /evaluations/research-evidence` | Held-out, development and bridge results, limits, file hashes | Research: every block. Entry: research section | 5.1, 5.5 | User-facing | Integrated | 5.1: entry. 5.5: every block of the answer, with loading, failure and retry. `research.spec.ts`; `demo_entry.spec.ts` on the real public API |
| BF-56 | Signed webhook receiver | F11 | Built | `POST /webhooks/razorpay` (separate app) | None directly | None. Server to server | None | Internal | Not needed | – |
| BF-57 | Payment state recovery | F11 | Built | – | Status of each receipt | None. A command. Its state shows in Test Mode | None | Internal | Not needed | – |
| BF-58 | Test Mode evidence view | F11 | Built | `GET /test-mode/events`, `GET /test-mode/events/{id}` | Event, status, time, history | Test Mode (`/test-mode`), linked only when its route answers | 5.0. New look: step 7 | User-facing | On the present screen, real API | 5.0: own address `/test-mode`, new shell and styles, link only where the API answers. Checked with prepared answers (`test_mode.spec.ts`), and hidden on the real demo API. [5.0 record](PROGRESS.md#part-50-the-shell-and-the-design-system--duets5-shell-29-december-2026). 6: list, detail and history of two locally signed test events on the real API. No saved event from Razorpay exists any more, so none was seen ([real run, step 6](results/journeys/2026-12-29-journeys.md)) |
| BF-59 | Notes on a test event | F11 | Built | `POST /test-mode/events/{id}/notes` | Notes and audit number | Test Mode: notes | 5.0. New look: step 7 | User-facing | On the present screen, real API | 5.0: as BF-58. A note is sent once, with its key, on prepared answers. 6: a note saved on the real API ([real run, step 6](results/journeys/2026-12-29-journeys.md)) |
| BF-60 | Order registration in versions | FA-06 | Built, no screen | `POST /merchant/orders`, `GET /merchant/orders/{id}` | Items, totals, delivery, missing facts | None. Merchant desk, orders | None | Frozen | Not needed | – |
| BF-61 | Payment linked to its order | FA-05, FA-06 | Built, no screen | `GET /merchant/payments/{id}` | Payment, order, notices | None. Merchant desk, orders | None | Frozen | Not needed | – |
| BF-62 | Behaviour rules BR-1 to BR-6 | FA-09, S3 | Built, no screen | Inside the queue and case file answers | Band and reasons | None. Merchant desk, queue and case | None | Frozen | Not needed | – |
| BF-63 | Queue by reviewer minutes | FA-10, FA-11 | Built, no screen | `GET /merchant/queue` | Orders in work order | None. Merchant desk, queue | None | Frozen | Not needed | – |
| BF-64 | Value cut-offs for each currency | FA-12 | Built, no screen | `PUT /merchant/value-cutoffs/{currency}` | Current limits | None. Merchant desk, settings | None | Frozen | Not needed | – |
| BF-65 | Case locks and extra reviews | FA-11, FA-13 | Built, no screen | `POST /merchant/cases/{id}/open`, `POST /merchant/cases/{id}/renew` | Lock time left | None. Merchant desk, case | None | Frozen | Not needed | – |
| BF-66 | Merchant decision | FA-13 | Built, no screen | `POST /merchant/cases/{id}/decisions` | Allowed actions, refusal reason | None. Merchant desk, decision | None | Frozen | Not needed | – |
| BF-67 | Merchant case file | FA-25, FA-26, FA-31, FA-32 | Built, no screen | `GET /merchant/cases/{id}/file` | Evidence E1 onwards, notes as quotes | None. Merchant desk, case | None | Frozen | Not needed | – |
| BF-68 | Later payment outcomes | FA-30 | Built, no screen | `POST /merchant/payments/{id}/outcomes` | Dispute, won, lost, closed, none after 120 days | None. Merchant desk, results | None | Frozen | Not needed | – |
| BF-69 | Refund proposal and confirmation | FA-16 | Built, no screen | `POST /merchant/payments/{id}/refunds`, `POST /merchant/refunds/{id}/confirm`, `GET /merchant/refunds/{id}` | Amount, fee warning, not sent | None. Merchant desk, refund | None | Frozen | Not needed | – |
| BF-70 | Refund sending | FA-16, LC-7 | Built, switched off | – | Nothing | None | None | Disabled | Not needed | – |
| BF-71 | Break-even for a signed-in merchant | FA-19, FA-45 | Built, no screen | `POST /merchant/economics/break-even` | "Your assumptions" | None. The calculator of BF-54 is the public one | None | Frozen | Not needed | – |
| BF-72 | Reviewer accounts and sign-in | TB-10, D-024 | Built, no screen | `POST /merchant/auth/sign-in`, `POST /merchant/auth/sign-out`, `GET /merchant/auth/me` | Signed-in name, end time | None. Merchant desk, sign in | None | Frozen | Not needed | – |
| BF-73 | Merchant isolation | FA-39 | Built, no screen | All `/merchant` routes | None | None | None | Frozen | Not needed | – |
| BF-74 | AI brief format, checks and template | FA-43 | Built, no screen | – | Nothing today | None. The lab brief is BF-34 | None | Frozen | Not needed | – |
| BF-75 | Groq adapter | TB-8, FA-23 | Built, switched off | – | Nothing | None | None | Disabled | Not needed | – |
| BF-76 | Assistant test cases and scoring | S10, FA-23 | Built, research | – | Nothing | None | None | Deferred | Not needed | – |
| BF-77 | Database migrations | F9 | Built, internal | – | None | None | None | Internal | Not needed | – |
| BF-78 | Demo and historical isolation | TB-9, TB-11, FA-49 | Built | All routes | None | Shell: one source for each view, and its data label | 5.0 | User-facing | Integrated | 5.0: one source and one label for each view, on the real demo API (`demo_entry.spec.ts`, 8 of 8). The historical label was checked with prepared answers: 6: seen on the [real run, step 6](results/journeys/2026-12-29-journeys.md). [5.0 record](PROGRESS.md#part-50-the-shell-and-the-design-system--duets5-shell-29-december-2026) |
| BF-79 | Input limits, safe errors and no-store | TB-1 to TB-4 | Built | All routes | Plain messages | Every screen: plain messages and limits beside the field | 5.0 to 5.5 | User-facing | Integrated | 5.0: messages for refusals and lost answers kept, on the new styles. Limits beside each field: 5.1 to 5.4. 6: refused, lost and failed answers on the real demo API (`demo_journey.spec.ts`) |
| BF-80 | One-command local start | FA-47 | Built | – | None | None. Used to check every part | None | Internal | Not needed | – |
| BF-81 | Saved API examples kept in step with the code | S12, FA-21 | Built | All lab routes and most merchant routes | None | None. Browser tests use its shapes | None | Internal | Not needed | – |
| BF-82 | Acceptance and tamper checks | FA-14, FA-49 | Built, internal | – | None | None | None | Internal | Not needed | – |
| BF-83 | Private backup and restore | FA-47 | Built, internal | – | None | None | None | Internal | Not needed | – |
| BF-84 | Automatic checks (CI) | FA-49 | Built | – | None | None. Each part adds its browser test | None | Internal | Not needed | – |
| BF-85 | Real-time scoring of a new payment | FA-08 | Not built | – | Nothing | None. The product never offers it | None | Deferred | Not needed | – |
| BF-86 | N3 reasons and N3 replay | B1.4, B1.5 | Not built | – | Nothing exists to show | None. N3 is not active | None | Deferred | Not needed | – |
| BF-87 | Second Policy Lab release (A0 and N3) | B1.6 | Not built | – | Nothing exists to show | None. Waits for P-028 | None | Deferred | Not needed | – |
| BF-88 | Merchant AI brief service and chat | FA-24, FA-43 | Not built | – | Nothing exists to show | None. No chat box | None | Deferred | Not needed | – |
| BF-89 | Payment evidence, customer matching, merchant results | FA-40, FA-41, FA-42, FA-45 | Not built | – | Nothing exists to show | None | None | Deferred | Not needed | – |
| BF-90 | Hosted public demo | S13, FA-50 | Not built | – | Nothing exists to show | Step 8, with its own approval | Step 8 | Deferred | Not needed | – |
| BF-91 | Earlier ideas now replaced | FA-18, B1.7, S7 | Replaced | – | Nothing exists to show | None. Replaced by later work | None | Deferred | Not needed | – |

## 4. The 56 API routes

55 in the main application, and one in the separate webhook application. "Called today" is read from `web/src/api.ts` at `d56bbdf`.

| # | Route | Screen | Part | Called today |
|---:|---|---|---|---|
| 1 | `POST /replays` | Entry, prepared run | 5.1 | Yes |
| 2 | `GET /replays/{id}/summary` | Debrief, unfinished run | 5.3 | Yes |
| 3 | `GET /replays/{id}/events` | No screen (answer 9) | None | No |
| 4 | `POST /replays/{id}/advance` | Workspace, play forward | 5.2 | Yes |
| 5 | `POST /replays/{id}/complete` | Workspace, finish | 5.2 | Yes |
| 6 | `GET /replays/{id}/missed-cases` | Debrief | 5.3 | Yes |
| 7 | `GET /replays/{id}/debrief` | Debrief | 5.3 | Yes |
| 8 | `GET /cases` | Workspace, queue | 5.2 | Yes |
| 9 | `GET /cases/next-undecided` | Workspace, next payment | 5.2 | Yes |
| 10 | `GET /cases/{id}/investigation` | Workspace, every section | 5.2 | Yes |
| 11 | `GET /cases/{id}` | Workspace | 5.2 | Yes |
| 12 | `GET /cases/{id}/workflow-state` | Workspace, recovery | 5.2 | Yes |
| 13 | `GET /cases/{id}/revealed-outcome` | Workspace, after a reveal | 5.2 | Yes |
| 14 | `POST /cases/{id}/decisions` | Workspace, decision | 5.2 | Yes |
| 15 | `POST /cases/{id}/reveal` | Workspace, reveal | 5.2 | Yes |
| 16 | `GET /demo/session` | Entry, every refresh | 5.1 | Yes |
| 17 | `POST /demo/start` | Entry | 5.1 | Yes |
| 18 | `POST /demo/start-again` | Debrief | 5.3 | Yes |
| 19 | `GET /demo/runs/{id}` | Workspace, counts | 5.2 | Yes |
| 20 | `GET /demo/runs/{id}/cases` | Workspace, queue | 5.2 | Yes |
| 21 | `GET /demo/runs/{id}/next-case` | Workspace, next payment | 5.2 | Yes |
| 22 | `GET /demo/runs/{id}/cases/{id}/investigation` | Workspace, the demo twin | 5.2 | Yes |
| 23 | `GET /demo/runs/{id}/cases/{id}` | Workspace, the demo twin | 5.2 | Yes |
| 24 | `GET /demo/runs/{id}/cases/{id}/workflow-state` | Workspace, the demo twin | 5.2 | Yes |
| 25 | `POST /demo/runs/{id}/cases/{id}/decisions` | Workspace, the demo twin | 5.2 | Yes |
| 26 | `POST /demo/runs/{id}/cases/{id}/reveal` | Workspace, the demo twin | 5.2 | Yes |
| 27 | `GET /demo/runs/{id}/cases/{id}/revealed-outcome` | Workspace, the demo twin | 5.2 | Yes |
| 28 | `POST /demo/runs/{id}/complete` | Workspace, finish | 5.2 | Yes |
| 29 | `GET /demo/runs/{id}/missed-cases` | Debrief | 5.3 | Yes |
| 30 | `GET /demo/runs/{id}/debrief` | Debrief | 5.3 | Yes |
| 31 | `GET /test-mode/events` | Test Mode, and its link | 5.0, then step 7 | Yes |
| 32 | `GET /test-mode/events/{id}` | Test Mode | 5.0, then step 7 | Yes |
| 33 | `POST /test-mode/events/{id}/notes` | Test Mode | 5.0, then step 7 | Yes |
| 34 | `GET /evaluations/research-evidence` | Entry and Research | 5.1, 5.5 | Yes |
| 35 | `GET /evaluations/{id}` | Policy Lab, private set-up | 5.4 | Yes |
| 36 | `POST /policies/simulate` | Policy Lab, private set-up | 5.4 | Yes |
| 37 | `GET /policies/budget-comparison` | Policy Lab | 5.4 | Yes |
| 38 | `POST /policies/review-economics` | Policy Lab | 5.4 | Yes |
| 39 | `POST /merchant/orders` | Frozen (D-028) | None | No |
| 40 | `GET /merchant/orders/{id}` | Frozen (D-028) | None | No |
| 41 | `GET /merchant/payments/{id}` | Frozen (D-028) | None | No |
| 42 | `GET /merchant/queue` | Frozen (D-028) | None | No |
| 43 | `PUT /merchant/value-cutoffs/{id}` | Frozen (D-028) | None | No |
| 44 | `POST /merchant/cases/{id}/open` | Frozen (D-028) | None | No |
| 45 | `POST /merchant/cases/{id}/renew` | Frozen (D-028) | None | No |
| 46 | `POST /merchant/cases/{id}/decisions` | Frozen (D-028) | None | No |
| 47 | `GET /merchant/cases/{id}/file` | Frozen (D-028) | None | No |
| 48 | `POST /merchant/payments/{id}/outcomes` | Frozen (D-028) | None | No |
| 49 | `POST /merchant/payments/{id}/refunds` | Frozen (D-028) | None | No |
| 50 | `POST /merchant/refunds/{id}/confirm` | Frozen (D-028) | None | No |
| 51 | `GET /merchant/refunds/{id}` | Frozen (D-028) | None | No |
| 52 | `POST /merchant/economics/break-even` | Frozen (D-028) | None | No |
| 53 | `POST /merchant/auth/sign-in` | Frozen (D-028) | None | No |
| 54 | `POST /merchant/auth/sign-out` | Frozen (D-028) | None | No |
| 55 | `GET /merchant/auth/me` | Frozen (D-028) | None | No |
| 56 | `POST /webhooks/razorpay` (separate app) | None. Server to server | None | No |

**Totals:** 37 routes are called today (both next-case routes since 5.2, both debrief routes since 5.3, the budget comparison and review economics since 5.4). No other route is planned. `GET /replays/{id}/events` stays unused by the owner's decision. 17 merchant routes are frozen. The webhook route is server to server.

## 5. Design refinements

| # | Refinement | Part | State |
|---:|---|---|---|
| 1 | Smaller headings on internal analytics screens | 5.0, then each part | Sizes set in 5.0: 25 to 34 px, before 28 to 46 px in the prototype. Checked on every page. Workspace (5.2): 18 px section titles, 33 px amount |
| 2 | Visible switch for keyboard shortcuts | 5.2 | Built in 5.2, remembered |
| 3 | Better section menu and controls on a phone | 5.0, then each part | Built in 5.0: five links always in view, a section menu with a fading edge, all four Policy Lab tabs in view. Each part uses it |
| 4 | Typography, spacing, contrast, focus and motion checked | Every part | Done on all five pages, and once more in step 6 |
| 5 | Preview capacity apart from the fixed 1% session | 5.1, 5.2 | Entry done in 5.1: "Preview only. Practice stays at 1%." Workspace done in 5.2: "2 of 200 selected by the fixed 1% limit" |
| 6 | Research gains as counts of labelled fraud cases | 5.1, 5.5 | Done: entry (5.1) and Research (5.5) |
| 7 | Every visual from data the API gives | Every part | Entry (5.1): research from the API; payments from the demo's own generator, labelled "Example". Workspace (5.2): every drawing from the case and its investigation. Debrief (5.3): from the debrief answer; a single payment is drawn only where its place is known. Policy Lab (5.4): from both public routes. Research (5.5): results from the API; the methodology from committed records, checked by a test |
| 8 | Short visual methodology on Research | 5.5 | Built (5.5): six steps, each with one drawing, short text and its records |

## 6. Open items until the final release

Created on 29 December 2026, before part 5.1, at the project owner's request. It combines the 22 findings, the design refinements, the historical run, the open checks and the evidence work. **Rule:** an item leaves "Open" only with evidence. No item is dropped or moved without a reason in this table.

### 6.1 The 22 findings of the T1 audit

Full text and acceptance: [findings tracker](research/2026-12-23-t1-frontend-audit.md#findings-tracker). "Seen" means seen in a real browser. The project owner closes a finding after review.

| Finding | Screen | Part | State |
|---|---|---|---|
| B1 | Case on a phone | 5.2 | **Closed.** Seen (5.2): view and focus go to the case at 390 and 320 px. "Go to the decision" stays in reach |
| B2 | Missed cases, length | 5.3 | **Open in one part.** 20 for each page, facts open on request (5.3). The page length asked for is not met: 4,145 px on desktop, 7,986 px at 390 px. Known limit |
| B3 | Policy Lab details cut on a phone | 5.4 | **Closed.** Seen: no sideways scroll at 390 and 320 px, with the block open and closed (5.4) |
| B4 | Endless "Loading…" on a completed run | 5.3 | **Closed.** Seen: no endless loading on a completed run, on the demo and with invented historical rows (5.3) |
| B5 | "Continue reviewing" on a completed run | 5.3 | **Closed.** Seen: a completed run leads to its debrief, on the entry, in the menu and in the queue (5.1, 5.3) |
| B6 | Score badge stretched | 5.3 | **Closed.** Seen: the old badge is gone, the score is one line of text (5.3) |
| B7 | Faint hashes: case, missed cases, Methodology | 5.2, 5.3, 5.4 | **Closed.** Case (5.2), missed cases (5.3), Policy Lab (5.4): full contrast, with a copy button on the first two and on the source file |
| B8 | Faint "Historical amount coverage" | 5.4 | **Closed.** Seen: full contrast, checked by axe with every part open (5.4) |
| B9 | Clipped at 320 px: entry, Methodology tab | 5.1, 5.4 | **Closed.** Entry (5.1) and all four tabs (5.4): nothing clipped at 320 px |
| B10 | Muted text too light | 5.1, final recheck | **Closed.** 0 contrast findings on all five pages (5.1 to 5.5) |
| B11 | Button names differ for a screen reader | 5.1, 5.2 | **Closed.** Entry: names equal the visible text (5.1). Reveal button: seen, one name in both runs (5.2) |
| B12 | Decision form too far down | 5.2 | **Closed.** Seen (5.2): always beside the evidence. On a phone, one press away |
| P1, P2 | Raw facts first; empty cells | 5.2 | **Closed.** Seen (5.2): reasons first; "Missing" and "Never recorded" in words |
| P3 | Times in raw seconds | 5.2, 5.3 | **Closed.** Case (5.2) and debrief (5.3): seen, a time of day |
| P4 | Raw saved times | 5.2, 5.3 | **Closed.** Case (5.2) and debrief (5.3): seen, "29 Dec 2026, 20:13" |
| P5 | System wording | 5.1 to 5.5 | **Closed.** Plain words on all five pages (5.1 to 5.5) |
| P6 | Intervals with a dash | 5.4 | **Closed.** Seen: every interval says "to" (5.4) |
| P7 | Pale strip around the page | 5.1, final recheck | **Closed.** None on any page (5.1, step 6) |
| P8 | Two equal main buttons | 5.2 | **Closed.** Seen (5.2): one main button at a time |
| P9 | Text under 12 px | Final recheck in 5.5 | **Closed.** No text under 11.5 px on any page (5.5) |
| P10 | "Unnecessary reviews" | 5.4 | **Closed.** Seen: "false positives" for historical results, "unnecessary reviews" only in a review a person did (5.4) |

### 6.2 Other open items

| ID | Item | From | Part | Accepted when | State |
|---|---|---|---|---|---|
| OI-01 | The entry looks like the approved Concept D | Owner, 29 December | 5.1 | Side-by-side pictures at desktop and phone size, accepted by the owner | **Closed.** Accepted by the owner on 29 December 2026, with the recorded limits. Pull request 38, `a9889de` |
| OI-02 | Each later screen looks like its approved Concept D picture | Owner, 29 December | 5.2 to 5.5 | The same comparison for each part | Made (step 6): all five pages at 1440 and 390 px, beside the approved prototype. **Closed.** All parts accepted by the owner on 30 December 2026 (D-030) |
| OI-03 | Smaller headings inside; checks of type, contrast, focus and motion | Refinements 1, 4 | 5.2 to 5.5 | Measured in each part | **Closed.** Measured in each part, and again in step 6: 95 views at five sizes, 0 findings |
| OI-04 | Visible switch for keyboard shortcuts | Refinement 2 | 5.2 | It turns the shortcuts off and on, and is remembered | **Closed.** Built (5.2), with a browser test, accepted on 29 December 2026 |
| OI-05 | Practice capacity never looks changeable | Refinement 5 | 5.2 | The workspace says 1%, two payments | **Closed.** Accepted on 29 December 2026 |
| OI-06 | Short visual methodology on Research | Refinement 8 | 5.5 | Dataset, time order, point-in-time features, experiments, policy, evaluation. Published facts only | **Closed.** Built in 5.5, published facts only |
| OI-07 | The historical run, rules 2 to 6 | Addendum 11 | 5.2 | Each rule seen on a prepared run | **Closed.** Seen on the owner's real prepared run in step 6 |
| OI-08 | The historical run, rule 7 | Addendum 11 | 5.3 | Unfinished run and missed cases in pages of 20 | **Closed.** Seen on the owner's real prepared run in step 6 |
| OI-09 | Where a historical score comes from: "scored offline by A0", version, "ranking score" | [Inference assessment](research/2026-12-29-historical-inference-feasibility.md), option a | 5.2 | Shown in the case, from saved provenance | **Closed.** Seen on the owner's real prepared run in step 6 |
| OI-10 | Real historical journey on the new screens: open, play, decide, reveal, complete | 5.0 | Before 5.2 is accepted, again in step 6 | `decision_reveal.spec.ts` and `missed_cases.spec.ts` pass on the owner's databases | **Closed.** All six tests passed on the owner's data, with two restarts ([real run, step 6](results/journeys/2026-12-29-journeys.md)) |
| OI-11 | Saved Test Mode events on the new screen | 5.0 | With OI-10 | The saved events show, with nothing sent | **Cannot be met as written.** No local database holds an event from Razorpay: the earlier receipts were in a temporary database whose data was lost when it stopped. The screen was checked with two locally signed events, its history and a note. Nothing was sent to Razorpay. New events need the project owner's approval (step 7) |
| OI-12 | `capture_screens.mjs` on the new menu | 5.0 | With OI-10 | One full run | **Closed.** Full run on the real data at four sizes. The pictures stay private |
| OI-13 | A hosted copy has no Policy Lab figures: `artifacts/p4_t6_policy_lab/release.json` is private | 5.0 | 5.4, before hosting | The owner chooses: publish approved totals, or keep the plain message | **Closed by the public route.** The page uses `GET /policies/budget-comparison`, made from a committed result (`docs/results/bridge-test/bridge_result.json`). CI runs it without the private file. The full release says it is private and is not needed. Nothing private was published |
| OI-14 | A chosen action, and a half-written historical reason, are lost on leaving | 5.0 | 5.2 | Both are still there after coming back | **Closed.** Built (5.2), kept for this browser tab, accepted on 29 December 2026 |
| OI-15 | The synthetic label shows twice | 5.0 | 5.2, 5.3 | Once on each screen | **Closed.** Once on every screen: entry (5.1), workspace (5.2), debrief (5.3) |
| OI-16 | Engineering journey and evidence index, proof of work kept | D-029, WP-10 item 4b | Step 8 | Every phase links to its real files, commits and checks | **Closed.** [ENGINEERING_JOURNEY.md](ENGINEERING_JOURNEY.md), 30 December 2026. Missing evidence is named there |
| OI-17 | Final check of all 91 features, 56 routes, 22 findings and this table | Owner | 5.5, then step 6 | Both journeys, with evidence for each row | **Done** in step 6: section 8. The owner accepted the result (D-030) |

## 7. Recorded implementation effort

The planning target was 20 to 25 further hours in all, with a plan review near 30. The hours are the working time of the AI coding assistant. The project owner's review time is not included.

| Part | Hours | Note |
|---|---|---|
| 5.0 | 0.6 | 29 December 2026, 17:18 to 17:55 IST. AI assistant work, with the approval records |
| 5.1 | 0.5 | 29 December 2026, 18:01 to 18:32 IST. AI assistant work, with the merges of 36 and 37, the open-items register and the inference assessment. Total so far: 1.1 |
| 5.2 | 0.9 | 29 December 2026, 18:53 to 19:45 IST. AI assistant work, with the merge of 38, the independent review and ten corrections. Total so far: 2.0 |
| 5.3 | 0.4 | 29 December 2026, 19:54 to 20:17 IST. AI assistant work, with the merge of 39 and the acceptance records. Total so far: 2.4 |
| 5.4 | 0.2 | 29 December 2026, 20:17 to 20:27 IST. AI assistant work. Total so far: 2.6 |
| 5.5 | 0.2 | 29 December 2026, 20:24 to 20:37 IST, with the correction to 5.4. Assistant work. Total so far: 2.8 |
| Step 6 | 1.0 | 29 December 2026, 20:40 to 21:31 IST, with waiting for test runs. AI assistant work, with the independent review, its 16 corrections and both journeys. Total so far: 3.8 |

## 8. Final check, 29 December 2026

Checked in step 6 against the built screens, the real demo API and the owner's real historical run.

| Kind of row | Count | Result |
|---|---:|---|
| Features on an approved screen | 54 | **Integrated,** each with its check |
| Test Mode features (BF-58, BF-59) | 2 | Work on the real API, in their earlier layout with the new styles. The new look is step 7, which is optional |
| No screen needed: internal, frozen, disabled or deferred | 35 | The reason is in the row |
| **All features** | **91** | None deleted, none without an answer |
| Routes used by a screen | 37 | Used |
| Routes with no screen | 19 | 17 frozen merchant routes, 1 unused by the owner's decision, 1 server to server |
| T1 findings | 22 | 21 closed: seen in a real browser, then accepted by the owner (D-030). B2 is open in one part, the page length |

**Accepted by the owner on 30 December 2026** ([D-030](DECISIONS.md#d-030-frontend-accepted-scope-frozen-step-7-deferred)), after a visual walkthrough and subject to the documented limits.

**Known limitations that remain open:** OI-11 as written, because no saved Razorpay event is left and step 7 is deferred; and the page length of B2.
