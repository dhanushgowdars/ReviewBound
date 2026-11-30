# Phase 4 — policy lab and Razorpay Test Mode

> **DRAFT — pending owner review; implementation not authorized.**

**Drafted:** 30 November 2026

**Entry:** Phase 3 merged through PR #7 as merge commit `b83db2adf277c2d6825975fb064830f951cc2f80`. P3-T1 through P3-T9 are complete and must not be repeated.

**Approved roadmap scope:** required F10 (equal-capacity policy lab and explicitly assumption-based cost scenarios) and required F11 (a separate Razorpay Test Mode integration and evidence view). This draft does not authorize any task below.

**Limited authorization/status (30 November 2026):** the owner authorized P4-T1 only. Its documentation assessment is conditionally feasible but not fully passed because local availability of the existing Test Mode API secret, hosted zrok URL acceptance and authenticated status fetch remain unverified. P4-T2 through P4-T9 and both analysis-release choices remain draft and unauthorized.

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

- The required rules comparator is exactly ranker `historical_amount_rule`, produced by `core.rules.rank_rule` with `RULE_VERSION = "amount-relative-v1"` and allocated by `core.review_policy.allocate_daily`. Its frozen point results and selected-ID digests are in `artifacts/p1_t5_full/run-1/evaluation_report.json` (P1-T5 schema version 1).
- The model comparator is exactly `lightgbm_selected_626`, backed by `artifacts/p2_t2_lightgbm_full/evaluation_report.json`, model SHA-256 `0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234` and the frozen preprocessor SHA-256 `849525aaf44237bfc9dfb7045d182bb23d41d0540a6692b07cc553c2d3107e52`.
- `pipeline/metrics.py` implements count metrics and the hindsight capacity ceiling after a selection is fixed. The two evaluation reports already contain, per capacity, reviewed/TP/FP/FN/TN, precision, recall, FP/1,000 and selected-ID digest; the LightGBM report also contains the capacity-ceiling fields.
- `artifacts/p2_t4_selection/analysis.json`, `daily_checkpoint.json` and `run_manifest.json` (P2-T4) contain LightGBM and logistic/tree aggregate results at 0.5%, 1%, 2% and 5%, absolute 95% intervals for precision/recall/FP per 1,000, paired LightGBM-minus-logistic/tree intervals, the established 2,000-draw 39-day block-bootstrap identity, daily summaries, ceiling fields and amount-bin count groups. They do **not** contain a paired LightGBM-minus-`historical_amount_rule` interval.
- The artifacts do **not** contain found-positive amount, missed-positive amount, missing-amount counts or amount coverage. The amount groups contain counts, not monetary sums. Reports retain selected-ID hashes rather than releasable row membership. Any missing amount or rules-versus-model interval derivation therefore needs a bounded development-validation aggregate pass after explicit authorization; it cannot be invented from the current aggregates.
- `api/main.py`, `api/schemas.py`, the route/service/repository split, transactional PostgreSQL migrations, idempotency records and sanitized exception handling are reusable patterns. Benchmark audit tables are replay-scoped, so F11 requires separate Test Mode tables rather than nullable replay identities.
- `web/src/App.tsx`, `web/src/api.ts`, `web/src/types.ts` and request-generation ownership patterns are reusable. F10 and F11 require visibly separate workspaces and contracts; neither should be inserted into the active replay state machine as if it were another case state.

Reuse is mandatory before new computation. A future implementation must verify exact artifact hashes and schemas, and document why an existing field is insufficient before deriving a replacement. No new model fit, search, calibration or policy selection is permitted.

## 3. Required owner decision: analysis-release contract

F10 needs label-derived aggregates, but Phase 3 intentionally prevents selected-outcome aggregates from becoming a replay-side channel. Replay completion alone is not authorization to expose them.

The inference risk is broader than a direct database join. If a selected set has published selected-positive total `T`, and an observer knows the outcomes of every selected case except one, the remaining binary outcome is `T - sum(known outcomes)`. The same all-but-one attack can use an exact selected-positive amount total when other amounts/outcomes are known. Differences across capacities or rankers can isolate a single marginal row or a small group, after which counts and exact amount differences may reveal more. A large fixed full-period cell lowers neither this logical risk nor the chance that outside knowledge grows later. Hiding a tab, separating workspaces, omitting row IDs or blocking direct joins does not guarantee non-inference.

