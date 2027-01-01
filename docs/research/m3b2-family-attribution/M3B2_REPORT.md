# M3b-2 report: attribution of the behaviour input families

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](../../ML_RESEARCH_SUMMARY.md).

**Date:** 23 December 2026. **Branch:** `v1/m3b2-family-attribution`. 87 fits, none failed.

**Objective.** Determine which behaviour input families contribute to the results, and how much depends on the numbered card codes.

**Method.** Each family was added to A2 alone and removed from the full set (N2) alone. Combinations were selected by a rule committed beforehand, and two further setups drop the card codes. Every setup was fitted with full and with late labels.

| Topic | Finding |
|---|---|
| One family with full labels | **No clear gain.** The best, sharing, adds 13 frauds, and the interval includes zero. |
| Families with late labels | **A gain only in combination.** One at a time they add −12 to +16. All five add 75. |
| Reliability of N2's +75 | **Not yet established.** Every version with one family removed loses 33 to 78 of it. The five-seed check is needed to settle this. |
| Removing the card codes | **A trade-off.** Without raw `card1` and `card2` (P1), the late-label result is the best of all and the first-fraud result is one of the two best. Full-label results are too weak to promote. |
| Decision | **No model is promoted.** A0, A2, N2 and N3 go to the five-seed check, plus **L5** and **B4** by the written rule. |

These days have been used many times, so all of this is exploratory. **Follow-up:** the [M3c-1 report](../m3c1-seed-stability/M3C1_REPORT.md) covers the five-seed check.

| Document | Content |
|---|---|
| [PROTOCOL.md](PROTOCOL.md) | The plan, committed before training |
| [clarifications.md](clarifications.md) | Rule R, first fraud and promotion numbers |
| [results.md](results.md) | Every metric for every setup |

**Names.** *Full labels*: fitted on all fitting days. *Late labels*: the last 28 fitting days removed. This is a stress test, not a copy of real reporting delays.

## 1. Clarification of the M3b findings

### Rule R

**R fell from 1,276 to 171 because its order only works within minutes of a fraud.** The implementation was checked and is correct: the most recent known fraud comes first, then the earlier payment, then the smaller ID.

| Time since the card's last fraud | Fraud share |
|---|---:|
| Up to 6 minutes | **72.8%** |
| 6 minutes to 1 hour | 22.0% |
| 1 to 24 hours | 5.9% |
| 1 to 7 days | 3.7% |
| Over 28 days | 1.5% |

With a 7-day delay, R cannot see those first minutes.

| Assumed delay | Known-risk payments | Slots for known risk | Slots for A0 | Frauds from known-risk slots | Different proxies | Top 10 proxies' share |
|---|---:|---:|---:|---:|---:|---:|
| 0 days | 126,655 | 1,848 | **0** | 1,276 (69.0%) | 351 | 31% |
| 7 days | 123,376 | 1,848 | **0** | 171 (9.3%) | 156 | 56% |
| 14 days | 120,644 | 1,848 | **0** | 138 (7.5%) | 154 | 58% |
| 28 days | 114,262 | 1,848 | **0** | 142 (7.7%) | 145 | 61% |

- **A0 never filled a slot.** Every day had at least 1,146 more known-risk payments than slots. In practice R was a pure recency rule, and its A0 part never acted.
- **R2**, which uses A0's order, was written into the M3b protocol before R was run. It was added by this project when M3a's results were already known, so it is supplementary, not independent evidence.

### First fraud

**The 588 are frauds with no earlier fraud on the same `card1` since the data began.** 111 are the proxy's first payment. 477 follow only non-fraud payments. They are on 588 different proxies.

| Meaning | Frauds | A0 found | A2 found |
|---|---:|---:|---:|
| No earlier fraud since the data began | 588 | 31 | 12 |
| No fraud in the previous 28 days | 805 | 48 | 30 |
| No label assumed available, 28-day delay | 1,568 | 65 | 72 |
| First fraud each setup found on a proxy | | 153 | 173 |

**The start of the data hides earlier frauds.** The first window has 40 days of history before it, and the last has 80. Some of the 588 are therefore not true firsts. In the last window, 162 would become 221 if only 40 days of history were kept.

