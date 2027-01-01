# Step 1, second part: reproducible setup

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).


**Status: merged** in pull request 23, and run on the project owner's Windows computer, 27 December 2026. **Authority:** D-010, D-028, [release plan 11.10](../V1_RELEASE_PLAN.md#1110-correction-of-27-december-2026-d-028). Invented data only. No keys. No model.

| | |
|---|---|
| **Task ID** | WP-6 |
| **Branch, owner** | `duet/s1-setup`, the cloud AI agent |
| **Starts from** | Private `main` after S1 parts B and C are merged |
| **Step** | 1 of D-028 |
| **Rows** | FA-47, FA-04 |
| **Migration** | None |
| **Needs first** | S1 parts A, B and C |

## 1. Goal

A person with a clean copy of the repository, no private data and no keys runs **one documented command,** opens the address it prints, and reaches a labelled synthetic case with one click.

## 2. Work

Build it from what exists: `scripts/local_app.py` (`setup-demo`, `run`), `docker-compose.yml` and the website build. No new service.

| # | Item | Done when |
|---|---|---|
| 1 | **One command** | On a clean copy, with only the documented prerequisites, it starts the database, creates the demo database, starts the API and serves the website. It prints the address to open |
| 2 | **Safe to repeat** | A second run changes nothing and loses nothing. It never touches a database that is not the demo one |
| 3 | **Proof in CI** | The browser job added in S1 part C starts the application through this command, so the command itself is tested |
| 4 | **Written down** | `docs/REPRODUCIBILITY.md` and the README's run lines give the command, the prerequisites, and what does and does not need the private data |

## 3. Allowed files

`scripts/local_app.py`; one small new script only if one command cannot be made from it; `docker-compose.yml`; `compose.local.yml`; `.env.example` (names only); `.github/workflows/ci.yml` (the job of S1 part C); `docs/REPRODUCIBILITY.md`; `README.md` (run lines only); tests; and, last, `docs/PROGRESS.md` and `docs/REQUIREMENTS.md`.

## 4. Out of scope

The desk, the webhook receiver and a merchant seed (FA-46, deferred). Hosting. Any historical data, model file, Razorpay key or provider key. A redesign. Anything in `core/`, `pipeline/` or `experiments/`.

## 5. Checks

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
```

and the website checks in `web/`. The CI browser job passes through the one command.

## 6. Completion records

`docs/REQUIREMENTS.md`: FA-47 to "Merged. Laptop check open" until the owner has run the command once on a clean copy.

---

## Superseded specification (D-027)

**Superseded by the text above.** The original scope and acceptance criteria are retained so that deferred work can be reopened without being specified again. Names and wording were edited for publication; where the two texts differ, the text above applies.

**Package 6: demo store, seed scenarios and one-command setup**

**Status: waits for the contract freeze.** May run on the second branch beside the first screens of package 7. **Authority:** D-010, D-027, [release plan 11.9](../V1_RELEASE_PLAN.md#119-amendment-of-27-december-2026-d-027), and [the demo entry task](s1-demo-entry.md) for TB-1 to TB-4. Invented data only. No keys.

| | |
|---|---|
| **Task ID** | WP-6 |
| **Branch, owner** | `duet/s8-demo-store`, the cloud AI agent |
| **Starts from** | Private `main` after the freeze is recorded |
| **Stage** | 8 |
| **Rows** | FA-46, FA-47, TB-1, TB-2, TB-3, TB-4, FA-04 |
| **Migration** | None expected |
| **Needs first** | Package 5 and the freeze |

### 1. Work

| # | Item | Done when |
|---|---|---|
| 1 | **Seed scenarios,** as data files of invented orders and labelled local-fixture payments | One command registers a queue that holds: each band, each value group, a first-time international buyer, an order that changes during review, a locked case, a refundable cancelled order, an order with notes that contain an instruction, and one with missing facts. Every record is labelled synthetic or local fixture |
| 2 | **Demo store script.** It registers orders through the public order route as a signed-in demo reviewer, and sends signed local-fixture events to the webhook receiver | Running it twice changes nothing the second time. It refuses to run against a database that holds anything not labelled as demo data |
| 3 | **Containers** for the desk application and the webhook receiver, beside the database | From a clean copy, one documented command starts all three and seeds the store, with no private data and no keys. The cookie's Secure flag is off only for the local address |
| 4 | **TB-1 to TB-4,** as [the demo entry task](s1-demo-entry.md) sets them | Its own "done when" lines |
| 5 | **A reset command** for the local demo | It rebuilds the demo database from the seed. It refuses any database that is not the demo one |

### 2. Allowed files

`scripts/` (new demo store, seed and reset scripts), a new seed folder of invented data, a `Dockerfile`, `docker-compose.yml`, `compose.local.yml`, `.env.example` (names only), `api/services/demo_sessions.py`, `api/routes/demo.py`, their tests, `docs/REPRODUCIBILITY.md`, and, last, `docs/PROGRESS.md` and `docs/REQUIREMENTS.md`.

### 3. Out of scope

Screens. Hosting (package 11). Any Razorpay or provider key. Real customer data. Historical or model files in an image.

### 4. Checks

```text
python scripts/check_docs.py
python scripts/run_tests.py --public
```

And, in CI, a job that builds the containers, runs the one command, and reads the seeded queue through the API.

### 5. Completion records

`docs/REQUIREMENTS.md`: FA-46 and FA-47 merged, TB-1 to TB-4 fixed.
