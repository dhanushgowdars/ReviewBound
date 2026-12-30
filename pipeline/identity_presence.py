"""D-020's identity reader: which eligible payments have an identity record. Nothing else.

It reads one column, `TransactionID`, from an identity file, and answers, for each eligible payment
ID the caller gives, whether that ID appears. It keeps no other ID and reads no other column. N3
and A0 use no identity input; this only lets the final report show results for payments with and
without an identity record (D-020, point 1).

It is built and rehearsed with invented files. The real identity file is read only inside the
separately approved final run (D-020, point 3): the reader refuses it unless its caller states
that it runs there. That statement is the final-run command's job, behind its own approval
checks. Errors name a line number or a reason, never an ID or a value.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
import csv
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
REAL_IDENTITY = ROOT / "data" / "raw" / "train_identity.csv"
REAL_NAME = REAL_IDENTITY.name
ID_COLUMN = "TransactionID"
WHOLE_NUMBER = re.compile(r"[0-9]{1,18}")
MAX_FIELD = 1 << 20


class IdentityRefused(ValueError):
    """A reason without any ID or value."""


def _is_real(path: Path) -> bool:
    # A copy with the real name counts as real too, so a moved file is not read by mistake.
    return path.name == REAL_NAME or path.resolve() == REAL_IDENTITY.resolve()


def identity_presence(path: Path, eligible: Iterable[int], *,
                      inside_approved_final_run: bool = False) -> Mapping[int, bool]:
    """For each eligible payment ID, whether it appears in the identity file's TransactionID column."""
    path = Path(path)
    if _is_real(path) and not inside_approved_final_run:
        raise IdentityRefused("the real identity file is read only inside the approved final run")
    wanted: set[int] = set()
    for value in eligible:
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise IdentityRefused("eligible payment IDs must be whole numbers, not negative")
        wanted.add(value)
    found: set[int] = set()
    csv.field_size_limit(MAX_FIELD)
    with path.open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if header is None:
            raise IdentityRefused("the identity file is empty")
        header = [name.strip().lstrip("\ufeff") for name in header]
        if header.count(ID_COLUMN) != 1:
            raise IdentityRefused("the identity file needs exactly one TransactionID column")
        column = header.index(ID_COLUMN)
        for line, row in enumerate(reader, start=2):
            if not row:
                continue
            if len(row) != len(header):
                raise IdentityRefused(f"line {line} has the wrong number of fields")
            cell = row[column].strip()
            if not WHOLE_NUMBER.fullmatch(cell):
                raise IdentityRefused(f"line {line} has a TransactionID that is not a whole number")
            identifier = int(cell)
            if identifier in wanted:
                found.add(identifier)
            # Every other ID and every other column is dropped here, unkept.
    return {identifier: identifier in found for identifier in sorted(wanted)}


def presence_counts(presence: Mapping[int, bool]) -> dict[str, int]:
    """Totals only, for reports."""
    present = sum(1 for value in presence.values() if value)
    return {"eligible": len(presence), "with_identity": present, "without_identity": len(presence) - present}
