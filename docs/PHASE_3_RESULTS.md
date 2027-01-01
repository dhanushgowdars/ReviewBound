# Phase 3 integration verification and gate evidence

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](README.md).


**Verification date:** 30 November 2026

**Implementation reviewed:** `ba6eb1f9b5135d1509cd3962a32818efc187e31a` (`phase3/investigator-workflow`)

**Implementation tree:** `5124308aba1de3818400e2960affa9adf179dba9`

**API tree:** `e3dab64b1d2da649f3ec7441436215455c27cd39`

**Frontend source tree:** `6cc469291f8c97d2d30d980f5191aa2b2fdc5601`

**Result:** all local P3-T9 requirements passed. The Phase 3 gate passes locally and awaits owner review before the single Phase 3 pull request.

This report covers only P3-T9 integration verification. It does not open a pull request, merge, tag, begin Phase 4, access final-test labels, retrain a model, rerun Phase 2 experiments, or claim the complete ReviewBound project is finished.

## 1. Clean-checkout setup

The reviewed implementation was checked out detached at the exact commit above:

```powershell
$checkout = Join-Path ([System.IO.Path]::GetTempPath()) 'ReviewBound-P3-T9-ba6eb1f'
git worktree add --detach $checkout ba6eb1f9b5135d1509cd3962a32818efc187e31a
git -C $checkout rev-parse HEAD
git -C $checkout status --short
```

Permitted ignored `data` and `artifacts` directories were exposed to the checkout through local junctions. No raw file or artifact was copied into Git. The separate backend environment was ultimately kept at ignored `data/processed/p3-t9-backend-env`; the frontend environment was installed at the clean checkout's ignored `web/node_modules`:

```powershell
py -3.14 -m venv data/processed/p3-t9-backend-env
data/processed/p3-t9-backend-env/Scripts/python.exe -m pip install --disable-pip-version-check -r requirements.txt
data/processed/p3-t9-backend-env/Scripts/python.exe -m pip check
Set-Location $checkout/web
npm ci --ignore-scripts
npm ls --depth=0
```

Observed runtime and principal pins:

- CPython 3.14.7; all `requirements.txt` pins installed and `pip check` reported no broken requirements.
- LightGBM 4.6.0, scikit-learn 1.9.1, NumPy 2.5.5, FastAPI 0.165.0, Pydantic 2.14.4 and Psycopg 3.3.9.
- Node 24.19.0 and npm 11.6.1.
- React/React DOM 19.3.1, TypeScript 7.0.2, Vite 8.4.0, Vitest 5.1.2, Playwright 1.65.1 and `pg` 8.23.1.
- PostgreSQL image/version remains 17.11; Docker engine reported 28.5.1.

The first `npm ls --depth=0` was issued from the checkout root and inspected an unrelated parent package. The correctly scoped command from `web` passed with the dependency tree above.

## 2. Integrity identities

| Input | SHA-256 |
| --- | --- |
| `docs/blueprint.md` | `e5a09f0bb58feaa93be523e84c58a23b51d252dbffa373872caf723112f7e53b` |
| `requirements.txt` | `9158e3b579894eed49e45e8cdcc62ec9dba52b5588fefd463db523f1e72a63cf` |
| `web/package-lock.json` | `327d10c1943c1ff2ca97a2a57a9adb81da18307e429f0cb5b26e2bfcf5b1773e` |
| migration `0001` | `c1a13249635b9347c2bcdf1b692499906a07ba36f81a8949f08e7711aad5b29b` |
| migration `0002` | `9ee16967ea70d143427e79c627e51d4f7c1d65e92b233c05048a23420b9710f5` |
| migration `0003` | `34904ca4474694466d4c215ddf2020f59b49bf7cd8d7ef7af30e16c159b18638` |
| transaction CSV | `3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642` |
| identity CSV | `b63c725d8377be90a995268d97f347c17d456b95db45807adcf9f59cd603c37c` |
| frozen LightGBM | `0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234` |
| frozen preprocessor | `849525aaf44237bfc9dfb7045d182bb23d41d0540a6692b07cc553c2d3107e52` |
| selected-policy manifest | `d0fef32def26acbcd69c252b185f3190174183deffcb68803859d2e2a32e72de` |
| `core/features.py` | `a0b3f45c0d457dfe0c32ace3e49180e7a885c73f55a7abe81feee733be0b4a08` |
| `core/review_policy.py` | `7d97ca89e5c34a1a1e2f5bea80b59932c1f14e8a1ddc5fb147d77fa4e33855fa` |
| `pipeline/preprocess.py` | `98a22b5b0449c7354c4003e6f427ce621707e5e2396653527c3c2e0cee7c0387` |

