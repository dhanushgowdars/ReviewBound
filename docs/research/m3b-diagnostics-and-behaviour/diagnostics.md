# M3b diagnostics

## 1. Groups by card1 history

Frauds found / reviews (precision).

| Delay | Group | Payments | Frauds | A0 | A2 | A0 recall | A2 recall | Share of +113 |
|---|---|---|---|---|---|---|---|---|
| 0 | U | 2,470 | 111 | 12 / 15 (80%) | 8 / 11 (73%) | 10.8% | 7.2% | -4 |
| 0 | S0 | 58,310 | 477 | 19 / 45 (42%) | 4 / 7 (57%) | 4.0% | 0.8% | -15 |
| 0 | S1 | 126,655 | 6783 | 971 / 1788 (54%) | 1103 / 1830 (60%) | 14.3% | 16.3% | +132 |
| 0 | Missing | 0 | 0 | 0 / 0 | 0 / 0 | - | - | +0 |
| 7 | U | 2,470 | 111 | 12 / 15 (80%) | 8 / 11 (73%) | 10.8% | 7.2% | -4 |
| 7 | S0 | 61,589 | 1077 | 37 / 64 (58%) | 14 / 17 (82%) | 3.4% | 1.3% | -23 |
| 7 | S1 | 123,376 | 6183 | 953 / 1769 (54%) | 1093 / 1820 (60%) | 15.4% | 17.7% | +140 |
| 7 | Missing | 0 | 0 | 0 / 0 | 0 / 0 | - | - | +0 |
| 14 | U | 2,470 | 111 | 12 / 15 (80%) | 8 / 11 (73%) | 10.8% | 7.2% | -4 |
| 14 | S0 | 64,321 | 1224 | 39 / 70 (56%) | 25 / 35 (71%) | 3.2% | 2.0% | -14 |
| 14 | S1 | 120,644 | 6036 | 951 / 1763 (54%) | 1082 / 1802 (60%) | 15.8% | 17.9% | +131 |
| 14 | Missing | 0 | 0 | 0 / 0 | 0 / 0 | - | - | +0 |
| 28 | U | 2,470 | 111 | 12 / 15 (80%) | 8 / 11 (73%) | 10.8% | 7.2% | -4 |
| 28 | S0 | 70,703 | 1457 | 53 / 93 (57%) | 64 / 89 (72%) | 3.6% | 4.4% | +11 |
| 28 | S1 | 114,262 | 5803 | 937 / 1740 (54%) | 1043 / 1748 (60%) | 16.1% | 18.0% | +106 |
| 28 | Missing | 0 | 0 | 0 / 0 | 0 / 0 | - | - | +0 |

## 2. The same, split by whether card1 was in the fitting rows (delay 0)

| Fitting rows | Group | Payments | Frauds | A0 | A2 |
|---|---|---|---|---|---|
| seen | S0 | 57,196 | 469 | 18 / 40 (45%) | 4 / 7 (57%) |
| seen | S1 | 126,564 | 6720 | 965 / 1782 (54%) | 1103 / 1830 (60%) |
| unseen | U | 2,470 | 111 | 12 / 15 (80%) | 8 / 11 (73%) |
| unseen | S0 | 1,114 | 8 | 1 / 5 (20%) | 0 / 0 |
| unseen | S1 | 91 | 63 | 6 / 6 (100%) | 0 / 0 |

## 3. The 94% statistic

| Definition | All payments | All frauds | A0 reviews | A2 reviews |
|---|---|---|---|---|
| M3a: fraud on this card1 in the fitting rows, 1 to 28 days earlier | 100,747 (53.8%) | 5,489 (74.5%) | 1,687 (91.3%) | 1,738 (94.0%) |
| Any fraud on this card1 in the fitting rows | 122,474 (65.3%) | 6,139 (83.3%) | 1,770 (95.8%) | 1,829 (99.0%) |
| Any earlier fraud, scoring days included (S1, delay 0) | 126,655 (67.6%) | 6,783 (92.0%) | 1,788 (96.8%) | 1,830 (99.0%) |
| S1 only because of labels after fitting ended | 4,181 (2.2%) | 644 (8.7%) | 18 (1.0%) | 1 (0.1%) |
| S1 at 7 days | 123,376 (65.8%) | 6,183 (83.9%) | 1,769 (95.7%) | 1,820 (98.5%) |
| S1 at 14 days | 120,644 (64.4%) | 6,036 (81.9%) | 1,763 (95.4%) | 1,802 (97.5%) |
| S1 at 28 days | 114,262 (61.0%) | 5,803 (78.7%) | 1,740 (94.2%) | 1,748 (94.6%) |

