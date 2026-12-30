"""The labelled examples on the start page (part 5.1), from the invented demo day only.

    python scripts/entry_examples.py --write

Reads the same code that makes every visitor's practice session: `pipeline/demo_fixture.py`,
`core/demo_scorer.py` and `core/review_policy.py`. No database, no dataset, no model and no outcome.
`tests/test_entry_examples.py` fails when the file and that code differ.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.demo_scorer import explain_payment, score_payments  # noqa: E402
from core.review_policy import allocate_daily  # noqa: E402
from pipeline.demo_fixture import DAY_SECONDS, DEMO_DAY, demo_day, demo_history  # noqa: E402

OUTPUT = ROOT / "web/src/data/entryExamples.json"
PRACTICE_BUDGET = 0.01


def entry_examples() -> dict:
    scored = score_payments(demo_history(), demo_day())
    arrived = {item.payment.transaction_id: position for position, item in enumerate(
        sorted(scored, key=lambda item: (item.payment.transaction_dt, item.payment.transaction_id)))}
    # The shared ranking order of core/review_policy.py.
    ranked = sorted(scored, key=lambda item: (-item.score, item.payment.transaction_dt, item.payment.transaction_id))
    selected = allocate_daily(
        ({"TransactionID": item.payment.transaction_id, "TransactionDT": item.payment.transaction_dt,
          "score": float(item.score)} for item in scored),
        PRACTICE_BUDGET, closed_before=(DEMO_DAY + 1) * DAY_SECONDS)
    cases = ranked[:len(selected)]
    if [item.payment.transaction_id for item in cases] != [row.transaction_id for row in selected]:
        raise ValueError("the order shown is not the order of the review policy")
    return {
        "note": "Invented payments only. Made by scripts/entry_examples.py. No outcome is in this file.",
        "columns": ["arrival position", "second of the day", "amount in invented rupees", "product", "points"],
        "payments": [[arrived[item.payment.transaction_id], item.payment.transaction_dt % DAY_SECONDS,
                      item.payment.amount, item.payment.product, item.score] for item in ranked],
        "cases": [case_example(item) for item in cases],
    }


def case_example(item) -> dict:
    payment, explanation = item.payment, asdict(explain_payment(item))
    earlier = [other for other in demo_day()
               if other.card == payment.card and other.transaction_dt < payment.transaction_dt]
    return {
        "amount": payment.amount,
        "product": payment.product,
        "second": payment.transaction_dt % DAY_SECONDS,
        "score": item.score,
        "base": explanation["base_value"],
        "parts": [{name: part[name] for name in ("group", "display_name", "contribution", "actual_value", "missing")}
                  for part in explanation["groups"]],
        "earlier": [{"second": other.transaction_dt % DAY_SECONDS, "amount": other.amount} for other in earlier],
    }


def text(examples: dict) -> str:
    """One payment on a line, so a change is easy to read."""
    line = lambda value: json.dumps(value, ensure_ascii=False)  # noqa: E731
    rows = ",\n".join(f"    {line(row)}" for row in examples["payments"])
    cases = ",\n".join(f"    {line(case)}" for case in examples["cases"])
    return (f'{{\n  "note": {line(examples["note"])},\n  "columns": {line(examples["columns"])},\n'
            f'  "payments": [\n{rows}\n  ],\n  "cases": [\n{cases}\n  ]\n}}\n')


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help=f"write {OUTPUT.relative_to(ROOT)}")
    result = text(entry_examples())
    if parser.parse_args().write:
        OUTPUT.write_text(result, encoding="utf-8", newline="\n")
        print(f"wrote {OUTPUT.relative_to(ROOT)}")
    else:
        print(result)
