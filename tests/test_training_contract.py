from unittest import TestCase

import numpy as np

from pipeline.train_baseline import (
    DEFAULT_SETTINGS,
    read_permitted_label,
    train_logistic_candidates,
)


def feature(amount, product, **extra):
    return {
        "TransactionAmt": amount,
        "ProductCD": product,
        "card1": "card",
        "card2": None,
        "card3": None,
        "card4": None,
        "card5": None,
        "card6": None,
        "addr1": "addr",
        "addr2": None,
        "P_emaildomain": "mail.test",
        "R_emaildomain": None,
        "card1_prior_count": 0,
        "card1_prior_mean_amount": None,
        "proxy_prior_count": 0,
        "proxy_prior_mean_amount": None,
        **extra,
    }


class TrainingContractTests(TestCase):
    def test_preprocessor_is_fitted_only_on_training_features(self):
        train = [feature(1, "A"), feature(2, "B"), feature(10, "A"), feature(12, "B")]
        labels = [0, 0, 1, 1]
        result = train_logistic_candidates(train, labels, settings=DEFAULT_SETTINGS)

        self.assertFalse(any("VALIDATION_ONLY" in name for name in result.preprocessor.feature_names))
        before = result.preprocessor.transform([feature(999_999, "VALIDATION_ONLY")])
        after = result.preprocessor.transform([feature(-999_999, "ANOTHER_UNKNOWN")])
        self.assertEqual(before.shape, after.shape)
        self.assertEqual(result.training_rows, 4)

    def test_ids_times_labels_and_other_extra_fields_never_enter_predictors(self):
        train = [feature(1, "A"), feature(2, "B"), feature(10, "A"), feature(12, "B")]
        labels = [0, 0, 1, 1]
        result = train_logistic_candidates(train, labels, settings=DEFAULT_SETTINGS)
        baseline = feature(5, "A", TransactionID=1, TransactionDT=10, isFraud=0,
                           DeviceType="desktop", V1=123)
        changed = dict(baseline, TransactionID=999, TransactionDT=999_999, isFraud=1,
                       DeviceType="mobile", V1=-999)

        first = result.preprocessor.transform([baseline])
        second = result.preprocessor.transform([changed])
        self.assertEqual((first != second).nnz, 0)
        for candidate in result.candidates:
            self.assertTrue(np.array_equal(
                candidate.model.decision_function(first),
                candidate.model.decision_function(second),
            ))
        forbidden = ("TransactionID", "TransactionDT", "isFraud", "DeviceType", "V1")
        self.assertFalse(any(token in name for name in result.preprocessor.feature_names
                             for token in forbidden))

    def test_validation_eligibility_is_checked_before_label_access(self):
        accessed = []

        def loader():
            accessed.append("label")
            return "1"

        self.assertIsNone(read_permitted_label("validation", False, loader))
        self.assertEqual(accessed, [])
        self.assertEqual(read_permitted_label("validation", True, loader), 1)
        self.assertEqual(accessed, ["label"])

    def test_final_test_label_access_fails_before_calling_loader(self):
        accessed = []

        def loader():
            accessed.append("final-label")
            return "0"

        with self.assertRaisesRegex(RuntimeError, "final-test labels"):
            read_permitted_label("final_test", False, loader)
        self.assertEqual(accessed, [])
