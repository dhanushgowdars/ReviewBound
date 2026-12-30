# Evidence for choosing one candidate

Made by evidence.py from saved files. Nothing was trained.

- **Same days throughout:** 60 reused training days, 1,848 reviews, 187,435 payments, 7,371 frauds.
- **Unsampled:** one run on all allowed fitting rows. **Sampled:** five runs, each tree on 90% of rows.
- **Late:** the last 28 fitting days are removed. It is not a measured reporting delay.
- **P1** is reference only and cannot be chosen.

## 1. Inputs

| Setup | Encoding | Inputs | Behaviour families | Released inputs left out | Model columns in W3 | Setup hash |
|---|---|---|---|---|---|---|
| A0 | one_hot | 16 | none | none | 12215 | 33d05f16f4a690dd |
| A2 | native | 16 | none | none | 16 | c8ebbe321a10dbe9 |
| B4 | native | 19 | sharing | none | 19 | 388f4de63f5b083d |
| L5 | native | 38 | velocity, amount, change, sharing | none | 38 | f48c6f52ac9029bb |
| N2 | native | 39 | velocity, amount, change, sharing, time | none | 39 | 3a05e7f8b2415d7e |
| N3 | native | 38 | velocity, amount, change, sharing, time | card1 | 38 | 56489a0878386536 |
| P1 | native | 37 | velocity, amount, change, sharing, time | card1, card2 | 37 | 208517400660e869 |

Released inputs: TransactionAmt, card1_prior_count, card1_prior_mean_amount, proxy_prior_count, proxy_prior_mean_amount, ProductCD, card1, card2, card3, card4, card5, card6, addr1, addr2, P_emaildomain, R_emaildomain.

velocity: k_count_1h, k_count_24h, k_count_7d, p_count_1h, p_count_24h, p_count_7d, k_amount_sum_24h, k_amount_sum_7d, k_seconds_since_last, p_seconds_since_last.

amount: k_amount_ratio, k_amount_distance, k_same_amount_24h, k_same_amount_7d, amount_decimal_part.

change: k_new_payer_domain, cards_new_region, k_new_product, k_speed_up.

sharing: k_payer_domains_7d, cards_regions_7d, same_charge_cards_24h.

time: relative_hour.

## 2. Frauds found

| Setup | Unsampled full | Unsampled late | Sampled full, mean ± sd (range) | Sampled late, mean ± sd (range) | Same-seed gain, full | Same-seed gain, late | Unsampled gain, full (95% over days) |
|---|---|---|---|---|---|---|---|
| A0 | 1002 | 535 | 992.6 ± 7.9 (986 to 1006) | 530.8 ± 14.0 (515 to 542) | – | – | – |
| A2 | 1115 | 606 | 1110.8 ± 9.9 (1098 to 1123) | 605.6 ± 11.3 (587 to 614) | +118.2 (lowest +107) | +74.8 (lowest +45) | +113 (+48 to +174) |
| B4 | 1128 | 622 | 1113.6 ± 8.0 (1100 to 1120) | 622.2 ± 8.9 (608 to 629) | +121.0 (lowest +112) | +91.4 (lowest +66) | +126 (+69 to +184) |
| L5 | 1124 | 648 | 1110.6 ± 10.6 (1099 to 1127) | 651.6 ± 12.1 (634 to 663) | +118.0 (lowest +107) | +120.8 (lowest +92) | +122 (+67 to +178) |
| N2 | 1100 | 681 | 1120.0 ± 9.0 (1111 to 1132) | 656.2 ± 11.7 (643 to 669) | +127.4 (lowest +105) | +125.4 (lowest +110) | +98 (+35 to +158) |
| N3 | 1075 | 647 | 1067.2 ± 10.3 (1051 to 1076) | 666.6 ± 21.6 (648 to 702) | +74.6 (lowest +62) | +135.8 (lowest +106) | +73 (+13 to +128) |
| P1 | 1025 | 710 | 1020.8 ± 13.2 (1005 to 1040) | 713.2 ± 11.3 (697 to 727) | +28.2 (lowest -1) | +182.4 (lowest +169) | +23 (-34 to +80) |

## 3. Precision, average precision and worst window

| Setup | Precision full | Precision late | AP full: unsampled / sampled | AP late: unsampled / sampled | Lowest-precision window, full | Lowest-precision window, late | Worst window change from A0, any seed, points |
|---|---|---|---|---|---|---|---|
| A0 | 53.7% | 28.7% | 0.2791 / 0.2785 | 0.1430 / 0.1416 | W3, 38.7% | W3, 26.6% | – |
| A2 | 60.1% | 32.8% | 0.3067 / 0.3111 | 0.1548 / 0.1578 | W3, 48.7% | W3, 28.3% | +0.89 |
| B4 | 60.3% | 33.7% | 0.3139 / 0.3159 | 0.1646 / 0.1648 | W3, 49.4% | W3, 29.4% | +0.71 |
| L5 | 60.1% | 35.3% | 0.3214 / 0.3270 | 0.1749 / 0.1759 | W3, 49.0% | W3, 29.8% | -2.13 |
| N2 | 60.6% | 35.5% | 0.3190 / 0.3287 | 0.1774 / 0.1791 | W3, 49.7% | W3, 28.9% | -3.01 |
| N3 | 57.7% | 36.1% | 0.3153 / 0.3156 | 0.1758 / 0.1779 | W3, 46.2% | W3, 29.7% | -1.06 |
| P1 | 55.2% | 38.6% | 0.3036 / 0.3060 | 0.1886 / 0.1892 | W3, 45.0% | W3, 37.3% | -4.79 |

