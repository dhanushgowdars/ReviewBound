# ReviewBound — complete frontend implementation specification

**Status:** owner review draft · 4 December 2026

**Current state:** measured gaps against this specification are in [the T1 frontend audit](research/2026-12-23-t1-frontend-audit.md), 23 December 2026. The images in `docs/design-references/` were never added to the repository.

**Intended destination:** `docs/FRONTEND_SPEC.md` in the existing Windows ReviewBound repository.

**Project:** Razorpay AI Buildathon, Track 02 · AI Risk Manager.

**Existing local repository:** `<project folder>\ReviewBound`.

**Expected local branch:** `product/premium-experience` at the last reported HEAD `5e36dc2b479f8d6c44e318893624f6d4d1b904b4`; verify both before work.

**Important:** the Windows working tree has uncommitted M2 and subsequent frontend changes. GitHub at the baseline commit cannot show them.

---

## 0. How to use this specification

### 0.1 Authority and precedence

1. This document defines the accepted frontend product structure and design direction.
2. The owner's latest explicit instructions take precedence over this document.
3. Actual repository instructions, backend schemas, and observed local data remain authoritative for implementation facts.
4. The four approved images are visual references for style and proportion, not sources of product data or actions.
5. Treat API responses as the source for runtime values; treat documented fixed-release aggregates as a cross-check.
6. Never treat a sample number from a mockup as a valid API value.
7. Never treat a green frontend test as proof of a working populated run.
8. Do not treat this document as permission to inspect final-test labels, retrain, contact the provider, mutate an existing database, or publish anything.

### 0.2 Completion model

1. The owner wants one complete frontend implementation effort, not another open-ended planning cycle.
2. Implement the whole authorized frontend scope in one continuous Codex task.
3. Within that task, pass the ordered internal gates in Section 14.
4. Continue from one gate to the next without asking routine design questions.
5. A genuine missing artifact, absent replay, or unsafe database operation is a specific blocker, not an invitation to fabricate the interface.
6. If one gate is blocked, complete other independent authorized work and report the exact remaining dependency.
7. Leave all current and newly created work uncommitted for owner inspection.
8. Do not create one branch or pull request per page; that conflicts with the present dirty-branch preservation requirement.

### 0.3 Deliverable boundaries

1. Keep the React + TypeScript + Vite frontend.
2. Use existing backend endpoints when they supply the needed facts.
3. Add a small, tested, read-only replay-scoped summary endpoint only if the missing run totals cannot be supplied correctly otherwise.
4. Keep Policy Lab assumptions functionality available but make it subordinate to measured results.
5. Keep existing Test Mode human notes behavior.
6. Keep idempotent decision and reveal recovery behavior.
7. Do not create payment or order functionality for this task.
8. Do not add a fake recent-runs list.
9. Do not introduce a model inference page, generic analytics dashboard, or new optimization controls.

---

## 1. Product truth and demo thesis

### 1.1 Problem

1. Risk teams cannot manually inspect every transaction.
2. A fixed daily review budget means a policy must decide which transactions deserve human attention.
3. A model score alone does not complete a review workflow.
4. The investigator needs a queue, context, an explicit decision, an outcome boundary, and a durable record.

### 1.2 ReviewBound solution

1. A frozen ranking policy selects the top-ranked 1% of eligible transactions from each completed historical day.
2. A prepared historical replay exposes released cases from the persisted event stream.
3. An investigator inspects each selected case using permitted facts and grounded contributions when attached.
4. The investigator records `dismiss`, `investigate`, or `escalate`, with a required reason.
5. The recorded historical label remains locked until a decision is durably saved.
6. Reveal is separate and explicit.
7. The server persists playback position, decision receipts, reveal receipts, and audits.
8. A run summary explains what happened in that opened replay.
9. Policy Lab explains why the fixed policy was selected using development-validation evidence.
10. Razorpay Test Mode Evidence shows a separate verified provider-evidence path.

### 1.3 The measured retrospective result

1. The fixed release is `p4-t6-development-validation-v1` when verified by the local release API.
2. The development cohort covers relative days 102–140: 39 complete days and 115,790 eligible rows.
3. At 1% daily review capacity, both approaches review exactly 1,143 transactions.
4. Frozen LightGBM finds 542 labelled-positive transactions.
5. The historical amount rule finds 65 labelled-positive transactions.
6. The difference is 477 more labelled positives found at the same review capacity.
7. Frozen LightGBM yields 601 unnecessary reviews; the amount rule yields 1,078.
8. The difference is 477 fewer unnecessary reviews in the same retrospective cohort.
9. Model precision is 47.42%; model recall is 11.91% at this capacity.
10. These are development-validation observations, not final-test performance, avoided losses, production lift, or Razorpay-merchant results.
11. Read those values from the verified Policy Lab API at runtime; documented figures are acceptance cross-checks, not a fallback hard-coded UI dataset.

### 1.4 What the five-minute presentation must demonstrate

1. Start on Investigations.
2. Open or resume a real prepared run.
3. Show the fixed-budget queue and one real released case.
4. Explain the case's rank and selection reason.
5. Distinguish the uncalibrated ranking score from a probability.
6. Show supplied explanation contributions if present.
7. Choose a backend-supported action and enter a meaningful reason.
8. Save the decision and show its server-confirmed receipt.
9. Show that the recorded outcome remains locked until the save.
10. Explicitly reveal the recorded outcome.
11. Refresh and recover the saved decision, reveal, and replay cursor.
12. Show the opened run's truthful operational summary.
13. Show the concise 1% measured comparison in Policy Lab.
14. Close on the verified authorized-to-captured Test Mode receipts with a clear evidence boundary.

### 1.5 Evidence boundaries

1. Historical replay concerns IEEE-CIS data.
2. Policy Lab concerns a frozen retrospective development-validation cohort.
3. Test Mode concerns stored, signed Razorpay provider events.
4. None of these implies that the IEEE-CIS model was validated on Razorpay-native transactions.
5. A model score is uncalibrated and is not a fraud probability.
6. Dataset `TransactionAmt` is not a Razorpay INR charge.
7. A stored Test Mode receipt is not proof of observed financial savings.
8. An assumed prevention fraction in a scenario calculator is not a measured prevention rate.

---

## 2. Existing backend and frontend contracts to verify locally

### 2.1 Committed baseline and local difference

1. Public GitHub baseline: `github.com/dhanushgowdars/ReviewBound`, default branch `main` at the last inspected merge commit.
2. Committed API client: `web/src/api.ts` uses `/api` and typed responses.
3. Committed types: `web/src/types.ts` describes replay, case, workflow, missed cases, Policy Lab, and Test Mode evidence.
4. Committed views include `ReplayQueue`, `CasePanel`, `DecisionForm`, `OutcomePanel`, `PolicyLab`, and `TestModeView`.
5. The local dirty branch additionally contains the newer navigation, Run Summary, and styling work; inspect it rather than assuming the public baseline is current.
6. Preserve the untracked `Overview.tsx` and `Overview.test.tsx` reported earlier until their reusable logic and test dependencies are examined.

### 2.2 Replay API

1. `POST /api/replays` accepts a known `replay_id` and returns a saved replay reference; it is not a create-new-replay action.
2. `GET /api/replays/{replay_id}/events` returns paginated replay events.
3. `POST /api/replays/{replay_id}/advance` advances the expected cursor to a target cursor under server checks.
4. `POST /api/replays/{replay_id}/complete` explicitly completes an eligible run.
5. `GET /api/replays/{replay_id}/missed-cases` is the completed-period reconciliation route.
6. The committed API has no general `GET /replays` discovery listing.
7. The frontend cannot infer that a documented UUID still exists in the database currently serving the browser.
8. A `404` for an old smoke replay may mean a different database, expired fixture, or absent run; inspect actual configuration before diagnosing.

### 2.3 Replay fields

1. `replay_id`: durable identity.
2. `replay_key`: stored key; format for display, never assume it is user-facing by default.
3. `replay_kind`: smoke or full; label clearly when displaying a smoke demonstration.
4. `declared_start_day` and `declared_end_day`: historical relative-day interval.
5. `expected_day_count`: declared period size.
6. `expected_event_count`: playback denominator.
7. `expected_scored_row_count`: expected scored rows; do not confuse it with reviewed cases.
8. `intake_sealed`: durable preparation condition.
9. `playback_cursor`: authoritative persisted cursor.
10. `replay_state`: active/completed state as actually returned.
11. `context`: dataset/workspace boundary.
12. Completion receipt additionally includes `completed_at` and audit identity when explicitly completed.

