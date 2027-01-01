# Phase 0 — feasibility and repository foundation

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../README.md).


**Goal:** establish durable source control, permitted data access, a point-in-time feature contract, and a documented Test Mode boundary before training. No claimed accuracy or production payment action in this phase.

Each task should fit a focused 1–2 hour session; split a task if its actual scope grows. A blocked remote task does not prevent read-only feasibility checks, but do not move to Phase 1 until the gate at the end passes.

## P0-T0 — lock name and execution roadmap

- **Allowed files:** `README.md`, `AGENTS.md`, `docs/ROADMAP.md`, `docs/DECISIONS.md`, `docs/PROPOSALS.md`, `docs/PROGRESS.md`, this phase file.
- **Work:** use ReviewBound publicly, record the project owner's name/scope decisions, and preserve the source blueprint byte-for-byte with its checksum.
- **Checks:** roadmap lists F1–F11, phase gates, stack, dataset/model/evaluation and project workflow; no stale public-facing name except when identifying the original blueprint; checksum passes.
- **Out of scope:** repository creation, dataset acquisition, training, UI implementation.

## P0-T1 — establish durable repository

- **Allowed files:** repository root, `AGENTS.md`, `README.md`, `docs/PROGRESS.md`, `docs/blueprint.sha256`, `.gitignore`.
- **Work:** create/open a separate ReviewBound GitHub repository; commit and push this starter pack to a task branch; review the diff and merge when the owner approves. Preserve the exact source blueprint in `docs/blueprint.md`.
- **Checks:** `git status --short` is clean after commit; `git remote -v` names the intended repo; `git ls-remote origin HEAD` succeeds; SHA-256 of the copy matches the supplied blueprint; ignored raw data and `.env` cannot be staged accidentally.
- **Out of scope:** modifying the blueprint, any ML training, downloading data into Git, publishing a website.

## P0-T1a — make inventory test fixtures portable

- **Allowed files:** `tests/test_dataset_inventory.py`, `docs/phases/phase-0.md`, `docs/PROGRESS.md`.
- **Work:** replace the inventory tests' unwritable Windows `TemporaryDirectory` fixture with a locally writable, automatically cleaned fixture directory. Keep all three test cases and their assertions.
- **Checks:** `python -m unittest discover -s tests -p test_dataset_inventory.py -v` passes normally with three tests and no runtime monkeypatch; the blueprint checksum matches; the diff contains only the allowed files and no weakened assertions.
- **Out of scope:** changing inventory behavior, acquiring data, changing the blueprint, or adding product features.

## P0-T2 — data-access gate

- **Allowed files:** `docs/DATA_ACCESS.md`, `docs/PROGRESS.md`, `.gitignore` if needed.
- **Work:** owner accepts IEEE-CIS rules; record source URL, exact files, license/use constraints, storage location and how to reacquire them. Never paste Kaggle credentials into repo or chat.
- **Checks:** authorized file acquisition is demonstrated locally, or the blocker is recorded; `git status --short` shows no raw CSVs or credentials.
- **Out of scope:** training, label statistics quoted as measured before inspection, redistributing competition data.

## P0-T3 — dataset inventory

- **Allowed files:** `scripts/inspect_dataset.py`, `tests/test_dataset_inventory.py`, `docs/DATA_INVENTORY.md`, `docs/PROGRESS.md`.
- **Work:** build a script that reads only local permitted files and writes a non-sensitive summary: row count, schema, missing identity rate, label counts, relative time bounds, source hashes; join on `TransactionID` without dropping missing identity rows.
- **Checks:** a tiny fixture proves left join and counts; a local run reports actual source hashes and does not store raw rows; tests pass.
- **Out of scope:** converting time offsets to fabricated calendar dates, assuming unique cards or email addresses, publishing benchmark rows.

## P0-T4 — feature, split, and evaluation contract

- **Allowed files:** `docs/FEATURE_CONTRACT.md`, `docs/EVALUATION_CONTRACT.md`, `docs/PROGRESS.md`.
- **Work:** list allowed feature columns and scoring-time availability; specify relative-time split boundaries after inventory, tie handling, label-delay assumptions, review capacity as share of daily volume, primary metrics and the exact frozen-test procedure.
- **Checks:** each feature has availability and provenance; no label, unknown future aggregate, or unverified identity key is in the scoring contract; reviewer capacity and costs are separated into measured versus assumed; human review occurs after the daily batch closes.
- **Out of scope:** model implementation, accepting masked-field meanings without support, choosing policy based on the final test set.

## P0-T5 — Razorpay boundary check

- **Allowed files:** `docs/RAZORPAY_TEST_MODE.md`, `docs/PROGRESS.md`.
- **Work:** document supported test-order and webhook path, event signing, deduplication, possible out-of-order delivery and what is missing from the benchmark feature schema. Verify account-specific prerequisites when available.
- **Checks:** note cites official current docs and explicitly says Test Mode has no fraud ground truth; no claim of pre-capture decision from an asynchronous webhook.
- **Out of scope:** real payments, API secrets in source, manual capture or refunds, model scores on incompatible Test Mode fields.

## Phase 0 gate

The remote repository contains the exact blueprint and the Phase 0 artifacts; dataset access is confirmed or explicitly blocked; data inventory is reproducible; the feature/evaluation contracts are reviewable; the Test Mode boundary is documented. If the dataset is inaccessible, stop before building the model and record a proposal for an alternative evidence source.
