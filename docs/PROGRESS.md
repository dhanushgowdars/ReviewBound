# Progress

**Phase:** 1 — reproducible evidence core. **Next task:** P1-T4 equal-capacity evaluation metrics and review policy. **Code status:** frozen temporal split, point-in-time features, train-fitted preprocessing, and a fixed rule ranking implemented; no model run or final-test label inspection.
**Working branch:** `phase1/evidence-core`. The owner chose one commit and push per Phase 1 task, with one PR at the phase gate; no PR is open for P1-T3.

## Done

- Prepared the ReviewBound starter pack from the owner's locked final blueprint, without changing the blueprint text.
- Saved the approved ReviewBound roadmap in `docs/ROADMAP.md` and recorded the name and scope decisions (P0-T0).
- Defined Phase 0 and Phase 1 tasks and checks. Dataset access, model quality, and payment integration have not been verified.
- Documented the official IEEE-CIS source, owner acceptance requirement, local storage and acquisition steps in `docs/DATA_ACCESS.md`.
- Checked current Razorpay Test Mode/webhook documentation and wrote the separate integration boundary in `docs/RAZORPAY_TEST_MODE.md` (P0-T5 documentation). Account-specific event receipt is pending.
- Added a local-only aggregate dataset inventory script with three passing synthetic fixture tests (P0-T3 implementation).
- Initialized the local ReviewBound Git repository on `main` for the P0-T1 local setup. Verified the blueprint checksum and ignore rules for raw data, processed data, `.env`, and artifacts.
- P0-T1 starter commit `89f40614e5411d4f9fcba7e472b3bc2e4c4dc9f7` was pushed to `origin/main`; a fresh fetch showed `main...origin/main` at `0 0` before P0-T1a branched.
- P0-T1a replaced the inventory tests' Windows-unwritable temporary directories with automatically cleaned directories under ignored `data/processed/`; all three assertions remain unchanged. Task commit: `fix: use writable inventory test fixtures` on `phase0/fix-inventory-tempdir` (hash from `git rev-parse HEAD` after commit).
- PR #1 was merged into `main` as `711aa02ed0d92f117d5b40fafc49a70856e7fe65`. A fresh fetch found local `main` and `origin/main` identical before branching for P0-T2.
- P0-T2 access gate passed as of 26 November 2026: the owner reports accepting the IEEE-CIS terms through Kaggle's Late Submission flow, and both required training CSV paths exist locally. Both are ignored and untracked. No CSV contents were opened in this task. Task commit reference: `docs: record IEEE-CIS data access gate` on `phase0/data-access-gate`.
- PR #2 was merged into `main` as `47a2b8f748482a08fa6214d8ee674c0915822e79`. A fresh fetch found local `main` and `origin/main` identical before branching for P0-T3.
- P0-T3 real-data inventory completed on 26 November 2026 with the existing script. The ignored local manifest reports 590,540 transaction rows, 144,233 identity rows, 446,307 transactions without identity (75.576%), and 20,663 rows with the dataset fraud label. Source hashes, schema, join counts, and relative time bounds are in `docs/DATA_INVENTORY.md`. No raw rows or credentials were committed. Task commit reference: `docs: record real IEEE-CIS inventory` on `phase0/real-data-inventory`.
- PR #3 was merged into `main` as `56aabd41134ec0321ceb3061380d5aff50d8030c`. A fresh fetch showed clean local `main` equal to `origin/main` (`0 0`) before branching for P0-T4.
- P0-T4 defined scoring-time provenance, allowed fields, missing-identity and time-tie rules, chronological 60/20/20 boundaries, daily review policy, equal-capacity evaluation, uncertainty, and a frozen final-test procedure in `docs/FEATURE_CONTRACT.md` and `docs/EVALUATION_CONTRACT.md`. A read-only `TransactionDT` aggregate scan found cuts at 8,745,772 and 12,192,842 relative seconds (354,324 / 118,108 / 118,108 rows). The 120-day negative-label window makes this a retrospective benchmark, not a historical live-training claim. Task commit reference: `docs: define Phase 0 feature and evaluation contracts` on `phase0/finish-feasibility`.
- At the owner's request, recorded Buildathon participant lessons in `docs/PROPOSALS.md`: merchant-impact wording within F8/F10, a required F11 graceful-failure walkthrough example with an audit record, and rehearsal of a missed case and unnecessary review with evidence limits. Return-risk modeling, real abuse-ring claims from masked fields, and Slack alerts remain deferred proposals, not added features. Documentation commit reference: `docs: retain Buildathon feedback lessons` on `phase0/finish-feasibility`.
- P0-T5: the owner confirmed on 26 November 2026 that Test Mode is enabled and the API keys, Webhooks, and Capture and refund settings links are visible in the dashboard. Current official Razorpay webhook setup and endpoint restrictions were checked and recorded in `docs/RAZORPAY_TEST_MODE.md`. This verifies settings access, not key values, capture policy, webhook setup, or event handling. Task commit reference: `docs: record Test Mode feasibility boundary` on `phase0/finish-feasibility`.
- PR #4 merged the Phase 0 branch into `main` as `8b0e2c202b18ca8c38b1a350cd005f44496ad80f`. A fresh fetch found clean local `main` equal to `origin/main` (`0 0`) before branching for Phase 1.
- P1-T1 implemented `pipeline/split.py` and six meaningful split tests. The split uses only relative `TransactionDT`, keeps all equal-time rows in one period, checks the frozen source hash against the written inventory and split boundaries/counts against the evaluation contract, and writes only an aggregate manifest under ignored `data/processed/`. The permitted local run returned 354,324 train, 118,108 validation, and 118,108 final-test rows with disjoint time ranges. No real-file `isFraud` values were used or inspected. Task commit reference: `feat: add frozen temporal split manifest` on `phase1/evidence-core`.
- P1-T2 implemented `core/features.py` with `FeatureReplay.process_timestamp(complete_group)` and `batch_features(rows)`. Both use the same current-row allowlist and strictly earlier transaction history for nonmissing `card1` and complete `(card1, addr1, P_emaildomain)` keys. A whole timestamp group scores against one history snapshot; batch output is returned in input order after deterministic time/ID ordering. Missing keys have missing history; a present key with no prior rows has count 0 and mean missing; prior missing amounts increment transaction count without affecting the observed-amount mean, while a real zero amount yields mean 0.0. Seven synthetic timeline tests passed. No labels, identity fields, raw time, or transaction IDs enter model features. Task commit reference: `feat: add point-in-time feature replay` on `phase1/evidence-core`.
- P1-T3 implemented `fit_preprocessor(train_rows)` and a reusable `FittedPreprocessor.transform(rows)` using the P1-T2 current-field allowlist plus its four history fields. Numeric median imputation, standard scaling, all-column missing indicators, and one-hot category encoding are fitted on training vectors only; all-missing numeric training columns use a stable zero fill, and numeric-looking masked card/address values remain categorical. Unknown categories are ignored with the same output schema; extra labels, IDs, raw times, and identity fields are never read. Output is CSR sparse. `rank_rule(vector)` returns a deterministic amount-relative score and actual-value reasons, with proxy observed mean preferred over card1 observed mean and no fitted threshold. The owner permitted one dependency manifest; `requirements.txt` pins the seven packages actually installed into ignored `.venv` on Python 3.14.7, and the P1-T3 allowed-files line was amended accordingly. Task commit reference: `feat: add train-fitted preprocessing and rule baseline` on `phase1/evidence-core`.

