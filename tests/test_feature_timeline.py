from unittest import TestCase

from core.features import ALLOWED_CURRENT_FIELDS, FeatureReplay, batch_features


def row(transaction_id, time, amount, card1=None, addr1=None, email=None, **extra):
    return {
        "TransactionID": transaction_id,
        "TransactionDT": time,
        "TransactionAmt": amount,
        "card1": card1,
        "addr1": addr1,
        "P_emaildomain": email,
        **extra,
    }


class FeatureTimelineTests(TestCase):
    def test_future_rows_cannot_change_an_earlier_vector(self):
        first = row(1, 5, "10", "A", "X", "mail.test")
        current = row(2, 10, "20", "A", "X", "mail.test")
        baseline = batch_features([first, current])[1]

        with_future = batch_features([first, current, row(3, 20, "1000", "A", "X", "mail.test")])[1]

        self.assertEqual(with_future, baseline)
        self.assertEqual(baseline["card1_prior_count"], 1)
        self.assertEqual(baseline["card1_prior_mean_amount"], 10.0)

    def test_label_and_identity_mutations_do_not_change_features(self):
        first = row(1, 5, "10", "A", "X", "mail.test", isFraud="0", DeviceType="mobile", id_01="7")
        current = row(2, 10, "20", "A", "X", "mail.test", isFraud="1")
        baseline = batch_features([first, current])
        changed = [dict(first, isFraud="1", DeviceType="desktop", id_01="999"), dict(current, isFraud="0", DeviceInfo="new")]

        self.assertEqual(batch_features(changed), baseline)
        self.assertEqual(set(baseline[1]).intersection({"isFraud", "TransactionID", "TransactionDT", "DeviceType", "DeviceInfo", "id_01"}), set())
        self.assertEqual(set(ALLOWED_CURRENT_FIELDS).intersection({"isFraud", "TransactionID", "TransactionDT", "DeviceType"}), set())

    def test_tied_rows_share_one_unchanged_history_snapshot(self):
        previous = row(1, 5, "10", "A", "X", "mail.test")
        tied_a = row(2, 10, "20", "A", "X", "mail.test")
        tied_b = row(3, 10, "30", "A", "X", "mail.test")
        later = row(4, 11, "40", "A", "X", "mail.test")

        vectors = batch_features([previous, tied_b, tied_a, later])

        for vector in vectors[1:3]:
            self.assertEqual(vector["card1_prior_count"], 1)
            self.assertEqual(vector["card1_prior_mean_amount"], 10.0)
            self.assertEqual(vector["proxy_prior_count"], 1)
        self.assertEqual(vectors[3]["card1_prior_count"], 3)
        self.assertEqual(vectors[3]["card1_prior_mean_amount"], 20.0)

    def test_missing_keys_never_form_a_shared_unknown_group(self):
        missing_one = row(1, 5, "10", None, "X", "mail.test")
        missing_two = row(2, 6, "20", "", "X", "mail.test")
        partial = row(3, 7, "30", "A", None, "mail.test")
        complete = row(4, 8, "40", "A", "X", "mail.test")

        vectors = batch_features([missing_one, missing_two, partial, complete])

        for vector in vectors[:2]:
            self.assertIsNone(vector["card1_prior_count"])
            self.assertIsNone(vector["card1_prior_mean_amount"])
            self.assertIsNone(vector["proxy_prior_count"])
        self.assertEqual(vectors[3]["card1_prior_count"], 1)
        self.assertEqual(vectors[3]["card1_prior_mean_amount"], 30.0)
        self.assertEqual(vectors[3]["proxy_prior_count"], 0)
        self.assertIsNone(vectors[3]["proxy_prior_mean_amount"])

    def test_missing_identity_rows_remain_usable(self):
        without_identity = row(1, 5, "10", "A", "X", "mail.test")
        with_identity = row(2, 6, "20", "A", "X", "mail.test", DeviceType="mobile", id_01="3")

        vectors = batch_features([without_identity, with_identity])

        self.assertEqual(len(vectors), 2)
        self.assertEqual(vectors[1]["card1_prior_count"], 1)
        self.assertNotIn("DeviceType", vectors[1])
        self.assertNotIn("identity_present", vectors[0])

    def test_hand_worked_batch_equals_chronological_incremental_replay(self):
        events = [
            row(1, 5, "", "A", "X", "mail.test"),
            row(2, 10, "0", "A", "X", "mail.test"),
            row(3, 10, "6", "A", "X", "mail.test"),
            row(4, 11, "8", "A", "X", "mail.test"),
        ]
        replay = FeatureReplay()
        incremental = []
        incremental.extend(replay.process_timestamp(events[:1]))
        incremental.extend(replay.process_timestamp(events[1:3]))
        incremental.extend(replay.process_timestamp(events[3:]))

        self.assertEqual(batch_features(events), incremental)
        self.assertEqual([v["card1_prior_count"] for v in incremental], [0, 1, 1, 3])
        self.assertEqual([v["card1_prior_mean_amount"] for v in incremental], [None, None, None, 3.0])
        self.assertEqual(incremental[1]["TransactionAmt"], 0.0)
        self.assertIsNone(incremental[0]["TransactionAmt"])

        after_zero = batch_features(events[:2] + [row(5, 11, "9", "A", "X", "mail.test")])[-1]
        self.assertEqual(after_zero["card1_prior_mean_amount"], 0.0)

    def test_incremental_replay_rejects_a_late_or_repeated_timestamp_group(self):
        replay = FeatureReplay()
        replay.process_timestamp([row(1, 10, "1", "A")])

        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            replay.process_timestamp([row(2, 10, "2", "A")])
        with self.assertRaisesRegex(ValueError, "strictly increasing"):
            replay.process_timestamp([row(3, 9, "3", "A")])
