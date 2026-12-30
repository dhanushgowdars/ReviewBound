<p align="center"><img src="docs/design/logo-mark.svg" alt="ReviewBound logo" width="64"></p>

# ReviewBound

**Your team can check two of today's 200 payments. Which two?** ReviewBound ranks a day of payments, fills only the reviews a team can afford, shows the evidence, asks a person to decide before the outcome is known, and then reports every fraud it missed.

Built for the Razorpay AI Buildathon, Track 02, AI Risk Manager.

![A payment under review: what raised and lowered its score, and the decision panel with the outcome still sealed](docs/screenshots/review-before-decision.webp)

<sub>Synthetic demo. Every payment on the review screens is invented and ranked by a published points formula, not by the trained model.</sub>

[Results](#held-out-results) · [How it works](#how-it-works) · [Run it](#run-it) · [ML research](docs/ML_RESEARCH_SUMMARY.md) · [Architecture](docs/ARCHITECTURE.md) · [Engineering journey](docs/ENGINEERING_JOURNEY.md) · [Track 02 coverage](docs/TRACK_02_COVERAGE.md)

## The problem

A merchant has far more payments than people to check them. Checking the wrong ones wastes time and annoys good customers. Missing the right ones costs money. So the useful question is not "how accurate is the model?" but **"how much fraud does the team find in the reviews it can afford?"**

Everything here is measured at one fixed capacity: 1% of each day's payments, the same number of reviews for every method.

## Held-out results

Forty later days, never used to train or choose a model. The limits were written down first, the test ran once on 26 December 2026, and it is closed for good.

112,780 payments, 3,823 with a fraud label, **1,106 reviews for each method:**

| Method | Frauds found | Precision (95% interval) | Recall | False positives per 1,000 payments (95% interval) |
|---|---:|---|---:|---|
| **N3,** trained candidate | **404** | 36.5% (32.2 to 40.5) | 10.6% | 6.22 (5.84 to 6.64) |
| **A0,** trained baseline | 381 | 34.5% (30.6 to 38.4) | 10.0% | 6.43 (6.03 to 6.80) |
| Amount rule, no training | 45 | 4.1% (2.8 to 5.3) | 1.2% | 9.41 (9.28 to 9.53) |

| Limit set before the test | Result for N3 | Met |
|---|---|---|
| Precision: lower end of the interval at least 40% | 32.2% | **No** |
| False positives per 1,000: upper end at most 6 | 6.64 | **No** |

**What this says.** In the same reviews, the trained models find eight to nine times as much labelled fraud as the simple rule. Even so, N3 failed both limits, so it was **not adopted**. A0 would have failed them too. It stays only as the research baseline, and no model here is approved for live payments. The test does not show N3 to be better than A0.

[Full report with both failures](docs/results/final-test/S5_REPORT.md) · [Earlier development results, kept apart](docs/MODEL_COMPARISON.md)

## How it works

```mermaid
flowchart LR
    A["A day of payments<br/>closes"] --> B["Rank each one<br/>using only the past"]
    B --> C["Fill the reviews<br/>the team can afford"]
    C --> D["A person reads the evidence<br/>and records a decision"]
    D --> E["Only then can the<br/>outcome be revealed"]
    E --> F["Debrief: found,<br/>unnecessary, missed"]
    F --> G["Policy Lab: what would<br/>more reviews bring?"]
```

| | |
|---|---|
| ![Entry page: 200 payments flow into two review places](docs/screenshots/entry.webp) **Start.** A day of payments, and the places the team has. One click opens the demo. | ![After the decision: the recorded reason and the revealed outcome](docs/screenshots/review-after-reveal.webp) **Decide, then reveal.** The server refuses to show an outcome before a decision is saved. |
| ![Debrief: one problem found, one unnecessary review, two missed](docs/screenshots/debrief.webp) **Debrief.** What was found, what was a wasted review, and what was missed. | ![Policy Lab: frauds found at four review capacities, with intervals](docs/screenshots/policy-lab.webp) **Policy Lab.** Four capacities, on historical development days. |
| ![Review economics: a break-even range from the user's own numbers](docs/screenshots/review-economics.webp) **Is a review worth it?** A break-even range from your own costs, false positives included. | ![Research page: the held-out result and both failed limits](docs/screenshots/research-held-out.webp) **Research.** The held-out result, with both failures in view. |

ReviewBound never blocks a payment, moves money or calls a person a fraudster. It is a defence-only review tool.

## Measured, tested, assumed

| Kind | What | Where it comes from |
|---|---|---|
| **Measured** | Frauds found, precision, recall and false positives of the trained models | A public, anonymised card dataset (IEEE-CIS). Not Razorpay data, and not a real merchant |
| **Tested** | The review workflow, the sealed outcome, safe retries, permanent records | Automatic tests on a real database and in a browser, with invented payments |
| **Assumed** | Every money figure | The numbers you type in. Never a measured saving |

The synthetic demo shows how the product works. It says nothing about accuracy. Razorpay Test Mode events are handled in a separate part and never enter these results.

## Run it

You need Python 3.14, Node.js 24 and Docker. No dataset, model, key or account.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe scripts/local_app.py demo
```

Open <http://127.0.0.1:4173> and press **Start reviewing**. Press Ctrl+C to stop. On macOS or Linux, use `.venv/bin/python`.

The command starts PostgreSQL in Docker, creates the demo database with 200 invented payments, installs the website's packages, and starts everything. Running it again changes nothing. Without Docker, set `REVIEWBOUND_LOCAL_POSTGRES_URL` to a PostgreSQL you already run. More: [the demo](docs/SYNTHETIC_DEMO.md), [reproducibility](docs/REPRODUCIBILITY.md).

**The historical replay** with the trained model needs files built from the competition dataset. Its rules do not allow sharing them, so it runs only on a computer that has them. [How to rebuild the inputs](docs/REPRODUCIBILITY.md#replay-history-with-the-trained-model).

## The machine learning

| Step | What was done |
|---|---|
| **Data** | 590,540 payments in time order: 60% to train, 20% to develop, 20% held out |
| **Inputs** | Only what was known at that second. Later payments, same-second payments and labels never enter |
| **First models** | An amount rule, three logistic regressions, four shallow trees, then LightGBM (A0). LightGBM had to beat all seven simpler trained models at the same number of reviews |
| **Better inputs** | 23 recent-behaviour inputs, then 377 training runs over encodings, input families and random seeds |
| **One candidate** | N3, picked by a rule agreed before the five-seed results, then frozen |
| **One test** | Scores frozen in Git first, labels opened once, failure published |

Read the [ML research summary](docs/ML_RESEARCH_SUMMARY.md) for data preparation, every experiment and the limits.

## Architecture

```mermaid
flowchart LR
    subgraph Offline["Offline, private data"]
        D["Dataset"] --> F["Point-in-time<br/>inputs"] --> M["Models and<br/>evaluation"]
    end
    subgraph Product
        P[("PostgreSQL")] <--> API["FastAPI"] <--> W["React website"]
    end
    M -- "saved scores and reasons" --> P
    M -- "published totals only" --> API
    S["200 invented payments<br/>and a points formula"] --> P
    R["Razorpay Test Mode"] --> H["Separate receiver"] --> P
```

Python 3.14, FastAPI, PostgreSQL, LightGBM, React 19, TypeScript. [Diagrams, data boundaries and guarantees](docs/ARCHITECTURE.md).

## What broke, and what we did

- **The candidate failed its final test.** We published both failures, kept the model out of the product and closed the test for good.
- **A cleanup followed folder links and deleted the trained models.** They were rebuilt. The main model came back identical, byte for byte.
- **A library we considered could leak labels.** Tests with planted errors showed that CatBoost's time setting lets payments in the same second influence each other. It was never trained on our data.
- **An edited result file was accepted by the API.** Now every published result is checked against its recorded hash before it is shown.

[The full engineering journey](docs/ENGINEERING_JOURNEY.md) has each phase, what failed, and the reports, code and tests behind it.

## Tests

| Command | Covers |
|---|---|
| `.venv\Scripts\python.exe scripts/run_tests.py --public` | Backend, on throwaway databases. Run `scripts/local_app.py setup` once before it. Tests that need a private file say so and skip |
| `npm test --prefix web` | Website |
| `npx playwright test demo_entry demo_journey` in `web/`, with the demo running | The whole journey in Microsoft Edge, on the real API. [Settings for this test](docs/REPRODUCIBILITY.md#browser-tests-on-the-demo) |

[CI](.github/workflows/ci.yml) runs all of them on each change, with no dataset, model or secret. On 30 December 2026, no test failed: 927 of 954 backend tests passed and 27 were skipped by name (23 need a private file, 4 need Windows); 115 website tests and 110 browser tests passed (19 on the real demo, 91 with prepared answers).

## How this was built

Dhanush R S set the direction, made every product and release decision, and accepted the result. AI assistants did much of the work: they planned, wrote code, tests and documents, and reviewed each other's changes under written rules. The plan began as a merge of drafts by Claude and ChatGPT ([blueprint](docs/blueprint.md)); most of the later work was done with Claude Code.

Decisions that shaped it, each on [record](docs/DECISIONS.md):

- A review capacity of 1% and two acceptance limits, before the final test (D-008).
- One candidate, one held-out run, and publishing a failure (D-012, D-019).
- Keeping the trained ranking engine at the centre, and freezing merchant features (D-028).
- Deferring the new Test Mode preview and freezing the scope (D-030).

## Limits

- **No live use.** Neither model met its limits. Nothing here scores a live, merchant or Test Mode payment.
- **One public dataset, about six months, anonymised.** The label also covers payments linked to a reported one. It is not Razorpay data or a confirmed merchant loss.
- **Known cards, mostly.** The models find repeated fraud on card groups already seen. On development days, N3 found 28 of 271 first frauds on a card group.
- **Scores rank payments.** They are not probabilities.
- **A review that finds no label is counted as unnecessary.** That does not prove it was a mistake.
- **The merchant desk behind the scenes is unfinished** and has no screen. One suspected fault is open: a released order appears to stay in its queue (TB-7, read in the code, not yet reproduced).
- **Test Mode receipts from Razorpay are gone.** The screen was last checked with events signed locally.

## Documents

| Read | For |
|---|---|
| [ML research summary](docs/ML_RESEARCH_SUMMARY.md) | Data, inputs, experiments, results, limits |
| [Engineering journey and evidence index](docs/ENGINEERING_JOURNEY.md) | Each phase with its proof, and what broke |
| [Architecture](docs/ARCHITECTURE.md) | System, workflow, data boundaries |
| [Track 02 coverage](docs/TRACK_02_COVERAGE.md) | Each requirement and where it is met |
| [Reproducibility](docs/REPRODUCIBILITY.md) | What you can check, with and without the data |
| [Decisions](docs/DECISIONS.md), [requirements](docs/REQUIREMENTS.md), [progress](docs/PROGRESS.md) | The full working record |

**Commit codes and pull request numbers** in the documents that date from after 3 December 2026 belong to the private working repository. The public copy holds the finished files, not that history. They stay as labels; nothing here needs them to run or to be checked.

## Licence

[MIT](LICENSE) for ReviewBound's own code and documents. Other parts keep their own licences ([notices](THIRD_PARTY_NOTICES.md)). The IEEE-CIS dataset is not included and has its own rules.
