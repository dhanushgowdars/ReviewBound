# Razorpay Test Mode integration record

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](README.md).

**Status (1 December 2026, P4-T4): PASS.** One ₹1 INR Test Mode order, a separately authorized successful Checkout attempt against that same order, two provider-delivered and signature-validated receipts, bounded read-only recovery, non-regressing captured state and the separate evidence view were verified. Full sanitized evidence is recorded in `docs/PHASE_4_TEST_MODE_RESULTS.md`. This is evidence of integration behaviour, not a fraud evaluation or a claim of financial benefit.

The first section below records the verified result. The later sections are the planning and feasibility record of 30 November 2026 (P4-T1), kept as written at that date.

## P4-T4 verified result — 1 December 2026

- The first Checkout attempt created a non-terminal `Created` payment entity but did not complete. No `payment.failed` delivery was observed or claimed.
- One separately authorized attempt reused the same order and completed successfully; no second order was created.
- Razorpay delivered `payment.captured` before `payment.authorized`. Both raw-body signatures validated and both distinct receipts persisted exactly once.
- Both receipts reconciled to one order/payment under the configured `test` / `provider_test_mode` / account-fingerprint scope. Authorized finished as `verified_applied`; captured finished as `verified_no_change`; the durable provider state remained `captured`.
- Final counts were processed 2, unresolved 0, pending 0, recovery-required 0 and cross-scope 0.
- A receiver launch initially supplied `DATABASE_URL` instead of ReviewBound's `REVIEWBOUND_DATABASE_URL`. Stale proxy variables also initially blocked provider reads. Both were corrected only in the relevant local processes; no tracked or global configuration changed.
- Focused recovery tests passed 11/11 in 5.317 seconds. The temporary webhook and every disposable local resource were removed. No resource of any other project was changed.

No secret, complete provider identifier, customer contact detail or complete public URL of this run is retained in tracked evidence.

## Official documentation recheck — 30 November 2026

