from __future__ import annotations

import csv
from decimal import Decimal
import hashlib
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from api.db import apply_migrations, connect
from pipeline.prepare_replay import (
    ReplayDeclaration,
    SourceHashes,
    prepare_replay,
    stream_replay_rows,
)
from api.model_runtime import FrozenModelRuntime


DSN = os.environ.get("REVIEWBOUND_P3_T2_TEST_DATABASE_URL")
GRAPH_TABLES = (
    "replay_runs", "replay_transactions", "score_records", "policy_versions",
    "case_recommendations", "restricted_transaction_outcomes", "audit_events",
)


class _OutcomeSpy(dict):
    def __init__(self, *args, forbidden: bool = False, **kwargs):
        super().__init__(*args, **kwargs)
        self.forbidden = forbidden
        self.reads = 0

    def __getitem__(self, key):
        if key == "isFraud":
            self.reads += 1
            if self.forbidden:
                raise AssertionError("forbidden outcome access")
        return super().__getitem__(key)


class _Runtime:
    model_hash = "m" * 64
    preprocessor_hash = "p" * 64
    feature_hash = "f" * 64
    model_version = "lightgbm-4.6.0-626"
    preprocessor_version = "p2-t2-full"
    feature_version = "p1-t2-point-in-time"

    def score(self, vectors):
        return [float(vector["TransactionAmt"] or 0) / 100 for vector in vectors]


class _ConflictingRuntime(_Runtime):
    model_hash = "x" * 64


def _row(identifier, timestamp, outcome="0", amount="1", *, forbidden=False):
    return _OutcomeSpy({
        "TransactionID": str(identifier), "TransactionDT": str(timestamp),
        "isFraud": outcome, "TransactionAmt": amount, "ProductCD": "W",
        "card1": "1000", "card2": "", "card3": "", "card4": "",
        "card5": "", "card6": "", "addr1": "10", "addr2": "",
        "P_emaildomain": "example.test", "R_emaildomain": "",
    }, forbidden=forbidden)