### Promotion rules

All against A0, treated the same way.

| Rule | A2 | N2 | N3 |
|---|---|---|---|
| 1. At least 56 more (3 points) | +113 (+6.11) | +98 (+5.30) | +73 (+3.95) |
| 2. Interval above zero, lower end | +48 | +35 | +13 |
| 3. No window below −2 points | +2.84 / +6.73 / +8.30 | −0.89 / +5.75 / +10.07 | +1.06 / +2.96 / +7.26 |
| 4. Five seeds | Not run | Not run | Not run |
| 5. Gain with late labels | +71 | +146 | +112 |
| 6. Average precision, at most −0.01 | +0.028 | +0.040 | +0.036 |

**N2 passes rule 3 but "failed in W1" in the M3b report.** These are different comparisons. Rule 3 compares with **A0**, where N2 loses 0.89 points in W1. The M3b question compared with **A2**, where it loses 3.72. The rules did not change. **N3 also meets five of six,** which the original M3b report did not state.

## 2. One family added at a time

Added to A2. Frauds found in 1,848 reviews.

| Setup | Full labels | vs A2 (95%) | Late labels | vs A2 (95%) | First frauds |
|---|---:|---|---:|---|---:|
| A0 | 1,002 | −113 | 535 | −71 | 31 |
| **B0 = A2** | 1,115 | | 606 | | 12 |
| **B1** velocity | 1,124 | +9 (−24 to +44) | 610 | +4 (−32 to +35) | 13 |
| **B2** amount | 1,118 | +3 (−38 to +43) | 611 | +5 (−31 to +42) | 9 |
| **B3** change | 1,101 | −14 (−45 to +18) | 619 | +13 (−16 to +41) | 15 |
| **B4** sharing | **1,128** | +13 (−14 to +39) | 622 | +16 (−19 to +51) | 16 |
| **B5** time | 1,119 | +4 (−28 to +37) | 594 | −12 (−42 to +16) | 11 |
| **B6 = N2** all | 1,100 | −15 (−53 to +25) | **681** | **+75 (+33 to +118)** | 15 |

**No single family shows a proven gain.** B4's lead over A0 comes almost entirely from native categories: +113 of +126.

## 3. One family removed at a time

Removed from N2. A negative difference means that N2 benefited from that family.

| Setup | Full labels | vs N2 (95%) | Late labels | vs N2 (95%) | First frauds |
|---|---:|---|---:|---|---:|
| **N2** | 1,100 | | 681 | | 15 |
| **L1** no velocity | 1,108 | +8 (−17 to +32) | 621 | **−60 (−92 to −32)** | 18 |
| **L2** no amount | 1,112 | +12 (−24 to +44) | 603 | **−78 (−115 to −42)** | 14 |
| **L3** no change | 1,111 | +11 (−15 to +36) | 640 | **−41 (−72 to −13)** | 16 |
| **L4** no sharing | 1,119 | +19 (−14 to +50) | 631 | **−50 (−78 to −23)** | 15 |
| **L5** no time | **1,124** | +24 (−7 to +53) | 648 | −33 (−75 to +8) | **20** |

## 4. Contribution of each family

| Topic | Finding |
|---|---|
| Gain when added alone | None that can be distinguished from noise |
| Gain only with the other families | Velocity, amount, change and sharing, with late labels |
| Redundant | With full labels, all of them: the model with raw `card1` gains nothing reliable |
| Possible harm | Time: removing it gives +24 with full labels. With late labels, removing it costs 33. Neither is clear. |
| Effect on first frauds | Very small. Sharing is best, at +4 when added alone. **Removing `card1` matters far more.** |
| Effect with late labels | Amount, velocity, sharing and change contribute, but only in the full set |

**Interaction.** With late labels, the five separate gains add up to 26, but together they give 75.

**Alternative explanation: chance.** If N2's single result were favourable by chance, every version with something removed would look worse. Half of N2's gain (38 of 75) is in W2, where it finds 255. A2 and all 11 other close variants with raw `card1` find 201 to 225. The gain is spread over many days: without its best five it is still +44.

