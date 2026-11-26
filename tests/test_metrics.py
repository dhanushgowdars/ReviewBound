from unittest import TestCase

from core.review_policy import allocate_daily
from pipeline.metrics import evaluate_selection


class MetricsTests(TestCase):
    def test_hand_calculated_found_missed_and_confusion_matrix(self):
        # Selected 1,2,4: two positives and one negative; positive 3 is missed.
        labels = [dict(TransactionID=i, isFraud=label)
                  for i, label in enumerate([1, 0, 1, 1, 0, 0, 0, 0], start=1)]
        result = evaluate_selection([1, 2, 4], range(1, 9), labels)
        self.assertEqual((result.total, result.reviewed, result.tp, result.fp,
                          result.fn, result.tn), (8, 3, 2, 1, 1, 4))
        self.assertEqual(result.precision, 2 / 3)
        self.assertEqual(result.recall, 2 / 3)
        self.assertEqual(result.false_positives_per_1000, 125)
        self.assertEqual(result.found_labeled_ids, (1, 4))
        self.assertEqual(result.missed_labeled_ids, (3,))
        self.assertEqual(result, evaluate_selection([4, 2, 1], reversed(range(1, 9)),
                                                   list(reversed(labels))))
        queue = allocate_daily([
            dict(TransactionID=i, TransactionDT=i, score=10 if i in (1, 2, 4) else 0)
            for i in range(1, 9)
        ], "0.375", closed_before=86400)
        self.assertEqual(result, evaluate_selection(
            [item.transaction_id for item in queue], range(1, 9), labels))

    def test_zero_denominators_are_explicitly_undefined(self):
        empty = evaluate_selection([], [], [])
        self.assertIsNone(empty.precision)
        self.assertIsNone(empty.recall)
        self.assertIsNone(empty.false_positives_per_1000)
        no_reviews = evaluate_selection([], [1], [dict(TransactionID=1, isFraud=1)])
        self.assertIsNone(no_reviews.precision)
        self.assertEqual(no_reviews.recall, 0)
        self.assertEqual(no_reviews.false_positives_per_1000, 0)
        no_positives = evaluate_selection([1], [1], [dict(TransactionID=1, isFraud=0)])
        self.assertEqual(no_positives.precision, 0)
        self.assertIsNone(no_positives.recall)

    def test_rejects_invalid_labels_and_mismatched_cohorts(self):
        for labels in [[], [dict(TransactionID=2, isFraud=1)],
                       [dict(TransactionID=1, isFraud=1)] * 2,
                       [dict(TransactionID=1)], [dict(isFraud=1)]]:
            with self.subTest(labels=labels), self.assertRaises(ValueError):
                evaluate_selection([], [1], labels)
        for label in [-1, 2, None, "1", float("nan")]:
            with self.subTest(label=label), self.assertRaises(ValueError):
                evaluate_selection([], [1], [dict(TransactionID=1, isFraud=label)])

    def test_rejects_duplicate_unknown_and_invalid_ids(self):
        labels = [dict(TransactionID=1, isFraud=1)]
        for selected, cohort in [([1, "1"], [1]), ([2], [1]), ([], [1, "1"]),
                                 ([True], [1]), ([1.5], [1]), ([], ["bad"])]:
            with self.subTest(selected=selected, cohort=cohort), self.assertRaises(ValueError):
                evaluate_selection(selected, cohort, labels)
