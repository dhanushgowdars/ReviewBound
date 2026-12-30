# Package 11: protected hosted synthetic desk demo (conditional)

**Status: deferred by D-028, 27 December 2026.** Hosted merchant operations are frozen. Nothing here is to be built until the owner reopens it. The text below is kept as approved under D-027. Before: optional, and conditional on LC-13. Not on the critical path. If any point below cannot be shown, the desk is shown on the owner's computer and on video, and only the lab is hosted. **Authority:** D-027 point 6, [release plan 11.9](../V1_RELEASE_PLAN.md#119-amendment-of-27-december-2026-d-027). Hosting needs the owner's separate approval.

| | |
|---|---|
| **Task ID** | WP-11 |
| **Branch, owner** | `duet/s10-hosted-demo`, Claude Duet. LC-13 and the hosting decision: the owner |
| **Starts from** | Private `main` after package 9 is merged |
| **Stage** | 10 |
| **Rows** | FA-50, TB-10, LC-13. TB-9 and TB-11 must already be fixed |
| **Needs first** | Package 9. TB-1, TB-2, TB-9 and TB-11 closed |

## 1. Work

| # | Item | Done when |
|---|---|---|
| 1 | **TB-10, sign-in limits** | A limit for each client address as well as each username. A made-up username cannot grow storage without bound. A success clears earlier failures. The scrypt cost is raised for new hashes, and old hashes still verify. The cookie has a `__Host-` name and is always Secure when hosted |
| 2 | **A scope for each visitor.** A "start demo" action makes a merchant scope and a reviewer for that visitor only, within the limits of TB-1 and TB-2 | There is no shared login. Two visitors cannot read or change each other's orders, tested on every desk route |
| 3 | **No keys on the host** | No Razorpay key and no provider key. Payments come from the labelled local fixture. Briefs are the template, or saved synthetic ones. The webhook receiver is not reachable from outside |
| 4 | **Reset** | The demo database is rebuilt from the seed on a schedule, because desk rows cannot be deleted. A visitor's scope expires |
| 5 | **Hardening** | `/docs` and `/openapi.json` off. A path prefix, if the host uses one, is covered by the TB-9 test. Clickjacking and content-type headers set on the pages |

## 2. LC-13, the owner's check on the hosted address

| Check | Pass when |
|---|---|
| Isolation | Two browsers start two demos. Neither sees the other's queue, case, refund or results |
| Abuse | Many wrong sign-ins from one address lock no other visitor and stay under the storage limit. Many demo starts from one address are refused while another address still can |
| Reset | After the rebuild, the seed state is back and old sessions are refused |
| Leaks | No key, internal error text or other visitor's data in any answer or page source |

## 3. Allowed files

`api/services/reviewer_auth.py`, `api/routes/reviewer_auth.py`, `api/services/demo_sessions.py`, `api/routes/demo.py`, the desk services where they take the merchant scope, a migration if needed, tests, the container and host configuration, and, last, `docs/PROGRESS.md` and `docs/REQUIREMENTS.md`.

## 4. Out of scope

A hosted desk with Razorpay keys. Real customer data. A shared demo login. Sending anything to a model provider from the host.

## 5. Checks

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
```

Then LC-13 by the owner.

## 6. Hand-back

`docs/REQUIREMENTS.md`: TB-10 fixed. FA-50 "Verified" only if LC-13 passed; otherwise "Not built: LC-13 not met", with the reason. Edit it and `docs/PROGRESS.md` last.
