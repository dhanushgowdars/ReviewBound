# Phase 2 model and policy selection evidence

> **Research record.** Results are reported as measured at the dates given. Summary: [ML research summary](ML_RESEARCH_SUMMARY.md).

**Status at the time of selection:** P2-T4 retains the frozen 626-iteration LightGBM risk score at the owner-approved 1% daily-share demonstration capacity, with the limitations below. Final-test labels remain unopened.

**Later held-out evaluation.** The held-out evaluation took place after this report. In it, neither evaluated model met both acceptance criteria. See the [ML research summary](ML_RESEARCH_SUMMARY.md).

## Scope and safeguards

This is retrospective development-validation evidence on P-006's 115,790 eligible rows across 39 complete relative days 102–140. It is not independent final-test evidence, a prospective label-delay simulation, or a production guarantee. All model outputs remain uncalibrated **risk scores**.

The analysis reloaded the three frozen logistic models, four frozen shallow trees and P2-T2 LightGBM at 626 iterations. It performed one validation-only scoring pass, verified every queue against its preserved selected-ID hash, and did no fitting, search, early stopping, calibration or final-test access. Transaction SHA-256 was `3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642`; identity SHA-256 was `b63c725d8377be90a995268d97f347c17d456b95db45807adcf9f59cd603c37c`.

The command `.venv\Scripts\python.exe -m pipeline.select_policy` printed its expected workload and ignored output paths before work. It wrote `daily_checkpoint.json`, `analysis.json` and `run_manifest.json` atomically under ignored `artifacts/p2_t4_selection/`. The checkpoint contains only aggregate daily/group totals—no transaction IDs, row scores or raw rows—and is bound to matching source, frozen-artifact and configuration hashes. The run did not resume from a prior checkpoint and completed in `82.093503` seconds.

## Paired day-block procedure

Every capacity and candidate uses the same sampled-day matrix: 2,000 resamples of the 39 complete validation days with replacement, NumPy seed `20261126`, sample-index SHA-256 `77f494b2a146908ec1bf780df53b7574b9003dc4a1b2b763cee403132ee06014`. Each sampled day contributes its already-frozen TP/FP/FN/TN totals. Models are not refit and queues are not reallocated inside bootstrap draws. Intervals are linear percentile 2.5th/97.5th bounds. All reported metrics had 2,000 defined and zero undefined replicates; the implementation and hand-calculated tests preserve `undefined` explicitly when a denominator is zero.

These intervals were calculated after candidate comparison on development validation. They do not provide an independent final-test estimate.

## Absolute metric intervals

Each cell is `point estimate [95% interval]`.

