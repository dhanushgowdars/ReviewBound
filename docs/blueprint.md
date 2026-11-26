# ChargeShield: Final Blueprint (Track 02, AI Risk Manager)

*Razorpay AI Buildathon · Final plan v2 · 26 Nov 2026 · "ChargeShield" is a working name. This version merges the earlier Claude and ChatGPT plans.*

## 1. The project in one paragraph

ChargeShield is a **defense-only review-queue tool** for online merchants, backed by a **measured fraud model**. A merchant can investigate only a limited share of orders each day. ChargeShield ranks transactions, fills a capped review queue, shows the reviewer the evidence available at that moment, records the reviewer's decision, and only then reveals the dataset's fraud label. The model is compared against simple rules on later, untouched time periods at the **same review capacity**, with false-positive cost reported honestly.

The one loss class is **transactions carrying the IEEE-CIS fraud label**. The competition host derives that label from reported chargebacks and linked cards, accounts or email addresses, so the honest claim is "predicts the dataset's fraud label", not "predicts every confirmed chargeback".

The pitch to a panel: *"Not just a fraud score. A review queue under a real capacity limit, judged on the future, where every mistake is visible."*

## 2. What changed from both drafts

The final plan keeps the strongest ideas from each draft and drops claims the data cannot support.

| Topic | Final decision | Came from |
| --- | --- | --- |
| Product | A capped review queue with human decisions, not auto-block or forced step-up | ChatGPT plan; my four-action policy is dropped because step-up and refund effects cannot be measured from this data |
| Costs | Measured counts, plus clearly separate scenario estimates | Both; my invented step-up and drop-off parameters are removed |
| Currency | Amounts shown as dataset USD, never as rupees | ChatGPT plan |
| Masked fields | Card, address and email-domain fields are attributes, not verified IDs; ring graphs only on separate synthetic data | ChatGPT plan |
| Feature engine | One incremental engine; replayed features must equal batch features | My draft |
| Evaluation | Temporal split, rolling windows, bootstrap CIs, ablation ladder | Both |
| Demo | Decision-time replay with hidden labels and an outcome reveal | ChatGPT plan |
| Razorpay | Test Mode adapter in a separate view, no detection claims, out-of-order events handled | ChatGPT plan; my "score on webhook, then hold" flow is dropped |
| Stack | Python, FastAPI, PostgreSQL, React with Vite; Redis, MLflow, GNN and shadow mode deferred | Mixed |
| LLM copilot | Optional, grounded, never decides | My draft |
| Timeline | 8 to 10 weeks instead of 4 | ChatGPT estimate; mine was too optimistic |

## 3. What the reviewer does, and what makes it distinct

The reviewer works through a historical replay as if it were happening live:

1. Transactions arrive in time order for one replay period.
2. Each replay day the engine ranks them and fills the review queue up to the day's capacity.
3. The reviewer opens a case and sees the transaction details, risk score, model version, the strongest signals with their actual values, the fields that are missing, and why the case made the queue.
4. The reviewer records **dismiss**, **investigate** or **escalate**, with a written reason.
5. Only then can the reviewer press **Reveal outcome** to see the dataset label: true positive, false positive, or, for unreviewed rows, a missed case.

The app never shows the label before the decision. It never calls anyone a fraudster, blocks a card payment, forces OTP or issues a refund.

Five things set it apart:

1. **Hidden-label replay.** The panel watches a decision made before its outcome is known.
2. **Equal review capacity.** Rules and the model compete for the same limited queue slots.
3. **Visible mistakes.** The demo deliberately shows one missed fraud case and one unnecessary review.
4. **Evidence versus assumption.** Measured counts, scenario estimates and Test Mode events are labeled separately everywhere.
5. **Reproducible audit.** Every recommendation records the data, features, model, policy and time that produced it, and replayed features are tested to equal batch features.

## 4. Scope

F1 to F7 are the measured core and cannot be cut. F8 to F11 make it a product. Everything else is optional.

**Must have: the measured core**

