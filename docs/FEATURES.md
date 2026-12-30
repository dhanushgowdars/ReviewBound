# ReviewBound: features, how they work, and what stands out

> **Older document, kept as the record of 23 December 2026.** The screens were redesigned since, the final test was run (N3 failed both limits), and the one-click demo is live. For the present state read the [README](../README.md), the [ML research summary](ML_RESEARCH_SUMMARY.md) and the [coverage register](FRONTEND_COVERAGE.md).

**Status:** draft for owner review, 23 December 2026. Updated after T1.

**How to read it:** Section 1 is the short version. Section 3 lists the standout features. Section 4 explains every feature. Section 7 lists what is not finished.

---

## 1. The project in one minute

**Problem.** A merchant gets thousands of payments a day but has people to check only a few. Checking the wrong ones wastes time and annoys good customers. Missing the right ones costs money.

**What ReviewBound does.**

1. Scores every payment using only information from that moment or earlier.
2. When the day closes, puts the riskiest 1% into a review queue.
3. Shows the reviewer the evidence behind each case.
4. Saves the reviewer's decision and written reason.
5. Only then allows the true recorded outcome to be revealed.
6. After the period ends, shows the fraud cases the queue missed.

**What it never does.** It does not block payments, issue refunds, call anyone a fraudster, or take live payment actions. It is a defensive review tool.

**Track.** Razorpay AI Buildathon, Track 02, AI Risk Manager. The loss class is payments carrying the IEEE-CIS dataset fraud label.

### Main result so far

Development-validation data: 39 complete days, 115,790 payments, 4,551 fraud-labelled. Review budget: 1% per day.

| Approach | Reviewed | Fraud found | False alarms | Precision | Recall |
| --- | ---: | ---: | ---: | ---: | ---: |
| Amount rule | 1,143 | 65 | 1,078 | 5.7% | 1.4% |
| Logistic regression, best of 3 | 1,143 | 372 | 771 | 32.5% | 8.2% |
| Shallow decision tree, best of 4 | 1,143 | 384 | 759 | 33.6% | 8.4% |
| **LightGBM (chosen)** | **1,143** | **542** | **601** | **47.4%** | **11.9%** |

- 95% intervals for LightGBM: precision 42.7% to 52.2%, recall 10.7% to 13.2%.
- A perfect model could reach only about 25% recall, because 1,143 reviews cannot cover 4,551 fraud cases. The model finds 47.4% of what is possible at this budget.
- **These are not final results.** The model was chosen using this data. The final test had not been run when this was written. It was run once on 26 December 2026: [report](results/final-test/S5_REPORT.md).

---

## 2. How the pieces fit together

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

Razorpay events never enter the fraud model or its results. The two paths have no connection in the diagram because they have none in the product.

| Layer | Technology | Code |
| --- | --- | --- |
| Data and model | Python, scikit-learn, LightGBM | `core/`, `pipeline/` |
| API | FastAPI, Pydantic | `api/` |
| Storage | PostgreSQL | `api/migrations/` |
| Website | React, TypeScript, Vite | `web/src/` |

---

## 3. Standout features

These are the parts most worth showing a judge, strongest first.

### 3.1 Decide first, then see the truth

- **What is different:** fraud demos often show the prediction and the answer together. Here the reviewer must commit to a decision before the answer is available.
- **How it is enforced:** the server refuses a reveal request until a decision is saved. Hiding a button is not the control. Outcomes also sit in a separate restricted table, and ordinary case responses never include them.
- **How to show it:** open a case, point out the locked outcome, save a decision, then reveal.
- **Proof:** `test_reveal_gate_validation_visibility_and_nonactive_replay`, `test_isolated_outcome_changes_cannot_change_ordinary_responses`.

### 3.2 Every approach gets the same review budget

- **What is different:** accuracy scores can hide how much work a model creates. ReviewBound gives rules and models the same number of daily slots, then counts what each one finds.
- **How it is enforced:** all approaches use the same allocation function with the same tie-breaking.
- **How to show it:** Policy Lab, Summary tab.
- **Proof:** `test_rules_and_alternative_scores_use_same_allocator`.

### 3.3 The model cannot see the future

- **What is different:** leaking future information is a common reason fraud results look better than they are.
- **How it is enforced:** one feature engine processes payments in time order. Payments with the same timestamp all see the same earlier history. Training and replay both use this engine.
- **How to explain it:** "If I add tomorrow's payments, today's features do not change, and a test proves it."
- **Proof:** `test_future_rows_cannot_change_an_earlier_vector`, `test_hand_worked_batch_equals_chronological_incremental_replay`.

### 3.4 It shows its own mistakes

