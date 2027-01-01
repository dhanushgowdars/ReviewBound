# ReviewBound feature reference: the historical application at 23 December 2026

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](README.md).

**Scope.** This reference describes the features of the historical application as built on 23 December 2026, after task T1, with the code and tests behind each one. Later changes are marked with their dates. Since then the screens were redesigned, the final held-out evaluation was run, and the one-command synthetic demo was completed. Present state: [README](../README.md), [ML research summary](ML_RESEARCH_SUMMARY.md), [coverage register](FRONTEND_COVERAGE.md).

**Contents.** Section 1 summarises the product and its development result. Section 2 gives the system structure. Section 3 lists the main design guarantees with their tests. Section 4 describes each feature. Sections 5 to 7 cover evaluation boundaries, open work and test evidence at that date.

---

## 1. Product summary

**Problem.** A merchant receives thousands of payments a day and has people to check only a few. Reviewing the wrong payments wastes time and inconveniences good customers. Missing the right ones costs money.

**Solution.** ReviewBound:

1. scores every payment using only information from that moment or earlier;
2. when the day closes, places the highest-ranked 1% in a review queue;
3. shows the reviewer the evidence behind each case;
4. saves the reviewer's decision and written reason;
5. only then allows the recorded outcome to be revealed;
6. after the period ends, lists the fraud-labelled payments the queue did not select.

**Product boundary.** ReviewBound is a defensive review tool. It does not block payments, issue refunds, label a person as a fraudster, or take live payment actions.

**Track.** Razorpay AI Buildathon, Track 02, AI Risk Manager. The loss class is payments carrying the IEEE-CIS dataset fraud label.

### Development-validation result

Cohort: 39 complete days, 115,790 payments, 4,551 fraud-labelled. Review capacity: 1% per day.

| Approach | Reviewed | Labelled fraud found | False positives | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Amount rule | 1,143 | 65 | 1,078 | 5.7% | 1.4% |
| Logistic regression, best of 3 | 1,143 | 372 | 771 | 32.5% | 8.2% |
| Shallow decision tree, best of 4 | 1,143 | 384 | 759 | 33.6% | 8.4% |
| **LightGBM (selected)** | **1,143** | **542** | **601** | **47.4%** | **11.9%** |

- The 95% intervals for LightGBM are 42.7% to 52.2% for precision and 10.7% to 13.2% for recall.
- Recall at this capacity has a ceiling of about 25%, because 1,143 reviews cannot cover 4,551 fraud-labelled payments. The model finds 47.4% of what is possible.
- These are development results. The model was selected using this data. The final evaluation was run once, on 26 December 2026, on separate held-out days: [report](results/final-test/S5_REPORT.md).

---

## 2. System structure

```mermaid
flowchart TD
    A[IEEE-CIS transaction data] --> B[Dataset checks and hashes]
    B --> C[Point-in-time features]
    C --> D[Rules, logistic, trees, LightGBM]
    D --> E[Daily 1% review policy]
    E --> F[Sealed replay in PostgreSQL]
    F --> G[Investigations: decide, then reveal]
    G --> H[Run Summary and missed cases]
    D --> I[Frozen results file]
    I --> J[Policy Lab]
    K[Razorpay Test Mode webhooks] --> L[Separate receiver]
    L --> M[Evidence screen]
```

Razorpay events never enter the fraud model or its results. The two paths are unconnected in the product, as in the diagram.

| Layer | Technology | Code |
| --- | --- | --- |
| Data and model | Python, scikit-learn, LightGBM | `core/`, `pipeline/` |
| API | FastAPI, Pydantic | `api/` |
| Storage | PostgreSQL | `api/migrations/` |
| Website | React, TypeScript, Vite | `web/src/` |

Website component names in section 4 are those of 23 December 2026. Several were replaced when the screens were rebuilt.

---

## 3. Design guarantees

