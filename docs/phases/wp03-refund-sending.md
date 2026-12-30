# Package 3: Test Mode refund, sent once and reconciled

**Status: deferred by D-028, 27 December 2026.** Refund execution is frozen. Nothing here is to be built until the owner reopens it. The text below is kept as approved under D-027. Before: blocked until LC-7 passes. D-021 point 3: the owner confirms that a Test Mode refund works as documented before this is built. **Authority:** D-021, D-027, [release plan 11.9](../V1_RELEASE_PLAN.md#119-amendment-of-27-december-2026-d-027). Built with a fake transport. **Duet and CI send nothing to Razorpay.**

| | |
|---|---|
| **Task ID** | WP-3 |
| **Branch, owner** | `duet/s7-refund-sending`, Claude Duet |
| **Starts from** | Private `main` after package 2 is merged |
| **Stage** | 7 |
| **Rows** | FA-16, FA-05 (refund events) |
| **Migration** | 0014 |
| **Needs first** | **LC-7 passed** and recorded. Package 2 |

**If LC-7 fails,** this package is not built. FA-16 stays "records the intended action only", and the screens say so.

## 1. Work

| # | Item | Done when |
|---|---|---|
| 1 | **Provider client** for one full refund and for reading a payment's refunds | Refuses any key that is not a Test Mode key. Sends the saved retry-safe key and a unique receipt. Timeouts are set. Tested only with a fake transport |
| 2 | **Fresh payment check** just before sending (D-021 point 4) | The payment is read again from the provider. Sending is refused unless it is captured, the amount and currency equal the confirmed ones, the order is cancelled and not dispatched, and no refund exists |
| 3 | **Send,** as its own step after confirmation | One confirmed intent moves to `sent`. A repeat of the same request creates no second refund. `REFUND_SENDING_APPROVED` stays `False`, and with it off the route answers that sending is not enabled |
| 4 | **Unknown.** A timeout or an unclear answer | The intent shows `unknown`. Nothing is sent again by itself. Reconciliation reads the payment's refunds and moves it to `processed`, `failed`, or back to "not sent", and never invents an answer |
| 5 | **Refund events** from the webhook | Accepted, verified, saved once, and applied through the same reconciliation. An event for an unknown refund is kept and shown, not dropped |
| 6 | **Restart safety** | A stop between sending and saving is recovered by reconciliation. Tested |

## 2. Allowed files

`core/refunds.py`, `api/services/refunds.py`, `api/providers/razorpay.py`, `api/routes/review_desk.py`, `api/services/test_mode.py`, `api/repositories/test_mode.py`, `api/migrations/0014_*.sql`, `tests/test_refunds.py`, `tests/test_test_mode_webhooks.py`, `scripts/merchant_api_examples.py`, `docs/api/merchant-examples.json`, `docs/MERCHANT_API.md`, `docs/phases/s7-refunds-economics.md`, and, last, `docs/PROGRESS.md` and `docs/REQUIREMENTS.md`.

## 3. Out of scope

Turning sending on (its own one-line pull request, after sitting B is authorised). Partial refunds, capture, live keys and anything automatic: D-021 point 5. Disputes.

## 4. Checks

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
```

Tests with the fake transport cover: success, an exact repeat, a repeat with a changed body, a timeout that becomes `unknown` and is then reconciled each way, two reviewers at once, and a restart. Then sitting B in the laptop sittings, with the owner's yes.

## 5. Hand-back

`docs/REQUIREMENTS.md`: FA-16 to "Merged. Sending off. Laptop check open". Edit it and `docs/PROGRESS.md` last.
