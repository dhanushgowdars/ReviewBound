from inspect import signature
from unittest import TestCase
from unittest.mock import patch

import numpy as np

import pipeline.train_lightgbm as lightgbm_training
from pipeline.train_baseline import read_permitted_label
from pipeline.train_lightgbm import (
    LIGHTGBM_CONFIGURATIONS,
    LightGBMConfiguration,
    SearchTrial,
    choose_search_trial,
    chronological_tail_boundary,
    refit_full_training,
    run_lightgbm_search,
    train_lightgbm,
)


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


class LightGBMContractTests(TestCase):
    def test_tail_boundary_keeps_timestamp_groups_whole(self):
        times = [1, 1, 1, 2, 2, 2, 3, 3, 3, 4]

        boundary = chronological_tail_boundary(times)

        self.assertEqual(boundary, 6)  # target is 8; the time=3 group would cross it.
        self.assertLess(times[boundary - 1], times[boundary])
        self.assertEqual(times[:boundary], [1, 1, 1, 2, 2, 2])
        self.assertEqual(times[boundary:], [3, 3, 3, 4])

    def test_exact_sixteen_configuration_grid(self):
        self.assertEqual(len(LIGHTGBM_CONFIGURATIONS), 16)
        self.assertEqual(len(set(LIGHTGBM_CONFIGURATIONS)), 16)
        self.assertEqual(
            {
                (item.num_leaves, item.max_depth, item.learning_rate,
                 item.min_child_samples)
                for item in LIGHTGBM_CONFIGURATIONS
            },
            {
                (leaves, depth, rate, child)
                for leaves in (15, 31)
                for depth in (4, 8)
                for rate in (0.03, 0.07)
                for child in (100, 500)
            },
        )

    def test_search_fits_preprocessing_on_prefix_only_and_runs_every_config(self):
        features = [feature(index, "PREFIX") for index in range(8)]
        features.extend(feature(index, "TAIL_ONLY") for index in range(8, 10))
        labels = [0, 1] * 5
        times = [1, 1, 2, 2, 3, 3, 4, 4, 5, 5]

        def fake_fit(config, *_args, **_kwargs):
            return SearchTrial(config, "ok", 5, float(config.num_leaves), 0.01, None)

        with patch.object(
            lightgbm_training, "_fit_search_configuration", side_effect=fake_fit
        ) as fit_candidate:
            result = run_lightgbm_search(features, labels, times)

        self.assertEqual(result.prefix_rows, 8)
        self.assertEqual(result.tail_rows, 2)
        self.assertEqual(fit_candidate.call_count, 16)
        self.assertFalse(any("TAIL_ONLY" in name
                             for name in result.preprocessor.feature_names))
        self.assertEqual([call.args[0] for call in fit_candidate.call_args_list],
                         list(LIGHTGBM_CONFIGURATIONS))

    def test_selection_rule_and_tie_breakers_are_deterministic(self):
        configs = [
            LightGBMConfiguration(31, 8, 0.07, 100),
            LightGBMConfiguration(15, 8, 0.07, 100),
            LightGBMConfiguration(15, 4, 0.07, 100),
            LightGBMConfiguration(15, 4, 0.07, 500),
            LightGBMConfiguration(15, 4, 0.03, 500),
        ]
        trials = [SearchTrial(config, "ok", 20, 0.8, 0.1, None)
                  for config in configs]
        trials.append(SearchTrial(configs[0], "failed", None, None, 0.1, "failure"))

        chosen = choose_search_trial(trials)
        fewer_iterations = choose_search_trial([
            SearchTrial(configs[-1], "ok", 20, 0.8, 0.1, None),
            SearchTrial(configs[0], "ok", 19, 0.8, 0.1, None),
        ])

        self.assertEqual(chosen.configuration, configs[-1])
        self.assertEqual(fewer_iterations.best_iteration, 19)
        self.assertEqual(choose_search_trial(list(reversed(trials))), chosen)

    def test_full_refit_uses_all_rows_and_selected_iteration(self):
        features = [feature(index, "PREFIX") for index in range(8)]
        features.extend(feature(index, "TAIL_ONLY") for index in range(8, 10))
        labels = [0, 1] * 5
        selected = SearchTrial(
            LightGBMConfiguration(15, 4, 0.03, 100), "ok", 3, 0.8, 0.1, None
        )

        result = refit_full_training(features, labels, selected)

        self.assertEqual(result.training_rows, 10)
        self.assertEqual(result.model.n_estimators, 3)
        self.assertTrue(any("TAIL_ONLY" in name
                            for name in result.preprocessor.feature_names))
        scores = result.model.booster_.predict(result.preprocessor.transform(features))
        self.assertEqual(scores.shape, (10,))
        self.assertTrue(np.isfinite(scores).all())

    def test_final_test_label_access_fails_before_loader(self):
        accessed = []

        def loader():
            accessed.append("final-label")
            return 1

        with self.assertRaisesRegex(RuntimeError, "final-test labels"):
            read_permitted_label("final_test", False, loader)
        self.assertEqual(accessed, [])

    def test_training_interface_cannot_receive_validation_labels(self):
        self.assertEqual(
            tuple(signature(train_lightgbm).parameters),
            ("train_features", "train_labels", "transaction_times"),
        )