### 2.4 Queue and case API

1. `GET /api/cases?replay_id=...&limit=...&offset=...` returns a released case page and total.
2. `GET /api/cases/{recommendation_id}?replay_id=...` returns selected case detail.
3. The list is paginated; page size is not the run-wide denominator.
4. A case contains `transaction_id`, event ordinal, transaction time, relative day, daily rank, daily capacity, selection reason, score, and score interpretation.
5. Case detail contains permitted facts and explicit missing-field names.
6. Case detail may contain a grounded model explanation with positive and negative contributions.
7. Case provenance is available for technical inspection.
8. A case is selected from a closed-day released queue; do not show a future case prematurely.
9. Do not call a raw anonymized feature a known real-world causal driver.

### 2.5 Case workflow API

1. `GET /api/cases/{id}/workflow-state?replay_id=...` returns saved decision and reveal metadata without leaking unrevealed label.
2. `GET /api/cases/{id}/revealed-outcome?replay_id=...` returns a previously revealed outcome only through the gated route.
3. `POST /api/cases/{id}/decisions` saves the chosen action and required reason with an `Idempotency-Key`.
4. `POST /api/cases/{id}/reveal` explicitly reveals with an `Idempotency-Key`.
5. Supported action values are `dismiss`, `investigate`, `escalate`.
6. The reference image's `Flag`, `Clear`, `Unsure` are illustrative and do not replace backend actions.
7. Save and reveal must preserve exact serialized request body and idempotency key across retries.
8. On uncertain network response, read authoritative server state before inviting an exact retry.
9. A stale request for case A must not update visible case B.
10. Switching replays must invalidate old pending requests and unowned responses.

### 2.6 Policy Lab API

1. `GET /api/evaluations/{release_id}` loads the verified fixed analysis.
2. `POST /api/policies/simulate` calculates assumption-based scenario arithmetic.
3. The release supplies cells at capacities `0.005`, `0.01`, `0.02`, and `0.05`.
4. Cells supply review count, TP, FP, FN, TN, precision, recall, false positives per 1,000, intervals, and amount coverage.
5. It also supplies adjacent-capacity marginals, paired comparisons, cohort metadata, provenance, and limitations.
6. The active investigator policy remains fixed at 1%; Policy Lab capacity selectors compare historical measurements only.
7. A `503` requires inspecting configured release path, local artifact availability, and backend logs without rebuilding or substituting the historical artifact.
8. A long methodology view is not required for the demo but remains available for audit.

### 2.7 Test Mode evidence API

1. `GET /api/test-mode/events` returns a paginated set of stored receipts.
2. `GET /api/test-mode/events/{receipt_id}` returns selected receipt, audit provenance, and human notes.
3. `POST /api/test-mode/events/{receipt_id}/notes` appends a human note with idempotency.
4. A receipt supplies event type, source, environment, verification/evidence status, processing state, provider state if known, receipt time, and technical references.
5. Existing recorded provider evidence contains authorized and captured signed receipts for one Test Mode payment.
6. Authorized was applied and captured was verified with no state change under the recorded reconciliation.
7. Never equate verified-no-change with unverified or failed delivery.
8. `provider_reference` is a technical reference and can be shortened visually with full value disclosed.
9. The frontend schema does not guarantee amount or payment method; omit absent values instead of copying the concept image's ₹1.

### 2.8 Required local verification before implementation

1. Read `AGENTS.md` and any nested frontend rules.
2. Read the relevant continuation handoff, roadmap, progress, Phase 4 results, and readiness checklist.
3. Inspect Git branch, HEAD, `git status --porcelain=v1 -uall`, staged diff, unstaged diff, and untracked source.
4. Verify which Vite instance serves the exact URL the owner opens (`4173` versus `4174`); do not assume an old process is current.
5. Verify API proxy routing for replay, Policy Lab, and evidence.
6. Verify read-only access to the database behind that API and the availability of a usable prepared run.
7. Verify the fixed release endpoint and the two persisted Test Mode receipts.
8. Record a baseline screenshot for each route before the main edits.
9. Avoid printing secrets, full raw payment payloads, or unneeded personal information.
10. Never confuse a local browser test fixture with the owner-facing database.

---

## 3. Visual reference interpretation

### 3.1 What to carry across all four images

1. Medium neutral-grey outer canvas, visible as a comfortable margin around the application.
2. One substantial inset rounded app frame with a fine, light outer rim.
3. A softer, slightly blue-grey workspace inside the frame.
4. Near-white cards with gentle elevation and soft corners.
5. Borders are delicate and legible, not thick outlines.
6. Shadows are diffuse and restrained; no floating glass effect.
7. Typography is regular and light in appearance, with hierarchy created by size and placement rather than boldness.
8. A blue logo/accent and a compact near-black active navigation pill.
9. Horizontal header navigation with generous but controlled whitespace.
10. Selected items use subtle pale blue backgrounds, not saturated full-card color.
11. Card grids use consistent alignment and proportion.
12. Tables use thin dividing rules and readable labels.
13. The page is information-dense enough to show a working product without becoming a technical document.
14. Technical hashes and IDs are subordinate to the user's next action.

### 3.2 What is illustrative and must not be copied

1. The reference's Overview is a style exemplar, not an approved main navigation page.
2. Example case names and queue statuses are not real replay records.
3. Example actions `Flag`, `Clear`, and `Unsure` do not match the existing decision contract.
4. An example dataset amount is not authoritative.
5. The reference's `₹1.00` payment cannot appear unless the verified frontend API supplies amount and currency.
6. Decorative dot patterns that resemble measured charts must not appear as evidence.
7. The mockup's placement of each panel is suggestive; adapt to the actual case-review sequence.
8. Do not use the concept's `Overview` label or `Test Mode` navigation label.
9. The screenshots' ‘Design concept’ footer is not product copy.

### 3.3 Approved navigation

1. `Investigations` is first, default, and visually primary.
2. `Run Summary` follows as the current run's operational record.
3. `Policy Lab` follows as development-validation support.
4. `Evidence` is last as separate provider proof.
5. The current route is announced semantically with an active state, not only color.
6. On reload, the app returns to a sensible route and recovers a known replay if valid.
7. Nav text fits in a single line at desktop widths without five oversized equal-width buttons.
8. Active pill wraps its label compactly; it must not consume a quarter of the header.
9. Mobile navigation is horizontal scroll with visible affordance or a compact accessible menu.
10. No sidebar, no secondary Overview route in the primary bar.

---

## 4. Design tokens and measurable visual rules

### 4.1 Token calibration rule

1. Start with these candidate values, then compare actual rendered screenshots to the references.
2. The references, not a guessed hexadecimal value, determine final visual acceptance.
3. Record any adjusted values once in shared tokens, not in page-specific overrides.
4. No hard-coded random blues or one-off font sizes scattered throughout components.
5. Check contrast on the actual final surfaces, including pale blue selected cards.

### 4.2 Suggested palette

| Token | Starting value | Use |
| --- | --- | --- |
| `--canvas` | `#AEB2BA` | Outer visible grey field; tune against reference. |
| `--frame` | `#F2F4F8` | Rounded main application frame. |
| `--workspace` | `#F0F3F8` | Soft cool-grey internal content field. |
| `--card` | `#FBFCFE` | Near-white raised surfaces. |
| `--card-selected` | `#E6EFFD` | Selected queue item and restrained emphasis. |
| `--text` | `#17202C` | Primary readable content. |
| `--text-secondary` | `#4D5868` | Description and metadata, after contrast check. |
| `--text-tertiary` | `#626C7A` | Small labels, after contrast check. |
| `--line` | `#D9DEE6` | Dividers and quiet borders. |
| `--blue` | `#4F84F3` | Selection, meaningful data bars, links, and focus. |
| `--blue-ink` | `#17418A` | Text on pale-blue backgrounds. |
| `--pill` | `#171A20` | Active top navigation. |
| `--success` | `#257D4A` | Verified success status, accompanied by words. |
| `--warning` | `#8A5A17` | Warning state, accompanied by words. |
| `--error` | `#A22B2B` | Error state, accompanied by words. |

### 4.3 Type scale