## 4. First discovery and repeats

| Count | All frauds | A0 | A2 |
|---|---|---|---|
| 1. First observed fraud on a proxy | 588 | 31 | 12 |
| 2. Fraud with no label available, delay 0 | 588 | 31 | 12 |
| 2. Fraud with a label available, delay 0 | 6783 | 971 | 1103 |
| 2. Fraud with no label available, delay 7 | 1188 | 49 | 22 |
| 2. Fraud with a label available, delay 7 | 6183 | 953 | 1093 |
| 2. Fraud with no label available, delay 14 | 1335 | 51 | 33 |
| 2. Fraud with a label available, delay 14 | 6036 | 951 | 1082 |
| 2. Fraud with no label available, delay 28 | 1568 | 65 | 72 |
| 2. Fraud with a label available, delay 28 | 5803 | 937 | 1043 |
| 3. First fraud a setup selected on each proxy = different proxies | 982 | 153 | 173 |
| Later selections on those proxies | 6389 | 849 | 942 |
| Share of frauds from the top 1 proxies | 4% | 17% | 16% |
| Share of frauds from the top 5 proxies | 12% | 36% | 29% |
| Share of frauds from the top 10 proxies | 19% | 50% | 41% |
| Share of frauds from the top 50 proxies | 49% | 87% | 79% |

## 5. Rule R and known-risk-excluded

Same 1,848 slots.

| Queue | Delay | Found | Precision | Slots used on S1 | vs A0 | 95% | A2 minus it | 95% | W1 / W2 / W3 |
|---|---|---|---|---|---|---|---|---|---|
| R | 0 | 1276 | 69.0% | 1848 | +274 | +169 to +379 | -161 | -258 to -57 | -50 / +9 / -120 |
| R2 | 0 | 993 | 53.7% | 1848 | -9 | -20 to +2 | +122 | +58 to +185 | +16 / +44 / +62 |
| R | 7 | 171 | 9.3% | 1848 | -831 | -940 to -729 | +944 | +841 to +1047 | +286 / +381 / +277 |
| R2 | 7 | 980 | 53.0% | 1848 | -22 | -36 to -7 | +135 | +72 to +199 | +25 / +44 / +66 |
| R | 14 | 138 | 7.5% | 1848 | -864 | -966 to -769 | +977 | +888 to +1066 | +301 / +396 / +280 |
| R2 | 14 | 979 | 53.0% | 1848 | -23 | -38 to -7 | +136 | +73 to +199 | +26 / +44 / +66 |
| R | 28 | 142 | 7.7% | 1848 | -860 | -971 to -757 | +973 | +869 to +1080 | +292 / +396 / +285 |
| R2 | 28 | 971 | 52.5% | 1848 | -31 | -50 to -13 | +144 | +79 to +207 | +34 / +44 / +66 |

Known risk excluded, then ranked again:

| Delay | Payments left | Frauds left | Reviews | A0 found | A2 found | A2 minus A0 | 95% | W1 / W2 / W3 | Underfilled days |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 60,780 | 588 | 1848 | 208 (11.3%) | 221 (12.0%) | +13 | -7 to +35 | -3 / +14 / +2 | 0 |
| 7 | 64,059 | 1188 | 1848 | 315 (17.0%) | 312 (16.9%) | -3 | -37 to +31 | -19 / +7 / +9 | 0 |
| 14 | 66,791 | 1335 | 1848 | 351 (19.0%) | 320 (17.3%) | -31 | -70 to +7 | -32 / -7 / +8 | 0 |
| 28 | 73,173 | 1568 | 1848 | 392 (21.2%) | 373 (20.2%) | -19 | -63 to +29 | -40 / +19 / +2 | 0 |

## 6. Why 19 became 8 on card1 values never seen while fitting

| Measure on unseen values | A0 | A2 |
|---|---|---|
| Reviews spent | 26 | 11 |
| Frauds found | 19 | 8 |
| Found if given A0's daily slots for this group | 19 | 20 |
| Found if given A2's daily slots for this group | 8 | 8 |
| Average precision inside each day's rank, group only | 0.323 | 0.246 |
| ROC AUC, group only | 0.770 | 0.750 |
| Median place of its frauds in the day, 0% is top | 19.6% | 28.6% |
| Same, frauds on seen values | 9.5% | 9.4% |

## 7. Block bootstrap

