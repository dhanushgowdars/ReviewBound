# IEEE-CIS dataset inventory

**Status (26 November 2026): inventory of the two training files complete.** The files were obtained under the competition terms ([access record](DATA_ACCESS.md)). This report contains aggregate results only; the raw CSVs and local JSON manifest remain Git-ignored.

## Reproduce locally

```powershell
python scripts/inspect_dataset.py --transactions data/raw/train_transaction.csv --identity data/raw/train_identity.csv --output data/processed/inventory.json
```

The command wrote `data/processed/inventory.json`. It did not export raw rows or transaction IDs. The source is the official [IEEE-CIS Fraud Detection competition data](https://www.kaggle.com/competitions/ieee-fraud-detection/data); these are its two labeled-training inputs, not the competition's unlabeled test set.

## Source and schema

| Local input | SHA-256 | Rows | Columns |
| --- | --- | ---: | ---: |
| `data/raw/train_transaction.csv` | `3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642` | 590,540 | 394 |
| `data/raw/train_identity.csv` | `b63c725d8377be90a995268d97f347c17d456b95db45807adcf9f59cd603c37c` | 144,233 | 41 |

The transaction columns include `TransactionID`, `isFraud`, `TransactionDT`, `TransactionAmt`, `ProductCD`, `card1`–`card6`, `addr1`–`addr2`, `dist1`–`dist2`, `P_emaildomain`, `R_emaildomain`, `C1`–`C14`, `D1`–`D15`, `M1`–`M9`, and `V1`–`V339`. The identity columns are `TransactionID`, `id_01`–`id_38`, `DeviceType`, and `DeviceInfo`. The exact ordered column lists are in the ignored local manifest. Masked fields are not verified identities, and their meanings are not inferred here.

## Aggregate results

| Measure | Result | Meaning |
| --- | ---: | --- |
| Transaction rows after left join | 590,540 | Every transaction is retained. |
| Transactions with matching identity row | 144,233 | Identity data is present for 24.424% of transactions. |
| Transactions without identity row | 446,307 (75.576%) | Missing identity stays missing after the left join. |
| Identity rows without transaction match | 0 | All identity rows match a transaction in these local files. |
| `isFraud = 0` | 569,877 | Rows without the dataset fraud label. |
| `isFraud = 1` | 20,663 (3.499%) | Rows carrying the dataset fraud label; this is not model performance. |
| `TransactionDT` minimum | 86,400 seconds | Relative offset only. |
| `TransactionDT` maximum | 15,811,131 seconds | Relative offset only; no calendar date is inferred. |

The manifest's counts agree internally: `569,877 + 20,663 = 590,540` labels; `144,233 + 446,307 = 590,540` joined transactions; and `144,233 + 0 = 144,233` identity rows. Its missing-identity fraction equals `446,307 / 590,540`; the relative time minimum is below the maximum. This inventory establishes the local file schema and counts, not feature availability, model quality, or an evaluation split.

**Fixture evidence:** `python -m unittest discover -s tests -p test_dataset_inventory.py -v` passes three checks for left-join preservation, duplicate-key rejection, and missing-column failure. The fixtures are synthetic and separate from the real-file aggregates above.