Both fresh gate databases recorded migrations `0001`–`0003` with exactly the checksums above. Runtime verification confirmed LightGBM 4.6.0 at 626 iterations, the serialized preprocessor, and `daily-top-share-v1` at `floor(0.01 * daily volume)`. No fit, search, calibration or final-test access occurred.

## 3. Disposable databases and commands

Only these fresh P3-T9 databases were created:

- `reviewbound_p3_t9_test`
- `reviewbound_p3_t9_destructive`
- `reviewbound_p3_t9_smoke_gate`
- `reviewbound_p3_t9_full_gate`

The local password was read from the existing ReviewBound PostgreSQL container into a process-local variable and was never printed or committed. In the commands below, `<dsn>` means the corresponding ignored local PostgreSQL DSN.

```powershell
docker exec reviewbound-p3-postgres createdb -U reviewbound_p3_user reviewbound_p3_t9_test
docker exec reviewbound-p3-postgres createdb -U reviewbound_p3_user reviewbound_p3_t9_destructive
docker exec reviewbound-p3-postgres createdb -U reviewbound_p3_user reviewbound_p3_t9_smoke_gate
docker exec reviewbound-p3-postgres createdb -U reviewbound_p3_user reviewbound_p3_t9_full_gate

python -m pipeline.prepare_replay --database-url <smoke-dsn> `
  --replay-key p3-t9-clean-smoke --kind smoke --start-day 102 --end-day 103 `
  --expected-events 6267 --transactions data/raw/train_transaction.csv `
  --identity data/raw/train_identity.csv --artifacts artifacts/p2_t2_lightgbm_full

python -m pipeline.prepare_replay --database-url <full-dsn> `
  --replay-key p3-t9-clean-full --kind full --start-day 102 --end-day 140 `
  --expected-events 115790 --transactions data/raw/train_transaction.csv `
  --identity data/raw/train_identity.csv --artifacts artifacts/p2_t2_lightgbm_full
```

The smoke preparation took 21.3245744 seconds; the full preparation took 74.0049664 seconds. Each was a new snapshot (`existing: false`), sealed only after exact reconciliation, and left its playback cursor at 0. The process working-set probes remained unavailable (`null`); observed available physical memory was approximately 1.88 GB after smoke preparation and 1.40 GB after full preparation.

All 62 smoke explanations were attached through `prepare_model_explanations_from_csv` in bounded batches of 32. The ignored durable checkpoint was `data/processed/p3-t9-checkpoints/smoke-explanations.json`. Aggregate result: 62 inserted, digest `c27f2aaa406f570fc9bb583603adc34c1cd354ba6ac9018174dbb6fe3489f80a`, maximum raw-margin reconciliation error `1.9317880628477724e-14`.

## 4. Backend, schema, SQL and concurrency verification

The new `tests/test_phase3_integration.py` uses synthetic data only and traverses the real FastAPI/service/repository/PostgreSQL path. It verifies sealed cursor 0; active missed-case and premature completion rejection; exact duplicate advancement; closed-day queue visibility; read-only cursor stability; direct reveal rejection before decision without restricted-outcome SQL; reasoned decision and explicit reveal; application recreation; final completion; completed-only missed release; OpenAPI ordinary-schema isolation; audit provenance; and post-completion rejection of saved retries.

Focused result:

```text
python -m unittest discover -s tests -p test_phase3_integration.py -v
1/1 passed in 7.921s
```

Final full command used every required database variable, the destructive DSN and `REVIEWBOUND_P3_T5_ARTIFACT_DIRECTORY=artifacts/p2_t2_lightgbm_full`:

```text
python -m unittest discover -s tests -v
133/133 passed in 95.297s; no skips
```

The complete suite proves:

- ordinary responses and ordinary OpenAPI schemas are label-free; ordinary SQL observers do not see the restricted outcome table;
- intentional reveal and completed-only missed release remain separate, explicit contracts;
- reads never advance playback and queue visibility follows a fully closed replay day;
- exact duplicate and competing advancement have one durable position;
- decision, reveal and completion idempotency have one durable record/audit;
- controlled separate-connection completion-versus-decision/reveal orders serialize on the replay lock;
- injected advancement, decision, reveal, intake and completion failures roll back their complete state/audit/idempotency graphs;
- restart/application recreation recovers cursor, provenance, decisions, reveals, audits and completion;
- changing only an undecided selected case's label leaves the complete public missed-case response equivalent, while released unselected missed positives stay correct;
- selected-positive and whole-period-positive totals remain absent from the public schema and UI.

An earlier full-suite attempt produced 132 passes and one environment error because the clean checkout's ignored artifact junction had disappeared; the runtime could not resolve `artifacts/p2_t4_selection/run_manifest.json`. Restoring that ignored junction made the unchanged test pass. This was not a product-source defect.

## 5. Real smoke browser workflow

