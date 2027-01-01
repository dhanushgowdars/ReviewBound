# Step 2: verify model inference, replay and capacity

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).


**Status: merged** in pull request 24 (`09a8a94`), 27 December 2026. **Authority:** D-016, D-028, [release plan 11.10](../V1_RELEASE_PLAN.md#1110-correction-of-27-december-2026-d-028). CI uses invented data only. The private data is used on the project owner's computer only, by the owner.

| | |
|---|---|
| **Task ID** | WP-5 |
| **Branch, owner** | `duet/s2-ml-verification`, the cloud AI agent. The local run is the owner's, recorded on `local/s2-ml-verification-run` (documents only) |
| **Starts from** | Private `main` after step 1 is merged |
| **Step** | 2 of D-028 |
| **Rows** | F2, F5, F8, FA-03, FA-08, LC-4, LC-5 |
| **Migration** | None expected |
| **Needs first** | Step 1 |

## 1. Goal

Show, at the current commit, that the trained model works inside the application: A0 scores historical payments through its frozen feature contract, the replay advances in time order, and each day's queue holds exactly its capacity. **Verify first. Complete only what is found missing or broken.** Nothing that works is rebuilt.

## 2. Work

Where a test already shows an item, name the test in the pull request and add nothing.

| # | Item | Done when |
|---|---|---|
| 1 | **List the lab answers:** every answer of the replay, case, decision, policy and demo routes | One table in the pull request: typed schema, test, saved example, each yes or no. Each gap is filled with a schema, a test and one example made from invented data. `tests/test_api_contracts.py` fails if a listed answer has no example |
| 2 | **The inference path** | A test follows one invented payment from the feature engine, through the loader, to a score and into a queue. The model named in the run is the one that scored. Data of another kind is refused before a model loads (FA-08). A model with the wrong feature version is refused |
| 3 | **Time order** | A test shows that adding or changing a later payment changes no value and no score of an earlier one (F2), and that a replay only moves forward |
| 4 | **Capacity** | A test shows that each closed day's queue holds exactly `floor(0.01 × count)`, for days of 99, 100, 199, 200 and 3,000 payments, and that every selected case has a recorded reason (F5) |
| 5 | **Local run, by the owner,** with the private data | LC-4 passes again: the full test run, 0 failures and 0 skips. LC-5 passes again: A0 reproduces its 115,790 saved development scores, with equal hashes. `python scripts/browser_acceptance.py` passes. Results come back as totals, hashes and PASS or FAIL only |
| 6 | **Anything found broken** | Its own failing test first, then the smallest fix, named in the pull request |

## 3. Allowed files

`tests/`; `api/schemas.py` and the lab route files, only to describe an answer that already exists; the saved examples and their generator; `docs/DEMO_API.md`; and, last, `docs/PROGRESS.md` and `docs/REQUIREMENTS.md`. `core/`, `pipeline/` and the lab services only for a fix under item 6.

## 4. Out of scope

Training. N3 activation, N3 reasons or an N3 replay (B1.4, B1.5). **Any held-out row, label or score:** the final test stays closed, and LC-5 uses development days only. Screens. New features. Merchant routes. `experiments/final_test.py` and every frozen file.

## 5. Checks

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
```

Then item 5, by the owner.

## 6. Completion records

`docs/REQUIREMENTS.md`: LC-4 and LC-5 with the new date and commit. `docs/PROGRESS.md`: the table of item 1, and anything found.

---

## Superseded specification (D-027)

**Superseded by the text above.** The original scope and acceptance criteria are retained so that deferred work can be reopened without being specified again. Names and wording were edited for publication; where the two texts differ, the text above applies.

**Package 5: complete the desk API contract, then freeze it**

**Status: waits for packages 2, 3 and 4.** **Authority:** [release plan 11.4 and 11.9](../V1_RELEASE_PLAN.md#119-amendment-of-27-december-2026-d-027), D-024 point 4, D-027. Invented data only.

| | |
|---|---|
| **Task ID** | WP-5 |
| **Branch, owner** | `duet/s8-contract-freeze`, the cloud AI agent. The owner records the freeze |
| **Starts from** | Private `main` after packages 2, 3 and 4 are merged |
| **Stage** | 8 |
| **Rows** | FA-48, FA-45, TB-11, TB-13 |
| **Migration** | 0016 only if the retry-safe decision needs one |
| **Needs first** | Packages 2, 3 and 4. If package 3 was not built, the refund states are those that exist |

### 1. Work

| # | Item | Done when |
|---|---|---|
| 1 | A list of orders, with each order's decisions | Paged. Another merchant's orders never appear |
| 2 | Lock state in the case file, a route to give a lock back, and the refresh rule for the lock and confirmation tokens | Written in `docs/MERCHANT_API.md` and tested: after a refresh the same reviewer can continue or give the lock back |
| 3 | Refund states listed, and the refund shown in the case file | Every state has an example |
| 4 | A decision that is safe to send twice | The same request again answers the first decision and writes nothing |
| 5 | The brief route and the payment-fact shapes, from packages 4 and 2 | In the contract with examples |
| 6 | **FA-45, results summary** route | Reviews done, median minutes, orders not checked, value reviewed and not reviewed, decisions by action, outcomes known and unknown. A test recomputes every figure from the saved rows. Label "Your results". No savings |
| 7 | **TB-11.** The Test Mode event reads move under the signed-in desk routes. `/docs` and `/openapi.json` are off unless a local setting turns them on | Without a session they answer 401. The old open routes are removed or guarded, and the pull request names the screen that used them |
| 8 | **TB-13.** Named error types for decision refusals | No behaviour change. Existing tests unchanged |
| 9 | Examples that are not empty | `tests/test_api_contracts.py` fails if any documented shape has an empty example |

### 2. The freeze

The owner reads `docs/MERCHANT_API.md` and the examples, then records the freeze in `docs/PROGRESS.md`. After that, a contract change needs its own small pull request that names the affected screens (release plan 11.4).

### 3. Allowed files

`api/routes/merchant.py`, `api/routes/review_desk.py`, `api/routes/webhooks.py`, `api/main.py`, `api/services/review_desk.py`, `api/services/merchant_orders.py`, `api/repositories/`, `core/review_queue.py`, `core/review_economics.py`, `api/merchant_schemas.py`, a migration 0016 if needed, tests, `scripts/merchant_api_examples.py`, `docs/api/merchant-examples.json`, `docs/MERCHANT_API.md`, `docs/BACKEND_READINESS.md`, and, last, `docs/PROGRESS.md` and `docs/REQUIREMENTS.md`.

### 4. Out of scope

Screens. A machine key for order registration: the demo store registers orders on the server or as a signed-in reviewer. Password reset, sign-up, roles.

### 5. Checks

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
```

### 6. Completion records

`docs/REQUIREMENTS.md`: FA-48 and FA-45 route merged, TB-11 and TB-13 fixed. The freeze is the owner's line in `docs/PROGRESS.md`.
