# V1 release plan and T0 audit

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](README.md).

**Current status:** version 1.0.0 is released and the development scope is frozen (D-032). The plan that led to the release is [section 11.10, the eight steps](#1110-correction-of-27-december-2026-d-028). It replaced the order of the [ten stages in section 11](#11-roadmap-s0-to-s13) for the work that remained at that time. Sections 1 to 10 are kept as history and detail. Where they give an older task order, section 11 replaces it. Every requirement and its status is in [REQUIREMENTS.md](REQUIREMENTS.md).

**Contents**

- [Initial audit](#1-t0-audit), [assessment of the input plan](#2-assessment-of-the-handoff) and [model decision](#3-the-model-decision)
- [Agreed features](#4-agreed-features), [implementation order](#5-implementation-order) and [task rules](#6-rules-for-every-task)
- [One-click entry work order](#7-t2c-work-order), [checks not run in the audit](#8-not-checked-in-t0), [model work](#9-model-work-m1-to-b1) and [README plan](#10-readme-plan)
- [The ten stages](#111-the-ten-stages), [dependencies](#112-dependencies), [completion criteria](#113-when-a-stage-is-finished) and [contract freeze](#114-contract-freeze-between-stages-8-and-9)
- [First amendment (D-027)](#119-amendment-of-27-december-2026-d-027) and [correction (D-028), with the final order of work](#1110-correction-of-27-december-2026-d-028)

## Status during model research

**Status, 25 December 2026:** T0, T1, T2a and T2b complete. M1 and M2 are accepted. M3a is reviewed. M3b and M3b-2 are accepted. M3c-1, the five-seed check, and its [evidence closure](research/m3c1-seed-stability/M3C1_REPORT.md#15-evidence-closure-24-december-2026) are accepted with their documented limitations. M3c-2A, the [CatBoost safety check](research/m3c2-catboost/SAFETY_REPORT.md), is accepted, and broad model research is closed. [M4A](research/m4-model-selection/M4A_REPORT.md) is complete. P-010 is closed by D-011. [M4B](research/m4-model-selection/M4B_REPORT.md) is complete: N3 passed every rule. **D-012: N3 is approved for integration preparation and as the final-evaluation candidate. It is not active, and A0 stays installed.** The [evidence index](research/evidence/README.md) and the handover guide are ready. P-026 and P-029 are approved (D-014, D-013). **The CI and environment check is done as [D1A to D1C](research/d1-linux-ci/D1_REPORT.md) in pull request 1. The full Windows run with private artifacts is still an outstanding local check. B1.1, the 38 N3 inputs in the product, is accepted by the owner and merged through pull request 2 ([report](research/b1-1-production-features/B1_1_REPORT.md)). Its real-data check is still local. B1.5 must start history at the first training payment. B1.2, the N3 model and codes as a checked package, is accepted by the owner and merged through pull request 3 ([report](research/b1-2-model-packaging/B1_2_REPORT.md)); packaging and checking the real files is a local step, not done. B1.3 to B1.7 have not started.** No final-test label was read.

**Earlier order, set by the owner on 23 December 2026 and replaced by section 11:** T1 → T2a → T2b → **M1** → M2 → M3 → M4 → B1 → T2c → T3a → T4 → T5 → T3b → T6 (separately authorized) → T7.

M1 to B1 are described in [section 9](#9-model-work-m1-to-b1). B1 and later each need approval. No screen work was dropped: T2c, its work order in section 7 and all 22 findings in [the T1 audit](research/2026-12-23-t1-frontend-audit.md) are unchanged.

**Input:** the owner's `ReviewBound-Claude-Handoff.md` (23 December 2026), checked against this repository and its local databases. This file replaces neither `ROADMAP.md` nor `DECISIONS.md`. Items marked "owner decision" are in `PROPOSALS.md`.

## 1. T0 audit

### Git

| Item | Finding |
| --- | --- |
| Branch | `backup/local-latest` at `1f8a1d4`, same as GitHub |
| Compared with `main` (`5e36dc2`) | 8 commits ahead, 0 behind. This is a safe base for new work. |
| Uncommitted | `docs/FEATURES.md`, plus the T0 documentation changes |
| Stashes | None |
| Other worktrees | `data/processed/p2-t5-clean` and one missing temporary folder. Both left alone. |

### Databases, all read with read-only connections

The current API code was called directly against three preserved databases. All summary, case and missed-case reads worked, apart from the expected refusal noted below.

| Database | State | Best use |
| --- | --- | --- |
| `reviewbound_p3_t9_smoke_gate` | Completed small run: 62 cases, all with explanations, 3 decisions, 3 reveals, 160 missed positives | Completed screens. **Better than either database named in the handoff.** |
| `reviewbound_p3_t7_acceptance_final` | Active small run: 31 of 62 cases released, 3 decided. Missed cases correctly refused. | Active review |
| `reviewbound_p3_t9_full_gate` | Completed full run: 1,143 cases, 4,009 missed, no decisions or explanations | Full-period check |
| `reviewbound-p4-t9-postgres` container | Stopped. It used temporary storage, so the real Razorpay receipts are gone. | None |

All three working databases have migrations 0001 to 0003. Only Evidence needs 0004. Work on copies.

### Artifacts

- Both raw data files, the model and the Policy Lab release match their recorded hashes.
- The preprocessor is the reconstructed one (`e093cf2b…`). D-009 lists the historical one (`849525aa…`). The historical one is [reproduced byte for byte](research/m4-model-selection/M4A_REPORT.md#4-p-010-solved). The owner accepted the wording in D-011.
- No sign of an earlier final-test run was found in `artifacts/`, `data/processed/` or the code. No command to run one exists.

### Blockers found in T0

T1 cleared the first three, except the licence, which waits for the owner.

| Blocker | Fixed in |
| --- | --- |
| Nothing is running on ports 8000, 8011 or 4173 | T1 |
| README says "Phase 0" | T1 |
| No CI, licence or `.gitattributes` | T1 |
| Database rules reject a synthetic run | T2 |
| Entry needs a pasted replay ID | T2 |

## 2. Assessment of the handoff

**Verdict:** the plan is sound and should be followed, with the corrections below. Its best idea is the two-slot example, because it turns the budget trade-off into something a reader can work through.

### Confirmed

- 542 against 384 at 1%, a precision gain of 13.82 points [9.11, 18.90], and 29 wins, 6 losses and 4 ties by day.
- The 1% to 2% step: 1,156 more reviews, 327 more positives, 829 more negatives, and about 77 hours at four minutes each.
- The $13,956.015 estimate at 1%.
- The example's budget sizes of 1, 2, 4 and 10, with 1, 1, 2 and 2 positives.
- Next-case navigation searches only the current page (`ReplayQueue.tsx:30`).
- A negative label does not prove an escalation was wrong. The earlier "wrongly escalated" scorecard idea is withdrawn.
- Score × amount is not a valid expected loss while scores are uncalibrated. Money-aware ranking is deferred.

### Corrections

| # | Handoff | Correction | Evidence |
| --- | --- | --- | --- |
| C1 | Add a synthetic source "if needed" | It is needed. Add migration 0005. | `replay_kind` allows only `smoke` and `full`. |
| C2 | Limit session lifetime and storage | Use a separate demo database that can be dropped and rebuilt. Individual sessions cannot be deleted. | Triggers block deletion of decisions, reveals and audit events. |
| C3 | Label explanations as illustrative | Use a small, published points formula as the demo scorer. Its reasons are then true and add up exactly. | `model_explanations` requires contributions to reconcile within 0.00000001. Invented reasons would misuse it. |
| C4 | Demo finishes after both reveals | Enforce this in the shared completion service for synthetic runs. | Completion today does not require decisions, and the general endpoint could bypass a demo-only check. |
| C5 | Scores are independent of labels | Say plainly that labels were placed at ranks 1, 3 and 11 on purpose. | The example is built to teach. It is not evidence. |
| C6 | Separate API ports 8000 and 8011 | Use one API process. | One process served replays, cases and Policy Lab together. |
| C7 | Restore from the T7 and T8 databases | Prefer `t9_smoke_gate` for completed screens. | T8 period data has no explanations. |
| C8 | Richer model "later, v2" | Decide **before** T6. After the final test is opened, a later model has no clean test left. | Section 3 below. |
| C9 | Four-screen interface leads with capacity | Lead with the human decision. | A capacity curve alone is not unique. |

## 3. The model decision

| Option | Gain | Cost |
| --- | --- | --- |
| **A. Final test on the current model** | Fastest route to the evidence Track 02 asks for | Any better model later has no clean test |
| **B. Time-limited model work first, then the final test** | Possibly much better results | New feature contract and decision, rebuilt replay and Policy Lab |

**Evidence for B.** An exploratory test used training-period rows only and a simplified pipeline.

These are not project results. Conditions, evidence and flaws are in [the experiment note](research/2026-12-23-feature-headroom/README.md).

| Test days | Current inputs, precision at 1% | With `C`, `D`, `M`, distance and hour |
| --- | ---: | ---: |
| 61 to 80 | 73.2% | 96.6% |
| 81 to 100 | 46.7% | 86.7% |

**Evidence against B.** `FEATURE_CONTRACT.md` excludes these columns until their meaning and availability are shown. They are masked, so availability can probably be stated only as an assumption. Reasons would also be harder to explain.

**Update, 23 December 2026:** the owner chose to do the model work before the screens. The text below is the original T0 advice.

**Recommendation:** build T1 to T5 first, because none of them depends on the model. Then choose. If time allows, choose B and start with recent-activity counts, which use only fields already permitted. If the deadline is close, choose A.

## 4. Agreed features

| Feature | Release |
| --- | --- |
| One-click synthetic demo with two cases | V1 |
| Plain reasons from saved values | V1 |
| Decision breakdown after completion | V1 |
| Missed-case comparison at four budgets | V1 |
| Budget recommendation with stated assumptions | V1 |
| 542 against 384 in README, video and Methodology link | V1 |
| Next undecided case across pages | V1 |
| Restart and lost-response demonstration | V1 |
| Final evaluation report | V1, separate authorization |
| Advance to end of day | If time allows |
| Richer model | Owner decision before T6 |
| AI summary, change warning, related payments | After V1 |
| Money-aware ranking | Deferred until scores are calibrated |

### Budget recommendation rules

- Compare the four approved budgets for one ranker, one release and one set of assumptions.
- Say "highest estimate among tested budgets", never "best" or "savings".
- On a tie, show the smaller workload.
- If no estimate is positive, say so.
- If any budget is missing, give no recommendation.
- It never changes the active 1% policy.

### Reasons

Use the value, history count and history mean stored with each explanation. Show "6 times the usual amount" only when the mean is above zero and the group and count are shown. Otherwise state that there is no usable history.

## 5. Implementation order

T4 moves ahead of the wider T3 work, because the debrief is the payoff of the demo.

| Task | Work | Done when |
| --- | --- | --- |
| **T1. Foundation — done** | One API process, documented start command, accurate README status, `.gitattributes`, CI without private data, run copies of the two small databases | A populated run opens in the browser. CI passes. |
| **T2a. Demo data — done** | Migration 0005, points scorer, 200-payment fixture, separate demo database | The real allocator selects ranks 1 and 2. No outcome appears in any early response. |
| **T2b. Demo sessions — done** | Start or resume endpoint, session ownership, server completion rule | Two browsers stay separate. Double-click makes one run. |
| **M1 to B1. Model work** | See section 9 | M1, M2 and M3a done. The rest needs approval. |
| **T2c. One-click entry** | "Start demo" first, replay ID under an operator section | A new visitor reaches a case in one click. |
| **T3a. Case reasons** | Rank, amount, history, opposing reason, missing data | Every sentence traces to a saved value. |
| **T4. Debrief** | Decision table and four-budget comparison after completion | Counts reconcile. Early and cross-session reads are refused. |
| **T5. Policy Lab** | Workload differences, recommendation, link to stronger baselines | All fixed values unchanged. Ties and errors handled. |
| **T3b. Navigation** | Next undecided case across pages, optional advance to end of day | A case on page two can be found. |
| **Gate** | Moved to M4: owner chooses the model | Recorded in `DECISIONS.md` by the owner |
| **T6. Final evaluation** | Build and rehearse the command, then one authorized run | Report published, pass or fail |
| **T7. Release** | Full browser run, screenshots, setup guide, diagram, video | A new user can start without help |

**Design throughout:** keep the white and blue look and the four screens. Check 1440 × 900, 390 × 844 and 320 pixels wide, keyboard use, focus, contrast and 200% zoom.

**Cut first if time is short:** advance to end of day, animation, further Razorpay demonstrations.

## 6. Rules for every task

1. Work on a task branch. Commit small steps after checks pass.
2. Never modify the preserved databases. Copy them.
3. Keep historical, synthetic and Test Mode evidence visibly separate.
4. Do not train a model or read final-test labels without separate approval.
5. Update `PROGRESS.md` with changes, exact checks, results, risks and the next task.

## 7. T2c work order

T2b is done. See [DEMO_API.md](DEMO_API.md) and the T2b entry in [PROGRESS.md](PROGRESS.md).

**Goal:** a new visitor presses one button and is looking at a labelled synthetic case. They can finish both cases, refresh at any point, and start again.

**Authority:** D-010. Keep the four screens. No backend change should be needed.

**Steps**

1. **Failing tests first.** Vitest for each state in "Done when". Playwright for the full journey on the real API, at 1440x900 and 390x844.
2. **Keep the error code.** `ApiError` in `web/src/api.ts` keeps only the status. Add `code`, and typed calls for `/demo`.
3. **One set of screens, two sources.** Give the review components a small object with the calls they need, one for historical and one for demo routes. Do not copy `ReplayQueue` or `CasePanel`. The demo answer is `synthetic_outcome`, so map it in that object.
4. **Entry screen.** "Start demo" is the main action. If `GET /demo/session` says `active`, show "Resume demo" instead. Move the replay ID form under a closed "Operator" section.
5. **Start key.** Make 32 random bytes with `crypto.getRandomValues`, as base64url. Keep it in `localStorage` so all tabs share it. Use it for every retry, and delete it after a 200. On `start_key_used`, make a new one and retry once.
6. **Labels.** Show `context` from the API on every demo view. Replace the fixed "IEEE-CIS historical replay" text in `CasePanel.tsx` and `ReplayQueue.tsx`. Word the outcome as invented for the demo, never as fraud.
7. **Saved work.** Restore the view from `GET /demo/session`. After a lost response, repeat with the same `Idempotency-Key`, then read `workflow-state`. Keep the typed reason until the save is confirmed.
8. **Finish.** At `ready_to_complete`, offer Complete with a confirmation. At `completed`, show the counts and receipt, and "Start again" when `can_start_again` is true, also with a confirmation. The full debrief and budget comparison are T4.
9. **Hide playback in the demo.** The day is already released, so "Advance one event" has no use there.
10. **Allow the demo in the app.** `local_app.py run` already switches on `/demo`. Keep refusing `--database reviewbound_demo`: demo runs belong on the demo routes only.
11. Fix the findings assigned to T2c: B1, B9 (entry), B10, B11 (open), P5 (entry, queue), P7, P8 and P9. Close one only after its acceptance check passes.

**Every state needs a screen**

| State | From |
|---|---|
| Checking for a session | request pending |
| Not started, active, expired | `status` |
| Preparing | start pending (0.4 s alone, about 2 s when busy), or `state: preparing` |
| Full, too many starts, unavailable | `demo_full`, `too_many_starts`, `demo_unavailable` |
| No connection | failed request |
| In review, ready to complete, completed | `state` |
| Run limit reached | `can_start_again: false` on a completed run |

**Done when**

- One click from the first screen reaches a case, with no ID to paste.
- Refreshing after start, decision, reveal and completion returns to the same place.
- A double-click and two tabs show one run.
- Every demo view says it is synthetic, and none says IEEE-CIS, LightGBM or fraud.
- No outcome appears before its reveal.
- Start again asks first and keeps the finished run.
- Historical screens and their tests still pass.
- Checks pass at 1440x900, 390x844 and 320 px, at 200% zoom, and by keyboard only.

**For later tasks**

- **T3a** changes the shared case screen. T2c should keep its changes there small: labels, focus and source.
- **T4** can use `DemoRun` (counts and receipts), `completion`, `earlier_runs` and `missed-cases`. It must add the four-budget comparison itself, only after completion, with the same ownership check (`OwnedRun` in `api/routes/demo.py`).
- **T5** needs nothing from T2b.
- **Public hosting** needs HTTPS, a proxy that passes on `Host`, per-address limits, a plan for clearing the demo database, and corrections TB-1 and TB-2 from [the M1 audit](research/model-improvement-audit/M1_MODEL_AUDIT.md#2-independent-review-of-t2b). It needs its own owner decision. It is **not** part of T6, which is only the protected final evaluation.

**Corrections from the M1 audit, still open.** TB-1 and TB-2 must be done before public hosting.

| ID | Level | Done when |
| --- | --- | --- |
| TB-1 | Medium | One address that starts too many demos gets 429 while another address still can. Unused sessions expire sooner than one day. Both have tests. |
| TB-2 | Medium | Repeated clicks by one visitor use at most one preparation slot, and another visitor can still prepare. A stuck preparation times out. Tested with simultaneous requests. |
| TB-3 | Low | When the guard's own check fails, historical run routes answer 503 and return no data. |
| TB-4 | Low | An unexpected `/demo` error logs where it happened, without values. The visitor still sees 503. |
| TB-5 | Low | The database itself refuses to complete a synthetic run with no cases, after a migration tested on existing rows. |
| TB-6 | Low | `test_lock_delay_is_bounded_and_exact_redelivery_recovers` passes reliably in CI. Recorded 26 December 2026, owner's request: it failed on two of three CI runs after `d4d0aaa` (503 within the 0.2-second budget, first on the redelivery and once on the very first request), passed on rerun and 10 times out of 10 locally. The webhook code was not changed. **Investigated 26 December 2026:** each request opens a new database connection and hands the work to a worker thread inside the 0.2-second budget, and a request that times out may keep its database work running after its 503, which can delay the redelivery. Not reproduced locally in 20 runs, 10 of them under full CPU load, so it looks specific to CI. **Next step, in stage 8:** print each phase's time when the test fails, without changing its assertions or budget, and fix the cause that shows. The test is not weakened meanwhile. |

## 8. Not checked in T0

T1 has since covered the first two.

- Test suites were not rerun. The last full run was 22 December 2026: 196 backend, 63 frontend and 3 browser tests passed.
- The app was not opened in a browser.
- Model scores were not recalculated. File hashes were checked.

## 9. Model work, M1 to B1

These names are separate from the older M1 to M7 in REMAINING_DELIVERY_ROADMAP.md.

| Milestone | Work | Status |
| --- | --- | --- |
| **M1** | [Audit, research and experiment plan](research/model-improvement-audit/M1_MODEL_AUDIT.md) | Accepted |
| **M2** | [New features and experiment runner](research/m2-feature-engineering/M2_REPORT.md). No training. | Accepted |
| **M3a** | [Baseline, encoding and tree count](research/m3a-encoding-and-iterations/M3A_REPORT.md), stages A to C | Reviewed. M3b built on it |
| **M3b** | [Source of the gain, late labels, raw card1 and behaviour inputs](research/m3b-diagnostics-and-behaviour/M3B_REPORT.md) | Accepted |
| **M3b-2** | [Behaviour families one at a time, card codes and combinations](research/m3b2-family-attribution/M3B2_REPORT.md) | Accepted |
| **M3c-1** | [Five seeds for seven setups](research/m3c1-seed-stability/M3C1_REPORT.md) | Accepted with its documented limitations. [Evidence closure](research/m3c1-seed-stability/M3C1_REPORT.md#15-evidence-closure-24-december-2026) complete |
| **M3c-2A** | [CatBoost safety check](research/m3c2-catboost/SAFETY_REPORT.md) on made-up data | Accepted |
| **M3c-2B** | One CatBoost challenger on N3 and L5: [revised protocol](research/m3c2-catboost/PROPOSED_PROTOCOL.md), at most 58 fits | **Deferred, not authorised** |
| **M3c-3** | Optional research on the masked C and D columns | **Deferred, not authorised** |
| **M4A** | [Research closure, candidate rule and P-010](research/m4-model-selection/M4A_REPORT.md). No training | Complete. P-010 wording accepted (D-011) |
| **M4B** | [One validation check of N3](research/m4-model-selection/M4B_PROTOCOL.md), then the owner's model decision | [Complete](research/m4-model-selection/M4B_REPORT.md): N3 passed. Decision: D-012. Closed, it cannot run again |
| **B1** | [Update the backend and evidence](research/m4-model-selection/M4A_REPORT.md#6-b1-work-only-if-m4b-passes-and-the-owner-promotes-n3), for N3, under [feature contract 2](FEATURE_CONTRACT_V2.md) | Approved (D-014). [B1.1](research/b1-1-production-features/B1_1_REPORT.md) accepted and merged; its local real-data check is not done. B1.5 must replay history from the first training payment ([requirement](research/b1-1-production-features/B1_1_REPORT.md#111-history-must-start-at-the-first-training-payment-a-b15-acceptance-requirement)). The N3 amount domain (P-030) needs a decision before activation. [B1.2](research/b1-2-model-packaging/B1_2_REPORT.md), the checked package, accepted and merged; its local check of the real files is not done. B1.3 to B1.7 not started. B1.6 needs P-028 |
| **T6A** | [Rehearse the final run](research/m4-model-selection/M4A_REPORT.md#7-t6a-rehearse-the-final-run-without-opening-it) on permitted data. T6B, the real run, needs its own approval. Include results with and without identity data (P-024) | Planned. Needs P-027 |

**The current model stays unless a new one passes every rule in the plan.** T3a and T5 show model-specific values, so they follow B1.

## 10. README plan

The README stays true to what works today. A section is added only when its evidence exists.

| Section | State | Finished in |
| --- | --- | --- |
| Business problem, what is different, results at equal workload | Done | Rechecked in T7 |
| Research method, A0 to N3, links, limits | Done, 25 December 2026 | Rechecked in T7 |
| Architecture and setup | Done for today's app | B1.7 if N3 is activated |
| Demo workflow | Waiting. There is no demo screen yet | T2c, T4 |
| Product screenshots | Current ones show A0 and the old screens | T7 |
| Backend reliability: safe retries, restart, isolation | Short version done | T7, after TB-1 to TB-5 |
| Final evaluation, pass or fail | Waiting | T6B |
| Video, licence, CI badge | Waiting | T7. The licence is an owner decision |

**Not to be claimed before the evidence exists:** finished screens, an independent test result, N3 being active, or money saved.

## 11. Roadmap, S0 to S13

**Scope approved by the owner, 25 December 2026:** [D-015 to D-023](DECISIONS.md#s0-decisions-d-015-to-d-023).

**Order approved by the owner, 25 December 2026:** [D-024](DECISIONS.md#d-024-p-037-the-ten-stage-order).

**Product:** a desk that helps a merchant decide which paid orders to check before dispatch, with the measured A0 and N3 lab beside it. Reasons: direction reconciliation.

**Amended 27 December 2026:** [D-027](DECISIONS.md#d-027-p-038-finish-the-roadmap-with-targeted-improvements). The stages stay. What was added, what waits and the order of the remaining work are in [11.9](#119-amendment-of-27-december-2026-d-027).

**Corrected 27 December 2026:** [D-028](DECISIONS.md#d-028-ml-first-reviewbound). The trained fraud-ranking engine is the centre of the product. **The order of the work that remains is in [11.10](#1110-correction-of-27-december-2026-d-028).** Sections 11.1 to 11.9 stay as the record of what was approved before, and still describe the finished stages.

**How to read this:** the S-steps say *what* is built and keep their IDs. The stages say *when*. Some S-steps are split, because their backend comes before their screens.

### 11.1 The ten stages

| Stage | Work | S-steps in it | Needs first | Where |
|---|---|---|---|---|
| **0** | Direction, register, workflow, handoff | S0 | Owner | Laptop |
| **1** | **A0 and N3 runtime:** real-file checks, feature parity, loader, compatibility check | S2 | Stage 0 | Cloud code, laptop checks |
| **2** | **Final test:** command, identity reader, rehearsal, then one run | S4, S5 | Stage 1 **verified**. S5 needs **its own approval** | Cloud code. **Run on the laptop only** |
| **3** | **Merchant backend:** data contract, orders, payment intake, TB-5 | S3 contract, S8 intake and orders | Stage 0 | Cloud |
| **4** | **Behaviour rules and bridge test** | S3 rules and bridge | Stage 3 contract | Cloud. Bridge run on the laptop |
| **5** | **Live queue,** merchant decisions, action eligibility, outcomes | S8 queue and decisions, S9 outcomes | Stages 3 and 4 | Cloud |
| **6** | **AI case assistant:** test against the template | S10 | Stage 5 case file. **Provider approval** | Cloud and owner |
| **7** | **Test Mode refund, N3 lab, cost calculation:** backend parts | S9 refund, S11, S12 | See 11.2 | Cloud. Keys and real replay on the laptop |
| **8** | **Security, reliability and integration checks,** TB-1 to TB-4 | S1 backend part, new checks | Stages 3 to 7 | Cloud, laptop |
| **9** | **Frontend:** every screen and all 22 findings | S1 entry, S6, and the screens of S8 to S12 | **Contract freeze,** 11.4 | Cloud |
| **10** | **End-to-end tests, deployment, submission** | S13, with the work of S7 | Stage 9. **Its own approval** | Cloud and owner |

### 11.2 Dependencies

| Work | Must wait for | Does not wait for |
|---|---|---|
| Loader (B1.3) | Nothing after S0 | The laptop checks, which can run beside it |
| Rehearsal (S4) | Stage 1 merged **and verified** | Any merchant work |
| Final test (S5) | A passed rehearsal, LC-1 to LC-6, the owner's approval | Stages 3 to 10 |
| Merchant backend | The data contract | The model work |
| Bridge test | Frozen rule definitions, development data only | The final test |
| Assistant test | The case file from stage 5, frozen test rules, a provider | Its final screen. Reviewers use one plain page for both versions |
| Test Mode refund | Eligibility from stage 5, the owner's refund check (LC-7) | The lab |
| N3 lab backend (B1.4, B1.5) | The final result and **N3 activation**. Deferred while N3 is inactive (D-027, 11.9) | The merchant desk |
| Cost calculation | The final result, or a clear "not run yet" | Screens |
| TB-1 to TB-4 | Nothing. May be done earlier, as a separate task | – |

```text
Track A   Stage 1 --> Stage 2 (final test) --------------> N3 lab (7)  --+
                                                                          |
Track B   Stage 3 --> Stage 4 --> Stage 5 --+--> Stage 6 ----------------+--> 8 --> 9 --> 10
                                            +--> Test Mode refund (7) ---+
```

**Tracks A and B may run together,** because they use different files. At most two branches are active at once. Stage 1 has priority when both need the same person.

### 11.3 When a stage is finished

| Stage | Finished when |
|---|---|
| **1** | A0's scores are unchanged through the loader. The product's 38 values and N3's scores match the M4B evidence on real files. Mixed parts and wrong data are refused before loading. LC-1 to LC-5 pass |
| **2** | The rehearsal passes without reading final data. After approval, one run is published, pass or fail |
| **3** | Orders and Test Mode payments are saved, linked and versioned. Duplicate, late and reordered events are safe. Every field has a source, class and freshness |
| **4** | Rules are frozen before any result. Points add up. The bridge result is published, whatever it shows |
| **5** | The queue gives the same order for the same input at 5, 40, 100 and 3,000 orders. Uncovered orders are listed. Every state has a tested set of allowed actions. Unknown outcomes stay unknown |
| **6** | The locked test ran once and is published. The assistant continues only if every rule passed |
| **7** | One Test Mode refund works once, even when repeated. One N3 replay equals M4B's list, only if N3 is activated (deferred, D-027). The cost calculation shows a range and claims no savings |
| **8** | TB-1 to TB-5 are closed, and TB-7, TB-9, TB-11 and TB-12 (D-027). TB-10 may stay open only while nothing is hosted. The security review has no open high or medium problem. The full journey works through the API, restarts included |
| **9** | Every screen works at all four sizes and by keyboard. All 22 findings are closed in a real browser |
| **10** | A new user can open, use and understand it. The privacy check, licence, video and form are done |

### 11.4 Contract freeze, between stages 8 and 9

The frontend starts when these are stable:

1. Every API answer has a typed schema, tests, and one saved example made from invented data.
2. The case file and, if it passed, the assistant's output have fixed fields.
3. Error codes and states are listed for each screen.
4. No open task will change them.

A later change needs its own small pull request that names the affected screens. **Until then, each backend stage proves its work through API tests and examples, not screens.**

### 11.5 In every stage

- Failing tests first where practical. CI on every pull request.
- **Security from the start:** ownership checks, input limits, no secrets or personal data in logs, safe repeats. Stage 8 reviews all of it together. It is not the first time it is looked at.
- Frozen evidence, D-008 limits and the closed final period stay protected.
- **No large-scale training.** The [377 research fits](AI_RESEARCH_JOURNEY.md) and both models stay as they are.

### 11.6 Trade-offs of this order

| Effect | How it is handled |
|---|---|
| **Nothing public until stage 10.** The earlier plan had a public release after about two weeks. Razorpay has not announced the next review date | The owner may still order an early release, as a new decision. The demo backend is ready for one |
| **Problems in the screens show up late** | Saved API examples, the contract freeze, and one plain page for the assistant test |
| **The merchant rules will probably miss the final test** | D-019 already covers this. The bridge test on development data is their evidence |
| **Stage 9 is large** | It is split into small pull requests, one screen each, starting with the demo entry |

**D-028 replaces this cut order: see 11.10.** Before it: **If time runs short, cut in this order:** the assistant (stage 6), then the cost calculator, then outcomes. **Never cut** stages 1, 2, 8 and 10, the lab on A0, or the demo entry. The N3 replay is deferred while N3 is inactive (D-027).

### 11.7 Effort, as an estimate

| Stage | Agent hours | Stage | Agent hours |
|---|---:|---|---:|
| 0 | 1–1.5 | 6 | 3–5 |
| 1 | 1.5–2.5 | 7 | 3.5–5.75 |
| 2 | 2–3.5 | 8 | 2.5–4 |
| 3 | 1.5–2.5 | 9 | 7.5–12 |
| 4 | 1.5–2.5 | 10 | 3–5 |
| 5 | 1.5–2.75 | **Total** | **28.5–47** |

With 20% spare: **34 to 56 agent hours.** Owner time is extra, about 20 to 30 hours. Calendar, part-time: about 4 to 5 weeks. **The final result can be known in the first week or two,** if the laptop checks and the approval are prompt.

**The work that remains after 27 December 2026 is estimated again in 11.9.**

### 11.8 Merchant validation

Conversations with two or three sellers were suggested for stages 3 and 4. No merchant had seen the product when this was written, so its usefulness to merchants is an assumption.

### 11.9 Amendment of 27 December 2026 (D-027)

**Superseded in part by D-028 ([11.10](#1110-correction-of-27-december-2026-d-028)).** The package order, the desk screens, the twelve end-to-end points, the hosted desk demo and the effort below are kept as the record of D-027. They are not the current plan. The rows they name keep their IDs.

**Direction approved by the owner:** [D-027](DECISIONS.md#d-027-p-038-finish-the-roadmap-with-targeted-improvements). **Detail for the owner's review:** [P-038](PROPOSALS.md#direction-amendment-27-december-2026). The ten stages, the S-steps and every gate above stay. This section adds work to them, says what waits, and gives the order of the work that remains.

**Unchanged rules:** A0 is the historical baseline and N3 stays inactive. Neither model scores merchant, synthetic or Test Mode payments. Only synthetic cases go to a model provider. Test Mode keys only. No automatic action. Each switch (BR-1, refund sending, the first provider call) stays off until its check passes and the owner says yes, and is then turned on in its own small pull request.

#### What changed

| Change | Rows |
|---|---|
| The lab runs on A0. The N3 replay and its reasons wait, because they need N3 to be active. The second Policy Lab release (B1.6) does not need that, and still waits only for P-028 | S11, B1.4, B1.5 |
| The desk keeps the Razorpay payment facts it is allowed to see, and matches customers by keyed pseudonym | FA-40, FA-41, FA-05, FA-07 |
| Failed attempts count only after a Razorpay check | FA-09, LC-9 |
| The case brief always has a route, a template and a saved version. It gets text to read | FA-42, FA-43, TB-8 |
| A real reviewer study | FA-44, S10 |
| The Test Mode refund is finished: sent once, reconciled, or shown as unknown | FA-16, LC-7 |
| The API contract is completed before the freeze | FA-48 |
| The merchant's own results | FA-45 |
| A demo store, seeded scenarios and a one-command setup | FA-46, FA-47 |
| One end-to-end check | FA-49, LC-12 |
| A hosted desk demo, only if it can be protected | FA-50, LC-13 |
| Findings from the review of 27 December 2026 | TB-7 to TB-13 |
| The S5 report explains how its two failures relate. No number changed | F7, FA-02 |

#### Work packages

At most two branches are active, with no shared files. Reserved migration numbers: 0012 for package 1 (TB-12), 0013 for package 2, 0014 for package 3, 0015 for package 4. Each package has a task file, listed under the table.

| Package | Stage | What | Needs first | Who | Gate | Agent hours | Owner hours |
|---|---|---|---|---|---|---|---|
| 0 | – | Record this amendment: D-027, the register, this section, the S5 addendum | The owner's approval | Local AI agent (Claude Code). The owner approves the wording | `python scripts/check_docs.py` passes. The S5 report gains text only | 2–3 | 1–2 |
| 1 | 8 | Merge pull request 19. Then TB-7, TB-9 and TB-12, and the written steps for LC-7 and LC-10, in the style of the stage 4 verification | The owner has read pull request 19 | Cloud AI agent | The TB-7 test fails on `main` first. A request under a path prefix answers 401. CI passes | 4–6 | 2–3 |
| A | – | **Laptop sitting A:** LC-7, LC-9 and LC-10, from the merged written steps | Package 1. The owner's approval | Owner, local AI agent | Each result recorded, pass or fail | – | 1–2 |
| 2 | 3, 4 | FA-40, FA-41, and the FA-05 and FA-07 changes. BR-1 reads attempts but stays off | Package 1. Contract version 1.1 accepted | Cloud AI agent | CI with invented provider answers. BR-1 is switched on only after LC-9 | 7–10 | 1 |
| 3 | 7 | FA-16: sending and reconciliation, with the sending switch off | **LC-7 passed.** Package 2 | Cloud AI agent | With a fake transport: one refund, a repeat creates none, a timeout shows "unknown" | 4–6 | 0.5 |
| 4 | 6 | FA-42, FA-43, TB-8 | Package 1 | Cloud AI agent, on the second branch beside packages 2 and 3 | The template is returned in every failure case. One brief for each case version | 5–7 | 0.5 |
| 5 | 8 | FA-48, FA-45 and TB-11, then the **contract freeze** (11.4) | Packages 2, 3 and 4 | Cloud AI agent. The owner records the freeze | Contract tests pass. Every shape has an example that is not empty | 5–7 | 1–2 |
| B | – | **Laptop sitting B:** LC-8, then one refund through the desk | Package 3. The owner's approval | Owner, local AI agent | Exactly one refund exists | – | 1 |
| 6 | 8 | FA-46, FA-47, TB-1 to TB-4 | The freeze | Cloud AI agent, on the second branch beside the first screens | One command from a clean copy | 6–9 | 1 |
| 7 | 9 | FA-21: the screens below, one pull request each | The freeze. The design specification | Cloud AI agent builds. Local AI agent checks each in a browser | Each screen at all four sizes and by keyboard. Findings closed in a real browser | 35–50 | 10–14 |
| 8 | 6 | S10 and FA-44: locked cases written apart from the prompt, a checker, LC-11, the study | Package 4. Named people. Provider approval | Owner, local AI agent | Rules frozen first. One locked run. Published | 3–4 | 12–16 |
| 9 | 10 | FA-49 and LC-12 | Packages 6 and 7 | Cloud AI agent writes the journey test. Local AI agent runs it | The twelve points below | 4–6 | 2–3 |
| 10 | 10 | FA-22 and S13: README, video, form, public release | Package 9. The owner's separate approval | Owner | A new user can run it | 2–3 | 8–12 |
| 11 | 10 | FA-50 and TB-10. Optional | Package 9 | Cloud AI agent, then the owner | LC-13 | 8–12 | 2–3 |

**Task files:** 1, 2, 3, [4](phases/wp04-case-brief-service.md), [5](phases/wp05-contract-freeze.md), [6](phases/wp06-demo-store-setup.md), [7](phases/wp07-desk-frontend.md), 8, [9](phases/wp09-end-to-end.md), 10, 11, and the laptop sittings. Package 0 is this amendment.

```text
Branch 1   0 --> 1 --> 2 --> 3 --+--> 5 (freeze) --> 7 (screens) --> 9 --> 10
                 |               |        |
Branch 2         +--> 4 ---------+        +--> 6
Laptop                A (after 1)         B (after 3)        8 runs beside 7
```

**The design specification** for the desk replaces the frontend specification of 4 December 2026, which forbids order and payment screens. It is a document, not a screen, so the local AI agent may write it while packages 2 to 5 run.

**If LC-7 fails,** package 3 is not built. The desk keeps showing a confirmed refund as not sent, and says so (D-021 point 3).

#### The eight contract gaps (FA-48)

1. A list of orders, with each order's decisions.
2. The lock state in the case file, a route to give a lock back, and what a page refresh does with the lock and confirmation tokens.
3. The refund states, listed, and the refund shown in the case file.
4. A decision that is safe to send twice.
5. The brief route (FA-43).
6. The results route (FA-45).
7. The shapes of the payment facts (FA-40).
8. Examples that are not empty for findings, next steps, related orders, decisions, outcomes and each refund state.

The demo store registers orders on the server or as a signed-in reviewer. No machine key is added in version 1.

#### Screens (FA-21)

| # | Screen | Address | Uses | States to design |
|---|---|---|---|---|
| 1 | Sign in | `/sign-in` | Sign-in, me | Wrong details, paused for 15 minutes, session ended, desk not configured |
| 2 | Queue | `/queue` | Queue, value cut-offs | To review, not enough time, nothing to do, waiting for payment, locked by someone else, busy |
| 3 | Case | `/cases/:orderId` | Open, renew, case file, brief | Lock timer, lock lost, order changed during the review, facts missing, brief from the template or the model |
| 4 | Decision and refund | A rail and a dialog in screen 3 | Decisions; refund propose, confirm and read | Reason required, refused on old facts, amount typed again, expired, sent, processed, failed, unknown |
| 5 | Orders and history | `/orders`, `/orders/:orderId` | Orders list, order, payment, outcomes | Versions, payment events, decisions, outcomes. It takes the place of the old Test Mode page |
| 6 | Results | `/results` | Results summary, break-even | "Your results" and "Your assumptions", kept apart |
| 7 | Evidence | `/evidence` | Committed result files | The held-out table with both failures, the bridge result, the assistant result, the limits |
| 8 | Lab entry | `/lab` | Demo session | One click to a case. S1 findings |
| 9 | Lab practice | `/lab/practice` | Demo runs and cases | Decide before the outcome is shown. S6 findings |
| 10 | Lab debrief | `/lab/debrief` | Completion, missed cases | The four-budget comparison, on A0. S11 findings |
| 11 | Policy Lab | `/lab/policy` | Policy simulation | One chart and one calculator. S12 findings |

**On every screen:** a left rail, real addresses, one loaded typeface with aligned numbers, one accent colour, three state colours, and the data label. No chat box and no fraud score. No background polling that keeps a session alive.

#### End-to-end points (FA-49)

The run passes when all twelve hold, from a clean environment with no private data.

1. One command starts the desk, the webhook receiver and the database, and seeds the store.
2. A reviewer signs in. A request without a session answers 401.
3. A seeded order receives a payment and appears in the queue with its Razorpay payment facts. The source is labelled Test Mode or local fixture.
4. With too few minutes, the list of orders not checked today is shown.
5. A second reviewer is refused the open case.
6. An order that changes during a review causes the decision to be refused.
7. The brief appears with cited evidence. The template appears when the provider is off. A note that contains an instruction changes nothing.
8. A release removes the order from the queue (TB-7).
9. A cancel leads to a refund that is proposed, then confirmed by typing the amount. On the laptop with Test Mode keys it is sent once, and a repeat creates nothing. A forced timeout shows "unknown".
10. The results summary agrees with the decisions just made.
11. The Evidence screen shows the held-out result with both failures, and the bridge result.
12. A restart of each service during the journey loses nothing.

Every screen keeps its label: historical research, synthetic, Test Mode, or your assumptions.

#### The hosted desk demo (FA-50)

Built only if every point can be shown in LC-13. Otherwise the desk is shown on the owner's computer and on video, and only the lab is hosted.

- Each visitor gets their own merchant scope and reviewer from a "start demo" action, within the limits of TB-1 and TB-2. There is no shared login.
- The host holds no Razorpay key and no provider key. Payments come from the labelled local fixture. Briefs are the template, or saved synthetic ones.
- TB-9, TB-10 and TB-11 are closed, and `/docs` is off.
- Reset means rebuilding the database from the seed, because desk rows cannot be deleted.

Today the desk services take their merchant scope from server settings. A scope for each visitor is the main cost of this item.

#### Effort and critical path

| | Agent hours | Owner hours |
|---|---:|---:|
| Packages 0 to 10 | 77–111 | 41–57 |
| Package 11, optional | 8–12 | 2–3 |

Calendar, part-time: about four to six weeks. These are estimates.

**Critical path:** pull request 19 → package 1 → package 2 → package 3 → package 5 and the freeze → package 7 → package 9 → package 10. Package 7 is the longest. The calendar is set by the owner's browser checks, the two laptop sittings, and finding the four people for package 8.

**If time runs short,** the cut order of 11.6 still applies, with one change from D-027: the brief route and its template (FA-43) are kept, and only the model test (S10, FA-44) may be cut.

#### Not verified when this was written

- TB-7 was read in the code and not reproduced by a test.
- Pull request 19's tests were not run here. CI passed on its branch at `c9133ae`.
- TB-9 was checked with the pinned FastAPI on a small test application, not on this one.
- Every Test Mode behaviour in LC-7 to LC-10.

### 11.10 Correction of 27 December 2026 (D-028)

**Approved by the owner:** [D-028](DECISIONS.md#d-028-ml-first-reviewbound). **This section is the order of the work that remains.** It adds no feature and no package.

**Product:** ReviewBound is a fraud review product built on a trained ranking model. The model ranks historical card payments. A fixed capacity fills the review queue. A person decides before the outcome is shown. Every miss is reported. The merchant backend stays as built and is not extended.

**Unchanged rules:** A0 is the historical research baseline, and N3 stays inactive. Neither met the D-008 limits on the held-out days, and every screen that shows A0 says so. Neither model scores merchant, synthetic or Test Mode payments. The final test stays closed. No training. No provider call. Nothing is sent to Razorpay. Each switch (`BR1_ENABLED_FOR_MERCHANTS`, `REFUND_SENDING_APPROVED`, `FIRST_CALL_APPROVED`) stays off.

#### Three kinds of data, never mixed

| Kind | Where it runs | What ranks it | What may be said |
|---|---|---|---|
| **Historical** (IEEE-CIS) | The owner's computer only. The data is private | **A0, the trained LightGBM model,** through its frozen feature contract | Measured results on that data, with development and held-out figures kept apart. A0 is a research baseline. It is not approved for live payments |
| **Synthetic** | Anywhere, the public site included | The published points formula of D-010. **It is not a trained model** | How the review workflow works. Never accuracy |
| **Razorpay Test Mode** | The owner's computer, in the optional preview only | Nothing learned. The model refuses it (FA-08). The frozen rules may queue it | That payment events are handled safely. Never accuracy |

Every screen names its kind. The public site never implies that a visitor is seeing the trained model at work.

#### The eight steps

| Step | Work | Reuses, without rebuilding | Rows | Task file | Who | Finished when |
|---|---|---|---|---|---|---|
| **1** | One-click synthetic entry and reproducible setup | Demo data and sessions (T2a, T2b), [DEMO_API.md](DEMO_API.md), `scripts/local_app.py`, `docker-compose.yml` | S1, T2c, FA-04, FA-47, TB-1 to TB-4 | [S1](phases/s1-demo-entry.md), then [setup](phases/wp06-demo-store-setup.md) | Cloud AI agent. Browser look: the owner | One click reaches a labelled synthetic case. One command starts it from a clean copy |
| **2** | Verify and complete model inference, chronological replay and capacity allocation | The loader, the feature engine, the replay, `core/review_policy.py` and their tests | F2, F5, F8, FA-03, FA-08, LC-4, LC-5 | [Package 5](phases/wp05-contract-freeze.md) | Cloud AI agent. Laptop run: the owner | LC-4 and LC-5 pass again. Every lab answer has a typed schema and a saved example |
| **3** | Model explanations, investigation workspace, evidence brief, blind decision, outcome reveal | `core/explanations.py`, the case and decision routes | T3a, T3b, FA-14, FA-28, F9 | [Package 4, part A](phases/wp04-case-brief-service.md) | Cloud AI agent | Every sentence of a case traces to a saved value. No outcome before a decision |
| **4** | Debrief, missed-fraud analysis, Policy Lab, review economics, research evidence | The run summary, missed cases, the Policy Lab release, `core/review_economics.py`, the committed result files | T4, T5, FA-01, FA-19, FA-27, FA-29 | [Package 4, part B](phases/wp04-case-brief-service.md) | Cloud AI agent. The owner records the lab contract freeze | Every figure agrees with a committed file or a saved row. Then the freeze |
| **5** | Professional frontend | The existing screens and their tests | FA-21, the screens of S1, S6, S11 and S12, B1 to B12, P1 to P10 | [Package 7](phases/wp07-desk-frontend.md) | Cloud AI agent builds. The owner or the local AI agent checks in a browser | Every lab screen works at all four sizes and by keyboard. The 22 findings are closed in a real browser |
| **6** | Verify both journeys | CI, `scripts/browser_acceptance.py` | FA-49, LC-12, and TB-3, TB-9 and TB-11 as a hosting check | [Package 9](phases/wp09-end-to-end.md) | Cloud AI agent. Laptop run: the owner | Both journeys below pass |
| **7** | **Optional.** The existing Razorpay Test Mode preview. Built last, cut first | The Test Mode receiver and view, the merged desk backend, reviewer sign-in | F11, FA-08, TB-7, TB-9 | Package 1 | Cloud AI agent. The owner decides first whether it is built | One screen, on the owner's computer only. Or cut, with the reason recorded |
| **8** | Release, documents, video, portfolio | The README, the published results | FA-22, S13, T7 | Package 10 | The owner | A new user can run it. The owner's separate approval |

**How steps 1 to 5 fit the rule "contracts before screens":** steps 1 to 4 finish what each screen needs from the API, proven by tests and saved examples. Step 1 also adds the entry screen in today's look, because nothing can be tried without it; it starts when part A of S1 is merged and the owner has recorded the demo API freeze. The rest of the lab contract is frozen at the end of step 4. Step 5 then builds the screens. After a freeze, a contract change needs its own small pull request that names the affected screens (11.4).

**Status, 27 December 2026:** step 1 part A is merged (pull request 22, `97fbc3c`). Parts B and C and the one-command setup are merged (pull request 23, `75405a7`), and the command and the demo journey passed on the project owner's Windows computer. The owner's own visual review still closes its findings. **Step 2 is merged** (pull request 24): A0 reproduced its 115,790 saved development scores and its 1% review list through the product's own replay, and all 26 lab answers have a typed schema and a saved example ([PROGRESS](PROGRESS.md)). **Step 3 is merged** (pull request 25, `79a8572`), backend first, and its checks passed on the real A0 replays on 28 December 2026. Its screens are step 5. **Step 4 is merged** (pull request 27, `ac8c5e7`). Step 6's checks that need no screen are merged (pull request 28, `938cac5`). The backend hardening (pull request 29, `06b7336`) and the demo score label (pull request 30, `7279695`) are merged. An independent backend acceptance review on 28 December 2026 found no high defect; the owner's local A0 check then found six defects, fixed in pull request 32 (`31ff777`), and the page limits were enforced in pull request 33 (`a29c3de`), the last change to the lab contract. On 28 December 2026 the owner accepted the backend and AIML and confirmed the lab contract freeze at `a29c3de`, with the private suite accepted by an owner-approved exception ([PROGRESS](PROGRESS.md)). Next: the design addendum, accepted by the owner; then step 5.

**Status, 29 December 2026:** steps 1 to 4 are merged and the lab contract is frozen at `a29c3de`. The [design addendum](FRONTEND_DESIGN_ADDENDUM.md) is accepted ([D-029](DECISIONS.md#d-029-concept-d-and-the-frontend-acceptance-contract)), so step 5 is open, in parts 5.0 to 5.5. Part 5.0 is merged in pull request 37 (`e625db0`). Part 5.1, the Concept D entry page, is accepted by the owner and merged (pull request 38, `a9889de`). Part 5.2, the investigation workspace, is accepted by the owner (29 December 2026, subject to its recorded verification limits) and merged (pull request 39, `2fcbf63`). Part 5.3, the debrief, part 5.4, the Policy Lab, and part 5.5, Research, were built the same day. Step 6, both journeys, passed on 29 December 2026 ([record](results/journeys/2026-12-29-journeys.md)). Next: the owner decides on step 7 (optional) and step 8. On 29 December 2026 the owner asked for parts 5.3, 5.4, 5.5 and step 6 in one cycle, without a stop for approval between them. Steps 7 and 8 are not included.

**Status, 30 December 2026, evening: released (D-032).** Version 1.0.0 is public at commit `442a37a`. **The development scope is frozen.** Hosting and the Test Mode preview stay deferred.

**Status, 30 December 2026:** pull requests 40 to 43 are merged (private `main` at `a3b66e5`). The owner accepted the complete frontend and step 6, froze the scope and deferred step 7 ([D-030](DECISIONS.md#d-030-frontend-accepted-scope-frozen-step-7-deferred)). Step 8 is open: the release documents and the plan for the public copy are prepared, and the release waits for the owner's separate approval.

**One branch at a time,** unless two steps share no file. Each step needs the owner's go-ahead and ends with a pull request that the owner merges.

#### Screens under D-028

The numbers are those of the table in 11.9.

| Screens | Under D-028 |
|---|---|
| 8 Lab entry, 9 Lab practice with the case and the decision, 10 Lab debrief, 11 Policy Lab with the cost calculator, 7 Evidence | **Built in step 5,** in one shell |
| 1 Sign in, 2 Queue, 3 Case, 4 Decision | Deferred. One combined preview screen may use them in step 7 |
| The refund dialog of screen 4, 5 Orders and history, 6 Results | Deferred |

The same review screens serve two sources: the historical replay with A0 on the owner's computer, and the synthetic demo. Each view names its source. No chat box. No probability shown as a chance of fraud.

#### The two journeys (FA-49)

**A. The local historical model journey (LC-12).** On the owner's computer, with the private data.

1. The setup runs from a clean copy, with the private files in place.
2. A historical replay is prepared with A0. The loader checks the model and its feature contract. Data of another kind is refused with a plain reason.
3. Events advance in time order. No value shown for a payment uses a later payment.
4. When a day closes, the queue holds exactly `floor(0.01 × that day's payments)`.
5. A case shows the model's reasons with their values, the missing fields, and why it made the queue.
6. A decision with a reason is saved. Only then can the outcome be shown.
7. Completing the run shows the debrief: frauds found, unnecessary reviews and missed cases.
8. The Policy Lab shows the model against the amount rule at the four budgets, from the committed release. The cost calculator shows a range and claims no savings.
9. The Evidence screen shows the held-out result with both failures, the development results apart from it, and the bridge result.
10. A restart of the API during the run loses nothing.

**B. The public synthetic journey.** In CI and on any computer, with no private data and no keys.

1. One command from a clean copy starts the database, the API and the website.
2. One click starts the demo and reaches a case. There is no ID to paste.
3. Every view says it is synthetic. None says IEEE-CIS, LightGBM or fraud. The scorer is named as a points formula.
4. Decide, reveal, complete, debrief and start again all work. A refresh at any step returns to the same place.
5. The Evidence and Policy Lab pages show the committed historical results, labelled historical.
6. The demo application serves no merchant, Test Mode, historical-run or documentation route.

#### Frozen by D-028

Nothing here is deleted. The code stays, with its tests in CI. The rows keep their IDs and reasons in [REQUIREMENTS.md, section 10](REQUIREMENTS.md#10-deferred-work-and-what-would-reopen-it).

| Frozen | Rows | Task file, kept as the record |
|---|---|---|
| Merchant-specific expansion | FA-40, FA-41, FA-42, FA-45, FA-46, FA-48, contract version 1.1, LC-8 to LC-10 | Package 2, laptop sittings |
| Refund execution | FA-16 sending, LC-7 | Package 3 |
| The merchant-specific assistant test | S10, FA-43 for merchant cases, FA-44, TB-8, LC-11 | Package 8 |
| Hosted merchant operations | FA-50, TB-10, LC-13 | Package 11 |

#### Order of scope reduction

Cut step 7 first. Then the cost calculator screen. **Never cut** steps 1, 2, 6 and 8, the blind decision and reveal, the missed-case debrief, or the held-out table with both failures.

#### Effort, as an estimate

| | Agent hours | Owner hours |
|---|---:|---:|
| Step 1 | 4–7 | 1 |
| Step 2 | 3–5 | 1–2 |
| Steps 3 and 4 | 9–14 | 1–2 |
| Step 5 | 20–28 | 6–9 |
| Step 6 | 3–5 | 2–3 |
| Step 8 | 2–3 | 8–12 |
| **Steps 1 to 6 and 8** | **41–62** | **19–29** |
| Step 7, optional | 8–12 | 1–2 |

These are estimates, not measurements. D-027's remaining packages were estimated at 75 to 108 agent hours and 40 to 55 owner hours.

#### Not verified when this was written

- The lab was read in the code, the register and the T1 audit. It was not run during the corrective review.
- Whether every lab answer already has a typed schema and a saved example. Step 2 finds out.
- The official page shows no deadline and no judging criteria (read 27 December 2026).
- Whether real dataset rows may appear in a public video. The owner decides before step 8. Until then, recordings of the historical replay stay private.
