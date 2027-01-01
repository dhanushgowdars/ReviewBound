# M3b report: source of the gain and effect of late labels

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](../../ML_RESEARCH_SUMMARY.md).

**Date:** 23 December 2026. **Branch:** `v1/m3b-diagnostics-and-behaviour`.

**Objective.** Explain A2's gain over A0 before any promotion, and test whether it survives when recent fraud labels are missing.

**Method.** Diagnostics on saved scores, without training, followed by a fixed list of training runs. The protocol for each part was committed before that part ran.

| Topic | Finding |
|---|---|
| Stability of A2's +113 | It holds on these days, and with fraud labels 28 days late (+71). |
| Source of the gain | **Cards that already had a known fraud.** A2 is worse than A0 at finding a card's first fraud: 12 against 31. |
| Principal risk | **Late labels, for every model.** Without the last 28 fitting days, A0 falls from 1,002 to 535 and A2 from 1,115 to 606. |
| Effect of behaviour inputs | No gain with full labels (−15 against A2). **A gain with late labels: +75.** |
| Decision | **No model is promoted.** These days were already used in Phase 2 and M3a, so all of this is development evidence. |

**Follow-up:** [M3b-2](../m3b2-family-attribution/M3B2_REPORT.md) tests each behaviour family and clarifies Rule R, first fraud and the promotion rules. N3 also meets five of the six rules.

| Document | Content |
|---|---|
| [PROTOCOL.md](PROTOCOL.md) | What was fixed before each part, and what was added later |
| [diagnostics.md](diagnostics.md) | Part 1 tables: no training |
| [results.md](results.md) | Part 2 tables: 51 fits |
| [REVIEWER_ADVICE.md](REVIEWER_ADVICE.md) | Review points of unrecorded origin, each with its check and conclusion |

## 1. Scope

This was the first M3b work. An earlier outline of M3b-1 and M3b-2 was not in the project records, so only the work defined in the protocol was run.

**Outside the scope for that reason:** the four behaviour families one at a time. All 23 behaviour inputs were tested together.

## 2. Concentration on recently defrauded cards: the 94% figure

**The figure is confirmed:** 1,738 of A2's 1,848 reviews went to a `card1` with a fraud 1 to 28 days before, inside the fitting days. **The base rates give it context:**

| Group | Share on such cards |
|---|---:|
| All scored payments | 54% |
| All frauds | 75% |
| A0's reviews | 91% |
| A2's reviews | 94% |

**The model was trained on those labels.** They come from the fitting rows, so A2 learned from them. The 1-to-28-day grouping was added only afterwards, to describe the result. No input column contains a label.

## 3. Source of the +113 gain

"Known fraud" means an earlier fraud on the same `card1` whose label is assumed to have arrived. The dataset has no real report dates.

| Assumed delay | First payment on the card (U) | Earlier payments, no known fraud (S0) | Known fraud (S1) | Total |
|---|---:|---:|---:|---:|
| 0 days | −4 | −15 | **+132** | +113 |
| 7 days | −4 | −23 | **+140** | +113 |
| 14 days | −4 | −14 | **+131** | +113 |
| 28 days | −4 | +11 | **+106** | +113 |

`card1` is never missing on these days.

**Frauds found / reviews, 0-day delay**

| Group | Payments | Frauds | A0 | A2 |
|---|---:|---:|---:|---:|
| U | 2,470 | 111 | 12 / 15 | 8 / 11 |
| S0 | 58,310 | 477 | 19 / 45 | 4 / 7 |
| S1 | 126,655 | 6,783 | 971 / 1,788 | 1,103 / 1,830 |

## 4. First discoveries and repeat detections

| Count | All frauds | A0 | A2 |
|---|---:|---:|---:|
| First observed fraud on a card proxy | 588 | **31** | 12 |
| No label available, 7-day delay | 1,188 | 49 | 22 |
| No label available, 28-day delay | 1,568 | 65 | 72 |
| Different proxies among frauds found | 982 | 153 | **173** |
| Later finds on those proxies | 6,389 | 849 | 942 |
| Share from the top 10 proxies | 19% | 50% | 41% |

**A2 covers more cards and is less concentrated than A0,** but it finds fewer first frauds. Both setups mainly detect repeat fraud on card proxies that already had one. `card1` is a masked proxy, not a verified card or person.

## 5. Comparison with simple known-risk rules

Rule R puts cards with a known fraud first, most recent first, then uses A0. R2 was added for this study: the same cards first, but in A0's order.

| Assumed delay | R found | R2 found | A2 | A2 minus R (95%) | A2 minus R2 (95%) |
|---|---:|---:|---:|---|---|
| 0 days | **1,276** | 993 | 1,115 | −161 (−258 to −57) | +122 (+58 to +185) |
| 7 days | 171 | 980 | 1,115 | +944 (+841 to +1,047) | +135 (+72 to +199) |
| 14 days | 138 | 979 | 1,115 | +977 (+888 to +1,066) | +136 (+73 to +199) |
| 28 days | 142 | 971 | 1,115 | +973 (+869 to +1,080) | +144 (+79 to +207) |