| ID | Feature | Done when |
| --- | --- | --- |
| F1 | Dataset intake | Row counts, join results, missing fields, time range and file hashes are recorded in a manifest |
| F2 | Point-in-time feature engine | A test proves future rows and labels cannot change a current score; replay features equal batch features |
| F3 | Rules baseline | Evaluated at exactly the same review capacity as the model |
| F4 | Model ladder | Logistic regression and, if justified, LightGBM, reproducibly trained; calibration assessed |
| F5 | Frozen review policy | Capacity is enforced and every selected case has an auditable reason |
| F6 | Evaluation harness | Temporal split, rolling windows, bootstrap confidence intervals, metrics checked against a hand-computed example |
| F7 | Evaluation report | A fresh run reproduces every published table and chart, including failure analysis |

**Should have: the product**

| ID | Feature | Done when |
| --- | --- | --- |
| F8 | Decision-time replay and case detail | Labels stay hidden until the reviewer decides; reasons show actual feature values |
| F9 | Reviewer decisions and audit log | A decision keeps the model and policy versions that produced the recommendation |
| F10 | Policy lab | Capacity and assumption changes update scenario estimates, kept visibly apart from measured results |
| F11 | Razorpay Test Mode adapter | Duplicate, invalid-signature, delayed and out-of-order events are handled correctly |

**Could have: only if ahead of schedule**

| ID | Feature | Note |
| --- | --- | --- |
| F12 | Synthetic group-investigation demo | Seeded data with explicit identities and a ring explorer; shown under "Synthetic demonstration", never mixed into the benchmark |
| F13 | Drift panel | PSI per feature across replay periods |
| F14 | Grounded LLM case summary | Optional, with a faithfulness check (section 11) |

**Non-goals:** auto-blocking, forced step-up, refunds, multi-merchant tenancy, authentication or billing, real card data, graph neural networks, shadow-mode challengers, Kafka, and anything that probes or evades a real fraud system.

## 5. Data and evaluation protocol

The benchmark is the IEEE-CIS Fraud Detection data from Kaggle. Everything below is designed so the reported numbers cannot be inflated by leakage.

### 5.1 Source and meaning of the label

- Use the labeled training transaction file (target `isFraud`) and join the identity file on `TransactionID` where a matching row exists; only a minority of transactions have one, so missing identity stays missing.
- `TransactionDT` is a seconds offset from an undisclosed reference time, so screens show **relative days**, never invented calendar dates.
- The competition's own test file has no labels available to you, so the final holdout is the last slice of the labeled training data.
- Per the competition host, positives come from reported chargebacks plus transactions linked to affected cards, accounts or emails, and amounts were converted to USD. Say "dataset fraud label" and show amounts as dataset USD.
- Accept the competition rules before downloading. Keep raw data out of the public repo; commit scripts that fetch it.

### 5.2 Fields and how to treat them

| Group | Examples | Rule |
| --- | --- | --- |
| Transaction | `TransactionAmt`, `ProductCD`, relative time | Use only what would exist at scoring time |
| Card attributes | Masked `card1` to `card6` | Attributes, not verified unique card IDs |
| Context | Address codes, purchaser and recipient email domains | A domain is not a customer identity |
| Device | `DeviceType`, `DeviceInfo` | Missing remains missing |
| Masked blocks | The many anonymous columns | Never invent human meanings for them |
| Derived history | Past counts and amount comparisons over a proxy grouping | Strictly from earlier rows; see 5.4 |

### 5.3 Split

- Sort labeled rows by `TransactionDT`, then cut contiguous train, validation and final-test periods of roughly 60%, 20% and 20%. Record the actual boundaries and counts after inspecting the data.
- Fit every preprocessing step on training only. Choose models, features and review capacity on validation. Touch the final test **once**, on frozen choices.
- During development, try earlier rolling time windows to check stability.

### 5.4 Leakage guards

- Features for a transaction at time *t* use only rows before *t*, with ties handled explicitly, and no labels at all.
- History features grouped on combinations such as `card1`, `addr1` and an email domain are **proxy keys, not verified identities**, and may partly echo how the host propagated labels to linked accounts. Report results with and without them.
- Delayed labels: the file has final labels but no report dates. You can run a **declared delay simulation** but cannot claim real reporting dates. Check that a conservative delay leaves enough training history before promising a retraining experiment.

### 5.5 Review capacity needs care