| # | Guarantee | Enforcement | Test |
| --- | --- | --- | --- |
| 3.1 | **Decision before outcome.** The reviewer commits to a decision before the outcome is available | The server refuses a reveal request until a decision is saved. Outcomes sit in a separate restricted table, and ordinary case responses never include them | `test_reveal_gate_validation_visibility_and_nonactive_replay`, `test_isolated_outcome_changes_cannot_change_ordinary_responses` |
| 3.2 | **Equal review capacity.** Rules and models receive the same number of daily places, so results compare like with like | All approaches use the same allocation function with the same tie-breaking | `test_rules_and_alternative_scores_use_same_allocator` |
| 3.3 | **No future information.** Adding later payments does not change an earlier payment's features | One feature engine processes payments in time order. Payments with the same timestamp all see the same earlier history. Training and replay both use this engine | `test_future_rows_cannot_change_an_earlier_vector`, `test_hand_worked_batch_equals_chronological_incremental_replay` |
| 3.4 | **Visible missed cases.** After a period is completed, the product lists fraud-labelled payments that never reached the queue | The list stays closed until every event has been played, the totals reconcile and the reviewer confirms the end. Completion cannot be undone | `test_completion_requires_confirmation_final_cursor_and_reconciliation` |
| 3.5 | **Measurements kept apart from assumptions.** Counts are measured. Review cost, customer friction and prevention rate are supplied by the user, and the result is labelled an estimate | Changing an assumption in Policy Lab, Scenarios changes the estimate and never the measured counts | `test_scenario_arithmetic_exposes_assumptions_and_terms` |
| 3.6 | **Permanent records.** Saved decisions, reveals and audit events cannot be edited | PostgreSQL triggers, in addition to application code. Each case stores the hashes of the data, features, model and policy that produced it | `test_sealed_snapshot_and_natural_order_are_immutable`, `test_one_immutable_decision_and_reveal_with_valid_content` |
| 3.7 | **Safe payment-event handling.** A late "authorized" message cannot overwrite a payment already "captured" | The state is updated only when the change does not move it backwards | `test_delayed_authorized_never_regresses_captured` |

---

## 4. Feature descriptions

### F1. Dataset checks

**Purpose:** establish exactly which data was used.

**Method**

1. Reads the transaction and identity files.
2. Records file hashes, row counts, missing values and label counts.
3. Joins identity data without dropping payments that have none.
4. Later steps stop if a source file's hash has changed.

**Facts:** 590,540 payments, 20,663 fraud-labelled (3.5%). Only 144,233 have identity data.

**Limits:** the data is masked, is not Indian merchant data, and its amounts are in US dollars. Identity data is used to analyse results, not as a model input.

**Code:** `scripts/inspect_dataset.py`. **Details:** `docs/DATA_INVENTORY.md`.

### F2. Point-in-time features

**Purpose:** describe each payment using only what was known at that time.

**Inputs:** 12 payment fields (amount, product code, `card1` to `card6`, two address codes, two email domains) and 4 history features:

- how many earlier payments share the same `card1` value
- their average amount
- how many earlier payments share the same `card1`, address and email domain
- their average amount

**Method**

1. Groups payments that share a timestamp.
2. Calculates features for the whole group from earlier history.
3. Adds the group to the history only after that.
4. Rejects late or repeated timestamps.

Missing values stay missing. They are never combined into one false "unknown customer".

**Limits:** the history groups are approximate, not verified customers. The `C`, `D`, `M` and `V` columns were not used at this date.

**Code:** `core/features.py`.

### F3. Amount rule

**Purpose:** a simple comparison that needs no machine learning.

**Method:** divides the payment amount by one plus the usual earlier amount, so a payment much larger than usual scores higher. Each score carries a readable reason.

**Limits:** it is a weak comparison. At 5.7% precision it is only slightly above the 3.9% fraud rate in the validation data. Logistic regression and the trees are the fairer comparison.

**Code:** `core/rules.py`.

### F4. Model comparison and selection

**Purpose:** retain a more complex model only when its measured gain justifies it.

**Method**

1. Splits data by time: 60% training, 20% validation, 20% final test.
2. Trains three logistic models and four shallow trees.
3. Tries 16 LightGBM settings, using only the later part of the training period to choose.
4. Retrains the chosen setting on all training data and freezes it.
5. Keeps LightGBM only if it beats every simpler model at the 1% capacity and passes the predefined acceptance criteria (D-008).

**Acceptance criteria:** the lower end of the precision interval must be at least 40%, and the upper end of the false-positive interval at most 6 per 1,000 payments. Both passed on development validation. The project owner set these limits after seeing validation results, so passing them there is not independent evidence. On the held-out days of 26 December 2026, neither trained model met either limit ([report](results/final-test/S5_REPORT.md)).

**Limits of the model:** the output is a ranking score, not a fraud probability, and it has not been calibrated. At a 5% capacity, the advantage over one logistic model is not conclusive.

**Code:** `pipeline/train_lightgbm.py`, `pipeline/select_policy.py`.

### F5. Daily review policy

**Purpose:** fill a limited queue consistently and repeatably.

**Method**

1. Waits for the day to close.
2. Calculates the places: 1% of that day's payments, rounded down.
3. Sorts by score, then time, then transaction ID.
4. Fills the places and stores each case's rank and reason.

A partial day is rejected.

**Limits:** the policy works at the end of the day, so it does not stop a payment as it happens. It ranks by score only and does not consider the amount at stake.

**Code:** `core/review_policy.py`.

### F6. Evaluation

**Purpose:** report results with their uncertainty.

