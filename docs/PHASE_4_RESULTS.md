# Phase 4 integration verification and gate

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](README.md). Phase 4 was subsequently reviewed and merged ([progress log](PROGRESS.md)).


**Task:** P4-T9
**Date:** 3 December 2026
**Candidate:** `469872e65eb6ec9e223e40ed4c943a92cbddcd66`
**Verdict at this date:** **fresh-checkout functional gates passed; F10 complete; F11 real delivery verified with tracked resilience evidence; Phase 4 partial pending review.** The ordinary durability subgate and separate fresh-checkout backend/frontend/browser runs passed. The current F11 provider run and real-receipt evidence-view check are recorded below. Their separate execution is the recorded evidence; the specification does not require an uninterrupted combined invocation.

## F11 requirement-to-evidence mapping — 3 December 2026

| Explicit requirement | Evidence | Result |
| --- | --- | --- |
| Server `provider_test_mode` configuration and matching account scope | Process-local Test Mode configuration; stored account fingerprint matched the configured fingerprint; dedicated database only | Pass |
| Owner-authorized dashboard endpoint/event configuration | Owner-supplied screenshot evidence: Test Mode selected; `https://<temporary tunnel host>/webhooks/razorpay`; Enabled; `payment.authorized`, `payment.captured`, `payment.failed`; observed 3 December 2026. This is not API inspection. | Pass |
| One minimal Test Mode order and simulated payment | One HTTP 200 order response for 100 paise INR; owner completed one Checkout attempt; no second order | Pass |
| Provider delivery, event identity and order/payment correlation | Two persisted signed receipts: `payment.authorized` and `payment.captured`, correlated to the created order/payment | Pass |
| Reconcile to current provider state when available | One tracked `reconcile_test_mode_events --limit 2` invocation: two read-only payment fetches; one `applied`, one `evaluated_no_change`, zero failures; final entity state captured | Pass |
| Persisted processing/audit evidence | Two `receipt_received/signature_valid` audits plus `provider_snapshot_applied` and `non_regressing_state`; receipt attempts are 1 with no errors | Pass |
| Separate Test Mode evidence view | Real database-backed API/Vite/Chrome check displayed both receipts, authorized/captured states, provider Test Mode labeling, captured entity state and no benchmark content; no mocks or notes | Pass |
| Local resilience clauses | Existing tracked automated tests cover invalid signature, duplicate/conflict, concurrency, rollback, lease/retry/exhaustion, lost response, restart/recreation and delayed/out-of-order non-regression | Pass via automated evidence |

These are the explicit contract requirements; a separate real provider failure pattern or an additional real payment is not required and was not attempted. Browser Checkout callback success remains distinct from webhook evidence; capture is claimed only from the persisted `payment.captured` event and reconciled captured state. F11 evidence is complete for the recorded attempt, but Phase 4 remains open pending independent review.

## Razorpay dashboard configuration evidence

The project owner supplied screenshot evidence observed 3 December 2026 showing Razorpay Test Mode selected, the exact dedicated webhook URL `https://<temporary tunnel host>/webhooks/razorpay`, status Enabled, and the selected events `payment.authorized`, `payment.captured` and `payment.failed`. This is owner-supplied screenshot evidence, not an API inspection. No secret, signature, customer contact data or full raw payload is recorded.

## Evidence view with real provider receipts

The existing tracked API and Vite proxy were launched with process-local configuration for `reviewbound_f11_provider_20261203`; no source or frontend changes were made. Existing Chrome, without mocked responses, displayed two real receipts: `Verified applied` / authorized and `Verified no change` / captured. The view displayed the configured provider Test Mode notice, the captured provider state, and no benchmark/replay content. Both details reported no human notes, and no note route was called. This verifies the separate evidence view against the real receipts and preserves the database/account/source scope.

## Fresh-checkout validation — 3 December 2026

Fresh checkout: `<project folder>\ReviewBound-P4T9-Fresh-469872e`. It was checked out at candidate `469872e65eb6ec9e223e40ed4c943a92cbddcd66`; tracked source remained clean and its explicitly preserved untracked `release.json` remained in place.