- **What is different:** after a period is completed, the product lists fraud-labelled payments that never reached the queue.
- **How it is enforced:** the list stays closed until every event has been played, the totals reconcile, and the reviewer confirms the end. Completion cannot be undone.
- **How to show it:** open a completed replay.
- **Proof:** `test_completion_requires_confirmation_final_cursor_and_reconciliation`.

### 3.5 Measured facts and assumptions stay apart

- **What is different:** the product does not claim "money saved". Counts are measured. Review cost, customer friction and prevention rate are inputs the user supplies, and the result is labelled an estimate.
- **How to show it:** change an assumption in Policy Lab, Scenarios. The estimate changes and the measured counts do not.
- **Proof:** `test_scenario_arithmetic_exposes_assumptions_and_terms`.

### 3.6 Records that cannot be quietly changed

- **What is different:** the database itself rejects edits to saved decisions, reveals and audit events. The protection is not only in application code.
- **How it is enforced:** PostgreSQL triggers. Each case also stores the hashes of the data, features, model and policy that produced it.
- **Proof:** `test_sealed_snapshot_and_natural_order_are_immutable`, `test_one_immutable_decision_and_reveal_with_valid_content`.

### 3.7 Payment events handled safely, even out of order

- **What is different:** a late "authorized" message cannot overwrite a payment already "captured".
- **How to show it:** the Evidence screen, using one real Razorpay Test Mode payment with two signed receipts.
- **Proof:** `test_delayed_authorized_never_regresses_captured`.

---

## 4. Every feature in detail

### F1. Dataset checks

**Purpose:** prove exactly which data was used.

**How it works**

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

**How it works**

1. Groups payments that share a timestamp.
2. Calculates features for the whole group from earlier history.
3. Adds the group to the history only after that.
4. Rejects late or repeated timestamps.

Missing values stay missing. They are never combined into one false "unknown customer".

**Limits:** the history groups are approximate, not verified customers. The `C`, `D`, `M` and `V` columns are not used yet.

**Code:** `core/features.py`.

### F3. Amount rule

**Purpose:** a simple comparison that needs no machine learning.

**How it works:** divides the payment amount by one plus the usual earlier amount. A payment much larger than usual scores higher. It gives a readable reason for each score.

**Limits:** it is a weak comparison. At 5.7% precision it is only slightly above the 3.9% fraud rate in the validation data. Logistic regression and the trees are the fairer comparison.

**Code:** `core/rules.py`.

### F4. Model comparison and selection

**Purpose:** use a complex model only if it earns its place.

**How it works**

1. Splits data by time: 60% training, 20% validation, 20% final test.
2. Trains three logistic models and four shallow trees.
3. Tries 16 LightGBM settings, using only the later part of the training period to choose.
4. Retrains the chosen setting on all training data and freezes it.
5. Keeps LightGBM only if it beats every simpler model at the 1% budget and passes the limits set by the owner.

**Limits set:** the lower end of precision must be at least 40%, and the upper end of false alarms at most 6 per 1,000 payments. Both passed. The owner set these after seeing validation results, so they are not independent evidence.

**Limits of the model:** the score ranks cases. It is not a fraud probability. At a 5% budget, the advantage over one logistic model is not conclusive.

**Code:** `pipeline/train_lightgbm.py`, `pipeline/select_policy.py`.

### F5. Daily review policy

**Purpose:** fill a limited queue fairly and repeatably.

**How it works**

1. Waits for the day to close.
2. Calculates the slots: 1% of that day's payments, rounded down.
3. Sorts by risk score, then time, then transaction ID.
4. Fills the slots and stores each case's rank and reason.

A partial day is rejected.

**Limits:** it works at the end of the day, so it does not stop a payment as it happens. It ranks by risk only and ignores the amount at stake.

**Code:** `core/review_policy.py`.

### F6. Evaluation

**Purpose:** give honest numbers with their uncertainty.

**What it measures:** precision, recall, false alarms per 1,000 payments, the best possible result at each budget, results on earlier time windows, results with groups of features removed, and results with and without identity data.

**How uncertainty is measured:** it resamples whole days 2,000 times. Every model is compared on the same sampled days.

**Protection:** the code filters eligible payments before reading labels, and refuses access to final-test labels.

**Weak spots found:** recall is 17.0% where identity data exists and 5.7% where it does not. Removing the card fields lowers average precision by about 18% to 26%.

**Code:** `pipeline/metrics.py`, `pipeline/bootstrap.py`, `pipeline/cohort.py`.

### F7. Final evaluation report

**Status: not done.** Days 142 to 181, with 112,780 payments, are reserved for one final run. This is the largest gap, because Track 02 asks for results on a held-out test set.

### F8. Investigations

**Purpose:** let a reviewer work through past payments as if they were live.

**How it works**

1. A replay is prepared, checked and sealed. It cannot be changed afterwards.
2. The reviewer opens it by its ID.
3. Playback moves forward one event at a time, and the position is saved.
4. A day's cases appear only when that whole day has been played.
5. The reviewer opens a case and sees its facts, missing fields, rank and reason for selection.

