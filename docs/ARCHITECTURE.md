# Architecture and workflow

30 December 2026. What the parts are, how a review moves through them, and what keeps the data apart. **A0** is the trained baseline model and **N3** the trained candidate that failed the final test ([research](ML_RESEARCH_SUMMARY.md)).

## 1. The system

```mermaid
flowchart TB
    subgraph Offline["Offline research, private data only"]
        direction LR
        RAW["IEEE-CIS files<br/>checked by hash"] --> SPLIT["Split by time"]
        SPLIT --> FEAT["Point-in-time inputs<br/>core/features.py"]
        FEAT --> TRAIN["Rules and models<br/>pipeline/, experiments/"]
        TRAIN --> EVAL["Equal-capacity evaluation"]
    end
    subgraph Local["Owner's computer only"]
        REPLAY[("Historical replay<br/>PostgreSQL")]
    end
    subgraph Anywhere["Any computer: the synthetic demo"]
        GEN["200 invented payments<br/>pipeline/demo_fixture.py"] --> POINTS["Points formula<br/>core/demo_scorer.py"]
        POINTS --> DEMO[("Demo database<br/>PostgreSQL")]
    end
    TOTALS["Published totals<br/>docs/results/"]
    EVAL --> TOTALS
    TRAIN -- "A0 scores and reasons" --> REPLAY
    REPLAY <--> API["FastAPI<br/>api/"]
    DEMO <--> API
    TOTALS -- "checked by hash" --> API
    API <--> WEB["React website<br/>web/"]
    RZP["Razorpay Test Mode"] -- "signed events" --> HOOK["Separate webhook app<br/>api/webhook_app.py"]
    HOOK --> TM[("Test Mode records")]
```

| Folder | Holds |
|---|---|
| `core/` | Logic with no database or web code: inputs, daily capacity, explanations, points formula, review economics |
| `pipeline/` | Data checks, training, evaluation, and preparing a replay or the demo |
| `experiments/` | The 377 research runs and the locked final test. Not used by the product |
| `api/` | FastAPI routes, services, storage, and 11 ordered database migrations |
| `web/` | React 19 and TypeScript website, with its unit and browser tests |
| `scripts/` | One-command start, checks, private backup |
| `tests/` | 86 backend test modules |

**The website never runs a model.** Scores are made offline and saved with their reasons. The API only reads them.

## 2. One review, step by step

```mermaid
sequenceDiagram
    actor R as Reviewer
    participant W as Website
    participant A as API
    participant D as PostgreSQL
    R->>W: Open a selected payment
    W->>A: Read the case
    A->>D: Payment, score, reasons
    A-->>W: Evidence. No outcome in the answer
    R->>W: Dismiss, investigate or escalate, with a reason
    W->>A: Save the decision, with a request key
    A->>D: Decision and audit record, in one transaction
    A-->>W: Receipt
    R->>W: Reveal the outcome
    W->>A: Reveal request
    A->>D: Is a decision saved?
    alt No decision
        A-->>W: Refused
    else Decision saved
        A->>D: Reveal and audit record
        A-->>W: The recorded outcome
    end
    R->>W: Finish the review
    W->>A: Complete, then read the debrief
    A-->>W: Found, unnecessary and missed
```

If an answer is lost on the way, the website asks what was saved. The same request key never makes a second decision.

## 3. Three kinds of data that never mix

| Kind | Where it runs | What ranks it | What may be said about it |
|---|---|---|---|
| **Historical** | The owner's computer. The dataset may not be shared | A0, the trained research baseline | Measured results on that dataset |
| **Synthetic** | Any computer | A published points formula, not a model | How the workflow works. Never accuracy |
| **Razorpay Test Mode** | The owner's computer | Nothing | That events are handled safely. Never accuracy |

- The demo has its own database. In that setup every merchant, sign-in, Test Mode, historical and documentation route answers 404 before any database read.
- The model loader refuses merchant, synthetic and Test Mode payments before it opens a model.
- Each page names its kind of data.

## 4. What the system guarantees, and the test behind it

| Guarantee | How | Test |
|---|---|---|
| No outcome before a decision | The server refuses. Outcomes sit in their own table, and ordinary answers never hold them | [`test_decision_reveal_api`](../tests/test_decision_reveal_api.py) |
| No input looks ahead | One engine reads payments in time order. The same second sees the same past | [`test_feature_timeline`](../tests/test_feature_timeline.py) |
| Equal capacity for every method | One allocator, one tie rule | [`test_review_policy`](../tests/test_review_policy.py) |
| Saved decisions stay as they were | Database triggers refuse changes to decisions, reveals and audit records | [`test_decision_reveal_api`](../tests/test_decision_reveal_api.py), [`test_synthetic_demo_database`](../tests/test_synthetic_demo_database.py) |
| Reasons match the score | 12 checks on each case. A bad record is shown as failed | [`test_investigation`](../tests/test_investigation.py), [`test_investigation_binding`](../tests/test_investigation_binding.py) |
| Published results are the committed ones | The API compares each file's hash before it answers | [`test_research_evidence`](../tests/test_research_evidence.py) |
| Other models and data are refused | One strict loader with fixed hashes | [`test_model_loader`](../tests/test_model_loader.py) |
| The demo shows only the demo | Route isolation | [`test_hosted_demo_routes`](../tests/test_hosted_demo_routes.py) |

**Limits of these checks.** They catch mistakes and many edits. They do not catch everything: someone with full database rights who changes several records together, in step, can still go unseen.

## 5. Built, and switched off or without a screen

| Part | State |
|---|---|
| Merchant desk backend: orders, live queue, decisions, reviewer sign-in | Built and tested, no screen, not extended |
| Refund sending | Off. Nothing is sent |
| AI case assistant | Off. No model provider was ever called |
| N3 | Inactive. It failed its final test |

## 6. Running it for real

The demo runs with one command on one computer. Hosting it is possible and not done. When both database settings name the demo database, the API already closes every route except the demo, the Policy Lab and research. A hosted copy still needs:

| Need | Why |
|---|---|
| HTTPS, with the website and the API on one address | The visitor's cookie and the check of where a write comes from depend on it |
| A proxy that removes `/api`, keeps the host name, limits request size and passes the visitor's address in a trusted way | Otherwise writes are refused, or all visitors share one limit |
| Static files from `npm run build`, with page addresses answered by `index.html` | The one-command start uses the development server |
| One API process, and a rebuild of the demo database now and then | Address limits are kept in memory, and saved decisions cannot be deleted |

The historical replay cannot be hosted: its data may not be shared. The merchant desk must not be: its sign-in is not ready for the internet.