**Measures:** precision, recall, false positives per 1,000 payments, the best possible result at each capacity, results on earlier time windows, results with groups of features removed, and results with and without identity data.

**Uncertainty:** whole days are resampled 2,000 times. Every model is compared on the same sampled days.

**Protection:** the code filters eligible payments before reading labels, and refuses access to final-test labels.

**Observed limitations:** recall is 17.0% where identity data exists and 5.7% where it does not. Removing the card fields lowers average precision by about 18% to 26%.

**Code:** `pipeline/metrics.py`, `pipeline/bootstrap.py`, `pipeline/cohort.py`.

### F7. Final evaluation report

**Status on 23 December 2026: not run.** Days 142 to 181, with 112,780 payments, were reserved for one final run, because Track 02 asks for results on a held-out test set.

**Completed on 26 December 2026:** the evaluation was run once and then closed. [Report](results/final-test/S5_REPORT.md).

### F8. Investigations

**Purpose:** let a reviewer work through past payments as if they were live.

**Method**

1. A replay is prepared, checked and sealed. It cannot be changed afterwards.
2. The reviewer opens it by its ID.
3. Playback moves forward one event at a time, and the position is saved.
4. A day's cases appear only when that whole day has been played.
5. The reviewer opens a case and sees its facts, missing fields, rank and reason for selection.

**Model reasons:** each case shows which inputs raised or lowered its score, with their real values. The full set adds up to the model's raw score, and the software rejects it if it does not. These are associations, not causes.

**Prepared replays:** with the private data present, `python scripts/local_app.py import-historical` copies two replays and `python scripts/local_app.py run` prints their IDs. The originals are not changed. The active replay has 62 cases, all with model reasons, of which 31 are released and 3 decided. The completed replay has 62 explained cases, 3 decisions, 3 reveals and 160 missed cases. `import-historical --replace` restores the starting state and discards decisions saved in the copies.

**Limits:** there is no list of available replays, and playback has no "next day" control.

**Code:** `api/services/case_queries.py`, `core/explanations.py`, `web/src/components/CasePanel.tsx`.

### F9. Decisions, reveal and audit

**Purpose:** keep a dependable record of each decision and the evidence it was based on.

**Method**

1. The reviewer chooses **Dismiss**, **Investigate** or **Escalate** and must write a reason.
2. The decision and its audit record are saved together. If one fails, neither is kept.
3. Each case allows one decision, and it cannot be edited.
4. Reveal then shows the recorded outcome and creates its own audit record.

**Lost connection:** the browser checks whether the decision was saved, or safely repeats the exact same request. A repeat cannot create a second decision.

**Simultaneous submissions:** one succeeds and the other receives a conflict.

**Limits:** there is no login, so the audit trail does not identify individual people.

**Code:** `api/services/case_workflow.py`.

### F9b. Run Summary and missed cases

**Run Summary** shows cases released, decisions saved, outcomes revealed and playback progress. It is read-only and contains no fraud results.

**Missed cases** opens only after the period is completed. It lists fraud-labelled payments that were not selected.

**Limits:** neither screen scores the reviewer's own decisions against the outcomes.

**Code:** `api/services/period_completion.py`, `web/src/components/RunSummary.tsx`, `web/src/components/MissedCases.tsx`.

### F10. Policy Lab

**Purpose:** support the choice of a review capacity and show its cost.

| Tab | Content |
| --- | --- |
| Summary | Model against amount rule at 1% |
| Evaluation details | Results at 0.5%, 1%, 2% and 5%, with uncertainty |
| Scenarios | Cost estimate from the user's own assumptions |
| Methodology | Data, limits and file hashes |

**Formula**

> estimate = prevention rate × amount on fraud found − cost per review × reviews − friction × false positives

**Example with the default assumptions** (25% prevented, $10 per review, $2 per false positive):

| Capacity | LightGBM estimate | Amount rule estimate |
| --- | ---: | ---: |
| 0.5% | $8,279 | −$4,231 |
| **1%** | **$13,956** | −$3,795 |
| 2% | $9,643 | −$4,128 |
| 5% | −$5,180 | −$15,860 |

Under these assumptions, 1% gives the highest estimate of the four capacities. The model breaks even at 1% if reviews prevent about 12% of the fraud amount they find. The figures are hypothetical: dataset US dollars and illustrative assumptions, not observed savings.

**Protection:** the results file is checked every time it is used. If it or the related code has changed, the page shows an error instead of unverified numbers.

**Limits:** the screen compares only LightGBM and the amount rule. The results file is not in Git, so at this date the page did not load from a fresh clone. Since part 5.4 (29 December 2026) the public Policy Lab reads a committed result instead.

**Code:** `api/services/policy_lab.py`, `web/src/components/PolicyLab.tsx`.

