# M3b review points: checks and conclusions

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](../../ML_RESEARCH_SUMMARY.md).

**Source of the review.** The project records do not establish who wrote these points, or whether a person or an AI system did. They are not evidence of independent human peer review.

The points concern the M3a result. They were written without access to the repository, data or code, so each was treated as a hypothesis to test. The evidence is in the [M3b report](M3B_REPORT.md).

| Review point | Check performed | Conclusion |
|---|---|---|
| Explain the +113 before promoting | Exact split by group and delay | **Confirmed.** All of the gain is on cards with known fraud. |
| The 94% may mean memorising | Compared with all payments, all frauds and A0 | **Partly confirmed.** A0 is at 91%, and 75% of all frauds are there. |
| A simple known-risk rule may match A2 | R and R2 at four delays | **Confirmed only with instant labels.** With a delay of 7 days or more, it does not. |
| Unseen cards may be mishandled | Tests and saved models | **Confirmed.** They score like rare cards, which looked safer. |
| Whole-day resampling may be too confident | 3, 7 and 14-day blocks | **Not confirmed here.** The result does not change. There are too few 14-day blocks for a reliable interval. |
| A few cards may carry the gain | Top 1, 5, 10 and 50 removed | **Partly confirmed.** Without the top 10, the gain is unclear. |
| Delayed labels need size and recency controls | Both controls run | **Confirmed, with a large effect.** Recency matters, not row count. |
| Test without raw `card1`, separately from its history | N1, N3 and N4 | **Confirmed.** The two answers differ. |
| Concentration limits such as 70% prove memorising | Not used | **Not adopted,** as agreed with the project owner. |

## Related product proposals

Product ideas for later consideration are listed as P-015 to P-018 in [PROPOSALS.md](../../PROPOSALS.md). They were not built.