| Capacity | Candidate | Precision | Recall | False positives / 1,000 |
| ---: | --- | --- | --- | --- |
| 0.5% | Logistic C=0.1 | .345196 [.289712, .397138] | .042628 [.036087, .049481] | 3.178167 [2.929939, 3.446538] |
| 0.5% | Logistic C=1 | .339858 [.279355, .399302] | .041969 [.035110, .048543] | 3.204076 [2.916560, 3.491692] |
| 0.5% | Logistic C=10 | .336299 [.282881, .390991] | .041529 [.035135, .048193] | 3.221349 [2.964139, 3.482857] |
| 0.5% | Tree depth 3 / leaf 100 | .323843 [.261099, .389286] | .039991 [.032473, .048507] | 3.281803 [2.975111, 3.580254] |
| 0.5% | Tree depth 3 / leaf 500 | .329181 [.265706, .395399] | .040650 [.032952, .048987] | 3.255894 [2.941467, 3.557818] |
| 0.5% | Tree depth 4 / leaf 100 | .291815 [.239705, .343423] | .036036 [.029405, .042686] | 3.437257 [3.187917, 3.681780] |
| 0.5% | Tree depth 4 / leaf 500 | .309609 [.245143, .368706] | .038233 [.031135, .044946] | 3.350894 [3.063557, 3.667612] |
| 0.5% | LightGBM | .516014 [.455202, .577354] | .063722 [.056043, .071806] | 2.349080 [2.052547, 2.645756] |
| 1% | Logistic C=0.1 | .323710 [.277918, .368818] | .081301 [.070929, .091654] | 6.675879 [6.228788, 7.118958] |
| 1% | Logistic C=1 | .325459 [.279541, .369366] | .081740 [.071017, .092071] | 6.658606 [6.225413, 7.102780] |
| 1% | Logistic C=10 | .314086 [.271684, .356822] | .078884 [.068284, .089666] | 6.770878 [6.351103, 7.186987] |
| 1% | Tree depth 3 / leaf 100 | .333333 [.286098, .385789] | .083718 [.071187, .097289] | 6.580879 [6.060596, 7.053506] |
| 1% | Tree depth 3 / leaf 500 | .335958 [.288861, .388198] | .084377 [.072039, .098022] | 6.554970 [6.037076, 7.019841] |
| 1% | Tree depth 4 / leaf 100 | .325459 [.278597, .374570] | .081740 [.069476, .094796] | 6.658606 [6.172122, 7.123641] |
| 1% | Tree depth 4 / leaf 500 | .281715 [.241525, .318983] | .070754 [.061637, .079660] | 7.090422 [6.721318, 7.490704] |
| 1% | LightGBM | .474191 [.426504, .521704] | .119095 [.106513, .132224] | 5.190431 [4.723290, 5.658220] |
| 2% | Logistic C=0.1 | .307090 [.273571, .340744] | .155131 [.139217, .171891] | 13.757665 [13.090592, 14.425053] |
| 2% | Logistic C=1 | .299261 [.267356, .330147] | .151176 [.135792, .167038] | 13.913119 [13.297692, 14.548516] |
| 2% | Logistic C=10 | .291866 [.261573, .321757] | .147440 [.132253, .163629] | 14.059936 [13.460830, 14.667633] |
| 2% | Tree depth 3 / leaf 100 | .302740 [.260854, .345659] | .152933 [.131940, .173523] | 13.844028 [12.984641, 14.687804] |
| 2% | Tree depth 3 / leaf 500 | .299696 [.256979, .342911] | .151395 [.130796, .172261] | 13.904482 [13.038782, 14.763976] |
| 2% | Tree depth 4 / leaf 100 | .303610 [.263082, .345223] | .153373 [.133142, .174786] | 13.826755 [12.995341, 14.635262] |
| 2% | Tree depth 4 / leaf 500 | .285341 [.248224, .323946] | .144144 [.125925, .162373] | 14.189481 [13.425638, 14.927233] |
| 2% | LightGBM | .377990 [.343021, .413386] | .190947 [.174543, .208901] | 12.349944 [11.643201, 13.042902] |
| 5% | Logistic C=0.1 | .246146 [.218132, .276020] | .312239 [.286134, .338517] | 37.585284 [36.095673, 38.986698] |
| 5% | Logistic C=1 | .249091 [.221276, .278529] | .315975 [.290256, .340497] | 37.438466 [35.985139, 38.820574] |
| 5% | Logistic C=10 | .244760 [.217399, .274301] | .310481 [.285141, .334151] | 37.654374 [36.177121, 39.014989] |
| 5% | Tree depth 3 / leaf 100 | .190715 [.166297, .215590] | .241925 [.216383, .268171] | 40.348908 [39.112772, 41.553627] |
| 5% | Tree depth 3 / leaf 500 | .189156 [.165318, .213820] | .239947 [.214411, .265883] | 40.426634 [39.199891, 41.615317] |
| 5% | Tree depth 4 / leaf 100 | .206478 [.183123, .230595] | .261920 [.236372, .288140] | 39.563002 [38.363681, 40.720895] |
| 5% | Tree depth 4 / leaf 500 | .203534 [.180153, .226702] | .258185 [.232122, .284704] | 39.709820 [38.561172, 40.868751] |
| 5% | LightGBM | .269877 [.245442, .295253] | .342342 [.316306, .370347] | 36.402107 [35.141827, 37.624032] |