1. Use a single accessible sans-serif family such as Inter or a matched local/system alternative after visual comparison.
2. The logo wordmark is approximately 22–24px at desktop with weight 400–500.
3. Top navigation is approximately 15–16px with weight 400–500.
4. Primary page heading is approximately 34–40px, regular weight, line-height near 1.15.
5. Main card heading is approximately 24–28px, regular weight.
6. Secondary card heading is approximately 19–22px, regular weight.
7. Primary metric numeral can be 36–48px when it is truly central, regular or medium weight.
8. Default body text is 15–16px; do not go below 14px.
9. Table body and interactive labels are at least 14px.
10. Small metadata and eyebrow text may be 12–13px only where legible and nonessential to a decision.
11. Footnotes and disclaimers remain legible; do not reduce them to 10px to fit a card.
12. Use weight 400–500 for most text; use 600 sparingly for a metric or important action.
13. Use tabular numerals for aligned metrics and tables.
14. Use `font-feature-settings` or `font-variant-numeric: tabular-nums` only where the font supports it.
15. Avoid ALL CAPS for long metadata strings.
16. Do not convey hierarchy by low opacity alone.
17. Contrast target is at least WCAG AA for normal text on each final surface.

### 4.4 Geometry

1. Viewport outer padding is about 32–48px at a 1536px desktop; tighten below 1200px.
2. Frame border radius starts around 26–30px.
3. Frame border is a 1px near-white rim.
4. Header height starts around 74–84px; it must not require an extra vertical gap before the content.
5. Main content horizontal inset starts around 36–44px at desktop.
6. Content maximum width is generous (approximately 1440px); prevent the narrow center strip seen in failed screenshots.
7. Standard card radius starts around 16–18px.
8. Control radius starts around 10–12px.
9. Compact pill radius is effectively circular.
10. Card padding starts around 24–28px desktop and 16–20px mobile.
11. Grid gap starts around 16–20px.
12. Distances between major page bands start around 20–28px.
13. Thin dividers are 1px; avoid stacked double borders.
14. Standard input and button heights are at least 40px desktop and 44px mobile.
15. Secondary buttons should not overpower the case-review action.

### 4.5 Spacing scale

1. Define a 4px-based spacing scale with 4, 8, 12, 16, 20, 24, 32, 40, and 48px steps.
2. Use 8px between a section title and its short subtitle.
3. Use 12–16px between related controls.
4. Use 16–20px between rows of small facts.
5. Use 20–24px between title area and card content.
6. Use 24–32px between separate page sections.
7. Avoid arbitrary 100px empty spacers.
8. Avoid fixed heights that stretch a two-item receipt list to the bottom of the viewport.
9. Do not force both grid columns to match the tallest technical-content card.

### 4.6 Motion, bars, and icons

1. Use motion only to clarify selection, loading, and disclosure transitions.
2. Respect reduced-motion settings.
3. Keep progress bars thin, labeled, and derived from authoritative counts.
4. A bar comparing 542 and 65 uses a zero baseline and consistent scale.
5. Do not use decorative dot clusters as a substitute for metrics.
6. If a line icon set is used, keep stroke weight and size consistent.
7. Do not use emoji as icons.
8. Prefer the existing approved logo asset; do not replace it with plain `RB` letters.
9. Avoid gradients, glow, glass effects, neon, and large dark backgrounds.
10. Pale blue is allowed for occasional emphasis, not as the default surface of every card.

### 4.7 Responsive breakpoints and behavior

1. At 1440px desktop, show the full horizontal navigation and working grid.
2. At approximately 1100–1250px, allow the case workspace to become two columns with decision below or beside case detail as appropriate.
3. At approximately 760px, switch major content to one column.
4. At 390×844, never create page-level horizontal overflow.
5. On mobile, stack Investigations as run status → queue → case → decision → locked/revealed outcome.
6. Use contained scrolling only for wide data tables; do not shrink table text below readable size.
7. Keep actions reachable with normal vertical scrolling.
8. Do not use a mobile fixed action bar that covers content or keyboard focus.
9. Use responsive widths based on available space rather than viewport-specific absolute positions.
10. Test at 390px, a medium tablet width, and a wide desktop width if time permits.

---

## 5. Shared component inventory

### 5.1 Application shell

1. `AppFrame`: one rounded inset frame with semantic content landmarks.
2. `AppHeader`: logo/wordmark, primary nav, page context badge when meaningful.
3. `PrimaryNav`: four route targets, compact active state, keyboard accessible.
4. `WorkspaceHeader`: title, one-sentence context, one relevant action or selector.
5. `ContentGrid`: responsive layout primitives without hard-coded page-specific widths.
6. `DataBoundary`: visible distinction among historical replay, development validation, and provider Test Mode.
7. `RouteErrorBoundary`: clear recovery path rather than a blank area.

### 5.2 Reusable UI primitives

1. `Card`: flat content surface; avoid nesting cards three levels deep.
2. `EmphasisCard`: occasional pale-blue panel for a relevant decision or result.
3. `Badge`: short semantic status text plus color.
4. `Button`: primary, secondary, text, and danger variants with consistent focus/disabled states.
5. `TextInput`: accessible label, validation, and help text.
6. `Textarea`: real decision reason and notes.
7. `Progress`: labeled numerator and denominator, never progress without units.
8. `Disclosure`: native semantics or equivalent accessible controlled behavior.
9. `DataTable`: responsive contained scrolling and proper header associations.
10. `EmptyState`: relevant next action, not a wall of explanations.
11. `UnavailableState`: honest dependency and retry action when appropriate.
12. `LoadingSkeleton`: quiet representation without fake case content.
13. `Timeline`: actual ordered events and timestamps; never fabricated activity.
14. `CaseRow`: selected/focus/review state with genuine data.
15. `MetricPair`: source-labeled numerator and label, not an unlabeled KPI tile.

### 5.3 Interaction standards

1. Focus outline is at least 2px and visibly offset.
2. Active nav uses `aria-current="page"` or equivalent.
3. Selection in a queue uses a semantic button and visible pressed/current state.
4. Tabs expose `tablist`, `tab`, `tabpanel`, keyboard navigation, and selected state where custom tabs are used.
5. Native details/disclosure controls expose expanded state to assistive technology.
6. Form errors are programmatically associated with the field.
7. Busy actions disable duplicate submission without hiding uncertain-response recovery.
8. Async state announcements are concise and relevant.
9. Color is not the sole carrier of success or failure.
10. Tables can be scanned by keyboard and screen reader.

---

## 6. Information architecture and routing

### 6.1 Primary routes

1. Default/root route opens Investigations.
2. `Investigations` is always reachable by logo or first nav item.
3. `Run Summary` is tied to the currently opened replay, not a global evaluation.
4. `Policy Lab` is independent of an opened replay and uses a fixed release.
5. `Evidence` is independent of the historical run and uses the trusted Test Mode scope.
6. Switching pages should not discard a loaded replay ID or pending idempotency attempt.
7. A browser refresh should preserve route intent where routing already supports it.
8. Do not introduce route navigation that silently resets in-progress decisions.

### 6.2 Page-level secondary navigation

1. Investigations has one task sequence, not a dashboard of many unrelated tabs.
2. Use case disclosures for secondary facts rather than tabbing away from the decision.
3. Run Summary may group `Progress` and `Completion` if necessary, but keep it small.
4. Policy Lab contains `Summary`, `Evaluation details`, `Scenarios`, `Methodology`.
5. `Scenarios` is present for existing functionality but excluded from default view and five-minute demo.
6. Methodology technical provenance is closed on first load.
7. Evidence has a receipt selection and one technical disclosure; no extra provider-action page.

### 6.3 Data-source badges

1. Investigations: `Prepared historical replay · IEEE-CIS`.
2. Run Summary: `Current prepared run` plus actual run kind/state.
3. Policy Lab: `Development validation`.
4. Evidence: `Razorpay Test Mode evidence` and server-provided evidence-source boundary.
5. A badge must describe data provenance, not imply live production fraud detection.

---

## 7. Investigations — product centerpiece

### 7.1 Purpose and user questions

1. `Which released case should I inspect next?`
2. `Why did this fixed-capacity policy select the case?`
3. `What permitted evidence is available?`
4. `What action do I take, and why?`
5. `Is my action saved?`
6. `What did the historical label show after I committed?`
7. `Will the same state still be here after refresh?`

### 7.2 Entry state before a run opens

