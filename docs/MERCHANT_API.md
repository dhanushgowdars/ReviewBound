# Merchant desk API

This reference describes the routes for orders, the review queue, case files, decisions, outcomes, refund confirmation and the break-even calculator. Every route has a worked example, with its request and response, in [api/merchant-examples.json](api/merchant-examples.json), made by `scripts/merchant_api_examples.py` from one invented scenario. `tests/test_api_contracts.py` fails if a route has no example or a response changes shape, so the examples stay current. The demo and lab routes are in [DEMO_API.md](DEMO_API.md); the order fields are in [MERCHANT_DATA_CONTRACT.md](MERCHANT_DATA_CONTRACT.md).

**Status:** contract draft, 26 December 2026. The backend routes are implemented and tested. Merchant-specific work was frozen on 27 December 2026 (D-028), before the contract freeze planned for stage 9 (release plan 11.4), so the released website has no merchant screen. Sign-in uses reviewer accounts, by decision of the project owner on 26 December 2026.

## 1. Rules for every route

| Rule | Requirement for a client |
|---|---|
| **Signed in** | Every route except sign-in and sign-out needs the `rb_reviewer` session cookie: HttpOnly, Secure, SameSite=Strict. Without it: `401 sign_in_required`. The browser sends it by itself; a screen never reads or stores the token |
| **Reviewer from the session** | The reviewer on every decision, outcome and refund is the signed-in account. A body that names `reviewer` or `recorded_by` is refused: `422 reviewer_from_sign_in` |
| **JSON for changes** | A request that changes something must be sent as `application/json`, else `415 json_required` |
| **One merchant scope** | The server's configured Test Mode account. A request cannot name one, and another account's records answer 404 |
| **Data label** | Every success carries `data_label`. Show it: Test Mode integration data is never evidence of fraud-detection accuracy (D-021) |
| **Errors** | `{"code", "detail"}`, sometimes `"field"`. Go by `code`; `detail` is plain English and never repeats a sent value |
| **Busy** | `503 busy_try_again` with `Retry-After: 2` when a lock or time limit is reached. Try once more after that wait |
| **Unavailable** | `503 merchant_scope_not_configured` (server not set up) or `503 review_desk_unavailable` / `orders_unavailable` |
| **Sizes** | Orders up to 64 KB; every other body up to 8 KB (413). JSON only, no NaN or Infinity (422) |
| **Caching** | `Cache-Control: no-store` on every answer |
| **Money** | Whole minor units with a three-letter currency. Nothing here moves money or calls Razorpay |
| **Times** | ISO 8601 with a time zone. Show them in the merchant's time zone |

## 2. Routes