The labels produced by the predefined rule are in [results.md](results.md). They describe four families as helpful alone with late labels, but those gains are only 4 to 16 frauds.

## 5. Combinations

The runner selected these by the rule committed beforehand.

| Setup | Selection | Full labels | Late labels | First frauds | Conclusion |
|---|---|---:|---:|---:|---|
| **C1** compact | Largest totals: amount and velocity | 1,107 | 648 | 14 | L5 is as good or better on all three |
| **C2** late labels | All five families qualified | 1,100 | 681 | 15 | Same as N2, not trained again |
| **C3** first frauds | Amount, change, sharing, no `card1` | 1,045 | 648 | 44 | **Fails promotion rules 1 and 2** |

## 6. Dependence on card codes

`card1`, `card2`, `card3` and `card5` are numbered codes with 11,735, 499, 102 and 108 values. `card4` and `card6` hold brand and type, so they stayed.

| Setup | Raw codes removed | Card history | Behaviour | Full labels | Late labels | First frauds / reviews on them |
|---|---|---|---|---:|---:|---:|
| A2 | None | Yes | No | **1,115** | 606 | 12 / 18 |
| N1 | `card1` | Yes | No | 1,078 | 600 | 23 / 62 |
| N4 | `card1` | **No** | No | 1,043 | 667 | 31 / 98 |
| N2 | None | Yes | Yes | 1,100 | 681 | 15 / 25 |
| N3 | `card1` | Yes | Yes | 1,075 | 647 | 39 / 103 |
| **P1** | `card1`, `card2` | Yes | Yes | 1,025 | **710** | **59** / 152 |
| P2 | `card1`, `card2`, `card3`, `card5` | Yes | Yes | 972 | 682 | **65** / 216 |

- **Card codes help when labels are fresh and can hurt when they are old.** P1 loses 90 to A2 with full labels (−152 to −27) and gains 104 with late labels (+36 to +171).
- **P1 is not clearly better than N2 with late labels:** +29 (−39 to +96).
- **Dependence moved from `card1` to `card2`, and then to behaviour.** `card2` takes 27% to 30% of the gain when `card1` goes. Without both, `addr1` rises only from 14% to 18%, and behaviour from 27% to 36%.
- **P1 and P2 still use history built from the card codes.** They drop the values, not the link between payments.
- **P1 fails promotion rules 1 and 2:** +23 against A0, and 56 are needed. P2 also fails rule 3.

## 7. First frauds, new cards and segments

Full labels, frauds found / reviews.

| Setup | First fraud (588) | Unseen `card1` (182) | Product C (2,560) | Product W (3,327) | Region missing (2,561) |
|---|---:|---:|---:|---:|---:|
| A0 | 31 / 60 | 19 / 26 | **559** / 1,189 | 227 / 348 | **559** / 1,178 |
| A2 | 12 / 18 | 8 / 11 | 455 / 890 | 468 / 668 | 455 / 891 |
| B4 | 16 / 31 | 11 / 16 | 465 / 865 | 449 / 631 | 465 / 865 |
| L5 | 20 / 31 | 14 / 19 | 422 / 836 | **471** / 658 | 422 / 836 |
| N2 | 15 / 25 | 9 / 13 | 423 / 877 | 463 / 644 | 423 / 878 |
| N3 | 39 / 103 | 17 / 27 | 446 / 887 | 349 / 534 | 446 / 888 |
| P1 | **59** / 152 | **28** / 43 | 408 / 826 | 253 / 430 | 408 / 826 |

**Even P1 finds only 10% of first frauds.** With late labels, A2, B4, N2 and L5 find 6 to 10 of the 588, N3 finds 29 and P1 finds 58.

## 8. Shortlist for five seeds

"Not beaten" means no other setup is as good or better on full labels, late labels **and** first frauds.