**Model reasons:** each case shows which inputs raised or lowered its score, with their real values. The full set adds up to the model's raw score, and the software rejects it if it does not. These are associations, not causes.

**Limits:** there is no list of available replays, and playback has no "next day" button.

**Code:** `api/services/case_queries.py`, `core/explanations.py`, `web/src/components/CasePanel.tsx`.

### F9. Decisions, reveal and audit

**Purpose:** keep a trustworthy record of who decided what, on which evidence.

**How it works**

1. The reviewer chooses **Dismiss**, **Investigate** or **Escalate** and must write a reason.
2. The decision and its audit record are saved together. If one fails, neither is kept.
3. Each case allows one decision, and it cannot be edited.
4. Reveal then shows the recorded outcome and creates its own audit record.

**If the connection drops:** the browser does not guess. It checks whether the decision was saved, or safely repeats the exact same request. A repeat cannot create a second decision.

**If two people submit at once:** one succeeds and the other gets a conflict.

**Limits:** there is no login, so the audit trail does not identify individual people.

**Code:** `api/services/case_workflow.py`.

### F9b. Run Summary and missed cases

**Run Summary** shows cases released, decisions saved, outcomes revealed and playback progress. It is read-only and contains no fraud results.

**Missed cases** opens only after the period is completed. It lists fraud-labelled payments that were not selected.

**Limits:** neither screen scores the reviewer's own decisions against the outcomes.

**Code:** `api/services/period_completion.py`, `web/src/components/RunSummary.tsx`, `web/src/components/MissedCases.tsx`.

### F10. Policy Lab

**Purpose:** help someone choose a review budget and understand its cost.

| Tab | What it shows |
| --- | --- |
| Summary | Model against amount rule at 1% |
| Evaluation details | Results at 0.5%, 1%, 2% and 5%, with uncertainty |
| Scenarios | Cost estimate from the user's own assumptions |
| Methodology | Data, limits and file hashes |

**The formula**

> estimate = prevention rate × amount on fraud found − cost per review × reviews − friction × false alarms

**Example with the default assumptions** (25% prevented, $10 per review, $2 per false alarm):

| Budget | LightGBM estimate | Amount rule estimate |
| --- | ---: | ---: |
| 0.5% | $8,279 | −$4,231 |
| **1%** | **$13,956** | −$3,795 |
| 2% | $9,643 | −$4,128 |
| 5% | −$5,180 | −$15,860 |

Under these assumptions, 1% gives the highest estimate of the four budgets. The model breaks even at 1% if reviews prevent about 12% of the fraud amount they find. These are dataset US dollars and illustrative assumptions, not savings.

**Protection:** the results file is checked every time it is used. If it or the related code has changed, the page shows an error instead of unverified numbers.

**Limits:** the screen compares only LightGBM and the amount rule. The results file is not in Git, so this page does not load from a fresh clone.

**Code:** `api/services/policy_lab.py`, `web/src/components/PolicyLab.tsx`.

### F11. Razorpay Test Mode evidence

**Purpose:** show correct handling of real Razorpay payment events, separately from fraud results.

**How it works**

1. A separate receiver application accepts webhooks.
2. It checks the signature against the exact bytes received, before saving anything.
3. It saves each event once. An exact repeat returns the first receipt. A changed repeat is rejected.
4. A separate step asks Razorpay for the payment's current state, using a read-only request.
5. It checks that the ID, order, amount and currency match.
6. It updates the state only if that does not move it backwards.
7. The Evidence screen shows receipts, a timeline and reviewer notes.

**Failure handling:** temporary problems are retried, up to five attempts. A crashed worker's claim expires after 60 seconds so another can continue. Mismatched data stops permanently.

**Safety:** only `rzp_test_` keys are accepted. The code cannot create, capture or refund a payment.

**Evidence:** one real 100-paise Test Mode payment produced signed "authorized" and "captured" events.

**Limits:** a real failed payment has not been demonstrated, only tested automatically. The database holding the real receipts was temporary and has been lost, so the live Evidence screen would need a new test payment. Screenshots remain.

**Code:** `api/webhook_app.py`, `api/services/test_mode.py`, `api/providers/razorpay.py`.

### Synthetic demo data (no screen yet)

**What it does:** stores an invented day of 200 payments, so the review workflow can be shown without the private dataset.

**How it works:** a published points formula scores each payment, and the same daily selector picks the top 1%, which is two cases. Three labels sit at ranks 1, 3 and 11 on purpose. Every API response says `synthetic`.

**Limits:** it teaches the idea of a budget and is not evidence about any model. The "Start demo" screen (T2c) is not built.

