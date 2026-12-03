# Owner decisions

Only the project owner accepts a blueprint or scope change here. An agent may propose changes in `PROPOSALS.md` but must not edit this file after initial setup.

| ID | Decision | Basis |
| --- | --- | --- |
| D-001 | Use the uploaded **ChargeShield Final Blueprint (Track 02, AI Risk Manager)** as the frozen specification. The public name is still a working name. | Owner explicitly locked the final blueprint. |
| D-002 | Rank a day's transactions after that day's batch closes; do not use transactions from later in the day to explain an earlier decision. | Clarification accepted in the lock discussion. |
| D-003 | Replay, case detail, human decision, audit log, and policy lab are required product work, even if the blueprint calls some of them “should have.” | Clarification accepted in the lock discussion. |
| D-004 | Razorpay Test Mode is a separate integration proof and is never used as a source of fraud-detection accuracy. | Clarification accepted in the lock discussion. |
| D-005 | Use **ReviewBound** as the public product and repository name. Preserve the original blueprint text and checksum as historical source; use this decision and `docs/ROADMAP.md` for the approved name. | Owner accepted the ReviewBound roadmap and authorized the project start. |
| D-006 | Target F1–F11 as the complete product. F12–F14 remain optional after the core and integration gates. Disclose a genuine F11 feasibility blocker rather than inventing integration proof. | Owner emphasized a complete reviewer product and Razorpay Test Mode proof; captured in the accepted roadmap. |
| D-007 | Preserve the frozen 60/20/20 split and evaluate daily-capacity policies only on complete relative days within each evaluation period: validation days 102–140 (115,790 eligible; 2,318 excluded) and final-test days 142–181 (112,780 eligible; 5,328 excluded). Filter eligible IDs before label access. Excluded rows may supply earlier unlabeled history only and cannot enter selection, calibration, model selection, metrics or bootstrap blocks. | Owner explicitly approved P-006 before P1-T5 after review of the aggregate boundary-day evidence. |
| D-008 | For the retrospective demonstration, use `floor(0.01 * daily transaction count)` as the default review capacity, with no hard daily review cap. Require the development-validation precision interval lower bound to be at least 40% and the false-positives-per-1,000 interval upper bound to be at most 6. Retain 0.5%, 2% and 5% in the policy lab. Freeze these criteria for the eventual final-test report, which must publish pass or failure without changing the thresholds after label access. | Owner explicitly approved these scenario assumptions after inspecting development-validation results. They are not evidence of a real merchant analyst budget. Under the existing P2-T4 complexity gate, the saved evidence retains the frozen 626-iteration LightGBM risk score at 1% with stated limitations. |
| D-009 | Authorize one fixed, immutable development-validation analysis publication under the complete contract below. | Owner explicitly accepted P4-T5 Choice A and the complete candidate decision text on 2 December 2026. |

**Decision boundary:** D-002 concerns daily *queue selection*. Transaction features must still be point-in-time. Within a closed batch, the ranking may use each transaction's frozen score, but scoring must not use future transactions or labels.

## D-009 — fixed development-validation analysis publication

The owner accepts P4-T5 Choice A.

ReviewBound may prepare one immutable **development-validation analysis** release using only the frozen validation cohort of relative days 102 through 140 inclusive: 39 complete days, 115,790 eligible rows, 4,551 positives, and 111,239 negatives. It is never final performance.

The release shall compare exactly:

1. `historical_amount_rule`, implemented by `core.rules.rank_rule`, version `amount-relative-v1`, with daily allocation by `core.review_policy.allocate_daily`; and
2. `lightgbm_selected_626`, using the frozen LightGBM 4.6.0 model at exactly 626 iterations and the frozen preprocessor.

The permitted capacities are exactly `0.005`, `0.01`, `0.02`, and `0.05` (0.5%, 1%, 2%, and 5%). This analysis does not alter the active `daily-top-share-v1` production/replay policy, which remains fixed at 1%.