- **R beats A2 only if labels arrive instantly.** With no delay, half of its picks came within about 2 minutes of the last fraud. With a 1-hour delay it finds 270.
- **At 7 days or more, R is a weak comparator,** so beating it is little evidence. R2 is the fairer test.
- **A2 beats R2 at every delay.** So A2 does more than identify known cards: it also ranks the payments on them better.
- The table keeps A2's normal training while only the rules get delayed labels. Section 7 delays the models too.

**With known-risk payments removed and the rest ranked again, A2 has no clear advantage:**

| Assumed delay | A0 found | A2 found | Difference (95%) |
|---|---:|---:|---|
| 0 days | 208 | 221 | +13 (−7 to +35) |
| 7 days | 315 | 312 | −3 (−37 to +31) |
| 14 days | 351 | 320 | −31 (−70 to +7) |
| 28 days | 392 | 373 | −19 (−63 to +29) |

Each day kept its full slot count. No day was underfilled.

## 6. Cards never seen while fitting

**Handling of unseen values, tested on LightGBM 4.6.0 and the saved models:**

| Case | What happens |
|---|---|
| Input format | Numbers in a float32 array. Not pandas categories. |
| Unseen card | Gets its own reserved code, which no fitting row has |
| Missing card | Gets code 0, a separate code. LightGBM can learn from it if it occurs. |
| Unseen, very rare, or empty (NaN) | **All score the same.** LightGBM drops about half the `card1` codes, and treats unseen ones like those. |

The dropped codes had 1.6% to 2.6% fraud in the fitting rows. Unseen cards later had 4.5% to 5.6%. **A2 therefore treats new cards as safer than they are.**

**Possible causes of the fall from 19 to 8:**

| Possible cause | Evidence |
|---|---|
| Fewer reviews | **Main cause.** 26 reviews became 11. With A0's slots, A2 would find 20. |
| Worse ranking inside the group | Small. Average precision .323 became .246, on few cases. |
| Unknown-code handling | Likely part of it. Without raw `card1`, the count is 14. |
| Seen cards scoring higher | Consistent. The typical unseen fraud fell from the top 20% of its day to the top 29%. Frauds on seen cards did not move. |

With only 19 and 8 cases, this explanation is likely but not proven.

## 7. Late labels

**Rule 5 passes: A2 finds 606 against 535, +71 (+21 to +123).** It gains in all three windows.

| Fitting rows | A0 | A2 | A2 minus A0 (95%) | By window |
|---|---:|---:|---|---|
| All days | 1,002 | 1,115 | +113 (+48 to +174) | +16 / +41 / +56 |
| Last 7 days removed | 800 | 844 | +44 (−11 to +98) | −3 / +5 / +42 |
| Last 14 removed | 689 | 800 | +111 (+62 to +162) | +13 / +29 / +69 |
| **Last 28 removed** | **535** | **606** | **+71 (+21 to +123)** | +5 / +53 / +13 |
| Same row count as gap 28, random days | 874 | 1,028 | +154 (+106 to +201) | +61 / +42 / +51 |
| **First** 28 days removed | 985 | 1,102 | +117 (+65 to +174) | +26 / +29 / +62 |

- **Recent data matters far more than the amount of data.** Losing the oldest 28 days costs A2 13 frauds. Losing the newest 28 costs 509.
- **The published numbers assume labels arrive at once.** That applies to the released model too.
- **Fitting rows at gap 28:** 47,430, 139,708 and 201,183, with 1,313, 3,601 and 6,066 frauds. W1 keeps only 12 days.
- Removed rows were never treated as non-fraud.
- **The test is stricter than real operation in one respect:** some recent frauds would already be known.

## 8. Raw card1 and behaviour inputs

| Setup | Found | vs A2 (95%) | By window vs A2 | First frauds found | Found, gap 28 | vs A2, gap 28 (95%) |
|---|---:|---|---|---:|---:|---|
| A0 | 1,002 | −113 | −16 / −41 / −56 | 31 | 535 | −71 |
| **A2** | **1,115** | | | 12 | 606 | |
| **N1:** no raw `card1` | 1,078 | −37 (−80 to +5) | +4 / −27 / −14 | 23 | 600 | −6 (−50 to +36) |
| **N2:** A2 + behaviour | 1,100 | −15 (−53 to +25) | −21 / −6 / +12 | 15 | **681** | **+75 (+33 to +118)** |
| **N3:** behaviour, no raw `card1` | 1,075 | −40 (−84 to +9) | −10 / −23 / −7 | **39** | 647 | +41 (−8 to +93) |
| **N4:** no `card1` and no card history | 1,043 | −72 (−128 to −18) | −8 / −13 / −51 | 31 | Not run | |