By my rough arithmetic from the competition's published size (about 590,000 labeled transactions over about six months, roughly 3% to 4% fraud), the stream holds around 3,000 transactions and 100 or more fraud-labeled ones per day. Verify this on your copy. A fixed cap of 20 reviews per day would then limit recall to roughly 15% to 20% before any model quality matters.

So define capacity as a **share of daily volume** (for example 0.5%, 1%, 2% and 5%), pick the operating point on validation, and use a small fixed number only as an illustrative demo setting.

### 5.6 Optional synthetic data

If you build F12, generate seeded transactions with explicit identities and known rings. Report them under "Synthetic demonstration" and never in the IEEE-CIS tables. The generator exists only to create labeled evaluation data; it must not search for ways to evade detection.

## 6. Models, review policy and cost scenarios

Every stage below is evaluated at the same review capacity. A more complex model stays only if validation results and error analysis justify it.

### 6.1 Model ladder

| Stage | Model | Question it answers |
| --- | --- | --- |
| 0 | Hand-written rules on amount, context and past-activity counts | What can we do without ML? |
| 1 | Logistic regression | Do basic learned patterns beat the rules? |
| 2 | LightGBM, if justified | Does a stronger tabular model improve the chosen review metric beyond its confidence interval? |
| 3 | Calibration, only if useful | Can the output be shown as a probability? |

The feature builder, encoders, missing-value handling, model and any calibrator are versioned together as one artifact. Fit on training data; transform validation and test with the frozen pipeline.

### 6.2 Reasons shown to the reviewer

For logistic regression, use coefficients times feature values. For LightGBM, use SHAP values, reduced to the top three to five signals, each shown with its actual value. Always show which fields were missing.

### 6.3 Calibration

Test calibration with a reliability plot and the Brier score, fitting any calibrator on earlier validation data only. If it does not hold up, the interface says **risk score**, not "fraud probability".

### 6.4 Review allocation

Each replay day, rank transactions by score, take the top share allowed by the day's capacity, and break ties deterministically. Store the queue position, the reason and the policy version with each case.

### 6.5 Cost scenarios

The policy lab separates two kinds of numbers:

| Measured from held-out data | Based on stated assumptions |
| --- | --- |
| Cases reviewed, fraud-labeled cases found, false positives, missed fraud, associated transaction amounts | Analyst cost per review, friction from holding a legitimate order, the fraction of fraud loss a review could prevent |

The scenario formula is: assumed prevented loss on found fraud, minus review cost, minus friction on false positives. It is an estimate, never "money saved", because the data cannot show whether a review would have prevented a real chargeback.

## 7. Architecture

The application has four boundaries: an offline pipeline, a decision engine, the product API with its database, and a separate Test Mode adapter.

```
 Permitted dataset
      |
      v
 Intake (F1) --> Feature engine (F2) --> Rules + models (F3, F4)
                  in time order               |
                      |                       v
                      |                Review policy (F5)
                      v                       |
        Frozen run artifacts: splits,         |
        features, models, predictions,        |
        manifest                              |
           |                 |                |
           v                 v                v
   Evaluation harness   Decision engine --> FastAPI product API --> PostgreSQL
   (F6) --> report (F7)  (replay, cases)      (F8, F9, F10)         cases, decisions,
                                                   |                audit events
                                                   v
                                            React console

 Razorpay Test Mode --> signed webhooks --> Test Mode adapter (F11)
                                            --> separate integration view
```

**Key design rule:** the feature engine is one package that processes events in time order. Training, replay and any later live use all call it, and a test asserts that its incremental output equals the batch output. This removes training-serving skew by construction.

Other rules:

- Training and the final test run are **offline commands**, never buttons in the reviewer interface.
- A reviewer's decision never overwrites the historical `isFraud` label; model output, analyst judgment and dataset outcome are three separate records.
- Test Mode events never feed the benchmark model, because a test payment has no real fraud outcome and its fields do not match the benchmark's.

## 8. Tech stack

Chosen on merit for this scope. Anything marked optional is added only after the measured core works.