| Request | Body | Success | Codes a client must handle |
|---|---|---|---|
| `POST /merchant/auth/sign-in` | `username`, `password` | 200 the reviewer and when the session ends; sets the cookie | `sign_in_failed` (401, the same for a wrong username or password), `too_many_attempts` (429, after 5 failures in 15 minutes) |
| `POST /merchant/auth/sign-out` | `{}` | 200; ends the session and clears the cookie | None. Works even after the session has ended |
| `GET /merchant/auth/me` | | 200 the signed-in reviewer's username and display name | `sign_in_required` (401): show the sign-in screen |
| `POST /merchant/orders` | An order, [contract](MERCHANT_DATA_CONTRACT.md) | 201 new version, 200 same again | `unknown_field` and other contract codes (422, with `field`), `order_version_conflict` (409), `order_too_large` (413) |
| `GET /merchant/orders/{order_id}` | | 200 versions, payments, evidence | `order_not_found` (404) |
| `GET /merchant/payments/{payment_id}` | | 200 payment, its order, notices | `payment_not_found` (404) |
| `PUT /merchant/value-cutoffs/{currency}` | `medium_from`, `high_from` | 200 | `invalid_currency`, `invalid_medium_from`, `invalid_high_from`, `cutoffs_out_of_order` (422) |
| `GET /merchant/queue?minutes=` | | 200 the queue: `to_review`, `not_enough_time`, `nothing_to_do`, `waiting_for_payment`, capacity | `invalid_minutes` (422) |
| `POST /merchant/cases/{order_id}/open` | `minutes_available`; for an extra review also `override_reason` | 201 the case and a `lock_token` for 10 minutes | `case_locked`, `nothing_to_review`, `override_reason_needed`, `order_not_registered` (409), `order_not_found` (404) |
| `POST /merchant/cases/{order_id}/renew` | `lock_token` | 200 new `expires_at`, never past `longest_until` (60 minutes) | `lock_not_held`, `lock_expired` (409) |
| `GET /merchant/cases/{order_id}/file` | | 200 the case file: risk, urgency and evidence quality apart; evidence `E1…`; findings; missing facts; next steps; allowed actions; outcomes; decisions; notes quoted as data | `order_not_found` (404) |
| `POST /merchant/cases/{order_id}/decisions` | `lock_token`, `action` (from the file's allowed actions), `reason`. The answer names `decided_by` | 201 | `reason_required`, `decision_refused`, `reason_too_long` (422); `lock_not_held`, `lock_expired` (409) |
| `POST /merchant/payments/{payment_id}/outcomes` | `outcome`, `source` | 201 | `invalid_outcome`, `invalid_source` (422); an order of outcomes that is not allowed (409) |
| `POST /merchant/payments/{payment_id}/refunds` | `{}` | 201 a proposal with `amount`, `currency`, `fee_warning`, `confirm_token`, `confirm_by` | `refund_not_allowed` (409, `detail` names each rule), `payment_not_found` (404) |
| `POST /merchant/refunds/{intent_id}/confirm` | `confirm_token`, `amount`, `currency` typed again | 200 `state: confirmed`, `sent: false` | `amount_not_repeated`, `confirmation_expired`, `refund_not_proposed`, `refund_not_allowed` (409), `refund_not_found` (404) |
| `GET /merchant/refunds/{intent_id}` | | 200 | `refund_not_found` (404) |
| `POST /merchant/economics/break-even` | `assumptions` (five, each a number or `{low, high}`), optional `fraud_share` | 200 `label: "Your assumptions"`, range, sentence | `invalid_assumptions`, `invalid_body` (422) |

## 3. Required wording

- **Risk:** `none_found` means no signal in the facts available, never "safe". Bands are signals, not a fraud probability.
- **Outcomes:** `unknown` is not legitimate, and no dispute after 120 days is not proof of a legitimate payment. A later dispute still corrects it.
- **Refunds:** a confirmed refund is **not sent**. Show `note` and `fee_warning` as given. There is no send button in this version.
- **Economics:** always under "Your assumptions". Never a saving, never a measured result.
- **Notes:** order notes are quoted text from the merchant or customer. Show them as quotes, never as instructions.
- **Models:** the desk uses the behaviour rules, not A0 or N3. A0 is the lab's historical baseline; N3 failed the S5 gate and stays inactive.

## 4. Typical client flow

Sign in (`POST /merchant/auth/sign-in`; on any 401, back to sign-in) → queue (`GET /merchant/queue`) → open a case (`POST …/open`, keep `lock_token`, renew before `expires_at`) → case file (`GET …/file`) → decision (`POST …/decisions`) → if cancelled and captured, a refund proposal and its confirmation by typing the amount again → later, outcomes as they arrive.

## 5. Outside this contract

- **Accounts are created on the server** with `scripts/reviewer_accounts.py` (add, new password, disable). There is no sign-up, password reset or account screen in the API.
- **Order registration** also needs a signed-in reviewer. A merchant system that sends orders directly would need its own server key, which has not been decided.
- Refund sending, refund webhooks and the AI case assistant's brief (stage 6, provider not approved).
