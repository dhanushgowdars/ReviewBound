# Merchant data contract, version 1

**Status: version 1, accepted and frozen (FA-07).** Proposed in stage 3 on 25 December 2026. The project owner approved its four open points on 26 December 2026 (last section), and the merge of its pull request accepted it. A change requires a new version in a new file. Merchant-specific work was frozen on 27 December 2026 (D-028).

**Basis:** the direction reconciliation, section 6.2, D-015, D-016 and D-021. **Code:** `core/merchant_contract.py` holds the same table. A test fails if this file and the code differ.

## Rules

1. Every fact the merchant desk may use has a class, a source and a freshness rule, in the table below.
2. Classes: **A** in the Razorpay payment, **B** another Razorpay API, **C** the merchant's own system, **D** derived by ReviewBound from records already received, **E** not available.
3. **Merchant data is Test Mode integration data** (D-021). Every answer says so. It is never evidence of fraud-detection accuracy and never enters a benchmark figure.
4. **A0 and N3 never read it** (D-016). Nothing in this contract scores, ranks or judges a payment. Behaviour rules are stage 4. The queue is stage 5.
5. **The merchant scope is set by the server**, from its configured Test Mode account. A request cannot name a merchant. An order with any field this table does not list is refused.
6. **Missing stays missing.** Nothing is filled in, defaulted or guessed. Missing facts are listed. Later stages may lower an evidence quality label for them, and must add no risk points (D-016).
7. **Ages are always shown.** Version 1 calls no fact fresh or stale by a threshold. A threshold would be a new rule and needs the project owner's approval.
8. **Errors give a fixed code and the field's path.** They never repeat a sent value.
9. Personal data is kept small: an address is country, postal code and city only. No name, street, email or phone is accepted in an order.

## Fields

| Field | Class | Source | Freshness | Required | Note |
|---|---|---|---|---|---|
| `payment.payment_id` | A | `razorpay_test_mode_webhook` | `payment_event` | yes |  |
| `payment.order_id` | A | `razorpay_test_mode_webhook` | `payment_event` | no | Links the payment to a registered order |
| `payment.status` | A | `razorpay_test_mode_webhook` | `payment_event` | yes | authorized, captured or failed |
| `payment.amount` | A | `razorpay_test_mode_webhook` | `payment_event` | no | Minor units |
| `payment.currency` | A | `razorpay_test_mode_webhook` | `payment_event` | no |  |
| `payment.method` | A | `razorpay_payment` | `not_collected` | no | In the payment record. Not kept by the adapter in this version |
| `payment.card` | A | `razorpay_payment` | `not_collected` | no | Network, type, issuer, last 4, international. Card payments only |
| `payment.failure` | A | `razorpay_payment` | `not_collected` | no | Failed payments |
| `payment.contact` | A | `razorpay_payment` | `not_collected` | no | Email and phone can be shared, mistyped or changed |
| `razorpay.order_attempts` | B | `razorpay_orders_api` | `not_collected` | no | Authorised and failed attempts on the order |
| `razorpay.refunds` | B | `razorpay_refunds_api` | `not_collected` | no |  |
| `razorpay.disputes` | B | `razorpay_disputes_api` | `not_collected` | no |  |
| `merchant.scope` | D | `server_configuration` | `at_read` | yes | The Test Mode account the server is configured for. A request cannot name one |
| `order.contract_version` | C | `merchant_order_api` | `order_update` | yes |  |
| `order.order_id` | C | `merchant_order_api` | `order_update` | yes | The Razorpay order_id of this order |
| `order.updated_at` | C | `merchant_order_api` | `order_update` | yes | When the merchant's system last changed this order |
| `order.amount` | C | `merchant_order_api` | `order_update` | yes | Minor units |
| `order.currency` | C | `merchant_order_api` | `order_update` | yes |  |
| `order.customer.customer_ref` | C | `merchant_order_api` | `order_update` | no | The merchant's own customer reference. Razorpay does not guarantee one |
| `order.customer.has_account` | C | `merchant_order_api` | `order_update` | no |  |
| `order.customer.order_count` | C | `merchant_order_api` | `order_update` | no | Earlier orders, as the merchant counts them |
| `order.customer.chargeback_count` | C | `merchant_order_api` | `order_update` | no |  |
| `order.items` | C | `merchant_order_api` | `order_update` | no |  |
| `order.billing_address` | C | `merchant_order_api` | `order_update` | no | Country, postal code and city only |
| `order.shipping_address` | C | `merchant_order_api` | `order_update` | no | Country, postal code and city only |
| `order.fulfilment.state` | C | `merchant_order_api` | `order_update` | no |  |
| `order.fulfilment.dispatch_by` | C | `merchant_order_api` | `order_update` | no |  |
| `order.notes` | C | `merchant_order_api` | `order_update` | no | Order notes and customer messages, for the case assistant |
| `derived.order_payment_link` | D | `reviewbound` | `at_read` | no | Payments whose order_id equals the order's |
| `derived.items_total_matches` | D | `reviewbound` | `at_read` | no | Sum of quantity times unit amount against the order amount. A data problem, not a risk |
| `derived.payment_amount_matches` | D | `reviewbound` | `at_read` | no | Order amount and currency against each linked payment. A data problem first |
| `derived.missing_fields` | D | `reviewbound` | `at_read` | no |  |
| `unavailable.device_ip_3ds` | E | `none` | `never` | no | Not in the standard payment record |
| `unavailable.stable_card_identity` | E | `none` | `never` | no | card_id or last 4 is not assumed to identify a card |

**Freshness rules**