- Razorpay's [Validate and Test Webhooks](https://razorpay.com/docs/webhooks/validate-test) says Test Mode transactions can trigger test webhooks; direct localhost cannot receive them; several testing/tunnel domains are blocked; zrok is the documented localhost-tunnel suggestion; signatures use HMAC-SHA256 over the raw request body; `x-razorpay-event-id` identifies duplicates; and event delivery order is not guaranteed.
- [Set Up and Edit Payments Webhooks](https://razorpay.com/docs/webhooks/setup-edit-payments) requires a public URL, recommends HTTPS, provides selectable active events, and treats a non-2xx response or a response outside five seconds as a delivery failure. The webhook secret is distinct from the API key secret and must remain private.
- [About Webhooks](https://razorpay.com/docs/webhooks) documents separate Test/Live webhook URLs, ports 80/443, asynchronous delivery and a current API fetch when state must be verified.
- [Fetch a Payment With ID](https://razorpay.com/docs/api/payments/fetch-with-id) documents the read-only `GET /v1/payments/{id}` operation proposed for later status reconciliation. P4-T1 did not call it.

These pages establish documented product behavior, not acceptance by this account or proof of a provider delivery.

## Concrete public HTTPS routing candidate

**Candidate, not account-accepted:** hosted `myzrok.io` public sharing through `zrok2`.

| Property | P4-T1 evidence and boundary |
| --- | --- |
| Operator | NetFoundry operates the hosted `myzrok.io` infrastructure; zrok is open source and self-hostable. [Get started with zrok](https://netfoundry.io/docs/zrok/get-started/) distinguishes hosted NetFoundry operation from self-hosting. ReviewBound proposes the hosted option only; nothing was installed or registered in P4-T1. |
| Prerequisites | A separate zrok account/token, the `zrok2` Windows command, an enabled local zrok environment, outbound connectivity and a local HTTP listener. NetFoundry documents the [account token](https://netfoundry.io/docs/zrok/get-started/get-token/), [Windows installation](https://netfoundry.io/docs/zrok/get-started/install-zrok2/) and [environment enablement](https://netfoundry.io/docs/zrok/get-started/enable-env/). A zrok token is a zrok credential, not a Razorpay credential, and must not enter Git. |
| Lifecycle | `zrok2 share public` runs in the foreground. The share exists while the command runs and is torn down when it stops; the assigned URL then stops working. NetFoundry describes this as ephemeral by default in [Create your first share](https://netfoundry.io/docs/zrok/get-started/create-share/). No agent, reserved name or persistent share is proposed for the bounded acceptance run. |
| Exposure | A public share is reachable from the general internet and proxy mode forwards the whole local HTTP listener. Anyone with the URL can reach that listener. See [Public shares](https://netfoundry.io/docs/zrok/concepts/public-shares/) and [Share an HTTP service](https://netfoundry.io/docs/zrok/how-tos/shares/share-http-proxy/). Signature verification remains mandatory; a hard-to-guess URL is not authentication. |
| Limits | Hosted shares are subject to subscription, bandwidth and per-IP/per-share rate limits documented in [Service limits](https://netfoundry.io/docs/zrok/myzrok/service-limits/). These limits are acceptable for a bounded test candidate but have not been exercised. |
| Account acceptance | Unknown. Razorpay currently recommends zrok, but this account has not attempted to save a zrok URL. No endpoint was configured in P4-T1. |

### Proposed local path, not implemented

1. A future P4-T2 amendment would add a dedicated `api/webhook_app.py` FastAPI application containing only `POST /webhooks/razorpay`, with OpenAPI/docs disabled and every other path returning `404`. This prevents the zrok proxy from exposing replay, case or policy routes. The existing P4-T2 draft allowlist does not yet name this file, so the task must be explicitly amended and reviewed before implementation.
2. P4-T2 would pin Uvicorn, bind this dedicated application to a loopback-only port and keep the general ReviewBound API on its separate listener. Neither Uvicorn nor zrok was installed or started in P4-T1.
3. For a later separately authorized P4-T4 run, an ephemeral hosted zrok public share would forward only that dedicated loopback listener. The dashboard URL would use the assigned HTTPS origin plus `/webhooks/razorpay`. URL acceptance remains untested.
4. The proposed provider-fetch path remains the revised specification's read-only `api/providers/razorpay.py` client for `GET /v1/payments/{id}`, invoked only by the bounded `pipeline/reconcile_test_mode_events.py` command with a two-second timeout and credentials from local environment variables. No provider client, command or authenticated call exists yet.

This candidate is documented as technically plausible. It is not a selected deployment platform, an accepted account endpoint or evidence that provider delivery works.

## Supported demonstration path

1. In a later integration task, use a Razorpay **Test Mode** account and test keys only, create a test order through the supported Orders API, and complete a simulated payment through test checkout. This has not been attempted in P0-T5. Keep credentials and webhook secret in local environment variables, never in source control. Razorpay's [testing guidance](https://razorpay.com/blog/payment-gateway-testing) describes simulated transactions and current-state checks.
2. Configure a new, separate Test Mode webhook for selected payment/order events only when a receiver is ready and a later task explicitly authorizes the account change. Do not inspect, edit, disable or reuse the webhook of any other project. Razorpay's current [setup guide](https://razorpay.com/docs/webhooks/setup-edit-payments) requires a **public URL**, recommends HTTPS, and rejects direct `localhost`; its [webhook overview](https://razorpay.com/docs/webhooks) restricts webhook URLs to ports **80 or 443**. The current [test guide](https://razorpay.com/docs/webhooks/validate-test) lists blocked local and third-party testing domains and recommends zrok for localhost testing. Hosted zrok is the documented P4-T1 candidate, but its URL is not accepted or verified for this account.
3. Verify `X-Razorpay-Signature` over the **raw request bytes** with the configured webhook secret before parsing or storing an accepted event. Reject invalid signatures. If a secret rotates, account for retries signed by the earlier secret under a bounded rotation policy. See Razorpay's [raw-body validation guidance](https://razorpay.com/docs/webhooks/validate-test).
4. Use `x-razorpay-event-id` as a unique deduplication key in the `webhook_events` table. Repeated delivery is expected. Make the downstream state update idempotent as well. See [validation and idempotency](https://razorpay.com/docs/webhooks/validate-test).
5. Store the received event and its processing state. Payment/order truth is obtained from verified event snapshots and, when needed, a current-status fetch. Webhook delivery order is not guaranteed: `payment.authorized` can arrive after `payment.captured`. An old authorized snapshot never demotes a captured state. See [payment event snapshots](https://razorpay.com/docs/payments/payments/dashboard/) and [webhook order](https://razorpay.com/docs/webhooks/validate-test).
6. Display test order/payment state and a separate human review note in the Test Mode screen. There is no benchmark-model score and no action that captures, refunds, blocks, or holds a payment. A webhook is asynchronous and does **not** provide a guaranteed decision point before capture.

## Separation from the benchmark

IEEE-CIS has masked transaction/identity features, a historical `isFraud` label, relative time and dataset USD amounts. Razorpay Test Mode exposes simulated payment/order events but no real fraud outcome and a different field schema. A Test Mode event cannot be fed through the IEEE-CIS model or counted as a true/false positive. The adapter validates **event handling**, while the frozen held-out IEEE-CIS run validates **fraud-label ranking**.

## Account facts and unverified prerequisites at P4-T1

| Requirement | State at P4-T1 |
| --- | --- |
| Selected ReviewBound account/key | The project owner reported generating a new Test Mode key for ReviewBound and storing it privately. No credential was displayed, read, imported or tested. |
| Selected account webhook settings/events | Unknown. Earlier access and selectable-event observations were made against a separate, unrelated account and cannot be attributed to this account. No ReviewBound webhook was created. |
| Separate, unrelated account and webhook | Out of scope. That account, key and webhook must remain unchanged and uninspected. |
| Selected account capture/refund settings | Unknown; earlier settings-page visibility belonged to the separate, unrelated account |
| Test order and simulated payment completed | Not attempted |
| Hosted zrok URL accepted by Razorpay | Unknown; not attempted. Current documentation supports zrok as a candidate, but only an authorized account-level configuration attempt can establish acceptance. |
| Authenticated payment-status fetch | Unknown; no API call attempted and local saved-secret availability is unverified. No account restriction is known. |
| Test webhook configured to reachable endpoint | Not attempted; prohibited during P4-T1 |
| New ReviewBound webhook signing secret and rotation plan | Not created or verified; prohibited during P4-T1 |
| Received Test Mode event and event sequence | None verified; no pre-capture intervention claim |

## P4-T1 verdict and next action

- **Documented feasibility:** supported. Official Razorpay documentation provides Test Mode webhooks, raw-body signature verification, duplicate/event-order guidance, public HTTPS requirements and a read-only payment fetch. Razorpay explicitly names zrok for localhost testing, and NetFoundry documents a hosted ephemeral public HTTPS share.
- **Account-attested readiness:** partial. A newly generated Test Mode key is privately stored for ReviewBound; its validity has not been tested. Earlier webhook-setting observations belong to the separate, unrelated account and provide no readiness evidence for the selected account.
- **Unknown prerequisites:** credential validity; selected-account webhook/event access; hosted zrok URL acceptance; authenticated `GET /v1/payments/{id}` access; a separately authorized ReviewBound webhook/secret; and actual provider delivery.
- **Concrete blocker:** none demonstrated. The unknown prerequisites remain open questions. The webhook of the unrelated account must be preserved and is not a blocker, provided ReviewBound later receives a separate webhook.
- **Verdict:** **local fixture implementation may proceed; real account feasibility and integration are not passed.** The new private credential report removes the earlier saved-secret availability question but does not establish validity, endpoint acceptance, fetch access or delivery.
- **Next action at that date:** complete P4-T2 with synthetic signed fixtures only. Credential validation, selected-account dashboard observations, zrok URL acceptance, new webhook creation, authenticated fetch and provider delivery remain later explicitly authorized P4-T4 checks.

The unresolved Phase 4 analysis-release choice is unrelated to this verdict and remains untouched.

## Acceptance tests for F11

- Valid raw-body HMAC accepted; tampered body or wrong signature rejected without state change.
- Same event ID delivered twice creates one accepted record and one effective state update.
- `captured` followed by delayed `authorized` keeps the verified captured state.
- Unknown or temporarily unavailable current state is shown as unresolved, never guessed.
- Test Mode records are never joined into benchmark evaluation runs or shown as fraud-accuracy evidence.
- The final walkthrough includes one graceful-failure example: an invalid signature is rejected or a duplicate event is safely ignored, with a sanitized audit record and no repeated state change.

No real payments, manual capture, refunds, or live credentials are required for this product.
