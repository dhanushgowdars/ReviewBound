# Razorpay Test Mode boundary

**Status (26 November 2026): documentation feasibility checked; account-level configuration and live Test Mode event receipt unverified.** This is an integration proof, not a fraud evaluation.

## Supported demonstration path

1. Use the owner's Razorpay **Test Mode** account and test keys only. Create a test order through the supported Orders API and complete a simulated payment through the test checkout. Keep credentials and webhook secret in local environment variables, never in source control. Razorpay's [testing guidance](https://razorpay.com/blog/payment-gateway-testing) describes simulated transactions and current-state checks; the [Python integration guide](https://hdfcbank-collectnow-docs.razorpay.com/payments/server-integration/python/integration-steps/) describes a test order and mock payment flow.
2. Configure a Test Mode webhook for the supported payment/order event types to a reachable HTTPS endpoint. A local service cannot receive a remote webhook at `localhost` without an approved, reachable exposure method. Do not assume a tunneling provider works; check account and endpoint constraints when deploying the adapter. See [webhook testing](https://hdfcbank-collectnow-docs.razorpay.com/webhooks/validate-test/).
3. Verify `X-Razorpay-Signature` over the **raw request bytes** with the configured webhook secret before parsing or storing an accepted event. Reject invalid signatures. If a secret rotates, account for retries signed by the earlier secret under a bounded rotation policy.
4. Use `x-razorpay-event-id` as a unique deduplication key in the `webhook_events` table. Repeated delivery is expected. Make the downstream state update idempotent as well. See [validation and idempotency](https://hdfcbank-collectnow-docs.razorpay.com/webhooks/validate-test/).
5. Store the received event and its processing state. Payment/order truth is obtained from verified event snapshots and, when needed, a current-status fetch. Webhook delivery order is not guaranteed: `payment.authorized` can arrive after `payment.captured`. An old authorized snapshot never demotes a captured state. See [payment event snapshots](https://hdfcbank-collectnow-docs.razorpay.com/webhooks/payments/) and [webhook order](https://hdfcbank-collectnow-docs.razorpay.com/webhooks/validate-test/).
6. Display test order/payment state and a separate human review note in the Test Mode screen. There is no benchmark-model score and no action that captures, refunds, blocks, or holds a payment. A webhook is asynchronous and does **not** provide a guaranteed decision point before capture.

## Why this stays separate from the benchmark

IEEE-CIS has masked transaction/identity features, a historical `isFraud` label, relative time and dataset USD amounts. Razorpay Test Mode exposes simulated payment/order events but no real fraud outcome and a different field schema. A Test Mode event cannot be fed through the IEEE-CIS model or counted as a true/false positive. The adapter validates **event handling**, while the frozen held-out IEEE-CIS run validates **fraud-label ranking**.

## Account-specific prerequisites still to verify

| Requirement | Current state |
| --- | --- |
| Owner's Test Mode access and key availability | Not checked; never request keys in chat |
| Test order and simulated payment completed | Not attempted |
| Test webhook configured to reachable endpoint | Not attempted |
| Webhook signing secret and rotation plan | Not configured |
| Account capture settings and observed event sequence | Not checked; no pre-capture intervention claim |

## Acceptance tests for F11

- Valid raw-body HMAC accepted; tampered body or wrong signature rejected without state change.
- Same event ID delivered twice creates one accepted record and one effective state update.
- `captured` followed by delayed `authorized` keeps the verified captured state.
- Unknown or temporarily unavailable current state is shown as unresolved, never guessed.
- Test Mode records are never joined into benchmark evaluation runs or shown as fraud-accuracy evidence.

No real payments, manual capture, refunds, or live credentials are required for this product.
