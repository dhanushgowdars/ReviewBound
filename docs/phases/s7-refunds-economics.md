# Stage 7: refund confirmation, review economics and deferred work (backend)

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).


**Status:** part 1 built at the project owner's request of 26 December 2026. **No refund is sent, no provider is called, N3 is not activated.** Sending a refund waits for the owner's Test Mode refund check (LC-7) and a separate approval.
**Authority:** D-021, D-024, reconciliation sections 6.5 and 6.7, the stage 5 decisions and outcomes. **Covers:** FA-16 (proposal and confirmation), FA-19 (calculation).

## 1. Refund proposal and human confirmation (FA-16)

`core/refunds.py`, `api/services/refunds.py`, migration `0010_refund_intents.sql`:

| Step | Rule |
|---|---|
| **Check** | Read again under the order's and the payment's locks: Test Mode, captured, amounts agree, not dispatched, the latest recorded decision is cancel, not disputed, and no other refund for the payment. Every failing rule is named |
| **Propose** | A person proposes a full refund. The amount is the captured amount; nothing else can be chosen. The fee warning says Razorpay's fee and GST are not returned |
| **Confirm** | The same or another person repeats the exact amount and currency with the one-time token within 10 minutes. The facts are checked again. A repeat of the same confirmation changes nothing. A late one marks the proposal expired, and a new one may follow |
| **Key** | One retry-safe key per payment, saved before any sending (`X-Refund-Idempotency`) |
| **Send** | Locked: `REFUND_SENDING_APPROVED = False`. There is no route that sends |
| **Reconcile** | `reconcile` compares a saved refund with a provider record. It never invents an answer: nothing found after a send means unknown; a provider refund that was never sent is a warning; a different amount or payment is a mismatch |
| **Database** | One open refund per payment; amount, payment and key never change; the state only moves along the lifecycle; events are append-only |

Routes: `POST /merchant/payments/{payment_id}/refunds`, `POST /merchant/refunds/{intent_id}/confirm`, `GET /merchant/refunds/{intent_id}`.

## 2. Review economics (FA-19)

`core/review_economics.py` and `POST /merchant/economics/break-even`. The merchant's five assumptions, each a number or a low and high pair: net loss per fraud in rupees, catch rate, stoppable rate, review cost, and the cost a review adds to a good order. It returns the break-even fraud share among reviewed orders as a range over every corner, the sentence "With your numbers, review pays for itself if at least 1 in N checked orders is a real fraud", and, if a fraud share is given, the net per review as a range. Labelled "Your assumptions". It never says saving, never converts dataset dollars and never pre-fills a fraud rate from history. It reproduces the reconciliation's example: about 4%, and ₹449 a review at 30%.

## 3. Deferred work and dependencies

| Work | Depends on |
|---|---|
| Sending a refund, and reading refund webhooks for reconciliation | LC-7, the owner's approval, and Test Mode refund events in the adapter |
| N3 explanations in the lab (B1.4, B1.5) | N3 activation. N3 failed the S5 acceptance gate on 26 December 2026 and stays inactive, so this waits for the owner's decision on S11. A0's explanations already exist (`core/explanations.py`) |
| The cost calculator's "measured on history" line | The S5 report is published; wording that labels it as one historical period, never a merchant result, needs the owner's approval |
| Screens | Stage 9 |

## 4. Stage 8 work permitted at this point

| Item | Description |
|---|---|
| TB-1, TB-2 | Demo session limits per address and per visitor, and a time-out for a stuck preparation, with simultaneous-request tests |
| TB-3, TB-4 | 503 with no data when the historical guard fails; `/demo` errors logged without values |
| TB-6 | The Test Mode webhook timing test: measure where the 0.2 seconds go, without weakening the test |
| Security review | Input limits, scope checks and no values in errors across the merchant, review desk, refund and assistant routes |

Each goes on its own branch when one is free.