## Paired LightGBM-minus-reference intervals

Positive precision and recall differences favour LightGBM, as do negative false-positive differences. Each cell is `point [95% interval]`.

| Capacity | Reference | Precision difference | Recall difference | FP / 1,000 difference |
| ---: | --- | --- | --- | --- |
| 0.5% | Logistic C=0.1 | .170819 [.115594, .225277] | .021094 [.014397, .028210] | -.829087 [-1.091037, -.562358] |
| 0.5% | Logistic C=1 | .176157 [.113812, .237848] | .021753 [.013730, .029827] | -.854996 [-1.151637, -.551964] |
| 0.5% | Logistic C=10 | .179715 [.115180, .241624] | .022193 [.013848, .030439] | -.872269 [-1.173437, -.559209] |
| 0.5% | Tree depth 3 / leaf 100 | .192171 [.117224, .271404] | .023731 [.014478, .033730] | -.932723 [-1.314606, -.568669] |
| 0.5% | Tree depth 3 / leaf 500 | .186833 [.109082, .267720] | .023072 [.013590, .033212] | -.906814 [-1.298213, -.529947] |
| 0.5% | Tree depth 4 / leaf 100 | .224199 [.156895, .298799] | .027686 [.019364, .036968] | -1.088177 [-1.447026, -.762035] |
| 0.5% | Tree depth 4 / leaf 500 | .206406 [.126499, .295297] | .025489 [.015637, .037106] | -1.001814 [-1.433634, -.614773] |
| 1% | Logistic C=0.1 | .150481 [.107080, .193357] | .037794 [.026231, .049845] | -1.485448 [-1.909920, -1.057595] |
| 1% | Logistic C=1 | .148731 [.103662, .192679] | .037354 [.025700, .049276] | -1.468175 [-1.898283, -1.024326] |
| 1% | Logistic C=10 | .160105 [.117376, .204011] | .040211 [.029161, .051955] | -1.580447 [-2.009326, -1.158492] |
| 1% | Tree depth 3 / leaf 100 | .140857 [.093720, .191259] | .035377 [.023071, .048415] | -1.390448 [-1.885143, -.926028] |
| 1% | Tree depth 3 / leaf 500 | .138233 [.091063, .189030] | .034718 [.022424, .047829] | -1.364539 [-1.866085, -.900096] |
| 1% | Tree depth 4 / leaf 100 | .148731 [.097669, .201036] | .037354 [.024458, .051241] | -1.468175 [-1.982429, -.964801] |
| 1% | Tree depth 4 / leaf 500 | .192476 [.148724, .243244] | .048341 [.036435, .062380] | -1.899991 [-2.399545, -1.467875] |
| 2% | Logistic C=0.1 | .070900 [.052720, .090391] | .035816 [.026701, .045609] | -1.407721 [-1.793977, -1.045898] |
| 2% | Logistic C=1 | .078730 [.060463, .097594] | .039771 [.030451, .049627] | -1.563175 [-1.938814, -1.200551] |
| 2% | Logistic C=10 | .086124 [.065667, .106697] | .043507 [.033404, .053923] | -1.709992 [-2.117360, -1.304113] |
| 2% | Tree depth 3 / leaf 100 | .075250 [.050391, .101823] | .038014 [.025308, .051840] | -1.494084 [-2.023141, -1.000108] |
| 2% | Tree depth 3 / leaf 500 | .078295 [.053608, .105044] | .039552 [.026885, .053664] | -1.554538 [-2.088445, -1.063379] |
| 2% | Tree depth 4 / leaf 100 | .074380 [.049996, .100256] | .037574 [.025448, .050593] | -1.476811 [-1.990566, -.992176] |
| 2% | Tree depth 4 / leaf 500 | .092649 [.068628, .119930] | .046803 [.034625, .060973] | -1.839537 [-2.378042, -1.361063] |
| 5% | Logistic C=0.1 | .023731 [.001304, .042685] | .030103 [.001607, .056137] | -1.183176 [-2.128632, -.065044] |
| 5% | Logistic C=1 | .020786 [-.000860, .039645] | .026368 [-.001075, .051097] | -1.036359 [-1.976502, .042875] |
| 5% | Logistic C=10 | .025117 [.004852, .042607] | .031861 [.005996, .055772] | -1.252267 [-2.124339, -.241914] |
| 5% | Tree depth 3 / leaf 100 | .079162 [.064599, .094024] | .100417 [.080760, .121003] | -3.946800 [-4.685108, -3.221444] |
| 5% | Tree depth 3 / leaf 500 | .080721 [.065694, .095800] | .102395 [.082068, .122896] | -4.024527 [-4.775252, -3.276109] |
| 5% | Tree depth 4 / leaf 100 | .063399 [.051411, .075834] | .080422 [.064050, .097780] | -3.160895 [-3.780233, -2.563147] |
| 5% | Tree depth 4 / leaf 500 | .066343 [.052493, .080749] | .084157 [.066140, .101624] | -3.307712 [-4.026856, -2.616958] |

