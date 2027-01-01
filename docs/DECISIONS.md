# Project decision record

> **Governing record.** It holds the decisions as the project owner accepted them at the dates given. Quoted decisions are kept word for word. For the released system see the [documentation index](README.md).

Only the project owner accepts a blueprint or scope change here. An agent may propose changes in `PROPOSALS.md` but must not edit this file after initial setup.

**Contents**

- Decision table, D-001 to D-024, directly below
- [D-009: development-validation analysis publication](#d-009--fixed-development-validation-analysis-publication)
- [D-015 to D-023: direction, scoring scope, final test and workflow](#s0-decisions-d-015-to-d-023)
- [D-024: order of work](#d-024-p-037-the-ten-stage-order)
- [D-025: behaviour rules](#d-025-stage-4-behaviour-rules) and [D-026: live queue](#d-026-stage-5-live-queue)
- [D-027: targeted improvements](#d-027-p-038-finish-the-roadmap-with-targeted-improvements)
- [D-028: the trained ranking model is the centre of the product](#d-028-ml-first-reviewbound)
- [D-029: frontend design and acceptance](#d-029-concept-d-and-the-frontend-acceptance-contract) and [D-030: frontend accepted, scope frozen](#d-030-frontend-accepted-scope-frozen-step-7-deferred)
- [D-031: licence and public snapshot](#d-031-mit-licence-and-an-audited-public-snapshot) and [D-032: public release](#d-032-public-release-approved-development-scope-frozen)
- [D-033: revised public documentation](#d-033-revised-public-documentation-approved)

| ID | Decision | Basis |
| --- | --- | --- |
| D-001 | Use the uploaded **ChargeShield Final Blueprint (Track 02, AI Risk Manager)** as the frozen specification. The public name is still a working name. | Owner explicitly locked the final blueprint. |
| D-002 | Rank a day's transactions after that day's batch closes; do not use transactions from later in the day to explain an earlier decision. | Clarification accepted in the lock discussion. |
| D-003 | Replay, case detail, human decision, audit log, and policy lab are required product work, even if the blueprint calls some of them “should have.” | Clarification accepted in the lock discussion. |
| D-004 | Razorpay Test Mode is a separate integration proof and is never used as a source of fraud-detection accuracy. | Clarification accepted in the lock discussion. |
| D-005 | Use **ReviewBound** as the public product and repository name. Preserve the original blueprint text and checksum as historical source; use this decision and `docs/ROADMAP.md` for the approved name. | Owner accepted the ReviewBound roadmap and authorized the project start. |
| D-006 | Target F1–F11 as the complete product. F12–F14 remain optional after the core and integration gates. Disclose a genuine F11 feasibility blocker rather than inventing integration proof. | Owner emphasized a complete reviewer product and Razorpay Test Mode proof; captured in the accepted roadmap. |
| D-007 | Preserve the frozen 60/20/20 split and evaluate daily-capacity policies only on complete relative days within each evaluation period: validation days 102–140 (115,790 eligible; 2,318 excluded) and final-test days 142–181 (112,780 eligible; 5,328 excluded). Filter eligible IDs before label access. Excluded rows may supply earlier unlabeled history only and cannot enter selection, calibration, model selection, metrics or bootstrap blocks. | Owner explicitly approved P-006 before P1-T5 after review of the aggregate boundary-day evidence. |
| D-008 | For the retrospective demonstration, use `floor(0.01 * daily transaction count)` as the default review capacity, with no hard daily review cap. Require the development-validation precision interval lower bound to be at least 40% and the false-positives-per-1,000 interval upper bound to be at most 6. Retain 0.5%, 2% and 5% in the policy lab. Freeze these criteria for the eventual final-test report, which must publish pass or failure without changing the thresholds after label access. | Owner explicitly approved these scenario assumptions after inspecting development-validation results. They are not evidence of a real merchant analyst budget. Under the existing P2-T4 complexity gate, the saved evidence retains the frozen 626-iteration LightGBM risk score at 1% with stated limitations. |
| D-009 | Authorize one fixed, immutable development-validation analysis publication under the complete contract below. | Owner explicitly accepted P4-T5 Choice A and the complete candidate decision text on 2 December 2026. |
| D-010 | Add an isolated synthetic replay type through migration 0005, with a transparent points-based scorer, a separate disposable demo database, one-click entry, independent sessions, a decision breakdown and a missed-case budget comparison. The demo must be labelled synthetic throughout. Its scorer must never be presented as LightGBM, nor its outcomes as model evidence. Historical replay behaviour, contracts, database protections and outcome restrictions stay unchanged. | Owner explicitly approved P-008 on 23 December 2026. |
| D-011 | Accept this wording for P-010: "The historical preprocessor serialization was reproduced byte-for-byte as verified against its recorded full SHA-256 fingerprint. The identified difference is the later-added `input_fields` metadata attribute. Transformation and prediction equivalence are supported within the tested inputs, code and dependency conditions. The original physical artifact was not recovered, and compatibility across untested runtime versions is not established." D-009 and its recorded hashes stay as they are. | Owner explicitly accepted P-023 on 25 December 2026. Evidence: [M4A, section 4](research/m4-model-selection/M4A_REPORT.md#4-p-010-solved). |
| D-012 | "I approve N3 under P-025 for production integration preparation and nomination for the subsequent final evaluation. Do not activate N3 yet. Preserve A0 as the installed fallback." Amendments to P-011, D-008, D-009, the feature contract and the evaluation contract are to be prepared. Historical decisions and acceptance thresholds stay. Activation, a new Policy Lab release and the final evaluation each need separate authorization. P-024 stays outstanding. | Owner's explicit decision, 25 December 2026. Evidence: [M4B](research/m4-model-selection/M4B_REPORT.md). Drafts, not in force: [N3_AMENDMENTS.md](research/m4-model-selection/N3_AMENDMENTS.md). |
| D-013 | P-029 approved "for transferring audited project source code, documentation, tests and permitted aggregate research evidence to a separate private GitHub repository", `dhanushgowdars/ReviewBound-dev`. Private artifacts stay out of Git. The public repository is not changed. After every completed and verified milestone, its branch is pushed there; unreviewed work is not merged into `main` automatically. | Owner's explicit decision, 25 December 2026. Steps and safety results: DUET_HANDOVER.md. Working rule: AGENTS.md. |
| D-014 | P-026 approved "for N3 feature contract version 2 and subsequent B1 implementation. Preserve the original A0 contracts." P-027 and P-028 remain pending. N3 activation and the final evaluation remain unauthorized. | Owner's explicit decision, 25 December 2026. Contract: [FEATURE_CONTRACT_V2.md](FEATURE_CONTRACT_V2.md). |
| D-015 | Direction, target and roadmap S0 to S13 (P-031). [Full text](#s0-decisions-d-015-to-d-023). | Owner explicitly approved D-015 to D-023, 25 December 2026. |
| D-016 | AI architecture and merchant scoring (P-032). [Full text](#s0-decisions-d-015-to-d-023). | Owner explicitly approved D-015 to D-023, 25 December 2026. |
| D-017 | AI case assistant, tested before use (P-033). [Full text](#s0-decisions-d-015-to-d-023). | Owner explicitly approved D-015 to D-023, 25 December 2026. |
| D-018 | Review time and live queue (P-034). [Full text](#s0-decisions-d-015-to-d-023). | Owner explicitly approved D-015 to D-023, 25 December 2026. |
| D-019 | The final test: N3 as candidate, exact models, comparisons and results (P-027). [Full text](#s0-decisions-d-015-to-d-023). | Owner explicitly approved D-015 to D-023, 25 December 2026, with a condition met in the text. |
| D-020 | Results with and without identity data (P-024). [Full text](#s0-decisions-d-015-to-d-023). | Owner explicitly approved D-015 to D-023, 25 December 2026. |
| D-021 | Test Mode in the desk, and one Test Mode refund (P-035). Extends D-004. [Full text](#s0-decisions-d-015-to-d-023). | Owner explicitly approved D-015 to D-023, 25 December 2026. |
| D-022 | Development workflow (P-036). Extends D-013. [Full text](#s0-decisions-d-015-to-d-023). | Owner explicitly approved D-015 to D-023, 25 December 2026, with a condition met in the text. |
| D-023 | Amounts N3 accepts (P-030). [Full text](#s0-decisions-d-015-to-d-023). | Owner explicitly approved D-015 to D-023, 25 December 2026, with a condition met in the text. |
| D-024 | The ten-stage order (P-037). Replaces the order in point 4 of D-015. [Full text](#d-024-p-037-the-ten-stage-order). | Owner explicitly approved D-024, 25 December 2026. |

**Decision boundary:** D-002 concerns daily *queue selection*. Transaction features must still be point-in-time. Within a closed batch, the ranking may use each transaction's frozen score, but scoring must not use future transactions or labels.

## D-009 — fixed development-validation analysis publication

The owner accepts P4-T5 Choice A.

ReviewBound may prepare one immutable **development-validation analysis** release using only the frozen validation cohort of relative days 102 through 140 inclusive: 39 complete days, 115,790 eligible rows, 4,551 positives, and 111,239 negatives. It is never final performance.

The release shall compare exactly:

1. `historical_amount_rule`, implemented by `core.rules.rank_rule`, version `amount-relative-v1`, with daily allocation by `core.review_policy.allocate_daily`; and
2. `lightgbm_selected_626`, using the frozen LightGBM 4.6.0 model at exactly 626 iterations and the frozen preprocessor.

The permitted capacities are exactly `0.005`, `0.01`, `0.02`, and `0.05` (0.5%, 1%, 2%, and 5%). This analysis does not alter the active `daily-top-share-v1` production/replay policy, which remains fixed at 1%.

The public release may contain release identity, fixed cohort metadata, fixed ranker identities, capacities, provenance, confusion-matrix counts, precision, recall, false positives per 1,000, fixed uncertainty intervals, capacity ceilings, known/missing amount coverage, adjacent-capacity marginal aggregates, fixed cross-ranker metric differences, assumptions, limitations, and a canonical artifact digest.

Amounts are historical dataset USD values only. They are not verified loss, prevented loss, savings, provider transaction amounts, or production benefit. Every amount aggregate shall report known and missing counts; missing values shall never be represented as zero. Known found-positive and missed-positive amounts and their missing counts must reconcile exactly to the cohort-positive totals.

LightGBM absolute intervals shall reuse the frozen P2-T4 outputs. Any required rule or rules-versus-LightGBM aggregate intervals shall use the frozen 39-day paired block-bootstrap design with 2,000 draws, seed `20261126`, and the preserved sampled-day matrix. The process shall not refit a model or reallocate a queue.

The release shall include and validate the following frozen provenance:

- P1 rules report SHA-256: `12ea50e603a121c30a5b96ffc006c798db5decf68d4970881ca718905c5d8a65`
- P2 LightGBM report SHA-256: `7f1eea1119b1221835cf6201cd0de28e5b2784ed6dbd775386f27a96c798ae71`
- P2 analysis SHA-256: `e9a7cf5e3a28a0abf62c4a5d83b8c5fa7c0219af0a6e991c357b6811d2acc810`
- P2 checkpoint SHA-256: `20d11d49b176448290fd4832ef030307883062af9841cf527332fa1bdb9c7d77`
- P2 manifest SHA-256: `d0fef32def26acbcd69c252b185f3190174183deffcb68803859d2e2a32e72de`
- P2 configuration SHA-256: `b6413462da8f933ef45c9f46e772be68de7cb15bc12eb29be5fa3486bbe1609f`
- Transaction source SHA-256: `3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642`
- Identity source SHA-256: `b63c725d8377be90a995268d97f347c17d456b95db45807adcf9f59cd603c37c`
- Model SHA-256: `0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234`
- Preprocessor SHA-256: `849525aaf44237bfc9dfb7045d182bb23d41d0540a6692b07cc553c2d3107e52`
- Stability report SHA-256: `09301f7d95e0fe5aac950a904ec26c74ab2c8b09b0846b6dfe2af27dcd92f671`
- Bootstrap sample identity SHA-256: `77f494b2a146908ec1bf780df53b7574b9003dc4a1b2b763cee403132ee06014`

Every recorded manifest hash must match before release. Queue and selected-ID digests may be used internally for verification but shall not be published.

Publication is permitted only after reviewed counts, confusion matrices, amount coverage, queue digests, bootstrap identity, and provenance hashes reconcile; a strict schema allowlist excludes prohibited fields; and the release is emitted atomically with a digest over its canonical representation.

The release shall not expose row or recommendation identifiers, selected membership, scores, thresholds, raw rows, raw bootstrap draws, public selected-ID digests, daily selected-positive cells, arbitrary dates, arbitrary capacities, subgroups, caller-selected filters, final-test results, or Test Mode/provider evidence.

The owner acknowledges that all-but-one inference, exact aggregate amounts, adjacent-capacity differencing, and cross-ranker differencing may reveal additional information when combined with external knowledge. Removing identifiers, separating APIs or UI surfaces, and prohibiting joins do not guarantee non-inference. Decision-before-reveal continues to govern operational replay, but it does not erase the independent inference risk of this separately published analysis.

The frozen model, frozen preprocessor, final-test closure, 1% production policy, ordinary outcome-free replay API, account/source isolation, Test Mode separation, and isolation of unrelated resources remain unchanged.

Acceptance of this decision establishes the P4-T5 boundary only. P4-T6, P4-T7, P4-T8, and P4-T9 remain separate sequential tasks requiring their own authorization. No implementation, benchmark execution, label or dataset access, artifact generation, application or database change, or provider operation is authorized by this decision text alone.

## S0 decisions, D-015 to D-023

The owner approved these and the S0 to S13 roadmap on 25 December 2026, with three conditions:

1. **D-019** names N3 and A0 by their approved hashes and configurations. Done in the table there.
2. **D-023** does not allow access to sealed final-period data before the separate final-test approval. Added as its point 4.
3. **D-022:** local work does not always need the local AI agent (Claude Code). The cloud AI agent may prepare verified scripts that the owner runs. Added to its point 2.

**None of these allows** opening the final test, activating N3, calling a model provider, making a payment action or publishing anything. Each needs its own yes later. Reasons: direction reconciliation.

### D-015 (P-031): direction, target and roadmap

> 1. ReviewBound becomes a hybrid AI payment risk investigation and loss-prevention desk. It helps a merchant who ships goods decide which paid orders to check before dispatch, within the review time available. It shows the evidence, and lists what was not checked.
> 2. It is built for any merchant who ships prepaid goods. It is presented first to small exporters who take international cards.
> 3. The historical A0 and N3 lab stays in the full release.
> 4. Steps S0 to S13 replace the task order of 23 December 2026. S7 is an early public release, not the finished product. S13 is the full product.
> 5. The feature list in REQUIREMENTS.md is accepted, with its deferrals. Nothing is deleted.
> 6. No more large-scale model training.
> 7. The blueprint file and D-001 to D-014 stay. D-006 is extended by this scope. The benchmark keeps D-002, D-007, D-008 and D-009.

### D-016 (P-032): AI architecture and merchant scoring

> 1. A0 and N3 score only the historical dataset, in the lab. They never score merchant, synthetic or Test Mode payments.
> 2. Each model states which data and feature contract it accepts. Anything else is refused before the model loads, with a plain reason. No model silently replaces another.
> 3. The merchant desk uses published behaviour rules. It shows a band and reasons, never a probability. Missing data adds no points and lowers a separate evidence quality label. Being a new customer adds no points. "No signal found" is never shown as "safe".
> 4. The existing demo scorer stays unchanged for the D-010 demo.
> 5. The B1.3 loader is built before the final test. B1.4 and one verified N3 replay follow it. Each replay keeps its own model version, which replaces the single switch planned in B1.7. A0 stays installed.
> 6. Showing N3 in the app still needs a separate activation decision.

### D-017 (P-033): AI case assistant

> 1. This replaces the plan for F14. The assistant reads one case and drafts findings, contradictions, missing evidence and verification questions.
> 2. It is one request, with evidence assembled by code and no tools. It is tested against a fixed template on synthetic cases.
> 3. The test plan in section 5.6 of the reconciliation is the starting point. Its rules are frozen before the locked cases run. It ships only if every rule passes. The result is published either way.
> 4. It never decides, scores, gives a fraud probability, accuses anyone, changes the queue or takes an action. The case page works without it.
> 5. A tool-using version is considered only if this test shows that needed evidence could not be supplied in advance. That needs a new decision.
> 6. The provider and the first call need separate approval. Only synthetic cases are sent.

### D-018 (P-034): review time and live queue

> 1. The merchant enters the review minutes available. The queue never exceeds them silently. Orders that do not fit are listed as not checked. An extra review needs an explicit, recorded override.
> 2. The queue is live and does not wait for the day to close.
> 3. Order: something can still be done, then evidence band, value group, dispatch deadline, payment time and ID. Urgency never raises a risk band.
> 4. This applies to the merchant desk only. The benchmark keeps D-002 and the 1% policy in D-008.

### D-019 (P-027): the final test

> 1. N3 takes the place of A0 as the candidate for the final test. Both models have 626 trees, so each is named only by the exact files in the table below, never by its tree count. The D-008 limits do not change: precision interval at least 40% at its lower end, and false positives per 1,000 at most 6 at its upper end, at the 1% budget.
> 2. A0 and the amount rule run on the same payments and budget, for comparison only.
> 3. The merchant rules may join as a reported comparison only if they are frozen before the rehearsal. They never affect pass or fail, and never get a second opening.
> 4. One run. It is published, pass or fail. No other candidate is tried on those days.
> 5. If N3 passes and finds at least as many frauds as A0, N3 may become the lab's main model. If N3 passes but finds fewer, A0 stays and N3 is not called an improvement. If N3 fails, the failure is published and A0 stays, without being called the winner. If both miss the limits, both results are published.
> 6. If the run stops before any result is shown, only the rehearsed restart rule applies. No setting changes.
> 7. This does not open the final test. That needs a separate approval after the rehearsal.

**Exact models for D-019** (the owner's condition). The final command must check every hash before it reads any final-period data, and stop if one differs.

| | N3, the candidate | A0, the comparison |
|---|---|---|
| **Name in the code** | `n3-lightgbm-4.6.0-626` | `lightgbm_selected_626` |
| **Model file** | `model.txt`<br>`fdfd59994809679aba41e87d6b249b9b2aa117027ec7914782957e192ce9ce53` | `lightgbm_selected.joblib`<br>`0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234` |
| **Encoding file** | `encoder.json`<br>`d4d10855b756e84e4d16114fc77fb3c41cdd8bc11b07072f876eda99ffed53a2` | `full_preprocessor.joblib`<br>`e093cf2bd4ca0fdbac256d83928f58660438836e9ad94b9e81f7a3dbbbb92cce` |
| **Configuration** | Setup `56489a0878386536395e92fbc3388ba2cc8d809a9945b02c5b1556bf0fe07b13` | P2 configuration `b6413462da8f933ef45c9f46e772be68de7cb15bc12eb29be5fa3486bbe1609f` |
| **Inputs** | 38, [feature contract 2](FEATURE_CONTRACT_V2.md) | 16, [feature contract 1](FEATURE_CONTRACT.md) |
| **Categories** | Fixed codes, read natively by LightGBM | Expanded to 12,967 columns |
| **Development scores it must reproduce** | `008a3a8f81074aeefd018687d6fa0c7b7034ee07fca0732399a897d66b54e370` | `4f601332e2a68c024177ca064c0a5f19f58d1f1040189f35d422df9a22d10822` |

- **The same for both:** LightGBM 4.6.0, 626 trees, 31 leaves, depth 8, learning rate 0.07, at least 100 rows per leaf, seed 20261126, fitted on the same 354,324 training payments.
- **A0 has two recorded encoding files.** D-009 lists the historical one, `849525aaf44237bfc9dfb7045d182bb23d41d0540a6692b07cc553c2d3107e52`. The final test uses the rebuilt one in the table, because it is the file on disk and the one M4B ran. D-011 covers how the two compare, with its stated limits.
- **Amount rule:** `core.rules.rank_rule`, version `amount-relative-v1`, as in D-009.
- **Sources:** [N3 amendments, section 2](research/m4-model-selection/N3_AMENDMENTS.md#2-the-exact-model), the [frozen M4B record](research/m4-model-selection/m4b_frozen.json), and D-009.

### D-020 (P-024): results with and without identity data

> 1. The final report shows N3 and A0 for payments with and without an identity record. This never decides pass or fail.
> 2. A small reader may be built that returns only whether an eligible payment ID appears in the identity file. It keeps no other ID and uses no other column.
> 3. It is built and rehearsed with invented files. The real identity file is read only inside the separately approved final run.
> 4. If a group is too small for an interval, only counts are shown.

### D-021 (P-035): Test Mode in the desk, and one refund

> 1. D-004 is extended. Test Mode events may enter the merchant desk as integration data, always labelled Test Mode. Test Mode events, rule results and actions are never evidence of fraud-detection accuracy, and never enter benchmark figures.
> 2. The blueprint lists refunds as a non-goal and says the app never issues one. That stays true for live money and for anything automatic. One exception is allowed: a person may approve one full Test Mode refund for a cancelled, captured order that has not been dispatched.
> 3. Before it is built, the owner confirms that a Test Mode refund works as documented. If it does not, the desk records the intended action only, and says so.
> 4. Only Test Mode keys are accepted. The refund needs a fresh payment check, a confirmation and a saved retry-safe key. An unclear result is shown as unknown until it is checked.
> 5. Capture, partial refunds, live keys and automatic actions stay out.

### D-022 (P-036): development workflow

> 1. `main` in the private `ReviewBound-dev` repository is the only approved source for code, contracts, roadmap and documents.
> 2. Claude Duet does most implementation. Work that needs private data, models or credentials, and the final test, runs only on the owner's computer. The owner may run it directly or with local Claude Code. Duet may prepare the scripts for it, which are reviewed, tested on invented data and merged before the owner runs them.
> 3. Each step uses one branch from the current `main`, one named owner, focused commits, a pull request, passing CI and the owner's approval to merge.
> 4. "Merged" and "verified" are different. Work that needs a private check is not verified until that check passes.
> 5. Data, models, scores and credentials stay outside Git. The public repository changes only at an approved release.
> 6. Full rules: section 7 of DUET_HANDOVER.md.

### D-023 (P-030): amounts N3 accepts

> 1. N3 accepts a missing amount, or a finite, non-negative amount with at most six decimals, as source text. Nothing is rounded or replaced.
> 2. In the lab, a payment N3 refuses stops that replay and is reported. A0 never scores it silently.
> 3. In the final test, the amounts of all payments the run needs, including history, are checked before any label is opened. If one is refused, the run stops with the labels still closed, reports the count, and waits for the owner.
> 4. This does not allow any access to sealed final-period data, amounts included, before the separate approval of the final test.

### D-024 (P-037): the ten-stage order

Approved by the owner on 25 December 2026, after D-015 to D-023. Point 4 of D-015 stays above as history.

> 1. The ten stages in section 11 of V1_RELEASE_PLAN.md set the order of work. They replace the order in point 4 of D-015. Steps S0 to S13 keep their names, content and safeguards.
> 2. There is no separate early public release. The work of S7 becomes part of S13. The first public release is the full product, unless the owner decides otherwise later.
> 3. The final test does not wait for merchant features, the assistant or the frontend. The merchant rules do not delay it. If they are not frozen before the rehearsal, they are not part of it, as D-019 already says.
> 4. The professional frontend is built after the backend and AI contracts are frozen.
> 5. Independent tasks may run together. Automated tests and security checks run in every stage.
> 6. Everything else in D-015 to D-023 stays.

### D-025: stage 4 behaviour rules

Approved by the owner on 26 December 2026. The ID and the wording below were proposed in pull request 9 for the owner to record, and were not written here at the time. The frozen record is the [stage 4 task file](phases/s3-behaviour-rules.md). Written here on 27 December 2026 so that the ID is kept and never reused. Nothing in it is new.

> 1. The six rules in docs/phases/s3-behaviour-rules.md, tables A and B, are frozen as `behaviour-rules-v1`: 30, 20, 20, 25, 10 and 0 points, a shared 30-point cap for failed attempts and repeated orders, and bands 0 to 9, 10 to 34 and 35 or more.
> 2. Missing evidence adds no points and lowers evidence quality; new customers add no points; no probability is shown and "none found" never means safe.
> 3. Failed attempts (BR-1) stay off for merchant orders until the read-only Razorpay Test Mode verification passes under its own authorization.
> 4. The rules never enter the final test or benchmark figures.
> 5. The bridge test runs once on days 102 to 140 by the approved method and is published whatever it shows; historical proxy results do not establish merchant effectiveness.
> 6. A change is a new version.

**Confirmed by the owner on 27 December 2026,** unchanged.

### D-026: stage 5 live queue

Approved by the owner on 26 December 2026. The record is [section 4 of the stage 5 task file](phases/s5-live-queue.md#4-the-owners-decisions-26-december-2026), copied here unchanged. No text carried this ID before 27 December 2026, when the owner named the stage 5 decisions as D-026. Nothing in it is new.

> 1. **Value cutoffs** are set per currency by the merchant; amounts are never compared across currencies.
> 2. **Planning time** is 4 minutes per review until 20 valid completed reviews, then the merchant's median.
> 3. **Case locks** last 10 minutes, renewable safely, with protection against two reviewers at once.
> 4. **Critical data problems** must be resolved before release. No bypass switch.

**Confirmed by the owner on 27 December 2026,** with every safeguard already agreed for stage 5 kept. They are in [the stage 5 task file](phases/s5-live-queue.md), parts 1 and 2, and are not changed here:

- **The 60-minute maximum case lock.** A lock is renewed only by its holder, before it ends, and never past 60 minutes from opening the case.
- **Valid review durations.** A valid review is a recorded decision taking more than zero and at most 60 minutes from opening the case. Only valid reviews count towards the 20 and the median.
- **Critical data discrepancies.** Release is refused while the payment amount or currency differs from the order, or the items do not add up, until corrected facts arrive. There is no confirm or bypass.

### D-027 (P-038): finish the roadmap with targeted improvements

Accepted by the owner on 27 December 2026, after the independent review of the same day. Drafted on the branch `local/s8-direction-amendment` from the owner's message. **Approved by the owner on 27 December 2026,** together with D-025 and D-026, the final roadmap and all 210 tracked requirements. It is in force when the owner merges it. D-001 to D-026 stay, except where a point below says otherwise. No earlier decision is rewritten.

> 1. Recommendation B of the review is accepted: finish the existing ten-stage roadmap with targeted improvements. The ten stages, all completed research, every tracked requirement and the approved safety decisions are kept.
> 2. These improvements are approved:
>    - richer legitimate Razorpay payment evidence;
>    - failed-attempt intelligence, enabled only after an authorised provider verification;
>    - reproduce and fix the possible defect that leaves a decided order in the queue;
>    - correct the Groq adapter and the quota planning;
>    - meaningful text evidence for the AI assistant, with privacy and redaction safeguards;
>    - the assistant's API route, its deterministic fallback and saved, versioned briefs, as P0 requirements;
>    - an independent evaluation of the assistant and a genuine human reviewer study;
>    - Test Mode refund execution and reconciliation safeguards, completed, subject to a separate provider verification and authorisation;
>    - every identified API contract gap closed;
>    - a merchant results summary;
>    - a synthetic demo store, seed scenarios and a reproducible application setup;
>    - a professional merchant investigation console;
>    - complete end-to-end verification.
> 3. Both original S5 acceptance failures are preserved. The report may explain that the two measures are closely related at a fixed review capacity. It does not say that only one criterion failed.
> 4. Where customer identifiers must be matched, merchant-scoped keyed pseudonymisation is used.
> 5. Only synthetic cases go to a model provider, until a separate privacy approval. D-017 point 6 stays.
> 6. A protected hosted synthetic merchant demonstration is considered only if isolation, abuse protection and reset behaviour can be verified.
> 7. A0 stays the historical baseline. N3 stays inactive.
> 8. The N3 replay and the work that truly depends on N3 activation are deferred. Their requirement IDs stay, with the reasons recorded. B1.6 and P-028 are kept wherever they can work without N3 activation.
> 9. Delayed capture, autonomous agents, new merchant machine-learning models and additional training are deferred.
> 10. This is the final product-direction planning exercise.

**Point 8 changes two earlier lines:** the N3 part of S11 (B1.4 and B1.5), and "never cut the N3 lab" in section 11.6 of the release plan. The lab stays, on A0. B1.6 and P-028 compare saved development totals and do not need N3 to be active, so they keep the status they had.

**With the approval, the owner also decided (27 December 2026):**

> For merchant data contract v1.1, approve implementation preparation. Keep card issuer and last four digits uncollected unless their availability, necessity and privacy implications are verified.
>
> No further research, planning, roadmap redesign or feature expansion.
>
> Do not bypass provider authorization, security gates or owner merge approval.

Implementation starts with package 1 once the amendment is merged, and goes on through the approved packages in order.

**None of this allows** a merge into `main` without the owner, opening sealed data, activating N3, calling a model provider, any payment or refund action, or a public release. Each needs its own yes.

**Where it is recorded:** the rows in [REQUIREMENTS.md](REQUIREMENTS.md), the packages in [release plan, section 11.9](V1_RELEASE_PLAN.md#119-amendment-of-27-december-2026-d-027), and the [S5 addendum](results/final-test/S5_REPORT.md#7-addendum-27-december-2026-how-to-read-the-two-failures). The detailed rows, packages and gates are [P-038](PROPOSALS.md#direction-amendment-27-december-2026).

### D-028: ML-first ReviewBound

Approved by the owner on 27 December 2026, after the corrective review of the same day. **It supersedes the product and release priorities of D-015 and D-027 where they conflict.** Their records above stay as written. No safeguard is weakened, and no requirement is deleted.

> Approve your corrective research recommendation: Option C, narrow ML-first ReviewBound.
>
> Our final objectives, in priority order:
>
> 1. Solve Razorpay Track 02 — AI Risk Manager through working ML-powered fraud detection, measured held-out performance and defensive investigation.
> 2. Differentiate through meaningful advanced fraud investigation, explainability, capacity allocation, replay, blind decisions, missed-fraud analysis and Policy Lab.
> 3. Deliver a professional, technically credible hackathon, resume and portfolio project.
>
> The trained ML fraud-ranking engine must remain the central intelligence of ReviewBound.
>
> Make the implementation sequence:
>
> 1. One-click synthetic entry and reproducible setup.
> 2. Verify and complete ML inference, chronological replay and capacity allocation.
> 3. Complete model explanations, investigation workspace, evidence briefs, blind decisions and outcome reveal.
> 4. Complete debrief, missed-fraud analysis, Policy Lab, review economics and research evidence.
> 5. Complete professional frontend implementation.
> 6. Verify the entire local ML and public synthetic demonstration journeys.
> 7. Optional existing Razorpay Test Mode preview, built last and cut first.
> 8. Release, documentation, demonstration video and portfolio preparation.
>
> Use existing implementations wherever possible. Do not rebuild working components.
>
> Freeze merchant-specific expansion, refund execution, merchant-specific GenAI evaluation and hosted merchant operations. Preserve their requirement IDs with deferral reasons.
>
> Clearly distinguish real historical ML inference from the synthetic public demonstration.
>
> Do not add unnecessary requirements, features or work packages.

**Kept, by the owner's words:** all 210 requirement IDs that existed; all research and evaluation evidence; all backend and frontend code, the merchant backend included; pull requests 19 and 20; the decision history and the documents; both S5 acceptance failures and the permanent evaluation lock; A0 as the historical research baseline, with its limits stated; N3 inactive.

**What it supersedes**

| Earlier line | Under D-028 |
|---|---|
| D-015 point 1: the product "becomes a hybrid AI payment risk investigation and loss-prevention desk" | The product is the measured fraud-ranking and review workflow on historical payments. The merchant backend stays as built and is not extended |
| D-015 point 2: presented first to small exporters | Presented first as a Track 02 detector with held-out results. No merchant claim |
| D-024, for the work that remains | The eight steps above |
| D-027 point 2: payment evidence, failed-attempt intelligence, text evidence, the brief service for merchant cases, the reviewer study, refund execution, the merchant results summary, the demo store, the desk console | Deferred, each with a reason in the register. The queue defect (TB-7) and the Groq adapter fix (TB-8) stay recorded as open |
| D-027 point 6: a protected hosted merchant demonstration | Deferred. The public site may host only the synthetic lab demo and the evidence pages, with the owner's separate approval |

**What stays in force, unchanged:** D-008 and its limits. D-016: A0 and N3 score only the historical dataset, and anything else is refused before a model loads. D-017 points 4 and 6. D-019 and D-020. D-021: nothing is sent to Razorpay without its check and the owner's yes. D-025 and D-026. D-015 point 6: no more large-scale training. D-027 points 3, 4, 5, 7, 8 and 9.

**Why.** The evidence the corrective review gave, all from the repository and the official page:

- The original blueprint defines "a defense-only review-queue tool … backed by a measured fraud model", and lists refunds, authentication and multi-merchant tenancy as non-goals.
- The official Track 02 text (read 27 December 2026) asks for "a working detector, verifier or auto-responder for one class of loss, with measured precision and recall on a held-out test set". It does not ask for a Razorpay integration.
- Only the historical model can give held-out precision and recall. The merchant rules cannot.
- The [bridge test](phases/s3-bridge-local-check.md#4-result-26-december-2026): at the same 1% budget on development days, the testable rules found 69 frauds, the amount rule 65, A0 542 and N3 599.

**None of this allows** a merge into `main` without the owner, opening sealed data, activating N3, retraining, calling a model provider, any payment or refund action, or a public release. Each needs its own yes.

**Where it is recorded:** the rows in [REQUIREMENTS.md](REQUIREMENTS.md), and the steps, journeys and frozen work in [release plan, section 11.10](V1_RELEASE_PLAN.md#1110-correction-of-27-december-2026-d-028).

### D-029: Concept D and the frontend acceptance contract

Approved by the owner on 29 December 2026. **It opens step 5 of D-028.** It changes no API contract, no result and no earlier decision.

> I approve the refined Concept D visual identity and all five screen designs as the foundation for the final ReviewBound frontend.
>
> I approve the nine proposed design decisions in the refined design addendum, together with Motion, Mona Sans Variable and Phosphor Icons, subject to dependency and licensing checks.

**Order of the work, in the owner's words:**

> 5.0: Shell, branding, routes, design system and shared components. 5.1: Entry. 5.2: Investigation workspace. 5.3: Debrief. 5.4: Policy Lab. 5.5: Research Evidence. Do not introduce additional product modules or change backend contracts without separate owner approval.

**Acceptance contract for parts 5.0 to 5.5:**

> No approved user-facing feature may be silently omitted, replaced by mock functionality or marked complete without actual integration evidence. Preserve every existing backend capability, model artifact, research result, safety mechanism and approved decision. Do not delete or regress features merely because they are not displayed in the current release.

> Before declaring the frontend complete, perform a final reconciliation against the complete feature register and Track 02 requirements, and verify both the synthetic and historical end-to-end journeys. Report any remaining gaps explicitly.

> This is a persistent acceptance contract for all remaining frontend work, not authorization to implement every milestone at once.

**Budget:**

> Target approximately 20–25 additional development hours for the remaining frontend, integration, verification and release work. Reassess if the total approaches 30 hours.

> Record actual development effort, progress, blockers and remaining work after each milestone.

**For the release (step 8):**

> During the final release milestone, prepare a concise engineering journey and evidence index mapping every major development phase to its documentation, source code, experiments, commits, PRs, results and verification evidence.

> Identify missing or outdated evidence, but do not recreate experiments, retrain models or fabricate historical records.

The accepted design, the eight refinements and the nine answers are in the [design addendum](FRONTEND_DESIGN_ADDENDUM.md). The features and routes are in the [coverage register](FRONTEND_COVERAGE.md).

### D-030: Frontend accepted, scope frozen, step 7 deferred

Decided by the owner on 30 December 2026.

> The complete Concept D frontend, milestones 5.0–5.5 and Step 6 have been implemented. I accept the completed frontend following my visual walkthrough, subject to the documented limitations and final repository verification.

> We are now finalizing ReviewBound. No further feature expansion, model retraining or major redesign is authorized.

**Scope:**

> Defer the optional new Step 7 Test Mode preview. Preserve existing Test Mode functionality, backend features, historical ML workflows and research evidence.

> Do not add live merchant scoring, new models, new backend features or additional product modules.

**Findings:**

> Close only owner findings that have actually been accepted and verified. Preserve every remaining limitation honestly.

**What may be shown in the demonstration:**

> Use approved synthetic examples and publishable aggregate research results only. Do not present historical replay metrics as final held-out performance.

**What still needs a separate yes:**

> Do not publish to the public repository, deploy publicly or submit to Razorpay until I separately approve the release.

**Effect.** Pull requests 40 to 43 were merged in order on the same day (`3077d97`, `f27f46a`, `197ed97`, `a3b66e5`). Step 7 of D-028 is deferred, not deleted: its task file stays as the record, and TB-7 stays open and is named in the README limits. Step 8 is open up to the release approval. The licence, the Git history of the public copy, hosting and the submission date are still the owner's to decide: release plan for the public copy.

### D-031: MIT licence and an audited public snapshot

Decided by the owner on 30 December 2026.

> I approve the release candidate direction and confirm the ReviewBound feature freeze.

**What the owner asked for:**

> Preserve the complete private Git history, training records, experiments, phase-wise documentation and verification evidence.

> Prepare an audited release snapshot for the existing public ReviewBound repository.

> Use the MIT licence, subject to ownership and third-party licensing checks.

> Ensure public documentation does not depend on inaccessible private repository links.

> Preserve all documented limitations, including both failed model acceptance criteria.

> Keep hosting and the optional Test Mode preview deferred.

**What still needs a separate yes:**

> Do not push to the public repository or submit to Razorpay until I explicitly approve publication.

**Effect.** The public copy is one commit on top of the public `main`, built by `scripts/public_snapshot.py`. The private repository keeps its full history. The licence is in [`LICENSE`](../LICENSE), with the parts of others in [`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md). Nothing is published by this decision.

### D-032: Public release approved, development scope frozen

Decided by the owner on 30 December 2026.

> I approve the audited public release snapshot and MIT licence.

> I confirm that I have the necessary rights to publish this project.

> Publish the audited snapshot to the existing public ReviewBound repository without force-pushing or rewriting its existing public history.

> Create an appropriate versioned GitHub release with accurate release notes.

> After publication and verification, mark ReviewBound's current development scope as frozen.

**The backup,** in the owner's words: "I have completed the required backup of private research artifacts, model packages, evaluation evidence, databases and other important local files." It was not checked by anyone else.

**Not approved:**

> Do not deploy publicly, submit the Razorpay form, retrain models, add features or redesign the application.

**Effect.** Public `main` moved from `5e36dc2` to `442a37a` without force, and is tagged `v1.0.0`. The scope is frozen: a new feature, model, screen, hosting or run of any test on closed data needs a new owner decision.

## D-033: revised public documentation approved

Decided by the owner on 1 January 2027, after reviewing the documentation in pull request 47.

1. The revised documents are published on public `main`, without force. The `v1.0.0` tag and its commit stay unchanged.
2. The original blueprint stays unchanged in the private repository and its hash is still checked there. The public copy has a [planning summary](PLANNING_SUMMARY.md) instead.
3. Three exact card values of the dataset are left out of the public copy. The findings and coefficients stay.
4. The release text, repository description and topics are updated.
5. The development scope stays frozen (D-032). Branches, tags and history are not changed.