| Component | Choice | Job |
| --- | --- | --- |
| Language | Python 3.12 | Pipeline, models and service in one language |
| Data | Polars and DuckDB, Parquet files | Fast intake, joins and feature work on 500k+ rows |
| Models | scikit-learn, LightGBM if validation supports it, SHAP | Baselines, stronger tabular model, reviewer-facing reasons |
| Run records | Versioned manifests (JSON) plus Parquet artifacts | Frozen splits, predictions, models and settings, reproducible without publishing raw data |
| Experiment tracking | MLflow (optional) | Convenience only; the manifests stay the source of truth |
| API | FastAPI and Pydantic v2 | Replay, cases, policy scenarios, evaluation results, Test Mode adapter |
| Database | PostgreSQL | Cases, recommendations, decisions, versions, audit events |
| Frontend | React, TypeScript and Vite, Tailwind, shadcn/ui, Recharts | Investigator application without server rendering needs |
| Graph (optional, F12) | NetworkX or igraph with Cytoscape.js | Ring explorer on synthetic data only |
| Local run | Docker Compose | Start API, database and app consistently |
| Quality | pytest, frontend tests, Ruff, mypy, GitHub Actions CI | Guard the feature timeline, metrics, API and interface |

Deferred on purpose: Redis, Kafka, graph neural networks and shadow-mode challengers. Mention them in the README as the production path.

## 9. API and data model

**Endpoints**

| Method and path | Output |
| --- | --- |
| `POST /replays` | Starts a replay from an existing evaluation run |
| `GET /replays/{id}/events` | The next permitted transactions and recommendations |
| `GET /cases` | Paginated review queue |
| `GET /cases/{id}` | Evidence, recommendation, versions and decision history |
| `POST /cases/{id}/decisions` | Records a human action and reason |
| `POST /cases/{id}/reveal` | Returns the dataset label, only after a decision exists |
| `POST /policies/simulate` | Scenario estimates for explicit assumptions |
| `GET /evaluations/{run_id}` | Frozen measured results and limitations |
| `POST /webhooks/razorpay` | Test Mode only: verified, deduplicated event ingestion |

**Tables**

| Table | Important fields |
| --- | --- |
| `transactions` | Internal ID, source dataset, source transaction ID, relative event time, allowed display fields |
| `scores` | Transaction ID, score, feature schema version, model version, scoring time |
| `policy_versions` | Policy ID, capacity rule, validation-selected settings |
| `case_recommendations` | Transaction ID, score ID, policy ID, queue position, reason, creation time |
| `analyst_decisions` | Case ID, action, written reason, timestamp |
| `evaluation_runs` | Dataset version, split boundaries, model and policy versions, metrics artifact location |
| `audit_events` | Actor, action, referenced record, timestamp, change summary |
| `webhook_events` | Unique Razorpay event ID, verification result, event type, processing state |

Training and the final test run are not endpoints.

## 10. Console screens

It should look like an investigation tool, not a generic KPI dashboard.

| Screen | What it shows |
| --- | --- |
| A. Decision-time replay | Left: chronological transaction stream and the day's remaining capacity. Right: the selected transaction, score, available evidence, missing fields and recommendation. **Reveal outcome** appears only after a decision is recorded. A permanent label reads "IEEE-CIS historical replay". |
| B. Case detail | Model reasons with actual values, an evidence timeline, reviewer notes and decision history. Keeps three things distinct: model recommendation, analyst decision and eventual dataset label. |
| C. Policy lab | Rules versus the chosen model as capacity changes: share of reviewed cases carrying the fraud label, fraud-labeled cases missed, legitimate orders reviewed, and scenario cost estimates, each tagged measured or assumed. |
| D. Evaluation | Dataset and split description, rules-versus-model table, precision-recall curve, calibration result, missing-data analysis and selected failures. Every chart states its data period and sample size. |
| E. Test Mode | Razorpay test orders and verified payment events, kept apart from the benchmark (section 11). |
| F. Synthetic ring demo (optional) | Local subgraph around a case, labeled "Synthetic demonstration". |

Design rule: every number on screen traces to a stored decision or an evaluation artifact. No decorative metrics.

## 11. Razorpay Test Mode adapter and optional copilot

**Test Mode adapter (F11).** This demonstrates payment-event handling. It makes no detection claims.

