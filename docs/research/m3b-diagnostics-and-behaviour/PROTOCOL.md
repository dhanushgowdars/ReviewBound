# M3b protocol

**Part 1 was committed before any M3b result existed.** Part 2 was committed after part 1's results and before any M3b training. M3a's results were already known, so nothing here is independent confirmation.

**No M3b work had started before this.** The owner's message refers to an earlier M3b-1 and M3b-2 brief. That brief never reached this project's records or this session. M3b therefore runs only what the owner's message itself defines.

## Part 1: explain the +113 without training

**Data:** the training-only file, and the saved M3a scores of A0 and A2. The three M3a windows, 60 days and 1,848 reviews.

### Label delays are assumptions

The dataset does not say when a fraud was reported. "Delay d" pretends every fraud became known exactly d days after the payment. A label from time s is available at time t only if **s + d < t**. Payments in the same second never inform each other. Delays: 0, 7, 14 and 28 days.

### Groups by `card1` history

| Group | Meaning just before the payment |
|---|---|
| **U** | Usable `card1`, no strictly earlier payment |
| **S0** | Earlier payments, but no available fraud label |
| **S1** | At least one available fraud label |
| **Missing** | No usable `card1` |

History covers every earlier training-period payment, including earlier scoring days. **"Seen while fitting" is a separate question** and is reported separately. `card1` is a masked proxy, not a verified customer or card.

### First discovery: three different counts

1. The first observed fraud on a proxy: no strictly earlier fraud, whatever the delay.
2. A fraud with no available label when scored: this depends on the delay.
3. The first fraud on a proxy that a setup selected in the 60 days.

### Queues compared

All use the same payments and the same slots each day.

| Name | Order |
|---|---|
| **A0, A2** | Saved scores |
| **R** | Payments in S1 first, the most recent available fraud first. Then A0's order. Ties: earlier time, then smaller ID. |
| **R2** (our addition) | Payments in S1 first, ordered by A0's score. Then A0's order. |
| **Known risk excluded** | S1 payments removed, the rest ranked again, the same daily slots. Unfilled slots are reported. |

R is a rule added to a model for diagnosis. It is not a block list, and blocks nothing. R at 0, 7, 14 and 28 days sees labels from scoring days once their delay has passed. A2 never does. **That favours R.**

### Uncertainty

- The M3a whole-day intervals stay as they are.
- Added: a moving-block bootstrap with 3, 7 and 14-day blocks, 2,000 draws, seed 20261126. Blocks stay inside one window. Both setups get the same days.
- Each window has only 20 days. A 14-day block has 7 possible starts, so its interval is weak evidence.
- Overlapping intervals are not proof that two setups are equal.

### Concentration

Rank proxies by (A2 frauds selected − A0 frauds selected). For the top 1, 5, 10 and 50, report the gain left after (a) subtracting their contribution and (b) removing all their payments and ranking again with the same daily slots. The proxies are picked after seeing the results, so this can only make A2 look worse.

### What would change our mind about A2

No percentage is treated as proof of memorising. We report, for the owner to weigh:

- whether A2 beats R at 28 days
- whether A2 beats A0 with known risk excluded
- whether A2 beats A0 on groups U and S0

### Changes to part 1 after its results

Nothing planned was changed. Two checks were added, sections 9 and 10 of [diagnostics.md](diagnostics.md): how fast rule R fades between 0 and 7 days, with a second count, and how the saved models score unseen codes.

## Part 2: training

**Written after part 1's results, before any M3b training.** Part 1 showed that A2's gain comes from cards with earlier known fraud, so these runs test that dependence.

**List hash:** `1635a9e6785d1e1bf930e29f511897ad93e97501f513eb12717fc3e4dc57fa58`. 17 setups, three windows, **51 fits**. No run depends on another's result. The list is [`experiments/m3b.py`](../../../experiments/m3b.py).

**Same for every fit:** LightGBM 4.6.0, 626 trees, the released settings, seed 20261126, the M3a windows, days and daily slots. A0 and A2 on all fitting days are read from M3a, not trained again.

### Late labels: A0 and A2

| Setup | Fitting rows | Question |
|---|---|---|
| **Gap 28** (decides rule 5) | Last 28 fitting days removed | Does the gain survive without recent labels? |
| Gap 14, gap 7 | Last 14 or 7 removed | How fast does it fade? |
| Random rows 28 | As many rows as gap 28, drawn at random from all fitting days | Is a loss only due to fewer rows? |
| Recent days 28 | **First** 28 days removed, so the same number of days as gap 28 | Is a loss due to old data, not less data? |

- Removed rows are dropped. **They are never turned into negatives.**
- History inputs still count every earlier payment, because they use no label.
- **W1 keeps only days 1 to 12** at gap 28, so its result is noisy.
- Equal days do not mean equal payments. Row and fraud counts are reported.
- Removing whole days does not copy real reporting delays. In real life some recent frauds are already known.

### Raw card1 and behaviour

"Behaviour" means all 23 M2 inputs. None uses a label.

| Setup | Inputs | Question |
|---|---|---|
| **N1** | A2 without raw `card1` | What does the card value itself add? |
| **N2** | A2 with behaviour | Does behaviour add to A2? |
| **N3** | A2 with behaviour, without raw `card1`. Its history counts stay. | Can visible behaviour replace the card value? |
| **N4** | N1 without the four released history inputs too | How is that different from removing all card history? |

N1, N2 and N3 also run at gap 28.

### Rules, fixed now

| Question | Rule |
|---|---|
| Rule 5 for A2 | A2 finds more than A0 in total, both at gap 28 |
| N2 or N3 beats A2 | More in total, and not worse in at least 2 of 3 windows |
| N1 or N3 keeps A2's detection | No window loses more than 2 points against A2 |
| N1, N2 or N3 handles late labels better | The same "beats" rule against A2, both at gap 28 |
| N1, N2 or N3 discovers more | More frauds in groups U and S0 at delay 0 than A2's 12 |

**Several setups are compared on the same days, so one narrow win may be luck. Nothing is promoted in M3b.**

### Not run, and why

- **The four families one at a time (stages D to G).** The message continues an M3b-2 plan "under its existing progression conditions". Those conditions are not in our records, so they were not guessed.
- Target-based history, delayed-feedback simulation, CatBoost, masked C/D columns, neural networks and ensembles: excluded by the owner.
