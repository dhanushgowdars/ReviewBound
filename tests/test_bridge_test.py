"""Stage 4 bridge test, on invented payments only. The real run is on the owner's computer."""

from __future__ import annotations

from pathlib import Path
import random
from statistics import median
import tempfile
from unittest import TestCase

import numpy as np

from core.behaviour_rules import RulesRefused
from experiments import bridge_test as bt

DAY = 86_400


def pay(when, card="A", amount="10.00", addr="1", email="a.test"):
    return {"TransactionID": str(when), "TransactionDT": str(when), "card1": card, "TransactionAmt": amount,
            "addr1": addr, "P_emaildomain": email}


class RulePoints(TestCase):
    def test_br2_counts_the_group_s_payments_within_24_hours(self):
        start = 102 * DAY
        rows = [pay(start), pay(start + 100), pay(start + 200), pay(start + 300, card="B"), pay(start + 200 + DAY)]
        self.assertEqual([0, 0, 20, 0, 0], bt.rule_points(rows).tolist())

    def test_br3_uses_only_earlier_payments_and_needs_three(self):
        rows = [pay(d * DAY, amount=a) for d, a in ((1, "10"), (3, "10"), (5, "10"), (7, "40"), (9, "10"))]
        self.assertEqual([0, 0, 0, 20, 0], bt.rule_points(rows).tolist())
        two = [pay(d * DAY, amount=a) for d, a in ((1, "10"), (3, "10"), (5, "90"))]
        self.assertEqual([0, 0, 0], bt.rule_points(two).tolist())

    def test_br5_stand_in_a_new_region_or_email_for_the_group(self):
        rows = [pay(1 * DAY), pay(3 * DAY, addr="2"), pay(5 * DAY, email="b.test"), pay(7 * DAY, addr="")]
        self.assertEqual([0, 10, 10, 0], bt.rule_points(rows).tolist())

    def test_points_never_depend_on_labels(self):
        rows = [pay(d * 3_600, card=str(d % 7), amount=f"{d % 11 + 1}.00", addr=str(d % 3)) for d in range(1, 500)]
        labelled = [dict(row, isFraud=str(i % 2)) for i, row in enumerate(rows)]
        flipped = [dict(row, isFraud=str(1 - i % 2)) for i, row in enumerate(rows)]
        self.assertEqual(bt.rule_points(labelled).tolist(), bt.rule_points(flipped).tolist())
        self.assertEqual(bt.rule_points(rows).tolist(), bt.rule_points(labelled).tolist())

    def test_no_payment_after_day_140_and_time_order(self):
        with self.assertRaisesRegex(RulesRefused, "after day 140"):
            bt.rule_points([pay(141 * DAY)])
        with self.assertRaisesRegex(RulesRefused, "time order"):
            bt.rule_points([pay(5 * DAY), pay(4 * DAY)])

    def test_payments_without_a_group_score_nothing(self):
        self.assertEqual([0, 0, 0], bt.rule_points([pay(i * 60, card="") for i in range(1, 4)]).tolist())

    def test_running_median_is_exact(self):
        rng, tracker, values = random.Random(4), bt._RunningMedian(), []
        for _ in range(301):
            value = rng.randrange(1, 10_000)
            tracker.add(value)
            values.append(value)
            self.assertEqual(median(values), tracker.median())


class Evaluate(TestCase):
    def setUp(self):
        rng = np.random.default_rng(7)
        self.times = np.sort(rng.integers(102 * DAY, 141 * DAY, 8_000))
        self.ids = np.arange(1, 8_001)
        self.fraud = rng.random(8_000) < 0.04
        self.points = rng.choice([0, 10, 20, 30, 45], 8_000)
        self.comparisons = {name: rng.random(8_000) for name in bt.COMPARISONS}

    def test_every_budget_compares_the_same_reviews(self):
        result = bt.evaluate(self.ids, self.times, self.fraud, self.points, self.comparisons)
        self.assertEqual(set(bt.CAPACITIES), set(result["budgets"]))
        for capacity, budget in result["budgets"].items():
            self.assertEqual({"rules", *bt.COMPARISONS}, set(budget["found"]))
            self.assertAlmostEqual(budget["reviews"] * result["fraud_rate"], budget["chance_found"], places=1)
        self.assertIn(result["shows_signal"], (True, False))
        self.assertEqual(bt.SENTENCE, result["sentence"])
        self.assertEqual(set(bt.UNTESTABLE), {"BR-1", "BR-4", "BR-6"})
        self.assertEqual("behaviour-rules-v1", result["definitions"])

    def test_signal_wording_follows_the_fixed_rule(self):
        strong = np.where(self.fraud, 45, 0)
        self.assertTrue(bt.evaluate(self.ids, self.times, self.fraud, strong, self.comparisons)["shows_signal"])
        flat = np.zeros(8_000, np.int64)
        self.assertFalse(bt.evaluate(self.ids, self.times, self.fraud, flat, self.comparisons)["shows_signal"])

    def test_only_days_102_to_140_and_the_frozen_comparisons(self):
        with self.assertRaisesRegex(RulesRefused, "102 to 140"):
            bt.evaluate(self.ids, self.times + 2 * DAY, self.fraud, self.points, self.comparisons)
        with self.assertRaisesRegex(RulesRefused, "frozen ones"):
            bt.evaluate(self.ids, self.times, self.fraud, self.points, {"a0": self.comparisons["a0"]})

    def test_the_result_is_written_once(self):
        result = bt.evaluate(self.ids, self.times, self.fraud, self.points, self.comparisons)
        with tempfile.TemporaryDirectory() as folder:
            bt.publish(result, Path(folder))
            with self.assertRaises(FileExistsError):
                bt.publish(result, Path(folder))
