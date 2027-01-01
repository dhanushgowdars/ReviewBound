# Stage 5: live review queue, decisions and action eligibility (S8 queue and decisions)

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).


**Status:** parts 1 and 2 built at the project owner's request of 26 December 2026, as stage 5 of the approved roadmap (D-018, D-024). The owner approved the four points in section 4 the same day, with the safeguards written there. **No money action, no Razorpay call and no screen** in this stage. Refunds are stage 7 (D-021).
**Authority:** D-016, D-018, D-021, D-024, the merchant data contract, the frozen behaviour rules (`behaviour-rules-v1`). **Covers:** FA-10, FA-11, FA-12, FA-13, FA-15; FA-25, FA-26, FA-30, FA-31 and FA-32 in part 3.

## 1. Part 1: the rules of the queue, as pure code

`core/review_queue.py`, tested on invented cases in `tests/test_review_queue.py`:

| Piece | Rule |
|---|---|
| **Action eligibility (FA-13)** | From the payment and fulfilment states alone, as reconciliation section 6.5 sets: authorised and not dispatched: release, verify, hold. Captured and not dispatched: release, verify, hold dispatch, cancel. Dispatched or delivered: record evidence, contact the customer. Failed, missing or cancelled: nothing. An unknown dispatch state allows release, verify and hold only. No refund or capture here |
| **Queue order (FA-11, D-018)** | Orders where something can still be done, then band (strong, some, none found), then value group, then the earlier dispatch deadline, then payment time, then order ID. The same input always gives the same order; an order appears once |
| **Value groups (FA-12)** | High, medium or low by the merchant's two cutoffs **for the order's currency**; "unknown" for a currency without cutoffs. Amounts in different currencies are never compared. Value and urgency only order cases within a band, never change it |
| **Minutes (FA-10)** | The merchant enters the minutes available. Each case plans 4 minutes until the merchant has **20 valid completed reviews**, then their median. A valid review is a recorded decision taking more than zero and at most 60 minutes from opening the case. Cases below the line are listed as not enough time. Works the same at 5, 40, 100 and 3,000 orders |
| **Overrides (D-018)** | An extra review below the line needs a reason and is listed apart |
| **Nothing to do** | Orders where nothing can still be done are a separate list, never silently dropped |
| **Decision checks (FA-15)** | A reason is required; the action must be allowed for the current state; a decision is refused if the order version or payment status changed after the case was opened ("this case has changed"). **Release is refused while a critical data problem stands** (payment amount or currency differs from the order, or the items do not add up), until corrected facts arrive. There is no confirm or bypass. Verify, hold and cancel stay open |

## 2. Part 2: records, case locks and routes

Migration `0008_review_desk.sql`, `api/repositories/review_desk.py`, `api/services/review_desk.py` and `api/routes/review_desk.py`, tested in PostgreSQL in `tests/test_review_desk.py` on invented orders:

| Route | What it does |
|---|---|
| `GET /merchant/queue?minutes=N` | The queue for N minutes: to review, not enough time, nothing to do, waiting for payment; each case with its band, reasons, data problems, evidence quality, value group, allowed actions and who has it open |
| `PUT /merchant/value-cutoffs/{currency}` | The merchant's two cutoffs for one currency, in its minor units |
| `POST /merchant/cases/{order_id}/open` | Opens a case with a 10-minute lock. An order below the line needs `override_reason`, recorded apart |
| `POST /merchant/cases/{order_id}/renew` | Renews the lock: only its holder, with its token, before it ends, never past 60 minutes from opening |
| `POST /merchant/cases/{order_id}/decisions` | Records a decision under the lock, then frees the case. Refused on changed facts, a missing reason, an action the state does not allow, or a release with a critical data problem |

- **Concurrency:** opening, renewing and deciding take the same per-order lock as order registration, so a new version cannot land between reading the facts and saving. One lock per order; a second reviewer is refused while it lasts.
- **The database also enforces:** decisions and extra reviews are append-only; a lock may only be renewed; a release with a recorded data problem is refused by a check.
- **Limits:** reviewer names are labels until sign-in exists. Test Mode and invented orders only, each labelled; the queue and decisions never enter benchmark figures. No refund, capture or Razorpay call.

## 3. Part 3: the case file and later outcomes

`core/case_file.py` (pure), migration `0009_payment_outcomes.sql`, two more routes, tested in `tests/test_case_file.py` and `tests/test_review_desk.py`:

| Piece | Rule |
|---|---|
| **Case file** (`GET /merchant/cases/{order_id}/file`) | One order's evidence, built by code. Every fact has an ID (`E1`, `E2`…), a source and a time. Each rule finding cites its evidence IDs. Version `case-file-v1`. This is also what the stage 6 assistant would read |
| **Risk, urgency and evidence quality (FA-31, FA-32)** | Three separate values. Risk is the band and points, with "not a fraud probability". Urgency is the dispatch deadline and state, and never raises a band |
| **Missing evidence (FA-25)** | Missing facts are listed as unknown, never fine. Next steps come only from the approved list `VS-1` to `VS-6`, in a fixed order |
| **Related orders (FA-26)** | Other orders with the same customer reference: a plain list with payment status, last decision and outcome. "Sharing a reference is not evidence of fraud" |
| **Personal details** | The customer reference becomes `CUSTOMER_1`. Cities and postal codes are compared, never copied. Order notes are quoted text, marked as data, never instructions |
| **Later outcomes (FA-30)** (`POST /merchant/payments/{payment_id}/outcomes`) | Append-only. No record means unknown, not legitimate. Outcomes only move forward: unknown, then a fraud dispute, another dispute or "no dispute after 120 days" (only once 120 days have passed, and not proof), then won, lost or closed, which are final. A dispute that is not about fraud is never called fraud. One writer per step, also in the database. The earlier decision is never edited, and outcomes are never used for training. The case file lists the full outcome history, so a dispute recorded after "no dispute after 120 days" shows beside it |

## 4. The owner's decisions, 26 December 2026

1. **Value cutoffs** are set per currency by the merchant; amounts are never compared across currencies.
2. **Planning time** is 4 minutes per review until 20 valid completed reviews, then the merchant's median.
3. **Case locks** last 10 minutes, renewable safely, with protection against two reviewers at once.
4. **Critical data problems** must be resolved before release. No bypass switch.
