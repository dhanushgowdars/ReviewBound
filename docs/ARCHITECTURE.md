# Architecture

30 December 2026, revised 1 January 2027. This document describes ReviewBound's components, data flow, review workflow, guarantees and operating boundaries. **A0** is the trained baseline model, and **N3** is the trained candidate that was evaluated but not adopted ([research summary](ML_RESEARCH_SUMMARY.md)).

| Section | Contents |
|---|---|
| [1. System overview](#1-system-overview) | Components and their responsibilities |
| [2. Training, scoring and serving](#2-training-scoring-and-serving) | Offline and online responsibilities |
| [3. Review workflow](#3-review-workflow) | From capacity allocation to debrief |
| [4. Application layers](#4-application-layers) | API, database and frontend |
| [5. Data separation](#5-data-separation) | Historical, synthetic and Test Mode data |
| [6. Consistency and error recovery](#6-consistency-and-error-recovery) | Transactions, idempotency and lost responses |
| [7. Guarantees and verification](#7-guarantees-and-verification) | Each guarantee and its test |
| [8. Components outside the released workflow](#8-components-outside-the-released-workflow) | Frozen or inactive parts |
| [9. Deployment boundaries](#9-deployment-boundaries) | Requirements for hosting |

## 1. System overview

```mermaid
flowchart TB
    subgraph Offline["Offline research, private data"]
        direction LR
        RAW["IEEE-CIS files<br/>verified by hash"] --> SPLIT["Separation<br/>by time"]
        SPLIT --> FEAT["Point-in-time inputs<br/>core/features.py"]
        FEAT --> TRAIN["Rules and models<br/>pipeline/, experiments/"]
        TRAIN --> EVAL["Equal-capacity<br/>evaluation"]
    end
    subgraph Local["Prepared private environment"]
        REPLAY[("Historical replay<br/>PostgreSQL")]
    end
    subgraph Anywhere["Any computer: practice demo"]
        GEN["200 synthetic payments<br/>pipeline/demo_fixture.py"] --> POINTS["Points formula<br/>core/demo_scorer.py"]
        POINTS --> DEMO[("Demo database<br/>PostgreSQL")]
    end
    TOTALS["Published totals<br/>docs/results/"]
    EVAL --> TOTALS
    TRAIN -- "A0 scores and reasons" --> REPLAY
    REPLAY <--> API["FastAPI<br/>api/"]
    DEMO <--> API
    TOTALS -- "verified by hash" --> API
    API <--> WEB["React website<br/>web/"]
    RZP["Razorpay Test Mode"] -- "signed events" --> HOOK["Separate webhook app<br/>api/webhook_app.py"]
    HOOK --> TM[("Test Mode records")]
```

| Folder | Responsibility |
|---|---|
| `core/` | Domain logic without database or web code: inputs, capacity allocation, explanations, points formula, review economics |
| `pipeline/` | Data checks, training, evaluation, and preparation of a replay or the demo |
| `experiments/` | The 377 research runs and the held-out evaluation procedure. Not used by the application |
| `api/` | FastAPI routes, services, repositories and 11 ordered database migrations |
| `web/` | React 19 and TypeScript website, with unit and browser tests |
| `scripts/` | Application start, verification and maintenance commands |
| `tests/` | 86 backend test modules |

## 2. Training, scoring and serving

| Stage | When it runs | Input | Output |
|---|---|---|---|
| **Training** | Offline, by command | Training payments and labels | Model, preprocessor and manifest with hashes |
| **Historical scoring** | Offline, when a replay is prepared | Payments in time order, without labels | Scores, grouped reasons and the selected cases |
| **Serving** | For each request | Stored records | Case evidence, decisions and results |

**The application does not run a model while serving a request.** A prepared replay is sealed: its payments, scores, reasons and selections cannot be changed afterwards. This keeps each investigation linked to the exact model and inputs that produced it. The model loader accepts only files with the recorded hashes, and it refuses merchant, synthetic and Test Mode payments.

**Feature calculation.** Payments are processed in time order. All payments in one second are calculated from earlier history and are added to the history only afterwards. Training and replay use the same engine.

## 3. Review workflow

**Capacity allocation.** After a day closes, the allocator selects `floor(capacity × payments)` cases. It orders by score, then earlier time, then lower identifier. It reads no labels. The same function serves the model, the rules, the baselines and the demo.

```mermaid
sequenceDiagram
    actor R as Analyst
    participant W as Website
    participant A as API
    participant D as PostgreSQL
    R->>W: Open a selected payment
    W->>A: Read the case
    A->>D: Payment, score, reasons
    A-->>W: Evidence, without the outcome
    R->>W: Dismiss, investigate or escalate, with a reason
    W->>A: Save the decision, with a request key
    A->>D: Decision and audit record, in one transaction
    A-->>W: Receipt
    R->>W: Request the outcome
    W->>A: Reveal request
    A->>D: Check for a saved decision
    alt No decision
        A-->>W: Refused
    else Decision saved
        A->>D: Reveal and audit record
        A-->>W: Recorded outcome
    end
    R->>W: Finish the review
    W->>A: Complete, then read the debrief
    A-->>W: Found, unnecessary and missed
```

**Outcome protection.** Outcomes are stored in a separate table, and ordinary case responses do not contain them. The server, not the interface, enforces the order of decision and outcome.

**Completion.** A debrief is produced only when the period is complete and every payment is accounted for once.

## 4. Application layers

### 4.1 API

Routes validate requests and call services. Services hold the workflow and transactions, and repositories contain the SQL.

| Route group | Purpose | Contract |
|---|---|---|
| `/demo` | Practice sessions, cases, decisions, outcomes and debrief | [Demo API](DEMO_API.md) |
| `/replays`, `/cases` | Historical investigations | [Demo API](DEMO_API.md) |
| `/policies`, `/evaluations` | Capacity comparison, economics and research evidence | [Response examples](api/lab-examples.json), [refusals](api/LAB_REFUSALS.md) |
| `/webhooks/razorpay`, `/test-mode` | Signed event receipt and evidence | [Test Mode](RAZORPAY_TEST_MODE.md) |
| `/merchant` | Frozen merchant desk | [Merchant API](MERCHANT_API.md) |

### 4.2 Database

| Group | Main tables | Protection |
|---|---|---|
| Replay | `replay_runs`, `replay_transactions`, `score_records`, `case_recommendations`, `model_explanations` | Cannot be changed after sealing |
| Outcomes | `restricted_transaction_outcomes`, `outcome_reveals` | Separate from ordinary queries |
| Decisions | `analyst_decisions`, `audit_events`, `idempotency_requests` | One decision per case. Decisions and audit events cannot be edited |
| Demo sessions | `demo_sessions`, `demo_session_tokens`, `demo_runs` | Each visitor can read only their own run |
| Test Mode | `test_mode_receipts`, `test_mode_entity_states`, `test_mode_audit_events` | Separate from all model evidence |

Eleven numbered migrations create the schema.

### 4.3 Frontend

The React website provides the entry page, practice and historical workspace, debrief, Policy Lab and research pages, and the Test Mode evidence view. Pages load on demand. A shared design system supplies typography, colour and components, and animation respects the reduced-motion setting. Each page identifies the kind of data it displays.

## 5. Data separation

| Kind | Environment | Ranking | Supported statements |
|---|---|---|---|
| **Historical** | A computer with the private dataset files | A0, the trained baseline | Measured results on that dataset |
| **Synthetic** | Any computer | A published points formula | Behaviour of the workflow. No accuracy statement |
| **Razorpay Test Mode** | A computer with test credentials | None | Safe event handling. No accuracy statement |

- The demo uses its own database. In that configuration, merchant, sign-in, Test Mode, historical and documentation routes answer 404 before any database read.
- A database can hold historical or synthetic runs, never both. The schema enforces this.

## 6. Consistency and error recovery

| Situation | Behaviour |
|---|---|
| **Repeated request** | The request key and a hash of its content are stored with the response. An identical repeat returns the stored response. The same key with different content is refused |
| **Concurrent decisions** | The run and case are locked within the transaction. One decision is stored, and the other request receives a conflict |
| **Failure during a save** | The decision, audit record and request record are committed together or not at all |
| **Lost response** | The website reads the saved state before it offers another attempt |
| **Restart** | Runs, decisions and outcomes are read again from PostgreSQL. Verified in the [journey record](results/journeys/2026-12-29-journeys.md) |
| **Duplicate or late payment event** | An exact repeat returns the first receipt. An older event cannot move a payment's state backwards |
| **Inconsistent evidence** | A case, debrief or result file that does not pass its checks is refused or displayed as failed |

## 7. Guarantees and verification

| Guarantee | Mechanism | Test |
|---|---|---|
| No outcome before a decision | Server refusal and separate storage | [`test_decision_reveal_api`](../tests/test_decision_reveal_api.py) |
| No input uses later information | One engine in time order, with equal treatment of the same second | [`test_feature_timeline`](../tests/test_feature_timeline.py) |
| Equal capacity for every method | One allocator and one order for ties | [`test_review_policy`](../tests/test_review_policy.py) |
| Saved decisions are not modified | Database triggers on decisions, reveals and audit records | [`test_decision_reveal_api`](../tests/test_decision_reveal_api.py), [`test_synthetic_demo_database`](../tests/test_synthetic_demo_database.py) |
| Reasons correspond to the score | Twelve checks for each case | [`test_investigation`](../tests/test_investigation.py), [`test_investigation_binding`](../tests/test_investigation_binding.py) |
| Published results match the committed files | Hash comparison before each response | [`test_research_evidence`](../tests/test_research_evidence.py) |
| Unapproved models and data are refused | One strict loader with fixed hashes | [`test_model_loader`](../tests/test_model_loader.py) |
| The demo exposes only demo routes | Route isolation | [`test_hosted_demo_routes`](../tests/test_hosted_demo_routes.py) |

**Security measures.** Session cookies are HttpOnly and SameSite=Strict. Request sizes are limited, demo starts are limited by address, and webhook signatures are verified on the exact bytes received. Secrets are read from the environment and are not stored in the repository.

**Boundary of the integrity checks.** They detect errors and many modifications. A person with full database rights who changes several related records consistently could remain undetected.

## 8. Components outside the released workflow

These components are retained with their tests. They are not part of the released interface.

| Component | Status |
|---|---|
| **Merchant desk backend:** orders, live queue, decisions, reviewer sign-in | Implemented and tested without an interface, and frozen by decision D-028. One suspected defect is open: a released order appears to remain in its queue. It was found by code review and has not been reproduced (TB-7, [requirements register](REQUIREMENTS.md)) |
| **Refund sending** | Disabled. No request is sent |
| **AI case assistant** | Disabled. No model provider has been called |
| **N3** | Inactive, following the held-out evaluation |

## 9. Deployment boundaries

The demo runs on one computer with one command. It has not been hosted. When both database settings name the demo database, the API exposes only the demo, Policy Lab and research routes. Hosting would additionally require:

| Requirement | Reason |
|---|---|
| HTTPS, with the website and API on one address | The session cookie and the origin check depend on it |
| A proxy that removes `/api`, preserves the host name, limits request size and forwards the visitor's address reliably | Otherwise writes are refused, or all visitors share one limit |
| Static files from `npm run build`, with page addresses answered by `index.html` | The one-command start uses the development server |
| One API process and periodic renewal of the demo database | Address limits are held in memory, and saved decisions cannot be deleted |

The historical replay cannot be hosted because its data may not be redistributed. The merchant desk is not prepared for public access.
