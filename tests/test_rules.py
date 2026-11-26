from unittest import TestCase

from core.features import batch_features
from core.rules import rank_rule


def transaction(identifier, time, amount, card1="A", addr1="X", email="mail.test", **extra):
    return {
        "TransactionID": identifier, "TransactionDT": time,
        "TransactionAmt": amount, "card1": card1, "addr1": addr1,
        "P_emaildomain": email, **extra,
    }


class RuleTests(TestCase):
    def test_proxy_history_score_is_hand_checkable_and_reasons_show_values(self):
        vectors = batch_features([
            transaction(1, 1, "9"),
            transaction(2, 2, "20"),
        ])
        result = rank_rule(vectors[1])

        self.assertAlmostEqual(result.score, 2.0)  # 20 / (1 + 9)
        self.assertIn("20", " ".join(result.reasons))
        self.assertIn("9", " ".join(result.reasons))
        self.assertIn("proxy", " ".join(result.reasons))
        self.assertEqual(result, rank_rule(vectors[1]))

    def test_missing_proxy_falls_back_to_card_then_no_history(self):
        vectors = batch_features([
            transaction(1, 1, "4", addr1=None),
            transaction(2, 2, "10", addr1="X"),
            transaction(3, 3, "10", card1=None),
        ])
        card_result = rank_rule(vectors[1])
        no_history_result = rank_rule(vectors[2])

        self.assertAlmostEqual(card_result.score, 2.0)  # 10 / (1 + 4)
        self.assertIn("card1", " ".join(card_result.reasons))
        self.assertEqual(no_history_result.score, 10.0)
        self.assertIn("no observed history", " ".join(no_history_result.reasons))

    def test_missing_amount_and_zero_history_are_distinct(self):
        vectors = batch_features([
            transaction(1, 1, "0"),
            transaction(2, 2, "5"),
            transaction(3, 3, None),
        ])
        zero_history = rank_rule(vectors[1])
        missing_amount = rank_rule(vectors[2])

        self.assertEqual(zero_history.score, 5.0)
        self.assertIn("0", " ".join(zero_history.reasons))
        self.assertEqual(missing_amount.score, 0.0)
        self.assertIn("missing", " ".join(missing_amount.reasons))

    def test_labels_and_excluded_fields_cannot_change_rule_score(self):
        vector = batch_features([transaction(1, 1, "12")])[0]
        baseline = rank_rule(vector)
        changed = dict(vector, isFraud=1, DeviceType="mobile", TransactionID=999)

        self.assertEqual(rank_rule(changed), baseline)
