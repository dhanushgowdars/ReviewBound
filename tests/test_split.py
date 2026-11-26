import csv
import hashlib
import shutil
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import Iterator
from unittest import TestCase
from uuid import uuid4

from pipeline.split import SplitContract, scan_split, verify_documented_contract


@contextmanager
def fixture_directory() -> Iterator[Path]:
    parent = Path(__file__).resolve().parents[1] / "data" / "processed"
    parent.mkdir(parents=True, exist_ok=True)
    directory = parent / f"split-test-{uuid4().hex}"
    directory.mkdir()
    try:
        yield directory
    finally:
        shutil.rmtree(directory)


def write_source(path: Path, rows: list[tuple[int, int, int]]) -> str:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["TransactionID", "TransactionDT", "isFraud"])
        writer.writerows(rows)
    return hashlib.sha256(path.read_bytes()).hexdigest()


class SplitTests(TestCase):
    def test_boundary_rows_and_timestamp_ties_stay_in_one_period(self) -> None:
        with fixture_directory() as directory:
            source = directory / "transactions.csv"
            digest = write_source(source, [(1, 9, 0), (2, 10, 1), (3, 10, 0), (4, 11, 0), (5, 20, 1), (6, 20, 0), (7, 21, 1)])
            contract = SplitContract(digest, 10, 20, (3, 3, 1))

            manifest = scan_split(source, contract)

            self.assertEqual(manifest["source_sha256"], digest)
            self.assertEqual(manifest["boundaries"], {"train_end_inclusive": 10, "validation_end_inclusive": 20})
            self.assertEqual(manifest["counts"], {"train": 3, "validation": 3, "final_test": 1})
            self.assertEqual(manifest["total_rows"], 7)
            self.assertNotIn("isFraud", str(manifest))
            self.assertNotIn("TransactionID", str(manifest))

    def test_unsorted_input_still_yields_disjoint_chronological_ranges(self) -> None:
        with fixture_directory() as directory:
            source = directory / "transactions.csv"
            digest = write_source(source, [(7, 21, 1), (5, 20, 1), (2, 10, 0), (4, 11, 1), (1, 9, 0)])
            manifest = scan_split(source, SplitContract(digest, 10, 20, (2, 2, 1)))

            self.assertEqual(manifest["period_ranges"], {
                "train": {"min": 9, "max": 10},
                "validation": {"min": 11, "max": 20},
                "final_test": {"min": 21, "max": 21},
            })
            self.assertLess(manifest["period_ranges"]["train"]["max"], manifest["period_ranges"]["validation"]["min"])
            self.assertLess(manifest["period_ranges"]["validation"]["max"], manifest["period_ranges"]["final_test"]["min"])

    def test_changed_source_is_rejected(self) -> None:
        with fixture_directory() as directory:
            source = directory / "transactions.csv"
            digest = write_source(source, [(1, 9, 0), (2, 11, 1), (3, 21, 0)])
            contract = SplitContract(digest, 10, 20, (1, 1, 1))
            write_source(source, [(1, 9, 0), (2, 11, 1), (3, 21, 0), (4, 21, 1)])

            with self.assertRaisesRegex(ValueError, "source SHA-256"):
                scan_split(source, contract)

    def test_wrong_boundary_or_expected_counts_are_rejected(self) -> None:
        with fixture_directory() as directory:
            source = directory / "transactions.csv"
            digest = write_source(source, [(1, 9, 0), (2, 10, 1), (3, 11, 0), (4, 21, 1)])
            contract = SplitContract(digest, 10, 20, (2, 1, 1))

            with self.assertRaisesRegex(ValueError, "counts"):
                scan_split(source, replace(contract, train_end=9))
            with self.assertRaisesRegex(ValueError, "counts"):
                scan_split(source, replace(contract, expected_counts=(1, 2, 1)))

    def test_labels_cannot_change_period_counts(self) -> None:
        with fixture_directory() as directory:
            source = directory / "transactions.csv"
            original = write_source(source, [(1, 9, 0), (2, 11, 1), (3, 21, 0)])
            first = scan_split(source, SplitContract(original, 10, 20, (1, 1, 1)))
            changed = write_source(source, [(1, 9, 1), (2, 11, 0), (3, 21, 1)])
            second = scan_split(source, SplitContract(changed, 10, 20, (1, 1, 1)))

            self.assertEqual(first["counts"], second["counts"])
            self.assertEqual(first["period_ranges"], second["period_ranges"])

    def test_written_contract_mismatch_is_rejected_even_when_counts_could_match(self) -> None:
        with fixture_directory() as directory:
            evaluation = directory / "evaluation.md"
            inventory = directory / "inventory.md"
            contract = SplitContract("a" * 64, 10, 20, (2, 2, 1))
            evaluation.write_text(
                "| Train | `TransactionDT <= 10` | 2 | 40% |\n"
                "| Validation | `10 < TransactionDT <= 20` | 2 | 40% |\n"
                "| Final test | `TransactionDT > 20` | 1 | 20% |\n",
                encoding="utf-8",
            )
            inventory.write_text(f"| `data/raw/train_transaction.csv` | `{contract.source_sha256}` | 5 | 3 |\n", encoding="utf-8")
            verify_documented_contract(contract, evaluation, inventory)

            evaluation.write_text(evaluation.read_text(encoding="utf-8").replace("<= 10", "<= 11"), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "boundaries or counts"):
                verify_documented_contract(contract, evaluation, inventory)