Two boundaries must therefore remain distinct:

- **Replay enforcement is unchanged:** ordinary replay endpoints remain outcome-free, and each selected case still requires its own committed decision and explicit reveal. `selected_positive_rows`, `total_positive_rows` and equivalents remain absent from replay API/SQL/types/UI.
- **Independent analysis can add knowledge:** a separately published benchmark total can be combined with revealed cases, raw-data access or other information. Keeping it outside replay endpoints prevents a direct bypass in those endpoints, but does not prove that an unknown selected outcome is unrecoverable.

P4-T5 must present and the owner must explicitly choose one of these approaches without this draft selecting either:

- **Choice A — authorize fixed benchmark publication:** separately authorize one immutable development-validation benchmark release for the exact rankers, capacities and fields below, expressly acknowledging that published counts or exact amounts may permit inference when combined with other information. Fixed scope, no adaptive filters and provenance still limit unreviewed expansion; they are not a privacy guarantee.
- **Choice B — retain strict unknown-outcome protection:** withhold selected-positive counts, exact selected-positive amounts, marginal values or other conflicting outputs until a reviewed release condition holds. The owner must define that condition and the permissible reduced F10 output. Until then, the affected policy-lab work remains blocked; revealed-only cases are not a valid equal-capacity denominator.

Candidate public field schema for owner review, not authorization:

- release: `schema_version`, `release_id`, `result_kind`, fixed cohort days/row count, capacities, ranker identities, source/input/code/model/preprocessor/policy hashes, bootstrap identity and artifact digest;
- each ranker/capacity cell: `eligible_rows`, `reviewed`, `tp`, `fp`, `fn`, `tn`, precision/recall/FP-per-1,000 point and `{lower, upper, defined_draws}`, capacity ceiling fields, and amount coverage fields described in P4-T6;
- adjacent-capacity marginal cell: from/to capacity, incremental reviews/TP/FP, marginal precision when defined, incremental known found-positive amount and missing-amount count;
- prohibited unless the owner expressly adds them: row/recommendation IDs, scores, selected membership, arbitrary date/subgroup cells, daily selected-positive cells and caller-selected filters. Selected-ID digests may be used internally to verify frozen queues but are not a proposed public response field.

Existing uncertainty can be reused for LightGBM absolute metrics and paired comparisons against the preserved logistic/tree references. If Choice A or an accepted Choice B condition requires `historical_amount_rule` versus LightGBM intervals, P4-T6 may derive only aggregate intervals from their frozen daily selections using the established 39-day paired block bootstrap: 2,000 draws, seed `20261126`, the preserved sampled-day matrix identity, no refit and no queue reallocation inside draws. No benchmark access or computation is authorized by this revision.

This choice is **unresolved**. Until P4-T5 records explicit owner acceptance in owner-controlled `docs/DECISIONS.md`, P4-T6 through P4-T9 are blocked and are not implementation-ready.

## 4. Razorpay documentation verification and feasibility boundary

Official Razorpay documentation was rechecked on **30 November 2026**:

- [Validate and Test Webhooks](https://razorpay.com/docs/webhooks/validate-test) requires HMAC-SHA256 validation over the raw request body, identifies duplicates with `x-razorpay-event-id`, warns that delivery order is not guaranteed and lists blocked local/testing domains. Direct localhost cannot receive provider deliveries.
- [Set Up and Edit Payments Webhooks](https://razorpay.com/docs/webhooks/setup-edit-payments) documents public webhook URLs, recommends HTTPS, separates the webhook secret from the API key secret, requires a 2xx response within five seconds, and documents retries after delivery failure.
- [About Webhooks](https://razorpay.com/docs/webhooks) documents separate Test/Live URLs, Test Mode events for test transactions, ports 80/443, asynchronous delivery and API fetches when current state must be verified.
- [Payments dashboard actions](https://razorpay.com/docs/payments/payments/dashboard) lists `payment.authorized`, `payment.captured` and `payment.failed` and explains that event payloads are historical snapshots; an authorized snapshot can arrive after the payment is already captured.
- [Create an Order](https://razorpay.com/docs/api/orders/create) and [Fetch a Payment With ID](https://razorpay.com/docs/api/payments/fetch-with-id) document the supported API operations that a later, separately authorized Test Mode acceptance run may use.

Documented support is not account-specific evidence. During P4-T1 the owner confirmed that an existing Test Mode key is visible, Add New Webhook is accessible, and `payment.authorized`, `payment.captured` and `payment.failed` are selectable. The same account has an enabled ReclaimRail webhook that must remain untouched. Local availability of the saved Test Mode API secret, a separately accepted ReviewBound endpoint/signing secret, hosted zrok URL acceptance, authenticated status fetch, order/payment creation and provider delivery remain unverified. The concrete candidate and evidence boundaries are recorded in `docs/RAZORPAY_TEST_MODE.md`. No secret was requested, endpoint configured, order/payment created or account changed.

## 5. Proposed task table

| Task | Roadmap status | Purpose | Depends on |
| --- | --- | --- | --- |
| P4-T1 | Required F11 checkpoint | Verify current documentation and account/endpoint feasibility without configuring or transacting. | Phase 3 merge |
| P4-T2 | Required F11 | Build the durable, raw-byte-verified Test Mode webhook inbox and state reducer using local fixtures. | P4-T1 feasible |
| P4-T3 | Required F11 | Add the separate Test Mode evidence/notes API and React view. | P4-T2 |
| P4-T4 | Required F11 evidence | Attempt the authorized real Test Mode delivery path; prove it or classify the exact blocker without treating the blocker as acceptance. | P4-T3 and explicit owner authorization for account changes |
| P4-T5 | Required F10 decision gate | Obtain or decline the explicit analysis-release contract. | Owner review of this draft |
| P4-T6 | Required F10, conditional | Build one fixed, hashed validation aggregate for rules versus frozen model at 0.5%, 1%, 2% and 5%, including amount coverage. | Accepted P4-T5 |
| P4-T7 | Required F10, conditional | Serve immutable measured aggregates and pure assumption-based scenario arithmetic. | P4-T6 |
| P4-T8 | Required F10, conditional | Add the policy-lab UI with measured/assumed separation and provenance. | P4-T7 |
| P4-T9 | Required phase gate, conditional | Clean-checkout integration verification for F10/F11 and Phase 4 report. | P4-T4 and P4-T8 |

The proposed integration-first ordering is P4-T1 → P4-T2 → P4-T3 → P4-T4, while P4-T5 owner review may occur in parallel. If P4-T5 is accepted, continue P4-T6 → P4-T7 → P4-T8, then P4-T9. This ordering is a proposal, not an owner decision.

## 6. Proposed task contracts

### P4-T1 — Test Mode feasibility checkpoint

- **Status:** authorized as a documentation-only checkpoint on 30 November 2026; assessment recorded as conditionally feasible but not fully passed. This status does not authorize P4-T2.
- **Purpose:** decide whether a compliant public HTTPS receiver and the owner's Test Mode account can support the later F11 acceptance path before provider delivery becomes a dependency.
- **Allowed files:** `docs/RAZORPAY_TEST_MODE.md`, `docs/PROGRESS.md`. No source, configuration, secret, account or endpoint change.
- **Behavior/evidence contract:** recheck only official documentation; record URLs and date; select for owner review one concrete public-routing mechanism that can expose only `/webhooks/razorpay` over HTTPS port 443 to the local ASGI application without deploying during this task; record its operator, lifecycle, hostname class and any untracked executable/account prerequisite. The proposed repository path is a pinned Uvicorn process bound to loopback, behind that owner-approved TLS/public route. The proposed status-fetch path is the P4-T2 allowlisted HTTPS client, never a browser call. Record owner-provided yes/no attestations for Test Mode key availability, webhook configuration ability, selectable events and status-fetch permission. Never record a key, signing secret, full payment identity or account credential.
- **Acceptance:** documentation links resolve; documented capabilities are separated from account attestations; the exact ASGI server, public route and provider-fetch ownership are named before P4-T2; every required dependency/config/source file is assigned to P4-T2; a written feasibility verdict names remaining prerequisites and the later authorization boundary. No endpoint is started/configured and no delivery is claimed.
- **Stop conditions:** stop F11 implementation if the account cannot create Test Mode credentials, no compliant receiver is available, or the owner does not authorize later account changes. Record a genuine F11 blocker per D-006; do not simulate provider evidence and call it real.
- **Out of scope:** webhook configuration, deployment, orders/payments, credentials, application code, provider delivery and local services.

### P4-T2 — durable Test Mode webhook inbox and state reducer

- **Purpose:** implement the security and persistence boundary before UI work, using synthetic signed fixtures only.
- **Allowed files:** `requirements.txt` for a pinned Uvicorn dependency only, `.env.example`, `api/config.py`, `api/models.py`, new `api/migrations/0004_test_mode_webhooks.sql`, `api/schemas.py`, `api/main.py`, new `api/routes/webhooks.py`, new `api/repositories/test_mode.py`, new `api/services/test_mode.py`, new `api/providers/__init__.py`, new `api/providers/razorpay.py`, new `pipeline/reconcile_test_mode_events.py`, new `tests/test_test_mode_webhooks.py`, new `tests/test_test_mode_recovery.py`, `tests/test_phase3_schema.py` **only for ordered migration-history/checksum expectations**, `docs/PROGRESS.md`. Phase 3 behavioral assertions may not be removed, weakened or repurposed.
- **Ingress contract:** `POST /webhooks/razorpay` reads request bytes once, validates `X-Razorpay-Signature` with HMAC-SHA256 and constant-time comparison before parsing, and reads `x-razorpay-event-id` as the provider event identity. Secrets come only from local environment variables and are never logged or stored. An altered raw byte sequence must fail against the original signature. Parsing and reserializing is not itself asserted to fail because it may reproduce identical bytes; a test first proves the bytes differ, then expects the original signature to fail.
- **Trusted classification:** `evidence_source` and environment come from validated server-side settings and isolated app construction, never a payload field, query parameter or caller-controlled header. Fixture tests inject `local_fixture` through the application factory and cannot reach the provider-mode route/configuration. `provider_test_mode` requires the provider-mode process, configured expected account fingerprint and provider credential set. A valid signature proves only agreement with the configured secret; it does not by itself prove Test Mode or actual provider delivery.
- **Normalized recovery data:** persist only the server evidence source/environment, event ID, raw-body SHA-256, event type, configured-account fingerprint, provider order/payment IDs, allowlisted entity status, amount/currency where present, provider event/entity timestamps, receipt timestamp, processing state, attempt count, next-attempt time, lease token/expiry, sanitized last error code and row version. Do not persist the raw secret or unbounded raw payload. The migration also explicitly creates append-only `test_mode_notes`, note-idempotency and Test Mode audit storage for P4-T3, separate from payment truth and benchmark tables.
- **Durable states and transactions:** receipt processing states are exactly `received`, `processing`, `applied`, `evaluated_no_change`, `unresolved_retryable` and `unresolved_terminal`; duplicate/conflict is a delivery disposition, not verified provider state. The short ingress transaction validates uniqueness, stores normalized receipt plus a `received` audit and commits before acknowledgement. It performs no provider call. Exact duplicate delivery returns the original durable receipt; different bytes under one event ID fail closed. Storage failure, rollback or an internal four-second receipt deadline returns non-2xx; a committed `received` or `unresolved_retryable` receipt may return 2xx within Razorpay's documented five-second window but must be displayed as unverified/pending, never as current verified state.
- **Recovery command/client:** `api/providers/razorpay.py` owns an allowlisted Test Mode `GET /v1/payments/{id}` client with credentials from environment, a two-second request timeout, sanitized errors and no mutation methods. `pipeline/reconcile_test_mode_events.py` is the only retry trigger; it is an explicit bounded CLI, not a worker. One invocation claims at most 100 due receipts, uses a 60-second lease, makes at most one fetch per receipt outside any database transaction, and applies a five-attempt schedule of immediate, 30 seconds, 2 minutes, 10 minutes and 30 minutes before `unresolved_terminal`. Expired `processing` leases are reclaimable after a crash. A successful later manual invocation may resolve a retryable receipt; there is no invented scheduler or deployment promise.
- **State transaction and concurrency:** after the external call, one short transaction validates the lease/version, acquires stable advisory/entity locks in canonical bytewise order `(environment, account fingerprint, order ID)` then `(environment, account fingerprint, payment ID)`, locks the affected state rows and receipt, and atomically applies state plus audit. Every event-state path uses the same order. Distinct event IDs that affect the same payment/order therefore serialize, not only duplicate requests sharing an event ID. A captured state cannot regress to authorized; stale, contradictory or unknown snapshots become `evaluated_no_change` or unresolved with an explicit reason.
- **Acceptance tests:** altered raw bytes fail against the original signature; wrong/missing/malformed signatures fail before persistence; exact and concurrent duplicates produce one receipt; conflicting duplicate bytes fail closed; controlled separate-connection races for distinct authorized/captured events on the same entity prove lock ordering and one non-regressing durable state; injected failures roll back each receipt or state/audit transaction; timeout, five-attempt exhaustion, expired-lease crash recovery, lost acknowledgement/redelivery and application recreation behave as specified; no external call occurs inside a database transaction; ordinary benchmark schemas/tables remain untouched.
- **Serving path:** the implementation adds only the pinned local Uvicorn ASGI serving capability identified in P4-T1. The owner-approved TLS/public routing mechanism remains an external acceptance prerequisite and is neither deployed nor configured by P4-T2.
- **Real evidence:** none in this task. Fixture classification is trusted local configuration, not a caller claim, and cannot be described as provider delivery.
- **Stop conditions/out of scope:** stop for a task amendment if another dependency, route, provider operation or file is necessary. No public route configuration, real key/secret, benchmark score, payment/order creation, capture/refund/block/hold action, UI, background worker or provider-delivery claim.

### P4-T3 — separate Test Mode evidence and notes view

- **Purpose:** expose durable integration evidence without mixing it with the investigator replay or allowing notes to rewrite payment truth.
- **Allowed files:** `api/schemas.py`, `api/main.py`, `api/routes/webhooks.py`, `api/repositories/test_mode.py`, `api/services/test_mode.py`, new `tests/test_test_mode_view.py`, `web/src/App.tsx`, `web/src/api.ts`, `web/src/types.ts`, `web/src/styles.css`, new `web/src/components/TestModeView.tsx`, new `web/src/components/TestModeView.test.tsx`, new `web/tests/test_mode.spec.ts`, `docs/PROGRESS.md`.
- **Contract:** add allowlisted paginated event/timeline reads and an append-only human-note mutation backed by P4-T2's dedicated `test_mode_notes`, note-idempotency and audit tables. A note uses a stable idempotency key plus exact payload digest; note, idempotency receipt and audit commit in one transaction. Responses show configured environment/evidence source, event type/ID digest, minimized provider reference, provider state, state-source time, receipt time, processing state, duplicate disposition and audit receipt. A durable unresolved receipt is labeled unresolved and is not rendered as verified state. Raw payloads, secrets, credentials and benchmark fields never return. Notes remain structurally and visually separate from provider truth.
- **Acceptance tests:** backend tests prove note/idempotency/audit atomicity, duplicate/concurrent note behavior, rollback and inability to modify provider fields; fixture timelines show exact duplicate, delayed event, evaluated-without-regression, expired-lease recovery and unresolved exhaustion; source classification cannot be supplied by a request; stale frontend requests cannot populate a different record; sanitized failures reveal no payload/secret; replay screens/types contain no Test Mode state and Test Mode screens contain no risk score, label, precision/recall or payment-action control.
- **Real evidence:** browser acceptance uses local fixtures and is labeled as such. It proves the product flow, not provider delivery.
- **Stop conditions/out of scope:** no capture/refund/block/hold/fulfilment, benchmark scoring, account configuration, deployment or claim of real webhook receipt.

### P4-T4 — real Test Mode delivery and resilience evidence

- **Purpose:** establish the F11 provider integration proof only after the receiver exists and the owner separately authorizes account operations.
- **Allowed files:** new `tests/test_test_mode_integration.py`, existing `web/tests/test_mode.spec.ts`, new `docs/PHASE_4_TEST_MODE_RESULTS.md`, `docs/RAZORPAY_TEST_MODE.md`, `docs/PROGRESS.md`. Product-source defects require an explicit task amendment before any other file changes.
- **Contract:** verification uses only the Uvicorn serving path, provider-fetch client and approved public route already named/implemented by P4-T1/P4-T2; P4-T4 cannot add a dependency, configuration surface, source file or deployment mechanism silently. Use Test Mode credentials only from local environment variables. Configure only the approved Test Mode webhook/events at the approved public HTTPS endpoint, create one minimal Test Mode order and simulated payment through documented flows, receive at least one provider-sent event, and reconcile it to the Test Mode dashboard plus current provider fetch when available.
- **Evidence classification:** actual provider delivery requires all of: the server-side `provider_test_mode` configuration, configured-account fingerprint match, owner-authorized Test Mode dashboard endpoint/event configuration recorded without secrets, a provider event ID received at that endpoint, and correlation to the created Test Mode order/payment through the dashboard or allowlisted fetch. Signature validity alone is insufficient. Locally signed invalid/duplicate/out-of-order/storage-failure fixtures run through isolated `local_fixture` configuration and are reported separately.
- **Acceptance:** report redacted event types, counts, timestamps, state transitions, receipt/audit IDs and the evidence used for classification; prove one real provider delivery, fetch/retry behavior, restart recovery and separate evidence view. Locally exercise invalid signature, duplicate, distinct-event concurrency, lost response/storage failure and delayed/out-of-order paths. Do not claim Razorpay sent a failure pattern unless it actually did.
- **Stop conditions:** if endpoint acceptance, delivery, credential permission or status fetch fails, record the exact account/provider blocker and stop. That result is honest F11 feasibility evidence but leaves F11 **partial/blocked**; it does not satisfy real-delivery acceptance and cannot produce a Phase 4 pass. Do not use Live Mode, bypass protections, expose secrets, repeatedly create payments or substitute fixture evidence.
- **Out of scope:** live money, payment actions, production deployment, benchmark scoring and Phase 4 policy analysis.

### P4-T5 — analysis-release owner decision gate

- **Purpose:** explicitly choose Choice A, Choice B with a concrete reviewed release condition, or reject the proposed analysis before label-derived policy-lab work.
- **Allowed files:** `docs/DECISIONS.md` **only after explicit owner acceptance**, `docs/phases/phase-4.md`, `docs/PROGRESS.md`. If declined, do not edit `docs/DECISIONS.md` and record the blocker only in progress/spec.
- **Acceptance:** the recorded decision fixes the choice, cohort, exact rankers/functions/artifacts, capacities, public field schema, amount handling, uncertainty derivation, release condition/granularity, provenance and prohibited outputs. It explicitly acknowledges the all-but-one, exact-amount and cross-capacity/ranker differencing risks; distinguishes unchanged replay enforcement from knowledge released independently; states that UI separation/direct-join prevention is not an inference guarantee; and confirms that replay completion grants no analysis authority.
- **Stop conditions/out of scope:** no owner acceptance means P4-T6 through P4-T9 remain blocked. No data access, artifact creation, API/UI change or inferred authorization.

### P4-T6 — frozen policy-lab aggregate and amount coverage

- **Purpose:** reuse frozen evidence and derive only missing approved aggregates for the required F10 comparison.
- **Allowed files:** new `pipeline/build_policy_lab.py`, `pipeline/metrics.py`, new `tests/test_policy_lab_artifact.py`, new `docs/PHASE_4_POLICY_LAB_RESULTS.md`, `docs/PROGRESS.md`. Generated artifacts remain ignored. Any additional input/output file requires a task amendment.
- **Contract:** first verify the exact P1-T5 `historical_amount_rule` report, P2-T2 `lightgbm_selected_626` report and P2-T4 selection hashes and reuse their point counts, existing LightGBM intervals, queue digests and ceiling values. Only if P4-T5's accepted choice/release condition permits the candidate field schema may the task run `core.rules.rank_rule` (`amount-relative-v1`) and the frozen LightGBM in inference-only mode on validation days 102–140, allocate identical daily slots at 0.5%, 1%, 2% and 5%, verify frozen counts/digests, and create one atomic immutable aggregate release. Choice B without a satisfied release condition stops before benchmark access.
- **Measured fields:** only the exact accepted subset of section 3's candidate schema. If authorized, this includes cohort/day count, positives, reviewed, found positive labels, unnecessary reviews, missed positive labels, precision, recall, FP/1,000, capacity ceiling, adjacent-capacity marginal counts, amount coverage and provenance/hashes. Actual observed marginal yield is reported even when it is not diminishing.
- **Uncertainty:** reuse P2-T4's existing LightGBM absolute interval fields. Do not mislabel its paired LightGBM-minus-logistic/tree fields as rules comparisons. If the accepted schema requires rules-versus-LightGBM uncertainty, derive only precision/recall/FP-per-1,000 aggregate point/95% interval fields from the two frozen daily selections with the established 2,000-draw, seed-`20261126`, 39-day sampled-day matrix. Bootstrap draws sum already fixed daily confusion counts; they neither fit models nor reallocate queues.
- **Amounts:** separately count nonmissing and missing `TransactionAmt` for cohort positives, found positives, missed positives and unnecessary reviews. Sum only known finite amounts. Require known found + known missed = known total positive amount and matching missing-count reconciliation. Never impute a missing amount as zero. Label all benchmark amounts `dataset USD`; they are associated amounts, not loss or savings.
- **Acceptance tests/evidence:** the owner decision and release condition are checked before label access; hand-worked equal-capacity/tie/bootstrap fixtures pass; eligible-ID filtering precedes label access; exact ranker/day slot equality and frozen digest/count verification hold; missing-vs-zero amount and amount/count reconciliation pass; output schema rejects every unaccepted field; atomic write/resume or fail-closed behavior holds; no IDs/row labels/scores enter the public release; no fit/search/calibration/final-test call occurs. Record which fields were reused and whether any new inference/bootstrap was actually necessary.
- **Stop conditions/out of scope:** stop on absent/ambiguous P4-T5 decision, unmet Choice B condition, artifact/hash/cohort mismatch, queue-digest mismatch, unaccepted output field or inability to reconcile amount coverage. No claim that fixed cells prevent inference; no active replay mutation, new model, capacity selection, final-test access or financial claim.

### P4-T7 — immutable policy and scenario API

- **Purpose:** serve the accepted measured release and compute transparent assumptions without persisting or presenting them as evidence.
- **Allowed files:** `api/config.py`, `api/schemas.py`, `api/main.py`, new `api/routes/policies.py`, new `api/services/policy_lab.py`, new `tests/test_policy_lab_api.py`, `docs/PROGRESS.md`.
- **Contract:** `GET /evaluations/{release_id}` returns only the exact owner-authorized field schema after manifest/hash and release-condition verification. `POST /policies/simulate` accepts a release ID, ranker/capacity cell and nonnegative assumed review cost, false-positive friction and effective prevention fraction constrained to 0–1. It cannot accept dates, arbitrary filters, row IDs or alternate cohorts. API isolation from replay prevents a direct replay-endpoint bypass but is not represented as protection against inference from the published values.
- **Scenario arithmetic:** `estimated scenario value = prevention_fraction × known found-positive dataset-USD amount − review_cost × reviews − false_positive_friction × unnecessary_reviews`. Inputs and every term remain visible. If amount coverage is incomplete, the result is explicitly incomplete and no missing amount is treated as zero; an additional missing-amount assumption would require owner authorization.
- **Marginal break-even:** for adjacent bands use incremental known found-positive amount and incremental costs. Tests cover normal arithmetic; zero incremental amount with positive cost (no finite break-even); zero amount and zero cost (undefined/indifferent); zero cost with positive amount (0%); a required prevention fraction above 100% (impossible under the allowed domain); and a nonpositive incremental cost (already non-worse at 0%, stated without pretending causality).
- **Acceptance:** hand-calculated fixtures match exactly; zero denominators stay `null`/undefined rather than zero; malformed/impossible assumptions fail clearly; measured artifact fields cannot be overridden; no output exceeds the accepted P4-T5 schema/release condition; responses state the owner-authorized analysis boundary and say scenario estimate, never observed savings or guaranteed privacy.
- **Stop conditions/out of scope:** no unapproved release, persistence of user assumptions as benchmark truth, replay mutation, Test Mode combination, currency conversion, payment action or final-test data.

### P4-T8 — policy-lab interface

- **Purpose:** make equal-capacity trade-offs and assumptions inspectable without turning the application into a generic dashboard.
- **Allowed files:** `web/src/App.tsx`, `web/src/api.ts`, `web/src/types.ts`, `web/src/styles.css`, new `web/src/components/PolicyLab.tsx`, new `web/src/components/PolicyLab.test.tsx`, new `web/tests/policy_lab.spec.ts`, `docs/PROGRESS.md`.
- **Contract:** a separate Policy Lab view shows rules and frozen model side-by-side at 0.5%, 1%, 2% and 5%; identical daily slots; counts, intervals, ceiling/headroom, marginal yield, amount coverage and full provenance. A visually separate scenario panel shows editable assumptions, formula terms, break-even state and `dataset USD` limitations. The frozen 1% replay is labeled and never changed by a simulation.
- **Acceptance:** component/browser tests prove capacity switching changes only the displayed artifact cell; rules/model reviewed counts match at every capacity; measured and assumed regions remain semantically labeled; missing/undefined/impossible states render honestly; stale responses cannot cross release/scenario ownership; no case ID or selected-outcome aggregate is added to replay contracts; the page states that separately published aggregates may enable inference under the accepted owner choice; permanent uncalibrated/retrospective limitations remain visible.
- **Stop conditions/out of scope:** no active replay reallocation, arbitrary filters, saved merchant-budget claim, daily selected-positive panel, evidence walkthrough, stability panel, Test Mode mixing or financial-savings language.

### P4-T9 — Phase 4 integration verification and gate

- **Purpose:** verify the accepted F10/F11 implementation from a clean checkout without repeating model selection or Phase 3 replay experiments.
- **Allowed files:** new `tests/test_phase4_integration.py`, existing `web/tests/test_mode.spec.ts`, existing `web/tests/policy_lab.spec.ts`, new `docs/PHASE_4_RESULTS.md`, `docs/PROGRESS.md`. Product defects require an explicit amendment.
- **Acceptance:** complete backend/schema tests, frontend typecheck/tests/build and browser flows pass; manifest/hash/release scans enforce the accepted owner field schema/condition without claiming non-inference; policy comparisons reconcile to frozen evidence and never mutate the 1% replay; scenario arithmetic passes hand-worked edge cases; webhook raw-byte signature, duplicate and distinct-same-entity concurrency, transaction rollback, lease/timeout/exhaustion, lost-response recovery, restart and out-of-order tests pass; trusted server classification distinguishes provider evidence from fixtures; both views retain provenance and limitations.
- **Real evidence/status:** cite P4-T4's redacted provider result or exact feasibility blocker, never manufacture a pass. Real provider delivery plus the required local resilience evidence is necessary for F11 complete. A documented blocker yields **F11 partial/blocked**; even if F10 passes, the Phase 4 result is **partial/blocked**, not a gate pass. Record clean-checkout commands, versions, hashes, aggregate counts, schema evidence, audit/restart evidence, resource observations and limitations.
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

Subject to owner approval of this specification and an explicit P4-T5 choice/release condition, Phase 4 passes only when:

1. rules and the frozen model are compared at identical daily capacity at all four approved validation capacities only under the owner-authorized field schema/release condition, with the inference risk stated rather than claimed away;
2. measured counts/amount coverage/uncertainty and assumption-based scenario terms remain visibly and structurally separate, with edge cases handled honestly, replay endpoint decision/reveal enforcement unchanged, and independently published knowledge distinguished from direct replay leakage;
3. the active frozen 1% replay and every Phase 3 outcome-release protection remain unchanged;
4. a separate Test Mode view durably demonstrates raw-byte signature verification, duplicate safety, transactional state/audit, recovery, delayed/out-of-order correctness and explicit unresolved states;
5. at least one real Test Mode provider delivery is established through trusted server configuration, account/environment evidence and provider correlation, while local failure evidence remains classified as fixtures; and
6. no final-test label, model fit, payment action, financial-savings claim or optional feature enters the gate.

A genuine real-delivery feasibility blocker must be disclosed and preserved, but it leaves F11 and Phase 4 partial/blocked and does not satisfy item 5. P4-T1 alone was separately authorized and remains conditionally feasible/not fully passed; no P4-T2 or later task, analysis-release choice or Phase 4 implementation is authorized.
