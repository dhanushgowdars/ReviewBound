# Stage 8: security, reliability and integration checks (backend)

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).


**Status:** part 1 built on 26 December 2026, at the project owner's request. Invented and Test Mode data only. **Authority:** release plan 11.1 (stage 8), section 7 (TB-1 to TB-6). No provider, Razorpay or model change.

## 1. Delivered in part 1

| Item | Description |
|---|---|
| **Merchant data isolation** | Tested across every merchant route: another account's orders, payments, case files, refunds and outcomes answer 404 and are never changed (`tests/test_merchant_safety.py`) |
| **Time limits** | Merchant connections carry a 4-second lock limit, an 8-second statement limit, a 30-second limit on an idle transaction and a 5-second connect limit. A request that reaches one answers `503 busy_try_again` with `Retry-After: 2` instead of waiting |
| **Safe errors** | An unexpected error logs only its type, never a value, and answers a fixed code |
| **Request limits** | 413 on every writing route above its size limit, tested |
| **TB-6** | The webhook timing test keeps the 0.2-second bound on the locked delivery only; its setup and redelivery use the default budget, because opening a connection alone could take longer than 0.2 seconds on a slow runner. Confirmed once CI passes on several runs |
| **API contract** | [MERCHANT_API.md](../MERCHANT_API.md), with an example for every merchant route, checked by `tests/test_api_contracts.py` |
| **End-to-end synthetic run** | The contract scenario runs the whole desk through the API in order: register, queue, open, a second reviewer refused, renew, case file, decision, refund proposal, a second refund refused, confirmation, outcome, break-even. Two people proposing a refund at the same moment are tested in `tests/test_refunds.py` |

## 2. Remaining items, in order

| Item | Done when |
|---|---|
| TB-1 | One address that starts too many demos gets 429 while another still can; unused sessions expire sooner than one day |
| TB-2 | Repeated clicks by one visitor use at most one preparation slot; a stuck preparation times out. Tested with simultaneous requests |
| TB-3, TB-4 | Historical routes answer 503 with no data when the guard's check fails; `/demo` errors are logged without values |
| More simultaneous cases | Two reviewers deciding and renewing at the same moment through the API, beyond the service tests |

## 3. Existing safeguards

Merchant scope fixed by the server, case locks with renewal, decisions refused on changed facts, append-only records, release blocked by data problems, one refund per payment in the database, and the S5 permanent lock.

## 4. Sign-in: reviewer accounts (owner's choice, 26 December 2026)

| Part | Implementation |
|---|---|
| **Accounts** | One per reviewer, in one merchant scope, made on the server with `scripts/reviewer_accounts.py`. No sign-up through the API. Disabling an account or changing its password signs out every session |
| **Passwords** | scrypt (n 16384, r 8, p 1) with a salt of its own, 12 to 256 characters, compared in constant time. An unknown username is checked against a stand-in hash, so it takes as long and answers the same as a wrong password |
| **Repeated failures** | Five failed sign-ins for one username in 15 minutes pause it for 15 minutes (429). Every attempt is recorded |
| **Sessions** | A random 32-byte token in an HttpOnly, Secure, SameSite=Strict cookie. The server keeps only its SHA-256. A session ends on sign-out, after 30 minutes without use, or 12 hours after sign-in |
| **Every route** | A guard in front of every `/merchant` route except sign-in and sign-out answers 401 without a valid session; changes must be `application/json` (415 otherwise), which a cross-site form cannot send |
| **Who decided** | Decisions, outcomes and refunds take the reviewer from the session. A body that names one is refused. Decisions answer `decided_by` |
| **Database** | Migration 0011: identities and scopes never change, a disabled account stays disabled, a revoked session never changes, attempts are append-only, nothing is deleted |
| **Local http** | `REVIEWBOUND_REVIEWER_COOKIE_SECURE=0` drops the Secure flag for a local machine without https. Never on a hosted server |

Tests: `tests/test_reviewer_auth.py` (13). Not built: password reset by email, multi-factor sign-in, an account screen, a server key for a merchant system sending orders.
