"""Validate the frozen IEEE-CIS temporal split and write aggregate evidence only."""

from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from pathlib import Path

from scripts.inspect_dataset import sha256_file


@dataclass(frozen=True)
class SplitContract:
    source_sha256: str
    train_end: int
    validation_end: int
    expected_counts: tuple[int, int, int]


# Frozen in docs/DATA_INVENTORY.md and docs/EVALUATION_CONTRACT.md.
FROZEN_CONTRACT = SplitContract(
    source_sha256="3a5c83ab6b3cc13dcabe5ffa9f522307fd5f7f7b6e6f6a60c32284ca6283d642",
    train_end=8_745_772,
    validation_end=12_192_842,
    expected_counts=(354_324, 118_108, 118_108),
)
PERIODS = ("train", "validation", "final_test")


def period_for_time(relative_seconds: int, contract: SplitContract) -> str:
    if relative_seconds < 0:
        raise ValueError("TransactionDT must be nonnegative relative seconds")
    if relative_seconds <= contract.train_end:
        return "train"
    if relative_seconds <= contract.validation_end:
        return "validation"
    return "final_test"


def scan_split(source: Path, contract: SplitContract = FROZEN_CONTRACT) -> dict:
    """Count periods without reading labels or retaining transaction rows."""
    if contract.train_end >= contract.validation_end:
        raise ValueError("Split boundaries must be strictly increasing")
    if len(contract.expected_counts) != 3 or any(count <= 0 for count in contract.expected_counts):
        raise ValueError("Expected split counts must contain three positive values")

    source = Path(source)
    source_sha256 = sha256_file(source)
    if source_sha256 != contract.source_sha256:
        raise ValueError("Transaction source SHA-256 disagrees with the frozen contract")

    counts = dict.fromkeys(PERIODS, 0)
    ranges: dict[str, dict[str, int | None]] = {
        period: {"min": None, "max": None} for period in PERIODS
    }
    with source.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if not header or header.count("TransactionDT") != 1:
            raise ValueError("Expected exactly one TransactionDT column")
        time_index = header.index("TransactionDT")
        for row in reader:
            if len(row) != len(header):
                raise ValueError("Malformed transaction CSV row")
            try:
                relative_seconds = int(row[time_index])
            except ValueError as exc:
                raise ValueError("Invalid TransactionDT value") from exc
            period = period_for_time(relative_seconds, contract)
            counts[period] += 1
            bounds = ranges[period]
            bounds["min"] = relative_seconds if bounds["min"] is None else min(bounds["min"], relative_seconds)
            bounds["max"] = relative_seconds if bounds["max"] is None else max(bounds["max"], relative_seconds)

    if tuple(counts[period] for period in PERIODS) != contract.expected_counts:
        raise ValueError("Observed split counts disagree with the frozen contract")
    if not (
        ranges["train"]["max"] <= contract.train_end < ranges["validation"]["min"]
        and ranges["validation"]["max"] <= contract.validation_end < ranges["final_test"]["min"]
    ):
        raise ValueError("Split period ranges overlap or disagree with boundaries")
    if sha256_file(source) != source_sha256:
        raise ValueError("Transaction source SHA-256 changed during the scan")

    return {
        "schema_version": 1,
        "source_sha256": source_sha256,
        "time_unit": "relative_seconds",
        "boundaries": {
            "train_end_inclusive": contract.train_end,
            "validation_end_inclusive": contract.validation_end,
        },
        "tie_policy": "equal TransactionDT values stay in one period",
        "counts": counts,
        "total_rows": sum(counts.values()),
        "period_ranges": ranges,
    }


def verify_documented_contract(contract: SplitContract, evaluation: Path, inventory: Path) -> None:
    """Reject code constants that drift from the frozen written contracts."""
    def table_row(document: Path, label: str) -> list[str]:
        for line in document.read_text(encoding="utf-8").splitlines():
            cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
            if cells[0] == label:
                return cells
        raise ValueError(f"Missing documented contract row: {label}")

    train = table_row(evaluation, "Train")
    validation = table_row(evaluation, "Validation")
    final_test = table_row(evaluation, "Final test")
    expected = (
        (train[1], train[2], f"`TransactionDT <= {contract.train_end:,}`", f"{contract.expected_counts[0]:,}"),
        (validation[1], validation[2], f"`{contract.train_end:,} < TransactionDT <= {contract.validation_end:,}`", f"{contract.expected_counts[1]:,}"),
        (final_test[1], final_test[2], f"`TransactionDT > {contract.validation_end:,}`", f"{contract.expected_counts[2]:,}"),
    )
    if any(actual_rule != expected_rule or actual_count != expected_count
           for actual_rule, actual_count, expected_rule, expected_count in expected):
        raise ValueError("Documented split boundaries or counts disagree with the frozen contract")
    source = table_row(inventory, "`data/raw/train_transaction.csv`")
    if source[1] != f"`{contract.source_sha256}`":
        raise ValueError("Documented transaction source SHA-256 disagrees with the frozen contract")


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    source = root / "data" / "raw" / "train_transaction.csv"
    output = root / "data" / "processed" / "split_manifest.json"
    verify_documented_contract(
        FROZEN_CONTRACT,
        root / "docs" / "EVALUATION_CONTRACT.md",
        root / "docs" / "DATA_INVENTORY.md",
    )
    manifest = scan_split(source)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("Wrote aggregate split manifest to data/processed/split_manifest.json")


if __name__ == "__main__":
    main()
