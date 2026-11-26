"""Inventory permitted IEEE-CIS training files without exporting raw records."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _rows(path: Path, required: set[str]):
    with path.open("r", newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        columns = reader.fieldnames
        if not columns or not required.issubset(columns):
            missing = sorted(required - set(columns or []))
            raise ValueError(f"Missing required columns in {path.name}: {', '.join(missing)}")
        yield columns
        for row in reader:
            if None in row:
                raise ValueError(f"Malformed CSV row in {path.name}")
            yield row


def inspect_files(transactions: Path, identity: Path) -> dict:
    """Return aggregate counts for a left join on unique TransactionID values."""
    transactions = Path(transactions)
    identity = Path(identity)
    identity_iter = _rows(identity, {"TransactionID"})
    identity_columns = next(identity_iter)
    identity_ids: set[str] = set()
    identity_rows = 0
    for row in identity_iter:
        transaction_id = row["TransactionID"]
        if not transaction_id:
            raise ValueError("Empty TransactionID in identity")
        if transaction_id in identity_ids:
            raise ValueError("Duplicate TransactionID in identity")
        identity_ids.add(transaction_id)
        identity_rows += 1

    transaction_iter = _rows(transactions, {"TransactionID", "TransactionDT", "isFraud"})
    transaction_columns = next(transaction_iter)
    transaction_ids: set[str] = set()
    label_counts = {"0": 0, "1": 0}
    min_time: int | None = None
    max_time: int | None = None
    matched_identity_rows = 0
    transaction_rows = 0
    for row in transaction_iter:
        transaction_id = row["TransactionID"]
        if not transaction_id:
            raise ValueError("Empty TransactionID in transaction")
        if transaction_id in transaction_ids:
            raise ValueError("Duplicate TransactionID in transaction")
        transaction_ids.add(transaction_id)

        label = row["isFraud"]
        if label not in label_counts:
            raise ValueError("Invalid or missing isFraud label")
        try:
            relative_seconds = int(row["TransactionDT"])
        except (TypeError, ValueError) as exc:
            raise ValueError("Invalid TransactionDT value") from exc

        label_counts[label] += 1
        min_time = relative_seconds if min_time is None else min(min_time, relative_seconds)
        max_time = relative_seconds if max_time is None else max(max_time, relative_seconds)
        matched_identity_rows += transaction_id in identity_ids
        transaction_rows += 1

    if transaction_rows == 0:
        raise ValueError("Transaction file has no data rows")
    missing_identity_rows = transaction_rows - matched_identity_rows
    return {
        "schema_version": 1,
        "source_sha256": {"transaction": sha256_file(transactions), "identity": sha256_file(identity)},
        "columns": {"transaction": transaction_columns, "identity": identity_columns},
        "transaction_rows": transaction_rows,
        "identity_rows": identity_rows,
        "joined_rows": transaction_rows,
        "matched_identity_rows": matched_identity_rows,
        "missing_identity_rows": missing_identity_rows,
        "missing_identity_fraction": missing_identity_rows / transaction_rows,
        "unmatched_identity_rows": len(identity_ids - transaction_ids),
        "label_counts": label_counts,
        "relative_time_seconds": {"min": min_time, "max": max_time},
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--transactions", type=Path, required=True)
    parser.add_argument("--identity", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    manifest = inspect_files(args.transactions, args.identity)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote aggregate inventory to {args.output}")


if __name__ == "__main__":
    main()
