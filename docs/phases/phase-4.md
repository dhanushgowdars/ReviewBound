# Phase 4 — policy lab and Razorpay Test Mode

> **DRAFT — pending owner review; implementation not authorized.**

**Drafted:** 30 November 2026

**Entry:** Phase 3 merged through PR #7 as merge commit `b83db2adf277c2d6825975fb064830f951cc2f80`. P3-T1 through P3-T9 are complete and must not be repeated.

**Approved roadmap scope:** required F10 (equal-capacity policy lab and explicitly assumption-based cost scenarios) and required F11 (a separate Razorpay Test Mode integration and evidence view). This draft does not authorize any task below.

## 1. Frozen boundaries

- The LightGBM 4.6.0 model at 626 iterations, serialized preprocessor, point-in-time feature contract, `daily-top-share-v1` frozen 1% operating policy and all Phase 3 release protections remain unchanged.
- Final-test rows and labels remain closed. Phase 4 uses only the development-validation cohort of 115,790 eligible rows on complete relative days 102–140 when benchmark analysis is explicitly authorized.
- The active historical replay remains fixed at 1%. A policy-lab simulation is read-only analysis and never reallocates, rescales, advances, completes or otherwise changes a replay or its stored queue.
- Ordinary replay, queue, case and workflow contracts remain outcome-free. Completion does not authorize an undecided selected outcome. `selected_positive_rows` and `total_positive_rows` must not return to replay schemas, SQL, TypeScript types or screens.
- Test Mode events never enter the IEEE-CIS model, benchmark tables or fraud-accuracy denominators. IEEE-CIS amounts are dataset USD; Test Mode amounts retain their provider currency and subunit semantics. They are never combined.
- The product performs no capture, refund, block, hold, fulfilment or other payment action. Human Test Mode notes do not change provider truth.
- Raw data, ignored frozen artifacts, original cursor-zero snapshots, restart fixtures, evidence databases and every ReclaimRail resource remain preserved. No task may reuse them destructively.
- F12 synthetic group investigation, F13 drift and F14 grounded LLM summaries remain optional after F1–F11. The handoff refinements are proposals, not silent additions to Phase 4.

## 2. Current repository reuse assessment

The current code already supplies useful boundaries:

- `core/review_policy.py` implements the shared after-close allocator and deterministic score, `TransactionDT`, numeric-ID tie order.
- `pipeline/metrics.py` implements count metrics and the hindsight capacity ceiling after a selection is fixed.
- Frozen evaluation reports under ignored local artifacts contain 0.5%, 1%, 2% and 5% count results and queue digests. `artifacts/p2_t4_selection/analysis.json` adds paired day-block uncertainty, aggregate candidate results, capacity ceiling fields, daily comparison summaries and amount-bin error groups.
- Those artifacts do **not** contain found-positive amount, missed-positive amount, missing-amount counts or amount coverage. The amount groups contain counts, not monetary sums. Reports retain selected-ID hashes rather than releasable row membership. Any amount derivation therefore needs a bounded development-validation inference/evaluation pass after explicit authorization; it cannot be invented from the current aggregates.
- `api/main.py`, `api/schemas.py`, the route/service/repository split, transactional PostgreSQL migrations, idempotency records and sanitized exception handling are reusable patterns. Benchmark audit tables are replay-scoped, so F11 requires separate Test Mode tables rather than nullable replay identities.
- `web/src/App.tsx`, `web/src/api.ts`, `web/src/types.ts` and request-generation ownership patterns are reusable. F10 and F11 require visibly separate workspaces and contracts; neither should be inserted into the active replay state machine as if it were another case state.

Reuse is mandatory before new computation. A future implementation must verify exact artifact hashes and schemas, and document why an existing field is insufficient before deriving a replacement. No new model fit, search, calibration or policy selection is permitted.

## 3. Required owner decision: analysis-release contract

F10 needs label-derived aggregate comparisons, but Phase 3 intentionally prevents selected-outcome aggregates from becoming a replay-side channel. Replay completion alone is not authorization to expose them.

The proposed contract is a **separately authorized, offline, fixed-cohort aggregate release**:

1. The owner explicitly approves the development-validation cohort, the two named rankers (the documented rules baseline and frozen LightGBM), the four capacities, exact output fields and one immutable release identifier before derivation.
2. One bounded offline command reads only eligible validation rows after filtering IDs, produces all approved capacity/ranker aggregates in one atomic artifact, and records source, cohort, code, model, preprocessor, policy, input-artifact and output hashes. It does no fitting and never reads final-test labels.
3. The release contains no transaction/recommendation IDs, scores, row-level labels, daily or arbitrary subgroup selected-positive counts, selected-ID membership, or queryable filters. The API serves only the complete fixed 39-day aggregates in the approved artifact; callers cannot choose dates, subsets or extra rankers.
4. All four capacities are released together. A caller cannot issue adaptive capacity queries. The fixed full-period cells contain many slots; no singleton cell or single-case subtraction is exposed. Cross-capacity marginal values are computed from the same published cells and cannot be joined back to cases.
5. The release is independent of replay state and cannot call `restricted_transaction_outcomes`, decision/reveal services or missed-case queries. It does not add `selected_positive_rows`, `total_positive_rows` or equivalents to any replay response.
6. The server verifies the approved release manifest and digest before serving it. A different cohort, field, filter or derivation requires a new owner decision, not a request parameter.

This contract is **unresolved**. The owner may accept it, replace it with another reviewed contract, or decline outcome-derived policy-lab publication. Until accepted and recorded in owner-controlled `docs/DECISIONS.md`, P4-T6 through P4-T9 are blocked and are not implementation-ready. Revealed-only selected cases are not a substitute for equal-capacity evaluation because they would produce a decision-biased, incomplete denominator.

## 4. Razorpay documentation verification and feasibility boundary

Official Razorpay documentation was rechecked on **30 November 2026**:

