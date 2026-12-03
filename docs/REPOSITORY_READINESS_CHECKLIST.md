# ReviewBound Repository Readiness Checklist

## 1. Purpose

This checklist records deferred repository-readiness work for ReviewBound. GitHub is the project's public résumé for the Razorpay AI Buildathon, so the repository must make the project understandable, credible, and reproducible to judges.

This work is deferred until P4-T9 passes, is committed, and Phase 4 is merged. It must not be included accidentally in the P4-T9-FIX commit unless the owner separately approves it. The repository and tracked documentation remain authoritative. Earlier phases must not be restarted.

Final-test labels remain closed unless separately authorized. CI must never use provider payments, live credentials, or Test Mode evidence as benchmark data. GitHub Actions must be legitimate; empty runs and meaningless activity must not be manufactured to increase run counts.

## 2. Start Gate

F10 and the separate fresh-checkout recovery evidence are recorded at candidate `469872e65eb6ec9e223e40ed4c943a92cbddcd66`. F11 real Razorpay Test Mode delivery remains unverified, so Phase 4 remains partial and the readiness boxes below remain unchecked until provider delivery, resilience evidence and review are complete.

- [ ] P4-T9 disposable PostgreSQL integration passes.
- [ ] Complete backend suite passes.
- [ ] Complete frontend suite passes.
- [ ] Production build passes.
- [ ] Investigator Playwright suite passes.
- [ ] Policy Lab desktop/mobile Playwright suite passes.
- [ ] Test Mode Playwright suite passes.
- [ ] P4-T6 reconstructed release verification passes.
- [ ] Replay and Test Mode isolation pass.
- [ ] P4-T9 independent review passes.
- [ ] P4-T9-FIX committed and pushed.
- [ ] Phase 4 PR reviewed and merged.

Repository-readiness implementation must not begin before this gate closes.

## 3. Workstream RR-T1 — README Redesign

- [ ] Strong project title and one-sentence value proposition.
- [ ] Explain the 1% review-budget problem immediately.
- [ ] Present only verified metrics.
- [ ] Highlight frozen 1% precision of 47.419%.
- [ ] Show improvement versus the historical amount rule.
- [ ] Separate development-validation evidence from closed final-test evidence.
- [ ] Add architecture and Investigator-workflow diagrams.
- [ ] Add Policy Lab and Test Mode isolation explanations.
- [ ] Add current screenshots and a short demo GIF or video.
- [ ] Add local setup, environment variables without secrets, API examples, repository structure, tests, CI, reproducibility, leakage protections, limitations, roadmap, acknowledgements, and team information.
- [ ] Add backend, frontend, and browser commands.
- [ ] Add CI, build, and license badges only after their targets are real and passing.

Planned README order:

1. Hero/value proposition
2. Demo
3. Verified results
4. Problem
5. Product workflow
6. Architecture
7. Investigator workspace
8. Policy Lab
9. Test Mode
10. Modeling methodology
11. Leakage protections
12. Setup
13. API
14. Tests and CI
15. Reproducibility
16. Limitations
17. Roadmap
18. Team

## 4. Workstream RR-T2 — Pull-Request CI

- [ ] Legitimate PR-triggered workflow.
- [ ] Python compile checks and backend unit tests.
- [ ] PostgreSQL service container and Alembic migrations.
- [ ] Lockfile-based frontend installation, typecheck, Vitest, and production build.
- [ ] `git diff --check`.
- [ ] Safe dependency caching.
- [ ] Pinned action versions and minimum permissions.
- [ ] No secrets exposed to forked pull requests.
- [ ] Concurrency cancellation for superseded PR runs.
- [ ] Judge-readable job names.

## 5. Workstream RR-T3 — Integration CI

- [ ] Disposable PostgreSQL integration database.
- [ ] Investigator workflow integration.
- [ ] Policy Lab API and scenario arithmetic integration.
- [ ] Replay isolation and Test Mode isolation.
- [ ] Lost-response recovery.
- [ ] Phase 4 integration gate.
- [ ] Reliable database cleanup without junction traversal.
- [ ] No provider network calls.

