# M3b-2 protocol

**Committed before any M3b-2 training.** The M3a and M3b results were already known, so everything here is exploratory. [clarifications.md](clarifications.md) was computed first, from saved scores, without training.

**List hash:** `2efc5969e3c5a75b2042532aee72a5b510ff88997b64c912ff638990176277fb`. Code: [`experiments/m3b2.py`](../../../experiments/m3b2.py).

## What stays the same in every fit

- **Data:** the training-only file: 354,324 payments, 11,988 frauds
- **Windows:** fit on days 1–40, 1–60 and 1–80. Score days 41–60, 61–80 and 81–100
- **Reviews:** `floor(1%)` of each day's payments, 1,848 in total. Ties: earlier time, then smaller ID
- **Model:** LightGBM 4.6.0, native categories, 626 trees, seed 20261126. No tuning
- **Two conditions:** all fitting days, and **gap 28**, which removes the last 28 fitting days. Removed rows are dropped, never turned into negatives. This does not fully copy real reporting delays

## Fixed list: 25 setups, 75 fits

| Setup | Inputs | All days | Gap 28 |
|---|---|---|---|
| **B0** = A2 | The 16 original inputs | Reused from M3a | Reused from M3b |
| **B1 to B5** | A2 plus one family: velocity (10 inputs), amount (5), change (4), sharing (3), time (1) | Train | Train |
| **B6** = N2 | A2 plus all 23 | Reused from M3b | Reused from M3b |
| **L1 to L5** | N2 without one family, same order | Train | Train |
| **N4** | A2 without raw `card1` and the four history inputs | Reused | Train |
| **P1** | N2 without raw `card1` and `card2` | Train | Train |
| **P2** | N2 without raw `card1`, `card2`, `card3` and `card5` | Train | Train |

**Why these card fields.** The input contract has `card1` to `card6`. In the training file they hold 11,735, 499, 102, 4, 108 and 4 different values. `card4` and `card6` are words for brand and type, so they stay. The other four are numbered codes, and M2 already uses them together as its card key. That they identify a card is an assumption. P1 and P2 keep every history and behaviour input built from those fields.

## Hypotheses

1. Velocity helps most, because 73% of payments within 6 minutes of a card's last fraud are fraud too.
2. Sharing helps first frauds, because it looks across cards.
3. Families help more at gap 28, as N2 did.
4. Time adds little.
5. Without the card codes, the model leans on `addr1` and email.

## Combinations: at most 3 setups, 18 fits

**The runner picks them. Nobody chooses after seeing numbers.**

For each family, add two numbers: frauds gained by adding it to A2, and frauds lost by removing it from N2. Do this in both conditions.

| Setup | Rule |
|---|---|
| **C1, compact** | A2 plus the two families with the largest total over both conditions, if above zero |
| **C2, late labels** | A2 plus every family whose gap-28 total is above zero |
| **C3, first frauds** | A2 without raw `card1`, plus every family with a first-fraud total above zero and an overall total above zero |

If no family qualifies, the setup is skipped. If it equals an existing setup, that result is reused.

## How families are labelled

"Better" is the existing family rule: more frauds in total, and not worse in at least 2 of 3 windows.

| Label | Adding it to A2 | Removing it from N2 |
|---|---|---|
| **Helps on its own and in the mix** | Better | N2 is better with it |
| **Only helps in the mix** | Not better | N2 is better with it |
| **Overlaps with other families** | Better | N2 is not better with it |
| **No help shown** | Not better | N2 is not better with it |

## Shortlist for the five-seed check

A0, A2, N2 and N3 stay. **Up to two more** may join. Each must:

1. Pass promotion rules 1, 2, 3, 5 and 6 against A0.
2. Not be beaten or matched by another setup on all three of: frauds with all days, frauds at gap 28, and first frauds with all days.

If more than two qualify, the most frauds at gap 28 wins, then the most first frauds. There is no combined score, and **nothing is promoted**.

## When to stop

- A saved result fails its hash check or used different data.
- Any fit fails, or 4 hours pass.
- After the combinations. No further setup is added.

## Planned extra tables

Slices for product C, product W, missing region, unseen cards and known-risk cards. Block bootstrap of 3, 7 and 14 days for shortlisted setups only. Gain share per input.

## Changes after training started

None.