- Backend command shape: `.venv\Scripts\python.exe -u -m unittest discover -s tests -v`, with the runtime-only inherited-temp launcher recovered from the four 3 December session logs. The launcher uses the four-value `tempfile._sanitize_params` unpack (`prefix, suffix, directory, output_type`) and `os.mkdir(path, 0o777)`. Result: **195/195 passed, 0 failures, 0 errors, 0 skips, 88.362 seconds**.
- Stateful browser commands: `npm run test:e2e -- tests/decision_reveal.spec.ts` — **4/4 passed, 8.8 seconds**; `npm run test:e2e -- tests/missed_cases.spec.ts` — **2/2 passed, 3.2 seconds**. Earlier fresh-checkout typecheck, Vitest, Vite build and intercepted Policy Lab/Test Mode browser gates were already passed and were not rerun.
- Isolated browser targets: P3-T7 database `reviewbound_p4t9_469_browser_t7_r3`, replay `2a90b9ee-c2d5-5979-a635-f9eab7be8944`, cursor 100 with zero initial decisions/reveals; P3-T8 database `reviewbound_p4t9_469_browser_t8`, replay `13b449dd-9b4c-5697-b4e8-aff64903a15d`, six events at cursor 6 with three decisions and three reveals. Both used reconstructed browser provenance mode.
- Reconstructed provenance used the frozen model SHA-256 `0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234` and reconstructed preprocessor SHA-256 `e093cf2bd4ca0fdbac256d83928f58660438836e9ad94b9e81f7a3dbbbb92cce`; these are not historical preprocessor bytes.
- Release raw SHA-256 remained `11c65905a087894386168fd78011f0a8145631a611f2bd55eed676cd9b155652`; canonical digest remained `3d982c3b1886e1c70f190086bf61c910a676f5634af07780da70e90d5538d0d2`. `git diff --check` passed.
- Preserved browser success evidence is in the local session records of 3 December 2026, which are held privately; no screenshots, traces or Playwright result directories are claimed. The durability records remain under `<project folder>\ReviewBound-P4T9-Durability-20261203`.

This is a clean candidate checkout using an owner-supplied ignored artifact bundle and prepared dependencies; it is not a public-Git clone reproducibility claim, full model reproducibility claim, or dependency installation from scratch. The separate fresh-checkout runs collectively provide the recorded frontend, backend, PostgreSQL and browser evidence required by P4-T9. At the time of this fresh-checkout record, F11 was unverified; the current provider and evidence-view record is documented above and Phase 4 remains open pending review.

## Authorized ordinary durability verification — 3 December 2026

Verification root: `<project folder>\ReviewBound-P4T9-Durability-20261203`. It was absent before execution and was created once; all 206 entries beneath it were checked for reparse-point/link attributes and none were found. No old temporary directory was traversed. The primary repository was not staged, reset, cleaned, or overwritten.

- `source/` contains 140 files: all Git-tracked paths with current working-tree contents plus the five explicitly documented P4-T9 files. `source-manifest.json` records relative path, size and SHA-256; manifest SHA-256 is `09afba1b375318430fc752540a5af67f85d13bd20f9a6712d8fefc1eb4f2878c`.
- `bundle/release.json` is the only copied release input. Primary and bundle raw SHA-256 both equal `11c65905a087894386168fd78011f0a8145631a611f2bd55eed676cd9b155652`; `artifact_digest` equals `3d982c3b1886e1c70f190086bf61c910a676f5634af07780da70e90d5538d0d2`. `bundle/manifest.json` records this identity and publication remains unauthorized.
- From `source/`, `REVIEWBOUND_POLICY_LAB_RELEASE_PATH` was set to the absolute bundle path. The existing primary `.venv` interpreter and installed dependencies were reused; no installation occurred. Imported `api` and `api.main` resolved under `source/`. No model files or raw dataset files were present in the snapshot.
- The tracked in-process API request helper retrieved `GET /evaluations/p4-t6-development-validation-v1` with status 200 and submitted one valid `POST /policies/simulate` with status 200. Release identity, schema, canonical digest, exact scenario value `49087.030`, and assumption-based limitation fields matched. Runtime exit code was 0 and duration was 6,368 ms. The record is `runtime-verification.json` (SHA-256 `3649c5063fda552d2f359e6037903a1d998a35cebd6aa759e834c455b5256d49`). No database, provider, model pipeline or builder operation occurred.
- Final rechecks passed: source manifest hashes, primary/bundle release hashes, reparse scan, and `git diff --check`. Primary Git status remained the pre-existing dirty candidate.