## 6. Workstream RR-T4 — Browser Acceptance CI

- [ ] Install pinned Playwright browsers.
- [ ] Investigator decision-before-reveal and lost-response recovery flows.
- [ ] Policy Lab desktop and mobile flows.
- [ ] Test Mode workspace flow.
- [ ] Upload screenshots, videos, and traces only on failure.
- [ ] Deterministic fixtures and practical timeouts.
- [ ] No live Razorpay operation.

## 7. Workstream RR-T5 — Artifact Integrity CI

- [ ] Decide through explicit review whether the safe aggregate `release.json` should be tracked.
- [ ] Validate reconstructed raw SHA-256 and canonical release digest.
- [ ] Validate release schema and actual provenance.
- [ ] Validate model identity metadata, selected-score digest, checkpoint semantic digest, 8 cells, 4 comparisons, and 6 marginals.
- [ ] Validate reviewed totals, intervals, and amount reconciliation.
- [ ] Reject row IDs, queue membership, arbitrary scores, final-test information, and provider/payment/Test Mode evidence.
- [ ] Document why complete IEEE-CIS rebuilding is not executed in public CI.

Authoritative reconstructed identities:

- Frozen model: `0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234`
- Selected-score digest: `4f601332e2a68c024177ca064c0a5f19f58d1f1040189f35d422df9a22d10822`
- Checkpoint semantic digest: `7b6dcfb934cf21865f897c4ce461bd5873217f6829bc0b09900c96e6b29e29d4`
- Reconstructed release canonical digest: `3d982c3b1886e1c70f190086bf61c910a676f5634af07780da70e90d5538d0d2`
- Reconstructed release raw SHA-256: `11c65905a087894386168fd78011f0a8145631a611f2bd55eed676cd9b155652`

Historical identities must remain documented separately and must not be rewritten.

## 8. Workstream RR-T6 — Security and Maintenance

- [ ] CodeQL or equivalent static analysis.
- [ ] Dependency review and Dependabot configuration.
- [ ] Secret-scanning safeguards.
- [ ] Minimal Actions permissions.
- [ ] Third-party actions pinned to trusted versions or immutable SHAs.
- [ ] npm audit and Python dependency review.
- [ ] Document false positives and accepted risks.
- [ ] Add `SECURITY.md` if appropriate.
- [ ] Verify `.env` and credentials remain ignored.
- [ ] Verify no historical secret exists in Git history before public promotion.

## 9. Workstream RR-T7 — Repository Presentation

- [ ] Architecture, data-boundary, and Investigator-workflow diagrams.
- [ ] Policy Lab comparison visual.
- [ ] Current desktop and mobile screenshots.
- [ ] Short demo video and judge-focused walkthrough.
- [ ] Sample API requests and responses.
- [ ] Test summary and reproducibility tables.
- [ ] Threat/leakage model.
- [ ] Repository navigation links.
- [ ] Consistent terminology and capitalization.
- [ ] Remove stale or contradictory documentation.
- [ ] Verify every README claim against tracked evidence.

## 10. Workstream RR-T8 — GitHub Repository Configuration

- [ ] PR, bug-report, and useful feature-request templates.
- [ ] CODEOWNERS if appropriate.
- [ ] `CONTRIBUTING.md`.
- [ ] LICENSE review.
- [ ] Branch-protection recommendation.
- [ ] Require passing CI before merge.
- [ ] Prevent force pushes to main.
- [ ] Configure repository description, topics, and social preview.
- [ ] Pin the most useful issue or discussion if applicable.

Do not change remote repository settings without explicit owner authorization.

## 11. Workstream RR-T9 — Release Candidate

- [ ] Define release version and notes.
- [ ] Reference the exact validated commit.
- [ ] Include verified metrics, README, demo, and architecture links.
- [ ] Attach only approved safe assets.
- [ ] Exclude raw IEEE-CIS data, secrets, and unsafe row-level artifacts.
- [ ] Document reconstructed artifact provenance.
- [ ] Run complete CI against the release commit.
- [ ] Create the GitHub release only after owner authorization.

