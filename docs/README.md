# Documentation index

The documents are grouped by purpose. Readers new to the project can start with the [project overview](../README.md), then the [research summary](ML_RESEARCH_SUMMARY.md) or the [architecture](ARCHITECTURE.md).

## Product

| Document | Content |
|---|---|
| [Project overview](../README.md) | Purpose, workflow, results, installation and scope |
| [Track 02 coverage](TRACK_02_COVERAGE.md) | Each requirement of Razorpay Buildathon Track 02, with its implementation and evidence |
| [Synthetic demo](SYNTHETIC_DEMO.md) | The practice queue, its data and its points formula |
| [Requirements](REQUIREMENTS.md) | Requirement register with the status of each item |

## Machine learning

| Document | Content |
|---|---|
| [Research summary](ML_RESEARCH_SUMMARY.md) | Problem formulation, experiments, results and evaluation boundaries |
| [Research journey](AI_RESEARCH_JOURNEY.md) | The sequence from the first baseline to the selected candidate |
| [Model comparison](MODEL_COMPARISON.md) | All models at equal review capacity |
| [Held-out evaluation](results/final-test/S5_REPORT.md) | The single evaluation on days 142 to 181 |
| [Evidence index](research/evidence/README.md) | Runs, files, hashes and commits for each phase |
| [Reproducibility](REPRODUCIBILITY.md) | Verification of the evidence and rebuilding of the historical replay |
| [Feature contract, version 1](FEATURE_CONTRACT.md) and [version 2](FEATURE_CONTRACT_V2.md) | Permitted inputs, with their point-in-time rules |
| [Evaluation contract](EVALUATION_CONTRACT.md) | Data periods, metrics and selection rules |

## Architecture and interfaces

| Document | Content |
|---|---|
| [Architecture](ARCHITECTURE.md) | Components, data flows, database, security and recovery |
| [Demo and replay API](DEMO_API.md) | Endpoints of the released workflow |
| [Policy Lab refusals](api/LAB_REFUSALS.md) | Error responses of the scenario calculator |
| [Merchant data contract](MERCHANT_DATA_CONTRACT.md) and [merchant API](MERCHANT_API.md) | Backend foundation for merchant orders. It has no released screens |
| [Razorpay Test Mode](RAZORPAY_TEST_MODE.md) | Test Mode integration, verification and configuration |
| [Frontend coverage](FRONTEND_COVERAGE.md) | The interface of each backend capability |
| [Frontend design](FRONTEND_DESIGN_ADDENDUM.md) | Accepted interface structure, states, accessibility and visual design |

## Data and licences

| Document | Content |
|---|---|
| [Data access](DATA_ACCESS.md) | Source, terms and permitted use of the dataset |
| [Data inventory](DATA_INVENTORY.md) | Aggregate inventory and integrity checks |
| [Third-party notices](../THIRD_PARTY_NOTICES.md) | Licences of the included software |

## Research records

Each experiment is reported with its protocol, its results and its decision, including hypotheses that the results did not support.

| Record | Topic |
|---|---|
| [Phase 1 results](PHASE_1_RESULTS.md) | Ranking rule and logistic regression |
| [Phase 2 results](PHASE_2_RESULTS.md) and [selection](PHASE_2_SELECTION.md) | LightGBM baseline |
| [Model audit](research/model-improvement-audit/M1_MODEL_AUDIT.md) | Error analysis and improvement plan. Related: [experiment plan](research/model-improvement-audit/EXPERIMENT_PLAN.md), [candidates](research/model-improvement-audit/FEATURE_CANDIDATES.md), [sources](research/model-improvement-audit/SOURCES.md) |
| [Feature headroom](research/2026-12-23-feature-headroom/README.md) | Exploratory test of excluded columns |
| [M2](research/m2-feature-engineering/M2_REPORT.md) | Behavioural features. Related: [feature reference](research/m2-feature-engineering/FEATURE_REFERENCE.md), [experiment matrix](research/m2-feature-engineering/EXPERIMENT_MATRIX.md) |
| [M3a](research/m3a-encoding-and-iterations/M3A_REPORT.md) | Encoding and tree count |
| [M3b](research/m3b-diagnostics-and-behaviour/M3B_REPORT.md) | Diagnostics and behaviour features. Related: [review points, source not recorded](research/m3b-diagnostics-and-behaviour/REVIEWER_ADVICE.md) |
| [M3b-2](research/m3b2-family-attribution/M3B2_REPORT.md) | Contribution of each feature family |
| [M3c-1](research/m3c1-seed-stability/M3C1_REPORT.md) | Stability across random seeds |
| [M3c-2](research/m3c2-catboost/SAFETY_REPORT.md) | CatBoost compatibility |
| [M4A](research/m4-model-selection/M4A_REPORT.md) and [M4B](research/m4-model-selection/M4B_REPORT.md) | Model selection and development confirmation. Related: [contract amendments](research/m4-model-selection/N3_AMENDMENTS.md) |
| [Held-out protocol](phases/s5-final-test-protocol.md) | Written and fixed by hash before the evaluation. The owner then approved it and it was run once, on 26 December 2026. The file still shows its status before approval |

## Engineering records

These documents record the work at the dates given. Statuses and plans in them describe that date. For the released system, use the sections above.

| Record | Topic |
|---|---|
| [Engineering journey](ENGINEERING_JOURNEY.md) | Development stages, technical challenges and resolutions |
| [Phase 3](PHASE_3_RESULTS.md) and [Phase 4 results](PHASE_4_RESULTS.md) | Review workflow, Policy Lab and Test Mode |
| [Policy Lab results](PHASE_4_POLICY_LAB_RESULTS.md) and [Test Mode results](PHASE_4_TEST_MODE_RESULTS.md) | Detailed acceptance evidence |
| [End-to-end journeys](results/journeys/2026-12-29-journeys.md) | Recorded browser journeys of 29 December 2026 |
| [Production features](research/b1-1-production-features/B1_1_REPORT.md), [model packaging](research/b1-2-model-packaging/B1_2_REPORT.md) and [Linux CI](research/d1-linux-ci/D1_REPORT.md) | Engineering reports of the integration work |
| [Historical inference feasibility](research/2026-12-29-historical-inference-feasibility.md) and [frontend audit](research/2026-12-23-t1-frontend-audit.md) | Technical assessments |
| [Feature reference](FEATURES.md) | The historical application on 23 December 2026, with the code and tests of each feature |
| [Backend readiness](BACKEND_READINESS.md) | Backend status before the interface work |
| [Progress log](PROGRESS.md) | Dated record of each completed task, with test evidence |
| [Decision record](DECISIONS.md) and [proposals](PROPOSALS.md) | Accepted decisions and the proposals behind them |
| [Planning summary](PLANNING_SUMMARY.md), [roadmap](ROADMAP.md) and [release plan](V1_RELEASE_PLAN.md) | Original scope, its outcome, and delivery plans |
| [Task specifications](phases/) | Scope and acceptance criteria of each task |

## Conventions

- **Model names.** A0 is the trained LightGBM baseline. N3 is the candidate selected in the research programme. All names are defined in the [model comparison](MODEL_COMPARISON.md#5-model-names).
- **Commit codes.** Development took place in a private repository. Commit codes after Phase 4 and branch names in the records refer to it.
- **Evidence types.** Model measurements, synthetic demonstrations and Razorpay Test Mode results are reported separately.
- **Identifiers.** `D-` marks a decision, `P-` a proposal, and `FA-`, `TB-` and `LC-` entries in the requirements register.