1. Keep the full branded frame and normal nav.
2. Title the page `Investigations`, not merely `Open a prepared replay`.
3. A primary near-white card explains the fixed-review-budget task in one or two sentences.
4. A known ID field and `Open prepared run` action share the same card.
5. If local storage contains a last ID, validate it against the current API before calling it resumable.
6. If valid, present `Continue prepared run` as the leading action.
7. If the ID returns 404, retain the text and show a precise unavailable message with an edit path.
8. If the API is down, distinguish connectivity failure from unknown ID.
9. No fabricated list of recent runs or dummy cases.
10. No huge empty workspace under a small form.
11. A short `How review works` strip can show `Queue → Decide → Reveal → Resume` without claiming the run is populated.
12. Do not auto-advance playback when opening a run.

### 7.3 Loaded header and run strip

1. Page header reads `Investigations`.
2. Subtitle: prepared historical review at fixed daily capacity.
3. Context badge identifies IEEE-CIS history; do not use Razorpay branding as the model's dataset label.
4. Show relative-day period from the replay response.
5. Show run state from the replay response.
6. Show persisted `playback_cursor / expected_event_count` as **playback progress**, not percentage of cases reviewed.
7. Show released-queue total from the list endpoint when available.
8. Do not call a released-case count the number of reviewed cases.
9. If a fixed 1% label comes from the frozen policy documented in code, keep the wording clear; don't present selectable capacities here.
10. Put `Change run` in a quiet location, never a main bright action.

### 7.4 Desktop working layout

1. Left queue column starts around 25–28% width.
2. Centre case column starts around 36–42% width.
3. Right decision column starts around 28–33% width.
4. Adjust proportions to keep the real reason field and permitted facts readable.
5. Avoid matching heights when one column is much longer than another.
6. Avoid a 700px high empty left card with two rows.
7. Keep a visible action area near the top of the right column.
8. Outcome appears below the decision within the same column or a coordinated adjacent card.
9. Run progress can occupy a compact strip above the three columns.
10. Background behind cards remains the soft workspace grey.

### 7.5 Released queue

1. Title is `Review queue` or `Released cases`.
2. Display `total` from the current replay's case page.
3. List a stable identity: transaction number or appropriate case reference from API.
4. Show relative day and daily rank/capacity when available.
5. Show reviewed/pending only when authoritative workflow state has been queried for that row or delivered by a new server-backed aggregate.
6. Unknown state must not be shown as `Pending` by assumption.
7. The selected case has a pale-blue background and clear focus ring.
8. `Review next released case` chooses the next available released item under explicit rules, without advancing playback.
9. If review status is not available for every row, `Next case` navigates sequentially; do not claim it skips decided cases.
10. Pagination preserves the current selected case and query ownership.
11. Previous and next controls never silently change a decision.
12. Keyboard Up/Down queue selection works where existing behavior supports it.
13. The empty queue explains closed-day release and shows the appropriate run control, not a fake transaction.
14. A list error retains the previous selected case only if its replay identity remains valid; avoid mixed replay states.

### 7.6 Case identity and selection reason

1. Show transaction ID from the selected case.
2. Show relative day and event ordinal distinctly.
3. Show daily rank out of daily capacity.
4. Show `selection_reason` from the API with concise explanation around it, not rewritten as causal proof.
5. Show `risk_score` as `Uncalibrated ranking score` with enough precision to distinguish cases.
6. Never append a percent sign to raw score unless an authoritative score format explicitly requires it.
7. Never call score a likelihood or predicted fraud rate.
8. Dataset amount uses the dataset's own unit and may be missing.
9. Do not substitute zero for missing amount.
10. Show a small explanation that the score determined ordering within the day's fixed slots.

### 7.7 Case facts and explanation

1. Primary facts should answer an investigator's initial scan without burying the decision.
2. Show TransactionAmt, ProductCD, and permitted card/address/email-domain attributes only when present.
3. Masked/anonymized attributes keep their neutral names; do not invent bank or geography semantics.
4. Indicate missing values explicitly.
5. Keep the full permitted-fact grid in `Additional case evidence` if it would crowd the first viewport.
6. If explanation is null, say `Feature contributions unavailable for this case` and leave no decorative chart.
7. If attached explanation exists, show signed positive and negative contributions with supplied display names.
8. Preserve the actual sign and magnitude of each contribution.
9. Do not convert contribution magnitude into a probability or causal reason.
10. `Why selected` should connect daily rank/capacity to inclusion, not claim that one feature caused a fraud label.
11. Put explanation versions and provenance digests in a closed technical disclosure.

### 7.8 Decision form

1. Label the panel `Your decision`.
2. Present only `Dismiss`, `Investigate`, `Escalate` as radio or segmented actions.
3. Require a nonblank reason and show a concise validation message.
4. Support useful reason text length without a giant default textarea.
5. The primary action is `Save decision` until a decision exists.
6. While saving, show `Saving decision…` and prevent duplicate submission.
7. A successful save replaces the form with a server-confirmed action/reason/receipt summary.
8. Keep technical decision and audit IDs behind details.
9. A timed-out save is `result unknown`, not `save failed`.
10. Recover workflow state before allowing the exact idempotent retry.
11. A new idempotency key must never be created for a retry of the same unknown attempt.
12. Do not allow another case's response to fill this case's panel.

### 7.9 Outcome boundary

1. Before the save, show a locked outcome area with a clear one-sentence reason.
2. After save, show an enabled `Reveal recorded outcome` action.
3. Do not reveal automatically on save.
4. After reveal, show the historical outcome and server reveal receipt.
5. A revealed label is historical ground truth for the replay, not a future fraud judgment.
6. Retry an uncertain reveal using the original serialized request and key after server-state check.
7. On refresh, fetch workflow state and gated outcome only if it was already revealed.
8. Do not let a delayed outcome response from another selected case contaminate the current case.

### 7.10 Playback controls

1. Name the area `Run controls` or `Playback controls`.
2. Keep it visually subordinate to case review.
3. Explain that playback advances one event and cases appear only after a day is closed.
4. The control uses the current server cursor as an expected value.
5. A conflicting or lost response recovers cursor from the server before another advancement.
6. Do not directly update the cursor in the browser or database.
7. Do not label advancing one event `Review next case`.
8. Do not force a judge to click thousands of times to reach a case; prepare a genuine replay at a useful cursor using established backend workflows if that setup is authorized.
9. Do not fabricate a shortcut that bypasses the backend's release and audit rules.

### 7.11 Run state variations

1. No ID: entry state with a useful explanation and input.
2. Known ID validating: honest loading state.
3. ID not found: localized error with retry/edit input.
4. Backend offline: connection error with provider-independent explanation.
5. Replay open, no released cases: closed-day explanation and playback controls.
6. Replay open, released cases, none selected: focused `Review next released case` action.
7. Case selected, workflow loading: detail visible, decision safely withheld until workflow state is known.
8. Case selected, no decision: reasoned decision form; outcome locked.
9. Decision response uncertain: authoritative recovery action; do not re-enable ordinary save.
10. Decision saved, outcome hidden: reveal action visible.
11. Reveal response uncertain: authoritative recovery action.
12. Outcome revealed: label and receipt visible.
13. Replay completed: no more advancement; show completed state and Run Summary link.
14. Queue page error: preserve honest state and retry.
15. Case detail error: show localized retry; do not display stale facts under another ID.

### 7.12 Investigations acceptance

1. The entry view is visually intentional without a run.
2. A usable prepared run opens against the exact presentation API.
3. A real closed-day queue is shown.
4. Clicking a case does not advance the cursor.
5. A selected case shows real rank, selection reason, score, and allowed facts.
6. No metric is invented when absent.
7. Decision choices match backend enum.
8. Reason is required.
9. Outcome is gated before save.
10. Save returns a durable receipt.
11. Reveal is explicit and returns the recorded label.
12. Refresh recovers replay cursor, decision, and reveal.
13. Lost responses are recovered without duplicate mutations.
14. Keyboard-only completion works.
15. Mobile completion works without horizontal overflow.
16. Populated desktop screenshot looks like the reference family, not the old admin UI.

---

## 8. Run Summary — concise operational record

### 8.1 Purpose

1. Answer `What happened in the run I opened?`.
2. Demonstrate durability and saved investigation work.
3. Provide a clear path back to the next case.
4. Do not turn into a second Policy Lab.

### 8.2 State before a run is open

1. Use the same app shell.
2. Show a compact `Open a prepared run to see its summary` state.
3. Include a working `Go to Investigations` action.
4. Do not fill the rest of a tall page with a blank panel.
5. Do not show an aggregate copied from Policy Lab as a placeholder.