At 0.5%, 1% and 2%, LightGBM's paired recall intervals are above zero against every preserved reference and its paired FP/1,000 intervals are below zero. At 5%, the comparison with logistic C=1 is inconclusive for recall, precision and FP/1,000 because all three intervals cross zero. This unfavourable result rules out a general claim that greater complexity is decisively better at every capacity.

## Daily improvements and deteriorations

Cells show `improved / deteriorated / tied days; total TP difference`. Aggregate gains coexist with days where LightGBM finds fewer labelled cases.

| Capacity | Logistic C=0.1 | Logistic C=1 | Logistic C=10 | Tree 3/100 | Tree 3/500 | Tree 4/100 | Tree 4/500 |
| ---: | --- | --- | --- | --- | --- | --- | --- |
| 0.5% | 32 / 6 / 1; +96 | 31 / 6 / 2; +99 | 32 / 5 / 2; +101 | 31 / 7 / 1; +108 | 30 / 8 / 1; +105 | 32 / 6 / 1; +126 | 28 / 7 / 4; +116 |
| 1% | 33 / 4 / 2; +172 | 31 / 6 / 2; +170 | 31 / 6 / 2; +183 | 29 / 6 / 4; +161 | 29 / 6 / 4; +158 | 30 / 7 / 2; +170 | 35 / 2 / 2; +220 |
| 2% | 31 / 5 / 3; +163 | 33 / 2 / 4; +181 | 35 / 4 / 0; +198 | 29 / 5 / 5; +173 | 30 / 4 / 5; +180 | 30 / 6 / 3; +171 | 35 / 3 / 1; +213 |
| 5% | 31 / 8 / 0; +137 | 29 / 9 / 1; +120 | 32 / 5 / 2; +145 | 36 / 3 / 0; +457 | 36 / 3 / 0; +466 | 37 / 1 / 1; +366 | 34 / 3 / 2; +383 |

The worst single-day LightGBM-minus-logistic TP differences reach `-7` at 1%, `-4` at 2%, and `-31` at 5%. The aggregate improvement therefore does not imply uniform daily dominance.

## Identity-present/missing slices from the parent queues

Identity presence is used only to slice the already-frozen parent queue. It is not a predictor, grouping key or separate allocator input.

