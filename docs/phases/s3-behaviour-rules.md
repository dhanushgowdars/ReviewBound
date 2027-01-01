# Stage 4: behaviour rules and bridge test (S3 rules)

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).


**Status:** **frozen by the project owner, 26 December 2026:** the six rules with 30, 20, 20, 25, 10 and 0 points, the shared 30-point cap and the bands 0 to 9, 10 to 34 and 35 or more (tables A and B), together with the earlier approvals of evidence quality, missing-evidence handling, the read-only Test Mode approach and the bridge method (table E). Every earlier safeguard stands. **BR-1 stays off for merchant use** until the Razorpay verification passes. The rules stay separate from the frozen S5 final test. A change is a new version, never an edit.
**Code:** `core/behaviour_rules.py` holds the frozen version `behaviour-rules-v1`, with BR-1 switched off for merchant orders. No route, queue or screen uses it yet. The bridge test uses it only through `bridge_points`. [Bridge test procedure and result](s3-bridge-local-check.md).
**Implementation:** The cloud AI agent writes the code and tests it on invented orders. The bridge test runs once, on the project owner's computer.
**Authority:** D-015, D-016, D-019 point 3, D-021, the [merchant data contract, version 1](../MERCHANT_DATA_CONTRACT.md), and the direction reconciliation, sections 6.3 and 8.2. **Covers:** FA-09 definitions and FA-20. **Size:** 3 to 5 agent hours after approval.

## 1. Goal

A merchant order gets a **band** and plain **reasons** from published whole-number points, plus a separate **evidence quality** label. No probability, no model. The same rule code is then run once on historical days 102 to 140, where real labels exist, for the rules that can be tested there.

**Fixed constraints:**

- A0 and N3 never see merchant data (D-016). Rules never feed the benchmark (D-021).
- Missing data adds **0 points** and lowers evidence quality. Being a new customer adds **0 points**.
- "None found" is never shown as "safe".
- The rules are **not part of the final test**: they were not frozen before the S4 rehearsal (D-019, point 3). Nothing here delays it, and nothing is added after its protocol is frozen.
- No Razorpay call. Class B facts wait for the owner's separate provider approval.

## 2. Existing components

| Part | State |
|---|---|
| `core/merchant_contract.py` | Fields, classes, `missing_facts`, `items_total_matches`, `payment_matches_order`, `age_seconds` |
| `api/services/merchant_orders.py` | Versioned orders and payment links. Nothing scores them |
| `core/rules.py` | The historical amount rule. Untouched |
| `demo-points-v1` | The demo formula. Kept for existing demo runs; its "new card" and "night" points are **not** reused |

## 3. Decision table A: rules, evidence, points and caps

| ID | Signal | Evidence (contract field, class) | Fires when | Points | Cap | Why these points |
|---|---|---|---|---|---|---|
| **BR-1** | Several failed attempts before success | `razorpay.order_attempts` (B) | 3 or more failed attempts on the order before the paid one | 30 | Burst | The strongest behaviour signal in the reconciliation. Bank and OTP problems also cause failed attempts, so the threshold is 3 |
| **BR-2** | Several paid orders in a short time, same customer | `order.customer.customer_ref` (C), orders held by ReviewBound (D) | 3 or more orders with this reference first registered within 24 hours | 20 | Burst | A real signal, but sales, gifts and resellers produce the same pattern |
| **BR-3** | Amount far above this customer's usual | `order.amount`, `order.currency` (C), earlier orders held (D) | At least 3 earlier orders in the same currency, and this amount is at least 3 times their median | 20 | – | Needs history, so new customers never trigger it. A genuine large purchase is the main false positive |
| **BR-4** | Earlier dispute by this customer | `order.customer.chargeback_count` (C); later `razorpay.disputes` (B) | At least 1 from either source | 25 | – | Strong history signal, but a dispute can be a delivery complaint, so the reason names the source |
| **BR-5** | Billing and delivery country differ | `order.billing_address.country`, `order.shipping_address.country` (C) | Both present and different | 10 | – | Weak: gifts are common |
| **BR-6** | Order total and payment differ | `derived.payment_amount_matches`, `derived.items_total_matches` (D) | Either is false | **0** | – | A data problem first. Shown above every reason, never scored |

- **Groups:** Burst (BR-1, BR-2), Amount (BR-3), History (BR-4), Place (BR-5). Related signals share a group.
- **Burst cap:** BR-1 and BR-2 count at most **30** together, the points of the stronger one, so one burst is never counted twice and never reaches **strong** alone. Highest possible total: 30 + 20 + 25 + 10 = **85**.
- **Never scored:** new customer (evidence quality only), international card (context only), night-time order (dropped), same contact with different names or cards (names are refused by the contract and contact is not collected).
- **No single rule reaches strong.** Strong starts at 35. The most one group can give is 30 (Burst, capped), then 25 (History), 20 (Amount) and 10 (Place). So every single rule, and every single group, stays below 35, and **strong always needs signals from at least two groups**. Examples: BR-2 with BR-3 is 40; BR-4 with BR-5 is 35; BR-1 with BR-2 is capped at 30, so still **some**. Once code exists, a test checks every combination.

