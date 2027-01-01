# ReviewBound Final Project Roadmap

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](README.md).

**Razorpay AI Buildathon Track 02 — AI Risk Manager**  
**Plan version:** 1.0, 26 November 2026  
**Status:** planning baseline from the start of the project. Version 1.0.0 is released and the development scope is frozen (D-032). For task order and dated status, see [V1_RELEASE_PLAN.md](V1_RELEASE_PLAN.md) and [PROGRESS.md](PROGRESS.md).

**Contents**

- [Changes of direction](#direction-since-25-december-2026) and [status at the end of model research](#status-recorded-at-the-end-of-model-research)
- [Purpose](#1-decision-and-purpose), [finished product](#2-finished-product) and [feature inventory](#3-feature-inventory-and-acceptance)
- [AI and model methodology](#4-ai-and-model-methodology) and [data, splits and evaluation](#5-data-splits-and-evaluation)
- [Workflow and screens](#6-product-workflow-and-screens), [architecture](#7-architecture-and-data-contracts) and [technical stack](#8-technical-stack)
- [Build phases](#9-build-phases-and-proof-gates), [development workflow](#10-small-task-workflow-and-repository-memory) and [definition of done and limitations](#11-definition-of-done-and-stated-limitations)

## Direction since 25 December 2026

**Approved by the owner, 25 December 2026:** [D-015 to D-023](DECISIONS.md#s0-decisions-d-015-to-d-023).

Sections 1 to 11 below are the original plan and stay as written. This is what changed.

| Topic | Original | Now |
|---|---|---|
| **Product** | Replay desk on historical data | A desk for paid orders before dispatch. The replay becomes a historical lab beside it |
| **AI** | A0 ranks the queue | A0 and N3 rank history only. Published rules serve merchant orders. One AI assistant, if it passes a test |
| **Queue** | 1% of a closed day | Benchmark: unchanged. Merchant desk: live, within the review minutes available |
| **Razorpay Test Mode** | A separate view | Linked to orders. Never evidence of accuracy |
| **Refunds** | Never | Never with live money and never automatic. One Test Mode refund after a person confirms |
| **F12, F13, F14** | Optional | F12 a plain list, F13 deferred, F14 the tested assistant |

**Order of work, ten stages:** 1 A0 and N3 runtime → 2 final test → 3 merchant backend → 4 behaviour rules and bridge test → 5 live queue, decisions and outcomes → 6 AI assistant test → 7 Test Mode refund, N3 lab and cost calculation → 8 security and integration checks → 9 frontend → 10 end-to-end tests, deployment and submission. Stages 1 and 2 may run beside stages 3 to 5. Approved as [D-024](DECISIONS.md#d-024-p-037-the-ten-stage-order).

**Amended 27 December 2026 ([D-027](DECISIONS.md#d-027-p-038-finish-the-roadmap-with-targeted-improvements)):** the ten stages stay. The lab runs on A0, and the N3 replay waits while N3 is inactive. The desk gains Razorpay payment evidence, a case brief that always has a template, the finished Test Mode refund, the merchant's own results, a demo store and one end-to-end check. Packages and order: [release plan, section 11.9](V1_RELEASE_PLAN.md#119-amendment-of-27-december-2026-d-027).

**Corrected 27 December 2026 ([D-028](DECISIONS.md#d-028-ml-first-reviewbound)):** the trained fraud-ranking engine is the centre of the product again, as in sections 1 to 11 below. In the table above, the "Now" column for Product, Razorpay Test Mode and Refunds describes the merchant backend that was built. It is kept and frozen, and it is not the centre of the product. The work that remains is eight steps: one-click synthetic entry and setup → verify model inference, replay and capacity → explanations, investigation, blind decision and reveal → debrief, Policy Lab, economics and evidence → professional frontend → verify both journeys → an optional Test Mode preview → release. **27 December 2026:** step 1 is merged and waits only for the owner's visual review; steps 2 and 3 are merged and checked on the project owner's computer. Details: [release plan, section 11.10](V1_RELEASE_PLAN.md#1110-correction-of-27-december-2026-d-028).

**Design accepted 29 December 2026 ([D-029](DECISIONS.md#d-029-concept-d-and-the-frontend-acceptance-contract)):** step 5, the frontend, is open in parts 5.0 to 5.5. Part 5.0, the shell and the design system, is merged. Part 5.1, the Concept D entry page, is accepted by the owner and merged (pull request 38, `a9889de`). Part 5.2, the investigation workspace, is accepted by the owner (29 December 2026, subject to its recorded verification limits) and merged (pull request 39, `2fcbf63`). Part 5.3, the debrief, part 5.4, the Policy Lab, and part 5.5, Research, were built the same day. Step 6, both journeys, passed on 29 December 2026 ([record](results/journeys/2026-12-29-journeys.md)). After its release the product is frozen.

**Status, 30 December 2026, evening: released (D-032).** Version 1.0.0 is public at commit `442a37a`. **The development scope is frozen.** Hosting and the Test Mode preview stay deferred.

**Status, 30 December 2026:** pull requests 40 to 43 are merged (private `main` at `a3b66e5`). The owner accepted the complete frontend and step 6, froze the scope and deferred step 7 ([D-030](DECISIONS.md#d-030-frontend-accepted-scope-frozen-step-7-deferred)). Step 8 is open: the release documents and the plan for the public copy are prepared, and the release waits for the owner's separate approval.

**Details:** [release plan, section 11](V1_RELEASE_PLAN.md#11-roadmap-s0-to-s13). **Every requirement:** [REQUIREMENTS.md](REQUIREMENTS.md). **Decisions:** [DECISIONS.md](DECISIONS.md).

## Status recorded at the end of model research

Since 23 December 2026, model work (M1 to M4, B1) comes before the remaining screens. M1 and [M2](research/m2-feature-engineering/M2_REPORT.md) are accepted, and [M3a](research/m3a-encoding-and-iterations/M3A_REPORT.md), [M3b](research/m3b-diagnostics-and-behaviour/M3B_REPORT.md), [M3b-2](research/m3b2-family-attribution/M3B2_REPORT.md) and [M3c-1](research/m3c1-seed-stability/M3C1_REPORT.md) are complete. The [M3c-2A](research/m3c2-catboost/SAFETY_REPORT.md) CatBoost safety check is complete. [M3c-2B](research/m3c2-catboost/PROPOSED_PROTOCOL.md), training on project data, is deferred. [M4A](research/m4-model-selection/M4A_REPORT.md) closed model research. [M4B](research/m4-model-selection/M4B_REPORT.md) is complete: N3 passed and is approved for integration preparation only (D-012); A0 stays installed. See the [evidence index](research/evidence/README.md) and handover guide. B1 is approved under [feature contract 2](FEATURE_CONTRACT_V2.md) (D-014). [B1.1](research/b1-1-production-features/B1_1_REPORT.md), the 38 N3 inputs in the product, is accepted and merged. [B1.2](research/b1-2-model-packaging/B1_2_REPORT.md), the N3 model and codes as a checked package, is accepted and merged, and its local check of the real files is not done. B1.3 to B1.7 have not started. The CI and environment check is done as [D1A to D1C](research/d1-linux-ci/D1_REPORT.md). The full Windows run with private artifacts is still an outstanding local check.

## 1. Decision and purpose

The project name is **ReviewBound**. Its purpose is to help a merchant review a limited number of potentially fraudulent transactions each day using a measured ML ranking, case evidence, a human decision, and an audit trail. “Review” is the investigator's action; “Bound” is the explicit daily capacity and the limits on what the software may do.

The supplied *ChargeShield Final Blueprint (Track 02, AI Risk Manager)* remains the owner-controlled technical source. “ChargeShield” was explicitly a working name. This roadmap applies the name ReviewBound and the owner's later clarifications without rewriting that source: individual transaction scores use only information available at that transaction's time; the daily queue is ranked after the replay day closes; the replay, case workflow, human decision, audit, and policy lab are essential; and the Razorpay Test Mode integration is separate evidence, never a fraud-accuracy test. Any substantive change to the source blueprint must be proposed and accepted by the owner.

This is a **defense-only detector and reviewer tool for one loss class**, transactions carrying the IEEE-CIS dataset fraud label. The claim is limited to prediction of that label, not proof of every real chargeback. The official Track 02 bar is a working detector, verifier, or auto-responder for one loss class, held-out precision and recall, honest false-positive cost, and defense-only behavior. Source: https://razorpay.com/buildathon/ (checked 26 November 2026).

## 2. Finished product

An investigator plays a historical period in order. For each transaction, the feature engine constructs information available at that transaction's time and the frozen model produces a score. When a replay day closes, the policy ranks that day's rows, resolves ties deterministically, and fills no more than the configured share of daily review slots. The investigator opens a selected case, reads the actual evidence and missing fields, and records **dismiss**, **investigate**, or **escalate** with a written reason. Only after this decision can the case reveal its historical label. The completed-period evaluation also shows missed fraud-labeled rows that never entered the queue. Human decisions do not alter historical labels.

The panel demonstration includes a found labeled case, an unnecessary review, and a missed labeled case. Rules and ML compete for exactly the same slots. Each recommendation retains its input provenance, feature schema, model version, policy version, ranking, reason, and time. The interface distinguishes **measured benchmark results**, **assumption-based cost scenarios**, and **Razorpay Test Mode events** everywhere.

The software recommends review. It never blocks a real payment, forces OTP, refunds, changes payment truth, declares a person a fraudster, or gives offense-capable guidance.

## 3. Feature inventory and acceptance

| ID | Feature | Acceptance evidence |
| --- | --- | --- |
| F1 | Dataset intake | Manifest records source hashes, row counts, join results, missingness, label counts, and relative time bounds. |
| F2 | Point-in-time feature engine | Future rows and labels cannot change an earlier feature or score; incremental replay features equal batch features. |
| F3 | Rules baseline | Simple documented rules are evaluated at the same review capacity as ML. |
| F4 | Model ladder | Logistic regression is trained reproducibly; LightGBM remains only if validation justifies it; calibration is assessed. |
| F5 | Frozen review policy | Each day respects a capacity share, ties are deterministic, and every selected case has a stored reason and policy version. |
| F6 | Evaluation harness | Temporal split, rolling checks, bootstrap intervals, and metric calculations verified on a hand-worked example. |
| F7 | Evaluation report | A fresh permitted-data run reproduces published tables, plots, slices, and failure analysis. |
| F8 | Replay and case detail | Labels are hidden before a decision; case reasons include actual values and missing data; missed cases appear after the period. |
| F9 | Human decisions and audit | Action and reason are persisted; recommendation provenance and decision history remain traceable. |
| F10 | Policy lab | Capacity changes update measured counts and separate assumption-based cost estimates. |
| F11 | Razorpay Test Mode adapter | Raw-body signature check, event deduplication, delayed/out-of-order state handling, and a separate integration view. |

F1–F11 are the target complete product. Optional features are **F12**, a seeded synthetic group-investigation view with explicit identities; **F13**, feature drift by replay period; and **F14**, a grounded LLM case summary. They are considered only after the required product and evidence pass their gates. Synthetic outcomes never enter the IEEE-CIS report.

## 4. AI and model methodology

The ML ranking is the essential AI component. The ladder is: (0) hand-written rules, (1) logistic regression, (2) LightGBM if it improves the chosen equal-capacity metric and error analysis on validation, and (3) calibration only if useful. Preprocessing, feature definitions, encoders, missing-value treatment, model, and calibrator are versioned together. No expected precision, recall, or savings number is promised before testing.

At time *t*, features use only rows strictly earlier than *t*, with an explicit tie policy and **no fraud labels**. Relative event times are not converted to invented calendar dates. Masked card/address fields and email domains are attributes or proxy grouping keys, not verified identities. Historical proxy features are evaluated both included and excluded because they may echo how the dataset label was linked to accounts.

Logistic regression explanations use feature contributions; a retained LightGBM uses SHAP. The case shows the top three to five signals with their actual values, missing fields, and the queue-selection reason. A reliability plot and Brier score test calibration. If calibration does not hold, the UI says **risk score**, not “fraud probability.”

An optional LLM can summarize a structured evidence object and propose an analyst checklist. Its fixed JSON schema is validated; every numerical or identifier claim must be grounded in the input; failure uses a deterministic template. It cannot decide, alter recommendations, execute tools, or call Razorpay. The core application works with it disabled.

## 5. Data, splits, and evaluation

The evidence source is the permitted IEEE-CIS Fraud Detection labeled training transaction CSV and the matching identity CSV where present. Acquisition requires the owner to accept the competition rules. Raw files, credentials, and model artifacts are excluded from Git. The identity join is left-sided on `TransactionID`; a missing identity row stays missing. Amounts appear as **dataset USD**. The competition's unlabeled test file is not our evaluation holdout.

Sort labeled rows by `TransactionDT` and deterministic tie-breaker. Make contiguous train, validation, and later final-test periods at approximately 60/20/20; record actual boundaries after inspection. Fit preprocessing only on train. Select features, model, calibration, capacity and cost assumptions using train/validation. Freeze the pipeline and policy before evaluating the final period once. Use earlier rolling windows for development stability, without tuning to the final test.

Define daily review capacity as a share of that day's volume, exploring 0.5%, 1%, 2%, and 5% on validation and fixing one operating point there. Document the rounding and tie rules. A tiny fixed count may be used only for a demonstrative replay. The daily selection can occur after day close; each row's score still uses only its own point-in-time inputs.

Report test period size, label prevalence, split boundaries, precision/recall and confusion matrix at the frozen policy, PR AUC, false positives per 1,000, found and missed labeled cases, 95% bootstrap intervals, rolling-window stability, proxy-key ablation, identity-present/missing slices, calibration and Brier score or its failure, and examples of costly mistakes. Compare rules and ML at the **same capacity**. A model that does not beat rules is reported as such.

The policy lab measures reviewed count, fraud-labeled cases found, false positives, missed labels, and associated dataset amounts. Analyst cost, legitimate-order friction, and the fraction of loss preventable through review are **user-stated assumptions**. The scenario formula is assumed prevented loss on found labeled cases minus assumed review cost minus assumed false-positive friction. It is an estimate, not observed money saved.

## 6. Product workflow and screens

| Screen | Content and action |
| --- | --- |
| Replay desk | Relative day, transaction stream, day's capacity, ranked queue, selected case, score and evidence. “Reveal outcome” is gated on a saved decision. Permanent “IEEE-CIS historical replay” label. |
| Case file | Transaction values, missing fields, top model signals with values, evidence timeline, recommendation, model/policy versions, reviewer notes and decision history. |
| Policy lab | Rules and model at equal capacity, reviews, found/missed labels, unnecessary reviews, and explicitly separated measured counts and assumed costs. |
| Evaluation | Period and sample size on every chart, split details, comparison table, precision-recall curve, calibration, missing-data analysis, ablations, and selected failures. |
| Test Mode | Razorpay test orders/payments, signature verification result, deduplication and event/state timeline, clearly separate from benchmark scores. |

The visual style is a focused investigator workspace with readable case files and visible provenance. Every number has a stored record or run artifact. There are no decorative metrics and no live payment-action button.

## 7. Architecture and data contracts

The system has four boundaries. **Offline pipeline:** intake, point-in-time features, rules/models, immutable run artifacts and evaluation. **Decision engine:** scored replay and frozen daily capacity policy. **Product service:** FastAPI, PostgreSQL, replay/case/decision/policy endpoints and React console. **Test Mode adapter:** verified Razorpay webhook ingestion and a separate UI view. The benchmark pipeline cannot consume Test Mode events.

Core records are `transactions`, `scores`, `policy_versions`, `case_recommendations`, `analyst_decisions`, `evaluation_runs`, `audit_events`, and `webhook_events`. Model output, analyst judgment, and historical dataset label are separate. Recommendation provenance includes source/run IDs, input/feature version, model version, policy version, score, queue position, reason, and timestamps. Decisions append a human action and written reason; they do not rewrite recommendation or label truth.

Main API paths: `POST /replays`, `GET /replays/{id}/events`, `GET /cases`, `GET /cases/{id}`, `POST /cases/{id}/decisions`, `POST /cases/{id}/reveal`, `POST /policies/simulate`, `GET /evaluations/{run_id}`, and `POST /webhooks/razorpay`. Training and final testing are offline commands, not API endpoints. Authorization is outside the benchmark scope; the replay remains a local/demo workflow, not a production multi-tenant service.

Razorpay Test Mode verifies a webhook signature against the **raw request body**, deduplicates by event ID, handles delivery order, and checks current payment/order state when needed. A delayed `authorized` event must not overwrite an already verified `captured` state. The adapter demonstrates integration correctness, not fraud detection or guaranteed intervention before capture. Account-specific feasibility and current official documentation are checked in Phase 0.

## 8. Technical stack

| Area | Selected tools | Responsibility |
| --- | --- | --- |
| Data and ML | Python 3.12, Polars, DuckDB, Parquet, scikit-learn; conditional LightGBM and SHAP | Intake, feature engine, training, evaluation, explanations |
| Service | FastAPI and Pydantic v2 | Replay, cases, decisions, scenarios, evaluation reads, Test Mode adapter |
| Persistence | PostgreSQL plus versioned JSON/Parquet manifests | Operational records and reproducible experiments |
| Console | React, TypeScript, Vite, Tailwind, shadcn/ui, Recharts | Investigation and evidence views |
| Local run and quality | Docker Compose, pytest, frontend tests, Ruff, mypy, GitHub Actions | Reproducibility and behavioral checks |

MLflow, Redis, Kafka, graph neural networks, and shadow-mode challengers are deferred. A simple reproducible manifest remains authoritative even if an experiment tracker is later added.

## 9. Build phases and proof gates

The source blueprint estimates **160–220 focused hours**, about **8–10 weeks at 20 hours a week**. This is a planning range, not a deadline guarantee.

| Phase | Deliverable | Gate |
| --- | --- | --- |
| 0. Name and feasibility | ReviewBound decision and this roadmap; task specs; permitted dataset access and inventory; feature/split/metric contracts; current Test Mode feasibility; correctly named remote repository after plan review | Real permitted labeled data or explicit blocker; written contracts; exact blueprint preserved |
| 1. Evidence foundation | F1–F3 and first F6 slice: intake, one time-ordered feature engine, rules/logistic validation and reproducible manifests | Future-leak, label-leak, split, replay-equals-batch, and hand-calculated metrics tests pass |
| 2. Decision engine | F4–F5: conditional stronger model, calibration assessment, equal-capacity comparisons, frozen daily allocation | Capacity and deterministic-tie tests pass; model benefit or lack thereof reported |
| 3. Investigator product | F8–F9: replay, cases, decision, reveal, missed-case view, persistence and audit | Full replay works; reveal-before-decision and audit-provenance tests pass |
| 4. Differentiation and integration | F10–F11: policy lab, scenario accounting and separate Razorpay Test Mode adapter | Measured/assumed boundary and invalid/duplicate/out-of-order webhook tests pass |
| 5. Final proof | F7: frozen final test, report, clean setup, architecture, README and five-minute walkthrough | A fresh permitted-data run reproduces published numbers and a reviewer can complete the workflow |

If dataset access fails in Phase 0, stop model development and record an evidence-source proposal. If schedule slips, defer F14, F13, then F12. Do not weaken F1–F7 or misrepresent the product and integration status. The original blueprint listed F11 as cuttable; this roadmap records the owner's stronger product/integration goal and treats F11 as target scope, with any genuine feasibility failure disclosed.

## 10. Small-task workflow and repository memory

Keep the original blueprint byte-for-byte in `docs/blueprint.md` with a checksum. The owner controls it and `docs/DECISIONS.md`. Record agreed clarifications and the ReviewBound name in decisions; unaccepted ideas go to `docs/PROPOSALS.md`. `docs/PROGRESS.md` records done, next, blockers, test output, and commit. A short root `AGENTS.md` directs each session to those files and the current phase spec.

Write one phase spec with 1–2 hour task IDs, allowed files, acceptance checks, and out-of-scope items. Each implementation task uses a small branch and a focused diff. Write meaningful failing behavioral tests before implementation when practical. Run the required checks and inspect changed files, deleted/weakened tests, and new dependencies. If the same test fails after two reasoned fixes, document the attempts and investigate rather than loop. Review and merge only when the task gate and owner review requirements are satisfied; tag completed phase gates.

The most valuable CI checks are future-leak, label-leak, split isolation, incremental-equals-batch features, daily capacity, hand-worked metrics, hidden-label reveal, audit provenance, webhook signature, duplicate delivery, and out-of-order state handling. Do not add tests that only repeat the code's implementation.

The eventual repository is **ReviewBound** under the owner's GitHub account. Set it up after the name/roadmap are reviewed. It contains scripts and documentation, never raw competition data or secrets. A public submission can be prepared later; repository visibility and publishing are separate from model evidence.

## 11. Definition of done and stated limitations

A new developer can clone the repo, obtain the permitted data under its rules, run the documented pipeline, reproduce each reported table, start the local application, play a replay day, inspect a case, record a decision, reveal its outcome, review missed cases, change policy assumptions, and see verified Test Mode events in their separate view. The README and demo distinguish benchmark measurement, cost assumptions, synthetic demonstrations, and payment integration.

The README states that IEEE-CIS is not Indian production data, amounts are dataset USD, many columns are masked, the label is chargeback-derived and may include linked accounts, simulated review decisions do not change historical outcomes, costs are assumptions, and Test Mode has no fraud ground truth. The project claims performance only for its frozen, labeled, later-period benchmark and within these limits.
