"""Invented payments covering the real window days, for rehearsing the whole plan."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
import random

from core.features import ALLOWED_CURRENT_FIELDS
from experiments.runner import RunData, load_data
from experiments.source import TrainingContract, extract_training_source


def synthetic_rows(seed: int = 1, days: int = 100, per_day: int = 100) -> Iterator[list[str]]:
    """Rows with a label second, like the raw file. A few quiet days get no review slot."""
    rng = random.Random(seed)
    identifier = 9_000_000
    for day in range(1, days + 1):
        count = 60 if day % 17 == 0 else per_day + rng.randrange(12)
        for when in sorted(day * 86_400 + rng.randrange(86_400) for _ in range(count)):
            identifier += 1
            card = rng.randrange(300)
            row = {
                "TransactionAmt": f"{rng.choice((10, 25, 59.95, 117, 1200)) * (1 + card % 3):.2f}",
                "ProductCD": rng.choice("WWWCH"), "card1": str(1_000 + card),
                "card2": str(100 + card % 40), "card3": "150", "card4": rng.choice(("visa", "mc")),
                "card5": str(200 + card % 7), "card6": rng.choice(("debit", "credit")),
                "addr1": rng.choice((str(300 + card % 30), str(300 + card % 30), "")),
                "addr2": "87", "P_emaildomain": rng.choice(("a.test", "b.test", "")),
                "R_emaildomain": "",
            }
            yield [str(identifier), str(int(rng.random() < .04)), str(when),
                   *(row[name] for name in ALLOWED_CURRENT_FIELDS)]


def synthetic_data(folder: Path, **shape: int) -> RunData:
    """Pass invented rows through the same extraction, checks and loading as real ones."""
    rows = list(synthetic_rows(**shape))
    raw = Path(folder) / "invented.csv"
    header = ("TransactionID", "isFraud", "TransactionDT", *ALLOWED_CURRENT_FIELDS)
    raw.write_text("\n".join(",".join(row) for row in [header, *rows]) + "\n",
                   encoding="utf-8", newline="\n")
    contract = TrainingContract(
        split_name="invented", recorded_source_sha256="0" * 64, source_bytes=None, rows=len(rows),
        first_time=int(rows[0][2]), last_time=int(rows[-1][2]), train_end=int(rows[-1][2]),
        positives=sum(row[1] == "1" for row in rows))
    extract_training_source(raw, Path(folder) / "source", contract)
    return load_data(Path(folder) / "source", contract, "synthetic")