The public release may contain release identity, fixed cohort metadata, fixed ranker identities, capacities, provenance, confusion-matrix counts, precision, recall, false positives per 1,000, fixed uncertainty intervals, capacity ceilings, known/missing amount coverage, adjacent-capacity marginal aggregates, fixed cross-ranker metric differences, assumptions, limitations, and a canonical artifact digest.

Amounts are historical dataset USD values only. They are not verified loss, prevented loss, savings, provider transaction amounts, or production benefit. Every amount aggregate shall report known and missing counts; missing values shall never be represented as zero. Known found-positive and missed-positive amounts and their missing counts must reconcile exactly to the cohort-positive totals.

LightGBM absolute intervals shall reuse the frozen P2-T4 outputs. Any required rule or rules-versus-LightGBM aggregate intervals shall use the frozen 39-day paired block-bootstrap design with 2,000 draws, seed `20261126`, and the preserved sampled-day matrix. The process shall not refit a model or reallocate a queue.

The release shall include and validate the following frozen provenance:

- P1 rules report SHA-256: `12ea50e603a121c30a5b96ffc006c798db5decf68d4970881ca718905c5d8a65`
- P2 LightGBM report SHA-256: `7f1eea1119b1221835cf6201cd0de28e5b2784ed6dbd775386f27a96c798ae71`
- P2 analysis SHA-256: `e9a7cf5e3a28a0abf62c4a5d83b8c5fa7c0219af0a6e991c357b6811d2acc810`
- P2 checkpoint SHA-256: `20d11d49b176448290fd4832ef030307883062af9841cf527332fa1bdb9c7d77`
- P2 manifest SHA-256: `d0fef32def26acbcd69c252b185f3190174183deffcb68803859d2e2a32e72de`
- P2 configuration SHA-256: `b6413462da8f933ef45c9f46e772be68de7cb15bc12eb29be5fa3486bbe1609f`
- Transaction source SHA-256: `3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642`
- Identity source SHA-256: `b63c725d8377be90a995268d97f347c17d456b95db45807adcf9f59cd603c37c`
- Model SHA-256: `0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234`
- Preprocessor SHA-256: `849525aaf44237bfc9dfb7045d182bb23d41d0540a6692b07cc553c2d3107e52`
- Stability report SHA-256: `09301f7d95e0fe5aac950a904ec26c74ab2c8b09b0846b6dfe2af27dcd92f671`
- Bootstrap sample identity SHA-256: `77f494b2a146908ec1bf780df53b7574b9003dc4a1b2b763cee403132ee06014`

Every recorded manifest hash must match before release. Queue and selected-ID digests may be used internally for verification but shall not be published.

Publication is permitted only after reviewed counts, confusion matrices, amount coverage, queue digests, bootstrap identity, and provenance hashes reconcile; a strict schema allowlist excludes prohibited fields; and the release is emitted atomically with a digest over its canonical representation.

The release shall not expose row or recommendation identifiers, selected membership, scores, thresholds, raw rows, raw bootstrap draws, public selected-ID digests, daily selected-positive cells, arbitrary dates, arbitrary capacities, subgroups, caller-selected filters, final-test results, or Test Mode/provider evidence.

The owner acknowledges that all-but-one inference, exact aggregate amounts, adjacent-capacity differencing, and cross-ranker differencing may reveal additional information when combined with external knowledge. Removing identifiers, separating APIs or UI surfaces, and prohibiting joins do not guarantee non-inference. Decision-before-reveal continues to govern operational replay, but it does not erase the independent inference risk of this separately published analysis.

The frozen model, frozen preprocessor, final-test closure, 1% production policy, ordinary outcome-free replay API, account/source isolation, Test Mode separation, and ReclaimRail isolation remain unchanged.

Acceptance of this decision establishes the P4-T5 boundary only. P4-T6, P4-T7, P4-T8, and P4-T9 remain separate sequential tasks requiring their own authorization. No implementation, benchmark execution, label or dataset access, artifact generation, application or database change, or provider operation is authorized by this decision text alone.
