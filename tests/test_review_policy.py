from copy import deepcopy
from decimal import Decimal
from random import Random
from unittest import TestCase

from core.features import batch_features
from core.rules import rank_rule
from core.review_policy import POLICY_VERSION, allocate_daily


def scored(identifier, time, score, **extra):
    return dict(TransactionID=identifier, TransactionDT=time, score=score, **extra)


class ReviewPolicyTests(TestCase):
    def test_multiple_days_exact_slots_ties_and_provenance(self):
        rows = [scored("10", 2, 5), scored("2", 2, 5), scored(3, 1, 5),
                scored(4, 3, 9), scored(5, 86400, 99),
                scored(6, 172800, 2), scored(7, 259199, 3)]
        selected = allocate_daily(rows, 0.5, closed_before=259200)
        self.assertEqual([s.transaction_id for s in selected], [4, 3, 7])
        self.assertEqual([s.rank for s in selected], [1, 2, 1])
        self.assertEqual([s.day for s in selected], [0, 0, 2])
        for item in selected:
            self.assertEqual(item.policy_version, POLICY_VERSION)
            self.assertEqual(item.capacity, Decimal("0.5"))
            self.assertIn("rank", item.reason)
            self.assertIn("slots", item.reason)
        all_day_zero = allocate_daily(rows[:4], 1, closed_before=86400)
        self.assertEqual([s.transaction_id for s in all_day_zero], [4, 3, 2, 10])

    def test_fractional_capacity_cannot_lose_a_slot(self):
        rows = [scored(i, i, i) for i in range(100)]
        # Binary float multiplication gives 28.999999999999996.
        self.assertEqual(len(allocate_daily(rows, 0.29, closed_before=86400)), 29)
        self.assertEqual(len(allocate_daily(rows, Decimal("0.009"), closed_before=86400)), 0)
        self.assertEqual(len(allocate_daily(rows, "0.58", closed_before=86400)), 58)
        self.assertEqual(allocate_daily(rows, 0, closed_before=86400), [])
        self.assertEqual(allocate_daily([], 1, closed_before=0), [])

    def test_shuffle_labels_prefix_and_unchanged_scores(self):
        rows = [scored(i, i % 3, Decimal(i % 4), isFraud=i % 2) for i in range(20)]
        original = deepcopy(rows)
        baseline = allocate_daily(rows, 0.3, closed_before=86400)
        changed = [dict(row, isFraud=1-row["isFraud"]) for row in rows]
        Random(42).shuffle(changed)
        self.assertEqual(allocate_daily(changed, 0.3, closed_before=86400), baseline)
        larger = allocate_daily(rows, 0.6, closed_before=86400)
        self.assertEqual([s.score for s in larger[:len(baseline)]],
                         [s.score for s in baseline])
        self.assertEqual([s.transaction_id for s in larger[:len(baseline)]],
                         [s.transaction_id for s in baseline])
        self.assertEqual(rows, original)
        for selection in larger:
            self.assertIs(selection.score, rows[selection.transaction_id]["score"])

    def test_rules_and_alternative_scores_use_same_allocator(self):
        rows = [dict(TransactionID=i, TransactionDT=i, TransactionAmt=amount)
                for i, amount in enumerate([1, 8, 3, 6])]
        vectors = batch_features(rows)
        rules = [dict(row, score=rank_rule(vector).score)
                 for row, vector in zip(rows, vectors)]
        synthetic = [dict(row, score=-row["TransactionAmt"]) for row in rows]
        rule_queue = allocate_daily(rules, 0.5, closed_before=86400)
        other_queue = allocate_daily(synthetic, 0.5, closed_before=86400)
        self.assertEqual([s.transaction_id for s in rule_queue], [1, 3])
        self.assertEqual([s.transaction_id for s in other_queue], [0, 2])
        self.assertEqual([s.rank for s in rule_queue], [s.rank for s in other_queue])

    def test_rejects_invalid_capacity_even_without_rows(self):
        for capacity in [-0.1, 1.01, float("nan"), float("inf"), True, None, "bad"]:
            with self.subTest(capacity=capacity), self.assertRaises(ValueError):
                allocate_daily([], capacity, closed_before=0)

    def test_rejects_invalid_rows_even_when_no_slots(self):
        invalid = [{}, scored(1, 0, float("nan")), scored(1, 0, float("inf")),
                   scored(1, 0, None), scored(1, 0, True), scored(1, 0, "2"),
                   scored(1, -1, 0), scored(1, 1.5, 0), scored(1, True, 0),
                   scored(True, 1, 0), scored(1.5, 1, 0), scored("x", 1, 0)]
        for row in invalid:
            with self.subTest(row=row), self.assertRaises(ValueError):
                allocate_daily([scored(9, 0, 1), row], 0, closed_before=86400)
        with self.assertRaises(ValueError):
            allocate_daily([scored(1, 0, 1), scored("1", 86400, 2)], 0, closed_before=172800)

    def test_day_close_required_including_day_end_and_partial_last_day(self):
        for rows, watermark in [([scored(1, 86399, 1)], 86399),
                                ([scored(1, 0, 1), scored(2, 86400, 2)], 86400)]:
            with self.subTest(watermark=watermark), self.assertRaises(ValueError):
                allocate_daily(rows, 1, closed_before=watermark)
        for watermark in [-1, True, 86400.5, None]:
            with self.subTest(watermark=watermark), self.assertRaises(ValueError):
                allocate_daily([], 0, closed_before=watermark)
        self.assertEqual(len(allocate_daily([scored(1, 86399, 1)], 1,
                                           closed_before=86400)), 1)
