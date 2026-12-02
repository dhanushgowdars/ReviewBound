# Phase 4 Razorpay Test Mode verification

**Task:** P4-T4 — real Test Mode delivery and resilience evidence

**Date:** 1 December 2026

**Starting commit:** `28e130061c41250104ec6bff8046a1b1ee2b7260`

**Verdict:** PASS

## Authorization and isolation

The bounded exercise used the owner's ReviewBound Razorpay account in Test Mode, one ₹1 INR order and local process environment variables. It did not use Live Mode for the accepted transaction, access final-test labels, score a payment, or perform a capture, refund, hold or replay. Test Mode evidence remained separate from the IEEE-CIS benchmark. Every ReclaimRail resource remained untouched.

No credential, signature, complete provider identifier, customer contact detail or complete public webhook URL is recorded here. Identifier references below are SHA-256 prefixes only.

## Provider exercise

- Exactly one ₹1 INR Test Mode order was created.
- The first Checkout attempt created a non-terminal `Created` payment entity but did not complete. There is no evidence that this attempt emitted `payment.failed`.
- The owner separately authorized one additional Checkout attempt against the same existing order. It completed successfully; no second order was created.
- Razorpay delivered `payment.captured` before `payment.authorized` through the configured Test Mode webhook.
- Both raw-body signatures validated, and both distinct event receipts persisted exactly once.
- Both receipts correlated to the same order and payment through the configured account scope and bounded read-only payment fetches.

Sanitized correlation:

| Reference | SHA-256 prefix |
| --- | --- |
| Order | `0e88189b71c564bb` |
| Payment | `fcf3cfe26831114a` |
| Captured event | `742bca2bd6cb4f20` |
| Authorized event | `83b50112d4aca83c` |

## Processing and recovery

The provider delivered captured before authorized. The first recovery read was initially unavailable, leaving captured explicitly retryable rather than inventing state. After transport correction, the normal bounded recovery path made two authenticated read-only payment fetches with no automatic retry:

| Event | Final receipt state | Evidence classification |
| --- | --- | --- |
| `payment.authorized` | `applied` | `verified_applied` |
| `payment.captured` | `evaluated_no_change` | `verified_no_change` |

Both events reconciled to one durable payment/order state. The final durable provider state was `captured`; delayed authorized evidence did not regress it.

Final counts were:

- processed: 2;
- unresolved: 0;
- pending: 0;
- recovery-required: 0;
- cross-account/source: 0.

Both receipts appeared in the separate Test Mode evidence view under the trusted `test` / `provider_test_mode` / configured-account scope. Human notes remained separate from provider truth.

## Execution issues and corrections

Two local execution defects were diagnosed without changing application source or global configuration:

1. The receiver initially received the disposable database URL as `DATABASE_URL`, while ReviewBound reads `REVIEWBOUND_DATABASE_URL`. Provider deliveries reached the receiver but received sanitized HTTP 503 responses and no receipt was persisted. The receiver was restarted with the correct process-local variable; Razorpay's automatic retry then received HTTP 201 for both events.
2. Stale `HTTP_PROXY`, `HTTPS_PROXY` and `ALL_PROXY` endpoints initially blocked provider reads. DNS and direct TCP/TLS transport were checked without calling a provider API. Only the bounded recovery subprocess cleared the stale proxy variables and added a direct `NO_PROXY` target. No global or user proxy setting changed.

These were local launch/transport configuration issues, not ingestion or provider-account defects.

## Validation

- Local and public invalid-signature probes returned HTTP 401 JSON without persistence before the payment attempt.
- The dedicated public receiver exposed only `/webhooks/razorpay`; unrelated routes returned 404.
- Automatic provider retry produced two HTTP 201 responses and two scoped receipts.
- Focused recovery tests passed **11/11 in 5.317 seconds**.
- The deterministic integration contract test added with this report uses sanitized local fixtures and fake read-only snapshots. It never contacts Razorpay and is not represented as live evidence.
- Against a fresh disposable PostgreSQL database, `python -m unittest tests.test_test_mode_integration tests.test_test_mode_recovery -v` passed **12/12 in 6.077 seconds** with no skips or network access.

## Cleanup and limitations

The temporary ReviewBound Test Mode webhook was removed. The receiver, Cloudflare Quick Tunnel, Checkout harness, disposable PostgreSQL cluster, logs and temporary artifacts were stopped or removed. No P4-T4 listener or process remained, and the worktree was clean before this evidence amendment.

The exercise proves Test Mode delivery, raw-body authentication, scoped durable receipt persistence, bounded read-only recovery, idempotency and non-regression for the observed events. It does not establish production availability, fraud-detection accuracy, financial benefit, a pre-capture intervention point or Live Mode behavior.