## 4. Decision table B: bands, thresholds and wording

The merchant sees these; **nothing is shown to the buyer.** Every line also says "Test Mode data" (D-021).

| Band | Total points | Wording |
|---|---|---|
| **Strong** | 35 or more | "Strong signals in the facts available. Check before dispatch." |
| **Some** | 10 to 34 | "Some signals in the facts available." |
| **None found** | 0 to 9 | "No signal found in the facts available. This does not mean the order is safe." |

| Evidence quality | When | Wording |
|---|---|---|
| **Good** | Order linked to a payment, and `customer_ref`, `order_count`, billing and shipping country all present | "Evidence: good." |
| **Partial** | 1 or 2 of those missing, or any class B fact not collected | "Evidence: partial. Not checked: {facts}." |
| **Poor** | 3 or more missing | "Evidence: poor. Not checked: {facts}." |

- **Each reason** is one sentence naming the fact, its source and its age: "3 orders from this customer were registered within 24 hours (newest 2 minutes ago, merchant's records)."
- **Every total has a band.** With these points the smallest total above 0 is 10 (BR-5), so 1 to 9 cannot happen today. They belong to **none found**, so a later rule with fewer points cannot fall between bands.
- Evidence quality never changes points or the band. No percentage or probability appears anywhere.

## 5. Decision table C: missing, stale and conflicting evidence

**Approved by the owner:** missing evidence adds 0 points and lowers evidence quality. The column on decisions belongs to stage 5 and is a proposal.