## Next

1. Implement equal-capacity metrics and daily review policy (`P1-T4`) on `phase1/evidence-core`, with a separate commit and push.
2. Keep Phase 1 validation work separate from the unopened final test and request one PR at the Phase 1 gate.

## Open blockers

- No model training or evaluation has run. The owner's analyst budget, acceptable false-positive load, and cost assumptions have not been supplied, so the final operating capacity remains unresolved and must be frozen on validation before final test.
- The dataset has eventual labels but no per-row report or label-availability times. A 120-day negative-label rule cannot establish historical training-label availability; no prospective or live-retraining result may be claimed from this retrospective split.
- Test Mode dashboard access is confirmed, but no key value, selected capture policy, accepted public endpoint, configured webhook, test order/payment, or received event has been verified. F11 integration correctness remains unproven.

## Phase 0 gate assessment

| Written criterion | Assessment |
| --- | --- |
| Remote repository contains exact blueprint and Phase 0 artifacts | Verified and merged to `main` through PR #4. |
| Permitted dataset access confirmed or blocked explicitly | Confirmed by owner and local ignored-file checks (P0-T2). |
| Data inventory reproducible | Real aggregate run, source hashes, consistent counts, and three fixture tests (P0-T3). |
| Feature/evaluation contracts reviewable | Written with relative split boundaries and the 120-day label-availability limit (P0-T4); analyst capacity and costs remain unresolved for later selection. |
| Test Mode boundary documented | P0-T5 note distinguishes settings access from unverified webhook and payment behavior; no fraud ground truth or pre-capture claim. |

The written Phase 0 evidence gate was reviewed and merged through PR #4. It does not establish a working F11 adapter or authorize a claim of live payment intervention.

## Last checks