### F11. Razorpay Test Mode evidence

**Purpose:** demonstrate correct handling of Razorpay Test Mode payment events, separately from fraud results.

**Method**

1. A separate receiver application accepts webhooks.
2. It checks the signature against the exact bytes received, before saving anything.
3. It saves each event once. An exact repeat returns the first receipt. A changed repeat is rejected.
4. A separate step asks Razorpay for the payment's current state, using a read-only request.
5. It checks that the ID, order, amount and currency match.
6. It updates the state only if that does not move it backwards.
7. The Evidence screen shows receipts, a timeline and reviewer notes.

**Failure handling:** temporary problems are retried, up to five attempts. A crashed worker's claim expires after 60 seconds so another can continue. Mismatched data stops permanently.

**Safety:** only `rzp_test_` keys are accepted. At this date the code could not create, capture or refund a payment.

**Evidence:** one 100-paise Test Mode payment produced signed "authorized" and "captured" events.

**Limits:** a failed payment delivered by Razorpay has not been demonstrated, only tested automatically. The database that held the delivered receipts was temporary and no longer exists, so the live Evidence screen needs a new test payment. Screenshots remain.

**Code:** `api/webhook_app.py`, `api/services/test_mode.py`, `api/providers/razorpay.py`.

### Synthetic demo data

**Purpose:** store an invented day of 200 payments, so the review workflow can be shown without the private dataset.

**Method:** a published points formula scores each payment, and the same daily selector picks the top 1%, which is two cases. Three labels are placed at ranks 1, 3 and 11 by design. Every API response says `synthetic`.

**Limits:** the demo illustrates a fixed review capacity and is not evidence about any model. The "Start demo" screen (T2c) was not built on 23 December 2026. It was completed later.

**Visitor sessions (T2b, API only at this date):** each visitor gets a private run through a protected cookie, with no login. Refreshing, double-clicking or restarting the app keeps the same run. A visitor cannot see another's work. A run completes only after both decisions and both reveals, and starting again keeps the finished run. Contracts and limits are in [DEMO_API.md](DEMO_API.md).

**Code and details:** `pipeline/demo_fixture.py`, `core/demo_scorer.py`, `pipeline/prepare_demo.py`, [SYNTHETIC_DEMO.md](SYNTHETIC_DEMO.md).

### Optional features not built

| ID | Feature |
| --- | --- |
| F12 | Fraud-group explorer on synthetic data |
| F13 | Warning when data changes over time |
| F14 | AI-written case summary |

---

## 5. Evaluation boundaries

- **Human decision.** At the 1% capacity about half of the selected payments are not fraud-labelled, so a person decides each case and nothing is blocked automatically.
- **Role of machine learning.** The LightGBM model ranks the queue. No language model is part of the product at this date.
- **Transfer to other merchants.** Performance on Indian merchants' payments has not been established. It would require retraining and testing on Razorpay's own data.

---

## 6. Open work on 23 December 2026

Most of these items were completed later. Present scope and limitations are in the [README](../README.md).

| Gap | Impact | Priority |
| --- | --- | --- |
| Final held-out test not run | Track 02 asks for it | Must |
| No one-click demo | A visitor has no replay ID. The data and sessions were ready; the screen was not | Must |
| Policy Lab does not load from a fresh clone | Others cannot run it fully | Must |
| N3, the stronger candidate on development data, is not in the product | It found 599 labelled frauds against 542 in [one locked check](research/m4-model-selection/M4B_REPORT.md) and was approved for integration (D-012), but the app still used A0. It needed the B1 work and a separate approval. Background: [research journey](AI_RESEARCH_JOURNEY.md). After the held-out evaluation N3 was not adopted | Should, before the final test |
| Best simple model missing from Policy Lab | The screen does not show the strongest simple comparison (384 found) | Should |
| CI written but not yet run on GitHub | It needs a push | Should |
| No licence | Others have no permission to reuse the code | Should, owner decision |
| Interface defects on phones and completed runs | Listed in [the T1 audit](research/2026-12-23-t1-frontend-audit.md) | Must |
| No "next day" playback | The small replay has 6,267 events | Should |

---

## 7. Test evidence

Run on 23 December 2026, during T2b:

- 258 backend tests passed with no skips, on real PostgreSQL databases. 62 of them cover the synthetic demo and its sessions.
- In a clean Linux container without private files, 239 of the 258 passed and 19 skipped, because each names a missing private file. No demo test skipped.
- 63 website tests, type check and production build passed.
- 3 browser tests passed for Policy Lab and Evidence with prepared responses.
- 6 browser tests passed with real saved data: three decisions and reveals, completion, and recovery after restarting the API and website.

CI had not run on GitHub at that date. It has run on every change since 25 December 2026.