### 8.3 Active run view

1. Show replay identity in a human-readable short form and a technical copy option if needed.
2. Show active state and historical period.
3. Show persisted playback position and expected event count with the correct unit `events`.
4. Show released-case total when supplied by the case page for the opened replay.
5. Show reviewed cases only when backed by server-scoped decision counts.
6. Show revealed outcomes only when backed by server-scoped reveal counts.
7. If totals are unavailable, say so without substituting zeros.
8. Provide one prominent `Continue reviewing` action.
9. Do not show 47.42% precision or 11.91% recall here.
10. Do not infer progress through cases from progress through replay events.

### 8.4 Completed run view

1. Show `Completed` based on authoritative replay state.
2. Show completed-at timestamp from the receipt when available.
3. Show completion audit behind a technical disclosure.
4. Show existing missed-case reconciliation only after completion permits it.
5. Keep incomplete selected-case handling and reconciliation semantics faithful to the backend.
6. Do not expose restricted outcomes before the existing gate.
7. Show `Back to Investigations` or a closeout action relevant to completed status.

### 8.5 Optional read-only aggregate contract

1. Determine whether existing endpoints already supply true run-wide decision/reveal counts.
2. If not, add one read-only, replay-scoped endpoint after reviewing schema and label-leak boundaries.
3. The endpoint must return counts derived on the server from persisted records, not from a browser page.
4. Minimum useful fields: replay ID, relevant run state, selected/released count as defined, decisions recorded, outcomes revealed.
5. Define `cases reviewed` explicitly; if it means decisions recorded, name it accordingly.
6. The endpoint must not include unrevealed labels or hidden aggregate positives.
7. Test count correctness with decisions saved and reveals withheld.
8. Test count correctness after reveals.
9. Test replay scoping across two runs.
10. Test restart consistency.
11. Do not add a mutation to make a dashboard field easy.

### 8.6 Run Summary acceptance

1. No-run state offers a clear route to open one.
2. Active state reflects the current opened run.
3. Durable cursor uses correct denominator and unit.
4. Any displayed decision/reveal totals match server persistence.
5. A decision saved without reveal increments only the appropriate count.
6. Refresh preserves totals and state.
7. Completed state shows gated reconciliation when available.
8. No global model metrics appear.

---

## 9. Policy Lab — why the policy was chosen

### 9.1 Role

1. This is proof supporting Investigations, not the home screen.
2. Show verified development-validation results from a fixed release.
3. Keep uncertainty and methodology accessible without drowning the default view.
4. Separate measured results from assumed calculator arithmetic.

### 9.2 Summary tab

1. The Summary tab is the default.
2. The leading card states `At the same 1,143 daily review slots`.
3. Two properly scaled horizontal bars show model 542 and amount rule 65 labelled positives found.
4. The primary insight is `477 additional labelled positives found at the same capacity`.
5. A secondary line states `477 fewer unnecessary reviews`.
6. A compact companion card may show 47.42% model precision and 11.91% model recall.
7. All headline metrics say `Development validation` nearby.
8. Explain that the policy selects the highest-ranked 1% from each completed day.
9. Link to Evaluation details for four-capacity and uncertainty evidence.
10. Do not show calculator or a hypothetical money number on this tab.
11. Do not use decorative dots or a second generic overview of the same metrics.
12. The first desktop viewport at 1440×900 should convey the whole reason for the policy.

### 9.3 Evaluation details tab

1. Begin with a short comparison at the selected approved capacity.
2. The selected capacity must be one of 0.5%, 1%, 2%, or 5%.
3. Make the equal-review count explicit for both approaches.
4. Show precision, recall, and false-positive burden in readable table text.
5. Label point differences in percentage points where appropriate.
6. Show TP, FP, FN, TN in `Detailed counts` disclosure.
7. Show confidence/uncertainty intervals in `Uncertainty` disclosure.
8. Show amount coverage in `Known amount coverage` disclosure.
9. Show four-capacity comparison in its own `Across capacities` section.
10. Use an accurate chart with readable axes and a direct legend, or a compact exact table; avoid both duplicating the same point values without purpose.
11. Show adjacent-capacity marginal yield in its own closed section.
12. Keep extensive numbers out of the default open state.
13. Preserve exact values behind details for audit.
14. Never plot undefined points as zero.
15. Selection of a Policy Lab capacity must not change the active investigator queue.

### 9.4 Scenarios tab

1. Preserve the existing scenario capability and tests.
2. Keep Scenarios out of the five-minute primary path.
3. Title the tab `Scenarios` and label the content `Illustrative assumptions`.
4. Show user-editable review cost, false-positive friction, and effective prevention fraction.
5. A calculation runs only after explicit submit.
6. A returned result is derived from measured review counts plus user-chosen assumptions.
7. `13,956.02 dataset USD` in a prior screenshot was a hypothetical calculation, not observed saved money.
8. Never label it realized savings, prevented fraud, or merchant revenue.
9. Prefer a small result panel to a giant financial KPI.
10. Put exact formula terms, threshold fractions, and amount coverage in a closed calculation disclosure.
11. Format human-facing thresholds to two decimals while preserving exact values in technical detail.
12. Preserve input state when changing Policy Lab tabs.
13. A user changing inputs invalidates stale previous results.
14. Values remain dataset USD units, not INR.
15. Missing amounts are never imputed as zero.

### 9.5 Methodology tab

1. Begin with a short human-readable explanation of the comparison.
2. State the cohort: 39 complete relative days 102–140.
3. State 115,790 eligible rows; 4,551 positive labels and 111,239 negative labels.
4. State equal daily review capacity for both rankers.
5. State model is frozen LightGBM with 626 iterations.
6. State score is uncalibrated.
7. State result is development validation, not held-out final-test performance.
8. State monetary amounts are associated dataset amounts, not observed loss or savings.
9. Show release identifier and digest in a concise copyable technical row.
10. Put all code/input/source/model/preprocessor hashes in closed `Technical provenance`.
11. Put bootstrap seed/draw details in closed `Uncertainty method`.
12. Put full limitations in a readable disclosure; do not wash them out as pale footnotes.
13. Do not open the provenance disclosure by default.
14. Avoid dumping a multi-screen report into a single always-open card.

### 9.6 Policy Lab states

1. Release loading: labeled skeleton, no dummy metrics.
2. Release unavailable (`503`): localized unavailable state and retry; do not hard-code the documented values as data.
3. Wrong release ID (`404`): explain that the configured release is unavailable.
4. Release loaded: Summary opens with measured numbers from API.
5. Capacity selection: updates only evaluation details.
6. Scenario loading: leave entered assumptions visible.
7. Scenario response mismatch: reject stale or incompatible response.
8. Scenario unavailable: preserve inputs and show retry.
9. Provenance disclosures closed initially.

### 9.7 Policy Lab acceptance

1. The verified fixed release loads from the actual API on the presentation URL.
2. 1% results match documented aggregate cross-checks.
3. Summary communicates the policy case within one desktop viewport.
4. Four capacities remain readable.
5. Detailed counts and intervals retain exact meaning.
6. Scenarios are visibly assumed, not measured financial outcomes.
7. Tab switches preserve scenario inputs.
8. No final-test claims.
9. All text and data labels meet contrast and size rules.

---

## 10. Evidence — separate Razorpay Test Mode proof

### 10.1 Page opening

1. Navigation label is `Evidence`.
2. Page heading is `Razorpay Test Mode evidence`.
3. One small scope badge shows configured Test Mode source when API supplies it.
4. The leading fact is verified stored receipts, with a count from the API.
5. Show provider state only when supplied and qualified by its source.
6. Show a short boundary statement: provider Test Mode evidence is separate from historical model evaluation.
7. Do not imply that provider evidence means the model works on Razorpay-native transaction fields.
8. Do not call it a production/live payment.

### 10.2 Receipt story

1. Show receipts as selectable rows rather than three redundant summary cards.
2. Default to a sensible receipt selection once page data loads.
3. A compact event timeline can show authorized then captured when the received events support that order.
4. Timeline order uses timestamps and event relationships from stored records.
5. Show `Verified applied` and `Verified no change` as distinct successes where reported.
6. `No change` means the reducer did not need to change the captured state, not that the receipt lacked verification.
7. Show selected event type, environment, processing state, receipt time, and provider state.
8. Do not reprint the same status in three equally prominent cards.
9. Keep the left receipt pane height natural, not stretched to match long audit details.