| Comparison | Method | Point | 95% | Width | At or below zero |
|---|---|---|---|---|---|
| A2 minus A0 | whole days (M3a method) | +113 | +48 to +174 | 126 | 0.00% |
| A2 minus A0 | 3-day blocks | +113 | +47 to +177 | 130 | 0.05% |
| A2 minus A0 | 7-day blocks | +113 | +65 to +161 | 96 | 0.00% |
| A2 minus A0 | 14-day blocks | +113 | +86 to +138 | 52 | 0.00% |
| A2 minus R, delay 0 | whole days (M3a method) | -161 | -258 to -57 | 201 | 99.90% |
| A2 minus R, delay 0 | 3-day blocks | -161 | -278 to -54 | 224 | 99.80% |
| A2 minus R, delay 0 | 7-day blocks | -161 | -256 to -63 | 193 | 99.95% |
| A2 minus R, delay 0 | 14-day blocks | -161 | -225 to -78 | 147 | 100.00% |
| A2 minus R, delay 7 | whole days (M3a method) | +944 | +841 to +1047 | 206 | 0.00% |
| A2 minus R, delay 7 | 3-day blocks | +944 | +833 to +1067 | 234 | 0.00% |
| A2 minus R, delay 7 | 7-day blocks | +944 | +809 to +1060 | 251 | 0.00% |
| A2 minus R, delay 7 | 14-day blocks | +944 | +886 to +1042 | 156 | 0.00% |
| A2 minus R, delay 14 | whole days (M3a method) | +977 | +888 to +1066 | 178 | 0.00% |
| A2 minus R, delay 14 | 3-day blocks | +977 | +890 to +1085 | 195 | 0.00% |
| A2 minus R, delay 14 | 7-day blocks | +977 | +897 to +1074 | 177 | 0.00% |
| A2 minus R, delay 14 | 14-day blocks | +977 | +946 to +1067 | 121 | 0.00% |
| A2 minus R, delay 28 | whole days (M3a method) | +973 | +869 to +1080 | 211 | 0.00% |
| A2 minus R, delay 28 | 3-day blocks | +973 | +855 to +1110 | 255 | 0.00% |
| A2 minus R, delay 28 | 7-day blocks | +973 | +868 to +1103 | 235 | 0.00% |
| A2 minus R, delay 28 | 14-day blocks | +973 | +935 to +1090 | 155 | 0.00% |

## 8. Is the gain a few proxies? (chosen after seeing results)

Proxies where A2 selected more frauds: 104 (+339). Fewer: 82 (-226). Largest single loss: -29.

| Top proxies | Their net part | Gain after subtracting | Payments removed | Reviews after ranking again | A0 found | A2 found | A2 minus A0 | 95% | W1 / W2 / W3 |
|---|---|---|---|---|---|---|---|---|---|
| 1 | +20 | +93 | 56 | 1848 | 1002 | 1101 | +99 | +39 to +158 | +16 / +38 / +45 |
| 5 | +83 | +30 | 2,731 | 1848 | 999 | 1059 | +60 | +4 to +116 | +6 / +28 / +26 |
| 10 | +131 | -18 | 6,222 | 1848 | 892 | 930 | +38 | -16 to +92 | -6 / +22 / +22 |
| 50 | +275 | -162 | 19,494 | 1848 | 865 | 831 | -34 | -81 to +14 | -21 / -4 / -9 |

## 9. Added after the results: how fast does rule R fade?

| Assumed delay | R found | Precision | Median time since the label became available |
|---|---|---|---|
| 0 | 1276 | 69.0% | 0.03 hours |
| 1 hour | 270 | 14.6% | 0.18 hours |
| 6 hours | 199 | 10.8% | 0.32 hours |
| 1 day | 198 | 10.7% | 0.19 hours |
| 3 days | 179 | 9.7% | 0.21 hours |
| 7 days | 171 | 9.3% | 0.22 hours |

A separate, slower count of R at 7 days gives the same 171.

## 10. Saved A2 models and unseen card1 codes

| Window | card1 codes | Kept by LightGBM | Unseen code unknown to model | Unseen, dropped and NaN score the same | Fitting rows on dropped codes | Their fraud share | Fraud share, kept codes | Missing card1 in fitting | Fraud share, unseen later |
|---|---|---|---|---|---|---|---|---|---|
| W1 | 9261 | 4753 | True | yes | 3.6% | 1.62% | 2.81% | 0 | 4.46% |
| W2 | 10205 | 5244 | True | yes | 3.2% | 2.08% | 3.15% | 0 | 5.63% |
| W3 | 11001 | 5204 | True | yes | 3.5% | 2.58% | 3.38% | 0 | 4.84% |
