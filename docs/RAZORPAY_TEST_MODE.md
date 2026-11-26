# Razorpay Test Mode boundary

**Status (26 November 2026): Test Mode dashboard access confirmed; integration unverified.** The owner saw Test Mode enabled and links for API keys, Webhooks, and Capture and refund settings. This confirms the presence of those settings pages only. No key value, selected capture policy, configured webhook, test order, test payment, or received event has been verified. This is an integration boundary, not a fraud evaluation.

## Supported demonstration path

1. In a later integration task, use the owner's Razorpay **Test Mode** account and test keys only, create a test order through the supported Orders API, and complete a simulated payment through test checkout. This has not been attempted in P0-T5. Keep credentials and webhook secret in local environment variables, never in source control. Razorpay's [testing guidance](https://razorpay.com/blog/payment-gateway-testing) describes simulated transactions and current-state checks.
2. Configure a separate Test Mode webhook for selected payment/order events only when a receiver is ready. Razorpay's current [setup guide](https://razorpay.com/docs/webhooks/setup-edit-payments) requires a **public URL**, recommends HTTPS, and rejects direct `localhost`; its [webhook overview](https://razorpay.com/docs/webhooks) restricts webhook URLs to ports **80 or 443**. The current [test guide](https://razorpay.com/docs/webhooks/validate-test) lists blocked local and third-party testing domains, including some common tunnel domains. Check any proposed endpoint against the current list and the owner's dashboard before relying on it; no endpoint or tunnel is selected or verified here.
3. Verify `X-Razorpay-Signature` over the **raw request bytes** with the configured webhook secret before parsing or storing an accepted event. Reject invalid signatures. If a secret rotates, account for retries signed by the earlier secret under a bounded rotation policy. See Razorpay's [raw-body validation guidance](https://razorpay.com/docs/webhooks/validate-test).
4. Use `x-razorpay-event-id` as a unique deduplication key in the `webhook_events` table. Repeated delivery is expected. Make the downstream state update idempotent as well. See [validation and idempotency](https://razorpay.com/docs/webhooks/validate-test).
5. Store the received event and its processing state. Payment/order truth is obtained from verified event snapshots and, when needed, a current-status fetch. Webhook delivery order is not guaranteed: `payment.authorized` can arrive after `payment.captured`. An old authorized snapshot never demotes a captured state. See [payment event snapshots](https://razorpay.com/docs/payments/payments/dashboard/) and [webhook order](https://razorpay.com/docs/webhooks/validate-test).
6. Display test order/payment state and a separate human review note in the Test Mode screen. There is no benchmark-model score and no action that captures, refunds, blocks, or holds a payment. A webhook is asynchronous and does **not** provide a guaranteed decision point before capture.

## Why this stays separate from the benchmark

IEEE-CIS has masked transaction/identity features, a historical `isFraud` label, relative time and dataset USD amounts. Razorpay Test Mode exposes simulated payment/order events but no real fraud outcome and a different field schema. A Test Mode event cannot be fed through the IEEE-CIS model or counted as a true/false positive. The adapter validates **event handling**, while the frozen held-out IEEE-CIS run validates **fraud-label ranking**.

## Account-specific prerequisites still to verify

| Requirement | Current state |
| --- | --- |
| Owner's Test Mode dashboard access | Owner confirmed Test Mode enabled on 26 November 2026 |
| API keys page | Link visible; no key value or key availability verified; never request keys in chat |
| Webhooks page | Link visible; no webhook configuration, endpoint, subscribed events, or delivery verified |
| Capture and refund settings page | Link visible; selected capture policy and behavior not checked |
| Test order and simulated payment completed | Not attempted |
| Test webhook configured to reachable endpoint | Not attempted; endpoint restrictions require a later account-level check |
| Webhook signing secret and rotation plan | Not verified |
| Received Test Mode event and event sequence | None verified; no pre-capture intervention claim |

## Acceptance tests for F11

- Valid raw-body HMAC accepted; tampered body or wrong signature rejected without state change.
- Same event ID delivered twice creates one accepted record and one effective state update.
- `captured` followed by delayed `authorized` keeps the verified captured state.
- Unknown or temporarily unavailable current state is shown as unresolved, never guessed.
- Test Mode records are never joined into benchmark evaluation runs or shown as fraud-accuracy evidence.
- The final walkthrough includes one graceful-failure example: an invalid signature is rejected or a duplicate event is safely ignored, with a sanitized audit record and no repeated state change.

No real payments, manual capture, refunds, or live credentials are required for this product.
