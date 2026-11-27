from unittest import TestCase

from pipeline.metrics import evaluate_capacity_ceiling


def cohort_row(identifier, day):
    return {"TransactionID": identifier, "TransactionDT": day * 86_400}


class CapacityCeilingTests(TestCase):
    def test_hand_calculated_multiday_oracle_and_actual_efficiency(self):
        rows = (
            [cohort_row(identifier, 0) for identifier in range(1, 6)]
            + [cohort_row(identifier, 1) for identifier in range(6, 10)]
            + [cohort_row(identifier, 2) for identifier in range(10, 13)]
        )
        positives = {1, 2, 3, 10}
        labels = [
            {"TransactionID": row["TransactionID"],
             "isFraud": int(row["TransactionID"] in positives)}
            for row in rows
        ]

        result = evaluate_capacity_ceiling(
            [1, 4, 6, 10], rows, labels, "0.4"
        )

        self.assertEqual(result.total_positive_labels, 4)
        self.assertEqual(result.maximum_found, 3)  # min(3,2) + min(0,1) + min(1,1)
        self.assertEqual(result.actual_found, 2)
        self.assertEqual(result.ceiling_recall, 0.75)
        self.assertAlmostEqual(result.actual_to_maximum, 2 / 3)
        self.assertEqual(
            [(day.day, day.volume, day.positive_labels, day.slots, day.maximum_found)
             for day in result.days],
            [(0, 5, 3, 2, 2), (1, 4, 0, 1, 0), (2, 3, 1, 1, 1)],
        )

    def test_undefined_denominators_are_explicit(self):
        no_positive = evaluate_capacity_ceiling(
            [], [cohort_row(1, 0)], [{"TransactionID": 1, "isFraud": 0}], 0
        )
        self.assertIsNone(no_positive.ceiling_recall)
        self.assertIsNone(no_positive.actual_to_maximum)

        zero_slots = evaluate_capacity_ceiling(
            [], [cohort_row(1, 0)], [{"TransactionID": 1, "isFraud": 1}], 0
        )
        self.assertEqual(zero_slots.ceiling_recall, 0.0)
        self.assertIsNone(zero_slots.actual_to_maximum)

    def test_actual_selection_must_match_daily_slot_counts(self):
        rows = [cohort_row(identifier, 0) for identifier in range(1, 6)]
        labels = [
            {"TransactionID": identifier, "isFraud": int(identifier == 1)}
            for identifier in range(1, 6)
        ]
        with self.assertRaisesRegex(ValueError, "daily capacity slots"):
            evaluate_capacity_ceiling([1], rows, labels, "0.4")
