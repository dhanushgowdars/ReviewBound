import copy
import csv
import hashlib
import shutil
from contextlib import contextmanager
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

import numpy as np

from pipeline.preprocess import (
    CARD_FIELDS,
    FEATURE_VARIANTS,
    HISTORY_NUMERIC_FIELDS,
    INPUT_FIELDS,
    fit_preprocessor,
)
from pipeline.cohort import CohortRule
from pipeline.split import SplitContract
from pipeline.evaluate_stability import (
    ROLLING_FOLDS,
    evaluate_identity_slices,
    fit_frozen_suite,
    fold_indices,
    freeze_scores_and_queues,
    run_once,
    stream_stability_data,
)


@contextmanager
def fixture_directory():
    parent = Path(__file__).resolve().parents[1] / "data" / "processed"
    parent.mkdir(parents=True, exist_ok=True)
    directory = parent / f"stability-test-{uuid4().hex}"
    directory.mkdir()
    try:
        yield directory
    finally:
        shutil.rmtree(directory)


def feature(marker="train"):
    return {
        "TransactionAmt": 10.0,
        "ProductCD": marker,
        "card1": "1",
        "card2": "2",
        "card3": "3",
        "card4": "visa",
        "card5": "5",
        "card6": "credit",
        "addr1": "10",
        "addr2": "20",
        "P_emaildomain": "mail.test",
        "R_emaildomain": None,
        "card1_prior_count": 1,
        "card1_prior_mean_amount": 8.0,
        "proxy_prior_count": 1,
        "proxy_prior_mean_amount": 8.0,
    }


