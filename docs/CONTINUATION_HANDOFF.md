# ReviewBound account continuation and proposed improvements
Date: 30 November 2026

## Authority and purpose
This document preserves the cross-account conversation and proposed next work. It is NOT an approved Phase 4 task specification and does not amend the frozen blueprint, owner decisions, or existing outcome-release contracts. The user requested this handoff to be committed to GitHub so a new account can continue without re-uploading the entire conversation.

Repository: https://github.com/dhanushgowdars/ReviewBound
Implementation branch: phase3/investigator-workflow
Latest independently inspected pushed implementation/verification commit: 0a5713529abda43a555b700aa3f1d9c9b40f6874.
This handoff is on separate branch docs/account-continuation-20261130 based on that commit. It must not be mistaken for newer product implementation or an extra Phase 3 task. No PR or merge was performed by creating this handoff.

Always check current remote branches, main, PR state and commits newer than the reviewed SHA before recommending work. Current repository files and pushed commits outrank historical summaries. Do not assume this snapshot remains current.

Read first:
- AGENTS.md
- docs/PROGRESS.md
- docs/ROADMAP.md
- docs/blueprint.md and docs/blueprint.sha256
- docs/DECISIONS.md
- docs/phases/phase-3.md
- docs/PHASE_2_SELECTION.md
- docs/PHASE_3_RESULTS.md
- this handoff
There was no docs/phases/phase-4.md at the reviewed SHA. Do not invent an approved Phase 4 specification.

## Collaboration rules
Implementation happens locally through VS Code Codex. This chat inspects pushed commits, reviews exact specifications/allowed files, and supplies one precise implementation prompt per task.
Never repeat a completed task without an evidenced concrete defect.
Use one focused commit per task and one PR after the phase gate. Review pushed work before supplying the next task.
Do not silently expand allowed files or redesign the roadmap. Product-source defects during verification require a named task amendment.
Blueprint is immutable; DECISIONS.md is owner-controlled. Proposed ideas remain proposals until accepted.
Preserve existing changes. Do not claim local reports were independently executed by the reviewing chat.
All ReclaimRail containers, networks, volumes and data must remain untouched.

## Frozen scientific and workflow boundaries
- LightGBM 4.6.0, exactly 626 iterations; no retraining, tuning or calibration.
- Saved preprocessor and point-in-time feature contract remain frozen.
- daily-top-share-v1, floor(0.01 * complete-day volume), deterministic score/time/numeric-ID ordering.
- Risk score, never calibrated probability/confidence.
- Final-test rows/labels remain closed until their assigned final gate.
- Validation replay: complete days 102-140, 115,790 eligible rows.
- Original prepared smoke: days 102-103, 6,267 events/scores, 62 recommendations.
- Original full: 39 days, 115,790 events/scores, 1,143 recommendations.
- Original reviewbound_p3_replays smoke/full snapshots remain active at cursor 0. Preserve them, restart fixtures and previous evidence databases; use fresh disposable copies/databases for acceptance.
- Ordinary replay/queue/case/workflow responses are outcome-free.
- One immutable dismiss/investigate/escalate decision with written reason precedes explicit reveal.
- Completed replay is irreversible; advancement/decision/reveal mutations thereafter return 409, including retries.
- Missed-positive release is completed-only, replay/declared-period scoped, unselected label-1 rows only.
- Completion does NOT authorize revealing undecided selected-case outcomes.
- Public selected_positive_rows and total_positive_rows were removed because singleton/differencing could reveal an undecided selected label. Do not restore that leakage.
- Dataset USD; relative days, no invented calendar dates; masked attributes/proxy keys are not verified people/cards.
- No payment blocking/refund/capture actions from benchmark scores.
- Real benchmark, assumptions, synthetic fixtures and Razorpay Test Mode remain separate evidence.

