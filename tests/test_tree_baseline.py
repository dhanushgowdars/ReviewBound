from unittest import TestCase

import numpy as np
from scipy.sparse import issparse

from pipeline.evaluate_tree import (
    TREE_CONFIGURATIONS,
    TREE_SEED,
    evaluate_tree_candidates,
    train_tree_candidates,
)
from pipeline.train_baseline import RunData


def feature(amount, product, card="card"):
    return {
        "TransactionAmt": amount,
        "ProductCD": product,
        "card1": card,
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
    }


def training_fixture():
    features = [
        feature(index, "A" if index % 2 else "B", f"card-{index % 5}")
        for index in range(1, 81)
    ]
    labels = [int(index % 7 == 0 or index > 72) for index in range(1, 81)]
    return features, labels


class TreeBaselineTests(TestCase):
    def test_exact_grid_sparse_training_and_train_only_preprocessing(self):
        features, labels = training_fixture()
        result = train_tree_candidates(features, labels)

        self.assertEqual(TREE_CONFIGURATIONS, (
            (3, 100), (3, 500), (4, 100), (4, 500),
        ))
        self.assertEqual(
            [(item.max_depth, item.min_samples_leaf) for item in result.candidates],
            list(TREE_CONFIGURATIONS),
        )
        transformed = result.preprocessor.transform([feature(999, "VALIDATION_ONLY")])
        self.assertTrue(issparse(transformed))
        self.assertFalse(any("VALIDATION_ONLY" in name
                             for name in result.preprocessor.feature_names))
        for candidate in result.candidates:
            self.assertEqual(candidate.model.random_state, TREE_SEED)
            self.assertIsNone(candidate.model.class_weight)

    def test_repeated_tree_scores_are_deterministic(self):
        features, labels = training_fixture()
        first = train_tree_candidates(features, labels)
        second = train_tree_candidates(features, labels)
        validation = [feature(index + 0.5, "A", f"card-{index % 5}")
                      for index in range(30)]

        first_matrix = first.preprocessor.transform(validation)
        second_matrix = second.preprocessor.transform(validation)
        for left, right in zip(first.candidates, second.candidates):
            self.assertTrue(np.array_equal(
                left.model.predict_proba(first_matrix)[:, 1],
                right.model.predict_proba(second_matrix)[:, 1],
            ))

    def test_existing_capacity_grid_has_identical_review_counts_for_every_tree(self):
        features, labels = training_fixture()
        result = train_tree_candidates(features, labels)
        validation = [feature(index, "A", f"validation-{index % 9}")
                      for index in range(1, 201)]
        data = RunData(
            mode="smoke",
            source_sha256="fixture",
            train_features=features,
            train_labels=labels,
            validation_features=validation,
            validation_ids=list(range(1_001, 1_201)),
            validation_times=[86_400 + index for index in range(200)],
            validation_labels=[int(index % 11 == 0) for index in range(200)],
            validation_first_day=1,
            validation_last_day=1,
            validation_closed_before=172_800,
            rows_read=280,
            stream_seconds=0.0,
            memory={},
        )

        report = evaluate_tree_candidates(data, result)

        expected = {"0.005": 1, "0.01": 2, "0.02": 4, "0.05": 10}
        self.assertEqual(len(report["rankers"]), 4)
        for ranker in report["rankers"]:
            self.assertEqual(
                {capacity: metrics["reviewed"]
                 for capacity, metrics in ranker["capacities"].items()},
                expected,
            )