## 4. Where the frauds are, sampled seed means

Frauds found / reviews spent. The last two columns are the share of found frauds on a `card1` value with an earlier fraud, if labels arrive after 0 or 28 days.

Full labels:

| Setup | First observed positive (588 frauds) | Unseen card1 (182 frauds) | Product C (2,560 frauds) | Region missing (2,561 frauds) | Known, 0 days | Known, 28 days |
|---|---|---|---|---|---|---|
| A0 | 32.6 / 69 | 20.0 / 28 | 532.4 / 1145 | 532.4 / 1134 | 96.7% | 93.2% |
| A2 | 15.0 / 22 | 12.4 / 16 | 456.8 / 880 | 456.8 / 880 | 98.6% | 94.4% |
| B4 | 19.8 / 34 | 13.2 / 18 | 450.8 / 852 | 450.8 / 852 | 98.2% | 93.4% |
| L5 | 21.2 / 34 | 12.0 / 16 | 422.6 / 839 | 422.6 / 839 | 98.1% | 93.8% |
| N2 | 20.0 / 32 | 10.6 / 15 | 432.6 / 862 | 432.6 / 861 | 98.2% | 94.3% |
| N3 | 40.0 / 98 | 19.2 / 30 | 421.0 / 873 | 421.0 / 874 | 96.3% | 90.5% |
| P1 | 55.4 / 140 | 26.8 / 41 | 394.4 / 823 | 394.6 / 823 | 94.6% | 87.4% |

Late labels:

| Setup | First observed positive (588 frauds) | Unseen card1 (182 frauds) | Product C (2,560 frauds) | Region missing (2,561 frauds) | Known, 0 days | Known, 28 days |
|---|---|---|---|---|---|---|
| A0 | 27.8 / 115 | 12.0 / 20 | 287.4 / 1183 | 287.6 / 1183 | 94.8% | 88.1% |
| A2 | 6.2 / 11 | 4.8 / 5 | 327.2 / 1225 | 327.4 / 1225 | 99.0% | 98.0% |
| B4 | 6.4 / 14 | 5.2 / 6 | 310.2 / 1115 | 310.2 / 1114 | 99.0% | 97.7% |
| L5 | 8.8 / 16 | 7.2 / 8 | 346.6 / 1187 | 346.6 / 1187 | 98.6% | 97.6% |
| N2 | 6.8 / 16 | 7.4 / 9 | 349.0 / 1182 | 349.0 / 1183 | 99.0% | 97.7% |
| N3 | 27.8 / 110 | 11.6 / 17 | 358.0 / 1197 | 358.0 / 1198 | 95.8% | 90.9% |
| P1 | 51.2 / 202 | 16.0 / 27 | 362.2 / 1012 | 362.2 / 1012 | 92.8% | 87.3% |

## 5. Cost, sampled runs with all fitting days

| Setup | choose_trees | cpu | fit | predict | prepare | Model file |
|---|---|---|---|---|---|---|
| A0 | 0.00 | 49.34 | 10.08 | 0.41 | 6.96 | 2.3 to 2.3 MB |
| A2 | 0.00 | 53.28 | 9.05 | 0.60 | 4.83 | 4.8 to 5.8 MB |
| B4 | 0.00 | 48.66 | 7.46 | 0.51 | 4.09 | 4.6 to 5.5 MB |
| L5 | 0.00 | 59.43 | 10.36 | 0.51 | 4.43 | 4.4 to 5.2 MB |
| N2 | 0.00 | 66.33 | 11.77 | 0.59 | 4.66 | 4.5 to 5.3 MB |
| N3 | 0.00 | 61.43 | 11.95 | 0.45 | 4.13 | 2.4 to 2.5 MB |
| P1 | 0.00 | 52.99 | 9.33 | 0.38 | 3.52 | 2.3 to 2.3 MB |

## 6. The agreed order, and a withdrawn tie-break

**Agreed order (P-019 and the M3c-1 protocol):** mean frauds with late labels, highest first. N3 666.6, N2 656.2, L5 651.6, B4 622.2, A2 605.6. **N3 leads.**

**Withdrawn:** the steps below were written after the results were known, and were never approved. They are kept as a record.

Level means: the 95% interval over days of the seed-averaged difference includes zero. That definition was frozen before M3c-1 was trained.

| Step | Leader | Setup | Difference | 95% over days | 7-day blocks | Result |
|---|---|---|---|---|---|---|
| 1. Late | N3 | A2 | -61.0 | -101 to -23 | -115 to -42 | Behind, leaves |
| 1. Late | N3 | B4 | -44.4 | -81 to -8 | -104 to -32 | Behind, leaves |
| 1. Late | N3 | L5 | -15.0 | -50 to +19 | -65 to +8 | Level, stays |
| 1. Late | N3 | N2 | -10.4 | -44 to +22 | -43 to +4 | Level, stays |
| 2. Full | N2 | L5 | -9.4 | -28 to +11 | -26 to -2 | Level, stays |
| 2. Full | N2 | N3 | -52.8 | -87 to -21 | -84 to -32 | Behind, leaves |

Step 3, fewest inputs: L5 38, N2 39 → L5

## 7. Rough size of an M4B result

The unsampled gain over A0, scaled from 1,848 reviews on 60 days to 1,143 on 39. It assumes the same effect on new days. These gains come from days used to choose, so they are probably too high.

| Setup | Expected extra frauds | Rough 95% range |
|---|---|---|
| A2 | +70 | +22 to +118 |
| B4 | +78 | +34 to +122 |
| L5 | +75 | +33 to +118 |
| N2 | +61 | +13 to +108 |
| N3 | +45 | +1 to +89 |