| Case | Effect on points and band | Effect on the decision (stage 5) |
|---|---|---|
| **Missing** fact | The rule does not fire: 0 points. Listed under "Not checked"; lowers evidence quality. Nothing is guessed | None. The reviewer sees what was not checked |
| **New customer** | 0 points. BR-3 cannot fire. Evidence quality only | None |
| **Stale** fact | **None.** Version 1 sets no freshness threshold (owner's decision); every reason shows the fact's age | A decision is refused if the order version or payment status changed after the reviewer opened the case (FA-15). The reviewer reopens and decides on the newest facts |
| **Newer order version** | Points and band are worked out again on the newest version. Older and late versions stay as history and are never scored | An open decision on an older version is refused |
| **Order and payment disagree** (BR-6) | 0 points; the band comes from the other rules. Shown first as a data problem | Proposed: **Release** needs the reviewer to confirm the data problem in the reason. **Hold** and **Verify** stay open |
| **Merchant's count and ReviewBound's records disagree** | BR-2 and BR-3 use only orders ReviewBound holds. The merchant's `order_count` is shown, never scored | None |
| **Merchant's chargebacks and Razorpay's disputes disagree** | BR-4 counts once if either shows one. The reason names each source and count | None |
| **Class B fact not collected** | 0 points; "not collected"; evidence quality at most partial. BR-1 stays inactive until provider calls are approved | None |

**Isolation, kept strictly:**

- Rules run on two scopes only: the server's Test Mode merchant scope, and the synthetic demo scope in the demo database. Each result carries its scope and the label "Test Mode data" or "Invented orders". A database rule keeps the scopes apart, as `protect_evidence_source` keeps runs apart today (D-010).
- Live keys and live data are refused. Rule results never enter benchmark figures and are never evidence of fraud-detection accuracy (D-021).
- A0 and N3 never read merchant or synthetic orders (D-016). The bridge experiment reads historical data offline only and writes nothing to the app's database.

## 6. Decision table D: Razorpay Test Mode calls (proposed, none made)

**Permissions.** Razorpay API calls use one key ID and key secret, sent with HTTP Basic auth. Razorpay's [API keys page](https://razorpay.com/docs/payments/dashboard/account-settings/api-keys.md) describes no scoped or read-only key, and says only users with the Owner or Admin role can see keys. So **read-only is enforced by ReviewBound's own code**: only the three GET paths below are allowed, every other method or path is refused before anything is sent, and only the server's configured Test Mode key is used. Live keys are refused.

| Call | Method and path | For | Fields kept | Source |
|---|---|---|---|---|
| **C-1** | `GET https://api.razorpay.com/v1/orders/{order_id}/payments` | BR-1 | Per attempt: `status`, `error_code`, `created_at`. Count of failed attempts before the first authorized or captured one | [Fetch payments for an order](https://razorpay.com/docs/api/orders/fetch-payments.md) (includes failed attempts) |
| **C-2** | `GET https://api.razorpay.com/v1/disputes?from={t}&to={t}&count=100&skip={n}` | BR-4 | `payment_id`, `status`, `phase`, `reason_code`, for this customer's linked payments only. Everything else is dropped as it arrives | [Fetch all disputes](https://razorpay.com/docs/api/disputes/fetch-all.md). No per-payment filter is documented, so the list is filtered on our side |
| **C-3** | `GET https://api.razorpay.com/v1/payments/{payment_id}?expand[]=card` | Context only, no points | `card.network`, `card.type`, `international` | [Fetch a payment with card details](https://razorpay.com/docs/api/payments/fetch-payment-expanded-card.md) |

- **Not called:** refunds (`GET /v1/payments/{id}/refunds`), because no rule uses them. Contact, email, card last 4 and issuer are not kept.
- **Limits:** one case at a time, on request, never on a schedule. 10-second timeout, at most one retry. C-2 looks back 180 days and stops after 10 pages.

**Verification, after the owner's separate authorization, run once by the owner with a Test Mode key.** The exact steps are in the verification procedure.

| Check | Setup | Pass |
|---|---|---|
| **V-1** | A Test Mode order with one failed and one successful payment, made by the owner | C-1 returns 2 attempts, 1 failed, and BR-1 counts 1 |
| **V-2** | The successful payment from V-1 | C-3 returns a card object; only the three kept fields are saved |
| **V-3** | Any Test Mode account | C-2 returns a collection (possibly empty); no dispute outside the customer's payments is saved |
| **V-4** | A deliberate POST through the same client | Refused by our code before any request leaves the server |

## 7. Decision table E: bridge experiment, single local run (method approved)

| Item | Proposal |
|---|---|
| **Data** | Historical days **102 to 140 only**, with M4B's saved payments and labels. **No day after 140 is read**, so the final test stays untouched |
| **Mapping** | The `card1` group stands in for a customer. BR-2: 3 or more group payments within 24 hours. BR-3: at least 3 earlier group payments and amount at least 3 times their median. BR-5: a new `addr1` or `P_emaildomain` for the group, as a weak stand-in for a country change |
| **Untestable, listed** | BR-1 (no failed attempts in the data), BR-4 (no dispute history apart from labels), BR-6 (no order totals) |
| **Ranking** | Total points with the cap, through the same daily allocator as M4B (`allocate_daily`) and its tie rule. Many orders share a total, so ties are frequent and reported |
| **Budgets** | The four existing ones: 0.5%, 1%, 2% and 5% |
| **Baselines** | Chance (the budget times the fraud rate), the amount rule, A0 and N3 from M4B's saved scores. The 384-iteration research tree only if its saved scores for these days exist; otherwise listed as not compared |
| **Metrics** | Frauds found, precision, recall and false positives per 1,000 at each budget. Paired day intervals from 2,000 draws with seed 20261126. Late-label and first-fraud groups, as M4B reported them |
| **Points revision** | At most one, using training days only, before the run. **No tuning on days 102 to 140** |
| **Success wording, fixed now** | "The testable rules show signal" if, at the 1% budget, the lower end of their precision interval is above the fraud rate of these days. Beating the amount rule, A0 or N3 is reported, not required |
| **Accepted when** | Rules frozen in a commit before the run; one run; published regardless of the result, with: "The testable part of our rules was measured on real labels. The rest was not." It is development evidence, never a final-test result, and **historical proxy results never establish real merchant effectiveness** |
| **Approved by the owner** | 26 December 2026, keeping the frozen baselines, equal review budgets, time-order safeguards (each rule sees only earlier payments, and no day after 140 is read) and the existing research restrictions |

## 8. Decisions

1. **Tables A and B: frozen by the owner, 26 December 2026.**
2. **The Razorpay verification procedure:** waits for the owner's separate authorization. BR-1 stays off for merchant use until it passes.
3. **The stage 5 proposal in table C** for a data problem before Release: decided with stage 5.
4. **The bridge test run:** once, on the project owner's computer, after this pull request is merged.

## 9. Files after approval

`core/behaviour_rules.py` (pure functions over contract facts), `tests/test_behaviour_rules.py`, `experiments/bridge_test.py`, `tests/test_bridge_test.py`, a short local checklist, `docs/PROGRESS.md`, `docs/REQUIREMENTS.md`. No migration, no route and no screen: the queue and its screens are stage 5 and stage 9.

## 10. Accepted when

1. Section 8 is answered and the rules are frozen in a commit before any bridge result exists.
2. Tests on invented orders show: points add up; missing facts and new customers add 0; the cap holds; the same input gives the same band and reasons; no probability or "safe" appears.
3. CI passes. The owner merges. The bridge test runs once on the project owner's computer and is published.