Blueprint SHA256: e5a09f0bb58feaa93be523e84c58a23b51d252dbffa373872caf723112f7e53b
Model SHA256: 0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234
Preprocessor SHA256: 849525aaf44237bfc9dfb7045d182bb23d41d0540a6692b07cc553c2d3107e52

## Completed work
Phases 0-2 merged: data access/inventory, chronological split, strictly earlier unlabeled history, train-only preprocessing, rules/logistic/tree comparisons, LightGBM selection, rolling/ablation/error analysis, paired bootstrap and frozen policy.
Phase 3 P3-T1 through P3-T9 implemented/pushed:
1. PostgreSQL persistence, schema constraints and snapshot integrity.
2. Frozen validation intake, sealed snapshots separate from playback.
3. Label-safe replay/case reads, one-event compare-and-advance, closed-day queues.
4. Transactional decisions/reveal/audit, raw-byte idempotency and recovery.
5. Frozen native grouped contributions, raw-margin reconciliation, append-only explanations.
6. React queue/case shell and request-ownership protections.
7. Durable decision/reveal browser recovery.
8. Irreversible completion and missed cases.
9. Clean-checkout integration and independent full replay gate evidence.

Key reviewed commits:
- 6c4e00bd4ecafbd7a914f5dbd391669758041aa1: P3-T7.
- 9135c0d7d0fcfb90a722fef7d6e3ff5d1f617aae: P3-T8.
- ba6eb1f9b5135d1509cd3962a32818efc187e31a: P3-T8 correction.
- 0a5713529abda43a555b700aa3f1d9c9b40f6874: P3-T9.

Review findings corrected in ba6eb1f:
- Removed selected/whole-period positive totals from public API/types/UI.
- Added singleton label-invariance, completion rollback, bounded decision/reveal races, saved-state persistence and completed retry rejection.
- Added lost completion response recovery and stale response guards.
- Earlier direct SQL one-step playback evidence retained as historical trigger evidence; fresh acceptance used CaseQueryService.advance.

P3-T9 report records local results:
- Backend/schema/database 133/133, 95.297s, no skips.
- Focused integration 1/1, 7.921s.
- Frontend typecheck; Vitest 28/28, 5.44s; build 182ms.
- Browser decision/reveal 3/3, active process restart 1/1, missed completion 1/1, completed restart/retry rejection 1/1.
- Fresh independent smoke/full preparation and playback.
- Full playback deliberately interrupted; recovered exact durable cursor 12,431 and resumed via production service to 115,790.
- Smoke queue SHA256: 0bab3c8050e6946030ab66d4cef88c67840fe5c365c95cddf5eeadee26837b85
- Full queue SHA256: 436083f27b684e131e5f836c4581a747dc88df53b47488f23507c91587427785
- Smoke three decisions/reveals and one completion audit; full one completion audit.
- Original snapshots/resources/frozen boundaries preserved per local report.
The reviewing chat inspected pushed code/tests/report and found no blocking P3-T9 issue. It did not independently rerun Windows tests or verify local Docker resources. Phase 3 is ready for PR review/closure, not already merged. Inspect live PR state before acting.

## Validation results and honest limitations
At 1%: 115,790 rows, 4,551 positive labels, 1,143 reviewed, 542 selected positives, 601 unnecessary reviews, 4,009 missed positives. Precision 47.4191%, recall 11.9095%.
At 2%: 2,299 reviewed, 869 positives found, 1,430 unnecessary reviews, 3,682 missed.
1% -> 2% adds 1,156 reviews, finds 327 additional positives, adds 829 unnecessary reviews; marginal precision about 28.29%.
These are retrospective DEVELOPMENT VALIDATION results; no production/final-test performance claim.
At 1%, hindsight daily capacity ceiling is 1,143 positives (25.115% recall): actual 542, same-budget ranking headroom 601, at least 3,408 positives outside queue even with perfect ranking.
Existing pipeline/metrics.py evaluate_capacity_ceiling computes this oracle after selection. It never becomes a label-informed ranking policy.
Limitations include masked-proxy dependence, temporal variation, identity-slice disparity, uncalibrated scores, eventual labels without known report dates, and no measured real financial savings.

