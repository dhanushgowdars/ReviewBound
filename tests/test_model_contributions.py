from __future__ import annotations

from decimal import Decimal
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, skipUnless
from uuid import uuid4

import numpy as np

from api.db import apply_migrations, connect
from api.model_runtime import FrozenModelRuntime
from api.repositories.explanations import (
    ExplanationRecord,
    ExplanationRepository,
)
from api.repositories.replay import persist_snapshot, stable_uuid
from api.schemas import CaseResponse
from api.services.case_queries import CaseQueryService, ReplayNotFound
from core.explanations import (
    EXPLANATION_VERSION,
    RECONCILIATION_TOLERANCE,
    explain_native_contributions,
    explain_vectors,
)
from core.review_policy import POLICY_VERSION, Selection
from pipeline.prepare_replay import (
    Provenance,
    ReplayDeclaration,
    ReplayEvent,
    prepare_model_explanations,
)


DSN = os.environ.get("REVIEWBOUND_P3_T5_TEST_DATABASE_URL")
ARTIFACTS = os.environ.get("REVIEWBOUND_P3_T5_ARTIFACT_DIRECTORY")
FORBIDDEN_WORDS = {
    "cause", "causes", "causal", "identity", "fraud proof", "probability",
    "block payment", "refund", "historical outcome", "label",
}


def _assert_outcome_free(test: TestCase, value):
    forbidden = {"historical_outcome", "outcome", "isfraud", "label", "found", "missed"}
    if isinstance(value, dict):
        for key, nested in value.items():
            test.assertNotIn(str(key).lower(), forbidden)
            _assert_outcome_free(test, nested)
    elif isinstance(value, list):
        for nested in value:
            _assert_outcome_free(test, nested)


class _Preprocessor:
    feature_names = (
        "numeric__TransactionAmt",
        "missing__missingindicator_TransactionAmt",
        "categorical__card1_1000",
        "categorical__card1_2000",
    )

    def transform(self, vectors):
        return np.zeros((len(vectors), 4))


class _Booster:
    def predict(self, matrix, *, pred_contrib=False, raw_score=False, **_):
        count = matrix.shape[0]
        if pred_contrib:
            return np.tile(np.array([0.2, -0.1, 0.3, 0.0, -0.4]), (count, 1))
        if raw_score:
            return np.full(count, 0.0)
        raise AssertionError("native contribution or raw-margin prediction required")


class _Model:
    booster_ = _Booster()


class _Runtime:
    preprocessor = _Preprocessor()
    model = _Model()
    model_hash = "e" * 64
    preprocessor_hash = "d" * 64
    feature_hash = "c" * 64
    model_version = "model-v1"
    preprocessor_version = "preprocessor-v1"
    feature_version = "feature-v1"


class ContributionUnitTests(TestCase):
    def test_grouping_signs_ties_missing_zero_and_wording(self):
        names = (
            "numeric__TransactionAmt",
            "missing__missingindicator_TransactionAmt",
            "numeric__card1_prior_count",
            "categorical__card1_1000",
            "categorical__card1_2000",
            "categorical__ProductCD_W",
        )
        vector = {
            "TransactionAmt": 0.0, "card1_prior_count": None,
            "card1": "1000", "ProductCD": "W",
        }
        explanation = explain_native_contributions(
            names, [0.4, -0.1, -0.3, 0.2, 0.0, 0.2, 0.5], vector,
            raw_margin=0.9, top_k=5,
        )
        groups = {item.group: item for item in explanation.groups}
        self.assertEqual(0.0, groups["TransactionAmt"].actual_value)
        self.assertFalse(groups["TransactionAmt"].missing)
        self.assertTrue(groups["card1_prior_count"].missing)
        self.assertAlmostEqual(0.3, groups["TransactionAmt"].contribution)
        self.assertAlmostEqual(0.2, groups["card1"].contribution)
        self.assertEqual(["TransactionAmt", "ProductCD", "card1"], [
            item.group for item in explanation.top_positive
        ])
        self.assertEqual(["card1_prior_count"], [
            item.group for item in explanation.top_negative
        ])
        self.assertIn("masked attribute", groups["card1"].display_name)
        self.assertIn("proxy", groups["card1_prior_count"].display_name)
        wording = json.dumps(explanation.to_payload()).lower()
        self.assertFalse(any(term in wording for term in FORBIDDEN_WORDS), wording)

    def test_all_groups_plus_base_reconcile_and_digest_is_deterministic(self):
        vector = {"TransactionAmt": 10.0, "card1": "1000"}
        first = explain_vectors(_Runtime(), [vector])[0]
        second = explain_vectors(_Runtime(), [dict(vector)])[0]
        self.assertLessEqual(first.reconciliation_error, RECONCILIATION_TOLERANCE)
        self.assertAlmostEqual(
            first.raw_margin,
            first.base_value + sum(item.contribution for item in first.groups),
        )
        self.assertEqual(first.content_digest, second.content_digest)
        self.assertIn("displayed top groups are a subset", first.interpretation)

    @skipUnless(ARTIFACTS, "set REVIEWBOUND_P3_T5_ARTIFACT_DIRECTORY")
    def test_real_frozen_artifact_reconciles_without_fitting(self):
        runtime = FrozenModelRuntime(Path(ARTIFACTS))
        vector = {
            "TransactionAmt": 123.45, "ProductCD": "W", "card1": "1000",
            "card2": None, "card3": None, "card4": None, "card5": None,
            "card6": None, "addr1": "100", "addr2": None,
            "P_emaildomain": "gmail.com", "R_emaildomain": None,
            "card1_prior_count": 2, "card1_prior_mean_amount": 50.0,
            "proxy_prior_count": 0, "proxy_prior_mean_amount": None,
        }
        explanation = explain_vectors(runtime, [vector])[0]
        self.assertEqual(EXPLANATION_VERSION, explanation.explanation_version)
        self.assertLessEqual(explanation.reconciliation_error, RECONCILIATION_TOLERANCE)
        self.assertEqual(set(runtime.preprocessor.input_fields), {
            item.group for item in explanation.groups
        })


