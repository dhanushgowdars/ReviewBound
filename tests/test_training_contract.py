import csv
import hashlib
import json
import shutil
from contextlib import contextmanager
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from uuid import uuid4

import numpy as np

import pipeline.train_baseline as training_module
from pipeline.cohort import CohortRule
from pipeline.split import SplitContract
from pipeline.train_baseline import (
    DEFAULT_SETTINGS,
    read_permitted_label,
    save_training_artifacts,
    stream_run_data,
    train_logistic_candidates,
    verify_saved_artifacts,
)


@contextmanager
def fixture_directory():
    parent = Path(__file__).resolve().parents[1] / "data" / "processed"
    parent.mkdir(parents=True, exist_ok=True)
    directory = parent / f"training-contract-{uuid4().hex}"
    directory.mkdir()
    try:
        yield directory
    finally:
        shutil.rmtree(directory)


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
    def test_real_stream_path_preserves_history_groups_and_label_boundaries(self):
        with fixture_directory() as directory:
            source = directory / "transactions.csv"
            fields = (
                "TransactionID", "TransactionDT", "isFraud",
                *training_module.ALLOWED_CURRENT_FIELDS,
            )
            rows = [
                (1, 10, "0", 1), (2, 10, "1", 3),
                (3, 100, "0", 5),
                (4, 101, "EXCLUDED", 7),
                (5, 86_400, "1", 9), (6, 86_400, "0", 11),
                (7, 172_799, "1", 13),
                (8, 172_800, "EXCLUDED", 15),
                (9, 180_001, "FINAL_UNOPENED", 17),
            ]
            with source.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=fields)
                writer.writeheader()
                for identifier, relative_time, label, amount in rows:
                    writer.writerow({
                        "TransactionID": identifier,
                        "TransactionDT": relative_time,
                        "isFraud": label,
                        "TransactionAmt": amount,
                        "ProductCD": "W",
                        "card1": "shared-card",
                        "addr1": "shared-address",
                        "P_emaildomain": "shared.test",
                    })
            digest = hashlib.sha256(source.read_bytes()).hexdigest()
            contract = SplitContract(digest, 100, 180_000, (3, 5, 1))
            validation_rule = CohortRule(
                "validation", 1, 1, 5, 3, ((0, 1), (2, 1))
            )

            with (
                patch.object(training_module, "FROZEN_CONTRACT", contract),
                patch.object(training_module, "VALIDATION_RULE", validation_rule),
                patch.object(
                    training_module,
                    "read_permitted_label",
                    wraps=read_permitted_label,
                ) as label_access,
            ):
                data = stream_run_data(source, "full")

            self.assertEqual(data.rows_read, 8)
            self.assertEqual(data.validation_ids, [5, 6, 7])
            self.assertEqual(data.validation_labels, [1, 0, 1])
            self.assertEqual(
                [row["card1_prior_count"] for row in data.validation_features],
                [4, 4, 6],
            )
            self.assertEqual(
                [row["card1_prior_mean_amount"] for row in data.validation_features[:2]],
                [4.0, 4.0],
            )
            calls = [(item.args[0], item.args[1]) for item in label_access.call_args_list]
            self.assertEqual(calls.count(("train", False)), 3)
            self.assertEqual(calls.count(("validation", True)), 3)
            self.assertEqual(calls.count(("validation", False)), 2)
            self.assertFalse(any(period == "final_test" for period, _ in calls))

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

    def test_saved_preprocessor_and_models_reproduce_validation_scores(self):
        train = [feature(1, "A"), feature(2, "B"), feature(10, "A"), feature(12, "B")]
        labels = [0, 0, 1, 1]
        validation = [feature(3, "A"), feature(11, "B")]
        result = train_logistic_candidates(train, labels, settings=DEFAULT_SETTINGS)
        data = training_module.RunData(
            mode="smoke",
            source_sha256="fixture",
            train_features=train,
            train_labels=labels,
            validation_features=validation,
            validation_ids=[101, 102],
            validation_times=[86_400, 86_401],
            validation_labels=[0, 1],
            validation_first_day=1,
            validation_last_day=1,
            validation_closed_before=172_800,
            rows_read=6,
            stream_seconds=0.0,
            memory={},
        )

        with fixture_directory() as directory:
            save_training_artifacts(result, data, directory, Path(__file__).resolve().parents[1])
            verification = verify_saved_artifacts(result, data, directory)
            manifest = json.loads((directory / "training_manifest.json").read_text(encoding="utf-8"))

        self.assertTrue(verification["within_tolerance"])
        self.assertEqual(verification["tolerance"], 1e-12)
        self.assertEqual(verification["maximum_absolute_score_difference"], 0.0)
        self.assertEqual(
            set(manifest["code_revision"]["files_sha256"]),
            set(training_module.PROVENANCE_FILES),
        )
        self.assertTrue(manifest["python"]["version"])
        self.assertEqual(set(manifest["artifact_files_sha256"]), {
            "preprocessor.joblib", "logistic_c_0.1.joblib",
            "logistic_c_1.joblib", "logistic_c_10.joblib",
        })
        self.assertTrue(manifest["artifact_reload_verification"]["within_tolerance"])
