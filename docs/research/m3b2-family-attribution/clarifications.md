# M3b findings, clarified

## 1. Rule R, slot by slot

| Assumed delay | Payments on known-risk cards | Fraud share of those | Slots | Used by priority | Used by A0 fallback | Frauds from priority | Frauds from fallback | Smallest daily surplus of known-risk payments |
|---|---|---|---|---|---|---|---|---|
| 0 | 126,655 | 5.4% | 1848 | 1848 | 0 | 1276 (69.0%) | none used | 1352 |
| 1 hour | 126,458 | 5.2% | 1848 | 1848 | 0 | 270 (14.6%) | none used | 1348 |
| 7 days | 123,376 | 5.0% | 1848 | 1848 | 0 | 171 (9.3%) | none used | 1316 |
| 14 days | 120,644 | 5.0% | 1848 | 1848 | 0 | 138 (7.5%) | none used | 1289 |
| 28 days | 114,262 | 5.1% | 1848 | 1848 | 0 | 142 (7.7%) | none used | 1146 |

| Assumed delay | Different proxies prioritised | Top 1 share | Top 5 | Top 10 | Proxies picked more than once |
|---|---|---|---|---|---|
| 0 | 351 | 7% | 21% | 31% | 186 |
| 1 hour | 174 | 15% | 39% | 54% | 109 |
| 7 days | 156 | 17% | 39% | 56% | 102 |
| 14 days | 154 | 17% | 43% | 58% | 107 |
| 28 days | 145 | 16% | 44% | 61% | 92 |

Fraud share by time since the last earlier fraud on the card, all scored payments:

| Hours since | Payments | Frauds | Fraud share |
|---|---|---|---|
| 0 to 0.1 | 1,879 | 1368 | 72.8% |
| 0.1 to 1 | 4,303 | 945 | 22.0% |
| 1 to 24 | 33,367 | 1962 | 5.9% |
| 24 to 168 | 45,097 | 1681 | 3.7% |
| 168 to 169 | 204 | 7 | 3.4% |
| 169 to 336 | 14,455 | 352 | 2.4% |
| 336 to 672 | 12,964 | 251 | 1.9% |
| over 672 | 14,386 | 217 | 1.5% |

## 2. First fraud, four meanings

Eligible frauds: 7,371, on 982 proxies.

| Meaning | Frauds | Different proxies | A0 selected | A2 selected |
|---|---|---|---|---|
| A. No earlier fraud on the proxy since the data began | 588 | 588 | 31 | 12 |
| B. No fraud on the proxy in the previous 7 days | 1415 | 948 | 98 | 119 |
| B. No fraud on the proxy in the previous 28 days | 805 | 774 | 48 | 30 |
| B. No fraud on the proxy in the previous 40 days | 704 | 694 | 40 | 23 |
| C. No label assumed available, delay 7 | 1188 | 594 | 49 | 22 |
| C. No label assumed available, delay 28 | 1568 | 659 | 65 | 72 |
| D. First fraud each setup selected on a proxy | - | - | 153 | 173 |

Group A split: first payment ever seen on the proxy 111 | earlier non-fraud payments 477

Left-censoring. The data starts on day 1, so earlier frauds are invisible.

| Window | Days of history before it | Group A frauds | Share of the window's frauds | Proxy already active in days 1 to 7 | Group A if only 40 days of history were kept |
|---|---|---|---|---|---|
| W1 | 40 | 228 | 9.6% | 117 | 245 |
| W2 | 60 | 198 | 7.6% | 103 | 234 |
| W3 | 80 | 162 | 6.8% | 77 | 221 |

## 3. Promotion rules, exact numbers against A0

| Setup | 1. At least 3 points more | 2. Interval lower end above 0 | 3. No window below -2 points | 4. Five seeds | 5. Gain at gap 28 | 6. AP change at least -0.01 | Rules met |
|---|---|---|---|---|---|---|---|
| A2 | +113 of 56 needed (+6.11 points) | +48.0 | +2.84 / +6.73 / +8.30 | not run | +71 | +0.0275 | 5 |
| N2 | +98 of 56 needed (+5.30 points) | +35.0 | -0.89 / +5.75 / +10.07 | not run | +146 | +0.0399 | 5 |
| N3 | +73 of 56 needed (+3.95 points) | +13.0 | +1.06 / +2.96 / +7.26 | not run | +112 | +0.0362 | 5 |

Separate M3b question, not a promotion rule. N2 against A2, points by window: -3.72 / -0.99 / +1.78
