"""The start page's labelled examples are the demo day's own payments, and hold no outcome."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]

import entry_examples  # noqa: E402
from pipeline.demo_fixture import DEMO_LABELLED_IDS, demo_day  # noqa: E402


class EntryExampleTests(unittest.TestCase):
    def setUp(self):
        self.saved = entry_examples.OUTPUT.read_text(encoding="utf-8")
        self.examples = json.loads(self.saved)

    def test_file_is_what_the_demo_code_makes(self):
        self.assertEqual(entry_examples.text(entry_examples.entry_examples()), self.saved,
                         "run: python scripts/entry_examples.py --write")

    def test_two_cases_are_the_first_two_of_200_and_their_parts_add_up(self):
        payments, cases = self.examples["payments"], self.examples["cases"]
        self.assertEqual(200, len(payments))
        self.assertEqual(sorted(range(200)), sorted(row[0] for row in payments))
        self.assertEqual([(row[2], row[3], row[4]) for row in payments[:2]],
                         [(case["amount"], case["product"], case["score"]) for case in cases])
        for case in cases:
            self.assertEqual(case["score"], case["base"] + sum(part["contribution"] for part in case["parts"]))
            self.assertTrue(all(row["second"] < case["second"] for row in case["earlier"]))

    def test_no_outcome_label_or_identifier_is_in_the_file(self):
        self.assertEqual({"note", "columns", "payments", "cases"}, set(self.examples))
        for case in self.examples["cases"]:
            self.assertEqual({"amount", "product", "second", "score", "base", "parts", "earlier"}, set(case))
        for word in ("label", "outcome\"", "positive", "fraud", "DEMO-CARD", "transaction_id"):
            self.assertNotIn(word, self.saved)
        for payment in demo_day():
            self.assertNotIn(str(payment.transaction_id), self.saved)
        self.assertTrue(DEMO_LABELLED_IDS)


if __name__ == "__main__":
    unittest.main()