### 10.3 Receipt detail and notes

1. Technical event digest and provider reference live in a closed disclosure.
2. Full audit provenance is available after expansion.
3. Technical strings wrap or scroll within their own container, never overflow the page.
4. Human notes display their stored text and audit identity.
5. Append note uses existing idempotent backend route.
6. A lost note response preserves the exact attempt for safe retry.
7. Note textarea is only as tall as useful for a brief analyst observation.
8. Do not put an empty giant textarea above the evidence story.
9. Refresh evidence reloads the trusted scope without mutating provider state.

### 10.4 Source limits

1. Show payment amount only if a verified frontend response contains amount and currency.
2. Show payment method only if the verified frontend response contains method.
3. Do not hard-code the concept image's `₹1.00` from a previous test conversation.
4. If provider state is null, say `Not verified` rather than guessing captured.
5. If the source is `local_fixture`, label it a trusted fixture and not real provider delivery.
6. If the source is `provider_test_mode`, preserve the existing scope distinction.
7. No real provider calls are needed to display persisted receipts.

### 10.5 Evidence acceptance

1. Stored provider receipts load from actual API.
2. Selected receipt detail loads and is in sync with selection.
3. Authorized/captured order is truthful.
4. Status values are explained in readable words.
5. Notes work without duplicate append.
6. No unsupported amount or payment-method claim.
7. Evidence boundary is visible in first viewport.
8. Technical identifiers are accessible without dominating the page.

---

## 11. Local integration and data readiness

### 11.1 Determine the presentation target

1. Identify the frontend process that actually serves the owner's Chrome URL.
2. Verify its working directory points to the current dirty Windows repository.
3. Verify its Vite proxy routes for `/api/replays`, `/api/cases`, `/api/evaluations`, and `/api/test-mode`.
4. Identify the backend process and configured database behind those routes.
5. Do not stop or replace existing preserved processes as a shortcut.
6. If a separate process must be launched, isolate its port and clearly report the new URL.
7. Use one exact URL consistently for screenshots, live checks, and the owner's final review.

### 11.2 Discover a genuine prepared run safely

1. Read configured DSN variable names without disclosing credentials.
2. Perform read-only checks for replay rows in the target database.
3. Record available replay ID, kind, state, cursor, total events, and released-case count privately for local demo setup.
4. Compare the documented smoke UUID to the database behind the current API.
5. A `404` can be a wrong database or missing fixture; diagnose before changing frontend logic.
6. Select an existing run with at least one already released case and a safe undecided case for the demonstration.
7. Avoid exposing full customer or private transaction identifiers in user-facing handoffs where unnecessary.
8. Verify a case detail and workflow state read without revealing a locked label.
9. Do not directly update the replay cursor or case tables.
10. If no run exists, report the precise missing dataset/model/artifact/database prerequisite.
11. Preparing a new isolated run is a separate explicitly scoped operation; do not silently mutate an existing database contrary to the owner's preservation rules.
12. When preparation is authorized, use the established preparation/advancement pipeline and preserved genuine data, never a fabricated mock fixture for the owner-facing demo.

### 11.3 Policy Lab readiness

1. Query the fixed release endpoint through the same frontend proxy.
2. Inspect server configuration for release path without printing secrets.
3. Verify release ID and artifact digest from the locally supplied artifact.
4. Never substitute historical digest with reconstructed digest without explicit provenance disclosure.
5. Do not rebuild release artifact merely to get a pretty screenshot.
6. If `503` persists, identify file/configuration cause and still implement honest unavailable UI.

### 11.4 Evidence readiness

1. Query existing stored receipts through the frontend proxy.
2. Confirm trusted source, test environment, receipt count, and details.
3. Do not create a new Razorpay payment or order.
4. Do not invoke webhook ingestion or reconciliation as a side effect of page load.
5. If provider evidence cannot be loaded, explain the local dependency separately from historical replay availability.

---

## 12. Code organization and migration strategy

### 12.1 Prefer measured refactor over wholesale rewrite

1. Start from the current uncommitted `web/src` tree.
2. Preserve existing mutation guards and request ownership checks in `App.tsx` or their extracted equivalents.
3. Extract presentation components only after their state dependencies are understood.
4. Do not rewrite idempotent decision/reveal networking merely for visual layout.
5. Keep tests that enforce recovery and label safety.
6. Move useful Overview loading/API logic before removing its route, if present.
7. Avoid renaming every file if a focused component change is safer.

### 12.2 Suggested structure, adaptable to current code

1. `web/src/styles/tokens.css`: shared visual values, if a new file improves the current CSS.
2. `web/src/styles.css`: base reset, shell, responsive grid, legacy styles to be retired carefully.
3. `web/src/components/AppShell.tsx`: branded header and navigation if extraction is useful.
4. `web/src/components/ui/*`: small shared presentational primitives only where repeated.
5. `web/src/components/ReplayQueue.tsx`: released-case list and replay progress.
6. `web/src/components/CasePanel.tsx`: case context, facts, grounded explanation, technical detail.
7. `web/src/components/DecisionForm.tsx`: required action/reason and confirmation.
8. `web/src/components/OutcomePanel.tsx`: locked, reveal-ready, and revealed states.
9. `web/src/components/RunSummary.tsx`: current replay summary.
10. `web/src/components/PolicyLab.tsx`: measured release, subordinate tabs/disclosures.
11. `web/src/components/TestModeView.tsx`: persisted receipt/evidence workspace.
12. `web/src/api.ts`: typed requests; preserve existing endpoint paths and mutation headers.
13. `web/src/types.ts`: add only verified backend fields or server response types.
14. `web/tests/*`: browser journeys using real prepared fixtures where suitable.
15. `docs/review-screenshots/*`: generated screenshot evidence for owner review when requested.

### 12.3 State ownership

1. Browser-local state: active route, selected case, visible disclosures, current input text.
2. Browser-local known ID: last used replay ID, stored as a convenience, always revalidated.
3. Server-owned state: replay cursor/state, released cases, decisions, reveals, completion, Test Mode receipts, human notes.
4. Fixed release state: immutable Policy Lab artifact served by API.
5. Network retries must be bound to replay ID and recommendation/receipt ID.
6. Do not persist historical outcome in local storage to fake refresh recovery.
7. On refresh, re-fetch server state before showing a revealed label.
8. Never let a stale API response cross route, replay, case, or receipt boundaries.

---

## 13. Testing and evidence

### 13.1 Meaningful frontend unit/component tests

1. Existing decision/reveal tests continue to pass.
2. Existing queue tests continue to pass.
3. Existing Policy Lab tests continue to pass.
4. Existing Test Mode evidence tests continue to pass.
5. A new queue status test should verify only server-backed status labels.
6. A new Run Summary test should distinguish playback events from decisions.
7. A new no-run test should verify no false metrics appear.
8. A new failed-save test should verify authoritative recovery and exact retry.
9. Do not add tests that merely duplicate CSS declarations.
10. Do not weaken a label-safety test to make a visual refactor pass.

### 13.2 Browser journey

1. Use an actual local backend, database, and prepared run when available.
2. Start on the same URL the owner will open.
3. Open or resume the run.
4. Inspect one released case without cursor movement.
5. Confirm label is locked.
6. Save decision with a reason.
7. Inspect saved receipt.
8. Confirm label remains locked until reveal.
9. Reveal and inspect recorded label.
10. Refresh the browser.
11. Confirm decision, reveal, and cursor recover from server state.
12. Navigate to Run Summary and compare it with the persisted database/API.
13. Navigate to measured Policy Lab Summary.
14. Navigate to stored Test Mode Evidence.
15. If the run is not available, mark this browser gate blocked; do not call a mocked unit test a live pass.

### 13.3 Visual review

1. Capture desktop 1440×900 for each populated page.
2. Capture desktop at the owner's presentation width if different from 1440px.
3. Capture 390×844 mobile for each page.
4. Capture the Investigations entry state separately from its loaded case state.
5. Capture locked, saved, and revealed decision states separately if possible.
6. Compare the actual viewport and scaling to the four approved references.
7. Check frame margin, header alignment, logo size, active pill width, heading weight, card proportions, and color balance.
8. Check all visible text at normal zoom for contrast and legibility.
9. Check that technical details are not open by default.
10. Check that the first viewport communicates each page's main user question.
11. Correct actual mismatches before claiming visual completion.
12. Do not submit screenshots alone as proof of functionality.

