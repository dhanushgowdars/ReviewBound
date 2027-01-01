# Backend readiness before the frontend (stage 9), 26 December 2026

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](README.md).


**As of 26 December 2026,** `main` at `aa8b4b5` (pull request 18 merged, CI green), plus pull request 19 (stage 8) in review. Read with [REQUIREMENTS.md](REQUIREMENTS.md), which stays the register: this report summarises it and adds nothing new to it.

## 1. What `main` holds now

Checked on 26 December 2026: the heads of pull requests 11, 12, 14, 15 (as merged through 17), 16 and 18 are all ancestors of `main`, and the Stage 6 files (`core/case_brief.py`, `core/assistant_cases.py`, `api/providers/groq.py`, `experiments/assistant_eval.py`, the 16 development cases and 30 attack texts, the checking steps) are present. `COMPLETED_RESULT_SHA256` is set, so S5 can never run again, and `FIRST_CALL_APPROVED` stays `False`, so no provider call can be made.

## 2. Requirements by state

| State | IDs |
|---|---|
| **Done or verified** | F1 to F7, FA-01, FA-02, FA-03, FA-07, FA-08, FA-17, FA-20, FA-28, T0, T1, T6A, T6B, S0, S2, S3, S4, S5, LC-1 to LC-6, TB-5 |
| **Backend merged, screen in stage 9** | FA-05, FA-06, FA-09, FA-10, FA-11, FA-12, FA-13, FA-15, FA-19, FA-25, FA-26, FA-30, FA-31, FA-32, and the backend parts of S8, S9 and S12 |
| **Backend in review (pull request 19)** | Reviewer accounts and sign-in, merchant isolation and time limits, TB-6, the merchant API contract |
| **Built, blocked by a gate** | FA-16 refund sending (LC-7 and the project owner's approval); FA-23 and S10 the AI case assistant (provider approval, people to check cases, the 32 locked cases and two named reviewers) |
| **Backend still to build (stage 8)** | TB-1 to TB-4, the demo part of S1 |
| **Screens only (stage 9)** | FA-04, FA-14, FA-21, FA-27, S6, the B and P findings |
| **Needs an owner decision** | S11 and T4 (below), FA-22, S13, T7 (release approval) |
| **Deferred, conditional or out of scope** | F12, F13, F14, FA-24, FA-33 to FA-39 |

Decisions D-001 to D-024 are in force; proposals P-015, P-016, P-018 (recommended for S12) and P-017, P-028 (recommended for deferral) still wait for the owner.

## 3. API endpoints

| Area | Contract | Routes |
|---|---|---|
| **Merchant desk** | [MERCHANT_API.md](MERCHANT_API.md) with [checked examples](api/merchant-examples.json) | Sign-in, sign-out, me; orders, payments; value cutoffs; queue; open, renew, decide; case file; outcomes; refund propose, confirm, read; break-even |
| **Demo** | [DEMO_API.md](DEMO_API.md) | Session, start, start again, runs, cases, decisions, reveals, completion |
| **Historical lab (A0)** | [DEMO_API.md](DEMO_API.md) and the replay routes | Replays, cases, explanations, policy lab |
| **Test Mode intake** | [RAZORPAY_TEST_MODE.md](RAZORPAY_TEST_MODE.md) | Signed webhook receipt, evidence view. Server to server, not for screens |

## 4. Open gates, stages 4 to 8

| Gate | Stage | Responsible | State |
|---|---|---|---|
| Razorpay read-only verification of BR-1 (payment attempts) | 4 | Owner, separate authorisation | Not run. BR-1 stays off for merchants |
| LC-7, one Test Mode refund works as documented | 7 | Owner only | Not due. Refund sending stays locked |
| Stage 6 first provider call | 6 | Owner: zero data retention set, a key, written approval | Not given |
| Stage 6 people: case checkers, author of the 32 locked cases, two reviewers | 6 | Owner | Not named |
| N3 activation | 7 | Owner | N3 failed the S5 gate; stays inactive |
| TB-6 confirmed in CI over several runs | 8 | CI | Fix in pull request 19 |
| TB-1 and TB-2 before any hosting | 8 | The cloud AI agent | To build |
| Contract freeze before screens (release plan 11.4) | 8 to 9 | Owner | Draft ready in MERCHANT_API.md |

## 5. Incomplete backend work

- **S11, the N3 lab, and T4 (debrief):** S11 is marked "required in the full release" but depends on N3 activation, and N3 failed the S5 gate. The owner's options are to build the lab on A0 only (the historical baseline, never called the gate winner) or to defer S11 with a reason. A0's lab, replays, explanations and debrief data already exist.
- **Refund sending** and refund webhooks: locked by design until LC-7.
- **AI case assistant:** everything except the provider call is built; no brief is shown in the product until S10 passes.
- **Cost calculator's "measured on history" line:** waits for wording the owner approves, labelled as one historical period.
- **Sign-in extras not built:** password reset, multi-factor sign-in, an account screen, and a server key for a merchant system sending orders by itself.
- **TB-1 to TB-4:** demo limits and logging.

## 6. Frontend integration requirements

1. **Sign-in first.** A sign-in screen; on any `401 sign_in_required`, return to it. The browser carries the `rb_reviewer` cookie; the screen never reads, stores or sends a token or a reviewer name.
2. **Same origin.** Serve the screens and the API from one origin, as `/api/...` today, so the SameSite=Strict cookie is sent. Send every change as `application/json`.
3. **Handle by code.** Use `code`, not `detail`. Retry once after `Retry-After` on `503 busy_try_again`.
4. **Keep the fixed wording** listed in MERCHANT_API.md section 3: none found is never safe, unknown is not legitimate, a confirmed refund is not sent, economics are "Your assumptions", notes are quoted data, and the Test Mode data label.
5. **Locks.** Keep the case's `lock_token`, renew before `expires_at`, and show `case_locked` as another reviewer working on it.
6. **Money and time.** Show minor units as rupees with the currency; show times in the merchant's time zone.
7. **No secrets.** Nothing in the browser holds a key, a password hash or a session token in script-readable storage.
8. **Contract stays checked.** A change to any merchant response must update `docs/api/merchant-examples.json`, or `tests/test_api_contracts.py` fails.