**Against the rules fixed before training:**

| Question | N1 | N2 | N3 |
|---|---|---|---|
| Beats A2 with full labels? | No | No | No |
| Keeps A2's detection, no window over 2 points worse? | No, W2 and W3 | No, W1 | No, W2 |
| Beats A2 at gap 28? | No | **Yes** | **Yes**, but the interval includes zero |
| Finds more first frauds than A2? | Yes | Yes, by 3 | **Yes** |

- **Removing raw `card1` costs little,** because `card2` takes over: it goes from 5% to 30% of the model's gain. N3 therefore still depends on card codes.
- **Removing the card value and removing card history are different.** N1 finds 1,078 and N4 finds 1,043.
- **N3 finds the most first frauds, 39.** It spent 103 reviews on them, against A0's 60 for 31.
- **At a 5% budget, N2 and N3 lead:** 2,925 and 2,927, against 2,815 for A2.

## 9. Robustness of the result

**Block bootstrap, A2 minus A0**

| Method | 95% | Resamples at or below zero |
|---|---|---:|
| Whole days (M3a) | +48 to +174 | 0.00% |
| 3-day blocks | +47 to +177 | 0.05% |
| 7-day blocks | +65 to +161 | 0.00% |
| 14-day blocks | +86 to +138 | 0.00% |

**The narrower 14-day result is not stronger evidence.** Each 20-day window has only 7 possible 14-day blocks, so the resamples are nearly the same.

**Dependence on a few card proxies**

| Top proxies by net gain | Their part | Gain left after subtracting | Removed and ranked again (95%) |
|---:|---:|---:|---|
| 1 | +20 | +93 | +99 (+39 to +158) |
| 5 | +83 | +30 | +60 (+4 to +116) |
| 10 | +131 | −18 | +38 (−16 to +92) |
| 50 | +275 | −162 | −34 (−81 to +14) |

These proxies were picked **because** they helped A2, so the gain must shrink. A2 gained on 104 proxies (+339) and lost on 82 (−226). Reviews stayed at 1,848 each time.

## 10. Promotion rules

All against A0, treated the same way.

| Rule | A2 | N2 |
|---|---|---|
| 1. At least 56 more | +113 | +98 |
| 2. Interval above zero | From +48 | From +35 |
| 3. No window loses over 2 points | Every window gains | Worst window −5 frauds, −0.9 points |
| 4. Five sampled seeds | **Not run** | **Not run** |
| 5. Gain with late labels | +71 | +146 |
| 6. Average precision holds | +.028 | +.040 |

**Neither is promoted.** Rule 4 and M4 remain. N2 was one of several setups compared on the same days.

## 11. Observed limitations

- First frauds: the best setup finds 39 of 588 at this budget.
- Late labels remove 38% (N2) to 47% (A0) of each model's results.
- One seed, and three windows that have now been used many times.
- Product C: A2 finds 455 frauds against A0's 559, with 299 fewer reviews.
- The contribution of each behaviour family is unknown, because they were tested together.
- Any new model needs new reason codes and replay work (B1).

## 12. Verification and reproducibility

| Check | Result |
|---|---|
| Backend tests, Windows | **337 of 337**, none skipped |
| Linux container | **Not run.** Docker Desktop did not start. |
| Website tests and GitHub CI | Not run. The website was unchanged, and the branch had not been pushed. |
| Training | 51 of 51 fits, 13.9 minutes, highest memory 832 MB. Code commit `e926e4a`. |
| Released files | All 14 unchanged |
| Rule R at 7 days | Counted twice with separate code: 171 both times |

The database tests normally use PostgreSQL 17 in Docker. For this run they used a temporary PostgreSQL 18 server, which was removed afterwards.

```powershell
.venv\Scripts\python.exe docs/research/m3b-diagnostics-and-behaviour/diagnose.py
```

```powershell
.venv\Scripts\python.exe -m experiments run-m3b --name m3b --confirm-plan 1635a9e6785d1e1bf930e29f511897ad93e97501f513eb12717fc3e4dc57fa58
```

```powershell
.venv\Scripts\python.exe docs/research/m3b-diagnostics-and-behaviour/analyse.py
```

## 13. Recommended next milestone

**Carry two candidates forward: A2 and N2.** A2 is best if labels are quick. N2 is best if they are late.

| Order | Work | Fits |
|---:|---|---:|
| 1 | Five sampled seeds for A0, A2 and N2, with full labels and at gap 28 | 90, about 25 minutes |
| 2 | Remove one behaviour family at a time from N2, at gap 28 | 15, about 5 minutes |
| 3 | CatBoost, only if one candidate survives | Later |

**The project owner should first choose which case decides:** labels at once, or 28 days late. The recommendation is that **late labels decide, and full labels must not get worse than A0.** Fixing this before the seed runs keeps the comparison fair.