### 13.4 Automated gates

1. Run focused frontend tests for changed components.
2. Run full Vitest suite using repository-configured command.
3. Run TypeScript typecheck.
4. Run Vite production build.
5. Run actual configured lint command if one exists; do not claim a nonexistent script passed.
6. Run relevant Playwright browser tests.
7. Run backend tests for any new read-only summary endpoint.
8. Run `git diff --check`.
9. Report exact commands and counts, not just `everything passed`.
10. Inspect final `git status --porcelain=v1 -uall` to confirm preservation and uncommitted changes.

### 13.5 Accessibility gates

1. Visible focus on all interactive controls.
2. Keyboard-only nav to each route.
3. Keyboard-only selection of a case.
4. Keyboard-only action/reason/save/reveal workflow.
5. Proper labels on ID entry, action group, reason, and notes.
6. Active nav and active Policy Lab tab announced semantically.
7. Live updates do not repeatedly spam screen readers.
8. Status uses words as well as color.
9. Text contrast is checked on card, workspace, selected card, and blue emphasis surfaces.
10. Mobile touch targets are at least approximately 44px where practical.

---

## 14. One continuous implementation run: ordered internal gates

### Gate A — preserve and inventory

1. Verify Windows path, branch, HEAD, dirty status, untracked files, and full diff.
2. Read repo instructions and project docs.
3. Inspect frontend files, tests, API client/types, process/proxy configuration, and current screenshots.
4. Write a concise baseline summary in the Codex conversation, then continue.

### Gate B — real data readiness

1. Identify actual browser URL, API instances, DB behind replay routes, fixed release path, and Test Mode evidence store.
2. Read existing replay rows and find a real released case without modifying database.
3. If a valid run exists, verify its read-only case and workflow endpoints.
4. If absent, complete independent shell and policy/evidence work while reporting the precise blocked demo prerequisite.
5. Do not create a run or mutate a database without the owner's authorization where previously prohibited.

### Gate C — visual foundation

1. Set shared tokens by direct comparison with references.
2. Refine full-width app shell and horizontal header.
3. Build a small consistent component set.
4. Verify entry/unavailable state at desktop and mobile; correct obvious contrast/spacing errors.

### Gate D — Investigations loaded workflow

1. Implement genuine loaded queue and clear review-next-case action.
2. Keep playback advancement distinct.
3. Build legible case context and subordinate technical details.
4. Preserve decision/reveal and recovery semantics.
5. Verify live case journey if real prepared run is available.
6. Review loaded desktop and mobile UI against reference visual language.

### Gate E — Run Summary

1. Distinguish active run, completed run, and no-run states.
2. Add server aggregate only if required for truthful run-wide totals.
3. Test read-only aggregate scoping and hidden-label boundaries.
4. Verify the same opened run across Investigations and Run Summary.

### Gate F — Policy Lab

1. Restore fixed release API availability if local config/asset permits.
2. Reduce Summary to measured 1% story.
3. Structure details and methodology for scanning and audit.
4. Preserve optional scenarios and their assumption boundary.
5. Verify exact 1% values and four capacities against API.

### Gate G — Evidence

1. Keep real stored receipts and note behavior.
2. Present verified authorized/captured sequence first.
3. Subordinate technical IDs and audits.
4. Validate provider boundary and absence of unsupported ₹ amount.

### Gate H — visual, mobile, accessible, demo rehearsal

1. Compare all loaded pages and states to the references.
2. Correct typography, proportions, spacing, contrast, and hierarchy.
3. Verify mobile order and no horizontal overflow.
4. Run exact five-minute browser journey.
5. Run automated gates and `git diff --check`.
6. Leave every change uncommitted.
7. Report the live URL, real run identity in a safe form, observed outcomes, screenshots, exact validation, and remaining blockers.

---

## 15. Five-minute presentation script

### 0:00–0:30 — Problem and run

1. `A risk team can inspect only a small fraction of transactions.`
2. `ReviewBound reserves the top-ranked 1% of each completed historical day for human review.`
3. Open or continue the prepared historical replay.
4. The page shows a real released queue and persisted position.

### 0:30–1:30 — Case

1. Select one real case.
2. Point to daily rank and limited daily capacity.
3. Point to selection reason and the uncalibrated ranking score.
4. Show grounded feature contributions only if attached.
5. Do not imply the score is a probability.

### 1:30–2:15 — Decision

1. Choose `Investigate` or another supported action.
2. Write a short reason.
3. Save and display the server-confirmed decision receipt.
4. Point out that the historical outcome remained locked until the decision was saved.

### 2:15–2:45 — Reveal

1. Click `Reveal recorded outcome` explicitly.
2. Show the historical label and saved reveal receipt.
3. Do not equate a positive historical label with a real prevented loss.

### 2:45–3:10 — Durability

1. Refresh the exact live URL.
2. Show restored replay position, decision, and revealed outcome.
3. State that the server, not the browser screenshot, owns these records.

### 3:10–3:40 — Run Summary

1. Open Run Summary for the same replay.
2. Show durable position and honest decision/reveal counts if backend aggregate exists.
3. Do not show global Policy Lab precision here.

### 3:40–4:35 — Policy Lab

1. Open the measured Summary.
2. `At the same 1,143 daily review slots, the frozen model found 542 positive labels versus 65 for the amount rule.`
3. `That is 477 additional positives found and 477 fewer unnecessary reviews in development validation.`
4. Point to the visible development-validation boundary.
5. Do not open Scenarios or hashes during the five-minute flow.

### 4:35–5:00 — Provider evidence

1. Open Evidence.
2. Show verified authorized and captured receipts and current captured state when API supplies it.
3. Say that Test Mode evidence proves a separate webhook/persistence path, not the historical model's Razorpay performance.

---

## 16. Exact copy and vocabulary

### 16.1 Preferred labels

1. `Prepared historical run` for a known prepared replay.
2. `Released review queue` for cases made visible by completed replay days.
3. `Playback position` for `cursor / events`.
4. `Cases released` for case-page `total` in the current run.
5. `Review next released case` for read-only next-case navigation.
6. `Advance playback` for one backend replay event advancement.
7. `Uncalibrated ranking score` for `risk_score`.
8. `Selection reason` for API `selection_reason`.
9. `Dataset amount` for IEEE-CIS TransactionAmt; include accurate source unit where known.
10. `Your decision` for the action and reason form.
11. `Saved decision` for an authoritative server receipt.
12. `Recorded outcome locked` before eligible reveal.
13. `Reveal recorded outcome` for the explicit action.
14. `Historical outcome` for the revealed label.
15. `Development validation` for measured policy analysis.
16. `Illustrative assumptions` for scenario inputs.
17. `Razorpay Test Mode evidence` for provider receipts.

### 16.2 Disallowed or qualified labels

1. Do not call score `fraud probability`.
2. Do not call score `risk percentage` without calibration.
3. Do not call a selected case `fraudulent` before reveal.
4. Do not call model positives `fraud prevented`.
5. Do not call estimated scenario value `observed savings`.
6. Do not call Test Mode payments `production transactions`.
7. Do not call dataset USD an INR charge.
8. Do not call 1,143 review slots a run's actual case decisions.
9. Do not use `Flag/Clear/Unsure` because backend action enum differs.
10. Do not say a no-change receipt is unverified.
11. Do not use technical repository/version names as the most prominent UI headline.

---

## 17. Failure and recovery matrix

