# Feature candidates

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](../../ML_RESEARCH_SUMMARY.md).

Part of [the M1 audit](M1_MODEL_AUDIT.md). **Original proposals.** The 23 inputs were later built as experiments: see [the feature reference](../m2-feature-engineering/FEATURE_REFERENCE.md).

## Rules for every feature

- Use payments from **strictly earlier seconds** only. Rows in the same second share one snapshot.
- If any part of a key is missing, the feature is missing. There is no shared "unknown customer".
- A known key with no earlier payment gives a count of 0. Averages, ratios and gaps are missing.
- Keys are **proxies**. They are not verified cards or people.
- No label is used, directly or through "past fraud".

## Keys

Measured on training days 31–100 without labels. "Within" is the share of usable rows with an earlier payment in that time.

| Key | Fields | Usable rows | Different keys | Any earlier | 1 h | 24 h | 7 d |
|---|---|---:|---:|---:|---:|---:|---:|
| `card1` | current | 100% | 11,731 | 98.6% | 41% | 78% | 92% |
| **K** | `card1`, `card2`, `card3`, `card5`, `card6`, `addr1` | 87.1% | 31,324 | 94.8% | 22% | 56% | 80% |
| **P** | `card1`, `addr1`, payer domain (current proxy) | 73.5% | 57,056 | 86.4% | 13% | 36% | 62% |

K is the best balance: more specific than `card1`, and usable on more rows than P. It still mixes different people.

## The proposed v2 set

23 new inputs. All use permitted columns, so availability is the same as today's features. `now` is the current payment.

| # | Family | Input | Formula | Business meaning |
|---:|---|---|---|---|
| 1–3 | A | K count, 1 h / 24 h / 7 d | earlier payments of K in the window | Bursts and card testing |
| 4–6 | A | P count, 1 h / 24 h / 7 d | same for P | Same, more specific |
| 7–8 | A | K amount, 24 h / 7 d | sum of earlier amounts | Fast spending |
| 9–10 | A | Seconds since last payment, K / P | `now − last` | Very short gaps, or return after silence |
| 11 | B | Amount ÷ usual | `amount ÷ mean of earlier K amounts`, needs 3 or more | "6 times the usual amount" |
| 12 | B | Amount distance | `(amount − mean) ÷ max(sd, 1)`, needs 3 or more | Unusual for this proxy |
| 13–14 | B | Same amount, 24 h / 7 d | earlier K payments with the same amount | Repeated charges |
| 15 | B | Decimal part | `amount mod 1` | Price pattern or currency conversion |
| 16 | C | New payer domain for K | 1 if never seen with K | Changed contact |
| 17 | C | New region for the card fields | 1 if `addr1` is new for the K fields without `addr1` | Changed billing region |
| 18 | C | New product for K | 1 if never seen with K | Changed behaviour |
| 19 | C | Speed-up | `24 h count ÷ (7 d count ÷ 7)`, needs a 7 d count above 0 | Faster than its own normal |
| 20 | D/G | Domains per K, 7 d | different payer domains | One card, many contacts |
| 21 | D/G | Regions per card fields, 7 d | different `addr1` | One card, many regions |
| 22 | D/G | Cards sharing amount and product, 24 h | different K values | Same charge tried on many cards |
| 23 | E | Hour | `floor(TransactionDT ÷ 3600) mod 24` | Daily rhythm. The true clock offset is unknown. |

For 16–18, "never seen" is missing when K has no earlier payment, so a new card is not called a changed card.

## Family assessment

"Cost" is for training rows. Time per payment is a small constant with a 7-day queue per key.