**Evaluation boundary:** this is a local ordinary-snapshot portability check using an existing environment and supplied ignored release, not a fresh clone, dependency installation, public-Git reproducibility test, full model reproducibility test, PostgreSQL/browser clean-checkout run, or public release publication.

## Boundary and incident

The clean-checkout functional gate completed without final-test access, model fitting, tuning, calibration, policy changes, provider/account calls, or payment actions. Policy Lab results remained retrospective development-validation evidence; simulation values remained assumption-based dataset-USD scenarios rather than observed losses or savings.

**Incident: loss of ignored local files during worktree cleanup.**

**Cause.** The detached worktree contained Windows junctions to the primary worktree's ignored `.venv`, `artifacts`, `data/raw` and `web/node_modules` directories. Removing that worktree traversed those junctions.

**Impact.** The contents of the target directories were deleted. Tracked files were not affected.

**Resolution.** Recovery restored:

- `data/raw/train_transaction.csv` and `data/raw/train_identity.csv` from separate local copies, with their expected SHA-256 hashes;
- `.venv` from `requirements.txt`;
- `web/node_modules` from `package-lock.json`.

The controlled reconstruction has since restored the approved reconstructed model, preprocessor, upstream artifacts and release without retraining.

**Verification.** The reconstructed files were checked by size and SHA-256 when they were integrated ([controlled reconstruction](#p4-t9-controlled-artifact-reconstruction)). Historical and reconstructed identities remain separate; the reconstructed files are not claimed to be historical byte matches. The fresh-checkout validation recorded above supersedes the earlier pending-final-clean-checkout status.

## Functional evidence captured before the incident

The detached clean candidate used two isolated PostgreSQL databases, `reviewbound_p4_t9_acceptance` and `reviewbound_p4_t9_destructive`. Migrations `0001` through `0004` applied in order. A validation-only days-102–103 smoke replay sealed 6,267 events, advanced through the real service to cursor 3,168, and supported browser decision/reveal/recovery checks. Existing replay cursors remained unchanged.

Before cleanup, the immutable builder ran twice and returned canonical digest `5dab9b3dd0001f6406dff81feb03aff09e3f6d02c255f6258810ab39a8d9afd9`; the raw release SHA-256 was `395d8ddc48c7856a72ce13c8b3ad773f51662631d6f521703fbb94be33c030d1`. The release had 8 cells, 4 comparisons and 6 marginals, with equal reviewed totals of 562 / 1,143 / 2,299 / 5,773 for both approved rankers. Prohibited-field, amount and confusion reconciliation scans passed. These observations cannot replace the required post-cleanup file-integrity check because the files were absent after the incident.

The new cross-feature integration test exercised the real P4-T7 API against the canonical release, checked approved rankers/capacities/counts and unknown-release failure, reconciled exact Decimal scenario terms, and compared database snapshots to prove evaluation and simulation did not mutate replay, workflow, audit or Test Mode state.

Commands and captured results:

- `.venv\Scripts\python.exe -u -m unittest discover -s tests -v` — **195/195 passed; no skips**, using the corrected inherited-permission temporary-directory launcher and isolated PostgreSQL databases. This was a prepared-environment run, not a clean-checkout run.
- `.venv\Scripts\python.exe -m compileall -q api core pipeline tests` — passed.
- `npm run typecheck` — passed.
- `npm test -- --run` — **57/57 passed across 6 files**, using the thread worker pool.
- `npm run build` — passed; 25 modules transformed.
- `npm run test:e2e -- tests/decision_reveal.spec.ts` — **4/4 passed** against its prepared Investigator fixture.
- `npm run test:e2e -- missed_cases.spec.ts` — **2/2 passed** against its separate prepared missed-case fixture.
- `npm run test:e2e -- tests/policy_lab.spec.ts` — **2/2 passed** against local validation fixtures.
- `npm run test:e2e -- tests/test_mode.spec.ts` — **1/1 passed** against the separate local Test Mode fixture.
- The earlier pre-incident observations remain recorded separately: backend **183/183** and combined browser **7/7**. They were not a single clean-checkout run and do not replace the corrected evidence above.
- `git diff --check` — passed before cleanup.

The earlier P4-T4 provider exercise remains historical and separate. The current F11 provider exercise and dedicated database evidence are documented above; the disposable P4-T9 databases and detached worktree were removed, while the dedicated F11 database remains preserved.

## Gate disposition

F10 and the controlled reconstruction are complete. The ignored artifact tree was verified from the fresh checkout without junctions, and the separate backend/frontend/browser gates are recorded above. F11 real delivery, reconciliation and evidence-view checks are recorded above; Phase 4 remains partial and open pending independent review.

The fresh-checkout durability and functional checks passed as recorded above. The current next action is independent review of the F11 requirement mapping and then the Phase 4 gate decision; no M2 work is authorized before that review.

## P4-T9 controlled artifact reconstruction

The approved controlled reconstruction has been integrated into the primary
checkout. Eight upstream files were copied from the isolated reconstruction
checkout into previously absent primary artifact paths, each with immediate
size and SHA-256 verification. The P4-T6 release was generated once with the
explicit reconstruction mode.

Reconstructed release identity:

- raw SHA-256: `11c65905a087894386168fd78011f0a8145631a611f2bd55eed676cd9b155652`
- canonical artifact digest: `3d982c3b1886e1c70f190086bf61c910a676f5634af07780da70e90d5538d0d2`

Historical release identity remains preserved separately:

- raw SHA-256: `395d8ddc48c7856a72ce13c8b3ad773f51662631d6f521703fbb94be33c030d1`
- canonical artifact digest: `5dab9b3dd0001f6406dff81feb03aff09e3f6d02c255f6258810ab39a8d9afd9`

The release contains 8 cells, 4 comparisons and 6 marginals for 39 complete
days and 115,790 eligible rows. The exact model and reconstructed preprocessor
hashes are stored in release provenance. The selected-score digest is **not** a
`release.json` field: it is the reconstruction compatibility constant and is
independently recomputed from the reconstructed validation IDs and LightGBM
scores by `pipeline/build_policy_lab.py:_digest_scores`; the checkpoint semantic
digest is independently recomputed by `checkpoint_semantic_digest`. Focused
reconstruction and Policy Lab API checks passed 23 tests. The focused
database-backed Phase 4 integration test was run against an isolated synthetic
database in the corrected backend gate.

The ordinary durability subgate and separate fresh-checkout frontend, backend,
PostgreSQL and browser runs pass as recorded evidence. Historical byte-level
identities are not rewritten or described as reconstructed byte matches. F11
provider delivery and reconciliation are now recorded, so complete P4-T9/Phase 4
closure remains pending independent review rather than being claimed here.

## Earlier durability proposal

The model, upstream artifacts and release are ignored local files, so a fresh
Git checkout can verify tracked code, schemas, tests and documentation but
cannot independently load the release without an external artifact bundle.
The proposed mechanism is a clean checkout in a new ordinary directory with no
junctions, followed by an owner-supplied read-only reconstructed artifact bundle
whose manifest carries every expected SHA-256. The test would copy or mount
that bundle only outside the repository, verify hashes before starting the
application, set the release path explicitly, and run the existing release/API
and browser checks against isolated databases. The demonstration UI would load
the verified `artifacts/p4_t6_policy_lab/release.json` supplied by that bundle;
Git would provide the application and test code, not the private model/data.
No checkout, copy, bundle creation or durability test was performed in this earlier proposal section; the executed fresh-checkout evidence is recorded at the top of this file.
