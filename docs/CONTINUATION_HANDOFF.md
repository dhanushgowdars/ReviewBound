# Continuation handoff — M2 premium experience

**Recorded:** 3 December 2026. Phase 4 PR #8 is merged into `main` at `5e36dc2b479f8d6c44e318893624f6d4d1b904b4`. Read [REMAINING_DELIVERY_ROADMAP.md](REMAINING_DELIVERY_ROADMAP.md), [REPOSITORY_READINESS_CHECKLIST.md](REPOSITORY_READINESS_CHECKLIST.md), [PROGRESS.md](PROGRESS.md), and [PHASE_4_RESULTS.md](PHASE_4_RESULTS.md) before resuming. This handoff starts M2; final-test rows/labels remain closed and provider operations remain separately authorized.

## Preservation checkpoint and next product structure

The next checkpoint preserves the previous M2 implementation before the newly approved workflow redesign. It is a checkpoint, not owner visual acceptance; the current UI must not be described as approved. The next product structure is **Investigations | Run Summary | Policy Lab | Evidence**, with Investigations becoming the default and primary workflow. Overview will be removed from primary navigation during the next phase, and model evaluation will become supporting proof.

The four files under `docs/design-references/` — `overview-approved.png`, `investigations-approved.png`, `policy-lab-approved.png`, and `evidence-approved.png` — are the approved visual targets for the next branch once supplied. Changes in that phase remain subject to owner screenshot review.

## Case-review restructuring — uncommitted

Owner authorized implementation directly on `product/premium-experience` because the M2 work remains uncommitted. The current frontend now uses **Investigations | Run Summary | Policy Lab | Evidence** as its primary structure. Investigations is the default workflow; Run Summary is limited to replay-supplied operational values; Policy Lab is supporting validation; Evidence presents the existing Razorpay Test Mode API under the approved label. Overview source and tests remain preserved for reference and reusable logic, but Overview is not primary navigation.

The redesign is validated by frontend tests, typecheck, production build, `git diff --check`, and focused Policy Lab/Evidence browser flows. It is not owner visual acceptance, remains uncommitted, and still requires owner screenshot review against the supplied references.

The running Vite review URL is `http://127.0.0.1:4173`. Eight current desktop/mobile screenshots are in `docs/review-screenshots/`. The frozen Policy Lab release loads through a separate local API at `127.0.0.1:8011`; stored Test Mode receipts load from the existing API at `127.0.0.1:8000`. The documented prepared replay ID is absent from this live replay API (`GET /cases` returned 404), so loaded Investigations, real decision/reveal and refresh durability remain unverified in the current running setup. The screenshots are review candidates only.

## Live investigation gate — 4 December 2026, uncommitted

Vite `http://127.0.0.1:4173` uses the existing API on port 8000 for replays and cases. That API's `reviewbound_f11_provider_20261203` database has no prepared replay. The documented smoke ID is absent there. A separate prior acceptance database contains replay `813f5460-aef6-5f69-9dca-36d9c50cb04c` at cursor 3168 with 31 released cases, 3 decisions, and 3 reveals; these counts were independently checked read-only. It was not changed.

The uncommitted source now includes a read-only replay summary endpoint, persisted per-case decision/reveal status, a current-page **Review next released case** action separate from playback advancement, and Run Summary server totals. Frontend tests 63/63, typecheck, production build, focused backend test 1/1, API compile, and `git diff --check` pass. The existing port-8000 process has not loaded the new source. Populated browser screenshots and a live decision-before-reveal/refresh run are still pending. An isolated copy of an existing prepared ReviewBound replay database, a separate API, and decision/reveal writes to that copy require owner authorization; do not mutate the historical acceptance or provider databases.

## Repository and gate

- Phase 4 closure baseline: `main` at `5e36dc2b479f8d6c44e318893624f6d4d1b904b4`; preserved branch: `phase4/policy-lab-test-mode`. M2 branch: `product/premium-experience`, created from the merged `main` baseline.
- Exact `git status --porcelain=v1 -uall` at handoff:

  ```text
   M api/services/policy_lab.py
   M docs/PROGRESS.md
   M pipeline/build_policy_lab.py
   M tests/test_policy_lab_api.py
   M tests/test_policy_lab_artifact.py
   M web/tests/decision_reveal.spec.ts
  ?? docs/CONTINUATION_HANDOFF.md
  ?? docs/PHASE_4_RESULTS.md
  ?? docs/REMAINING_DELIVERY_ROADMAP.md
  ?? docs/REPOSITORY_READINESS_CHECKLIST.md
  ?? tests/test_phase4_integration.py
  ```

