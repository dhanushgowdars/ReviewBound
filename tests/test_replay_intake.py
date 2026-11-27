from __future__ import annotations

import csv
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import psycopg

from api.db import apply_migrations, connect
from pipeline.prepare_replay import (
    ReplayDeclaration,
    SourceHashes,
    prepare_replay,
    stream_replay_rows,
)
from api.model_runtime import FrozenModelRuntime


DSN = os.environ.get("REVIEWBOUND_P3_T2_TEST_DATABASE_URL")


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

    def test_seals_at_cursor_zero_is_idempotent_and_rolls_back(self):
        with tempfile.TemporaryDirectory() as temporary:
            tx, identity = self._csv(Path(temporary))
            declaration = ReplayDeclaration("smoke-102", "smoke", 102, 102, 1, 2, 2)
            hashes = SourceHashes.from_paths(tx, identity)
            result = prepare_replay(DSN, declaration, tx, identity, hashes, _Runtime())
            again = prepare_replay(DSN, declaration, tx, identity, hashes, _Runtime())
            self.assertEqual(result.replay_id, again.replay_id)
            self.assertTrue(result.intake_sealed)
            self.assertEqual(0, result.playback_cursor)
            with connect(DSN) as connection:
                counts = connection.execute(
                    "SELECT (SELECT count(*) FROM score_records), "
                    "(SELECT count(*) FROM audit_events)"
                ).fetchone()
                ordinals = connection.execute(
                    "SELECT event_ordinal FROM replay_transactions ORDER BY event_ordinal"
                ).fetchall()
            self.assertEqual((2, 1), counts)
            self.assertEqual([(1,), (2,)], ordinals)
            with connect(DSN) as connection:
                with self.assertRaises(psycopg.Error):
                    with connection.transaction():
                        connection.execute(
                            "UPDATE replay_runs SET declared_end_day=103 WHERE replay_key='smoke-102'"
                        )

            bad = ReplayDeclaration("rollback", "smoke", 102, 102, 1, 2, 2)
            with self.assertRaisesRegex(RuntimeError, "injected"):
                prepare_replay(
                    DSN, bad, tx, identity, hashes, _Runtime(),
                    failure_hook=lambda stage: (_ for _ in ()).throw(RuntimeError("injected"))
                    if stage == "after_scores" else None,
                )
            with connect(DSN) as connection:
                self.assertEqual(0, connection.execute(
                    "SELECT count(*) FROM replay_runs WHERE replay_key='rollback'"
                ).fetchone()[0])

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