| Situation | What the interface says | Safe action |
| --- | --- | --- |
| No replay ID entered | `Enter a prepared run ID.` | Focus the input. |
| Saved ID not found | `This prepared run is not available in the connected workspace.` | Edit ID or verify setup. |
| Replay API offline | `Could not connect to the replay service.` | Retry after connection restored. |
| Replay loaded, zero released cases | `No cases have been released at this playback position.` | Inspect Run controls. |
| Case list request fails | `Could not load released cases.` | Retry list without advancing. |
| Case detail fails | `Case details are unavailable.` | Retry selected case safely. |
| Workflow-state request fails | `Saved decision state is unavailable.` | Recover before enabling decision. |
| Save response unknown | `Decision result is unknown.` | Fetch workflow state, then exact retry if absent. |
| Reveal response unknown | `Reveal result is unknown.` | Fetch workflow state/outcome, then exact retry if absent. |
| Outcome remains locked | `Save a decision before revealing the recorded outcome.` | Save a reasoned decision. |
| Replay advancement conflict | `Playback changed; restoring current position.` | Re-read authoritative replay. |
| Completion ineligible | `This run is not ready for completion.` | Follow backend state; no forced completion. |
| Run summary count missing | `Unavailable for this run.` | Avoid showing 0 or guessed total. |
| Fixed release 503 | `Development-validation release is unavailable.` | Retry after local release/config repaired. |
| Scenario calculation fails | `Scenario could not be calculated.` | Keep inputs, retry explicitly. |
| Evidence list 503 | `Test Mode evidence is unavailable.` | Retry; do not infer no receipts. |
| Evidence list empty | `No stored receipts in this trusted scope.` | No fabricated timeline. |
| Selected receipt detail fails | `Receipt details are unavailable.` | Retry selected receipt. |
| Note response unknown | `Note result is unknown.` | Retry same idempotent note attempt. |

---

## 18. Anti-patterns that caused the previous failed iterations

1. A large blank Investigations page with only an ID field is an acceptable entry state but not an accepted loaded product.
2. An empty Run Summary page is an honest state but not proof of operational results.
3. A `61/61` mocked frontend test run does not prove the live API works.
4. A page of screenshots without a verified real case-review journey does not prove product completion.
5. Moving every backend field onto one huge page produces a technical report, not a usable interface.
6. Repeating a metric in three cards wastes the first viewport.
7. Displaying raw hashes and 30-digit thresholds as primary content destroys hierarchy.
8. Presenting a hypothetical scenario money number beside measured policy lift risks misleading the audience.
9. Shrinking text below readability to fit a large table is not responsive design.
10. Stretching a two-row receipt list to the height of a technical note card makes the layout look empty.
11. Using a giant `RB` substitute instead of the approved blue brand mark weakens visual fidelity.
12. A nav pill wider than its label looks like an admin tab bar rather than the approved compact navigation.
13. Copying an illustrative case and ₹1 from reference screenshots fabricates product evidence.
14. Calling sample placeholders `real API data` is unacceptable.
15. Reporting visual acceptance without comparing the owner's actual browser URL is unacceptable.

---

## 19. Final handoff prompt for Codex

> Attach all four approved concept images to the Codex task and make them available by stable local paths in the current repository or task context. Do not commit an image copy unless the owner authorizes it; reference the provided attachments directly when possible.

```text
Continue ReviewBound from the CURRENT Windows working tree:
<project folder>\ReviewBound

Read docs/FRONTEND_SPEC.md in full, including backend contract, design, gates,
states, acceptance, and preservation rules. Also read AGENTS.md and the
listed handoff and results docs. The four attached images define visual style,
not literal data, labels, or card-for-card page layouts.

This is ONE complete frontend implementation task with ordered internal gates
A through H. Complete all authorized gates in one continuous work session.
Do not finish after a plan, one page, or a set of screenshots. Make routine
implementation decisions from the current code and this spec; report an actual
missing replay or unsafe prerequisite precisely while continuing independent work.

Before any edit verify current branch, HEAD, staged/unstaged/untracked diff,
running Vite URL, API proxy, backend database, Policy Lab release, and Test Mode
receipt scope. Preserve all existing uncommitted M2/frontend changes.

Start with a real prepared historical run in the PRESENTATION API database.
Read existing replay records safely. Do not invent replay discovery, cases,
decisions, cursor changes, amounts, scores, labels, or provider activity.
If no usable run exists, do not mutate an existing database silently; report
the exact prerequisite and continue independent frontend work.

Apply the approved visual system, then finish loaded Investigations, the
same-run Run Summary, concise measured Policy Lab, and separate Evidence.
Preserve real decision-before-reveal, idempotent recovery, fixed 1% policy,
backend label gate, existing scenarios, and Test Mode notes. Add a read-only,
replay-scoped summary API only if needed for truthful run-wide counts, with
backend tests and no hidden-label leakage.

At the end, exercise the real local browser journey at the SAME URL the owner
will use: open a prepared run -> inspect a released case -> save a reasoned
decision -> explicitly reveal -> refresh -> recover -> Run Summary -> measured
Policy Lab -> verified Evidence. If a dependency blocks a step, name it and do
not call a mock or concept screenshot a live pass.

Compare populated 1440x900 and 390x844 screenshots to the four references.
Fix the typography, contrast, layout, and interaction mismatches. Run focused
and full frontend tests, typecheck, build, relevant browser/backend tests,
and git diff --check. State exact results, live URL, observed data boundaries,
remaining blockers, and final git status.

Do not commit, stash, reset, discard, switch branches, create worktrees,
clean files, retrain, access final-test labels, create payments, or modify
ReclaimRail resources. Leave all changes UNCOMMITTED for owner review.
```

---

## 20. Owner acceptance checklist

### Real working product

- [ ] Browser URL serves the current dirty repository, not an older Vite process.
- [ ] A real prepared historical replay opens in the same API setup.
- [ ] At least one real released case appears.
- [ ] The selected case contains actual score, daily rank, and selection reason.
- [ ] Decision choice and reason save to the real backend.
- [ ] The recorded label remains hidden until the decision save.
- [ ] Reveal requires an explicit click and returns the genuine historical outcome.
- [ ] Refresh restores cursor, decision, and reveal.
- [ ] Run Summary shows the same replay and only truthful server-backed totals.
- [ ] Policy Lab shows verified measured fixed-release values.
- [ ] Evidence shows stored verified Test Mode receipts without unsupported payment fields.

### Visual quality

- [ ] Main frame, background, header, type, cards, and blue accent match the approved visual family.
- [ ] First desktop viewport shows an actual investigator task, not a tiny form amid blank space.
- [ ] Investigations has a clear queue/case/decision hierarchy.
- [ ] Run Summary is concise and tied to the opened run.
- [ ] Policy Lab Summary explains 1% result without a giant report.
- [ ] Evaluation detail and methodology technical content are closed or secondary.
- [ ] Scenario assumptions are unmistakably hypothetical and out of the main demo.
- [ ] Evidence tells the authorized/captured receipt story at a glance.
- [ ] No tiny pale text, decorative evidence-looking charts, or large empty stretched cards.
- [ ] Mobile workflow order is natural and has no page-level horizontal scroll.

### Preservation and final report

- [ ] Existing dirty worktree is preserved.
- [ ] No final-test or provider operation occurred.
- [ ] No model/policy artifacts were altered.
- [ ] Frontend and necessary backend tests passed with reported counts.
- [ ] Typecheck, build, browser journey, and `git diff --check` were reported.
- [ ] Screenshots correspond to the exact live URL under review.
- [ ] Work remains uncommitted.

---

## 21. Short source pointers for the implementing session

1. `AGENTS.md` — repository instructions; owner overrides apply.
2. `docs/CONTINUATION_HANDOFF.md` — preservation and artifact/DB provenance, verify whether stale.
3. `docs/REMAINING_DELIVERY_ROADMAP.md` — milestone context, verify whether stale.
4. `docs/PROGRESS.md` — latest local task progress, read relevant tail.
5. `docs/PHASE_4_RESULTS.md` — reconstructed release and provider evidence caveats.
6. `docs/REPOSITORY_READINESS_CHECKLIST.md` — outstanding submission gates.
7. `web/src/App.tsx` — replay and mutation ownership state in committed baseline.
8. `web/src/api.ts` — typed frontend HTTP contract.
9. `web/src/types.ts` — response field definitions.
10. `web/src/components/ReplayQueue.tsx` — released queue and playback UI.
11. `web/src/components/CasePanel.tsx` — case facts and grounded explanation.
12. `web/src/components/DecisionForm.tsx` — action/reason and saved receipt.
13. `web/src/components/OutcomePanel.tsx` — outcome boundary.
14. `web/src/components/PolicyLab.tsx` — measured release and scenario calculator.
15. `web/src/components/TestModeView.tsx` — stored receipts, selection, notes.
16. `api/routes/replays.py` — replay reference, events, advance, completion, missed cases.
17. `api/routes/cases.py` — case reads, workflow state, decision, reveal.
18. `api/routes/policies.py` — fixed release and simulation.
19. `api/routes/webhooks.py` — Test Mode evidence list/detail/notes.
20. Current local uncommitted `RunSummary.tsx`, shell, styles, and tests — inspect actual files; public GitHub does not contain their final version.