- M1/P4-T9: the ordinary independent snapshot durability subgate passed, and the candidate fresh checkout passed the complete backend gate (195/195, zero failures/errors/skips, 88.362s) plus the six remaining stateful browser cases (4/4 decision/reveal, 2/2 missed cases). **Independent review and PR closure remain pending; the implementation candidate and five-file documentation checkpoint are committed locally, with no push or merge.** The gates were separate preserved runs, which collectively provide the recorded acceptance evidence.
- M1/Phase 4 is closed for this checkpoint: F10 reconstruction/provenance, fresh-checkout gates, F11 real delivery/reconciliation, resilience tests and the real-receipt evidence view were reviewed and merged in PR #8. M2 now begins with the premium frontend foundation; no recovery or validation suite is to be restarted.

## M2 premium frontend foundation — 3 December 2026

- Current owner-approved M2 design direction: white main canvas and cards, light grey navigation, dark slate text and a restrained blue accent. The earlier dark preference is superseded. Retain React/TypeScript/Vite, API request ownership and the existing Investigator, Policy Lab and Test Mode workflows. Visual acceptance of the uncommitted revision remains pending owner review.
- Required evidence: actual API-backed Overview states, explicit loading/unavailable states, populated desktop/mobile screenshots, focused frontend tests, typecheck and production build. Do not fabricate metrics or activity; keep historical replay, development validation and provider Test Mode contexts separate.
- Presentation constraint: the required submission video is five minutes.

## F11 provider evidence — 3 December 2026

- Owner-supplied screenshot evidence records Razorpay Test Mode selected; the dedicated webhook URL `https://witch-benefit-passes-anthony.trycloudflare.com/webhooks/razorpay`; status Enabled; and selected events `payment.authorized`, `payment.captured` and `payment.failed`. Observed 3 December 2026. This is owner-supplied dashboard screenshot evidence, not an API inspection. No secret, signature, customer contact data or full raw payload is recorded.
- The exact provider attempt created one 100-paise INR order, completed one owner Checkout attempt, and received two signed provider events for the same order/payment. The dedicated database is scoped as `test` / `provider_test_mode` and its stored account fingerprint matches the configured account fingerprint.
- The tracked one-shot command `python -m pipeline.reconcile_test_mode_events --limit 2` returned `applied=1`, `evaluated_no_change=1`, and zero retryable, stale or terminal results. The final entity state is captured; no error code is stored.
- Using the tracked API and Vite proxy with the dedicated database, existing Chrome displayed both real receipts as `Verified applied` / authorized and `Verified no change` / captured, showed the configured provider Test Mode notice, excluded benchmark content and showed no human notes. No mocked responses or note mutation were used.
- Explicit F11 provider-delivery and evidence-view clauses are evidenced. Local invalid-signature, duplicate, same-entity concurrency, rollback, lease, retry, restart, lost-response and out-of-order clauses remain supported by the tracked automated tests; no additional real payment is required. Phase 4 is not declared closed; independent review remains required.

## Accepted evidence and execution requirements

- Backend: `.venv\Scripts\python.exe -u -m unittest discover -s tests -v` is the authoritative command shape; 195/195, zero skips, reported from a prepared environment with **12 isolated process-local PostgreSQL URL assignments**, `REVIEWBOUND_P3_T5_ARTIFACT_DIRECTORY=artifacts/p2_t2_lightgbm_full`, and a Python 3.14 process-local `tempfile.mkdtemp` inherited-permission launcher (`tempfile._sanitize_params` four-value unpack; `os.mkdir(path, 0o777)`). The recorded command alone omits that launcher and therefore is not a complete reproduction recipe. `compileall` passed. The protected pre-existing temporary child must not be cleaned.
- Frontend in `web`: `npm run typecheck` passed; `npm test -- --run` passed 57/57 across 6 files using the thread worker pool, one worker and no file parallelism after fork-worker `spawn EPERM`; `npm run build` passed (Vite, 25 transformed modules).
- Browser: `npm run test:e2e -- tests/decision_reveal.spec.ts` 4/4; `npm run test:e2e -- missed_cases.spec.ts` 2/2; `npm run test:e2e -- tests/policy_lab.spec.ts` 2/2; `npm run test:e2e -- tests/test_mode.spec.ts` 1/1. These separate prepared-fixture runs collectively provide the recorded browser evidence. Their success output is preserved in the 3 December session logs; no screenshots, traces or result directories are claimed.
- Focused reconstruction/API checks: 23 passed; the latest Policy Lab API/artifact review correction suite is **reported** as 33 passed. Preserve command/output evidence and verify its exact invocation before using it as a closure gate. Focused Phase 4 PostgreSQL integration passed 1/1. Earlier 183/183 backend and 7/7 browser results are pre-incident observations.