## Remaining approved roadmap
Immediate: single Phase 3 PR/checks/review/merge.
Phase 4: policy lab, assumption-based cost scenarios, separate Razorpay Test Mode adapter.
Phase 5: frozen final evaluation once at assigned gate, final report/evaluation presentation, reproducible setup, README/architecture and five-minute demo.
Optional only after core: synthetic group investigation, drift panel, grounded LLM summary.
No final deadline/current open application round was established. Do not promise selection or invent completion percentages/hours.

## User concern and discussion
The user worries the project looks conventional and will not stand out; wants useful improvements, not merely more tests. They asked for research and assessment of Claude's eight proposals. This is discussion, NOT blanket authorization to implement all eight.
Our advice: engineering rigor alone is not the product story. Strengthen one coherent experience connecting review budget -> measured trade-off -> case evidence -> recorded human decision -> protected outcome -> recovery.
No claim these features are globally novel. Stripe Radar already has review/risk/related-payment functionality. Distinction should be execution and inspectable evidence, not invented uniqueness.
Claude's assertion that this project lost months was not accepted: ReviewBound repository work began late November; older unfinished-project history is different.

## Proposed Phase 4 improvements — NOT YET APPROVED TASKS
The F1-F8 identifiers below are Claude's discussion labels, not replacements for the roadmap's original F1-F14 feature IDs. Translate accepted ideas to unambiguous P4 task IDs only after Phase 3 closure and scope acceptance.

F1: Capacity-policy lab (highest priority, flagship).
- 0.5/1/2/5% capacities; rules vs frozen ML at equal daily capacity.
- Reviews, found positives, unnecessary reviews, missed positives, precision/recall.
- Marginal yield between capacity bands; actual observed curves, do not force diminishing returns.
- Add existing hindsight capacity ceiling to separate budget constraint from ranking headroom.
- Bind all values to exact validation artifacts, cohort, model, capacity, hashes and denominators; show existing uncertainty.
- Simulations do not change active frozen 1% replay.
- CRITICAL: completed-only does not itself allow selected-positive totals. Define an explicit analysis-release contract before building: e.g. a separately authorized offline benchmark report, or relevant selected cases already decided and explicitly revealed. Do not undo P3-T8 protection or expose case-level outcome filters.

F2: Amount-weighted outcomes (include within policy lab).
- "Amount on positive-label transactions", never actual loss/savings.
- Found+missed observed amount reconcile to total positive observed amount.
- Report missing amount count/coverage; do not silently impute missing as zero.
- Existing aggregate checkpoint has counts, not all needed amount summaries; verify available artifacts, then bounded inference/evaluation-only derivation if required, no model fitting.

F3: Minimal break-even scenarios (core roadmap supports scenarios; removal needs scope decision).
- Assumed review cost, unnecessary-review friction and effective prevention fraction.
- Amount-to-preventable-loss relationship is an assumption, not measured.
- Show when extra capacity wins under assumptions, sensitivity and impossible/no finite break-even cases (including >100%).
- Hand-worked arithmetic tests. Keep simple, no claimed money saved.
- Same currency as dataset USD unless explicit separate conversion assumptions.

F4: Evidence-backed walkthrough (high product value).
- Selected positive, selected negative/unnecessary review, unselected missed positive.
- Selected outcomes only after their committed decision+explicit reveal; completion never bypasses it.
- Facts, missingness, score, deterministic position/cutoff and grounded associations.
- No "wasted" judgment implying zero value or causal fraud claims.
- Missed rows do not automatically have recommendation-linked explanations. Current explanation preparation targets recommendations. A bounded inference-only, versioned explanation path for missed rows needs explicit scope, without weakening sealed snapshots or retraining.
- Cutoff comparison honors score/time/numeric-ID tie order.
- Representative example selection must be documented; not a substitute for aggregate evaluation.

