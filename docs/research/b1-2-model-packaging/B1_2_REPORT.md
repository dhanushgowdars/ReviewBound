# B1.2: the N3 model and category codes as a versioned, checked package

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](../../README.md).

25 December 2026. Branch `duet/b1-2-model-packaging`, from `main` at `dfeeb27` (the B1.1 merge), pull request 3. Done by the cloud AI agent. **Conditionally accepted by the project owner, then closed after the checks in section 12.** **N3 is not active. A0 is unchanged and stays the current model. No private file was read, and nothing was trained.**

**Later status:** the local checks listed below as pending passed later, as recorded in the [progress record](../../PROGRESS.md).

Governed by [feature contract 2](../../FEATURE_CONTRACT_V2.md) (D-014) and the [approved N3 files](../m4-model-selection/N3_AMENDMENTS.md#2-the-exact-model) (D-012). Neither was changed.

## 1. Result

- **New:** [`core/n3_package.py`](../../../core/n3_package.py) builds and verifies a package of the existing N3 model text and category-code JSON, with a versioned manifest. It refuses a missing, changed, mismatched, incompatible, malformed or unsafe package before LightGBM reads a byte.
- **New:** [`scripts/n3_package.py`](../../../scripts/n3_package.py), the owner's local procedure (section 8): package the real files, verify them, and check that the package gives M4B's saved N3 scores.
- **Tests:** [`tests/test_n3_package.py`](../../../tests/test_n3_package.py), 36 tests: the 31 reviewed and 5 added at closure (section 12). 35 run anywhere on synthetic fixtures. One needs the owner's private M4B files and skips without them, saying so.
- **Not connected to anything.** No route, replay or screen loads a package. That is B1.3.
- **No database migration, no new package, no change to A0, M4B, contracts, decisions or frozen records.**

## 2. The approved hashes, confirmed

All three values in the owner's B1.2 message match every approved record in the repository. Nothing disagreed.

| Value | Hash | Found in |
|---|---|---|
| **Model file** | `fdfd59994809679aba41e87d6b249b9b2aa117027ec7914782957e192ce9ce53` | [N3_AMENDMENTS.md](../m4-model-selection/N3_AMENDMENTS.md#2-the-exact-model); [m4b_frozen.json](../m4-model-selection/m4b_frozen.json) `fit-1/model.txt` and `fit-2/model.txt` |
| **Category codes** | `d4d10855b756e84e4d16114fc77fb3c41cdd8bc11b07072f876eda99ffed53a2` | N3_AMENDMENTS.md; m4b_frozen.json `fit-1/encoder.json` and `fit-2/encoder.json` |
| **Setup** | `56489a0878386536395e92fbc3388ba2cc8d809a9945b02c5b1556bf0fe07b13` | N3_AMENDMENTS.md; [M4B_PROTOCOL.md](../m4-model-selection/M4B_PROTOCOL.md#2-the-model); m4b_frozen.json `identity.setup_sha256`; `experiments.m4b.SETUP_SHA256`; recomputed from `experiments.m3b.N3` |

The package also binds four more values from the same record: the meaning of the codes (`n3.encoder`, `550d0c63…`), the two fit records (`fit-1/meta.json` `f5a3634c…`, `fit-2/meta.json` `5b3861e8…`) and the protocol (`da68c5d4…`). The record itself is pinned: its hash `d2b5af4e…` is in [inventory.json](../evidence/inventory.json), and `check_approved_record()` refuses to go on if the record or any of these values differs. A test checks every constant against every record above.

## 3. The package

A folder with exactly three regular files. Nothing else may be in it.

| File | Content |
|---|---|
| `model.txt` | The LightGBM model text, byte for byte as M4B's fit stage saved it |
| `encoder.json` | The category codes, byte for byte as M4B's fit stage saved them |
| `manifest.json` | What the package is, in one canonical JSON form |

**Why text and JSON, not joblib:** M4B already saved N3 in these two formats, and the approved hashes are of these files. Re-serialising would change the bytes and break the link to the frozen record. Neither format runs code when read.

### 3.1 Manifest specification, version 1

Keys are sorted, two-space indented, with one final newline, the form M4B wrote (`experiments.m4b._json`). Any other bytes are refused, even if they parse to the same object.

| Key | Approved N3 value | Bound because |
|---|---|---|
| `format` | `reviewbound-model-package` | Not some other JSON file |
| `manifest_version` | `1`. Only listed versions are accepted | Later formats cannot be read by older code by mistake |
| `kind` | `approved`, or `synthetic` for a test fixture | A fixture can never pass as N3 |
| `model` | `name` `N3`, `version` `n3-lightgbm-4.6.0-626`, `library` `lightgbm`, `format` `lightgbm-text`, `trees` 626, `encoder_content_sha256` `550d0c63…` | Model identity and version |
| `feature_contract` | `version` `n3-feature-contract-v2`, `document` `docs/FEATURE_CONTRACT_V2.md`, `sha256` `1b293cab…` | The contract the inputs follow |
| `inputs` | The 38 inputs, in the frozen M4B order | Exact ordered schema |
| `categorical_inputs` | The 10 category inputs | Which columns are codes |
| `files` | `model.txt` and `encoder.json`, each with its SHA-256 | Model and code hashes |
| `runtime` | Python 3.14, LightGBM 4.6.0, numpy 2.5.5, 4 scoring threads | The versions the scores were confirmed with |
| `semantics` | Missing number is NaN, never zero. Category text is trimmed; empty or missing is code 0. Learned values are 1 to n in sorted order. Every unseen value is n + 1. Codes learned from training payments only. Raw `card1` is never an input | Missing-value and unknown-category meaning, readable without the code |
| `provenance` | `fit` `fit-1`, `fit_meta_sha256`, `setup_sha256`, `frozen_record`, `frozen_record_sha256`, `protocol_sha256`, `m4b_commit` `4945350` | Setup and research provenance |
| `notice` | Synthetic packages only: "Synthetic test fixture. It is not the approved N3 model and must never score a payment." | Says what a fixture is |

A synthetic package has a `SYNTHETIC-` name, a `synthetic-` version, its own hashes and setup, no research provenance and the notice. `synthetic_expectation()` refuses the name `N3` and any of the approved hashes.

## 4. How verification works

**The manifest is never the source of truth.** The caller passes an `Expected`: `APPROVED_N3` (fixed in the code, and itself checked against the frozen record) or a synthetic expectation. `verify_package` rebuilds the one manifest that expectation allows and refuses any other bytes. Every file hash is compared with the expectation, not with the manifest. So a package whose manifest agrees with its own changed files is still refused.

Order, every step before any deserialisation:

1. **Folder:** a plain folder, not a link, with exactly the three files, each a regular file (no link, no folder), read once with a size cap. Missing, extra or leftover files are named in the refusal.
2. **Manifest:** valid UTF-8 JSON, no repeated key, no NaN, the right format, a supported version, safe file names, the expected kind, then field by field, then whole, then canonical bytes.
3. **Files:** model and code hashes against the expectation.
4. **Runtime:** installed LightGBM and numpy versions, and Python 3.14.
5. **Sources:** the files that define the inputs and codes are unchanged: `core/features.py` and `experiments/features.py` (B1.1's pins), `experiments/encoding.py` and `pipeline/preprocess.py` (equal to the M4B record), and the feature contract.
6. **Approved only:** the frozen M4B record and every approved value in it.
7. **Codes:** strict structure (section 5), then their meaning hash against the expectation.
8. **Model text against codes:** LightGBM 4 binary model saved as text, 38 inputs, the same 10 category positions, the expected tree count, and no category code the code table does not have.
9. **Only then** LightGBM reads the text, and must report the same tree and input counts.

**Packaging** (`build_package`) refuses an existing destination before reading anything, reads one M4B fit folder (exactly `model.txt`, `encoder.json`, `meta.json`), checks the files and M4B's own fit record against the expectation, writes the package into a temporary folder beside the destination, verifies that folder completely, then moves it into place with one rename. An interruption at any point leaves no destination and no temporary folder. Inside the repository, a package may only go under the ignored `artifacts/` or `data/processed/` folders, so it cannot be committed by accident.

## 5. Category codes: the exact training meaning

The codes are read into the research classes M4B used (`experiments.encoding._Vocabulary` and `FittedEncoder`), so a value gets exactly the code it had in training: missing is 0, a learned value has its code, any other value gets the shared unseen code. Before that, the file must be exactly what M4B could have written for N3:

- the five parts, the 38 names in order, the 15 released and 23 behaviour names, and the 10 category positions;
- exactly the 10 category inputs, never `card1`, never grouped;
- codes are whole numbers 1 to n, none repeated or missing, in the sorted order of the values (the way training assigned them);
- learned values are non-empty trimmed text; each has a training count of at least 1; the counts add up to the stored total;
- no repeated key, no NaN and no fractional number anywhere.

The codes file need not be in canonical form, because its bytes are pinned by hash; M4B's file is canonical in any case.

The product path: `VerifiedPackage.encode()` takes B1.1's 38-input vectors and gives the 38-column `float32` matrix: B1.1's numeric matrix in place, and codes from the saved table. Tests show it equals the research encoder's matrix byte for byte.

## 6. Synthetic parity and serialisation

The fixtures are M4B's own stages, run on M4B's own invented payments with a 12-tree setup: `extract_payments`, `fit 1`, `score n3 1`. So the package is tested against the exact files and scores M4B writes, not imitations.

| Fixture | What it is |
|---|---|
| **Payments** | `invented(seed)` from `tests/test_experiment_m4b.py`: 6 training days of 220 payments (1,320 rows), 40 history payments, then days 8 to 11 (880 scored payments). Invented cards, amounts, products and regions; invented labels |
| **Plan** | `M4BTests.make` from the same file: a `synthetic` M4B plan, which M4B allows to run although real M4B is closed |
| **Setup** | N3's setup (`m3b.N3`: native codes, 23 behaviour inputs, no raw `card1`) with a tiny training block: 12 trees, at least 20 rows per leaf. Its setup hash (`bbb49371…` in this run) is not N3's `56489a08…` |
| **Fit A** | Seed 3. The main fixture: model, codes and fit record from `m4b.fit`, saved scores and raw scores from `m4b.score` (`score-n3-1/scores.f8`, `raw.f8`) |
| **Fit B** | Seed 5, with region `310` merged into `300`, so the region codes differ. Used for substitution and mixed-file tests |

The tests compute every expected hash from these files at run time; none is hard-coded. **They are synthetic and never the approved N3 model.** What they prove is that the package keeps M4B's bytes and M4B's scoring path exactly. They say nothing about the real N3 files' scores.

| Check | Result |
|---|---|
| Packaged model on the research matrix | Equal to M4B's saved `scores.f8` and `raw.f8`, byte for byte |
| B1.1 vectors, then packaged codes | Matrix equal to the research matrix, byte for byte. Scores equal to M4B's saved scores, byte for byte |
| Code file format | Decoding equals `experiments.m4b._load_encoder`, and re-encoding gives M4B's bytes |
| Packaging twice | Identical bytes for all three files. Model and codes identical to the fit folder |
| Local score check, on the synthetic plan | Reproduces M4B's score digest and file hashes, and reports a difference when the days change |

**These are synthetic results.** Synthetic M4B-compatible parity means: for models made by M4B's own code on invented payments, packaging and loading change no byte and no score. **Real N3 score parity** means the approved files reproduce M4B's saved digest `008a3a8f…` on the 115,790 real payments. That is the owner's local check, not done (section 8).

## 7. Tests and test sensitivity

36 tests in `tests/test_n3_package.py` (31 reviewed, 5 added at closure):

| Area | What is refused or checked |
|---|---|
| Approved values | Every constant against N3_AMENDMENTS, M4B_PROTOCOL, the frozen record, inventory, M4B and M3b code. A changed record. A changed approved expectation. A synthetic expectation using N3's name or hashes |
| Approved against synthetic | Synthetic files packaged as N3. A synthetic package verified as N3, even with its manifest rewritten to say approved. An approved package is checked against the frozen record |
| Packaging | Deterministic bytes. Manifest content. M4B's code format. Interruption during writing, rename or final check. Partial packages. Existing or appearing destinations. Destinations in the repository. A fit folder with extra files or a fit record that does not match |
| Files | Changed model bytes, including line endings. Changed codes, even with a matching expectation. Well-formed codes with other meaning. Links, folders, leftovers and oversized files |
| Manifest | 26 changes: input order, extra or missing input, categories, contract version or hash, runtime, semantics, file hash, trees, name, provenance, extra or missing key, version 2, boolean version, format, unsafe paths, non-canonical bytes, repeated key, bad UTF-8, non-object, NaN |
| Substitution | A complete, self-consistent package of other files. The same files under another synthetic name |
| Mismatch | Model from one fit with codes from another, refused before LightGBM reads it. Model text with other categories, input count, tree count, objective, version or category codes |
| Runtime | LightGBM 4.5.0, numpy 2.5.4, Python 3.13 |
| Sources | Each of the five defining files changed |
| Categories | Missing, empty, blank, padded, learned, unseen and wrong-case values. Missing numbers stay NaN |
| Malformed codes | 19 structural faults, repeated keys, floats, broken JSON, a byte-order mark. Malformed codes are refused before their meaning is compared |
| A0 | A0's source files equal the M4B record. A0's loader cannot read a package. An A0-shaped folder is not a package |
| Local procedure | The score check, and the script's refusals of anything but the approved files. The three commands end to end with invented stand-in files, and the command line from a clean process |
| Verified bytes are loaded bytes | LightGBM receives exactly the model bytes whose hash passed. Files swapped on disk after the hash check cannot reach the loaded model or codes |
| Research meaning | Input order, code tables and the matrix for unseen, blank, padded and missing values equal the research encoder fitted on the same payments |

**Mutation checks.** 23 changes to a throwaway copy of `core/n3_package.py`, one at a time, each switching off one check. **All 23 were caught** by at least one test: model hash, code hash, manifest equality, canonical form, kind, version, code order, repeated codes, code meaning, category code range, category positions, runtime, sources, extra files, links, the late and early overwrite checks, repository destination, the frozen record, synthetic use of approved hashes, unseen codes treated as missing, the fit record, and the final verification before the rename. The copy was deleted. The first run showed three gaps; three tests were added and the faulty mutant was corrected before the final run. To repeat: `python docs/research/b1-2-model-packaging/mutation_checks.py . SCRATCH_FOLDER`, with a scratch folder outside the repository.

## 8. Local procedure for the owner's real files

Run only on the computer that holds the private files. **Not run in the cloud**, where the private files do not exist and must not be used. Nothing here needs the network.

### 8.1 Prerequisites

| Item | Required |
|---|---|
| **Checkout** | `main` with B1.2 merged, clean, run from the repository folder (on Windows: `cd /d` to it first) |
| **Software** | Python 3.14.7, LightGBM 4.6.0, numpy 2.5.5, from `requirements.txt` |
| **Fit files** | `data/processed/m4b/fit-1/` with exactly `model.txt`, `encoder.json`, `meta.json` |
| **Payments, step 3 only** | `data/processed/m4b/payments/` with `payments.csv` and `manifest.json`; `data/processed/m2-training-only/` as M4B used it |
| **Destination** | `artifacts/n3_package` must not exist yet |
| **Memory, step 3 only** | About 1.3 GB, as M4B's score stage recorded |

### 8.2 Commands

| Step | Command | Reads | Writes |
|---|---|---|---|
| 1. Package | `python scripts/n3_package.py package` | The three fit files and committed repository files | `artifacts/n3_package/`, only if every check passes |
| 2. Verify | `python scripts/n3_package.py verify` | The package and committed files | Nothing |
| 3. Scores | `python scripts/n3_package.py check-scores` | The package, the frozen training payments, M4B's saved later payments | Nothing |
| 4. Tests | `python scripts/run_tests.py` | As the full local run does | Throwaway databases |

`--fit data/processed/m4b/fit-2` packages fit 2, which holds the same model and codes; pass the same `--fit` to `verify` and `check-scores`.

### 8.3 Expected hashes

| What | Must be |
|---|---|
| `fit-1/model.txt`, packaged `model.txt` | `fdfd59994809679aba41e87d6b249b9b2aa117027ec7914782957e192ce9ce53` |
| `fit-1/encoder.json`, packaged `encoder.json` | `d4d10855b756e84e4d16114fc77fb3c41cdd8bc11b07072f876eda99ffed53a2` |
| Code meaning (`describe()`) | `550d0c63701b374298670aab272e26e95b71a600acc690fa71172174239bfa7f` |
| `fit-1/meta.json` | `f5a3634ce82ba9cab5221134e41bf946295270e89e3e9cfe362802d589f7bb68` (fit 2: `5b3861e84922536f7d845725d82cc7c3efc2729b8627ad9001218bcc089e8a4b`) |
| Packaged `manifest.json` | `9e4a8a330a692614e68a39accde49227af0799c0ad01bd2448968d0dd3cb61cf` (fit 2: `55e26b2fb702e469b60925fb54e680f9cc2f7931349259c602021bd539accf6a`) |
| M4B `payments/payments.csv` | `4f461f4420f81a56684e6b91cc4ce9d99b5cb8be7d9a4a62827c16af4a7d2e6f` |
| M4B `payments/manifest.json` | `049ef49f084b1b1585aa6dc4de6c413a79f2d203eaa8e6f99b9c8cb17edfff12` |
| Training `payments.csv`, `labels.csv` | `2fd39bafdc079c042ca4843c7c9e365bcf08c6e72a344e682017b7a7666c85eb`, `510c94b41de2a6c61621c1ff3b8a552fb435b14360ca7914bf86c2ea848aa2ed` (checked by the existing training contract) |
| Score digest (IDs and scores) | `008a3a8f81074aeefd018687d6fa0c7b7034ee07fca0732399a897d66b54e370` |
| Scores `<f8` bytes | `0646389179b993b707c16d054a2f8b0f424139904ecf9135f4b14fdd956069c2` |
| Raw scores `<f8` bytes | `e642f243fb19a5c02aef75d16f3105060ab0f6cc2fa8c8343d66c283aa36b1a1` |

Every value is checked by the code itself, against constants and the committed, hash-pinned M4B record. The table is for reading the output.

### 8.4 Acceptance criteria

1. Steps 1 and 2 print `PASS N3 n3-lightgbm-4.6.0-626` and the manifest, model and code hashes above, and exit with 0.
2. Step 3 prints `PASS 115790 scored payments` with three equal pairs (digest, scores, raw), and exits with 0.
3. Step 4 reports no skip and no failure. It now includes `test_the_real_n3_files_package_and_verify_as_the_approved_model`, so the 21 private skips of a public run all run here.
4. Any `REFUSED` or `FAIL` stops the procedure. Report the line; do not edit files or hashes, and do not retry another way.

**Notes.** Step 3 builds the same table M4B's score stage built. Like M4B, it hashes the training labels file to confirm the training folder is the frozen one, but never parses a label. It fits nothing, opens no final-test day and writes nothing. **Until steps 1 to 3 pass, equality with the real N3 scores is not established.**

## 9. What stays the same

- **A0:** `api/model_runtime.py`, A0's files and its loading are unchanged. A0's source files still equal the M4B record.
- **M4B:** no record, hash, check or protocol changed, and it was not run. As with B1.1, the new `core/` file means M4B's own code check would report a change at this commit; the frozen record is unchanged and the closure still refuses a rerun.
- **Contracts and decisions:** `FEATURE_CONTRACT_V2.md`, `DECISIONS.md` and every frozen record are unchanged. The owner's B1.2 message said not to edit `DECISIONS.md`, which takes precedence over the general rule in AGENTS.md.
- **Packages:** `requirements.txt` unchanged. The cloud task installed only its pinned versions, under the owner's D1B authorisation.

## 10. Checks run

Python 3.14.7, PostgreSQL 16.16 (cloud; GitHub CI is the PostgreSQL 17.11 check), `python scripts/run_tests.py --public`:

| | Tests | Modules | Executed and passed | Authorized skips | Failures |
|---|---|---|---|---|---|
| Before, at `dfeeb27` | 455 | 49 | 431 | 24 (20 private, 4 platform) | 0 |
| Review, at `84c17c4` | 486 | 50 | 461 | 25 (21 private, 4 platform) | 0 |
| Closure | 491 | 50 | 466 | 25 (21 private, 4 platform) | 0 |

GitHub CI at `84c17c4` (run 51791111972): backend on PostgreSQL 17.11 486 / 461 / 25 / 0; frontend 63 unit tests, build and 3 browser tests passed. CI at the closure commit is in the pull request.

**The new skip** is `ApprovedPackageTests.test_the_real_n3_files_package_and_verify_as_the_approved_model`. It needs `data/processed/m4b/fit-1/` (model, codes and fit record), which is never committed, so a public run skips it with the standard private-file reason that `run_tests.py` accepts. It packages and verifies the real files as the approved model in a temporary folder. A full local run allows no skip, so the mandatory full Windows run must execute it. No unexpected skip.

## 11. Pending, carried forward unchanged

- **Local, not done:** steps 1 to 4 above; B1.1's real-payment parity with M4B's saved rows; the full Windows run with private artifacts from D1.
- **Owner decisions before activation:** P-030, the N3 amount domain and what happens to a payment N3 refuses; P-027 before T6A; P-028 before B1.6; a separate approval to activate N3.
- **B1.3:** a loader for A0 and N3 that refuses mixing their parts. It should load N3 only through `verify_package(…, APPROVED_N3)` and record `manifest_sha256`. Not started.
- **B1.5:** must replay history from the first approved training payment ([requirement](../b1-1-production-features/B1_1_REPORT.md#111-history-must-start-at-the-first-training-payment-a-b15-acceptance-requirement)).
- **Everything else:** B1.3 to B1.7, T2c to T7, the 22 frontend findings and TB-1 to TB-5, as in the handover.

## 12. Closure review, 25 December 2026

The owner conditionally accepted B1.2 and asked for ten checks before merging. Five tests were added and the score command now also pins M4B's saved payments. No defect was found that needed a design change.

| Check | Result |
|---|---|
| **1. Diff and manifest against B1.2** | 9 files: 3 code, 1 test, 5 records. No contract, decision, frozen record, A0, `experiments/`, `pipeline/`, `api/`, `web/`, CI or dependency file changed. Every manifest requirement is bound (section 3.1) |
| **2. Synthetic against real parity** | Fixtures listed in section 6. Synthetic M4B-compatible parity is shown. Real N3 score parity is not claimed and is the local check in section 8 |
| **3. Verified bytes are loaded bytes** | Each file is opened once, without following links, and read fully into memory. The hashes, the code checks and LightGBM all use those same bytes. A test captures what LightGBM receives and matches it to the approved hash. Another swaps both files on disk after the hash check: the loaded model and codes are still the verified ones, and checking the folder again refuses it. Expected hashes come only from the caller |
| **4. Refusals** | Malformed manifests (26 cases), unsafe paths and links, mixed model and codes, interrupted packaging, appearing destinations, and synthetic packages offered as N3 are all refused by tests |
| **5. Order and meaning** | The research encoder fitted on the same payments has the same input order, code tables and categories. Unseen values get n + 1, blank and missing get 0, padded text is trimmed, missing numbers stay NaN, byte for byte through both paths |
| **6. Unchanged** | A0's sources equal the M4B record, A0's loader refuses a package, the frozen record and M4B hashes match, the feature contract hash matches. `git diff` from `dfeeb27` touches none of them |
| **7. Local commands** | Prerequisites, paths, every expected hash and the acceptance criteria are in section 8. The three commands ran end to end on invented stand-in files, and the command line from a clean process. Not run against private files |
| **8. Private skip** | Explained in section 10. The full Windows run stays mandatory |
| **9. CI** | Backend, frontend and browser tests green at `84c17c4`. The closure commit's CI and the post-merge CI are reported with the merge |
| **10. Records** | Progress, handover, release plan and roadmap updated. P-027, P-028, P-030, B1.5's history requirement and the separate activation approval are unchanged |

**Residual limits.** `VerifiedPackage` is a plain Python object, so code could build one by hand without verification; B1.3 must obtain it only from `verify_package`. A verified package lives in memory: a file changed on disk later is caught only when the folder is checked again, so B1.3 should verify at every load. On Windows, Python cannot open a file with "do not follow links", so a link swapped in at that instant would be read, but its bytes would still have to match the approved hash.