| | A. Velocity | B. Spending | C. Change | D. Entity | E. Time | F. Dataset columns | G. Graph |
|---|---|---|---|---|---|---|---|
| **Source** | Keys, time | Keys, amount | Keys, domain, region, product | Same | Time | `C`, `D`, `M`, `V`, `dist` | Same as D |
| **Available when scoring** | Yes | Yes | Yes | Yes | Yes | **Unproved** | Yes for aggregates |
| **Leakage risk** | Low with same-second rule | Low | Low | Low | None | Medium, unknown | High for networks: links can carry later rows |
| **When missing** | Missing key gives missing | Needs 3 payments | Needs 1 | Missing key gives missing | Never | Heavy, changes over time | |
| **Time and memory** | 1–3 min, under 100 MB | Same | Same, grows with keys | Same | None | Read only | Network: hours, GPU |
| **Easy to explain** | Very | Very | Very | Good | Fair | **Poor** | Poor |
| **Backend effect** | 7-day queue | Running mean and spread | Set of seen values | 7-day sets | None | New stored fields | Very large |
| **Contract** | Amend | Amend | Amend | Amend | Amend: time is barred as a predictor today | Amend and accept an assumption | Major |
| **Evidence** | [Whitrow 2009](https://eprints.bbk.ac.uk/7462), [Handbook](https://fraud-detection-handbook.github.io/fraud-detection-handbook/Chapter_3_GettingStarted/BaselineFeatureTransformation.html), Razorpay | [Bahnsen 2016](https://doi.org/10.1016/j.eswa.2015.12.030), our amount rule | Stripe reason examples | Stripe, Adyen linking | Bahnsen 2016 | Exploratory test, competition | [arXiv 2604.14231](https://arxiv.org/abs/2604.14231): no gain from links |
| **Against** | [Amazon benchmark](https://arxiv.org/abs/2208.14417): no gain on this data | Current means add little | Untested | Untested | Untested | Masked, drifting | Cost |
| **Priority** | 1 | 1 | 2 | 2 | 3 | Decision | Not V1 |
| **Experiment** | X2 | X3 | X4 | X4 | X5 | R1–R3 | Aggregates in X4 |

## Family F in detail

Public descriptions are short and the exact meaning is masked. Missing rates are for days 1–20, then days 81–100.

| Columns | Public description | Missing | What we found | Recommendation |
|---|---|---|---|---|
| `D1`–`D3` | Days since earlier events | `D2` 56% → 47%, `D3` 55% → 43% | `D3` matches the previous payment 93.5% of the time | Research track R1 |
| `D4`–`D15` | Other time gaps | `D4` 46% → 21%, `D11` 71% → 38%, `D12`–`D14` about 90% | Strong drift | Exclude |
| `C1`–`C14` | Counts linked to the card | Never | Follow earlier activity more than later. `C7` was constant in the test window. `C3` carries no history signal. | Research track R2 |
| `M1`–`M9` | Match checks | `M1`–`M3` 67% → 38% | No gain in the exploratory test | Exclude |
| `dist1`, `dist2` | Distances | 69% → 59%, 92% → 94% | Mostly missing | Exclude |
| `V1`–`V339` | Provider-built features | 6% to 94% by group | 339 opaque values, heavy drift | Exclude |
| `id_*`, device | Identity file | About 76% of payments have none | No observation time | **Keep evaluation-only** |
| `card1` + `addr1` + (`day − D1`) | Competition's card identity | Needs `D1` | Groups 74% of usable rows with at least one other | Only if `D1` is approved. Earlier rows only. |

**Why `C` needs a decision as well as a test.** A good score cannot show that a value was known at payment time. A column updated later would score *better*, not worse. Only the provider's documentation could settle it, and none was found.

**If adopted, disclose:** "Some inputs are counts supplied by the data provider. Their exact definition is not public. We assume they were known when the payment was made."

## Classification of outside ideas

| Idea | Class |
|---|---|
| Averages over the whole file, including later rows | Breaks our time rule |
| Frequency counts over training and test together | Breaks our time rule |
| Giving every payment of a card the same score afterwards | Competition only |
| Whole-dataset `V` column reduction | Competition only |
| Device, IP, login and session behaviour | Needs data we do not have |
| Shared-card graph across merchants | Needs data we do not have |
| Past fraud rate per card or terminal | Uses labels. Excluded. |
| Windowed counts, amount ratios, first-seen flags | **Suitable** |
| Graph network, sequence model, large ensemble | Interesting, impractical for V1 |
