"""Invented payments for experiment tests. No value comes from the real dataset."""

from __future__ import annotations

import random

from core.features import ALLOWED_CURRENT_FIELDS
from experiments.source import PAYMENT_COLUMNS, TrainingContract, extract_training_source

DAY = 86_400
CARD = {"card1": "1001", "card2": "20", "card3": "30", "card4": "visa", "card5": "50",
        "card6": "debit", "addr1": "300", "addr2": "87", "P_emaildomain": "a.test",
        "R_emaildomain": "", "ProductCD": "W"}


def payment(identifier, when, amount="10", **changes):
    row = {"TransactionID": str(identifier), "TransactionDT": str(when),
           "TransactionAmt": amount, **CARD, **changes}
    return {name: row[name] for name in PAYMENT_COLUMNS}


def random_payments(seed, count=120, days=10, step=1_800):
    """Few keys, coarse times and gaps, so ties and exact window edges happen often."""
    rng = random.Random(seed)
    times = sorted(DAY + rng.randrange(days * DAY // step) * step + rng.choice((0, 0, 0, 1))
                   for _ in range(count))
    pick = lambda *values: rng.choice(values)
    return [payment(
        5_000 + i, when, pick("10", "10", "25.5", "99.995", "0", "", "3.125"),
        card1=pick("1001", "1001", "1002"), card2=pick("20", "20", "20", ""),
        card6=pick("debit", "debit", "credit"),
        addr1=pick("300", "300", "310", ""), P_emaildomain=pick("a.test", "a.test", "b.test", ""),
        ProductCD=pick("W", "W", "C"),
    ) for i, when in enumerate(times)]


def raw_source(path, payments, labels, *, tail=b"", extra_columns=6):
    """A wide raw file like the real one: the label sits before the payment fields."""
    header = ["TransactionID", "isFraud"] + list(PAYMENT_COLUMNS[1:]) + [
        f"X{i}" for i in range(extra_columns)]
    lines = [",".join(header)]
    for row, label in zip(payments, labels, strict=True):
        lines.append(",".join([row["TransactionID"], str(label)]
                              + [row[n] for n in PAYMENT_COLUMNS[1:]] + [""] * extra_columns))
    body = ("\n".join(lines) + "\n").encode()
    path.write_bytes(body + tail)
    return len(body)


def contract_for(payments, labels, **changes):
    times = [int(row["TransactionDT"]) for row in payments]
    values = dict(split_name="synthetic", recorded_source_sha256="0" * 64, source_bytes=None,
                  rows=len(payments), first_time=times[0], last_time=times[-1],
                  train_end=times[-1], positives=sum(labels))
    return TrainingContract(**{**values, **changes})


def make_source(folder, payments, labels):
    raw = folder / "raw.csv"
    raw_source(raw, payments, labels)
    contract = contract_for(payments, labels)
    extract_training_source(raw, folder / "source", contract)
    return folder / "source", contract


assert set(CARD) | {"TransactionAmt"} == set(ALLOWED_CURRENT_FIELDS)
