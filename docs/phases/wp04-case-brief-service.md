# Steps 3 and 4: API support for investigation and debrief

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).


**Status: merged.** Part A in pull request 25 (`79a8572`), part B in pull request 27 (`ac8c5e7`), hardening in pull request 29 (`06b7336`). **Authority:** D-009, D-010, D-028, [release plan 11.10](../V1_RELEASE_PLAN.md#1110-correction-of-27-december-2026-d-028). Invented data in CI. **No model provider is called:** the evidence brief is fixed sentences made by code.

| | |
|---|---|
| **Task ID** | WP-4, in two parts |
| **Branches, owner** | Part A: `duet/s3-investigation`. Part B: `duet/s4-debrief-evidence`, after part A is merged. The cloud AI agent |
| **Starts from** | Private `main` after step 2 is merged |
| **Steps** | 3 and 4 of D-028 |
| **Rows** | Part A: T3a, T3b, FA-14, FA-28, F9. Part B: T4, T5, FA-01, FA-19, FA-27, FA-29 |
| **Migration** | None expected. If one is needed, a task amendment is required |
| **Needs first** | Step 2 |

Both parts complete the API support for the screens of step 5 and verify it with API tests and saved examples. They build no screen. Where the application already does an item, name the test that shows it and add nothing.

## 1. Part A, step 3: explanations, investigation, evidence brief, blind decision, reveal

| # | Item | Done when |
|---|---|---|
| 1 | **Readable reasons (T3a, FA-14),** from `core/explanations.py` | A case answer carries the strongest reasons as fixed sentences with their actual values, the missing fields, and why the case made the queue. A test shows that every number and name in a sentence exists in the saved explanation. No sentence says safe, guilty, or a chance of fraud |
| 2 | **The evidence brief of a case (FA-14, F14)** | One short brief for each case, put together by code from item 1: what the ranker saw, what is missing, what to check. The same input gives the same brief. It works for both sources. For the synthetic source it names the points formula, never the model |
| 3 | **Blind decision and reveal (FA-28, F9)** | For both sources: no route returns an outcome before a decision is saved; a decision needs a reason; it keeps the model and policy versions of the recommendation. A reviewer's decision never changes the dataset label |
| 4 | **The next undecided case (T3b)** | One answer gives the next undecided case across pages, in queue order, and says so when none is left |
| 5 | **Examples** | Every changed answer has a saved example made from invented data |

## 2. Part B, step 4: debrief, missed cases, Policy Lab, review economics, research evidence

| # | Item | Done when |
|---|---|---|
| 1 | **Debrief (T4, FA-29)** | Only after a run is completed, and only for its owner: frauds found, unnecessary reviews and missed cases, as totals and a few examples, and the comparison at the four budgets (0.5%, 1%, 2%, 5%). Nothing of it is returned before completion |
| 2 | **Policy Lab (T5, FA-27)** | The data for one chart and one calculator, from the committed D-009 release. Its fixed values are unchanged. Nothing is exposed that D-009 does not allow |
| 3 | **Review economics (FA-19)** | The calculation in `core/review_economics.py`, as built: a break-even range from the reader's own cost assumptions. It is labelled as assumptions and claims no savings |
| 4 | **Research evidence (FA-01)** | One answer built only from committed result files: the held-out table with both failures and the limits set in advance; the development results, labelled development; the bridge result with its fixed sentence; the model's limits. A test compares every figure with its file. A0 is named the historical research baseline. N3 is named evaluated and not adopted |
| 5 | **The lab contract freeze** | Every lab answer has a typed schema, a test and a saved example. The project owner then records the freeze in `docs/PROGRESS.md` |

## 3. Allowed files

`core/explanations.py`; the lab routes and services (`api/routes/cases.py`, `replays.py`, `policies.py`, `demo.py`, and their services); `api/schemas.py`, `api/demo_schemas.py`; `core/review_economics.py` only to read it from the Policy Lab; tests; the saved examples and their generator; `docs/DEMO_API.md`; and, last, `docs/PROGRESS.md` and `docs/REQUIREMENTS.md`.

## 4. Out of scope

Any model provider call, and the Groq adapter (TB-8, deferred). The brief service for merchant cases, text evidence and the reviewer study (FA-42, FA-43, FA-44, deferred). The second Policy Lab release (B1.6), which still waits for P-028. N3 on any screen. Any held-out row, label or score. Screens. Merchant routes.

## 5. Checks

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
```

## 6. Completion records

`docs/REQUIREMENTS.md`: T3a, T3b, T4 and T5 to "Merged. Screen in step 5". The freeze is the owner's line in `docs/PROGRESS.md`.

---

## Superseded specification (D-027)

**Superseded by the text above.** The original scope and acceptance criteria are retained so that deferred work can be reopened without being specified again. Names and wording were edited for publication; where the two texts differ, the text above applies.

**Package 4: case brief service and text evidence**

**Status: waits for package 1.** May run on the second branch beside packages 2 and 3. **Authority:** D-017, D-027, [release plan 11.9](../V1_RELEASE_PLAN.md#119-amendment-of-27-december-2026-d-027). **No provider call.** `FIRST_CALL_APPROVED` stays `False`.

| | |
|---|---|
| **Task ID** | WP-4 |
| **Branch, owner** | `duet/s6-case-brief`, the cloud AI agent |
| **Starts from** | Private `main` after package 1 is merged |
| **Stage** | 6 |
| **Rows** | FA-42, FA-43, TB-8, FA-23 |
| **Migration** | 0015 |
| **Needs first** | Package 1 |

### 1. Work

| # | Item | Done when |
|---|---|---|
| 1 | **TB-8.** The Groq request body | It sends `include_reasoning` and no `reasoning_format`, checked against Groq's documentation for the model on the day. `system_fingerprint` is saved for each call. The quota plan in [the stage 6 plan](s6-case-assistant.md) is corrected. Still no call |
| 2 | **FA-42, text evidence.** Item names and order notes go into the brief's input | Each is quoted data with an evidence ID. Emails, phone numbers, long runs of digits and web addresses are masked first, with tests for each. A note that contains an instruction leaves the template and the checks unchanged |
| 3 | **FA-43, the route.** One route makes or returns the brief for a case version | The fixed template is returned whenever the provider is off, slow, refused or fails a check, and the reason is saved. The case file route works whether or not a brief exists |
| 4 | **FA-43, saved briefs** | One append-only brief for each case version (migration 0015), with its source (`template` or `model`), model, prompt version, fingerprint and the checks it passed. Asking again returns the saved one |
| 5 | **Provider gate, in code** | A provider call is possible only when the switch is on **and** every evidence item of the case is labelled synthetic. Otherwise the template. Test Mode payment facts count as not synthetic until the owner decides |

### 2. Allowed files

`core/case_brief.py`, `core/case_file.py`, `api/providers/groq.py`, `experiments/assistant_eval.py`, a new brief route and service under `api/routes/` and `api/services/`, `api/main.py` (one line to include the route), `api/migrations/0015_*.sql`, `tests/test_case_brief.py`, `tests/test_assistant_eval.py`, new tests for the route, `scripts/merchant_api_examples.py`, `docs/api/merchant-examples.json`, `docs/MERCHANT_API.md`, `docs/phases/s6-case-assistant.md`, and, last, `docs/PROGRESS.md` and `docs/REQUIREMENTS.md`.

### 3. Out of scope

Any model call. The locked cases and the reviewer study (package 8). Tools, chat or an agent (D-017 point 5). Sending anything that is not synthetic to a provider. The assistant deciding, scoring or changing the queue.

### 4. Checks

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
```

Tests cover the template in each failure case, one brief for each case version, the masking, the instruction-in-a-note case, and the provider gate.

### 5. Completion records

`docs/REQUIREMENTS.md`: TB-8 fixed; FA-42 and FA-43 merged; FA-23 still Conditional.