class StabilityAblationTests(TestCase):
    def test_feature_variants_remove_exact_predictors(self):
        expected = {
            "full_permitted": set(INPUT_FIELDS),
            "no_history": set(INPUT_FIELDS) - set(HISTORY_NUMERIC_FIELDS),
            "no_masked_card_fields": set(INPUT_FIELDS) - set(CARD_FIELDS),
            "no_masked_card_fields_or_history": (
                set(INPUT_FIELDS) - set(CARD_FIELDS) - set(HISTORY_NUMERIC_FIELDS)
            ),
        }
        self.assertEqual(set(FEATURE_VARIANTS), set(expected))
        for name, fields in expected.items():
            self.assertEqual(set(FEATURE_VARIANTS[name]), fields)
            self.assertEqual(
                FEATURE_VARIANTS[name],
                tuple(field for field in INPUT_FIELDS if field in fields),
            )

    def test_preprocessor_reads_only_selected_predictors_and_fits_train_only(self):
        class Guarded(dict):
            def get(self, key, default=None):
                if key in CARD_FIELDS or key in HISTORY_NUMERIC_FIELDS:
                    raise AssertionError(f"excluded predictor read: {key}")
                return super().get(key, default)

        allowed = FEATURE_VARIANTS["no_masked_card_fields_or_history"]
        train = Guarded(feature("train"))
        fitted = fit_preprocessor([train], input_fields=allowed)
        self.assertEqual(fitted.input_fields, allowed)
        self.assertGreater(fitted.transform([Guarded(feature("later"))]).shape[1], 0)

    def test_model_suite_fits_preprocessing_only_on_supplied_training_rows(self):
        training = [feature("train-a"), feature("train-b"),
                    feature("train-c"), feature("train-d")]
        labels = [0, 1, 0, 1]
        later = feature("evaluation-only")
        from pipeline import evaluate_stability as module
        real_fit = module.fit_preprocessor
        seen = []

        def spy(rows, *, input_fields):
            seen.extend(rows)
            return real_fit(rows, input_fields=input_fields)

        with patch("pipeline.evaluate_stability.fit_preprocessor", side_effect=spy):
            suite = fit_frozen_suite(training, labels, FEATURE_VARIANTS["no_history"])
        self.assertEqual(seen, training)
        self.assertNotIn(later, seen)
        self.assertEqual(len(suite.models), 8)

    def test_rolling_folds_are_complete_day_chronological_boundaries(self):
        self.assertEqual(
            ROLLING_FOLDS,
            ((1, 40, 41, 60), (1, 60, 61, 80), (1, 80, 81, 100)),
        )
        days = [1, 40, 41, 60, 61, 80, 81, 100, 101]
        train, evaluation = fold_indices(days, ROLLING_FOLDS[0])
        self.assertEqual(train, (0, 1))
        self.assertEqual(evaluation, (2, 3))
        self.assertLess(max(days[index] for index in train),
                        min(days[index] for index in evaluation))

    def test_identity_mutations_cannot_change_parent_scores_or_queues(self):
        ids = [1, 2, 3, 4]
        times = [41 * 86400 + offset for offset in range(4)]
        labels = [1, 0, 1, 0]
        scores = np.asarray([0.9, 0.8, 0.2, 0.1])
        parent = freeze_scores_and_queues(ids, times, labels, scores, capacities=(0.5,))
        frozen_parent = copy.deepcopy(parent)
        first = evaluate_identity_slices(parent, ids, times, labels, scores, {1, 3})
        second = evaluate_identity_slices(parent, ids, times, labels, scores, {2, 4})
        self.assertEqual(parent, frozen_parent)
        self.assertNotEqual(first["identity_present"]["rows"], 0)
        self.assertNotEqual(second["identity_present"]["rows"], 0)

    def test_identity_slices_reconcile_parent_counts(self):
        ids = [1, 2, 3, 4, 5, 6]
        times = [41 * 86400 + offset for offset in range(6)]
        labels = [1, 0, 1, 0, 1, 0]
        scores = np.asarray([0.9, 0.8, 0.7, 0.6, 0.5, 0.4])
        parent = freeze_scores_and_queues(ids, times, labels, scores, capacities=(0.5,))
        slices = evaluate_identity_slices(parent, ids, times, labels, scores, {1, 2, 5})
        present = slices["identity_present"]
        missing = slices["identity_missing"]
        self.assertEqual(present["rows"] + missing["rows"], parent["cohort"]["rows"])
        for key in ("reviewed", "tp", "fp", "fn", "tn"):
            self.assertEqual(
                present["capacities"]["0.5"][key]
                + missing["capacities"]["0.5"][key],
                parent["capacities"]["0.5"][key],
            )

    def test_missing_or_wrong_hash_stops_before_training(self):
        with fixture_directory() as root:
            (root / "data/raw").mkdir(parents=True)
            (root / "data/raw/train_transaction.csv").write_text("wrong", encoding="utf-8")
            (root / "data/raw/train_identity.csv").write_text("wrong", encoding="utf-8")
            with patch("pipeline.evaluate_stability.execute_experiment") as execute:
                with self.assertRaises((FileNotFoundError, ValueError)):
                    run_once(root, "smoke")
                execute.assert_not_called()

    def test_real_stream_stops_before_final_test_label_access(self):
        from pipeline import evaluate_stability as module
        from pipeline.train_baseline import read_permitted_label as real_label_access

        with fixture_directory() as directory:
            source = directory / "transactions.csv"
            fields = (
                "TransactionID", "TransactionDT", "isFraud",
                *module.ALLOWED_CURRENT_FIELDS,
            )
            rows = [
                (1, 10, "0"), (2, 10, "1"),
                (3, 20, "0"), (4, 20, "1"),
                (5, 30, "FINAL_TEST_LABEL_MUST_STAY_CLOSED"),
            ]
            with source.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                for identifier, relative_time, label in rows:
                    vector = feature()
                    writer.writerow({
                        "TransactionID": identifier,
                        "TransactionDT": relative_time,
                        "isFraud": label,
                        **{name: vector.get(name) for name in module.ALLOWED_CURRENT_FIELDS},
                    })
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            contract = SplitContract(digest, 10, 20, (2, 2, 1))
            rule = CohortRule("validation", 0, 0, 2, 2, ())
            accesses = []

            def spy(period, eligible, loader):
                accesses.append(period)
                return real_label_access(period, eligible, loader)

            with (
                patch.object(module, "FROZEN_CONTRACT", contract),
                patch.object(module, "VALIDATION_RULE", rule),
                patch.object(module, "read_permitted_label", side_effect=spy),
            ):
                data = stream_stability_data(source)

            self.assertEqual(accesses, ["train", "train", "validation", "validation"])
            self.assertEqual(data.labels, [0, 1, 0, 1])
            self.assertNotIn("final_test", accesses)