class StreamSafetyTests(unittest.TestCase):
    def test_history_and_boundaries_never_read_outcomes(self):
        rows = [
            _row(1, 100, forbidden=True),
            _row(2, 101 * 86400, forbidden=True),
            _row(3, 102 * 86400, "1"),
            _row(4, 102 * 86400, "0"),
            _row(5, 103 * 86400, "1"),
            _row(6, 104 * 86400, forbidden=True),
            _row(7, 142 * 86400, forbidden=True),
        ]
        groups = list(stream_replay_rows(rows, 102, 103))
        self.assertEqual([[3, 4], [5]], [[event.transaction_id for event in g] for g in groups])
        self.assertEqual([0, 0, 1, 1, 1, 0, 0], [row.reads for row in rows])

    def test_timestamp_groups_remain_whole(self):
        rows = [_row(3, 102 * 86400), _row(2, 102 * 86400), _row(4, 102 * 86400 + 1)]
        groups = list(stream_replay_rows(rows, 102, 102))
        self.assertEqual([[2, 3], [4]], [[event.transaction_id for event in g] for g in groups])

    def test_final_test_sentinel_is_never_requested(self):
        def guarded_rows():
            yield _row(1, 102 * 86400)
            yield _row(2, 103 * 86400, forbidden=True)
            raise AssertionError("final-test row was requested")

        groups = list(stream_replay_rows(guarded_rows(), 102, 102))
        self.assertEqual([[1]], [[event.transaction_id for event in group] for group in groups])

    def test_artifact_hash_mismatch_precedes_deserialization(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            (directory / "lightgbm_selected.joblib").write_bytes(b"changed")
            (directory / "full_preprocessor.joblib").write_bytes(b"preprocessor")
            (directory / "training_manifest.json").write_text(
                '{"artifact_files_sha256":{"lightgbm_selected.joblib":"' + "0" * 64
                + '","full_preprocessor.joblib":"' + "0" * 64
                + '"},"dependencies":{"lightgbm":"4.6.0"}}', encoding="utf-8"
            )
            with patch("api.model_runtime.joblib.load") as loader:
                with self.assertRaisesRegex(ValueError, "model artifact hash"):
                    FrozenModelRuntime(directory)
                loader.assert_not_called()


@unittest.skipUnless(DSN, "set REVIEWBOUND_P3_T2_TEST_DATABASE_URL")
class ReplayPersistenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        apply_migrations(DSN)

    def setUp(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute("TRUNCATE replay_runs CASCADE")

    def _csv(self, directory: Path):
        path = directory / "transactions.csv"
        rows = [_row(1, 100), _row(2, 102 * 86400, "0", "90"),
                _row(3, 102 * 86400 + 1, "1", "80")]
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        identity = directory / "identity.csv"
        identity.write_text("TransactionID\n", encoding="utf-8")
        return path, identity

    def _recommendation_csv(self, directory: Path):
        day_102 = 102 * 86400
        day_103 = 103 * 86400
        rows = [_row(1, 100)]
        # Day 102: three equal top scores. ID 7003 wins because its timestamp is earlier.
        rows.extend([
            _row(7003, day_102, "1", "99"),
            _row(7002, day_102 + 1, "0", "99"),
            _row(7001, day_102 + 1, "0", "99"),
        ])
        rows.extend(
            _row(7200 + offset, day_102 + 2 + offset, str(offset % 2), "50")
            for offset in range(97)
        )
        # Day 103: the tied rows share a timestamp. Numeric ID 7101 must win.
        rows.extend([
            _row(7102, day_103, "0", "98"),
            _row(7101, day_103, "1", "98"),
        ])
        rows.extend(
            _row(7300 + offset, day_103 + 1 + offset, str(offset % 2), "40")
            for offset in range(98)
        )
        path = directory / "recommendations.csv"
        with path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        identity = directory / "recommendations_identity.csv"
        identity.write_text("TransactionID\n", encoding="utf-8")
        return path, identity

    @staticmethod
    def _graph_counts(connection, replay_id):
        return tuple(
            connection.execute(
                f"SELECT count(*) FROM {table} WHERE replay_id=%s", (replay_id,)
            ).fetchone()[0]
            for table in GRAPH_TABLES
        )

    @staticmethod
    def _replay_identity(connection, replay_id):
        return connection.execute(
            """SELECT replay_kind, declared_start_day, declared_end_day,
                      expected_day_count, expected_event_count,
                      expected_scored_row_count, source_run_id,
                      intake_sealed, playback_cursor
                 FROM replay_runs WHERE replay_id=%s""",
            (replay_id,),
        ).fetchone()

    def test_nonempty_recommendation_graph_is_recovered_deduplicated_and_rolled_back(self):
        with tempfile.TemporaryDirectory() as temporary:
            tx, identity = self._recommendation_csv(Path(temporary))
            declaration = ReplayDeclaration("graph-102-103", "smoke", 102, 103, 2, 200, 200)
            hashes = SourceHashes.from_paths(tx, identity)
            result = prepare_replay(DSN, declaration, tx, identity, hashes, _Runtime())
            self.assertTrue(result.intake_sealed)
            self.assertEqual(0, result.playback_cursor)

            with connect(DSN) as connection:
                initial_counts = self._graph_counts(connection, result.replay_id)
                initial_replay = self._replay_identity(connection, result.replay_id)
                ordinals = connection.execute(
                    """SELECT event_ordinal FROM replay_transactions
                       WHERE replay_id=%s ORDER BY event_ordinal""",
                    (result.replay_id,),
                ).fetchall()
                recommendations = connection.execute(
                    """SELECT cr.transaction_id, cr.daily_rank, cr.daily_capacity,
                              sr.risk_score, rt.event_ordinal,
                              cr.score_id, sr.score_id,
                              cr.policy_version_id, pv.policy_version_id,
                              sr.source_hash, sr.feature_version, sr.feature_hash,
                              sr.preprocessor_version, sr.preprocessor_hash,
                              sr.model_version, sr.model_hash,
                              pv.policy_name, pv.capacity_share, pv.policy_hash,
                              rt.permitted_facts
                         FROM case_recommendations cr
                         JOIN replay_transactions rt
                           USING (replay_id, transaction_id)
                         JOIN score_records sr
                           ON sr.replay_id=cr.replay_id AND sr.score_id=cr.score_id
                          AND sr.transaction_id=cr.transaction_id
                         JOIN policy_versions pv
                           ON pv.replay_id=cr.replay_id
                          AND pv.policy_version_id=cr.policy_version_id
                        WHERE cr.replay_id=%s
                        ORDER BY rt.relative_day, cr.daily_rank""",
                    (result.replay_id,),
                ).fetchall()
                ordinary_facts = connection.execute(
                    "SELECT permitted_facts FROM replay_transactions WHERE replay_id=%s",
                    (result.replay_id,),
                ).fetchall()

            self.assertEqual((1, 200, 200, 1, 2, 200, 1), initial_counts)
            self.assertEqual(list(range(1, 201)), [row[0] for row in ordinals])
            self.assertEqual(
                [(7003, 1, 1, 0.99, 1), (7101, 1, 1, 0.98, 101)],
                [row[:5] for row in recommendations],
            )
            selected_ids = [row[0] for row in recommendations]
            self.assertEqual([7003, 7101], selected_ids)
            self.assertEqual(
                "ab884a7fee57a6abafb98b004e8b73e313f0862b2bf4e17b1bd5b54dfa0ee70d",
                hashlib.sha256(",".join(map(str, selected_ids)).encode("ascii")).hexdigest(),
            )
            expected_policy_hash = hashlib.sha256(
                (Path(__file__).resolve().parents[1] / "core/review_policy.py").read_bytes()
            ).hexdigest()
            for row in recommendations:
                self.assertEqual(row[5], row[6])
                self.assertEqual(row[7], row[8])
                self.assertEqual(hashes.transaction, row[9])
                self.assertEqual(_Runtime.feature_version, row[10])
                self.assertEqual(_Runtime.feature_hash, row[11])
                self.assertEqual(_Runtime.preprocessor_version, row[12])
                self.assertEqual(_Runtime.preprocessor_hash, row[13])
                self.assertEqual(_Runtime.model_version, row[14])
                self.assertEqual(_Runtime.model_hash, row[15])
                self.assertEqual("daily-top-share-v1", row[16])
                self.assertEqual(Decimal("0.01"), row[17])
                self.assertEqual(expected_policy_hash, row[18])
            forbidden_fact_names = {"isFraud", "historical_outcome", "outcome", "label"}
            self.assertTrue(all(forbidden_fact_names.isdisjoint(facts) for facts, in ordinary_facts))

            again = prepare_replay(DSN, declaration, tx, identity, hashes, _Runtime())
            self.assertTrue(again.existing)
            self.assertEqual(result.replay_id, again.replay_id)
            with connect(DSN) as connection:
                self.assertEqual(initial_counts, self._graph_counts(connection, result.replay_id))
                self.assertEqual(
                    initial_replay, self._replay_identity(connection, result.replay_id)
                )

            conflicting_declaration = ReplayDeclaration(
                declaration.replay_key, "smoke", 102, 102, 1, 100, 100
            )
            with self.assertRaisesRegex(ValueError, "conflicting declaration or provenance"):
                prepare_replay(
                    DSN, conflicting_declaration, tx, identity, hashes, _Runtime()
                )
            with self.assertRaisesRegex(ValueError, "conflicting declaration or provenance"):
                prepare_replay(
                    DSN, declaration, tx, identity, hashes, _ConflictingRuntime()
                )
            with connect(DSN) as connection:
                self.assertEqual(initial_counts, self._graph_counts(connection, result.replay_id))
                self.assertEqual(
                    initial_replay, self._replay_identity(connection, result.replay_id)
                )

            rollback = ReplayDeclaration("rollback-before-seal", "smoke", 102, 103, 2, 200, 200)
            with self.assertRaisesRegex(RuntimeError, "injected"):
                prepare_replay(
                    DSN, rollback, tx, identity, hashes, _Runtime(),
                    failure_hook=lambda stage: (_ for _ in ()).throw(RuntimeError("injected"))
                    if stage == "before_seal" else None,
                )
            with connect(DSN) as connection:
                self.assertEqual(initial_counts, self._graph_counts(connection, result.replay_id))
                self.assertEqual(0, connection.execute(
                    "SELECT count(*) FROM replay_runs WHERE replay_key='rollback-before-seal'"
                ).fetchone()[0])
                for index, table in enumerate(GRAPH_TABLES[1:], start=1):
                    self.assertEqual(
                        initial_counts[index],
                        connection.execute(f"SELECT count(*) FROM {table}").fetchone()[0],
                    )

            # The first connection is closed; a fresh connection must recover the same graph.
            with connect(DSN) as reopened:
                recovered = reopened.execute(
                    """SELECT intake_sealed, playback_cursor, source_run_id
                         FROM replay_runs WHERE replay_id=%s""",
                    (result.replay_id,),
                ).fetchone()
                recovered_recommendations = reopened.execute(
                    """SELECT cr.transaction_id, cr.daily_rank, sr.risk_score,
                              sr.feature_hash, sr.preprocessor_hash, sr.model_hash,
                              pv.policy_hash
                         FROM case_recommendations cr
                         JOIN score_records sr
                           ON sr.replay_id=cr.replay_id AND sr.score_id=cr.score_id
                         JOIN policy_versions pv
                           ON pv.replay_id=cr.replay_id
                          AND pv.policy_version_id=cr.policy_version_id
                        WHERE cr.replay_id=%s ORDER BY cr.transaction_id""",
                    (result.replay_id,),
                ).fetchall()
            self.assertEqual((True, 0), recovered[:2])
            self.assertTrue(recovered[2])
            self.assertEqual(
                [(7003, 1, 0.99, _Runtime.feature_hash, _Runtime.preprocessor_hash,
                  _Runtime.model_hash, expected_policy_hash),
                 (7101, 1, 0.98, _Runtime.feature_hash, _Runtime.preprocessor_hash,
                  _Runtime.model_hash, expected_policy_hash)],
                recovered_recommendations,
            )

    def test_hash_and_declared_count_mismatch_never_seal(self):
        with tempfile.TemporaryDirectory() as temporary:
            tx, identity = self._csv(Path(temporary))
            declaration = ReplayDeclaration("bad-count", "smoke", 102, 102, 1, 3, 3)
            hashes = SourceHashes.from_paths(tx, identity)
            with self.assertRaisesRegex(ValueError, "expected event count"):
                prepare_replay(DSN, declaration, tx, identity, hashes, _Runtime())
            with self.assertRaisesRegex(ValueError, "transaction source hash"):
                prepare_replay(
                    DSN, ReplayDeclaration("bad-hash", "smoke", 102, 102, 1, 2, 2),
                    tx, identity, SourceHashes("0" * 64, hashes.identity), _Runtime(),
                )
            with connect(DSN) as connection:
                self.assertEqual(0, connection.execute("SELECT count(*) FROM replay_runs").fetchone()[0])


if __name__ == "__main__":
    unittest.main()