## Reconstructed local artifacts

These are ignored local paths, not supplied by Git. SHA-256 values below were read-only recomputed at this handoff; do not equate reconstructed bytes with historical preprocessor or release bytes.

| Relative path under repository | SHA-256 |
| --- | --- |
| `artifacts/p1_t5_full/run-1/evaluation_report.json` | `f5842a00b722b1f12fd9af2300ffee905e350b108b3976c87ef8ca8b0bb3456e` |
| `artifacts/p2_t2_lightgbm_full/evaluation_report.json` | `50d0fb9ad673f12d021402eccbb88b8208e2b7736f314f5ec89fade7ee76b3f6` |
| `artifacts/p2_t2_lightgbm_full/full_preprocessor.joblib` | `e093cf2bd4ca0fdbac256d83928f58660438836e9ad94b9e81f7a3dbbbb92cce` |
| `artifacts/p2_t2_lightgbm_full/lightgbm_selected.joblib` | `0d1a1f6a5db266b2b49d6fc7611a32bf6516c0a6d0c30a579976f2de0bf61234` |
| `artifacts/p2_t2_lightgbm_full/search_prefix_preprocessor.joblib` | `9b5b6f1b2cb46ab57e20e687eef47467cd72833f84b69742d85ad53e5027fd12` |
| `artifacts/p2_t2_lightgbm_full/training_manifest.json` | `c7df48499b91a8d452fe13ec029cdeeb34b1e6aa79de1f6cc6ba2461684b41de` |
| `artifacts/p2_t3_stability_full/evaluation_report.json` | `7a624b99df8e3b1378628b64b9a7bc2a022bd8418c7ccd802660c3ec65d888d2` |
| `artifacts/p2_t4_selection/analysis.json` | `79c413794d221be9861167319a25dd480f7bfaeb544119a3a04d3e3e173f2952` |
| `artifacts/p2_t4_selection/daily_checkpoint.json` | `5df57c1b272e46e02a2e528107c25cf850982c04bcfe2a10eb26cb06eb8677b3` |
| `artifacts/p2_t4_selection/run_manifest.json` | `e9a47d9eac0337814f9f4fbd38bfe1370e3e0509786737b4ed8c010bc756aaca` |
| `artifacts/p4_t6_policy_lab/release.json` | `11c65905a087894386168fd78011f0a8145631a611f2bd55eed676cd9b155652` |

Reconstructed release canonical digest: `3d982c3b1886e1c70f190086bf61c910a676f5634af07780da70e90d5538d0d2` (previously independently recomputed; **not recomputed during this handoff**). Historical release raw/canonical: `395d8ddc48c7856a72ce13c8b3ad773f51662631d6f521703fbb94be33c030d1` / `5dab9b3dd0001f6406dff81feb03aff09e3f6d02c255f6258810ab39a8d9afd9`. Historical preprocessor SHA-256: `849525aaf44237bfc9dfb7045d182bb23d41d0540a6692b07cc553c2d3107e52`. Frozen model is byte-identical; selected-score digest is `4f601332e2a68c024177ca064c0a5f19f58d1f1040189f35d422df9a22d10822`, independently recomputed earlier and **not stored in release.json**. Checkpoint semantic digest is `7b6dcfb934cf21865f897c4ce461bd5873217f6829bc0b09900c96e6b29e29d4` (earlier verification).

## Preservation, publication and commit scope

- Implementation candidates are committed through `469872e65eb6ec9e223e40ed4c943a92cbddcd66`; the five-file documentation checkpoint is committed locally with the requested message. PR review/closure and push remain pending. Preserve all ignored artifacts, databases and evidence.
- Existing local resources and databases remain preserved. Fresh validation used healthy `reviewbound-p4-t9-postgres` at `127.0.0.1:55440` and the isolated browser databases recorded in `PHASE_4_RESULTS.md`; no provider or final-test operation occurred.
- Public release redistribution permission remains unresolved. The release is ignored and must not be force-added or published merely because its aggregate schema was reviewed. A plain clone cannot obtain it without an approved external bundle or publication decision.
- Frozen LightGBM model, 626 iterations, fixed `daily-top-share-v1` 1% policy, and historical versus reconstructed identity boundaries remain unchanged. Final-test rows/labels are closed. The current Provider/Test Mode evidence remains separate from benchmark data. Preserve every ReclaimRail resource.
- **No deletion or cleanup:** preserve the dirty worktree, ignored artifacts, reconstruction staging, databases, browser evidence and protected temporary child. No reset, restore, stash, prune, junction, broad move, or cleanup. M2 begins in a new chat only after M1 review, commit, push and PR closure.
