"""What a native-category LightGBM needs from explanations. Invented payments only (M4A).

These tests describe the gap B1 must close. The released explanation code is not changed.
"""

from unittest import TestCase

import lightgbm
import numpy as np

from core.explanations import RECONCILIATION_TOLERANCE, explain_native_contributions

NAMES = ("TransactionAmt", "k_count_1h", "ProductCD", "card1")
CATEGORICAL = [2, 3]


def invented(rows=4_000, seed=1):
    rng = np.random.default_rng(seed)
    values = np.column_stack([rng.lognormal(3, 1, rows), rng.integers(0, 6, rows),
                              rng.integers(0, 5, rows), rng.integers(0, 300, rows)]).astype(np.float32)
    values[rng.random(rows) < .1, 0] = np.nan
    risk = rng.normal(size=301)[values[:, 3].astype(int)] + (values[:, 2] == 2) + .2 * values[:, 1]
    return values, (risk + rng.normal(size=rows) > 2).astype(int)


class NativeExplanationTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.values, labels = invented()
        cls.model = lightgbm.LGBMClassifier(
            n_estimators=60, num_leaves=31, max_depth=8, min_child_samples=50, random_state=1,
            n_jobs=2, verbosity=-1, deterministic=True, force_row_wise=True).fit(
                cls.values, labels, feature_name=list(NAMES), categorical_feature=CATEGORICAL).booster_
        extra = cls.values[:3].copy()
        extra[0, 3], extra[1, 3], extra[2, 0] = 9_999, 0, np.nan  # Unseen, missing code, missing number.
        cls.rows = np.concatenate([cls.values[:500], extra])
        cls.parts = cls.model.predict(cls.rows, pred_contrib=True)
        cls.raw = cls.model.predict(cls.rows, raw_score=True)

    def test_one_contribution_per_input_adds_up_to_the_raw_score(self):
        self.assertEqual((503, len(NAMES) + 1), self.parts.shape)
        self.assertLess(np.abs(self.parts.sum(axis=1) - self.raw).max(), RECONCILIATION_TOLERANCE)

    def test_contributions_are_log_odds_not_probability(self):
        probability = self.model.predict(self.rows)
        self.assertTrue(np.allclose(probability, 1 / (1 + np.exp(-self.parts.sum(axis=1)))))
        self.assertGreater(np.abs(self.parts.sum(axis=1) - probability).max(), .5)

    def test_todays_code_refuses_native_columns_instead_of_guessing(self):
        vector = dict(zip(NAMES, (10.0, 1, "W", "1234")))
        with self.assertRaisesRegex(ValueError, "unmapped transformed column"):
            explain_native_contributions(NAMES, self.parts[0], vector, raw_margin=self.raw[0])

    def test_the_existing_arithmetic_works_once_columns_are_mapped(self):
        """The interface B1 needs: a column-to-input map from the encoder. Shown with today's prefix."""
        vector = dict(zip(NAMES, (10.0, 1, "W", "1234")))
        result = explain_native_contributions(
            [f"numeric__{name}" for name in NAMES], self.parts[0], vector, raw_margin=self.raw[0])
        self.assertLess(result.reconciliation_error, RECONCILIATION_TOLERANCE)
        self.assertEqual({"W", "1234"}, {g.actual_value for g in result.groups if g.group in ("ProductCD", "card1")})

    def test_a_changed_contribution_is_caught(self):
        vector = dict(zip(NAMES, (10.0, 1, "W", "1234")))
        broken = self.parts[0].copy()
        broken[1] += 1e-6
        with self.assertRaisesRegex(ValueError, "do not reconcile"):
            explain_native_contributions(
                [f"numeric__{name}" for name in NAMES], broken, vector, raw_margin=self.raw[0])

    def test_scores_survive_saving_as_text(self):
        again = lightgbm.Booster(model_str=self.model.model_to_string())
        self.assertEqual(self.raw.tobytes(), again.predict(self.rows, raw_score=True).tobytes())