| Setup | Full | Late | First | Distinguishing strength | Limitation |
|---|---:|---:|---:|---|---|
| **A0** | 1,002 | 535 | 31 | The released reference | Weakest with late labels |
| **A2** | 1,115 | 606 | 12 | Simplest gain: 16 inputs | Beaten by B1, B4, L4 and L5 |
| **N2** | 1,100 | **681** | 15 | Best late-label result among setups that can still pass | May be due to chance |
| **N3** | 1,075 | 647 | **39** | Best first-fraud result among setups that can still pass | Smallest margin on rule 2 |
| **L5** (added) | 1,124 | 648 | 20 | Best balance, not beaten | 38 inputs |
| **B4** (added) | **1,128** | 622 | 16 | Best with full labels, only 3 more inputs than A2 | Small late-label gain |

**N1 also qualified,** but only two could be added. L5 and B4 have better late-label results.

| Trade-off | A2 | B4 | L5 | N2 | N3 |
|---|---|---|---|---|---|
| Gain share on raw `card1` | 45% | 44% | 41% | 42% | 0%, but 27% on `card2` |
| Unseen cards found, of 182 | 8 | 11 | 14 | 9 | 17 |
| Inputs to explain and maintain | 16 | 19 | 38 | 39 | 38 |
| Lower end vs A0, full / late | +48 / +21 | +69 / +40 | +67 / +65 | +35 / +91 | +13 / +60 |

**P1 is not on the list, because it fails rules 1 and 2.** It has the best late-label result and merits further study. The recommendation is to add it as a **reference that cannot be promoted**, which requires the project owner's approval.

## 9. Statistical uncertainty

| Pair | Full labels, 95% | Late labels, 95% | Late labels, 7-day blocks |
|---|---|---|---|
| N2 against A2 | −53 to +25 | **+33 to +118** | +39 to +105 |
| L5 against A2 | −40 to +55 | **+6 to +77** | +9 to +56 |
| N3 against A2 | −84 to +9 | −8 to +93 | −9 to +92 |
| B4 against A2 | −14 to +39 | −19 to +51 | −14 to +38 |

- **With full labels, no setup is clearly better than A2.**
- 19 setups were compared on the same 60 days. The results of the best ones are probably optimistic.
- 14-day block intervals are narrow only because so few blocks fit in 20 days.

**Outcome of the five hypotheses.** Two held: families help more with late labels as a group, and time adds little. Three were not supported:

- Velocity was expected to help most. It was not the best family.
- Sharing was expected to help first frauds. Its effect was small.
- Without the card codes, the model was expected to rely on region and email. It moved more to behaviour.

## 10. Resource use

| | Result |
|---|---|
| Training | 87 fits in 28 minutes, one at a time |
| Peak memory | 719 MB |
| Models | With raw `card1`: 3.2 to 6.0 MB each. Without: 2.2 to 2.6 MB. |
| Private files | 393 MB, outside Git |

## 11. Verification

| Check | Result |
|---|---|
| Backend tests, Windows | **344 of 344**, none skipped |
| Database | Temporary PostgreSQL 18, removed afterwards. The project normally uses 17. |
| Linux, website and GitHub CI | Not run |
| Released files | All 14 unchanged |

Training ran from commit `d386db6`.

```powershell
.venv\Scripts\python.exe -m experiments run-m3b2 --name m3b2 --confirm-plan 2efc5969e3c5a75b2042532aee72a5b510ff88997b64c912ff638990176277fb
```

```powershell
.venv\Scripts\python.exe docs/research/m3b2-family-attribution/analyse.py
```

## 12. Recommended next milestone: M3c-1

1. **Freeze the plan first:** setups, seeds, rules and the result table layout.
2. **Setups:** A0, A2, B4, L5, N2 and N3. P1 as a reference only, if approved.
3. **Fits:** five seeds (20261126 to 20261130), 90% row sampling for every setup, full and late labels, three windows. **180 fits, about 1 hour. 210 with P1, about 70 minutes.**
4. **Compare each setup with A0 on the same seed.** Rule 4: more frauds than A0 in all five seeds, with full labels.
5. **Report every seed,** not only the average.
6. **Choose between setups that pass all six rules** by the project owner's priority: the average late-label result. First frauds and unseen cards are reported beside it.
7. **Test one additional question:** does N2 beat L5 and A2 with late labels in at least four of five seeds? If not, its lead was probably due to chance.
8. **Stop and report.** No CatBoost, and no validation.
