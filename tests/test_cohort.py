import csv
import hashlib
import shutil
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator
from unittest import TestCase
from uuid import uuid4

from pipeline.cohort import (
    CohortRule,
    access_eligible_labels,
    build_complete_day_cohorts,
    scan_cohort_source,
)
from pipeline.split import SplitContract, period_for_time


TRAIN_END = 8_745_772
VALIDATION_END = 12_192_842


@contextmanager
def fixture_directory() -> Iterator[Path]:
    parent = Path(__file__).resolve().parents[1] / "data" / "processed"
    parent.mkdir(parents=True, exist_ok=True)
    directory = parent / f"cohort-test-{uuid4().hex}"
    directory.mkdir()
    try:
        yield directory
    finally:
        shutil.rmtree(directory)


class GuardedRow(dict):
    def __getitem__(self, key):
        if key == "isFraud":
            raise AssertionError("cohort construction accessed a label")
        return super().__getitem__(key)


def fixture_rows() -> list[GuardedRow]:
    times = [
        TRAIN_END,                    # train
        TRAIN_END + 1, 8_812_799,     # validation, excluded day 101
        8_812_800, 12_182_399,        # validation, eligible days 102 and 140
        12_182_400, VALIDATION_END,   # validation, excluded day 141
        VALIDATION_END + 1, 12_268_799,  # final test, excluded day 141
        12_268_800, 15_724_799,       # final test, eligible days 142 and 181
        15_724_800, 15_811_131,       # final test, excluded day 182
    ]
    return [GuardedRow(TransactionID=index, TransactionDT=time, isFraud="unopened")
            for index, time in enumerate(times, start=1)]


def fixture_contract() -> SplitContract:
    return SplitContract("fixture", TRAIN_END, VALIDATION_END, (1, 6, 6))


def fixture_rules() -> tuple[CohortRule, CohortRule]:
    return (
        CohortRule("validation", 102, 140, 6, 2, ((101, 2), (141, 2))),
        CohortRule("final_test", 142, 181, 6, 2, ((141, 2), (182, 2))),
    )


class CohortTests(TestCase):
    def test_inclusive_exclusive_boundaries_and_whole_day_membership(self) -> None:
        cohorts = build_complete_day_cohorts(
            fixture_rows(), fixture_contract(), fixture_rules(), source_sha256="fixture"
        )

        self.assertEqual(cohorts.eligible_ids("validation"), frozenset({4, 5}))
        self.assertEqual(cohorts.eligible_ids("final_test"), frozenset({10, 11}))
        self.assertTrue(cohorts.is_eligible("validation", 8_812_800))
        self.assertTrue(cohorts.is_eligible("validation", 12_182_399))
        self.assertFalse(cohorts.is_eligible("validation", 8_812_799))
        self.assertFalse(cohorts.is_eligible("validation", 12_182_400))
        self.assertTrue(cohorts.is_eligible("final_test", 12_268_800))
        self.assertTrue(cohorts.is_eligible("final_test", 15_724_799))
        self.assertFalse(cohorts.is_eligible("final_test", 12_268_799))
        self.assertFalse(cohorts.is_eligible("final_test", 15_724_800))

    def test_cohort_filter_does_not_change_frozen_split_assignment(self) -> None:
        contract = fixture_contract()
        before = [period_for_time(row["TransactionDT"], contract) for row in fixture_rows()]
        cohorts = build_complete_day_cohorts(
            fixture_rows(), contract, fixture_rules(), source_sha256="fixture"
        )

        self.assertEqual(cohorts.split_counts, {"train": 1, "validation": 6, "final_test": 6})
        self.assertEqual(before, [
            "train",
            "validation", "validation", "validation", "validation", "validation", "validation",
            "final_test", "final_test", "final_test", "final_test", "final_test", "final_test",
        ])

    def test_manifest_reconciles_original_eligible_and_boundary_exclusions(self) -> None:
        manifest = build_complete_day_cohorts(
            fixture_rows(), fixture_contract(), fixture_rules(), source_sha256="fixture"
        ).manifest()

        validation = manifest["periods"]["validation"]
        final_test = manifest["periods"]["final_test"]
        self.assertEqual(validation["reconciliation"], {
            "original_count": 6, "eligible_count": 2, "excluded_count": 4, "matches": True
        })
        self.assertEqual(validation["excluded_by_boundary_day"], {"101": 2, "141": 2})
        self.assertEqual(final_test["reconciliation"], {
            "original_count": 6, "eligible_count": 2, "excluded_count": 4, "matches": True
        })
        self.assertEqual(final_test["excluded_by_boundary_day"], {"141": 2, "182": 2})
        self.assertNotIn("eligible_ids", str(manifest))
        self.assertNotIn("isFraud", str(manifest))

    def test_ineligible_ids_are_filtered_before_label_access(self) -> None:
        cohorts = build_complete_day_cohorts(
            fixture_rows(), fixture_contract(), fixture_rules(), source_sha256="fixture"
        )
        accessed = []

        def label_loader(eligible_ids: frozenset[int]):
            accessed.extend(sorted(eligible_ids))
            if eligible_ids & {8, 9, 12, 13}:
                raise AssertionError("an excluded final-test label was accessed")
            return {identifier: identifier % 2 for identifier in eligible_ids}

        labels = access_eligible_labels(cohorts, "final_test", label_loader)

        self.assertEqual(accessed, [10, 11])
        self.assertEqual(labels, {10: 0, 11: 1})

    def test_source_scan_uses_id_and_time_and_records_source_hash(self) -> None:
        with fixture_directory() as directory:
            source = directory / "transactions.csv"
            with source.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(["unused", "TransactionDT", "TransactionID"])
                for row in fixture_rows():
                    writer.writerow(["must remain unused", row["TransactionDT"], row["TransactionID"]])
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            contract = SplitContract(digest, TRAIN_END, VALIDATION_END, (1, 6, 6))

            cohorts = scan_cohort_source(source, contract, fixture_rules())

            self.assertEqual(cohorts.manifest()["source_sha256"], digest)
            self.assertEqual(cohorts.manifest()["construction_fields"], [
                "TransactionID", "TransactionDT"
            ])