## 12. Workstream RR-T10 — Judge-Style Audit

- [ ] Judge understands the project in 60 seconds.
- [ ] Main result and the 1% capacity rationale are immediately visible.
- [ ] Architecture and product flow are clear.
- [ ] Claims are backed by tests and evidence.
- [ ] Limitations and final-test closure are explicit.
- [ ] Screenshots are current and badges work.
- [ ] Local setup works from a clean checkout.
- [ ] Links, branches, generated files, and terminology are intentional.
- [ ] Independent final review is complete before submission.

## 13. Workstream RR-T11 — Premium Product Experience

The provisional [remaining delivery roadmap](REMAINING_DELIVERY_ROADMAP.md) places this work in M2/M4/M5 after M1 Phase 4 closure. This checklist retains the detailed acceptance criteria. The presentation requirement is five minutes; the demo fixture remains a focused, repeatable segment within it. PUX-T1 source review alone did not capture populated desktop/mobile screenshots, so its visual gate remains unchecked.

This is deferred work. Implementation is blocked until P4-T9 passes, is
committed, and Phase 4 is merged. Begin with a screenshot-based audit of the
existing UI. Existing features must be audited and refined rather than
unnecessarily rebuilt. Frozen model outputs, evaluation results, and final-test
boundaries remain untouched. Every live-looking element must come from stored
evidence. Work on one focused task at a time, with tests and independent review
before commit.

### Existing foundations to preserve

These are existing foundations to verify during the audit, not automatically
rebuild:

- [ ] Policy Lab precision/recall SVG chart.
- [ ] Four-capacity comparison.
- [ ] Scenario simulation.
- [ ] Decision-before-reveal.
- [ ] Model contribution evidence.
- [ ] Lost-response recovery.
- [ ] Investigator, Test Mode, and Policy Lab workspace separation.
- [ ] Desktop and mobile layouts.
- [ ] Historical and reconstructed provenance support.

### PUX-T1 — Screenshot-Based UI Audit

- [ ] Launch the application from a clean validated environment.
- [ ] Capture desktop screenshots of every workspace and major state.
- [ ] Capture mobile screenshots.
- [ ] Capture loading, empty, success, failure, and recovery states.
- [ ] Review visual hierarchy, spacing, typography, contrast, and consistency.
- [ ] Review navigation clarity.
- [ ] Review judge comprehension within 60 seconds.
- [ ] Produce a ranked gap list.
- [ ] Separate bugs, polish gaps, and new features.
- [ ] Do not implement changes during the audit.

### PUX-T2 — Product Foundation

- [ ] Define minimal design tokens for colours, typography, spacing, radii, shadows, and motion.
- [ ] Keep the token system small and practical.
- [ ] Create consistent page headers, cards, tables, status indicators, and buttons.
- [ ] Refine desktop navigation.
- [ ] Implement premium mobile navigation.
- [ ] Add clear workspace descriptions.
- [ ] Add account/source/environment context where relevant.
- [ ] Add keyboard-visible focus states.
- [ ] Add reduced-motion support.
- [ ] Preserve independent workspace request ownership.

### PUX-T3 — Policy Lab Executive Experience

Highest judge-facing priority.

- [ ] Refine the executive summary.
- [ ] Make the 1% result immediately visible.
- [ ] Show 47.419% frozen precision accurately.
- [ ] Show the rule-versus-model improvement.
- [ ] Refine the precision/recall chart across 0.5%, 1%, 2%, and 5%.
- [ ] Preserve confidence intervals.
- [ ] Preserve reviewed totals.
- [ ] Preserve FP-per-1,000 evidence.
- [ ] Preserve marginal review yield.
- [ ] Preserve ceiling/headroom and amount coverage.
- [ ] Make assumptions visibly illustrative.
- [ ] Add a limitations panel.
- [ ] Refine the provenance drawer.
- [ ] Consider a safe judge-summary export only after label-safety review.
- [ ] Never change frozen calculations for presentation.

### PUX-T4 — Investigator Core Journey

