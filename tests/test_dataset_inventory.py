import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from scripts.inspect_dataset import inspect_files


def write_csv(path: Path, rows: list[dict[str, str]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


class DatasetInventoryTests(TestCase):
    def test_left_join_preserves_rows_without_identity_and_records_manifest(self) -> None:
        with TemporaryDirectory() as directory:
            transactions = Path(directory) / "train_transaction.csv"
            identity = Path(directory) / "train_identity.csv"
            write_csv(
                transactions,
                [
                    {"TransactionID": "10", "TransactionDT": "5", "isFraud": "0", "TransactionAmt": "12"},
                    {"TransactionID": "11", "TransactionDT": "7", "isFraud": "1", "TransactionAmt": "20"},
                    {"TransactionID": "12", "TransactionDT": "7", "isFraud": "0", "TransactionAmt": "30"},
                ],
            )
            write_csv(identity, [{"TransactionID": "11", "DeviceType": "mobile"}])

            manifest = inspect_files(transactions, identity)

            self.assertEqual(manifest["transaction_rows"], 3)
            self.assertEqual(manifest["identity_rows"], 1)
            self.assertEqual(manifest["joined_rows"], 3)
            self.assertEqual(manifest["matched_identity_rows"], 1)
            self.assertEqual(manifest["missing_identity_rows"], 2)
            self.assertAlmostEqual(manifest["missing_identity_fraction"], 2 / 3)
            self.assertEqual(manifest["label_counts"], {"0": 2, "1": 1})
            self.assertEqual(manifest["relative_time_seconds"], {"min": 5, "max": 7})
            self.assertEqual(manifest["columns"]["transaction"], ["TransactionID", "TransactionDT", "isFraud", "TransactionAmt"])
            self.assertEqual(manifest["columns"]["identity"], ["TransactionID", "DeviceType"])
            self.assertEqual(manifest["source_sha256"]["transaction"], hashlib.sha256(transactions.read_bytes()).hexdigest())
            self.assertEqual(manifest["source_sha256"]["identity"], hashlib.sha256(identity.read_bytes()).hexdigest())
            self.assertNotIn('"10"', json.dumps(manifest))  # no transaction IDs or raw rows

    def test_duplicate_identity_key_is_rejected_instead_of_multiplying_rows(self) -> None:
        with TemporaryDirectory() as directory:
            transactions = Path(directory) / "train_transaction.csv"
            identity = Path(directory) / "train_identity.csv"
            write_csv(transactions, [{"TransactionID": "10", "TransactionDT": "5", "isFraud": "0"}])
            write_csv(identity, [{"TransactionID": "10", "DeviceType": "a"}, {"TransactionID": "10", "DeviceType": "b"}])

            with self.assertRaisesRegex(ValueError, "Duplicate TransactionID in identity"):
                inspect_files(transactions, identity)

    def test_missing_required_transaction_column_fails_closed(self) -> None:
        with TemporaryDirectory() as directory:
            transactions = Path(directory) / "train_transaction.csv"
            identity = Path(directory) / "train_identity.csv"
            write_csv(transactions, [{"TransactionID": "10", "TransactionDT": "5"}])
            write_csv(identity, [{"TransactionID": "10", "DeviceType": "a"}])

            with self.assertRaisesRegex(ValueError, "isFraud"):
                inspect_files(transactions, identity)