| Capacity | Slice | Rows | Positives | Reviewed | TP | FP | FN | Precision | Recall | FP / 1,000 |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0.5% | Missing | 93,046 | 2,035 | 98 | 61 | 37 | 1,974 | .622449 | .029975 | .397653 |
| 0.5% | Present | 22,744 | 2,516 | 464 | 229 | 235 | 2,287 | .493534 | .091017 | 10.332395 |
| 1% | Missing | 93,046 | 2,035 | 214 | 115 | 99 | 1,920 | .537383 | .056511 | 1.063990 |
| 1% | Present | 22,744 | 2,516 | 929 | 427 | 502 | 2,089 | .459634 | .169714 | 22.071755 |
| 2% | Missing | 93,046 | 2,035 | 416 | 163 | 253 | 1,872 | .391827 | .080098 | 2.719085 |
| 2% | Present | 22,744 | 2,516 | 1,883 | 706 | 1,177 | 1,810 | .374934 | .280604 | 51.749912 |
| 5% | Missing | 93,046 | 2,035 | 1,390 | 302 | 1,088 | 1,733 | .217266 | .148403 | 11.693141 |
| 5% | Present | 22,744 | 2,516 | 4,383 | 1,256 | 3,127 | 1,260 | .286562 | .499205 | 137.486810 |

The queue is heavily concentrated in the identity-present slice, which has much higher prevalence. This is a retrospective association and may reflect dataset collection or masked proxy structure; it does not establish identity, cause or production behaviour.

## Error groups at 1% capacity

These privacy-safe summaries use permitted current product, amount and history-availability fields. `Ceiling misses` are the gap between found labels and the group's label-aware maximum under the already-frozen parent day's slot counts. No raw transaction is exported. All displayed denominators are nonzero; undefined metrics would remain explicit rather than becoming zero.

| Dimension | Group | Rows | Positives | Reviewed | TP | FP | FN | Precision | Recall | FP / 1,000 | Ceiling misses |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Product | C | 15,074 | 1,951 | 735 | 301 | 434 | 1,650 | .409524 | .154280 | 28.791296 | 784 |
| Product | H | 3,011 | 239 | 127 | 56 | 71 | 183 | .440945 | .234310 | 23.580206 | 183 |
| Product | R | 3,964 | 259 | 68 | 33 | 35 | 226 | .485294 | .127413 | 8.829465 | 226 |
| Product | S | 1,774 | 123 | 48 | 45 | 3 | 78 | .937500 | .365854 | 1.691094 | 78 |
| Product | W | 91,967 | 1,979 | 165 | 107 | 58 | 1,872 | .648485 | .054068 | .630661 | 1,032 |
| Amount | ≤25 | 9,670 | 627 | 207 | 82 | 125 | 545 | .396135 | .130781 | 12.926577 | 512 |
| Amount | 25–75 | 50,836 | 1,657 | 366 | 151 | 215 | 1,506 | .412568 | .091129 | 4.229286 | 950 |
| Amount | 75–200 | 36,779 | 1,285 | 346 | 166 | 180 | 1,119 | .479769 | .129183 | 4.894097 | 847 |
| Amount | >200 | 18,505 | 982 | 224 | 143 | 81 | 839 | .638393 | .145621 | 4.377195 | 771 |
| History | Card and proxy available | 85,045 | 2,127 | 377 | 193 | 184 | 1,934 | .511936 | .090738 | 2.163560 | 950 |
| History | Card only available | 30,745 | 2,424 | 766 | 349 | 417 | 2,075 | .455614 | .143977 | 13.563181 | 789 |

Product W contains most rows and missed labels but receives only 165 of 1,143 reviews at 1%; product C receives 735 reviews and 434 false positives. Low-amount rows (`≤25`) have the highest FP/1,000 among amount groups. Rows with card history but unavailable proxy history have higher prevalence, receive most reviews and have much higher FP/1,000 than rows with both histories available. These are descriptive associations in masked retrospective data, not causes or verified customer/card identities.

## Masked-card dependence and stability assessment

P2-T3 showed full-feature LightGBM AP ranging from `.191423` to `.353530` across earlier windows. Removing current `card1`–`card6` reduced AP in every cohort by roughly 18%–26%; removing both current cards and derived history reduced it by roughly 30%–52%. Removing history alone had smaller, mixed effects. The current evidence therefore shows material dependence on masked attributes/proxies and temporal variation. It does not prove those attributes represent stable cards or people, or that performance will persist outside this validation period.

