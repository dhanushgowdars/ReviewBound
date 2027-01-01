# IEEE-CIS data access record

> **Historical implementation record.** It documents the work as it was planned and carried out at the dates given. For the released system see the [documentation index](README.md).

**Status (26 November 2026): P0-T2 access gate passed.** The project owner accepted the IEEE-CIS competition terms through Kaggle's Late Submission flow. Both required training CSV files were present locally and ignored by Git. This establishes permitted local access. Dataset contents and integrity were recorded next, in P0-T3: [dataset inventory](DATA_INVENTORY.md).

## Source and permitted use

- Competition: [IEEE-CIS Fraud Detection data](https://www.kaggle.com/competitions/ieee-fraud-detection/data).
- Rules: [competition rules](https://www.kaggle.com/c/ieee-fraud-detection/rules). Anyone who reproduces the work must review and accept these in their own Kaggle account before download. The rules page describes non-commercial uses including competition participation, research and education; verify the applicable terms in the account at acceptance. Do not place competition data in a public repository or redistribute it in a project artifact.
- The data page lists `train_transaction.csv`, `train_identity.csv`, `test_transaction.csv`, `test_identity.csv`, and `sample_submission.csv`. **Only the two labeled-training inputs** are required for ReviewBound. The competition test input has no `isFraud` labels for our local held-out evaluation.
- The source describes `TransactionDT` as a time offset, and says not every transaction has identity information. Preserve missing identity rows in the join.
- The competition host's [label explanation](https://www.kaggle.com/competitions/ieee-fraud-detection/discussion/100304) states that reported chargebacks and transactions linked to affected attributes contribute to `isFraud`; the project must call this the *dataset fraud label*. The host says `TransactionAmt` was converted to USD.

## Acquisition and local storage

1. Sign in to Kaggle, open the competition data page and accept the rules. Keep Kaggle passwords, API tokens and `kaggle.json` out of Git.
2. Download the two training CSV files using the competition page or the [official Kaggle CLI](https://github.com/Kaggle/kaggle-cli/blob/main/docs/competitions.md) after authenticating locally. Example CLI form: `kaggle competitions download ieee-fraud-detection -p data/raw` (then extract locally). Confirm current CLI flags in its help before running.
3. Store extracted files under `data/raw/` in the local ReviewBound workspace. The repository `.gitignore` excludes this directory and `.env` files. No raw rows, credentials, derived row-level exports, or trained artifacts go to GitHub.
4. Run the Phase 0 inventory script (`scripts/inspect_dataset.py`). Record source file SHA-256 hashes, counts, column schema, missingness, label counts, and actual relative time boundaries in `docs/DATA_INVENTORY.md`; no raw records in the report.

## Gate evidence

| Item | State on 26 November 2026 |
| --- | --- |
| Competition rules accepted | The project owner confirmed acceptance through Kaggle's Late Submission flow by 26 November 2026 |
| `train_transaction.csv` acquired under those rules | `data/raw/train_transaction.csv` exists locally (`Test-Path -PathType Leaf`: `True`) |
| `train_identity.csv` acquired under those rules | `data/raw/train_identity.csv` exists locally (`Test-Path -PathType Leaf`: `True`) |
| Source | Official [IEEE-CIS Fraud Detection competition data page](https://www.kaggle.com/competitions/ieee-fraud-detection/data); only the two training CSVs above are used |
| SHA-256 hashes, row counts, schema, joins, labels, and relative time bounds | Not inspected at this gate. P0-T3 recorded them without committing raw rows: [dataset inventory](DATA_INVENTORY.md) |
| Raw data excluded from Git | `git check-ignore -v -- data/raw/train_transaction.csv data/raw/train_identity.csv` matched `.gitignore:11:data/raw/` for both; `git ls-files --` for both returned no paths; `git status --short` was empty before this documentation update |