1. Create or receive a Razorpay **test** order or payment through a supported integration.
2. Receive the webhook and verify its signature against the **raw request body**.
3. Deduplicate by event ID.
4. Check the current payment or order state when needed.
5. Show the verified state and a merchant-review status in screen E.

Razorpay's docs say webhooks can arrive out of order, and an `authorized` event can arrive after the payment is already `captured`. So a webhook is not a guaranteed chance to decide before capture, and the build must never rewrite verified payment truth because of arrival order. Verify manual-capture and webhook behavior in the current Razorpay docs before building. Do not show a benchmark-derived score for a test payment, because its input fields do not match the benchmark.

**Grounded LLM case summary (optional, F14).**

- Input: a structured evidence object only (transaction facts, top signals with values, missing fields, queue reason).
- Output: a short summary and an analyst checklist in a fixed JSON schema.
- Guardrails: it cannot change the recommendation; the schema is validated; an automatic check confirms every number and ID in the summary exists in the evidence; failures fall back to a template.
- Report the check's pass rate and a manual review of 30 to 50 summaries.
- The core product must work with this layer switched off.

## 12. Safety, compliance and limitations

- **Defense-only.** No attacker tooling, evasion search or probing of real systems. Robustness is shown through time-based windows, not attack simulation.
- **No real card data.** Public benchmark, optional seeded synthetic data and Test Mode only. Secrets stay in environment variables.
- **Human in the loop.** The tool recommends review; a person decides, and the decision is logged.
- **Audit trail.** Every recommendation stores its inputs, reasons, versions and timestamps.
- **Dataset terms.** Accept the competition rules, cite the dataset, and keep raw files out of the public repo.
- **Limitations to state in the README:** the benchmark is not Indian production data; amounts are dataset USD; many features are masked; the label is chargeback-derived with account linkage; cost figures are assumptions; Test Mode has no real fraud; and replayed analyst decisions do not change the historical outcome.

## 13. Testing and the evaluation report

**Behavioral tests that must pass in CI**

- **Future-leak:** append transactions after time *t* and confirm features and score at *t* do not change.
- **Label-leak:** change future fraud labels and confirm earlier scores do not change.
- **Split:** no overlap between train, validation and test; transforms fit only on permitted earlier data.
- **Replay equals batch:** incremental feature output matches batch output for the same events.
- **Capacity:** a daily limit is never exceeded.
- **Metrics:** a small known confusion matrix is checked by hand against the report code.
- **Reveal gate:** the dataset label cannot appear in a case before a decision is recorded.
- **Audit:** a recorded decision keeps its model and policy versions.
- **Webhooks:** invalid signatures are rejected, duplicate event IDs create no duplicate action, and arrival order never rewrites verified payment state.

**What the final report shows**

1. Test size, fraud-label prevalence and the actual split boundaries.
2. Rules versus each model at the same review capacities, with 95% bootstrap confidence intervals.
3. Precision and recall at the frozen policy, plus the confusion matrix.
4. Precision-recall AUC, and false positives per 1,000 transactions.
5. Fraud-labeled cases found in the daily review queue.
6. The ablation with and without proxy-key history features.
7. Stability across earlier rolling windows.
8. Calibration plot and Brier score, or a statement that calibration failed.
9. Performance on rows with and without joined identity data.
10. A table of the costliest false positives and false negatives, and what they teach.

Expect lower numbers than Kaggle leaderboards, which benefit from random splits and identifier tricks. A time-based split is the honest setting; say so in the report.

## 14. Repo layout

```
chargeshield/
  README.md         # pitch, architecture, results, limitations
  docs/             # blueprint, cost assumptions, evaluation report, diagrams
  data/             # gitignored raw data; scripts that fetch it
  core/             # feature engine, rules baseline, review policy
  pipeline/         # intake, split, train, calibrate, evaluate, manifests
  api/              # FastAPI app, replay, cases, Test Mode adapter
  web/              # React console
  synth/            # optional seeded synthetic generator (F12)
  tests/            # leakage, replay-equals-batch, capacity, reveal gate, webhooks
  docker-compose.yml
  .github/workflows/ci.yml
```

The single most valuable test: **replay features must equal batch features** for the same event stream.

## 15. Build plan

Budget about **160 to 220 focused hours**, roughly 8 to 10 weeks at 20 hours a week. I don't know your deadline, so adjust the weeks, but keep the order and the gates.

