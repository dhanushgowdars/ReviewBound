# Experimental feature reference

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](../../ML_RESEARCH_SUMMARY.md).

Part of [the M2 report](M2_REPORT.md). **These 23 inputs are experimental (P-011).** The released model does not use them. The original [feature contract](../../FEATURE_CONTRACT.md) is unchanged and still governs the product.

Code: [`experiments/features.py`](../../../experiments/features.py). The tables below are written from it, and a test checks that they match.

## Rules for every input

- **Time:** a window of *w* seconds before time *t* covers `t − w ≤ s < t`. A payment exactly 24 hours ago counts. A payment in the same second never does.
- **Same second:** all payments in one second are scored against the same history, then added. Their order and IDs make no difference.
- **Missing key:** if any part of a key is missing, the input is missing. Missing keys never share a history.
- **Known key, no history:** counts and sums are 0. Averages, gaps and comparisons are missing.
- **Amounts:** kept as whole millionths of a dollar, so running totals are exact. Negative, infinite or over-precise amounts are refused.
- **No limits applied:** nothing is clipped, scaled or filled in. Two divisions are guarded: `k_amount_ratio` is missing when the usual amount is under $1, and `k_amount_distance` divides by at least $1.
- **Labels:** never read. No fraud rate per card exists.
- **Type:** `float64` from the engine, stored as `float32`, missing as `NaN`.
- **Available:** every input needs only the payment itself and strictly earlier payments.

**Keys.** K is `card1`, `card2`, `card3`, `card5`, `card6` and `addr1`. P is `card1`, `addr1` and `P_emaildomain`. The *card fields* are K without `addr1`. All are **proxies**, not verified cards or people.

## Velocity (M1 family A)

| M1 # | Input | Formula | Window | Missing when | No history | Meaning | Wording for reviewers |
|---:|---|---|---|---|---|---|---|
| 1 | `k_count_1h` | number of earlier K payments | 1 hour | any part of K is missing | 0 | Short bursts, such as card testing | "{value} earlier payments with the same card details and region" |
| 2 | `k_count_24h` | number of earlier K payments | 24 hours | any part of K is missing | 0 | Short bursts, such as card testing | "{value} earlier payments with the same card details and region" |
| 3 | `k_count_7d` | number of earlier K payments | 7 days | any part of K is missing | 0 | Short bursts, such as card testing | "{value} earlier payments with the same card details and region" |
| 4 | `p_count_1h` | number of earlier P payments | 1 hour | any part of P is missing | 0 | Short bursts, such as card testing | "{value} earlier payments with the same card, region and payer email domain" |
| 5 | `p_count_24h` | number of earlier P payments | 24 hours | any part of P is missing | 0 | Short bursts, such as card testing | "{value} earlier payments with the same card, region and payer email domain" |
| 6 | `p_count_7d` | number of earlier P payments | 7 days | any part of P is missing | 0 | Short bursts, such as card testing | "{value} earlier payments with the same card, region and payer email domain" |
| 7 | `k_amount_sum_24h` | sum of known earlier K amounts | 24 hours | any part of K is missing, or if earlier payments exist but none has an amount | 0 | Fast spending | "${value} spent with these card details in the last 24 hours" |
| 8 | `k_amount_sum_7d` | sum of known earlier K amounts | 7 days | any part of K is missing, or if earlier payments exist but none has an amount | 0 | Fast spending | "${value} spent with these card details in the last 7 days" |
| 9 | `k_seconds_since_last` | t - time of the latest earlier K payment | All earlier | any part of K is missing | Missing: nothing to compare with | Very short gaps, or return after silence | "{value} since the previous payment" |
| 10 | `p_seconds_since_last` | t - time of the latest earlier P payment | All earlier | any part of P is missing | Missing: nothing to compare with | Very short gaps, or return after silence | "{value} since the previous payment with this email domain" |

## Amount (M1 family B)

| M1 # | Input | Formula | Window | Missing when | No history | Meaning | Wording for reviewers |
|---:|---|---|---|---|---|---|---|
| 11 | `k_amount_ratio` | amount / mean of known earlier K amounts | All earlier | K or the amount is missing | Missing below 3 known earlier amounts, or if their mean is under $1 | Unusually large or small for these card details | "{value} times the usual amount" |
| 12 | `k_amount_distance` | (amount - mean) / max(sample standard deviation, $1) | All earlier | K or the amount is missing | Missing below 3 known earlier amounts | Unusual after allowing for normal variation | "{value} typical steps from the usual amount" |
| 13 | `k_same_amount_24h` | earlier K payments with exactly this amount | 24 hours | K or the amount is missing | 0 | Repeated charges | "{value} earlier payments of exactly this amount in 24 hours" |
| 14 | `k_same_amount_7d` | earlier K payments with exactly this amount | 7 days | K or the amount is missing | 0 | Repeated charges | "{value} earlier payments of exactly this amount in 7 days" |
| 15 | `amount_decimal_part` | amount mod 1 | None | the amount is missing | Not affected by history | Price pattern or currency conversion | "Amount ends in {value}" |