@skipUnless(DSN, "set REVIEWBOUND_P3_T5_TEST_DATABASE_URL")
class ContributionPersistenceTests(TestCase):
    @classmethod
    def setUpClass(cls):
        apply_migrations(DSN)

    def setUp(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute("TRUNCATE replay_runs CASCADE")
        self.primary = self._seed("explanations-primary", outcome=0)

    def _seed(self, key, *, outcome):
        declaration = ReplayDeclaration(key, "smoke", 102, 103, 2, 200, 200)
        events = []
        for offset in range(200):
            day = 102 + offset // 100
            within = offset % 100
            identifier = 1001 + offset
            facts = {
                "TransactionAmt": float(within), "ProductCD": "W", "card1": "1000",
                "card2": None, "card3": None, "card4": None, "card5": None,
                "card6": None, "addr1": "10", "addr2": None,
                "P_emaildomain": "example.test", "R_emaildomain": None,
            }
            features = {
                **facts, "card1_prior_count": offset,
                "card1_prior_mean_amount": 1.0, "proxy_prior_count": offset,
                "proxy_prior_mean_amount": 1.0,
            }
            events.append(ReplayEvent(
                identifier, day * 86400 + within, day, facts,
                tuple(name for name, value in facts.items() if value is None),
                features, outcome, offset + 1, 0.9 - offset / 1000,
            ))
        selections = [
            Selection(1001, 102 * 86400, 0.9, 102, 1, POLICY_VERSION,
                      Decimal("0.01"), "synthetic day 102"),
            Selection(1101, 103 * 86400, 0.8, 103, 1, POLICY_VERSION,
                      Decimal("0.01"), "synthetic day 103"),
        ]
        provenance = Provenance(
            "a" * 64, "b" * 64, "feature-v1", "c" * 64,
            "preprocessor-v1", "d" * 64, "model-v1", "e" * 64, "f" * 64,
        )
        replay = persist_snapshot(
            DSN, declaration, "source-run", events, selections, provenance
        )
        return {
            "replay_id": replay.replay_id, "key": key, "events": events,
            "case_1": stable_uuid("recommendation", key, 1001),
            "case_2": stable_uuid("recommendation", key, 1101),
            "score_1": stable_uuid("score", key, 1001),
        }

    def _record(self, *, digest=None, replay_id=None, recommendation_id=None, score_id=None):
        explanation = explain_vectors(_Runtime(), [self.primary["events"][0].features])[0]
        return ExplanationRecord.from_explanation(
            replay_id or self.primary["replay_id"],
            recommendation_id or self.primary["case_1"],
            score_id or self.primary["score_1"], explanation,
            source_hash="a" * 64, feature_version="feature-v1",
            feature_hash="c" * 64, preprocessor_version="preprocessor-v1",
            preprocessor_hash="d" * 64, model_version="model-v1",
            model_hash="e" * 64, content_digest=digest,
        )

    def test_persistence_idempotency_immutability_and_replay_scoped_provenance(self):
        queries = []
        repository = ExplanationRepository(DSN, query_observer=queries.append)
        self.assertEqual(2, len(repository.targets(self.primary["replay_id"])))
        record = self._record()
        self.assertEqual((1, 0), repository.persist([record]))
        self.assertEqual((0, 1), repository.persist([record]))
        with self.assertRaisesRegex(ValueError, "conflicting explanation"):
            repository.persist([self._record(digest="0" * 64)])
        other = self._seed("explanations-other", outcome=1)
        with self.assertRaises(Exception):
            repository.persist([self._record(replay_id=other["replay_id"])])
        with self.assertRaises(Exception):
            repository.persist([self._record(score_id=stable_uuid(
                "score", self.primary["key"], 1002
            ))])
        with connect(DSN) as connection:
            with self.assertRaises(Exception):
                connection.execute(
                    "UPDATE model_explanations SET base_value=0 WHERE replay_id=%s",
                    (self.primary["replay_id"],),
                )
            with self.assertRaises(Exception):
                connection.execute(
                    "DELETE FROM model_explanations WHERE replay_id=%s",
                    (self.primary["replay_id"],),
                )
        joined = "\n".join(queries).lower()
        self.assertNotIn("restricted_transaction_outcomes", joined)
        self.assertNotIn("historical_outcome", joined)

    def test_case_reads_are_label_isolated_and_future_day_stays_closed(self):
        queries = []
        service = CaseQueryService(DSN, query_observer=queries.append)
        for cursor in range(100):
            service.advance(self.primary["replay_id"], cursor, cursor + 1)
        missing = service.get_case(
            self.primary["replay_id"], self.primary["case_1"]
        )
        self.assertIsNone(missing["attached_explanation_version"])
        self.assertIsNone(missing["explanation"])
        CaseResponse.model_validate(missing)
        ExplanationRepository(DSN).persist([self._record()])
        case = service.get_case(self.primary["replay_id"], self.primary["case_1"])
        self.assertEqual(EXPLANATION_VERSION, case["attached_explanation_version"])
        self.assertEqual("pending-p3-t5", case["explanation_version"])
        self.assertIsNotNone(case["explanation"])
        serialized = CaseResponse.model_validate(case).model_dump(mode="json")
        _assert_outcome_free(self, serialized)
        with self.assertRaises(ReplayNotFound):
            service.get_case(self.primary["replay_id"], self.primary["case_2"])
        joined = "\n".join(queries).lower()
        self.assertNotIn("restricted_transaction_outcomes", joined)
        self.assertNotIn("historical_outcome", joined)

    def test_changed_or_removed_outcomes_cannot_change_explanation_or_case(self):
        ExplanationRepository(DSN).persist([self._record()])
        service = CaseQueryService(DSN)
        for cursor in range(100):
            service.advance(self.primary["replay_id"], cursor, cursor + 1)
        before = service.get_case(
            self.primary["replay_id"], self.primary["case_1"]
        )
        with connect(DSN, autocommit=True) as connection:
            connection.execute(
                "ALTER TABLE restricted_transaction_outcomes "
                "DISABLE TRIGGER outcomes_immutable"
            )
            connection.execute(
                "ALTER TABLE restricted_transaction_outcomes "
                "DISABLE TRIGGER outcomes_protect_sealed"
            )
            try:
                connection.execute(
                    """UPDATE restricted_transaction_outcomes
                          SET historical_outcome=1-historical_outcome
                        WHERE replay_id=%s""",
                    (self.primary["replay_id"],),
                )
                self.assertEqual(before, service.get_case(
                    self.primary["replay_id"], self.primary["case_1"]
                ))
                connection.execute(
                    "DELETE FROM restricted_transaction_outcomes WHERE replay_id=%s",
                    (self.primary["replay_id"],),
                )
                self.assertEqual(before, service.get_case(
                    self.primary["replay_id"], self.primary["case_1"]
                ))
            finally:
                connection.execute(
                    "ALTER TABLE restricted_transaction_outcomes "
                    "ENABLE TRIGGER outcomes_immutable"
                )
                connection.execute(
                    "ALTER TABLE restricted_transaction_outcomes "
                    "ENABLE TRIGGER outcomes_protect_sealed"
                )

    def test_checkpoint_recovery_and_outcomes_cannot_change_explanations(self):
        rows = [
            {
                "TransactionID": event.transaction_id,
                "TransactionDT": event.transaction_dt,
                **event.permitted_facts,
            }
            for event in self.primary["events"]
        ]
        with TemporaryDirectory() as temporary:
            checkpoint = Path(temporary) / "explanations.json"

            def fail(stage):
                if stage == "after_commit_before_checkpoint":
                    raise RuntimeError("checkpoint interruption")

            with self.assertRaisesRegex(RuntimeError, "checkpoint interruption"):
                prepare_model_explanations(
                    DSN, self.primary["replay_id"], rows, _Runtime(), checkpoint,
                    limit=1, failure_hook=fail,
                )
            self.assertFalse(checkpoint.exists())
            recovered = prepare_model_explanations(
                DSN, self.primary["replay_id"], rows, _Runtime(), checkpoint,
                limit=1,
            )
            reloaded = prepare_model_explanations(
                DSN, self.primary["replay_id"], rows, _Runtime(), checkpoint,
                limit=1,
            )
        self.assertEqual(recovered.ordered_digest, reloaded.ordered_digest)
        self.assertEqual((0, 1), (reloaded.inserted, reloaded.existing))
        self.assertEqual(1, recovered.total)


if __name__ == "__main__":
    import unittest
    unittest.main()