The browser gate used the fresh clean-checkout smoke replay, Vite on `127.0.0.1:4173`, the unchanged FastAPI application on `127.0.0.1:8000`, Edge/Chromium headless, and PostgreSQL. Because the pinned backend deliberately does not declare Uvicorn or FastAPI's optional server bundle, the allowed integration test supplies a standard-library localhost HTTP/ASGI harness. It is verification infrastructure, not a deployment server or product-source change.

Playback used the integration helper:

```powershell
python tests/test_phase3_integration.py advance <smoke-dsn> <smoke-replay-id> 3166 1000
npm run test:e2e -- decision_reveal.spec.ts
# stop and restart both localhost application processes
npm run test:e2e -- decision_reveal.spec.ts --grep "fresh application processes"
python tests/test_phase3_integration.py advance <smoke-dsn> <smoke-replay-id> 6267 1000
npm run test:e2e -- missed_cases.spec.ts --grep "active review stays"
# stop and restart both localhost application processes
npm run test:e2e -- missed_cases.spec.ts --grep "fresh application processes"
```

Observed browser results:

- decision/reveal actions: 3/3 passed in 7.4s;
- fresh-process active-state recovery: 1/1 passed in 4.1s;
- completed-period missed-case flow: 1/1 passed in 2.9s;
- fresh-process completed recovery and saved-mutation rejection: 1/1 passed in 2.7s after one test-fixture correction described below.

The pre- and post-restart aggregate was identical: cursor 3,166, three decisions, three reveals, three decision audits, three reveal audits, 62 explanations and receipt digest `d2171bcb02098a98aefd6d645f068d35`. The browser retained **IEEE-CIS historical replay** and **uncalibrated risk score**, opened cases without cursor movement, rejected direct reveal before decision, recovered all decisions/reveals after process recreation, and retained frozen model/preprocessor/policy provenance.

After final playback and explicit completion, a second process restart recovered the completed screen. Advancement returned `409`; all six saved decision/reveal keys were retried with their reconstructed public request bodies and returned `409`; decision/reveal counts remained three each; the completion audit remained exactly one; and public reconciliation still omitted `selected_positive_rows` and `total_positive_rows`.

The first saved-retry reconstruction sent the internal canonical payload rather than the public request shape and received `422`. Inspecting only JSON key names showed that the internal decision payload contains action/reason while the public body also requires `replay_id`; reveal's internal payload is empty while its public body requires `replay_id`. Correcting the test fixture to reconstruct that public body produced the required `409` for all six retries without weakening the assertion.

## 6. Smoke aggregate reconciliation

| Field | Fresh P3-T9 result |
| --- | ---: |
| Declared days | 102–103 |
| Complete days | 2 |
| Events / scores | 6,267 / 6,267 |
| Final cursor / state | 6,267 / completed |
| Frozen selected queue | 62 |
| Queue ID SHA-256 | `0bab3c8050e6946030ab66d4cef88c67840fe5c365c95cddf5eeadee26837b85` |
| Decisions / reveals | 3 / 3 |
| Completion audits | 1 |

Offline-only outcome reconciliation was 42 selected positives + 160 released unselected positives = 202 total positives. These are aggregate acceptance values, not public response fields. No queue ID, missed-case ID or benchmark row was printed or committed.

## 7. Independent full gate evidence

Full playback called the unchanged `CaseQueryService.advance` once per ordinal. The verification helper retains one physical connection to avoid Windows connection-setup overhead, but every call still executes the production transaction, replay-row lock, expected/target validation, update and acknowledgement. It never performs a direct cursor update.

The first process printed checkpoints 5,000 and 10,000, then was intentionally interrupted. A read-only query found the exact durable cursor at 12,431 because additional acknowledged calls committed while the interrupt was delivered. The restarted command reported `playback_start=12431` and resumed from that value through 5,000-event reporting stages to 115,790. Production `PeriodCompletionService.complete` then committed completion.

```powershell
python tests/test_phase3_integration.py advance <full-dsn> <full-replay-id> 115790 5000
# interrupt after a printed checkpoint; inspect durable cursor
python tests/test_phase3_integration.py advance <full-dsn> <full-replay-id> 115790 5000
```

| Field | Fresh P3-T9 result |
| --- | ---: |
| Declared days | 102–140 |
| Complete days | 39 |
| Events / scores | 115,790 / 115,790 |
| Final cursor / state | 115,790 / completed |
| Frozen selected queue | 1,143 |
| Queue ID SHA-256 | `436083f27b684e131e5f836c4581a747dc88df53b47488f23507c91587427785` |
| Completion audits | 1 |

