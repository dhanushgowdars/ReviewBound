<p align="center"><img src="docs/design/logo-mark.svg" alt="ReviewBound logo" width="64"></p>

# ReviewBound

**Fraud review prioritisation for teams with limited review capacity.** ReviewBound selects the payments that deserve a limited number of daily reviews, presents the evidence behind each selection, and records the analyst's decision before the outcome can be seen.

| Mode | Payments | Ranking |
|---|---|---|
| **Historical investigations** | Past payments from the IEEE-CIS research dataset, prepared privately | A trained LightGBM model, scored offline |
| **Public practice demo** | 200 synthetic payments, available to everyone | A published points formula, not the trained model |

Both modes use the same review workflow.

Built for the Razorpay AI Buildathon, Track 02: AI Risk Manager.

![Investigation workspace: score analysis, evidence and the decision panel, with the outcome sealed](docs/screenshots/review-before-decision.webp)

<sub>The public practice demo, with synthetic payments.</sub>

[Results](#measured-results) · [Workflow](#product-and-workflow) · [Installation](#installation-and-reproducibility) · [ML research](docs/ML_RESEARCH_SUMMARY.md) · [Architecture](docs/ARCHITECTURE.md) · [Engineering journey](docs/ENGINEERING_JOURNEY.md) · [Track 02 coverage](docs/TRACK_02_COVERAGE.md) · [All documents](docs/README.md)

## The fraud review problem

A merchant receives far more payments than its team can inspect. Each unnecessary review costs analyst time and can delay a good customer. Each missed fraud can become a loss. The operational question is therefore one of allocation: **which payments should receive the few reviews available today?**

Three properties make this difficult:

- **Fraud is rare.** In the research dataset, 3.5% of payments carry the fraud label, so overall accuracy says little about usefulness.
- **Time matters.** An input calculated with later information produces results that cannot be repeated in operation.
- **A ranking alone is not a decision.** An analyst needs reasons, missing information and a reliable record of what was decided.

## The solution

ReviewBound treats fraud detection as ranking under a fixed review capacity. The reference capacity is 1% of each day's payments.

1. Inputs for each payment are calculated only from information available at that moment.
2. When the day closes, the payments are ranked and one shared policy fills the available reviews. Historical days are ranked offline by the trained LightGBM model. The practice demo is ranked by its points formula.
3. The analyst examines the evidence and records **dismiss**, **investigate** or **escalate**, with a reason.
4. Only then does the server release the recorded outcome.
5. A debrief reports problems found, unnecessary reviews and missed cases. The Policy Lab compares other capacities and their cost.

Every method is evaluated on the same days with the same number of reviews, so the comparison measures ranking quality and not workload.

## Product and workflow

```mermaid
flowchart LR
    A["Day of payments<br/>closes"] --> B["Rank using<br/>past information only"]
    B --> C["Allocate the<br/>review capacity"]
    C --> D["Analyst examines evidence<br/>and records a decision"]
    D --> E["Outcome<br/>released"]
    E --> F["Debrief: found,<br/>unnecessary, missed"]
    F --> G["Policy Lab: capacity<br/>and economics"]
```

| | |
|---|---|
| ![Entry page: 200 payments flow into two review places](docs/screenshots/entry.webp) **Entry.** A day of 200 payments and a capacity of two reviews. One action starts the practice session. | ![Workspace after the decision, with the recorded reason and the released outcome](docs/screenshots/review-after-reveal.webp) **Decision and outcome.** The decision is stored first. The server then releases the outcome. |
| ![Debrief: one problem found, one unnecessary review and two missed cases](docs/screenshots/debrief.webp) **Debrief.** Problems found, unnecessary reviews and missed cases, with the audit record. | ![Policy Lab: labelled frauds found at four review capacities, with intervals](docs/screenshots/policy-lab.webp) **Policy Lab.** Four capacities compared on historical development data, with intervals. |
| ![Review economics: a break-even range from the user's own numbers](docs/screenshots/review-economics.webp) **Review economics.** A break-even range from the merchant's own cost assumptions. | ![Research page: the held-out evaluation and the acceptance criteria](docs/screenshots/research-held-out.webp) **Research evidence.** The held-out evaluation, read from hash-checked result files. |

## Key capabilities

| Capability | Implementation |
|---|---|
| **Capacity-bounded prioritisation** | One deterministic allocator serves the model, the rules and the baselines |
| **Point-in-time inputs** | One chronological feature engine for training and replay. Payments in the same second never see each other |
| **Historical investigations** | Prepared replays hold A0's saved scores and reasons for past payments, and are examined in time order |
| **Explainable selection** | Inputs that raised and lowered the score, their values and missing fields, covered by twelve consistency checks. Historical cases show model explanations where these were saved with the replay |
| **Decision before outcome** | Enforced by the server. Outcomes are stored separately and are absent from ordinary responses |
| **Durable records** | Decisions, reveals and audit events are protected by database triggers. Repeated requests never create a second decision |
| **Missed-case analysis** | Completed periods list labelled frauds that never entered the queue |
| **Review economics** | Break-even analysis that includes the cost of false positives |
| **Razorpay Test Mode events** | A separate receiver verifies signatures, removes duplicates and handles events that arrive out of order |

## Machine learning approach

| Stage | Work |
|---|---|
| **Dataset** | 590,540 payments from the public IEEE-CIS dataset, separated by time: 60% training, 20% development, 20% held out |
| **Feature engineering** | A0 uses 16 inputs. N3 uses 38, including 23 about recent velocity, amount, change, sharing and time |
| **Leakage prevention** | No labels and no later or same-second payments in any input. An independent calculator matched 165,600 values, and all 17 planted errors were detected |
| **Baselines** | An amount rule, three logistic regressions and four decision trees, then 16 LightGBM configurations |
| **Experimentation** | 377 documented training runs in controlled experiments on encodings, feature families, recent-history sensitivity and random seeds |
| **Model selection** | The order between setups was fixed before the five-seed results. It placed N3 first as the single candidate |
| **Held-out evaluation** | Protocol, limits and model hashes approved first. Hashes of the private score files were committed before the labels were opened once |

**A0** is the trained LightGBM baseline. **N3** is the trained candidate from the later research. The [ML research summary](docs/ML_RESEARCH_SUMMARY.md) explains the data, method, every experiment phase and the results.

## Measured results

**Held-out evaluation:** 40 later days, 112,780 payments, 3,823 labelled frauds and **1,106 reviews for each method**. These days were never used to train or choose a model. The evaluation ran once, on 26 December 2026.

| Method | Labelled frauds found | Precision (95% interval) | Recall | False positives per 1,000 payments (95% interval) |
|---|---:|---|---:|---|
| **N3,** trained candidate | **404** | 36.5% (32.2 to 40.5) | 10.6% | 6.22 (5.84 to 6.64) |
| **A0,** trained baseline | 381 | 34.4% (30.6 to 38.4) | 10.0% | 6.43 (6.03 to 6.80) |
| Amount rule | 45 | 4.1% (2.8 to 5.3) | 1.2% | 9.41 (9.28 to 9.53) |

With equal review effort, the trained models found eight to nine times as many labelled frauds as the amount rule. The reviews cover 1% of payments while 3.4% carry the label, so a perfect ranking would reach 28.9% recall at this capacity.

**Acceptance decision.** Two criteria for adopting N3 were fixed before the evaluation:

| Criterion | N3 | Met |
|---|---|---|
| Precision: lower end of the interval at least 40% | 32.2% | No |
| False positives per 1,000 payments: upper end at most 6 | 6.64 | No |

N3 was therefore evaluated but not adopted, and A0 remains the research baseline. A0 would not have met the criteria either. Neither model is approved for live payment scoring. The intervals do not establish a difference between N3 and A0.

Full analysis: [held-out evaluation report](docs/results/final-test/S5_REPORT.md). Development results, reported separately: [model comparison](docs/MODEL_COMPARISON.md).

## System architecture

```mermaid
flowchart LR
    subgraph Offline["Offline research, private data"]
        D["Dataset"] --> F["Point-in-time<br/>inputs"] --> M["Models and<br/>evaluation"]
    end
    subgraph Product["Application"]
        P[("PostgreSQL")] <--> API["FastAPI"] <--> W["React website"]
    end
    M -- "saved scores and reasons" --> P
    M -- "published totals" --> API
    S["200 synthetic payments<br/>and a points formula"] --> P
    R["Razorpay Test Mode"] --> H["Separate receiver"] --> P
```

Training and scoring run offline. The application reads saved scores and reasons and does not run a model while serving a request. Historical, synthetic and Test Mode data stay separate in storage and in the interface. [Architecture, data flow and guarantees](docs/ARCHITECTURE.md).

## Explainability and analyst decisions

- **Score analysis.** Contributions are grouped into readable reasons that raise or lower the ranking. Historical cases show them where explanations were saved with the replay. They describe associations in the model, not causes of fraud.
- **Evidence and gaps.** Each case shows the values used, the card group's history and the fields that are missing.
- **Accountable decisions.** A written reason is required. The decision and its audit event are saved in one transaction.
- **Recovery.** If a response is lost, the client asks the server what was saved. The same request key returns the original decision.
- **Human authority.** ReviewBound recommends reviews. It does not block payments, move money or contact customers.

## Review economics

The calculator estimates when a review pays for itself, including the cost of false positives:

```text
break-even fraud share = (review cost + cost to a good order) / (avoided loss + cost to a good order)
avoided loss           = loss per fraud × share recognised × share still stoppable
```

Inputs may be ranges, and the result is then a range. All amounts are assumptions supplied by the user. The output is a hypothetical estimate, not a measured saving.

## Engineering and verification

| Area | Evidence |
|---|---|
| **Automated tests** | 954 backend tests in 86 modules and 115 website unit tests |
| **Browser tests** | 19 run against the real demo with its API and database. 91 run the interface against prepared API responses |
| **Continuous integration** | [CI](.github/workflows/ci.yml) runs the backend suite on PostgreSQL, the website suite, and the complete demo in a browser, without datasets, models or secrets |
| **Reproducible inference** | The product code reproduced A0's 115,790 saved development scores |
| **Evidence integrity** | Published result files are compared with their recorded hashes before the API serves them |
| **Fault testing** | Deliberate removal and alteration of reasons, records and result files led to stronger integrity checks |
| **Research traceability** | The 377 documented runs are indexed by phase, file and hash. Trained model files are private and are not distributed |

Latest recorded results, 30 December 2026: 927 of 954 backend tests passed and 27 were skipped by name (23 need a private file, 4 need Windows). All 115 website tests passed, as did the 19 demo and 91 prepared-response browser tests.

The [engineering journey](docs/ENGINEERING_JOURNEY.md) describes each phase, the main technical challenges and how they were resolved.

## Technology

| Layer | Technology |
|---|---|
| Machine learning | Python 3.14, LightGBM 4.6, scikit-learn 1.9, NumPy, SciPy |
| Backend | FastAPI, Pydantic, Psycopg, PostgreSQL |
| Frontend | React 19, TypeScript, Vite, Motion |
| Verification | unittest, Vitest, Playwright, GitHub Actions |

## Installation and reproducibility

**Requirements:** Python 3.14, Node.js 24 and Docker. The demo needs no dataset, model, key or account.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe scripts/local_app.py demo
```

Open <http://127.0.0.1:4173> and select **Start reviewing**. Press Ctrl+C in the terminal to stop. On macOS or Linux, use `.venv/bin/python`.

The command starts PostgreSQL in Docker, creates a demo database with 200 synthetic payments, installs the website packages and starts the application. It is safe to repeat. To use an existing PostgreSQL server instead of Docker, set `REVIEWBOUND_LOCAL_POSTGRES_URL`.

| Check | Command |
|---|---|
| Backend tests | `.venv\Scripts\python.exe scripts/run_tests.py --public` (run `scripts/local_app.py setup` once before it) |
| Website tests | `npm test --prefix web` |
| Browser tests on the demo | `npx playwright test demo_entry demo_journey` in `web/`, with the demo running ([settings](docs/REPRODUCIBILITY.md#browser-tests-on-the-demo)) |

The historical replay with the trained model needs files derived from the competition dataset, which may not be redistributed. The [reproducibility guide](docs/REPRODUCIBILITY.md) covers the demo, the evidence checks and rebuilding from your own copy of the dataset.

## Scope and evaluation

| Area | Boundary |
|---|---|
| **Model status** | Research models, ranked offline on historical data. Neither met both held-out criteria, and neither is approved for live merchant payments |
| **Data** | One public, anonymised card dataset of about six months. Scores are rankings, not fraud probabilities |
| **Detection coverage** | The models mainly recognise repeated fraud on card groups seen before |
| **Practice demo and economics** | The demo uses synthetic data and a points formula. Economic results are hypothetical estimates |

Details: [evaluation boundaries](docs/ML_RESEARCH_SUMMARY.md#7-evaluation-boundaries) and [components outside the released workflow](docs/ARCHITECTURE.md#8-components-outside-the-released-workflow).

## Project direction and AI-assisted development

Dhanush R S defined the direction, made the product and release decisions, and accepted the results. AI assistants contributed substantially to planning, code, tests, documentation and review, under written rules. The initial plan combined drafts by Claude and ChatGPT ([planning summary](docs/PLANNING_SUMMARY.md)), and most later implementation used Claude Code. Accepted decisions are recorded in the [decision log](docs/DECISIONS.md).

## Documentation

| Document | Contents |
|---|---|
| [ML research summary](docs/ML_RESEARCH_SUMMARY.md) | Dataset, features, experiments, model selection and held-out evaluation |
| [Architecture](docs/ARCHITECTURE.md) | Components, data flow, guarantees, recovery and security boundaries |
| [Track 02 coverage](docs/TRACK_02_COVERAGE.md) | Requirements mapped to implementation and evidence |
| [Engineering journey](docs/ENGINEERING_JOURNEY.md) | Development phases, technical challenges and evidence |
| [Reproducibility](docs/REPRODUCIBILITY.md) | Setup, verification and rebuilding |
| [Documentation index](docs/README.md) | Every document, by purpose |

Commit codes and pull request numbers dated after 3 December 2026 refer to the private development repository. They are kept as labels. The files, tests and reports they describe are included here.

## Licence

ReviewBound's code and documents are available under the [MIT licence](LICENSE). Third-party components keep their own licences ([notices](THIRD_PARTY_NOTICES.md)). The IEEE-CIS dataset is not included and has its own terms.