F5: Narrow related-history evidence (conditional/deferred).
- Begin with existing card1 and complete (card1,addr1,P_emaildomain) aggregates.
- Missing identity CSV join does NOT mean no linkable history. Transaction keys govern history; zero prior matches differs from missing key.
- Do not link on any shared email domain/address as if same person.
- Label as matching masked attributes/proxy context, not verified customer/card or fraud ring.
- Strict TransactionDT < current time, exclude same-timestamp rows, no historical labels.
- Current FeatureReplay stores aggregates, not full historical row lists; earlier train history is not fully in validation snapshots. A row timeline is a real storage/query task, not a cheap UI addition.
- No feature/model change required for display-only existing evidence; any model change remains forbidden.

F6: Razorpay resilience timeline (first after Phase 3 merge).
- Prove real Test Mode webhook end to end, raw-byte signature, durable receipt, duplicate recognition, timeline.
- Complete invalid signature, concurrent duplicate, lost response/storage failure, delayed/out-of-order state correctness.
- "Late event evaluated; verified state preserved", not every late event must be applied.
- Keep Test Mode separate from benchmark scoring/accuracy.
- Distinguish real provider deliveries from locally crafted/replayed failure fixtures.
- No money actions/auto-blocking.
- Verify account-specific endpoint feasibility early; do not assume localhost or arbitrary tunnel accepted.

F7: Small historical stability section (lower priority).
- Existing daily precision/recall, sample/review/positive denominators, undefined handling.
- Label historical performance stability, not proof of live data/concept drift.
- Existing artifacts only; no new fits. Same analysis-release safeguards.

F8: Optional grounded case summary (last, after complete core).
- Input allowlisted case facts/missingness/contributions only; never labels or outcomes.
- Cite input fields; no tools/actions, causal/identity claims or speculation.
- Treat stored strings as untrusted, protect against prompt injection.
- Deterministic validation/fallback; evaluate faithfulness and usefulness, not merely presence of an LLM.
- No guarantee of accuracy or reviewer time savings without measurement.

Recommended proposed order:
Phase 3 PR/merge -> F6 real integration/resilience -> F1 marginal yield + ceiling -> F2 + minimal F3 -> F4 -> small F7 -> conditional aggregate F5 -> final proof/package -> optional F8.
This reorders work within Phase 4; it does not replace or rewrite the blueprint. Keep scope bounded; no unrelated agents, second loss class, new graph detector or retraining.
Synthetic evidence is acceptable when explicitly labeled and separate; it does not inherently reduce credibility. A synthetic graph is optional, not necessary for this core.

## Research sources used (recheck current provider docs before coding)
- Official brief: https://razorpay.com/buildathon/ — Track 02 one loss class, held-out precision/recall, honest false-positive cost, defense-only. No acceptance guarantee; current application deadline/round still unverified.
- https://razorpay.com/docs/webhooks/validate-test — raw body HMAC, event-ID duplicate handling, event ordering; public endpoint restrictions.
- https://docs.stripe.com/radar/transaction-reviews — review queues, human context.
- https://docs.stripe.com/radar/reviews/risk-insights — related-payment concepts; their verified provider fields are not equivalent to IEEE-CIS masked proxies.
- https://stripe.com/guides/primer-on-machine-learning-for-fraud-protection — model-vs-policy trade-offs and scenario reasoning.

## First action for the new account
Read this exact handoff from the docs branch, then current authority files from the implementation branch or current main as appropriate. Inspect newer commits/PR state. Summarize current status and accepted-vs-proposed scope. Do not implement unapproved proposals, repeat completed tasks, or ask the user to manually upload files before attempting the available GitHub connection/public repository reads.
Immediate unresolved action is Phase 3 PR closure; proposed next action is an owner-reviewed bounded Phase 4 specification with exact allowed files, acceptance criteria and release boundaries. Review implementation remains in this chat; local coding through VS Code Codex.