Offline-only outcome reconciliation was 542 selected positives + 4,009 released unselected positives = 4,551 total positives. The queue digest exactly matches the frozen 1% evidence. The full replay was independently prepared and played in P3-T9; this is new evidence, not a citation of the earlier P3-T8 runs. Total playback wall time was not captured as one timer because the deliberate interruption divided it into two processes; checkpoint and durable-cursor evidence is complete.

## 8. Frontend verification

Final clean-checkout result:

```text
npm run typecheck                 passed
npm test                          28/28 passed in 5.44s
npm run build                     passed in 182ms
                                  23 modules; 251.48 kB JS / 10.06 kB CSS
```

The first sandboxed Vitest invocation could not spawn workers (`EPERM`) and ran zero tests. The unchanged command outside that execution restriction passed. Typecheck and build had already passed in that first command. No dependency or test configuration was changed.

## 9. Preservation and generated outputs

- Original `reviewbound_p3_replays` full and smoke snapshots remain active at cursor 0 with expected counts 115,790 and 6,267.
- The existing restart fixture was not a P3-T9 test target and retains its existing recorded row/state.
- Previous evidence databases were not truncated, rewritten or used as P3-T9 gate targets.
- Final-test rows and labels remain closed.
- The frozen model, preprocessor, feature schema and 1% policy are unchanged.
- Every observed unrelated container remains exited or created as before; all unrelated networks, volumes and data remain present. No unrelated resource was started, stopped, restarted, deleted or modified.
- Docker Desktop had to be started because its engine was initially unavailable. Only `reviewbound-p3-postgres` was explicitly started. No Docker teardown, prune or volume removal was used.
- Ignored outputs include the two isolated environments, `web/node_modules`, `web/dist`, Playwright cache/results, preparation/explanation checkpoints, raw data, artifacts and disposable PostgreSQL data.

Two attempts to bootstrap a venv inside the system-temp checkout failed because Python 3.14 `ensurepip` could not copy its bundled wheel under the managed filesystem sandbox, including after redirecting its temp path. The repeated-failure rule was applied: work paused, the direct failing step was inspected, and the root cause was confirmed as filesystem policy. Running the unchanged bootstrap outside that restriction succeeded. Windows later removed the temp checkout's venv `python.exe`; placing the separate environment under ignored workspace data resolved that environment-lifetime issue. No product source was changed.

## 10. Phase 3 gate assessment

| Criterion | Assessment | Evidence |
| --- | --- | --- |
| Validation-only frozen replay | Pass | Fresh smoke/full preparations, exact periods/counts/hashes, cursor 0 after sealing; final-test closure retained. |
| Queue and grounded case inspection | Pass | Closed-day visibility, persisted explanation/provenance, required UI labels, read-only cursor stability. |
| Reasoned immutable decision | Pass | Three browser actions; idempotency, concurrency, audit and rollback suites. |
| Reveal only after decision | Pass | Direct browser/API reveal returned `409` without label/SQL access; explicit post-decision reveal persisted once. |
| Restart/reconnect durability | Pass | Fresh application processes recovered identical cursor, provenance, receipts, audits and completed state. |
| Irreversible completion and missed release | Pass | Explicit final-cursor completion, one audit/idempotency record, completed-only period-scoped release, all later mutations `409`. |
| Selected undecided outcome protection | Pass | Public schema omits selected/whole-period positive totals; paired-fixture response-equivalence regression passes. |
| Label-safe schemas and SQL | Pass | Ordinary response/OpenAPI recursive scans and query observers pass; intentional reveal/release contracts remain separate. |
| Duplicate/concurrency/rollback | Pass | Full suite's bounded controlled races and injected failures pass; no partial state/audit/idempotency graph. |
| Independent full replay | Pass | Fresh 39-day/115,790-row service playback with interruption recovery, exact 1,143 queue and frozen digest. |
| Required automated/browser checks | Pass | Backend 133/133, frontend 28/28, typecheck/build, and all decision/reveal/missed/restart browser cases passed. |
| Preservation/scope | Pass | Only five P3-T9-allowed tracked files; blueprint/decisions/product source/dependencies/frozen assets/resources unchanged. |

## 11. Limitations and scope boundary

- This is a local historical IEEE-CIS validation replay, not production authentication, multitenancy, deployment or a live payment action system.
- Scores remain uncalibrated risk scores. Masked attributes and history keys remain proxies, not verified identities or causal explanations.
- Positive totals in this report are offline aggregate acceptance evidence only. No financial savings are claimed.
- The standard-library HTTP harness is local verification infrastructure only; deployment/server selection remains outside Phase 3.
- Process working-set metrics were unavailable, and total full-playback elapsed time was not captured across the deliberate interruption.
- Policy lab, cost scenarios and Razorpay Test Mode integration remain Phase 4 work. Final-test evidence remains a later frozen gate.

**Phase 3 gate passes locally. Pushed P3-T9 evidence still requires owner review before opening the single Phase 3 pull request.**