- [Validate and Test Webhooks](https://razorpay.com/docs/webhooks/validate-test) requires HMAC-SHA256 validation over the raw request body, identifies duplicates with `x-razorpay-event-id`, warns that delivery order is not guaranteed and lists blocked local/testing domains. Direct localhost cannot receive provider deliveries.
- [Set Up and Edit Payments Webhooks](https://razorpay.com/docs/webhooks/setup-edit-payments) documents public webhook URLs, recommends HTTPS, separates the webhook secret from the API key secret, requires a 2xx response within five seconds, and documents retries after delivery failure.
- [About Webhooks](https://razorpay.com/docs/webhooks) documents separate Test/Live URLs, Test Mode events for test transactions, ports 80/443, asynchronous delivery and API fetches when current state must be verified.
- [Payments dashboard actions](https://razorpay.com/docs/payments/payments/dashboard) lists `payment.authorized`, `payment.captured` and `payment.failed` and explains that event payloads are historical snapshots; an authorized snapshot can arrive after the payment is already captured.
- [Create an Order](https://razorpay.com/docs/api/orders/create) and [Fetch a Payment With ID](https://razorpay.com/docs/api/payments/fetch-with-id) document the supported API operations that a later, separately authorized Test Mode acceptance run may use.

Documented support is not account-specific evidence. The owner previously confirmed only that Test Mode and links to API keys, Webhooks, and capture/refund settings were visible. Key availability, signing-secret setup, reachable endpoint acceptance, selected events, capture behavior, order creation, simulated checkout, provider delivery and status-fetch access remain unverified. P4-T1 must resolve feasibility before any task depends on real delivery. It must not request secrets in chat, store them in Git, configure an endpoint, create an order/payment or alter the owner's account.

## 5. Proposed task table

| Task | Roadmap status | Purpose | Depends on |
| --- | --- | --- | --- |
| P4-T1 | Required F11 checkpoint | Verify current documentation and account/endpoint feasibility without configuring or transacting. | Phase 3 merge |
| P4-T2 | Required F11 | Build the durable, raw-byte-verified Test Mode webhook inbox and state reducer using local fixtures. | P4-T1 feasible |
| P4-T3 | Required F11 | Add the separate Test Mode evidence/notes API and React view. | P4-T2 |
| P4-T4 | Required F11 evidence | Prove one real Test Mode delivery path and distinguish it from local resilience fixtures, or record the genuine blocker. | P4-T3 and explicit owner authorization for account changes |
| P4-T5 | Required F10 decision gate | Obtain or decline the explicit analysis-release contract. | Owner review of this draft |
| P4-T6 | Required F10, conditional | Build one fixed, hashed validation aggregate for rules versus frozen model at 0.5%, 1%, 2% and 5%, including amount coverage. | Accepted P4-T5 |
| P4-T7 | Required F10, conditional | Serve immutable measured aggregates and pure assumption-based scenario arithmetic. | P4-T6 |
| P4-T8 | Required F10, conditional | Add the policy-lab UI with measured/assumed separation and provenance. | P4-T7 |
| P4-T9 | Required phase gate, conditional | Clean-checkout integration verification for F10/F11 and Phase 4 report. | P4-T4 and P4-T8 |

The proposed integration-first ordering is P4-T1 → P4-T2 → P4-T3 → P4-T4, while P4-T5 owner review may occur in parallel. If P4-T5 is accepted, continue P4-T6 → P4-T7 → P4-T8, then P4-T9. This ordering is a proposal, not an owner decision.

## 6. Proposed task contracts

### P4-T1 — Test Mode feasibility checkpoint

- **Purpose:** decide whether a compliant public HTTPS receiver and the owner's Test Mode account can support the later F11 acceptance path before provider delivery becomes a dependency.
- **Allowed files:** `docs/RAZORPAY_TEST_MODE.md`, `docs/PROGRESS.md`. No source, configuration, secret, account or endpoint change.
- **Behavior/evidence contract:** recheck only official documentation; record URLs and date; identify a candidate endpoint class that meets public URL, HTTPS and port restrictions without selecting or deploying it; record owner-provided yes/no attestations for Test Mode key availability, webhook configuration ability, selectable events and status-fetch permission. Never record a key, signing secret, full payment identity or account credential.
- **Acceptance:** documentation links resolve; documented capabilities are separated from account attestations; a written feasibility verdict names remaining prerequisites and an explicit later authorization boundary. No delivery is claimed.
- **Stop conditions:** stop F11 implementation if the account cannot create Test Mode credentials, no compliant receiver is available, or the owner does not authorize later account changes. Record a genuine F11 blocker per D-006; do not simulate provider evidence and call it real.
- **Out of scope:** webhook configuration, deployment, orders/payments, credentials, application code, provider delivery and local services.

### P4-T2 — durable Test Mode webhook inbox and state reducer

- **Purpose:** implement the security and persistence boundary before UI work, using synthetic signed fixtures only.
- **Allowed files:** `.env.example`, `api/config.py`, `api/models.py`, new `api/migrations/0004_test_mode_webhooks.sql`, `api/schemas.py`, `api/main.py`, new `api/routes/webhooks.py`, new `api/repositories/test_mode.py`, new `api/services/test_mode.py`, new `tests/test_test_mode_webhooks.py`, `tests/test_phase3_schema.py`, `docs/PROGRESS.md`.
- **Contract:** `POST /webhooks/razorpay` reads request bytes once, validates `X-Razorpay-Signature` with HMAC-SHA256 and constant-time comparison before parsing, and reads `x-razorpay-event-id` as the provider event identity. Secrets come only from local environment variables and are never logged or stored. The migration creates Test Mode-specific receipt, payment-state and audit tables with no replay/evaluation foreign keys.
- **Durability/idempotency:** one transaction inserts the allowlisted receipt metadata/body digest, reduces allowlisted provider state, and appends the audit before returning 2xx. A concurrent duplicate commits one event/effective transition; an exact later duplicate returns the durable receipt without another transition/audit. Reuse of one event ID with different bytes becomes a sanitized conflict/unresolved record, never a second accepted truth. Storage failure or rollback returns non-2xx, so no false acknowledgement occurs. A lost client response is recovered by exact redelivery and the durable event ID.
- **Ordering/state:** store event occurrence and receipt times separately. `captured` cannot regress to `authorized`; terminal/contradictory or unknown transitions are retained as evaluated-without-change or unresolved. When a current-status fetch is required, a provider client interface returns an allowlisted snapshot or an explicit unavailable state; it never guesses. Provider truth and analyst notes use separate tables and mutations.
- **Acceptance tests:** raw bytes pass while parsed/reserialized/tampered bytes fail; wrong/missing/malformed signatures fail before persistence; exact and concurrent duplicates produce one receipt/state/audit; conflicting duplicate bytes fail closed; captured-then-authorized does not regress; unknown events/states stay unresolved; injected failures at receipt/state/audit boundaries roll back; application recreation resumes pending/unresolved receipts; ordinary benchmark schemas and tables remain untouched.
- **Real evidence:** none in this task. Every request is marked `local_fixture`; fixture results cannot be described as provider delivery.
- **Stop conditions/out of scope:** stop for a task amendment if a new dependency or file is necessary. No public endpoint, real key/secret, benchmark score, payment/order creation, capture/refund/block/hold action, UI or provider claim.

### P4-T3 — separate Test Mode evidence and notes view

- **Purpose:** expose durable integration evidence without mixing it with the investigator replay or allowing notes to rewrite payment truth.
- **Allowed files:** `api/schemas.py`, `api/main.py`, `api/routes/webhooks.py`, `api/repositories/test_mode.py`, `api/services/test_mode.py`, `web/src/App.tsx`, `web/src/api.ts`, `web/src/types.ts`, `web/src/styles.css`, new `web/src/components/TestModeView.tsx`, new `web/src/components/TestModeView.test.tsx`, new `web/tests/test_mode.spec.ts`, `docs/PROGRESS.md`.
- **Contract:** add allowlisted paginated event/timeline reads and an append-only human-note mutation with its own stable idempotency key, transaction and audit. Responses show environment, evidence source (`provider_test_mode` or `local_fixture`), event type/ID digest, provider order/payment reference in a minimized form, provider state, state-source time, receipt time, processing state, duplicate disposition and audit receipt. They never return raw payloads, secrets, credentials or benchmark fields. Notes are visually and structurally separate from verified provider truth.
- **Acceptance tests:** fixture timelines show exact duplicate, delayed event, evaluated-without-regression and unresolved recovery; notes cannot modify provider fields; stale requests cannot populate a different Test Mode record; sanitized failures reveal no payload/secret; replay screens/types contain no Test Mode state and Test Mode screens contain no risk score, label, precision/recall or payment-action control.
- **Real evidence:** browser acceptance uses local fixtures and is labeled as such. It proves the product flow, not provider delivery.
- **Stop conditions/out of scope:** no capture/refund/block/hold/fulfilment, benchmark scoring, account configuration, deployment or claim of real webhook receipt.

### P4-T4 — real Test Mode delivery and resilience evidence

- **Purpose:** establish the F11 provider integration proof only after the receiver exists and the owner separately authorizes account operations.
- **Allowed files:** new `tests/test_test_mode_integration.py`, existing `web/tests/test_mode.spec.ts`, new `docs/PHASE_4_TEST_MODE_RESULTS.md`, `docs/RAZORPAY_TEST_MODE.md`, `docs/PROGRESS.md`. Product-source defects require an explicit task amendment before any other file changes.
- **Contract:** use Test Mode credentials only from local environment variables. Configure only the approved Test Mode webhook/events at the approved public HTTPS endpoint, create one minimal Test Mode order and simulated payment through documented flows, receive at least one provider-sent event, and reconcile it to a current provider fetch when available. Record provider delivery separately from locally signed invalid/duplicate/out-of-order/storage-failure fixtures.
- **Acceptance:** report redacted event types, counts, timestamps, state transitions, receipt/audit IDs and source classification; prove one real provider delivery, restart recovery and separate evidence view. Locally exercise invalid signature, concurrent duplicate, lost response/storage failure and delayed/out-of-order paths. Do not claim Razorpay sent a failure pattern unless it actually did.
- **Stop conditions:** if endpoint acceptance, delivery, credential permission or status fetch fails, record the exact account/provider blocker and stop. Do not use Live Mode, bypass protections, expose secrets, repeatedly create payments, or substitute fixture evidence.
- **Out of scope:** live money, payment actions, production deployment, benchmark scoring and Phase 4 policy analysis.

### P4-T5 — analysis-release owner decision gate

- **Purpose:** accept, amend or reject section 3 before label-derived policy-lab work.
- **Allowed files:** `docs/DECISIONS.md` **only after explicit owner acceptance**, `docs/phases/phase-4.md`, `docs/PROGRESS.md`. If declined, do not edit `docs/DECISIONS.md` and record the blocker only in progress/spec.
- **Acceptance:** the recorded decision fixes cohort, rankers, capacities, aggregate fields, amount handling, release granularity, provenance and prohibited outputs. It explicitly states that replay completion grants no analysis authority and that replay outcome protections remain unchanged.
- **Stop conditions/out of scope:** no owner acceptance means P4-T6 through P4-T9 remain blocked. No data access, artifact creation, API/UI change or inferred authorization.

### P4-T6 — frozen policy-lab aggregate and amount coverage

- **Purpose:** reuse frozen evidence and derive only missing approved aggregates for the required F10 comparison.
- **Allowed files:** new `pipeline/build_policy_lab.py`, `pipeline/metrics.py`, new `tests/test_policy_lab_artifact.py`, new `docs/PHASE_4_POLICY_LAB_RESULTS.md`, `docs/PROGRESS.md`. Generated artifacts remain ignored. Any additional input/output file requires a task amendment.
- **Contract:** first verify the P1/P2 report and P2-T4 selection hashes and reuse their counts, intervals, queue digests and ceiling values. If the accepted contract permits the missing derivation, run the documented rules baseline and frozen LightGBM in inference-only mode on validation days 102–140, allocate both at identical per-day slots for 0.5%, 1%, 2% and 5%, verify existing queue digests/counts, then create one atomic immutable aggregate release.
- **Measured fields:** cohort/day count, positives, reviewed, found positive labels, unnecessary reviews, missed positive labels, precision, recall, FP/1,000, fixed day-block uncertainty, capacity ceiling, marginal counts between adjacent capacities, and provenance/hashes. Actual observed marginal yield is reported even when it is not diminishing.
- **Amounts:** separately count nonmissing and missing `TransactionAmt` for cohort positives, found positives, missed positives and unnecessary reviews. Sum only known finite amounts. Require known found + known missed = known total positive amount and matching missing-count reconciliation. Never impute a missing amount as zero. Label all benchmark amounts `dataset USD`; they are associated amounts, not loss or savings.
- **Acceptance tests/evidence:** hand-worked equal-capacity and tie fixture; label access only after eligible-ID filtering; exact ranker/day slot equality; digest verification; missing-vs-zero amount distinction; amount/count reconciliation; atomic write/resume or fail-closed behavior; no IDs/row labels/scores in release; no fit/search/calibration/final-test call. Record whether new inference was actually necessary.
- **Stop conditions/out of scope:** stop on artifact/hash/cohort mismatch, queue-digest mismatch, unaccepted output field or inability to reconcile amount coverage. No active replay mutation, new model, capacity selection, final-test access or financial claim.

### P4-T7 — immutable policy and scenario API

- **Purpose:** serve the accepted measured release and compute transparent assumptions without persisting or presenting them as evidence.
- **Allowed files:** `api/config.py`, `api/schemas.py`, `api/main.py`, new `api/routes/policies.py`, new `api/services/policy_lab.py`, new `tests/test_policy_lab_api.py`, `docs/PROGRESS.md`.
- **Contract:** `GET /evaluations/{release_id}` returns only the allowlisted fixed aggregate release after manifest/hash verification. `POST /policies/simulate` accepts a release ID, ranker/capacity cell and nonnegative assumed review cost, false-positive friction and effective prevention fraction constrained to 0–1. It cannot accept dates, arbitrary filters, row IDs or alternate cohorts.
- **Scenario arithmetic:** `estimated scenario value = prevention_fraction × known found-positive dataset-USD amount − review_cost × reviews − false_positive_friction × unnecessary_reviews`. Inputs and every term remain visible. If amount coverage is incomplete, the result is explicitly incomplete and no missing amount is treated as zero; an additional missing-amount assumption would require owner authorization.
- **Marginal break-even:** for adjacent bands use incremental known found-positive amount and incremental costs. Tests cover normal arithmetic; zero incremental amount with positive cost (no finite break-even); zero amount and zero cost (undefined/indifferent); zero cost with positive amount (0%); a required prevention fraction above 100% (impossible under the allowed domain); and a nonpositive incremental cost (already non-worse at 0%, stated without pretending causality).
- **Acceptance:** hand-calculated fixtures match exactly; zero denominators stay `null`/undefined rather than zero; malformed/impossible assumptions fail clearly; measured artifact fields cannot be overridden; responses say scenario estimate, never observed savings.
- **Stop conditions/out of scope:** no unapproved release, persistence of user assumptions as benchmark truth, replay mutation, Test Mode combination, currency conversion, payment action or final-test data.

### P4-T8 — policy-lab interface

- **Purpose:** make equal-capacity trade-offs and assumptions inspectable without turning the application into a generic dashboard.
- **Allowed files:** `web/src/App.tsx`, `web/src/api.ts`, `web/src/types.ts`, `web/src/styles.css`, new `web/src/components/PolicyLab.tsx`, new `web/src/components/PolicyLab.test.tsx`, new `web/tests/policy_lab.spec.ts`, `docs/PROGRESS.md`.
- **Contract:** a separate Policy Lab view shows rules and frozen model side-by-side at 0.5%, 1%, 2% and 5%; identical daily slots; counts, intervals, ceiling/headroom, marginal yield, amount coverage and full provenance. A visually separate scenario panel shows editable assumptions, formula terms, break-even state and `dataset USD` limitations. The frozen 1% replay is labeled and never changed by a simulation.
- **Acceptance:** component/browser tests prove capacity switching changes only the displayed artifact cell; rules/model reviewed counts match at every capacity; measured and assumed regions remain semantically labeled; missing/undefined/impossible states render honestly; stale responses cannot cross release/scenario ownership; no case ID or selected-outcome replay aggregate appears; permanent uncalibrated/retrospective limitations remain visible.
- **Stop conditions/out of scope:** no active replay reallocation, arbitrary filters, saved merchant-budget claim, daily selected-positive panel, evidence walkthrough, stability panel, Test Mode mixing or financial-savings language.

### P4-T9 — Phase 4 integration verification and gate

- **Purpose:** verify the accepted F10/F11 implementation from a clean checkout without repeating model selection or Phase 3 replay experiments.
- **Allowed files:** new `tests/test_phase4_integration.py`, existing `web/tests/test_mode.spec.ts`, existing `web/tests/policy_lab.spec.ts`, new `docs/PHASE_4_RESULTS.md`, `docs/PROGRESS.md`. Product defects require an explicit amendment.
- **Acceptance:** complete backend/schema tests, frontend typecheck/tests/build and browser flows pass; manifest/hash/release scans prove no row IDs or replay leakage; policy comparisons reconcile to frozen evidence and never mutate the 1% replay; scenario arithmetic passes hand-worked edge cases; webhook signature, concurrent duplicate, rollback, lost-response recovery, restart and out-of-order tests pass; provider evidence remains distinguished from fixtures; both views retain provenance and limitations.
- **Real evidence:** cite P4-T4's redacted provider result or its explicit feasibility blocker, never manufacture a pass. Record clean-checkout commands, versions, hashes, aggregate counts, schema evidence, audit/restart evidence, resource observations and limitations.
- **Stop conditions/out of scope:** do not open a PR until owner review of the gate. No final-test access, training/scoring beyond the accepted P4-T6 derivation, Docker/database/ReclaimRail mutation outside separately authorized disposable acceptance resources, Phase 5 work, merge or tag.

## 7. Proposed/deferred refinements outside required Phase 4 tasks

These handoff ideas are not adopted by the task contracts above:

- **Evidence-backed three-case walkthrough:** proposed product refinement after F10/F11. Selected outcomes still require their own decision and explicit reveal; missed rows have no recommendation-linked explanation today. Any inference-only missed explanation needs a separate scope decision.
- **Historical stability panel:** lower-priority proposal using existing aggregates only. It must be called historical performance variation, not live drift; it remains outside P4-T8.
- **Related-history display:** conditional/deferred. Existing aggregate proxy features are not row timelines or verified identities, and earlier history is not fully stored in validation snapshots.
- **Grounded LLM summary:** optional F14 and last. It is not a Phase 4 gate and receives no labels, tools or payment actions.
- **Synthetic graph, notifications, another loss class, retraining, calibration and new detector families:** deferred or outside F1–F11.

The Test Mode resilience work is required F11, and amount coverage plus minimal scenarios are required parts of F10. Their inclusion does not approve the remaining handoff proposals.

## 8. Draft Phase 4 gate

Subject to owner approval of this specification and the analysis-release contract, Phase 4 passes only when:

1. rules and the frozen model are compared at identical daily capacity at all four approved validation capacities from one immutable, hashed, fixed-cohort aggregate release;
2. measured counts/amount coverage/uncertainty and assumption-based scenario terms remain visibly and structurally separate, with edge cases handled honestly and no replay-side outcome leakage;
3. the active frozen 1% replay and every Phase 3 outcome-release protection remain unchanged;
4. a separate Test Mode view durably demonstrates raw-byte signature verification, duplicate safety, transactional state/audit, recovery, delayed/out-of-order correctness and explicit unresolved states;
5. real provider evidence is identified as provider delivery and local failure evidence as fixtures, with a genuine feasibility blocker disclosed instead of bypassed; and
6. no final-test label, model fit, payment action, financial-savings claim or optional feature enters the gate.

Until the owner accepts this draft, there is no authorized P4-T1 and no Phase 4 implementation may begin.