## Change (M1 family C)

| M1 # | Input | Formula | Window | Missing when | No history | Meaning | Wording for reviewers |
|---:|---|---|---|---|---|---|---|
| 16 | `k_new_payer_domain` | 1 if the payer domain was never seen with K, else 0 | All earlier | K or the domain is missing | Missing: nothing to compare with | Changed contact | "First time this email domain appears with these card details" |
| 17 | `cards_new_region` | 1 if addr1 was never seen with the five card fields, else 0 | All earlier | a card field or addr1 is missing | Missing: nothing to compare with | Changed billing region | "First time this region appears with these card details" |
| 18 | `k_new_product` | 1 if the product was never seen with K, else 0 | All earlier | K or the product is missing | Missing: nothing to compare with | Changed behaviour | "First time this product code appears with these card details" |
| 19 | `k_speed_up` | 24-hour count / (7-day count / 7) | 24 hours and 7 days | any part of K is missing | Missing if there is no K payment in 7 days | Faster than its own recent normal. Always 7 when the whole week's activity is from the last day, so new keys score high | "{value} times its own weekly pace" |

## Sharing (M1 family D/G)

| M1 # | Input | Formula | Window | Missing when | No history | Meaning | Wording for reviewers |
|---:|---|---|---|---|---|---|---|
| 20 | `k_payer_domains_7d` | different payer domains on earlier K payments | 7 days | any part of K is missing | 0 | One set of card details, many contacts | "{value} email domains used with these card details in 7 days" |
| 21 | `cards_regions_7d` | different addr1 values on earlier payments with the same five card fields | 7 days | a card field is missing | 0 | One set of card details, many regions | "{value} regions used with these card details in 7 days" |
| 22 | `same_charge_cards_24h` | different complete K values on earlier payments with this amount and product | 24 hours | the amount or product is missing | 0 | The same charge tried on many cards | "This charge appeared with {value} different card details in 24 hours" |

## Time (M1 family E)

| M1 # | Input | Formula | Window | Missing when | No history | Meaning | Wording for reviewers |
|---:|---|---|---|---|---|---|---|
| 23 | `relative_hour` | floor(t / 3600) mod 24 | None | Never missing | Not affected by history | Position in a repeating 24-hour cycle. The dataset does not give the real clock time, so this is not a verified local hour | "Hour {value} of the dataset's 24-hour cycle" |

## Sources, cost and contract change

| Input | Source columns | Cost | Change to the contract |
|---|---|---|---|
| `k_count_1h` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `k_count_24h` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `k_count_7d` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `p_count_1h` | `card1`, `addr1`, `P_emaildomain`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `p_count_24h` | `card1`, `addr1`, `P_emaildomain`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `p_count_7d` | `card1`, `addr1`, `P_emaildomain`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `k_amount_sum_24h` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `TransactionAmt`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `k_amount_sum_7d` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `TransactionAmt`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `k_seconds_since_last` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `p_seconds_since_last` | `card1`, `addr1`, `P_emaildomain`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `k_amount_ratio` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `TransactionAmt`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `k_amount_distance` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `TransactionAmt`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `k_same_amount_24h` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `TransactionAmt`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `k_same_amount_7d` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `TransactionAmt`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `amount_decimal_part` | `TransactionAmt` | Constant work per payment | Add this derived history input (P-011) |
| `k_new_payer_domain` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `P_emaildomain`, `TransactionDT` | Constant work; keeps each domain seen per key | Add this derived history input (P-011) |
| `cards_new_region` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `TransactionDT` | Constant work; keeps each region seen per key | Add this derived history input (P-011) |
| `k_new_product` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `ProductCD`, `TransactionDT` | Constant work; keeps each product seen per key | Add this derived history input (P-011) |
| `k_speed_up` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `k_payer_domains_7d` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `P_emaildomain`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `cards_regions_7d` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `TransactionDT` | Constant work per payment | Add this derived history input (P-011) |
| `same_charge_cards_24h` | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1`, `TransactionAmt`, `TransactionDT`, `ProductCD` | Constant work per payment | Add this derived history input (P-011) |
| `relative_hour` | `TransactionDT` | Constant work per payment | Allow a periodic input from TransactionDT, barred today (P-011) |

Each payment enters and leaves each window once, so cost does not grow with history. The all-time inputs keep a few totals and the values seen for each key.

## Interpretation notes

- **`relative_hour` is not a clock time.** The dataset hides its start time. Hour 0 may be any real hour.
- **`k_speed_up` is always 7 for a key whose whole week happened today.** New keys therefore look fast. Read it with `k_count_7d`.
- **Early days have less history.** On days 1 to 20, 45% of amount comparisons are missing, against 22% on days 81 to 100. A model could partly learn the date from this.
- **`addr1` is part of K.** A new region also makes a new K, so `cards_new_region` uses the card fields only.
- **The wording is proposed text.** No screen uses it.
