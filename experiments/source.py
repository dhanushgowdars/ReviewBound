"""The training-only source: how it is cut from the raw file, and how it is checked before use.

The raw file is in time order, so its training rows come first. `training_lines` asks the
operating system only for bytes that must belong to those rows, so no later row or label is
ever read. Payments and labels are stored apart, and feature code opens only the payments.
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import tempfile
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path

from core.features import ALLOWED_CURRENT_FIELDS
from pipeline.split import FROZEN_CONTRACT


ROOT = Path(__file__).resolve().parents[1]
RAW_SOURCE = ROOT / "data" / "raw" / "train_transaction.csv"
TRAINING_DIRECTORY = ROOT / "data" / "processed" / "m2-training-only"
PAYMENT_COLUMNS = ("TransactionID", "TransactionDT") + ALLOWED_CURRENT_FIELDS
LABEL_COLUMNS = ("TransactionID", "isFraud")
FILES = {"manifest.json", "payments.csv", "labels.csv"}
CHUNK = 1 << 20


class SourceRejected(ValueError):
    """The data is missing, changed, unexpected or not proved to be training-only."""


@dataclass(frozen=True)
class TrainingContract:
    split_name: str
    recorded_source_sha256: str  # From the inventory. Rehashing would read later rows.
    source_bytes: int | None
    rows: int
    first_time: int
    last_time: int
    train_end: int
    positives: int
    payments_sha256: str | None = None
    labels_sha256: str | None = None


# Counts and times: docs/EVALUATION_CONTRACT.md and data/processed/split_manifest.json.
FROZEN_TRAINING = TrainingContract(
    split_name="frozen chronological 60/20/20, training period",
    recorded_source_sha256=FROZEN_CONTRACT.source_sha256,
    source_bytes=683_351_067,
    rows=FROZEN_CONTRACT.expected_counts[0],
    first_time=86_400,
    last_time=FROZEN_CONTRACT.train_end,
    train_end=FROZEN_CONTRACT.train_end,
    positives=11_988,
    payments_sha256="2fd39bafdc079c042ca4843c7c9e365bcf08c6e72a344e682017b7a7666c85eb",
    labels_sha256="510c94b41de2a6c61621c1ff3b8a552fb435b14360ca7914bf86c2ea848aa2ed",
)


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while block := handle.read(CHUNK):
            digest.update(block)
    return digest.hexdigest()


def training_lines(path: Path, rows: int, audit: dict[str, int] | None = None) -> Iterator[str]:
    """Yield the header and the first `rows` lines without reading one byte beyond them.

    A line with n columns has at least n bytes: n-1 commas and a line end. So while k lines are
    still incomplete, the next k*n bytes, less those already held, must belong to them.
    """
    if rows <= 0:
        raise ValueError("rows must be positive")
    read = 0
    with Path(path).open("rb", buffering=0) as handle:
        header = bytearray()
        while not header.endswith(b"\n"):
            byte = handle.read(1)
            if not byte:
                raise SourceRejected("the source ended inside its header")
            header += byte
        read += len(header)
        text = header.decode("utf-8-sig").rstrip("\r\n")
        shortest = len(text.split(","))
        yield text
        held, remaining = b"", rows
        while remaining:
            safe = max(1, remaining * shortest - len(held))
            block = handle.read(min(CHUNK, safe))
            if not block:
                raise SourceRejected("the source ended before the training rows did")
            read += len(block)
            *lines, held = (held + block).split(b"\n")
            for line in lines:
                yield line.decode("utf-8").rstrip("\r")
            remaining -= len(lines)
        if remaining or held:
            raise SourceRejected("read past the training rows")  # Unreachable by construction.
    if audit is not None:
        audit["bytes_read"] = read


def _cells(line: str, width: int) -> list[str]:
    cells = next(csv.reader([line]))
    if len(cells) != width:
        raise SourceRejected("malformed source row")
    return cells


def _write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8",
                    newline="\n")


def extract_training_source(
    source: Path = RAW_SOURCE,
    directory: Path = TRAINING_DIRECTORY,
    contract: TrainingContract = FROZEN_TRAINING,
) -> dict[str, object]:
    """Create the training-only folder once. It is never overwritten."""
    source, directory = Path(source), Path(directory)
    if directory.exists():
        raise FileExistsError(f"training source already exists: {directory.name}")
    if contract.source_bytes is not None and source.stat().st_size != contract.source_bytes:
        raise SourceRejected("the raw source size disagrees with the contract")
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent, prefix=".m2-extract-") as temporary:
        building = Path(temporary) / "source"
        building.mkdir()
        audit: dict[str, int] = {}
        lines = training_lines(source, contract.rows, audit)
        header = next(csv.reader([next(lines)]))
        needed = PAYMENT_COLUMNS + ("isFraud",)
        if any(header.count(name) != 1 for name in needed):
            raise SourceRejected("the source is missing a unique required column")
        at = {name: header.index(name) for name in needed}
        seen: set[str] = set()
        previous = first = None
        positives = count = 0
        with (building / "payments.csv").open("w", newline="", encoding="utf-8") as payments, \
                (building / "labels.csv").open("w", newline="", encoding="utf-8") as labels:
            payment_rows = csv.writer(payments, lineterminator="\n")
            label_rows = csv.writer(labels, lineterminator="\n")
            payment_rows.writerow(PAYMENT_COLUMNS)
            label_rows.writerow(LABEL_COLUMNS)
            for line in lines:
                cells = _cells(line, len(header))
                when, identifier = int(cells[at["TransactionDT"]]), cells[at["TransactionID"]]
                if when > contract.train_end or (previous is not None and when < previous):
                    raise SourceRejected("a row is out of order or after the training period")
                if identifier in seen:
                    raise SourceRejected("duplicate TransactionID")
                label = cells[at["isFraud"]]
                if label not in {"0", "1"}:
                    raise SourceRejected("a training label is not 0 or 1")
                seen.add(identifier)
                first = when if first is None else first
                previous = when
                count += 1
                positives += label == "1"
                payment_rows.writerow([cells[at[name]] for name in PAYMENT_COLUMNS])
                label_rows.writerow([identifier, label])
        if (count, first, previous, positives) != (
                contract.rows, contract.first_time, contract.last_time, contract.positives):
            raise SourceRejected("extracted counts or times disagree with the contract")
        manifest = _expected_manifest(contract, {
            name: file_sha256(building / name) for name in ("payments.csv", "labels.csv")})
        manifest["generation"]["source_bytes_read"] = audit["bytes_read"]
        manifest["generation"]["source_bytes_total"] = source.stat().st_size
        _write_json(building / "manifest.json", manifest)
        verify_training_source(building, contract)
        os.rename(building, directory)
    return manifest


def _expected_manifest(contract: TrainingContract, hashes: dict[str, str]) -> dict[str, object]:
    return {
        "schema_version": 1,
        "kind": "training_only",
        "source": {
            "name": "IEEE-CIS train_transaction.csv",
            "recorded_sha256": contract.recorded_source_sha256,
            "note": "Taken from the inventory, not recomputed, because hashing the whole file "
                    "would read later rows.",
        },
        "split": {"name": contract.split_name, "train_end_inclusive": contract.train_end},
        "rows": contract.rows,
        "positive_labels": contract.positives,
        "time_range": [contract.first_time, contract.last_time],
        "feature_allowlist": list(ALLOWED_CURRENT_FIELDS),
        "schema": {"payments.csv": list(PAYMENT_COLUMNS), "labels.csv": list(LABEL_COLUMNS)},
        "files_sha256": hashes,
        "generation": {
            "method": "experiments.source.extract_training_source",
            "access": "bounded sequential read that stops at the last training byte",
        },
        "verification": "verified",
    }


def verify_training_source(
    directory: Path = TRAINING_DIRECTORY, contract: TrainingContract = FROZEN_TRAINING,
) -> dict[str, object]:
    """Check everything except the rows, which the loaders check as they read."""
    directory = Path(directory)
    if not directory.is_dir():
        raise SourceRejected("the training-only source is missing")
    present = {entry.name for entry in directory.iterdir()}
    if present != FILES:
        raise SourceRejected(f"unexpected training source files: {sorted(present ^ FILES)}")
    try:
        manifest = json.loads((directory / "manifest.json").read_text(encoding="utf-8"))
        hashes = dict(manifest["files_sha256"])
        generation = dict(manifest["generation"])
    except (ValueError, KeyError, TypeError) as error:
        raise SourceRejected("the training manifest is not readable") from error
    expected = _expected_manifest(contract, hashes)
    for key in ("source_bytes_read", "source_bytes_total"):
        if not isinstance(generation.get(key), int):
            raise SourceRejected("the training manifest does not record how it was read")
        expected["generation"][key] = generation[key]
    if manifest != expected:
        raise SourceRejected("the training manifest disagrees with the frozen contract")
    pinned = {"payments.csv": contract.payments_sha256, "labels.csv": contract.labels_sha256}
    if set(hashes) != set(pinned):
        raise SourceRejected("the training manifest must hash both files")
    for name, pin in pinned.items():
        observed = file_sha256(directory / name)
        if observed != hashes[name] or (pin is not None and observed != pin):
            raise SourceRejected(f"{name} does not match its recorded hash")
    return manifest


def _rows(path: Path, columns: tuple[str, ...]) -> Iterator[list[str]]:
    with path.open("r", newline="", encoding="utf-8") as handle:
        reader = csv.reader(handle)
        if tuple(next(reader, ())) != columns:
            raise SourceRejected(f"{path.name} has an unexpected header")
        for cells in reader:
            if len(cells) != len(columns):
                raise SourceRejected(f"{path.name} has a malformed row")
            yield cells


def stream_payments(
    directory: Path = TRAINING_DIRECTORY, contract: TrainingContract = FROZEN_TRAINING,
    *, limit: int | None = None,
) -> Iterator[dict[str, str]]:
    """Yield verified payments in time order. There is no label in them to misuse."""
    verify_training_source(directory, contract)
    previous, count = -1, 0
    for cells in _rows(Path(directory) / "payments.csv", PAYMENT_COLUMNS):
        row = dict(zip(PAYMENT_COLUMNS, cells))
        when = int(row["TransactionDT"])
        if when > contract.train_end or when < previous:
            raise SourceRejected("a payment is out of order or after the training period")
        previous = when
        if limit is not None and count >= limit:
            return
        count += 1
        yield row
    if limit is None and count != contract.rows:
        raise SourceRejected("the payment count disagrees with the contract")


def load_training_labels(
    directory: Path = TRAINING_DIRECTORY, contract: TrainingContract = FROZEN_TRAINING,
) -> dict[int, int]:
    verify_training_source(directory, contract)
    labels = {int(cells[0]): int(cells[1])
              for cells in _rows(Path(directory) / "labels.csv", LABEL_COLUMNS)}
    if len(labels) != contract.rows or sum(labels.values()) != contract.positives:
        raise SourceRejected("the label counts disagree with the contract")
    return labels