- [ ] Premium risk/disposition summary.
- [ ] Clear transaction identity, amount, time, and source.
- [ ] Evidence timeline.
- [ ] Decision-before-reveal as the central action.
- [ ] Clear model contribution presentation.
- [ ] Historical-rule comparison where evidence exists.
- [ ] Investigator notes.
- [ ] Decision and reveal state.
- [ ] Audit history.
- [ ] Lost-response and recovery presentation.
- [ ] Loading skeleton.
- [ ] Empty state.
- [ ] Sanitized failure state.
- [ ] Retry state.
- [ ] Mobile transaction-detail layout.
- [ ] Preserve label safety before reveal.

### PUX-T5 — Grounded AI Explanation

- [ ] Generate explanations only from actual model-contribution evidence.
- [ ] Separate model evidence from generated wording visually.
- [ ] Explain what increased risk.
- [ ] Explain what reduced risk.
- [ ] Identify the supporting contribution fields.
- [ ] Include a limitations/non-causality warning.
- [ ] Never fabricate transaction facts.
- [ ] Never expose outcome labels before reveal.
- [ ] Never convert correlation into a causal claim.
- [ ] Use a deterministic grounded explanation as the baseline.
- [ ] Treat an optional LLM wording layer as a separate reviewed task.
- [ ] If an LLM layer is considered, define schema-constrained input/output.
- [ ] Fail closed when evidence is missing.
- [ ] Test hallucination resistance and unsupported-claim rejection.
- [ ] No external AI dependency without explicit owner approval.

### PUX-T6 — Stored-Evidence Workflow Timeline

Build only from persisted events:

- [ ] Receipt.
- [ ] Validation.
- [ ] Deduplication.
- [ ] Risk scoring.
- [ ] Queue selection.
- [ ] Investigator decision.
- [ ] Outcome reveal.
- [ ] Audit.
- [ ] Recovery/retry.

Rules:

- [ ] Never display an event as completed unless stored evidence exists.
- [ ] Clearly distinguish pending, completed, failed, and unavailable states.
- [ ] Show timestamps only when recorded.
- [ ] Do not fake live provider activity.
- [ ] Preserve historical trigger/completion evidence.
- [ ] Test missing-event and out-of-order-event handling.

### PUX-T7 — Seeded Five-Minute Demo

- [ ] Deterministic demo fixture.
- [ ] No provider dependency.
- [ ] No final-test information.
- [ ] No live payment.
- [ ] One selected high-risk investigation.
- [ ] Grounded explanation.
- [ ] Decision-before-reveal.
- [ ] Outcome reveal.
- [ ] Recovery/audit evidence.
- [ ] Policy Lab 1% comparison.
- [ ] Test Mode boundary explanation.
- [ ] Scripted five-minute judge walkthrough.
- [ ] Repeatable from a clean checkout.
- [ ] Automated browser acceptance for the complete demo path.

### PUX-T8 — Accessibility and Responsive Quality

- [ ] Keyboard navigation.
- [ ] Visible focus.
- [ ] Semantic headings.
- [ ] Form labels and descriptions.
- [ ] Accessible chart labels.
- [ ] Contrast review.
- [ ] Screen-reader status announcements.
- [ ] Reduced-motion support.
- [ ] Desktop, tablet, and mobile validation.
- [ ] No horizontal overflow.
- [ ] Basic automated accessibility checks.
- [ ] Manual keyboard-flow review.

### PUX-T9 — Second-Tier Features

Implement only if higher-priority work is complete:

- [ ] Recent investigations.
- [ ] Basic search.
- [ ] Safe filters.
- [ ] Saved investigation state.
- [ ] Enhanced provenance drawer.
- [ ] Judge-summary export after label-safety review.
- [ ] Visual-regression screenshots.
- [ ] Additional skeleton states.

### Explicitly deferred or rejected

- [ ] Related/similar cases are deferred because of leakage and modelling risk.
- [ ] Live payment actions are excluded.
- [ ] Only genuine Test Mode payment evidence may be displayed.
- [ ] A large “complete design system” is deferred; use practical tokens.
- [ ] Exports containing labels or unsafe row-level evidence are prohibited.
- [ ] Fake real-time activity is prohibited.
- [ ] Features requiring final-test access are prohibited.
- [ ] UI changes must not alter model, policy, capacity, or benchmark results.

