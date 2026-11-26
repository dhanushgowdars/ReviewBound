# IEEE-CIS data access gate

**Status (26 November 2026): BLOCKED — no accepted-rules evidence or local data files have been supplied.** Do not train or report measured dataset statistics until this gate is complete.

## Source and permitted use

- Competition: [IEEE-CIS Fraud Detection data](https://www.kaggle.com/competitions/ieee-fraud-detection/data).
- Rules: [competition rules](https://www.kaggle.com/c/ieee-fraud-detection/rules). The owner must review and accept these in their own Kaggle account before download. The rules page describes non-commercial uses including competition participation, research and education; verify the applicable terms in the account at acceptance. Do not place competition data in a public repository or redistribute it in a project artifact.
- The data page lists `train_transaction.csv`, `train_identity.csv`, `test_transaction.csv`, `test_identity.csv`, and `sample_submission.csv`. **Only the two labeled-training inputs** are required for ReviewBound. The competition test input has no `isFraud` labels for our local held-out evaluation.
- The source describes `TransactionDT` as a time offset, and says not every transaction has identity information. Preserve missing identity rows in the join.
- The competition host's [label explanation](https://www.kaggle.com/competitions/ieee-fraud-detection/discussion/100304) states that reported chargebacks and transactions linked to affected attributes contribute to `isFraud`; the project must call this the *dataset fraud label*. The host says `TransactionAmt` was converted to USD.

## Acquisition and local storage

1. Owner signs in to Kaggle, opens the competition data page and accepts the rules. Do not share Kaggle passwords, API tokens, or `kaggle.json` in chat or Git.
2. Download the two training CSV files using the competition page or the [official Kaggle CLI](https://github.com/Kaggle/kaggle-cli/blob/main/docs/competitions.md) after authenticating locally. Example CLI form: `kaggle competitions download ieee-fraud-detection -p data/raw` (then extract locally). Confirm current CLI flags in its help before running.
3. Store extracted files under `data/raw/` in the local ReviewBound workspace. The repository `.gitignore` excludes this directory and `.env` files. No raw rows, credentials, derived row-level exports, or trained artifacts go to GitHub.
4. Run the Phase 0 inventory script once built. Record source file SHA-256 hashes, counts, column schema, missingness, label counts, and actual relative time boundaries in `docs/DATA_INVENTORY.md`; no raw records in the report.

## Gate evidence to record

| Item | Current state |
| --- | --- |
| Owner accepted current competition rules | Not confirmed |
| `train_transaction.csv` acquired under those rules | Not present |
| `train_identity.csv` acquired under those rules | Not present |
| SHA-256 hashes and row counts | Not measured |
| Raw data and credentials excluded from Git | `.gitignore` pattern present; staging check pending a repository |

**Next:** after the owner confirms rules acceptance and places the files locally, run P0-T3. The access gate stays blocked until actual permitted bytes are verified. If access cannot be obtained, propose an alternative evidence source before changing the benchmark.
