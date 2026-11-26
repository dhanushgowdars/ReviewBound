# IEEE-CIS dataset inventory

**Status:** awaiting permitted local training files. No benchmark row counts, label prevalence, time bounds, or source hashes have been measured.

The inventory command is:

```bash
python3 scripts/inspect_dataset.py \
  --transactions data/raw/train_transaction.csv \
  --identity data/raw/train_identity.csv \
  --output data/processed/inventory.json
```

The output is an aggregate, local JSON manifest. It includes source SHA-256 hashes, both column lists, transaction and identity counts, matched and missing identity counts, unmatched identity rows, label counts, and minimum/maximum relative `TransactionDT` seconds. It rejects duplicate join keys, malformed rows, invalid labels and missing required columns. A left join retains every transaction without an identity row. It does not include raw rows or transaction IDs.

After the owner obtains the two files under the accepted competition rules, run the command and copy the **aggregate** values into a reviewed version of this file. Record the data retrieval date and hashes. Do not commit the raw CSVs or row-level Parquet exports.

**Fixture evidence:** `python3 -m unittest discover -s tests -p 'test_dataset_inventory.py' -v` passes three checks for left-join preservation, duplicate-key rejection, and missing-column failure. These fixtures do not establish dataset statistics or model quality.