For the P2-T4 gate, stability is resolved only in the narrower, written sense required for retrospective selection: full-feature LightGBM had higher AP and 1% recall than every simpler reference in all three rolling windows, so its relative benefit neither disappeared nor reversed. The absolute variation and proxy dependence remain accepted limitations. This does not convert the retrospective windows into historical model-selection simulations or prospective evidence.

## Approved capacity and selection verdict

After inspecting development-validation results, the project owner approved a retrospective demonstration assumption of `floor(0.01 * daily transaction count)`, not a real merchant budget and not a hard 30-review cap. The implied reviews per complete validation day remain:

| Capacity | Minimum | Median | Mean | Maximum | Total |
| ---: | ---: | ---: | ---: | ---: | ---: |
| 0.5% | 10 | 15 | 14.410 | 21 | 562 |
| 1% | 20 | 30 | 29.308 | 42 | 1,143 |
| 2% | 40 | 60 | 58.949 | 84 | 2,299 |
| 5% | 102 | 150 | 148.026 | 210 | 5,773 |

At 1%, the saved LightGBM intervals and conservative gate are:

| Condition | Evidence | Requirement | Result |
| --- | --- | --- | --- |
| Precision | `.474191 [.426504, .521704]` | lower bound `>= .40` | Pass |
| False positives / 1,000 | `5.190431 [4.723290, 5.658220]` | upper bound `<= 6` | Pass |
| Paired recall gain | seven lower bounds from `.022424` to `.036435` | every lower bound `> 0` | Pass |
| Rolling stability | higher AP and 1% recall than every simpler reference in all three windows | no unresolved relative reversal | Pass, with absolute variation retained as a limitation |
| Error reviewability | aggregate product, amount, history and identity-slice summaries above | reviewable without raw rows or identity claims | Pass |

The P2-T4 verdict is therefore **retain the frozen LightGBM candidate for the retrospective demonstration with stated limitations**:

- model: CPU LightGBM `4.6.0`, `gbdt`, binary objective, 31 leaves, depth 8, learning rate `.07`, minimum child samples 100, 626 iterations, seed `20261126`, four threads, no class weights; model SHA-256 `0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234`;
- preprocessing/features: P1-T2 point-in-time permitted schema, 12,967 transformed columns; serialized preprocessor SHA-256 `849525aaf44237bfc9dfb7045d182bb23d41d0540a6692b07cc553c2d3107e52`; `core/features.py` SHA-256 `a0b3f45c0d457dfe0c32ace3e49180e7a885c73f55a7abe81feee733be0b4a08`; frozen feature-contract SHA-256 `d91cee1e80c1a7a091ae5e87b6df3963b6648205300920021fbee22f21c4fbee`;
- policy: `daily-top-share-v1`, 1% daily share after the complete day closes; descending risk score, then ascending `TransactionDT`, then ascending numeric `TransactionID`; and
- output interpretation: uncalibrated risk score, not fraud probability; no financial-savings claim.

The existing complexity rule was not relaxed. Daily deterioration occurs on 2–7 days depending on the 1% reference; the worst LightGBM-minus-logistic day is `-7` TP. Identity-present recall (`.169714`) materially exceeds identity-missing recall (`.056511`). Masked-card ablations and rolling absolute variation remain concrete generalisation risks, while the preserved relative advantage is the evidence for accepting them in this retrospective demonstration. The inconclusive 5% comparison with logistic C=1 remains unfavourable evidence and is not overridden by selecting 1%.

The project owner selected the capacity and thresholds after inspecting development-validation results. Consequently, the eventual final-test report must apply exactly this frozen 1% policy and require precision interval lower bound `>= .40` and false-positives-per-1,000 interval upper bound `<= 6`, publishing pass or failure without threshold changes. The 0.5%, 2% and 5% comparisons remain in the future policy lab. P2-T5 reproducibility verification is next; it does not authorize final-test label access.
