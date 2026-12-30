# Step 7, optional: the Razorpay Test Mode preview

**Status: deferred by the owner, 30 December 2026 (D-030).** Reason: the scope is frozen for the release, and the preview adds no evidence for Track 02. The existing Test Mode receiver and page stay. Kept below as the record. Before: optional, built last, cut first. **Authority:** D-016, D-021, D-028, [release plan 11.10](../V1_RELEASE_PLAN.md#1110-correction-of-27-december-2026-d-028). No model scores a Test Mode payment. Nothing is sent to Razorpay.

| | |
|---|---|
| **Task ID** | WP-1 |
| **Branch, owner** | `duet/s7-test-mode-preview`, Claude Duet |
| **Starts from** | Private `main` after step 6 is merged, and only on the owner's yes |
| **Step** | 7 of D-028 |
| **Rows** | F11, FA-08, TB-7, TB-9. If built: FA-10 to FA-13 and FA-15 are seen on screen |
| **Migration** | None |
| **Needs first** | Step 6. The owner's decision to build it |

## 1. If it is cut

Record the reason in `docs/PROGRESS.md`. The existing Test Mode page stays as it is. TB-7 and TB-9 stay open in the register, and the README's limits name them. Nothing else changes.

## 2. If it is built

It reuses the Test Mode receiver and view, the merged desk backend and the reviewer sign-in. It adds no route.

| # | Item | Done when |
|---|---|---|
| 1 | **TB-7, test first** | A test in `tests/test_review_desk.py` releases an order and reads the queue again. It **fails on `main`,** and the failure is copied into the pull request. If it passes, TB-7 is closed as "not a defect" with that evidence, and item 2 is skipped |
| 2 | **TB-7, fix** | A released or cancelled order leaves `to_review`. Verify and hold keep it, marked with the last decision. A new order version puts it back |
| 3 | **TB-9** | A test that sets a path prefix gets 401 on every `/merchant` route without a session |
| 4 | **One preview screen,** behind sign-in | It shows: the verified Test Mode events; the plain refusal when the historical model is asked to score such a payment (FA-08); the queue made by the frozen rules; one case and one decision. It is labelled "Razorpay Test Mode preview. Rules, not the trained model. Not evidence of accuracy" |
| 5 | **On the owner's computer only** | It is never hosted. By default the events come from the labelled local fixture. Test Mode keys are used only by the owner, with the owner's separate yes |

## 3. Allowed files

`api/routes/reviewer_auth.py`, `api/services/review_desk.py`, `api/repositories/review_desk.py`, `core/review_queue.py`, their tests, `web/` for the one screen, `docs/MERCHANT_API.md`, and, last, `docs/PROGRESS.md` and `docs/REQUIREMENTS.md`.

## 4. Out of scope

Refund sending and the refund dialog. Payment evidence and contract version 1.1. Turning BR-1 on. Orders history and results. TB-10 to TB-13. Any provider call. Live keys. Hosting.

## 5. Checks

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
```

and the website checks in `web/`.

## 6. Hand-back

`docs/REQUIREMENTS.md`: TB-7 and TB-9 to "Fixed in review", then "Fixed" after merge, or left open with the reason if the step was cut. Edit it and `docs/PROGRESS.md` last.

---

## Record: this file as approved under D-027

**Not current.** Kept unchanged so that frozen work can be reopened without being written again. Where it disagrees with the text above, the text above is the task.

**Package 1: stage 8 close-out**

**Status: ready once pull request 19 and the direction amendment are merged.** **Authority:** D-027, [release plan 11.9](../V1_RELEASE_PLAN.md#119-amendment-of-27-december-2026-d-027). Invented data only. No Razorpay call, no provider call, no model change.

| | |
|---|---|
| **Task ID** | WP-1 |
| **Branch, owner** | `duet/s8-closeout`, Claude Duet. One branch, one pull request |
| **Starts from** | Private `main` after pull request 19 and the amendment branch are merged, with CI passed |
| **Stage** | 8 |
| **Rows** | TB-7, TB-9, TB-12, FA-11, FA-17 |
| **Migration** | 0012, for TB-12 only |
| **Needs first** | The owner has read and merged pull request 19 |

### 1. Work, in this order

| # | Item | Done when |
|---|---|---|
| 1 | **TB-7, test first.** Write a test in `tests/test_review_desk.py`: an order is released, then the queue is read again | The test **fails on `main`** and the failure is copied into the pull request. If it passes, TB-7 is closed as "not a defect" with that evidence, and item 2 is skipped |
| 2 | **TB-7, fix.** The queue reads the latest decision for the current order version | A released or cancelled order leaves `to_review` and appears in a separate `decided` list. Verify, hold and the other actions keep it in place, marked with the last decision. A new order version puts it back. Same input, same order, as before |
| 3 | **TB-9.** The reviewer check no longer depends on the outer request path | A test that sets a path prefix on every `/merchant` route gets 401 without a session. The existing test that reads every route from the OpenAPI document still passes |
| 4 | **TB-12.** A value cut-off change records the signed-in reviewer | The reviewer and time are saved in an append-only record (migration 0012). A body that names a reviewer is refused, as on the other routes |
| 5 | **Written steps for LC-7 and LC-10,** added to the laptop sittings file, in the style of the [stage 4 verification](s3-razorpay-verification.md) | Commands checked against Razorpay's documentation on the day. Test Mode key check first. Only the kept fields are printed. Nothing is run by Duet |

### 2. Allowed files

`api/routes/reviewer_auth.py`, `api/main.py`, `api/routes/review_desk.py`, `api/services/review_desk.py`, `api/repositories/review_desk.py`, `core/review_queue.py`, `api/migrations/0012_*.sql`, `tests/test_review_desk.py`, `tests/test_review_queue.py`, `tests/test_reviewer_auth.py`, `tests/test_merchant_safety.py`, `scripts/merchant_api_examples.py`, `docs/api/merchant-examples.json`, `docs/MERCHANT_API.md`, `docs/phases/wp-laptop-sittings.md`, `docs/phases/s8-security-reliability.md`, and, last, `docs/PROGRESS.md` and `docs/REQUIREMENTS.md`.

### 3. Out of scope

TB-10, TB-11 and TB-13 (packages 11 and 5). Payment facts, refunds, the brief, screens. The frozen rule definitions. Anything in `experiments/` or `docs/results/`.

### 4. Security follow-ups from the review of pull request 19

| ID | Finding | Severity | Before merging pull request 19 | Before hosting |
|---|---|---|---|---|
| TB-9 | The reviewer guard is skipped behind a path prefix | High if hosted | No | **Yes** |
| TB-10 | Sign-in limits are for each username only | High if hosted | No | **Yes** |
| TB-11 | `/test-mode/events`, `/docs` and `/openapi.json` are open beside the desk | Medium if hosted | No | **Yes** |
| TB-12 | A cut-off change names no reviewer | Low | No | No |

None blocks the merge: `main` has no sign-in today, so pull request 19 only improves it.

### 5. Checks

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
```

Both pass in CI. The pull request shows the TB-7 test failing before the fix.

### 6. Hand-back

`docs/PROGRESS.md`: done, not done, test evidence. `docs/REQUIREMENTS.md`: TB-7, TB-9 and TB-12 to "Fixed in review", then "Fixed" after merge. Edit both last, after merging the current `main` into the branch.