- `Get-FileHash -LiteralPath 'docs/blueprint.md' -Algorithm SHA256`: `e5a09f0bb58feaa93be523e84c58a23b51d252dbffa373872caf723112f7e53b`, matching `docs/blueprint.sha256`.
- `python -m unittest discover -s tests -p test_dataset_inventory.py -v`: 3 errors because Python 3.14 created temporary folders that could not be written under the default temp location. Repeating with `TEMP`, `TMP`, and `TMPDIR` inside `data/processed/test-temp` produced the same permission error. Investigation showed an ordinary directory there was writable while `tempfile.mkdtemp` directories were not.
- Ran the same three inventory tests with a runtime-only `TemporaryDirectory` shim that creates workspace temp directories with mode `0o777`: 3 tests, OK (synthetic fixtures only); no test source changed.
- After P0-T1a, `python -m unittest discover -s tests -p test_dataset_inventory.py -v`: 3 tests, OK, without a runtime monkeypatch (synthetic fixtures only).
- `python3 -m compileall -q scripts/inspect_dataset.py tests/test_dataset_inventory.py`: passed.
- `git check-ignore --no-index -v -- data/raw/train_transaction.csv data/processed/inventory.json .env artifacts/model.joblib`: all four ignored.
- P0-T2 `Test-Path -LiteralPath 'data/raw/train_transaction.csv' -PathType Leaf` and `Test-Path -LiteralPath 'data/raw/train_identity.csv' -PathType Leaf`: `True`, `True`.
- P0-T2 `git check-ignore -v -- data/raw/train_transaction.csv data/raw/train_identity.csv`: both matched `.gitignore:11:data/raw/`; `git ls-files --` for those paths returned no output; `git status --short` was empty before documentation edits.
- P0-T3 `python scripts/inspect_dataset.py --transactions data/raw/train_transaction.csv --identity data/raw/train_identity.csv --output data/processed/inventory.json`: succeeded, writing aggregate JSON under ignored `data/processed/`. Label, join, identity, fraction, and time-bound consistency checks all returned `True`.
- P0-T3 `python -m unittest discover -s tests -p test_dataset_inventory.py -v`: three synthetic fixture tests passed normally.
- P0-T4 read-only `TransactionDT` count scan: 590,540 rows, 573,349 distinct timestamps, input order monotonic; first cumulative 60% and 80% cuts were `(8,745,772, 354,324)` and `(12,192,842, 472,432)`. At the final-test cut, 86,931 training rows were at least 120 relative days old; at the validation cut, none were.
- Before the feedback documentation edit, `git fetch origin phase0/finish-feasibility` and `git rev-list --left-right --count phase0/finish-feasibility...origin/phase0/finish-feasibility` showed `0 0`, with a clean worktree.
- P0-T5 official [webhook setup](https://razorpay.com/docs/webhooks/setup-edit-payments), [overview](https://razorpay.com/docs/webhooks), and [validation/test guidance](https://razorpay.com/docs/webhooks/validate-test) checked on 26 November 2026: public URL, ports 80/443, direct localhost rejected, and blocked endpoint domains documented. No account configuration or payment action was performed.
- P0-T5 `python -m unittest discover -s tests -p test_dataset_inventory.py -v`: 3 tests passed (`OK`); blueprint SHA-256 matched `docs/blueprint.sha256`; `git diff --check` passed, with only `docs/RAZORPAY_TEST_MODE.md` and `docs/PROGRESS.md` changed.
- P1-T1 `python -m unittest discover -s tests -p test_split.py -v`: 6 tests passed, covering boundaries, ties, nonoverlap, changed source, contract drift, and label independence.
- P1-T1 `python -m pipeline.split`: wrote `data/processed/split_manifest.json`; source SHA-256 `3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642`, cutoffs 8,745,772 / 12,192,842, counts 354,324 / 118,108 / 118,108, and disjoint relative-time ranges. No row-level output.
- P1-T1 `python -m unittest discover -s tests -v`: all 9 repository tests passed. Blueprint checksum matched; both raw CSVs and the split manifest matched `.gitignore` and were untracked.
- P1-T2 test-first check: `python -m unittest discover -s tests -p test_feature_timeline.py -v` initially failed to import the missing `core.features` module; after implementation, all 7 timeline tests passed (`OK`). `python -m unittest discover -s tests -v`: all 16 repository tests passed (`OK`). Tests use synthetic in-memory rows only; no final-test labels were opened.
- P1-T3 test-first checks failed to import the missing `core.rules` module and missing SciPy dependency before implementation. `python -m venv .venv` could not complete `ensurepip` on this Windows machine; `uv venv --allow-existing --python C:\Python314\python.exe .venv` succeeded with a local cache. The sandbox proxy blocked the first package fetch; the approved retry installed only into `.venv`. `uv pip freeze --python .venv\Scripts\python.exe` matched all seven pins in `requirements.txt`.
- P1-T3 `.venv\Scripts\python.exe -m unittest discover -s tests -p test_preprocess.py -v`: 4 tests, `OK`; `.venv\Scripts\python.exe -m unittest discover -s tests -p test_rules.py -v`: 4 tests, `OK`; `.venv\Scripts\python.exe -m unittest discover -s tests -v`: all 24 repository tests, `OK`. These use synthetic rows only; no model was trained and no final-test labels were opened.
- P0-T1 remote is configured as `origin` at `https://github.com/dhanushgowdars/ReviewBound.git`; P0-T1a was merged through PR #1.
- Phase 0 and 1 task files exist; each task has allowed files, acceptance checks and out-of-scope items.
- The inventory report uses real permitted files; the three unit tests still use synthetic fixtures. No integration checks have run.