**Visitor sessions (T2b, API only):** each visitor gets a private run through a protected cookie, with no login. Refreshing, double-clicking or restarting the app keeps the same run. A visitor cannot see another's work. A run completes only after both decisions and both reveals, and starting again keeps the finished run. Contracts and limits are in [DEMO_API.md](DEMO_API.md).

**Code and details:** `pipeline/demo_fixture.py`, `core/demo_scorer.py`, `pipeline/prepare_demo.py`, [SYNTHETIC_DEMO.md](SYNTHETIC_DEMO.md).

### Optional features not built

| ID | Feature |
| --- | --- |
| F12 | Fraud-group explorer on synthetic data |
| F13 | Warning when data changes over time |
| F14 | AI-written case summary |

---

## 5. Five-minute demo

| Time | Show | Say |
| --- | --- | --- |
| 0:00 | The problem | "Thousands of payments, time to check only 1%." |
| 0:30 | One case and its reasons | "This is everything known at that moment." |
| 1:15 | Save a decision, then reveal | "The server will not show the answer until I commit." |
| 2:00 | One false alarm and one missed case | "It shows its mistakes too." |
| 2:45 | Policy Lab | "Same budget: 542 found, against 384 for the best simple model." |
| 3:30 | Scenarios | "These costs are assumptions. These counts are measured." |
| 4:10 | Razorpay Evidence | "Signed, never duplicated, never moved backwards." |
| 4:40 | Limits and next steps | State them plainly. |

**Preparation**

- Run `python scripts/local_app.py import-historical` once, then `python scripts/local_app.py run`. Both replay IDs are printed. These are copies, so the originals stay safe.
- **Active replay:** 62 cases, all with model reasons. 31 are released and 3 are decided.
- **Completed replay:** 62 explained cases, 3 decisions, 3 reveals and 160 missed cases.
- To practise again from the start, run `import-historical --replace`. It discards decisions saved in the copies.
- The planned one-click demo in `V1_RELEASE_PLAN.md` will replace these steps.
- The 384 figure is not on the Policy Lab screen yet. Say it, or add it to the screen.

---

## 6. Questions a judge may ask

**Why is recall only 11.9%?** The budget is 1% of payments, so the maximum is about 25%. The model finds almost half of what is possible.

**Why not just block risky payments?** At 1%, about half of the selected payments are not fraud-labelled. A person should decide.

**Is this a fraud probability?** No. It is a ranking score. Calibration has not been done.

**How do you know there is no leakage?** Features use earlier payments only, splits follow time, and tests change future rows and labels to confirm that earlier features stay the same.

**Where is the AI?** The LightGBM model ranks the queue. There is no language model today.

**Would this work for Indian merchants?** Not proven. It would need retraining and testing on Razorpay's own data.

**Did you save anyone money?** No. The product shows estimates based on stated assumptions.

---

## 7. What was not finished on 23 December 2026

Most of this has been done since. The present limits are in the [README](../README.md#limits).

| Gap | Why it matters | Priority |
| --- | --- | --- |
| Final held-out test not run | Track 02 asks for it | Must |
| No one-click demo | Judges do not have a replay ID. The data and sessions are ready; the screen is not. | Must |
| Policy Lab does not load from a fresh clone | Others cannot run it fully | Must |
| N3, the better model, is not in the product | It found 599 frauds against 542 in [one locked check](research/m4-model-selection/M4B_REPORT.md) and is approved for integration (D-012), but the app still uses A0. It needs the B1 work and a separate approval. The way there: [research journey](AI_RESEARCH_JOURNEY.md). | Should, before the final test |
| Best simple model missing from Policy Lab | The comparison looks unfair | Should |
| CI is written but has not run on GitHub yet | It needs a push | Should |
| No licence | Others have no permission to reuse the code | Should, owner decision |
| Interface bugs on phones and completed runs | Listed in [the T1 audit](research/2026-12-23-t1-frontend-audit.md) | Must |
| No "next day" playback | The small replay has 6,267 events | Should |

---

## 8. Test evidence

Run on 23 December 2026, during T2b:

- 258 backend tests passed with no skips, on real PostgreSQL databases. 62 of them cover the synthetic demo and its sessions.
- in a clean Linux container without private files, 239 of the 258 passed and 19 skipped, because each names a missing private file. No demo test skipped.
- 63 website tests, type check and production build passed
- 3 browser tests passed for Policy Lab and Evidence with prepared responses
- 6 browser tests passed with real saved data: three decisions and reveals, completion, and recovery after restarting the API and website

CI had not run on GitHub then. It has run on every change since 25 December 2026.

---

## 9. Review checklist

- [ ] The problem statement matches what you want to pitch.
- [ ] The standout features are in the right order.
- [ ] You can explain each one without notes.
- [ ] You are comfortable publishing the limits in sections 4 and 7.
- [ ] You have decided whether to improve the model before the final test.
