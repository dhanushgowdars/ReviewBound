# Requirement register

> **Governing record.** It lists every requirement, finding, milestone, decision and proposal with its status at the dates given. For the released system see the [documentation index](README.md).

Created in S0, 25 December 2026. **Current status:** version 1.0.0 is released and the development scope is frozen (D-032). The dated notes below explain how the register changed.

**Contents:** [Rules and status terms](#1-rules) · [Original features](#2-original-features-f1-to-f14) · [Feature areas](#3-feature-areas-fa-01-to-fa-39) · [Backend steps](#4-backend-steps-b11-to-b17) · [Earlier milestones](#5-earlier-task-milestones) · [Steps](#6-current-steps-s0-to-s13) · [Frontend findings](#7-frontend-findings) · [Backend reliability](#8-backend-reliability) · [Decisions and proposals](#9-decisions-and-proposals) · [Deferred work](#10-deferred-work-and-what-would-reopen-it) · [Laptop checks](#11-laptop-checks-still-open) · [Decision mapping](#12-decision-register-of-the-reconciliation-report)

**Approved by the owner, 25 December 2026:** [D-015 to D-023](DECISIONS.md#s0-decisions-d-015-to-d-023).

**Amended 27 December 2026:** the owner accepted finishing the ten-stage roadmap with targeted improvements ([D-027](DECISIONS.md#d-027-p-038-finish-the-roadmap-with-targeted-improvements), [P-038](PROPOSALS.md#direction-amendment-27-december-2026)). No row was deleted. New rows: FA-40 to FA-50, TB-7 to TB-13 and LC-8 to LC-13. D-025 and D-026 also have rows now: the owner approved them on 26 December 2026, for stages 4 and 5, before this amendment. Packages and order: [release plan, section 11.9](V1_RELEASE_PLAN.md#119-amendment-of-27-december-2026-d-027).

**Corrected 27 December 2026:** the owner approved an ML-first ReviewBound ([D-028](DECISIONS.md#d-028-ml-first-reviewbound)). The trained fraud-ranking engine is the centre of the product. Merchant-specific expansion, refund execution, the merchant-specific assistant test and hosted merchant operations are frozen. **No row was deleted and no feature row was added:** the frozen rows keep their IDs, with the reason and what would reopen them (section 10). The only new row is D-028. The order of the work that remains: [release plan, section 11.10](V1_RELEASE_PLAN.md#1110-correction-of-27-december-2026-d-028).

## 1. Rules

1. **A row is never deleted.** Only its status, step and notes may change.
2. A deferred or replaced row keeps its reason, and what would reopen it (section 10).
3. New requirements get a new ID. IDs are never reused.
4. `python scripts/check_docs.py` fails if an ID disappears. CI runs it.
5. This file says *what* and *whether*. The [release plan](V1_RELEASE_PLAN.md#11-roadmap-s0-to-s13) says *in what order*.

| Status | Meaning |
|---|---|
| **Done** | Finished, and its checks were recorded at the time |
| **Merged** | On private `main` with CI passed. **A laptop check is still open** |
| **Verified** | Merged, and its laptop checks passed |
| **Planned** | Agreed. Not started |
| **Conditional** | Built or shipped only if a stated test passes |
| **Blocked** | Cannot start until a named decision or check |
| **Deferred** | Not in this release. Can be reopened |
| **Replaced** | Another item does the job. The original stays here |
| **Out of scope** | Not to be built |

**Identifier families:** S0 to S13 are current steps and say *what*. Stages 0 to 10 say *when*: see section 6. B1.1 to B1.7 are older backend steps. B1 to B12 and P1 to P10 are frontend findings. P-001 and up are proposals. FA-01 to FA-50 are feature areas. TB-1 and up are backend reliability and security findings. LC-1 and up are laptop checks.

## 2. Original features, F1 to F14

Acceptance wording is in [ROADMAP.md, section 3](ROADMAP.md#3-feature-inventory-and-acceptance) and is unchanged.

| ID | Feature | Status | What remains | Step |
|---|---|---|---|---|
| F1 | Dataset intake | Done | Nothing | – |
| F2 | Point-in-time features | **Verified for A0**, 27 December 2026, at `aa8e933`: on real development payments, changing day 104 and removing days 105 to 140 changed no score of days 102 and 103. **Verified** for N3 (LC-1 passed, 26 December 2026). Before: Done for A0 | Nothing | S2 |
| F3 | Rules baseline | Done | Nothing for the benchmark. Merchant rules are FA-09 | – |
| F4 | Model ladder | Done | No further training is planned | – |
| F5 | Frozen review policy | **Verified**, 27 December 2026, at `aa8e933`: each of 39 real days holds exactly `floor(0.01 × count)`, 1,143 reviews in all, equal to M4B's frozen list. Before: Done | Stays 1% for the benchmark | – |
| F6 | Evaluation harness | Done | Used again in the final test | S4 |
| F7 | Evaluation report | Done. Final test published: evaluation completed, N3 failed the acceptance gate ([S5 report](results/final-test/S5_REPORT.md)) | None. An addendum of 27 December 2026 explains how the two failures relate. No number changed (D-027) | S4, S5 |
| F8 | Replay and case detail | Replay **verified**, 27 December 2026, at `aa8e933`: time order, forward only, safe to interrupt and repeat. Case screens still being improved. Before: Done, being improved | Readable cases. The N3 replay is deferred (B1.5, D-027) | S6, S11 |
| F9 | Human decisions and audit | Done, being extended. **Step 3 (D-028):** **Merged** in pull request 25 (`79a8572`), 27 December 2026; checked on the real A0 replays, 28 December 2026, at `0b6f1c8`: for both sources a decision needs a reason, the case's audit history shows the model and policy versions kept with each decision and reveal, and a test shows a decision never changes a saved label | Merchant decisions are built and frozen (D-028) | S8, S9 |
| F10 | Policy lab | Done, being simplified | One chart and one calculator | S12 |
| F11 | Razorpay Test Mode adapter | **Done.** The optional preview is deferred (D-030). The existing receiver and view stay. Before: Done, being extended | Linking events to orders is built. Further work is frozen. An optional preview may show it, last (D-028) | S8, S9 |
| F12 | Synthetic group investigation | Deferred as a graph | A plain related-payments list replaces the need for now (FA-26) | S8 |
| F13 | Feature drift | Deferred | FA-36 | – |
| F14 | Grounded LLM case summary | Conditional | Now the single-request case assistant (FA-23). The lab case uses fixed sentences built from the model's reasons (FA-14, D-028). | S10 |

## 3. Feature areas, FA-01 to FA-39

Full reasoning: reconciliation, section 7.
**Checked by:** CI, Browser (seen in a real browser), Laptop (private files or keys, on the owner's computer, run by the owner or the local AI agent (Claude Code)), Owner.

### Core

| ID | Feature | Status | Step | Depends on | Done when | Checked by |
|---|---|---|---|---|---|---|
| FA-01 | Historical research evidence | Done. **Step 4 (D-028), merged in pull request 27 (`ac8c5e7`), 28 December 2026:** `GET /evaluations/research-evidence` gives one answer built only from the committed result files: the held-out table with both failures and the limits set in advance, the development results labelled development, the bridge result with its fixed sentence, and the model's limits. A0 is named the historical research baseline and N3 evaluated and not adopted. A test compares every figure with its file, and the answer is refused if a file is malformed. **28 December 2026:** a test pins the SHA-256 of each committed result file, so a quiet edit fails CI **Fixes from the local A0 check, merged in pull request 32 (`31ff777`), 28 December 2026:** the running API now refuses a committed result file whose SHA-256 is not the recorded one (503), so an edited figure, such as N3's found count changed from 404 to 454, is never served. Before, only a test pinned the files. **Laptop check at `31ff777`, carried forward to `a29c3de`, as recorded by the owner on 28 December 2026:** an unmodified scratch copy answered 200; N3's found count changed from 404 to 454, a changed precision floor, a whitespace change and missing files were refused (503); the committed research files and their hashes stayed unchanged. | S13 | – | The results page matches the committed files | CI |
| FA-02 | Final held-out test | Done. Evaluation completed, candidate acceptance gate failed: N3 met neither D-008 limit. A0 stays as the historical baseline, not called the winner. N3 inactive ([S5 report](results/final-test/S5_REPORT.md)). Both failures stand. The [addendum](results/final-test/S5_REPORT.md#7-addendum-27-december-2026-how-to-read-the-two-failures) explains that the two measures are closely related at a fixed budget | S4, S5 | FA-03, D-019, D-020, D-023, own approval | One run, published pass or fail | Laptop, Owner |
| FA-03 | A0 and N3 runtime | **Verified**, 26 December 2026 (LC-1 to LC-5), and again for A0 at `aa8e933`, 27 December 2026: a historical replay now gets A0 through the loader. Runtime only: N3 is **not active** | S2 | LC-1 to LC-3 | A0 scores unchanged. N3 equals M4B's saved scores. Mixed parts refused | CI, Laptop |
| FA-04 | One-click demo | **Verified, 30 December 2026 (D-030):** the screen is merged, passed both journeys, and is accepted by the owner. Before: **Merged** in pull request 23 (`75405a7`), 27 December 2026. Start demo ("Start reviewing" since part 5.1) reaches a case in one click; the CI browser job and a run in Edge on the owner's laptop check 1440, 390 and 320 px. **The owner's own visual review is still open.** Before: In review. Planned. API **Done** | S1 | – | One click reaches a case at 1440, 390 and 320 px | CI, Browser |
| FA-07 | Merchant data contract | **Accepted.** [Version 1](MERCHANT_DATA_CONTRACT.md), with the owner's four decisions, merged at `d4d0aaa`, 26 December 2026. **Version 1.1 proposed (D-027):** the rows marked `not_collected` for method, card, failure, contact, order attempts and refunds become collected. Contact is kept only as an FA-41 pseudonym. **Preparation approved by the owner, 27 December 2026.** Card issuer and last 4 stay `not_collected` unless their availability, need and privacy effect are verified. **D-028:** version 1.1 is deferred with FA-40. Version 1 stays accepted. | S3 | D-015 | Every field has a source, class and freshness rule | Owner |
| FA-08 | Compatibility check | **Verified** in the replay path, 27 December 2026, at `aa8e933`. It ran only in the check scripts before; now no replay is scored without it. Before: Done. Merged with the loader (`889b410`) | S2 | FA-03 | Data of the wrong source is refused before a model loads, with a plain reason | CI |
| FA-14 | Readable case evidence | **Verified, 30 December 2026 (D-030):** the screen is merged, passed both journeys, and is accepted by the owner. Before: **Merged** in pull request 25 (`79a8572`), 27 December 2026. **Backend verified:** checked on the real A0 replays, 28 December 2026, at `0b6f1c8`, every released case passes all 7 record checks. Before: In review. `GET /cases/{id}/investigation` and its demo twin give the strongest saved reasons as fixed sentences with their values, each fact as present, missing or not recorded, behaviour from the saved inputs, record checks and a brief made by code. A test traces every number and name in a reason to the saved explanation. **Screen: step 5.** The current case panel only shows the brief to check the backend; it has no owner acceptance. Before: Planned. This is the evidence brief of a lab case: fixed sentences built by code from the model's saved reasons. **Hardening, merged in pull request 29 (`06b7336`), 28 December 2026:** a case now has 12 record checks (was 7): the explanation's version must be the one its source saves, a second saved version is flagged, top reasons must equal their saved parts, every input the explanation carries must agree with the case's own saved inputs (all formula parts for the demo), and the missing facts, saved missing fields and the explanation's missing parts must agree. Each check has a test that tampers with one record. Needs laptop check: `scripts/investigation_check.py` on the real A0 replays. **Fixes from the local A0 check, merged in pull request 32 (`31ff777`), 28 December 2026:** the top reasons must be exactly the strongest saved parts in their source's order, so a removed or swapped reason fails; an A0 explanation copied from another payment on the same card is caught by comparing its history counts with the run's other cases on that card; `scripts/investigation_check.py` passes only when every released case was checked once and every required check ran and passed, and prints INCOMPLETE otherwise. Limit: a copy from another replay, when this replay has no other case on that card, cannot be told from saved data. Needs laptop check again with these rules. **Laptop check, 28 December 2026, as recorded by the owner:** `investigation_check.py` with the rules of pull request 32: 62 of 62 completed cases in each database, and 31 of 31 released cases in the active run (explicitly partial coverage). **Tamper probes,** run by the local session at `31ff777` and carried forward to `a29c3de` (relevant code unchanged): strongest raising reason removed 155 of 155 detected, strongest lowering reason 152 of 152, reasons emptied, substituted, repeated or reordered 155 of 155 each, copies within each tested run 8,494 of 8,494, stale, second and duplicate versions 155 of 155 each. Not universal: exchanged contribution sizes, copies from another replay and coordinated database edits stay undetected ([PROGRESS](PROGRESS.md)). | S6 | FA-04 | Every sentence traces to a saved value | CI, Browser |
| FA-17 | Decision and audit records | Done. **TB-12 open:** a value cut-off change names no reviewer | S8, S9 | – | New actions use the same records | CI |
| FA-20 | Bridge test | **Done** (26 December 2026). Ran once on the owner's computer: at 1%, rules 69 frauds, amount rule 65, A0 542, N3 599, chance 44.92; signal shown by the fixed wording; the gain over the amount rule is inside its range ([result](phases/s3-bridge-local-check.md#4-result-26-december-2026)) | S3 | FA-09 definitions | Same rule code on history. Untestable rules listed. Published whatever it shows | CI, Laptop |
| FA-22 | Public release and documents | **Done, 30 December 2026 (D-032):** published at public commit `442a37a`, tag `v1.0.0`. Before: **In progress (D-030):** the release documents are prepared (plan). It is done only after the owner's separate approval. Before: Planned. **Added (D-029):** a short engineering journey and evidence index, made in step 8 from the existing records. **Added (D-027):** correct the lines in `README.md`, `MODEL_COMPARISON.md` and `AI_RESEARCH_JOURNEY.md` that still describe the final test as not run, and add a "How this was built" section that states the AI assistance. **Corrected (D-028):** step 8. Every public text keeps the real historical model results apart from the synthetic public demo. | S13 | FA-02, FA-04, own approval | A new user can open, use and understand it | Browser, Owner |
| FA-28 | Blind practice | Done. **Step 3 (D-028):** **Merged** in pull request 25 (`79a8572`), 27 December 2026; checked on the real A0 replays, 28 December 2026, at `0b6f1c8`: no undecided case gives its outcome. Tested again for both sources, including the new investigation answer, which never holds an outcome before or after a reveal | S11 | FA-04 | No outcome shows before a decision | CI |

### Merchant desk and evidence

| ID | Feature | Status | Step | Depends on | Done when | Checked by |
|---|---|---|---|---|---|---|
| FA-05 | Payment ingestion | **Frozen as built (D-028).** The additions of D-027 (refund events, more payment states) are deferred: merchant-specific expansion. Before: Planned. Intake and payment-to-order links **Done** (`d4d0aaa`). **Amended (D-027):** refund events and the payment states `created` and `refunded` are still to add. Payment facts are FA-40 | S8 | D-021 | Duplicate, late and reordered events are handled and linked to an order | CI |
| FA-06 | Order registration | **Frozen as built (D-028).** Before: Planned. Versioned registration **Done** (`d4d0aaa`) | S8 | FA-07 | Orders are versioned and linked. A missing order is shown | CI |
| FA-09 | Behaviour rules | Planned. Definitions **frozen by the owner**, 26 December 2026: `behaviour-rules-v1` in `core/behaviour_rules.py` ([task file](phases/s3-behaviour-rules.md)). BR-1 off for merchants until the Razorpay check (LC-9) passes and the owner says yes separately. Its attempts come from FA-40. No point value changes (D-027). Screens in S8. **D-028:** frozen as built. LC-9 is deferred, so BR-1 stays off. | S3 definitions, S8 screens | FA-07 | Points add up. Missing data and new customers add 0. No probability is shown | CI |
| FA-10 | Capacity in minutes | Backend merged (pull request 11). Queue rules, records, case locks, decisions and routes, tested in PostgreSQL on invented orders ([stage 5 task file](phases/s5-live-queue.md)). No screen yet. **D-028:** kept as built, with no new merchant work. On screen only if the optional Test Mode preview is built (step 7). | S8 | FA-09 | Works at 5, 40, 100 and 3,000 orders a day | CI |
| FA-11 | Live queue | Backend merged (pull request 11). Queue rules, records, case locks, decisions and routes, tested in PostgreSQL on invented orders ([stage 5 task file](phases/s5-live-queue.md)). No screen yet. **TB-7 open:** a decided order may stay in the list, so "No case is reviewed twice" is not yet shown. **D-028:** kept as built, with no new merchant work. On screen only if the optional Test Mode preview is built (step 7). | S8 | FA-06, FA-09, FA-10 | Same input, same order. No case is reviewed twice. Uncovered orders are listed | CI, Browser |
| FA-12 | Value grouping | Backend merged (pull request 11). Queue rules, records, case locks, decisions and routes, tested in PostgreSQL on invented orders ([stage 5 task file](phases/s5-live-queue.md)). No screen yet. **D-028:** kept as built, with no new merchant work. On screen only if the optional Test Mode preview is built (step 7). | S8 | FA-11 | Value never changes the risk band | CI |
| FA-13 | Action eligibility | Backend merged (pull request 11). Queue rules, records, case locks, decisions and routes, tested in PostgreSQL on invented orders ([stage 5 task file](phases/s5-live-queue.md)). No screen yet. **D-028:** kept as built, with no new merchant work. On screen only if the optional Test Mode preview is built (step 7). | S8 | FA-06 | Every order and payment state is tested | CI |
| FA-15 | Release, verify, hold | Backend merged (pull request 11). Queue rules, records, case locks, decisions and routes, tested in PostgreSQL on invented orders ([stage 5 task file](phases/s5-live-queue.md)). No screen yet. **D-028:** kept as built, with no new merchant work. On screen only if the optional Test Mode preview is built (step 7). | S8 | FA-13 | A reason is required. A decision on old facts is refused | CI |
| FA-16 | Cancel and Test Mode refund | **Sending deferred (D-028):** refund execution is frozen. Reopens with an owner decision after the ML-first release, and LC-7 first. What is built stays, and nothing is sent. Before: Blocked for sending (LC-7). Proposal, human confirmation, retry-safe key and reconciliation rules built and merged (pull request 18) ([stage 7 task file](phases/s7-refunds-economics.md)). Nothing is sent. **Amended (D-027):** to finish it: a provider client, a fresh payment check before sending (D-021 point 4), sending with the saved key, reconciliation wired in, refund events, and a timeout shown as "unknown". If LC-7 fails, the desk records the intended action only and says so (D-021 point 3) | S9 | D-021, refund check (LC-7) | One full refund after confirmation. A repeat creates no second refund. A timeout becomes "unknown" | CI, Laptop |
| FA-18 | One complete Test Mode action | Replaced by FA-16 | S9 | – | As FA-16 | – |
| FA-19 | Cost calculator | Calculation built and merged (pull request 18): break-even range and net per review from the merchant's assumptions ([stage 7 task file](phases/s7-refunds-economics.md)). Screen in stage 9. The merchant's own results are FA-45. **D-028:** kept as built and shown in the Policy Lab (step 4). FA-45 is deferred. **Step 4, merged in pull request 27 (`ac8c5e7`):** `POST /policies/review-economics` calls the calculation as built from the Policy Lab, labelled "Your assumptions", with no savings claimed. | S12 | FA-01 | Shows break-even and a range. Claims no savings | CI |
| FA-21 | Professional frontend | **Verified, 30 December 2026 (D-030):** parts 5.0 to 5.5 are merged (last: pull requests 40 to 42) and accepted by the owner, subject to the documented limits. Before: **In progress (D-029):** design accepted 29 December 2026 ([addendum](FRONTEND_DESIGN_ADDENDUM.md)). Every feature and route is followed in the [coverage register](FRONTEND_COVERAGE.md). Part 5.0, the shell and the design system, is merged (pull request 37, `e625db0`). Part 5.1, the Concept D entry page, is accepted by the owner and merged (pull request 38, `a9889de`). Part 5.2, the investigation workspace, is accepted by the owner (29 December 2026, subject to its recorded verification limits) and merged (pull request 39, `2fcbf63`). Part 5.3, the debrief, part 5.4, the Policy Lab, and part 5.5, Research, are built, and wait for the owner's visual review. Step 6, both journeys, passed on 29 December 2026 ([record](results/journeys/2026-12-29-journeys.md)). Next: the owner decides on step 7 (optional) and step 8. Before: Planned. **Amended (D-027):** the screens are listed in the [release plan, section 11.9](V1_RELEASE_PLAN.md#119-amendment-of-27-december-2026-d-027). **Corrected (D-028):** the lab screens come first (step 5) and are listed in the [release plan, section 11.10](V1_RELEASE_PLAN.md#1110-correction-of-27-december-2026-d-028). Of the desk screens, only one optional preview may be built, last. | S1, S6, S8 to S12, all in stage 9 | Contract freeze (FA-48) | Every listed screen works at all four sizes and by keyboard. All 22 findings closed in a real browser | Browser |
| FA-25 | Missing-evidence guidance | Backend merged (pull request 14). Next steps from the approved list VS-1 to VS-6 in the case file ([stage 5 task file, part 3](phases/s5-live-queue.md#3-part-3-the-case-file-and-later-outcomes)). **D-028:** kept as built, with no new merchant work. On screen only if the optional Test Mode preview is built (step 7). | S8 | FA-07 | The next step comes from an approved list | CI |
| FA-26 | Related payments | Backend merged (pull request 14). Other orders with the same customer reference, as a plain list ([stage 5 task file, part 3](phases/s5-live-queue.md#3-part-3-the-case-file-and-later-outcomes)). **D-028:** kept as built, with no new merchant work. On screen only if the optional Test Mode preview is built (step 7). | S8 | FA-06 | A plain list. Never called a fraud ring | CI |
| FA-27 | Simpler Policy Lab | **Verified, 30 December 2026 (D-030):** the screen is merged, passed both journeys, and is accepted by the owner. Before: **Merged** in pull request 27 (`ac8c5e7`), 28 December 2026, step 4 (D-028). **Screen in step 5.** Before: In review. `GET /policies/budget-comparison` gives the data for one chart, the two D-009 rankers at the four budgets, from committed files only; `POST /policies/review-economics` is the calculator (FA-19). Fixed values unchanged; a test checks every count and interval against the D-009 table. Screen in step 5. Before: Planned. **Laptop check at `31ff777`, carried forward to `a29c3de`, as recorded by the owner on 28 December 2026:** the research evidence behind the Policy Lab was refused when changed (503) and served when unchanged (200); the committed files stayed unchanged. | S12 | FA-19 | One chart and one calculator. Fixed values unchanged | CI, Browser |
| FA-29 | Missed-fraud analysis | **Verified, 30 December 2026 (D-030):** the screen is merged, passed both journeys, and is accepted by the owner. Before: Done, to be shortened. **Step 4 (D-028), merged in pull request 27 (`ac8c5e7`), 28 December 2026:** the debrief gives the missed cases as totals and at most three examples per group, only after completion and only for the run's owner. Screen in step 5. **Laptop check at `31ff777`, carried forward to `a29c3de`, as recorded by the owner on 28 December 2026:** the real A0 debrief matched independent SQL exactly in all three completed runs, `same_cases` true in each; full historical replay 4,009 frauds missed, short replay 160 in each local database; three incomplete runs refused with 409. | S11 | FA-28 | A few examples and totals | Browser |
| FA-30 | Outcome feedback | Backend merged (pull request 14). Append-only outcomes that only move forward; unknown by default; other disputes never called fraud ([stage 5 task file, part 3](phases/s5-live-queue.md#3-part-3-the-case-file-and-later-outcomes)). **D-028:** kept as built, with no new merchant work. On screen only if the optional Test Mode preview is built (step 7). | S9 | FA-15 | Unknown stays unknown. A dispute is not called fraud | CI |
| FA-31 | Evidence quality label | Backend merged (pull request 14). Evidence quality shown apart from risk in the case file ([stage 5 task file, part 3](phases/s5-live-queue.md#3-part-3-the-case-file-and-later-outcomes)). **D-028:** kept as built, with no new merchant work. On screen only if the optional Test Mode preview is built (step 7). | S8 | FA-07 | Shown apart from risk | CI |
| FA-32 | Risk and urgency explained | Backend merged (pull request 14). Risk and urgency as separate values in the case file; screen in stage 9 ([stage 5 task file, part 3](phases/s5-live-queue.md#3-part-3-the-case-file-and-later-outcomes)). **D-028:** kept as built, with no new merchant work. On screen only if the optional Test Mode preview is built (step 7). | S8 | FA-11 | Shown as separate values | Browser |

### Conditional, deferred or excluded

| ID | Feature | Status | Step | Depends on | Done when | Checked by |
|---|---|---|---|---|---|---|
| FA-23 | AI case assistant | Conditional. Groq `openai/gpt-oss-120b` chosen as first candidate (26 December 2026). Adapter (locked), strict schema, checks, template fallback, harness and drafted cases merged (pull request 17) ([stage 6 plan](phases/s6-case-assistant.md)). No call made. **Amended (D-027):** the adapter fix is TB-8, text evidence is FA-42, the route and saved briefs are FA-43, and the reviewer study is FA-44. The locked cases are written apart from the prompt. Only synthetic cases are sent, until a separate privacy approval. **D-028:** the merchant-specific test is deferred (S10, FA-44). A lab case uses the fixed sentences of FA-14. No call is made. | S10 | S8, D-017, provider approval | Passes every rule frozen before its locked test | CI, Owner |
| FA-24 | Case questions in chat | Deferred | – | FA-23 | See section 10 | – |
| FA-33 | Merchant-specific training | Deferred | – | Real outcomes | See section 10 | – |
| FA-34 | External dataset check | Deferred | – | Suitable data | See section 10 | – |
| FA-35 | More domain models | Deferred | – | Suitable data | See section 10 | – |
| FA-36 | Drift monitoring | Deferred | – | Live traffic | See section 10 | – |
| FA-37 | Automatic retraining | Out of scope | – | – | – | – |
| FA-38 | Full model registry | Out of scope | – | – | – | – |
| FA-39 | Many merchants | Deferred | – | Commercial decision | See section 10 | – |

### Added by the amendment of 27 December 2026 (D-027)

P0 is needed for the release. P1 is wanted. Conditional is built only if its check passes.

| ID | Feature | Status | Step | Depends on | Done when | Checked by |
|---|---|---|---|---|---|---|
| FA-40 | Razorpay payment evidence | **Deferred (D-028).** Merchant-specific expansion is frozen. Reopens with an owner decision after the ML-first release. Before: Planned. P0 | S8, stage 3 | FA-05, FA-07 version 1.1, LC-9, LC-10 | Method, international flag, card network and type, failure fields, and every attempt on the order are saved. Card issuer and last 4 are not collected (owner, 27 December 2026) unless their availability, need and privacy effect are verified first. Each is a cited evidence item with its source and age. A missing fact is listed as missing. Attempts come from the order's payments, never from the `payment.failed` event alone | CI, Laptop |
| FA-41 | Customer identifier matching | **Deferred (D-028).** Merchant-specific expansion is frozen. Reopens with an owner decision after the ML-first release. Before: Planned. P0 | S8, stage 3 | FA-40 | Email and phone are kept only as a keyed pseudonym: HMAC-SHA256, with one key for each merchant held in server configuration, and a key version. The raw value is never written, logged or shown. Matches are compared inside one merchant only and shown as a count. With no key the feature is off and the fact is listed as missing. It adds no rule points | CI |
| FA-42 | Text evidence for the brief | **Deferred (D-028).** Merchant-specific expansion is frozen. Reopens with an owner decision after the ML-first release. Before: Planned. P0 | S10, stage 6 | FA-23, FA-43 | Item names and order notes reach the brief as quoted data with evidence IDs, after emails, phone numbers, long runs of digits and web addresses are masked. A note that contains an instruction does not change the brief | CI |
| FA-43 | Case brief service | **Deferred (D-028)** as a service for merchant cases: merchant-specific assistant work is frozen. The evidence brief of a lab case is FA-14. Before: Planned. P0 | S10, stage 6 | The case file, TB-8 | One route. The fixed template is returned whenever the provider is off, slow, refused or fails a check, and the reason is saved. One brief is saved for each case version, with its source, model, prompt version and fingerprint. A provider call is possible only for a case whose every evidence item is synthetic, after S10 passes and the owner approves. The case page works without it | CI |
| FA-44 | Human reviewer study | **Deferred (D-028).** The merchant-specific assistant test is frozen. No reviewer result is ever invented. Before: Planned. P1 | S10, stage 6 | FA-43, two named reviewers, LC-11 | Two complete sheets on the 32 locked cases, template against model. Time, agreement, wrongly held orders and missed orders are published whatever they show, as a signal from two people | Owner |
| FA-45 | Merchant results summary | **Deferred (D-028).** Merchant-specific expansion is frozen. Reopens with an owner decision after the ML-first release. Before: Planned. P0 | S12: stage 8 route, stage 9 screen | FA-17, FA-30 | Reviews done, median minutes, orders not checked, value reviewed and not reviewed, decisions by action, outcomes known and unknown. Every figure agrees with the saved rows. Shown as "Your results", never as savings | CI, Browser |
| FA-46 | Synthetic demo store and seed scenarios | **Deferred (D-028)** as a merchant demo store. The synthetic lab demo of D-010 already has its data (T2a). A small labelled seed is made only if the optional preview is built. Before: Planned. P0 | S1, stage 8 | FA-48 | One command registers a seeded queue with each band, each value group, a changed order, a locked case and a refundable order. Every record is labelled synthetic | CI |
| FA-47 | Reproducible setup | **Merged** in pull request 23 (`75405a7`), 27 December 2026. **Laptop check passed the same day:** on Windows, `python scripts/local_app.py demo` worked in the main checkout and from a clean copy with a new Python environment and no private file. CI starts the app with it. Before: In review. **Next: step 1 (D-028).** Re-scoped to the lab: the desk and the webhook receiver are started only for the optional preview. Before: Planned. P0 | S13, stage 8 | FA-04 | From a clean copy, one documented command starts the database, the API and the website, and one click then reaches a synthetic case. No private data or keys | CI, Laptop |
| FA-48 | Complete desk API contract | **Deferred (D-028)** as the desk contract. The freeze before the screens is the lab contract, recorded at the end of step 4: [DEMO_API.md](DEMO_API.md) and the historical replay answers. [MERCHANT_API.md](MERCHANT_API.md) stays as merged. Before: Planned. P0 | Contract freeze, stage 8 | FA-16, FA-40, FA-43, FA-45 | The eight gaps in the [release plan, section 11.9](V1_RELEASE_PLAN.md#119-amendment-of-27-december-2026-d-027) are closed. Every answer shape has a checked example that is not empty. Then the owner records the freeze | CI, Owner |
| FA-49 | End-to-end verification | **Verified.** Merged in pull request 43 (`a3b66e5`), 30 December 2026. Before: **Both journeys passed, 29 December 2026** ([record](results/journeys/2026-12-29-journeys.md)). On merge: Verified. Before: Planned. P0. Items 2 and 3 of WP-9 (hosted demo routes, restart) merged with no screen in pull request 28 (`938cac5`), 28 December 2026. Items 1, 4 and 5 wait for step 5. **Re-scoped (D-028):** step 6. The two journeys in the [release plan, section 11.10](V1_RELEASE_PLAN.md#1110-correction-of-27-december-2026-d-028): the local historical model journey and the public synthetic journey. | S13, stage 10 | FA-21, FA-47 | The public synthetic journey passes in CI on invented data. The local historical model journey passes once on the laptop (LC-12) | CI, Browser, Laptop |
| FA-50 | Protected hosted synthetic desk demo | **Deferred (D-028).** Hosted merchant operations are frozen. The public site may host the synthetic lab demo and the evidence pages, with the owner's separate approval (S13). Before: Conditional | S13, stage 10 | TB-1, TB-2, TB-9 to TB-11, LC-13 | Built only if isolation, abuse protection and reset are verified (LC-13). Otherwise the desk is shown on the owner's computer and on video | Laptop, Owner |

**Never to be built:** live-money actions, automatic blocking, cancelling or refunding, and N3 or A0 scores on merchant, synthetic or Test Mode payments.

## 4. Backend steps B1.1 to B1.7

Acceptance wording: [M4A report, section 6](research/m4-model-selection/M4A_REPORT.md#6-b1-work-only-if-m4b-passes-and-the-owner-promotes-n3).

| ID | Work | Status | Step | Note |
|---|---|---|---|---|
| B1.1 | 38 N3 inputs in the product | Verified | S2 | LC-1 passed on the laptop, 26 December 2026, at `2dbaf76` |
| B1.2 | N3 as a checked package | Verified | S2 | LC-2 and LC-3 passed on the laptop, 26 December 2026, at `2dbaf76` |
| B1.3 | Loader for A0 and N3 | Verified | S2 | Two known models. No registry. LC-5 passed, 26 December 2026, at `889b410` |
| B1.4 | Exact reasons for 38 inputs | Deferred (D-027, 27 December 2026) | S11 | Reason: these reasons are shown only for payments that N3 ranks in a replay, and N3 failed the D-008 limits and is inactive. Reopens with an owner decision to activate N3. Raw `card1` never shown. `relative_hour` is not a clock time |
| B1.5 | A replay with N3 | Deferred (D-027, 27 December 2026) | S11 | Reason: a replay ranked by N3 is the activation itself, and N3 is inactive. Reopens with an owner decision to activate N3. One verified replay. Its [history requirement](research/b1-1-production-features/B1_1_REPORT.md#111-history-must-start-at-the-first-training-payment-a-b15-acceptance-requirement) stays in force |
| B1.6 | Second Policy Lab release | Blocked by P-028 | – | Recommended for deferral. The owner has not decided. **Kept (D-027):** it compares saved development totals and does not need N3 to be active, so it is not deferred with B1.4 and B1.5 |
| B1.7 | Switch and way back | Replaced | S11 | Each replay keeps its own model. A0 stays installed and usable |

## 5. Earlier task milestones

| ID | Work | Status | Step |
|---|---|---|---|
| T0 | Audit | Done | – |
| T1 | Foundation | Done | – |
| T2a | Demo data | Done | – |
| T2b | Demo sessions | Done | – |
| T2c | One-click entry | **Verified, 30 December 2026 (D-030):** the screen is merged, passed both journeys, and is accepted by the owner. Before: **Merged** in pull request 23 (`75405a7`), 27 December 2026. The owner's visual review is still open. Before: In review. Planned | S1 |
| T3a | Case reasons and decision form | **Verified, 30 December 2026 (D-030):** the screen is merged, passed both journeys, and is accepted by the owner. Before: **Merged** in pull request 25 (`79a8572`), 27 December 2026. **Backend verified:** checked on the real A0 replays, 28 December 2026, at `0b6f1c8`. Before: In review. Backend: readable reasons, facts and the brief (FA-14). Screen in step 5. Before: Planned | S6 |
| T3b | Next undecided case across pages | **Verified, 30 December 2026 (D-030):** the screen is merged, passed both journeys, and is accepted by the owner. Before: **Merged** in pull request 25 (`79a8572`), 27 December 2026. **Backend verified:** checked on the real A0 replays, 28 December 2026, at `0b6f1c8`. Before: In review. `GET /cases/next-undecided` and `GET /demo/runs/{run}/next-case`: the next released case with no decision in queue order, across pages, or `none_left`. Screen in step 5. Before: Planned | S8 |
| T4 | Debrief and missed cases | **Verified, 30 December 2026 (D-030):** the screen is merged, passed both journeys, and is accepted by the owner. Before: **Merged** in pull request 27 (`ac8c5e7`), 28 December 2026, step 4 (D-028). **Screen in step 5.** Before: In review. `GET /replays/{id}/debrief` and `GET /demo/runs/{run}/debrief`: found, unnecessary and missed, a few examples, and the comparison at 0.5%, 1%, 2% and 5%, refused before completion. A test recomputes every figure from saved rows. On merge: Merged. Screen in step 5. Real A0 run: needs laptop check. Before: Planned. Step 4 (D-028), on A0 **Fixes from the local A0 check, merged in pull request 32 (`31ff777`), 28 December 2026:** the debrief is refused (503 `debrief unavailable`, demo `demo_unavailable`) unless the rows read reconcile with the run's declared and saved counts: every payment once with its score and outcome, the declared days, the policy's share of each day, and every recommendation and decision inside the declaration. Needs laptop check: the real A0 debrief must still answer. **Laptop check at `31ff777`, carried forward to `a29c3de`, as recorded by the owner on 28 December 2026:** the real A0 debrief matched independent SQL exactly in all three completed runs, `same_cases` true in each (full historical replay: 115,790 payments, 542 found, 601 false positives, 4,009 missed; short replay: 6,267, 42, 20, 160); all four review-budget calculations unchanged; three incomplete runs refused with 409. | S11 |
| T5 | Policy Lab | **Verified, 30 December 2026 (D-030):** the screen is merged, passed both journeys, and is accepted by the owner. Before: **Merged** in pull request 27 (`ac8c5e7`), 28 December 2026, step 4 (D-028). **Screen in step 5.** Before: In review. Chart data and calculator from committed files (FA-27, FA-19). On merge: Merged. Screen in step 5. Before: Planned. Step 4 (D-028) | S12 |
| T6A | Rehearse the final run | **Done**, 26 December 2026 (S4 verified, LC-6 passed) | S4 |
| T6B | The final test | Done. Gate failed | S5 |
| T7 | Release | **Released, 30 December 2026 (D-032):** public commit `442a37a`, tag `v1.0.0`. Before: **In progress (D-030, D-031):** the release candidate and the public copy are prepared, under the MIT licence. Waits for the owner's release approval. Before: Planned. Step 8 (D-028) | S13 |

M1 to M4B and D1A to D1C are **Done**: see the [release plan, section 9](V1_RELEASE_PLAN.md#9-model-work-m1-to-b1). M3c-2B and M3c-3 are **Deferred**. Phases 0 to 4 are recorded in [PROGRESS.md](PROGRESS.md) and the phase result files.

**T3b's exact requirement,** a next undecided case on any page, is met by the live queue for merchant orders. The historical lab still needs its own check in S11.

**T4's four-budget comparison** stays required for the demo and is part of S11.

## 6. Current steps S0 to S13

**Order approved by the owner, 25 December 2026:** [D-024](DECISIONS.md#d-024-p-037-the-ten-stage-order).

**Order: the [ten stages](V1_RELEASE_PLAN.md#111-the-ten-stages).** "Step" in every other table means these S-steps. Where a step has two stages, its backend is first and its screens are in stage 9.

| ID | Work | Stage | Status | Depends on | Done when | Checked by |
|---|---|---|---|---|---|---|
| S0 | Direction, documents, handoff | 0 | Done. Merged at `5db11c2` | – | Decisions confirmed. Register complete. Pull request open with CI passed | CI, Owner |
| S1 | One-click demo, phone fixes, TB-1 to TB-4 | 8 backend, 9 screens | **Verified, 30 December 2026 (D-030).** Before: **Part A merged** (pull request 22, `97fbc3c`). **Parts B and C, and the one-command setup (wp06), merged** (pull request 23, `75405a7`). The command and the demo journey passed on the owner's laptop. The owner's own visual review is still needed before its findings close. Before: **Next: step 1 (D-028).** Planned | S0. Screens: contract freeze | [Task file](phases/s1-demo-entry.md) | CI, Browser |
| S2 | N3 real-file checks, parity, loader, compatibility check | 1 | **Verified**, 26 December 2026. Stage 1 finished. N3 activation is a separate decision | S0 | [Task for the cloud AI agent](phases/s2-runtime-integration.md) and [laptop checklist](phases/s2-n3-local-checks.md) both done | CI, Laptop |
| S3 | Data contract, rule definitions, bridge test | 3 contract, 4 rules and bridge | Contract **accepted** (`d4d0aaa`). Rules **frozen** (26 December 2026). Bridge test **Done**, published 26 December 2026 | S0 | Contract accepted. Rules and wording frozen before any result. Bridge result published | CI, Laptop, Owner |
| S4 | Final-test command, identity reader, rehearsal | 2 | **Verified**, 26 December 2026. Merged at `955b9b6`; rehearsal steps 1, 3 and 4 pass in CI, step 2 (LC-6) passed on the owner's computer. No final row or label was read | S2 | All four rehearsal steps pass. No final row or label is read | CI, Laptop |
| S5 | The final test, once | 2 | Done. Evaluation completed, candidate acceptance gate failed. Closed by `COMPLETED_RESULT_SHA256` ([S5 report](results/final-test/S5_REPORT.md)) | S4 | Published, pass or fail | Laptop, Owner |
| S6 | Case screen | 9 | **Verified, 30 December 2026 (D-030).** Before: Planned. Steps 3 and 5 (D-028). | Contract freeze | FA-14, and the S6 findings | CI, Browser |
| S7 | Early public release | 10, inside S13 | Replaced by S13 (D-024) | – | Its privacy check, hosting, README, video and form are now part of S13. Can be reopened as a new decision | Browser, Owner |
| S8 | Orders, live queue, decisions | 3 intake and orders, 5 queue and decisions, 9 screens | Planned. Stage 3 part **Done** (`d4d0aaa`). Stage 5 queue, locks, decisions and case file merged (pull requests 11 and 14). Reviewer accounts merged (pull request 19, `657ef0b`). **D-028:** frozen as built. Its screens are deferred, except one optional preview (step 7). | S3, D-021 | FA-05, 06, 09 to 13, 15, 25, 26, 31, 32. TB-5 | CI, Browser |
| S9 | Cancel, Test Mode refund, outcomes | 5 outcomes, 7 refund, 9 screens | Planned. Outcomes backend (pull request 14) and refund proposal and confirmation (pull request 18) merged. Sending blocked by LC-7. **D-028:** frozen as built. Refund sending is deferred. | S8 | FA-16 and FA-30 | CI, Laptop |
| S10 | AI case assistant test | 6 test, 9 screen | **Deferred (D-028):** the merchant-specific assistant test is frozen. Before: Conditional. Plan drafted and provider-free parts built; waits for provider approval. **Amended (D-027):** TB-8, FA-42 and FA-43 come first. FA-44 is the reviewer study. On the free tier the test is estimated to need five days or more | S8 | Locked test run once. Ships only if every rule passes. Result published either way | CI, Owner |
| S11 | N3 lab, blind practice, debrief | 7 backend, 9 screens | **Verified on A0, 30 December 2026 (D-030).** The N3 part stays deferred. Before: **Split (D-027).** Blind practice (pull request 25) and the debrief, T4 (pull request 27), are merged on A0; screens in step 5. The N3 part (B1.4, B1.5) is Deferred while N3 is inactive. **D-028:** steps 4 and 5, on A0. | S5 | T4, on A0. **Required in the full release.** B1.4 and one N3 replay equal to M4B's list, only if N3 is activated | CI, Laptop |
| S12 | Cost calculator and Evidence screen | 7 calculation, 9 screens | **Verified, 30 December 2026 (D-030).** Before: Planned. Calculation merged (pull request 18); chart data and calculator route merged (pull request 27). Screens in step 5. **D-028:** steps 4 and 5. The Evidence screen shows real historical results only. | S5, S8 | FA-19, FA-27, and the S12 findings | CI, Browser |
| S13 | Full release, the first public one | 10 | **Released, 30 December 2026 (D-032):** public commit `442a37a`, tag `v1.0.0`. Before: **In progress (D-030).** Documents prepared. **Blocked by the owner's release approval.** Before: Blocked by its own approval. **D-028:** step 8. FA-50 is deferred. | All chosen steps | Privacy check, site, README, video and form ready. Every open row here is closed, or deferred with a reason. FA-49 passes. FA-50 only if LC-13 passes | Browser, Owner |

## 7. Frontend findings

The [T1 audit](research/2026-12-23-t1-frontend-audit.md#findings-tracker) stays the single record of each finding, its evidence and its "done when". This table gives only the step. **A finding closes only after it is seen in a real browser.** **Status on 30 December 2026:** 21 of the 22 are closed, and B2 remains open in one part ([coverage register](FRONTEND_COVERAGE.md)). Earlier status: all 22 were open. Step 1 (pull request 23, `75405a7`, merged) carries fixes for B1, B9 (entry), B10, B11 (open button), P5 (entry and queue), P7, P8 and P9. They closed after the visual review.

| ID | Severity | Finding | Step |
|---|---|---|---|
| B1 | High | On a phone, opening a case seems to do nothing | S1 |
| B2 | High | Missed cases list is far too long | S11 |
| B3 | High | Policy Lab text runs off a phone screen | S12 |
| B4 | Medium | Completed run shows "Loading…" forever | S11 |
| B5 | Medium | Completed run still says "Continue reviewing" | S11 |
| B6 | Medium | Score badge stretches | S11 |
| B7 | High | Hashes almost invisible | S6 case, S11 missed cases, S12 Methodology |
| B8 | High | "Historical amount coverage" almost invisible | S12 |
| B9 | Medium | Clipped step and tab at 320 px | S1 entry, S12 tab |
| B10 | Medium | Muted labels too light | S1, rechecked in S13 |
| B11 | High | Buttons announced differently from what they show | S1 open, S6 reveal |
| B12 | High | Decision form needs too much scrolling | S6 |
| P1 | Medium | Raw facts come before reasons | S6 |
| P2 | Low | Grey empty block | S6 |
| P3 | Medium | Raw seconds, changing number format | S6 case and queue, S11 missed cases |
| P4 | Low | Raw saved times | S6 case, S11 summary |
| P5 | Medium | System wording | S1 entry and queue, S6 case, S11 summary, S12 Policy Lab and Evidence |
| P6 | Low | Intervals hard to read | S12 |
| P7 | Low | Pale strip around the page | S1 |
| P8 | Medium | Two equal main buttons | S1 |
| P9 | Low | Text under 12 px | S1, rechecked in S13 |
| P10 | Medium | "Fewer unnecessary reviews" claims too much | S12 |

**All screens are built in stage 9,** so every finding closes there and is rechecked in stage 10. The S-step shows which screen it belongs to.

## 8. Backend reliability

Full wording: [release plan, section 7](V1_RELEASE_PLAN.md#7-t2c-work-order).

| ID | Level | Status | Step | Note |
|---|---|---|---|---|
| TB-1 | Medium | Merged: step 1, part A (D-028), pull request 22 at `97fbc3c`. Its timing-sensitive tests were made race-free in `duet/s1-demo-entry` after main CI failed once. | S1, stage 8 | Before any hosting. May be done earlier |
| TB-2 | Medium | Merged: step 1, part A (D-028), pull request 22 at `97fbc3c`. Its timing-sensitive tests were made race-free in `duet/s1-demo-entry` after main CI failed once. | S1, stage 8 | Before any hosting. May be done earlier |
| TB-3 | Low | Merged: step 1, part A (D-028), pull request 22 at `97fbc3c`. | S1, stage 8 | May be done earlier |
| TB-4 | Low | Merged: step 1, part A (D-028), pull request 22 at `97fbc3c`. | S1, stage 8 | May be done earlier |
| TB-5 | Low | Fixed in migration 0007, merged at `d4d0aaa` | S8, stage 3 | Needs a migration, so it goes with the next one |
| TB-6 | Low | Fix merged in pull request 19 (`657ef0b`): the setup and redelivery steps now use the default budget, so a slow new connection cannot fail them; the locked delivery keeps the 0.2-second bound. Confirmed when CI passes on several runs | Stage 8 | Intermittent CI failure in a Test Mode webhook timing test, recorded on 26 December 2026 |
| TB-7 | Medium | Open. Read in the code, not yet reproduced. **D-028:** fixed only with the optional preview (step 7), failing test first. The preview was deferred (D-030), so it stays open and is named in the [architecture document](ARCHITECTURE.md#8-components-outside-the-released-workflow). | Stage 8 | A released or cancelled order appears to stay in `to_review`, because the queue does not read decisions. A failing test comes first. After the fix, release and cancel remove the order until a new order version arrives. Verify and hold keep it, marked with the last decision |
| TB-8 | Medium | Open. Deferred with S10 (D-028): no call is planned. | Stage 6 | Groq adapter. It sends `reasoning_format`, which Groq's reasoning page lists as not supported for this model (read 27 December 2026). Use `include_reasoning`. Save `system_fingerprint` for each call. Correct the quota plan. Before the first call |
| TB-9 | High if hosted | **Fixed in code, merged in pull request 29 (`06b7336`), 28 December 2026:** when the API is configured as the hosted synthetic demo, every merchant, reviewer, Test Mode, historical and documentation route answers 404 before any database read; the reviewer guard now checks the path the router matches, so a root path such as `/api` cannot skip it, and every merchant route also requires a reviewer. Tests: `test_hosted_demo_routes`, `test_reviewer_guard_prefix`. Before: Open. **D-028:** still needed before any hosting. The hosted synthetic demo must not serve merchant routes at all; step 6 checks this. | Stage 8 | The reviewer guard compares the request path with `/merchant`. Behind a path prefix the guard is skipped and the route still runs. Checked with the pinned FastAPI on a small test application, not on this one. Reading routes have no second check. Before any hosting |
| TB-10 | High if hosted | Open. Deferred with FA-50 (D-028): no reviewer sign-in is hosted. **28 December 2026, pull request 29 (`06b7336`):** the hosted synthetic demo serves no sign-in or sign-out route at all. The per-username limits stay open with FA-50. | Stage 8, before FA-50 | Sign-in limits are for each username only. A known username can be kept locked. Any made-up username costs one scrypt run and one row that can never be deleted. Also raise the scrypt cost and give the cookie a `__Host-` name |
| TB-11 | Medium if hosted | **Fixed in code, merged in pull request 29 (`06b7336`), 28 December 2026:** the hosted synthetic demo no longer serves `/docs`, `/redoc`, `/openapi.json` or `/test-mode`; the local lab still does. Before: Open. **D-028:** still needed before any hosting. The hosted synthetic demo must not serve `/test-mode`, `/docs` or `/openapi.json`; step 6 checks this. | Stage 8 | `/test-mode/events` (list, detail, add a note), `/docs` and `/openapi.json` answer without sign-in, in the same application as the desk. Before any hosting |
| TB-12 | Low | Open. Not scheduled (D-028): low, and merchant code is frozen. With the optional preview if it is built. | Stage 8 | A value cut-off change records no reviewer |
| TB-13 | Low | Open. Not scheduled (D-028): low, and merchant code is frozen. With the optional preview if it is built. | Stage 8 | Decision refusals are matched by their message text. Use named error types, with the tests unchanged |

## 9. Decisions and proposals

Text is in [DECISIONS.md](DECISIONS.md) and [PROPOSALS.md](PROPOSALS.md). This is only an index.

| ID | About | Status |
|---|---|---|
| D-001 | Blueprint is the frozen specification | In force |
| D-002 | Rank a day after it closes | In force for the benchmark |
| D-003 | Replay, case, decision, audit and policy lab are required | In force |
| D-004 | Test Mode is separate from accuracy | In force. D-021 extends it |
| D-005 | Name | In force |
| D-006 | F1 to F11 are the target | In force. D-015 adds to it |
| D-007 | Complete days only | In force |
| D-008 | 1% policy and limits | In force |
| D-009 | Policy Lab release | In force |
| D-010 | Synthetic demo | In force |
| D-011 | Preprocessor wording | In force |
| D-012 | N3 for integration and final test, not active | In force |
| D-013 | Private repository | In force. D-022 adds to it |
| D-014 | Feature contract 2 and B1 | In force |
| D-015 | Direction, target, scope and S0 to S13 | In force, except its product and release priorities, which D-028 supersedes. The record stays |
| D-016 | AI architecture and merchant scoring | In force |
| D-017 | AI case assistant | In force |
| D-018 | Review time and live queue | In force |
| D-019 | Final test: N3, comparisons and results | In force |
| D-020 | Identity results | In force |
| D-021 | Test Mode in the desk, and one refund | In force |
| D-022 | Development workflow | In force |
| D-023 | Amounts N3 accepts | In force |
| D-024 | The ten-stage order | In force. Replaces the order in point 4 of D-015. The order of the work that remains is D-028's |
| D-025 | Stage 4 behaviour rules | In force. Approved by the owner on 26 December 2026; written into DECISIONS.md and confirmed by the owner on 27 December 2026 |
| D-026 | Stage 5 live queue: value cut-offs, planning time, case locks, data problems | In force. Approved by the owner on 26 December 2026; written into DECISIONS.md and confirmed by the owner on 27 December 2026, with the 60-minute maximum lock, the valid review durations and the data-problem check kept |
| D-027 | Finish the roadmap with targeted improvements | Approved by the owner on 27 December 2026, with the roadmap and all 210 tracked IDs. Adds to D-015 to D-024. The lab runs on A0 and the N3 replay is deferred ([text](DECISIONS.md#d-027-p-038-finish-the-roadmap-with-targeted-improvements)). **Its product and release priorities are superseded by D-028.** Its safeguards, the S5 addendum and its records stay. |
| D-028 | ML-first ReviewBound: the trained fraud-ranking engine is the central intelligence | Approved by the owner on 27 December 2026. Supersedes the product and release priorities of D-015 and D-027 where they conflict. Removes no record and weakens no safeguard ([text](DECISIONS.md#d-028-ml-first-reviewbound)) |
| D-029 | Concept D and the frontend acceptance contract | Approved by the owner on 29 December 2026. Opens step 5. Changes no contract and no result ([text](DECISIONS.md#d-029-concept-d-and-the-frontend-acceptance-contract)) |
| D-030 | Frontend accepted, scope frozen, step 7 deferred | Decided by the owner on 30 December 2026. Publishing, hosting and submission each still need a separate yes ([text](DECISIONS.md#d-030-frontend-accepted-scope-frozen-step-7-deferred)) |
| D-031 | MIT licence and an audited public snapshot | Decided by the owner on 30 December 2026. The push and the submission still need a separate yes ([text](DECISIONS.md#d-031-mit-licence-and-an-audited-public-snapshot)) |
| D-032 | Public release approved, development scope frozen | Decided by the owner on 30 December 2026. Published at `442a37a`, `v1.0.0`. Hosting and submission are not approved ([text](DECISIONS.md#d-032-public-release-approved-development-scope-frozen)) |
| D-033 | Revised public documentation approved | Decided by the owner on 1 January 2027. The scope stays frozen and the `v1.0.0` tag is unchanged ([text](DECISIONS.md#d-033-revised-public-documentation-approved)) |

| ID | About | Status |
|---|---|---|
| P-001 | Evidence sufficiency | Idea returns as FA-31. Original not approved |
| P-002 | Name | Accepted, D-005 |
| P-003 | Return-risk model | Deferred |
| P-004 | Real abuse-ring claims | Deferred. No such claim |
| P-005 | Slack alerts | Deferred |
| P-006 | Complete days | Accepted, D-007 |
| P-007 | 1% policy | Accepted, D-008 |
| P-008 | Synthetic demo | Accepted, D-010 |
| P-009 | Model route | Answered by M1 to M4B |
| P-010 | Preprocessor identity | Closed, D-011 |
| P-011 | Behaviour inputs | Approved for research. Product use through D-014 |
| P-012 | C and D columns | Deferred |
| P-013 | Experiment rules | Agreed |
| P-014 | Repeat without 28 days | Done |
| P-015 | First and repeat finds shown apart | Pending. Recommended for S12 |
| P-016 | Late-label results shown | Pending. Recommended for S12 |
| P-017 | Promotion record | Pending. Recommended for deferral |
| P-018 | Cost of capacity with uncertainty | Pending. Recommended for S12 |
| P-019 | Which case picks the model | Agreed |
| P-020 | P1 as a reference | Done |
| P-021 | CatBoost challenger | Deferred |
| P-022 | Confirm N3 | Done |
| P-023 | P-010 wording | Accepted, D-011 |
| P-024 | Results with and without identity data | Approved, D-020 |
| P-025 | Promote N3 | Partly approved, D-012 |
| P-026 | Feature contract 2 | Approved, D-014 |
| P-027 | N3 in the final test | Approved, D-019 |
| P-028 | Second Policy Lab release | Pending. Recommended for deferral. It does not depend on N3 activation, so D-027 leaves it open |
| P-029 | Private repository | Approved, D-013 |
| P-030 | Amounts N3 accepts | Approved, D-023 |
| P-031 | Direction and roadmap | Approved, D-015 |
| P-032 | AI architecture | Approved, D-016 |
| P-033 | AI case assistant | Approved, D-017 |
| P-034 | Review time and queue | Approved, D-018 |
| P-035 | Test Mode and refund | Approved, D-021 |
| P-036 | Workflow | Approved, D-022 |
| P-037 | The ten-stage order | Approved, D-024 |
| P-038 | Direction amendment and development plan | Accepted by the owner on 27 December 2026 (D-027), with its rows, packages and gates |

**Owner decisions still to come, each on its own:**

| When | Decision |
|---|---|
| After S4 | Open the final test |
| After S5 | Show N3 in the lab (activation). **Not now:** N3 stays inactive (D-027). A new decision would reopen B1.4 and B1.5 |
| At S9 | Go on with the refund, after its check |
| At S10 | Provider and first model call. Later, whether to ship |
| At S12 | P-015, P-016 and P-018 |
| Any time | P-017 and P-028 |
| At S13 | Public release, hosting, licence, Git history, and whether group results may be public |
| Done | Pull request 19 was merged by the owner on 27 December 2026, at `657ef0b`. TB-9 to TB-12 stay open in their packages |
| Before FA-40 is built | **Not due: deferred by D-028.** Data contract version 1.1 (FA-07). Preparation was approved on 27 December 2026. Still the owner's: accept the written version 1.1; and card issuer and last 4, only after their availability, need and privacy effect are verified |
| Before each laptop sitting | **Not due: deferred by D-028.** Sitting A: LC-7, LC-9 and LC-10. Sitting B: LC-8 and one refund through the desk |
| After LC-9 | **Not due: deferred by D-028.** Switch BR-1 on |
| After LC-7 and the sending code | **Not due: deferred by D-028.** Switch refund sending on |
| Before the first provider call | **Not due: deferred by D-028.** Whether test-card payment facts may be sent with synthetic orders. Until then they are not sent |
| Before the first provider call | **Not due: deferred by D-028.** The names of the case author, the checker and the two reviewers |
| Before the screens of step 5 | Record the lab contract freeze, at the end of step 4 (D-028). The desk contract freeze (FA-48) is deferred |
| When part A of S1 is merged | Record the demo API freeze, so that the entry screen may start (D-028, step 1). Done, 27 December 2026 ([PROGRESS](PROGRESS.md)) |
| Before step 7 | Whether the optional Test Mode preview is built or cut |
| Before step 8 | Whether real dataset rows may appear in the video |
| After LC-13 | **Not due: deferred by D-028.** The hosted desk demo (FA-50) |

## 10. Deferred work, and what would reopen it

| Item | Why it waits | Reopen when |
|---|---|---|
| FA-24 Chat questions | Open-ended and hard to test | FA-23 ships, and reviewers ask things it does not answer |
| Tool-using agent | One case fits in one request | S10 shows failures caused by evidence that could not be supplied in advance |
| FA-33, FA-35 Merchant models | No labels | A pilot has enough real outcomes, including outcomes of unreviewed orders |
| FA-34 External data | Nothing suitable found | A real, permitted, labelled merchant dataset appears |
| FA-36, F13 Drift | No live traffic | A pilot runs |
| FA-39 Many merchants | One demo merchant | A commercial decision |
| F12 Graph view | A list is enough | Reviewers need more than direct links |
| Early public release (S7) | The owner put the frontend and release last | A review date is announced, or the owner wants something public sooner |
| Capture after approval | Refund fits the default payment setting better. Razorpay documents manual capture for a single order, but D-021 point 5 keeps capture out (D-027) | A merchant uses manual capture, and the owner decides again |
| Contesting disputes | A different job | Outcomes in S9 show a need |
| B1.6, P-028 | A page of totals does the job | Two models must be compared on screen |
| P-012, P-021, M3c-2B, M3c-3 | Model research is closed | New owner decision, and a new untouched test period |
| P-017 Promotion record | The M4B report already holds it | A second model is promoted |
| Constraints file for packages | D1 follow-up | CI and laptop package versions differ |
| B1.4, B1.5 N3 reasons and replay | N3 failed the D-008 limits and is inactive (D-027) | The owner activates N3 |
| Behaviour rules version 2 | Version 1 is frozen and bridge-tested. A new signal needs a new version and a new test | FA-40 is verified, and the owner asks for one |
| Merchant "always review" flags | Useful and small, but not needed for the first release | After the first release |
| FA-40, FA-41, FA-42, FA-45, contract version 1.1, LC-8 to LC-10 | Merchant-specific expansion is frozen: the trained ranking engine is the centre of the product (D-028) | An owner decision after the ML-first release |
| FA-16 sending, LC-7 | Refund execution is frozen (D-028). What is built stays, and nothing is sent | An owner decision after the ML-first release, then LC-7 first |
| S10, FA-43 for merchant cases, FA-44, TB-8, LC-11 | The merchant-specific assistant test is frozen (D-028) | An owner decision, a provider approval and named reviewers |
| FA-50, TB-10, LC-13 | Hosted merchant operations are frozen (D-028) | An owner decision. TB-9 to TB-11 are fixed first |
| FA-48 desk contract, FA-46 demo store, desk screens | No desk screen is built, except one optional preview (D-028) | The owner asks for the desk screens |
| Step 7, the new Test Mode preview, with TB-7, TB-12 and TB-13 | The owner deferred it (D-030). The existing Test Mode receiver and page stay as they are | An owner decision after the release |

## 11. Laptop checks still open

**Merged is not verified.** LC-1 to LC-6 were required before S5. LC-1, LC-2, LC-3, LC-5 and LC-6 passed, and LC-4 was accepted by an owner-approved exception. S5 then ran once and is closed.

| ID | Check | Step | Status |
|---|---|---|---|
| LC-1 | N3's 38 inputs on real payments (B1.1) | S2 | **Passed**, 26 December 2026, at `2dbaf76`. All 38 inputs equal for 472,006 payments |
| LC-2 | Package and verify the real N3 files (B1.2) | S2 | **Passed**, 26 December 2026, at `2dbaf76` |
| LC-3 | Packaged N3 gives M4B's saved scores (B1.2) | S2 | **Passed**, 26 December 2026, at `2dbaf76`. 115,790 payments, every hash equal |
| LC-4 | Full Windows test run with private files (D1) | S2 | **Accepted by an owner-approved exception, 28 December 2026; not a clean full-suite pass:** at `a29c3de`, 951 tests, 950 passed, 1 Windows portability error, 0 skipped; pull request 35 (`5f22e43`) corrected the test's termination signal with no assertion changed, and that module then passed 4 of 4 on Windows; the whole suite was not run again. Before: **Passed again**, 27 December 2026, at `aa8e933` (D-028, step 2). 782 tests in 71 modules, 0 failures, 0 skips. PostgreSQL 18. Before: **Passed**, 26 December 2026, at `2dbaf76`. 505 tests, 0 failures, 0 skips. PostgreSQL 18, not 17.11: see PROGRESS. |
| LC-5 | Loader leaves A0's scores unchanged (B1.3) | S2 | **Passed again**, 27 December 2026, at `74de139` (D-028, step 2). A0 and N3 each reproduced 115,790 development scores; all four hashes equal. N3 stays inactive. Before: **Passed**, 26 December 2026, at `889b410`. A0 and N3 each reproduced 115,790 scores; all four hashes equal. |
| LC-6 | Rehearsal on saved research scores (T6A) | S4 | **Passed**, 26 December 2026, at `955b9b6`. M4B's days 102 to 140 with the frozen A0 and N3 files: day totals and N3's two intervals equal M4B's published ones; exit 0. A rehearsal, never a held-out result |
| LC-7 | One Test Mode refund works as documented | Before S9 | **Deferred (D-028):** refund execution is frozen. Before: **Due now** (D-027). It comes before the sending code is built (D-021 point 3). Owner only |
| LC-8 | One Test Mode payment linked to a registered order | S8 | **Deferred (D-028):** merchant-specific expansion is frozen. Before: Not run. Each event is saved once, a changed body answers 401, and the order shows the payment |
| LC-9 | Failed attempts read from the order's payments | Before BR-1 is switched on | **Deferred (D-028):** merchant-specific expansion is frozen. Before: Not run. One failure and then one success give two attempts with an error reason. Read-only |
| LC-10 | Card fields on a domestic and an international test card | With FA-40 | **Deferred (D-028):** merchant-specific expansion is frozen. Before: Not run. Records what `international` and `card` really hold |
| LC-11 | First provider call, development cases, then the locked run | S10 | **Deferred (D-028)** with S10. Before: Not run. Needs the owner's provider approval. Synthetic cases only |
| LC-12 | End-to-end run from a clean environment | S13 | **Passed, 29 December 2026,** points A1 to A10, from a clean clone and on the owner's own set-up ([record](results/journeys/2026-12-29-journeys.md)). Before: Not due yet. **Re-scoped (D-028):** the local historical model journey of step 6, from a clean environment with the private data. Before: the twelve points of FA-49 |
| LC-13 | Hosted demo: isolation, abuse and reset | Before FA-50 | **Deferred (D-028)** with FA-50. Before: Not due yet. Two visitors cannot see each other's orders. Many bad sign-ins lock nobody else and stay under a storage limit. A rebuild restores the seed. **Hosting conditions found in the acceptance review of 28 December 2026:** the API reads a whole request body before its 16 KB checks, so a host must cap bodies in front of it (for example a proxy limit of 16 KB); and the demo isolation is chosen by both database settings naming the demo database, so a host must keep that setup. |

## 12. Decision register of the reconciliation report

| Report decision | Now in |
|---|---|
| 1, 2, 16 | D-015 |
| 3, 4, 5 | D-016 |
| 6 | D-017 |
| 7 | D-018 |
| 8, 15 | D-019 |
| 9 | D-020 |
| 13, 14 | D-021 |
| 17 | D-022 |
| 11 | D-023, brought forward by the owner |
| 10 | P-028, pending |
| 12 | B1.5 row, S11 |
| 18 to 24 | "Owner decisions still to come", section 9 |