### Premium-track acceptance criteria

- [ ] Judge understands the product and main result within 60 seconds.
- [ ] Core five-minute demo works deterministically.
- [ ] All displayed explanations are grounded.
- [ ] Every workflow event has stored evidence.
- [ ] Loading, empty, error, and recovery states are polished.
- [ ] Desktop and mobile experiences pass.
- [ ] Accessibility checks pass.
- [ ] Existing backend, frontend, and browser suites remain green.
- [ ] Frozen results and final-test closure remain unchanged.
- [ ] Screenshots and README reflect the final UI.
- [ ] Independent judge-style review passes.

### Premium-track execution order

1. PUX-T1 UI audit.
2. PUX-T2 tokens/navigation.
3. PUX-T3 Policy Lab.
4. PUX-T4 Investigator.
5. PUX-T5 grounded explanation.
6. PUX-T6 workflow timeline.
7. PUX-T7 seeded demo.
8. PUX-T8 accessibility/responsive.
9. PUX-T9 optional second-tier features.
10. Update README, screenshots, and demo video.
11. Independent judge audit.

README screenshots and demo-video work must wait until the premium UI is
finalized.

## 14. GitHub Actions Integrity Rule

Do not create empty commits or meaningless workflows to inflate Action counts. Do not rerun successful workflows solely to manufacture activity. Legitimate runs may come from implementation commits, PR review corrections, release candidates, manual reproducibility verification, and scheduled security checks. Quality, clarity, and trustworthy green checks matter more than the number of runs.

## 15. Execution Order

Use the [remaining delivery roadmap](REMAINING_DELIVERY_ROADMAP.md) for current M1–M7 dependencies and status. The RR-T1–T11 sequence below is the preserved repository-readiness workstream order, not a claim that M1 durability or release publication has passed.

1. RR-T1 README information architecture and evidence audit.
2. RR-T2 pull-request CI.
3. RR-T3 integration CI.
4. RR-T4 browser CI.
5. RR-T5 artifact integrity.
6. RR-T6 security and maintenance.
7. RR-T7 visual presentation.
8. RR-T8 GitHub configuration proposal.
9. RR-T9 release candidate.
10. RR-T10 independent judge audit.
11. RR-T11 premium product experience, coordinated with the README redesign,
    GitHub Actions, browser CI, artifact integrity, screenshots/demo, and the
    release candidate.

Change this order only when a documented dependency requires it.

## 16. Cross-Account Continuation Instructions

- Read this checklist completely.
- Read `docs/PROGRESS.md` and `docs/PHASE_4_RESULTS.md`.
- Treat the repository and tracked documentation as authoritative.
- Do not restart completed phases.
- Resume from the first unchecked task whose prerequisites are satisfied.
- Work on one focused task at a time.
- Perform independent review before commit.
- Use one commit per task where practical and one repository-readiness PR unless a documented decision splits it.
- Tests define completion.
- Update this checklist after every completed task.
- Add new requirements to the relevant workstream with rationale.
- Never silently weaken an acceptance criterion.
- Preserve historical and reconstructed identities separately.
- Read RR-T11 completely before UI work.
- Resume from the first unchecked PUX task whose prerequisites pass.
- Update checkboxes and evidence after every task.
- Add newly discovered requirements with rationale.
- Never silently expand AI, provider, or label access.
- Repository documentation remains authoritative.

## 17. Completion Definition

Repository readiness is complete only when:

- [ ] Every applicable item is complete or explicitly deferred with rationale.
- [ ] All CI workflows are green.
- [ ] README claims are evidence-backed.
- [ ] Demo assets match the current UI.
- [ ] Clean-checkout setup is verified.
- [ ] No secrets or prohibited data are present.
- [ ] Final-test closure remains intact.
- [ ] Release candidate is independently reviewed.
- [ ] Owner approves submission readiness.
