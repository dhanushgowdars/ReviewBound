# Package 2: Razorpay payment evidence

**Status: deferred by D-028, 27 December 2026.** Merchant-specific expansion is frozen. Nothing here is to be built until the owner reopens it. The text below is kept as approved under D-027. Before: waits for package 1. Preparation of data contract version 1.1 was approved by the owner on 27 December 2026. **Authority:** D-027, D-016, D-021, [release plan 11.9](../V1_RELEASE_PLAN.md#119-amendment-of-27-december-2026-d-027). Built with invented provider answers. **No Razorpay call is made by Duet or in CI.**

| | |
|---|---|
| **Task ID** | WP-2 |
| **Branch, owner** | `duet/s3-payment-evidence`, Claude Duet |
| **Starts from** | Private `main` after package 1 is merged |
| **Stages** | 3 (intake), 4 (BR-1 input) |
| **Rows** | FA-40, FA-41, FA-05, FA-07, FA-09 |
| **Migration** | 0013 |
| **Needs first** | Package 1. The written contract version 1.1 is part of this package, and the owner accepts it by merging it |

## 1. The owner's decisions, 27 December 2026

1. **Contract version 1.1: preparation approved.** The rows marked `not_collected` for method, card network and type, the international flag, failure, contact and order attempts become collected.
2. **Card issuer and last 4 are not collected.** They stay `not_collected` unless their availability, need and privacy effect are verified, and the owner then says so. The stage 4 verification never printed or saved them.

## 2. Work

| # | Item | Done when |
|---|---|---|
| 1 | **Contract 1.1** in `docs/MERCHANT_DATA_CONTRACT.md` and `core/merchant_contract.py` | Every new field has a source, class and freshness rule. Version 1 orders are still accepted |
| 2 | **Payment facts** kept from the webhook: method, international flag, card network and type, failure fields. Payment states `created` and `refunded` allowed | Saved in append-only records (migration 0013). Each is a cited evidence item in the case file, with source and age. A missing fact is listed as missing, never as fine |
| 3 | **Attempts** read from the order's payments, through a read-only provider client behind a switch that is off | With the switch off the attempts are listed as missing. With invented answers: one failure and one success give two attempts with an error reason. The `payment.failed` event alone never counts an attempt |
| 4 | **FA-41, keyed pseudonyms** for email and phone: HMAC-SHA256, a key for each merchant from server configuration, and a key version | Tests show the raw value is in no table, no log and no answer. Matches are compared inside one merchant only and shown as a count. With no key the feature is off and the fact is missing. A new key version does not match old pseudonyms, and the screen data says so |
| 5 | **BR-1 input.** The rules can read the attempt count | `BR1_ENABLED_FOR_MERCHANTS` stays `False`. No point value and no definition changes. With the switch off, every existing rules test passes unchanged |

## 3. Allowed files

`core/merchant_contract.py`, `docs/MERCHANT_DATA_CONTRACT.md`, `api/services/test_mode.py`, `api/repositories/test_mode.py`, `api/providers/razorpay.py`, `api/services/review_desk.py`, `api/repositories/review_desk.py`, `core/case_file.py`, `api/config.py`, `api/migrations/0013_*.sql`, their tests, `scripts/merchant_api_examples.py`, `docs/api/merchant-examples.json`, `docs/MERCHANT_API.md`, `.env.example` (names only), and, last, `docs/PROGRESS.md` and `docs/REQUIREMENTS.md`.

## 4. Out of scope

Turning BR-1 on (its own one-line pull request, after LC-9 and the owner's yes). Refund events and refund sending (package 3). New rule points or a rules version 2. Card country, IP address, device or 3-D Secure results: Razorpay does not give them. A0 or N3 on any merchant payment.

## 5. Checks

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
```

Then, on the owner's computer and with the owner's yes: LC-9 and LC-10 in the laptop sittings.

## 6. Hand-back

`docs/REQUIREMENTS.md`: FA-40 and FA-41 to "Merged. Laptop check open". FA-07 names version 1.1. `docs/PROGRESS.md`: what the laptop checks still owe. Edit both last.
