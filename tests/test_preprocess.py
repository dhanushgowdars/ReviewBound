from unittest import TestCase

from scipy.sparse import issparse

from core.features import batch_features
from pipeline.preprocess import fit_preprocessor


def transaction(identifier, time, amount, card1=None, **extra):
    return {
        "TransactionID": identifier, "TransactionDT": time,
        "TransactionAmt": amount, "card1": card1, **extra,
    }


class PreprocessTests(TestCase):
    def test_validation_values_cannot_refit_training_statistics_or_vocabulary(self):
        train = batch_features([
            transaction(1, 1, "10", "1001", ProductCD="W"),
            transaction(2, 2, "30", "1002", ProductCD="H"),
        ])
        fitted = fit_preprocessor(train)
        before = fitted.transform(train).copy()
        names = fitted.feature_names
        numeric = fitted.transformer.named_transformers_["numeric"].named_steps["imputer"]
        categories = fitted.transformer.named_transformers_["categorical"].named_steps["onehot"]
        statistics = numeric.statistics_.copy()
        vocabulary = [group.copy() for group in categories.categories_]

        validation = batch_features([transaction(3, 3, "1000000000", "9999", ProductCD="unseen")])
        transformed = fitted.transform(validation)

        self.assertTrue(issparse(transformed))
        self.assertEqual(transformed.shape[1], len(names))
        self.assertEqual(fitted.feature_names, names)
        self.assertEqual((fitted.transform(train) != before).nnz, 0)
        self.assertEqual(numeric.statistics_.tolist(), statistics.tolist())
        for actual, expected in zip(categories.categories_, vocabulary):
            self.assertEqual(actual.tolist(), expected.tolist())
        self.assertIn("categorical__card1_1001", names)
        self.assertIn("categorical__card1_1002", names)
        self.assertNotIn("categorical__card1_9999", names)
        self.assertEqual(transformed[0, names.index("categorical__card1_1001")], 0)
        self.assertEqual(transformed[0, names.index("categorical__card1_1002")], 0)

    def test_missing_and_real_zero_amounts_remain_distinct(self):
        train = batch_features([
            transaction(1, 1, None, "1001"),
            transaction(2, 2, "0", "1001"),
        ])
        fitted = fit_preprocessor(train)
        matrix = fitted.transform(train)
        missing_column = fitted.feature_names.index("missing__missingindicator_TransactionAmt")

        self.assertEqual(matrix[0, missing_column], 1)
        self.assertEqual(matrix[1, missing_column], 0)
        self.assertEqual(matrix.shape[0], 2)

    def test_all_missing_numeric_training_column_has_stable_schema(self):
        train = batch_features([transaction(1, 1, None), transaction(2, 2, None)])
        fitted = fit_preprocessor(train)
        names = fitted.feature_names
        validation = batch_features([transaction(3, 3, "7", "new")])

        self.assertIn("numeric__TransactionAmt", names)
        self.assertIn("missing__missingindicator_TransactionAmt", names)
        self.assertEqual(fitted.transform(train).shape[1], fitted.transform(validation).shape[1])
        self.assertTrue(issparse(fitted.transform(validation)))
        self.assertEqual(fitted.transform(train)[0, names.index("numeric__TransactionAmt")], 0)
        self.assertEqual(fitted.transform(validation)[0, names.index("numeric__TransactionAmt")], 7)
        self.assertEqual(fitted.transform(train)[0, names.index("missing__missingindicator_TransactionAmt")], 1)
        self.assertEqual(fitted.transform(validation)[0, names.index("missing__missingindicator_TransactionAmt")], 0)

    def test_excluded_fields_never_enter_predictors_and_missing_identity_is_usable(self):
        train = batch_features([
            transaction(1, 1, "5", "1001", isFraud=1, DeviceType="mobile", id_01="hidden"),
            transaction(2, 2, "8", "1002"),
        ])
        fitted = fit_preprocessor(train)
        extras = {"isFraud": 0, "TransactionID": 999, "TransactionDT": 999,
                  "DeviceInfo": "sensitive", "identity_present": True, "V1": "opaque"}
        baseline = fitted.transform(train)
        with_extras = fitted.transform([dict(vector, **extras) for vector in train])

        self.assertEqual((baseline != with_extras).nnz, 0)
        self.assertEqual(with_extras.shape[0], 2)
        self.assertFalse(any(any(term in name for term in extras) for name in fitted.feature_names))