| Rule | Meaning |
|---|---|
| `payment_event` | Age since the provider's payment time, else since the event was applied |
| `order_update` | Age since the merchant's own `updated_at` for this order version |
| `at_read` | Computed when read, from the records held at that moment |
| `not_collected` | Not collected in this version. Always listed as missing |
| `never` | Not available. Never filled in |

## Registering an order

`POST /merchant/orders`, one JSON object, at most 64 KiB.

| Field | Type and limits |
|---|---|
| `contract_version` | `"merchant-order-v1"` |
| `order_id` | The Razorpay order ID: `order_` and 1 to 64 letters or digits |
| `updated_at` | ISO 8601 time **with offset**. At most 5 minutes ahead of the server clock |
| `amount` | Whole number of minor units, 0 to 10^12 |
| `currency` | Three capital letters |
| `customer` | Optional: `customer_ref` (1 to 64 of `A-Z a-z 0-9 . _ : -`), `has_account` (true or false), `order_count` and `chargeback_count` (0 to 10^6) |
| `items` | Optional, 1 to 100: `name` (1 to 200 characters), `quantity` (1 to 10,000), `unit_amount` (minor units), optional `sku` |
| `billing_address`, `shipping_address` | Optional: `country` (two capital letters), optional `postal_code` (16) and `city` (100) |
| `fulfilment` | Optional: `state` (`not_dispatched`, `dispatched`, `delivered`, `cancelled`), optional `dispatch_by` (time with offset) |
| `notes` | Optional, 1 to 2,000 characters |

Absent and `null` mean the same. Text may not start or end with spaces or hold control characters.

**Versions.** Every accepted body is kept for good, numbered by arrival.

| Arrives | Result | Status |
|---|---|---|
| First body for an order | `registered`, version 1, current | 201 |
| Same content again | `exact_duplicate`, nothing new is saved | 200 |
| Later `updated_at` | `version_added`, becomes current | 201 |
| Earlier `updated_at` | `late_version`: kept as history, does **not** replace newer facts | 201 |
| Same `updated_at`, other content | Refused, `order_version_conflict`: which one is newer is unknown | 409 |

The database enforces the same: versions cannot be changed or deleted, and the current version can only move to later merchant facts.

**Errors**

| Status | Code | When |
|---|---|---|
| 413 | `order_too_large` | Body over 64 KiB |
| 422 | `invalid_json` | Not UTF-8 JSON, or holds `NaN` or `Infinity` |
| 422 | `missing_field`, `unknown_field`, `wrong_type`, `out_of_range`, `invalid_format`, `invalid_text`, `too_long`, `invalid_value`, `invalid_time`, `time_without_offset`, `time_in_future`, `unsupported_contract_version` | The body breaks this contract. `field` gives the path, such as `items[0].quantity` |
| 409 | `order_version_conflict` | See the versions table |
| 503 | `merchant_scope_not_configured` | The server has no Test Mode account set |
| 503 | `orders_unavailable` | The database could not be used |

## Reading

| Route | Answer |
|---|---|
| `GET /merchant/orders/{order_id}` | The current version with its age, every version, linked payments with their ages and whether amount and currency match, missing facts and notices |
| `GET /merchant/payments/{payment_id}` | The payment with its age, and its order, or the notice `order_details_not_received` |

**Linking.** A payment belongs to an order when the payment's `order_id`, from its Test Mode webhook, equals the order's. The link is worked out when read, so a payment that arrives before its order, or an order that arrives before its payment, links as soon as both exist. Duplicate and reordered payment events are handled by the existing Test Mode adapter, which never moves a payment back to an earlier state.

**Notices**

| Notice | Meaning |
|---|---|
| `no_payment_received` | The order has no payment yet. It stays out of the queue (stage 5) |
| `order_details_not_received` | The payment has no registered order |
| `items_total_differs` | Items do not add up to the order amount. A data problem, not a risk |
| `payment_amount_differs` | A linked payment's amount or currency differs from the order's. A data problem first |
| `late_version_kept` | An older update arrived after a newer one and was kept as history |

## Owner decisions on the four open points, 26 December 2026

The project owner approved these four answers on 26 December 2026. They are part of version 1. Implementation belongs to the stages named. The access method in point 1 was later built differently: `/merchant/*` routes require a signed-in reviewer account instead of one shared token ([merchant desk API](MERCHANT_API.md)).

1. **Who may call these routes:** one merchant API token, set only in the server's environment, required on every `/merchant/*` route and on the Test Mode evidence routes (`/test-mode/events`), and compared in constant time. Without a configured token, these routes refuse with 503. No request may name a merchant. User accounts are not needed while there is one demo merchant (FA-39 is deferred). **Built in stage 8, before any hosting.** Until then the app stays local only.
2. **Stale facts:** no time threshold in version 1. Every answer keeps showing ages. In stage 5, a decision is refused with "this case has changed" when the order or payment version changed after the case was opened. A fixed threshold would be a guess without merchant data; a version check is exact and testable.
3. **Synthetic demo orders:** a separate synthetic scope, only in the demo database, loaded by the demo setup command through the same `validate_order` check, and labelled as invented orders. A database rule keeps it from mixing with Test Mode orders, as `protect_evidence_source` keeps runs apart today (D-010). **Built with the demo desk.**
4. **Class B facts (attempts, refunds, disputes):** fetched read-only, one case at a time, with Test Mode keys only, after the owner approves provider calls. "Several failed attempts" is the strongest behaviour signal, so that approval should come before stage 4 freezes its rules. Until then they stay listed as not collected.