Working rules: write the contract first (data fields, split, metrics, policy), build thin vertical slices that end in something demoable, and give any coding assistant one phase at a time with tests that must pass. Review each generated change against the written spec.

| Phase | Window | Deliverable | Gate to pass before moving on |
| --- | --- | --- | --- |
| 0. Feasibility | Week 1 | Dataset access and rules accepted, field inventory, split boundaries chosen, Razorpay Test Mode path checked | Usable, permitted labeled data and a written feature contract exist |
| 1. Evidence core | Weeks 2-3 | F1, F2, F3, F6: intake, leakage-safe feature engine, rules and logistic baselines, first honest metrics | Future-leak and replay-equals-batch tests pass |
| 2. Decision core | Weeks 4-5 | F4, F5: LightGBM if justified, calibration assessment, capacity policy, cost assumptions | Model beats rules at equal capacity, or you report that it does not |
| 3. Product slice | Weeks 6-7 | F8, F9: a transaction replays, enters a case, a reviewer acts, the audit log records it | Reveal gate and audit tests pass |
| 4. Differentiation | Week 8 | F10 policy lab and F11 Test Mode adapter | Webhook tests pass |
| 5. Final proof | Weeks 9-10 | F7: frozen test evaluation, error analysis, fresh-clone run, README, architecture diagram, five-minute video | A stranger reproduces the metrics from the README |

**If behind, cut in this order:** F14, F13, F12, then the Test Mode adapter (replace with a short written design note). **Never cut** F1 to F7, because the measured core is the submission.

If the Phase 0 gate fails, stop and revisit the evidence plan openly instead of polishing the interface.

## 16. Submission package and definition of done

Razorpay asks for a public repo, a five-minute pitch video and the architecture.

- **Repo:** the README opens on the problem, shows one architecture diagram and the headline results table, and ends with honest limitations.
- **Video (5 minutes):**
  1. 0:00-0:40, the problem: more risky orders than reviewers can check, and the cost of reviewing the wrong ones.
  2. 0:40-1:30, architecture and the replay-equals-batch idea.
  3. 1:30-3:00, live replay: one correct detection, one missed case, one unnecessary review, outcomes revealed after each decision.
  4. 3:00-4:00, results on the untouched later period: rules versus model at equal capacity, with confidence intervals.
  5. 4:00-4:40, policy lab: change capacity and assumptions, with measured and assumed numbers visibly separate.
  6. 4:40-5:00, limitations, plus what you would do with Razorpay's real data.
- **Finished means:** someone can clone the repo, follow the setup, obtain the data under its rules, reproduce the metrics, run a replay, inspect a case, record a decision, and tell exactly which results came from the benchmark and which from Test Mode.

The model provides evidence, the product makes the review process usable, and the evaluation proves what worked and what did not.

## 17. Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Scope creep, with ReclaimRail still unfinished | Fixed phases and gates; the cut order in section 15; build only F1 to F7 before touching extras |
| Dataset is masked, US-flavoured and USD-denominated | State it plainly in the README and on every evaluation chart |
| Leakage inflates metrics | Leakage tests in CI, temporal splits only, proxy-key ablation |
| Capacity of 20 per day caps recall | Define capacity as a share of daily volume; keep small fixed numbers for demos only |
| Cost figures look like measured savings | Separate measured and assumed columns everywhere; never say "money saved" |
| Label meaning overstated | Say "dataset fraud label", not "confirmed chargeback" |
| Razorpay webhook behavior differs from assumptions | Verify current docs in Phase 0; handle out-of-order events; no detection claims |
| Looks like "just a Kaggle model" | Lead with hidden-label replay, equal-capacity comparison, visible mistakes and the audit trail |
| LLM or API instability | The copilot is optional and falls back to a template |

## 18. What you will learn

The project teaches the concepts a Razorpay panel is likely to probe: time-based evaluation and leakage, point-in-time feature engineering, review-capacity metrics, calibration, model explanations with SHAP, honest cost modeling that separates measurement from assumption, human-in-the-loop audit design, webhook security and idempotency, and reproducible experiment artifacts. Optional extras add entity graphs, drift detection and grounded LLM evaluation.
