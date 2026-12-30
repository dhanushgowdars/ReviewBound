# The outside review, point by point

The reviewer did not see the repository, data or code. Each point was treated as something to test.

| Advice | Our check | Verdict |
|---|---|---|
| Explain the +113 before promoting | Exact split by group and delay | **Right.** All of the gain is on cards with known fraud. |
| The 94% may mean memorising | Compared with all payments, all frauds and A0 | **Partly right.** A0 is at 91%, and 75% of all frauds are there. |
| A simple known-risk rule may match A2 | R and R2 at four delays | **Only with instant labels.** From 7 days on, no. |
| Unseen cards may be mishandled | Tests and saved models | **Right.** They score like rare cards, which looked safer. |
| Whole-day resampling may be too confident | 3, 7 and 14-day blocks | **Not here.** The result does not change. 14-day blocks are too few to trust. |
| A few cards may carry the gain | Top 1, 5, 10 and 50 removed | **Partly right.** Without the top 10, the gain is unclear. |
| Delayed labels need size and recency controls | Both controls run | **Right, and important.** Recency matters, not row count. |
| Test without raw `card1`, separately from its history | N1, N3 and N4 | **Right.** The two answers differ. |
| Concentration limits such as 70% prove memorising | Not used | **Agreed with the owner:** no such limit was adopted. |

## Ideas for the product, for later review

Not built. Listed as P-015 to P-018 in [PROPOSALS.md](../../PROPOSALS.md).
