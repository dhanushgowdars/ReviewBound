from __future__ import annotations

import os
from decimal import Decimal
from unittest import TestCase, skipUnless
from uuid import UUID

import psycopg
from psycopg import errors
from psycopg.types.json import Jsonb

from api.db import Migration, apply_migration, apply_migrations, connect


DATABASE_URL = os.environ.get("REVIEWBOUND_TEST_DATABASE_URL")
REPLAY_A = UUID("00000000-0000-0000-0000-0000000000a1")
REPLAY_B = UUID("00000000-0000-0000-0000-0000000000b1")
POLICY_A = UUID("00000000-0000-0000-0000-0000000000a2")
POLICY_B = UUID("00000000-0000-0000-0000-0000000000b2")
SCORE_A = UUID("00000000-0000-0000-0000-0000000000a3")
SCORE_B = UUID("00000000-0000-0000-0000-0000000000b3")
RECOMMENDATION_A = UUID("00000000-0000-0000-0000-0000000000a4")
RECOMMENDATION_B = UUID("00000000-0000-0000-0000-0000000000b4")
DECISION_A = UUID("00000000-0000-0000-0000-0000000000a5")
REVEAL_A = UUID("00000000-0000-0000-0000-0000000000a6")
RESTART_REPLAY = UUID("00000000-0000-0000-0000-00000000feed")


def insert_replay(
    connection: psycopg.Connection,
    replay_id: UUID,
    *,
    replay_key: str,
    start_day: int = 102,
    end_day: int = 102,
    expected_days: int = 1,
    expected_events: int = 1,
    expected_scores: int = 1,
    kind: str = "smoke",
) -> None:
    connection.execute(
        """
        INSERT INTO replay_runs (
            replay_id, replay_key, replay_kind, declared_start_day,
            declared_end_day, expected_day_count, expected_event_count,
            expected_scored_row_count, source_run_id
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
        """,
        (
            replay_id,
            replay_key,
            kind,
            start_day,
            end_day,
            expected_days,
            expected_events,
            expected_scores,
            f"source-{replay_key}",
        ),
    )


def insert_transaction(
    connection: psycopg.Connection,
    replay_id: UUID,
    transaction_id: int,
    event_ordinal: int,
    transaction_dt: int,
    relative_day: int,
) -> None:
    connection.execute(
        """
        INSERT INTO replay_transactions (
            replay_id, transaction_id, event_ordinal, transaction_dt,
            relative_day, permitted_facts, missing_fields
        ) VALUES (%s, %s, %s, %s, %s, %s, %s)
        """,
        (
            replay_id,
            transaction_id,
            event_ordinal,
            transaction_dt,
            relative_day,
            Jsonb({"TransactionAmt": "10.00", "ProductCD": "W"}),
            ["addr1"],
        ),
    )


def insert_score(
    connection: psycopg.Connection,
    replay_id: UUID,
    score_id: UUID,
    transaction_id: int,
) -> None:
    connection.execute(
        """
        INSERT INTO score_records (
            replay_id, score_id, transaction_id, risk_score, scored_at,
            source_hash, feature_version, feature_hash, preprocessor_version,
            preprocessor_hash, model_version, model_hash
        ) VALUES (
            %s, %s, %s, %s, '2026-11-27T00:00:00Z',
            'source-hash', 'p1-t2', 'feature-hash', 'p2-t2',
            'preprocessor-hash', 'lightgbm-626', 'model-hash'
        )
        """,
        (replay_id, score_id, transaction_id, Decimal("0.42")),
    )


def insert_policy(
    connection: psycopg.Connection, replay_id: UUID, policy_id: UUID
) -> None:
    connection.execute(
        """
        INSERT INTO policy_versions (
            replay_id, policy_version_id, policy_name, capacity_share,
            policy_hash
        ) VALUES (%s, %s, 'daily-top-share-v1', 0.01, 'policy-hash')
        """,
        (replay_id, policy_id),
    )


def insert_recommendation(
    connection: psycopg.Connection,
    replay_id: UUID,
    recommendation_id: UUID,
    transaction_id: int,
    score_id: UUID,
    policy_id: UUID,
) -> None:
    connection.execute(
        """
        INSERT INTO case_recommendations (
            replay_id, recommendation_id, transaction_id, score_id,
            policy_version_id, daily_rank, daily_capacity, selection_reason,
            explanation_version
        ) VALUES (%s, %s, %s, %s, %s, 1, 1, 'daily rank 1', 'pending-p3-t5')
        """,
        (replay_id, recommendation_id, transaction_id, score_id, policy_id),
    )


def insert_outcome(
    connection: psycopg.Connection,
    replay_id: UUID,
    transaction_id: int,
    historical_outcome: int = 1,
) -> None:
    connection.execute(
        """
        INSERT INTO restricted_transaction_outcomes (
            replay_id, transaction_id, historical_outcome
        ) VALUES (%s, %s, %s)
        """,
        (replay_id, transaction_id, historical_outcome),
    )


def insert_complete_graph(connection: psycopg.Connection, replay_id: UUID) -> None:
    insert_replay(connection, replay_id, replay_key=f"replay-{replay_id}")
    insert_transaction(connection, replay_id, 1001, 1, 8_812_801, 102)
    insert_score(connection, replay_id, SCORE_A, 1001)
    insert_policy(connection, replay_id, POLICY_A)
    insert_recommendation(
        connection, replay_id, RECOMMENDATION_A, 1001, SCORE_A, POLICY_A
    )
    insert_outcome(connection, replay_id, 1001)


@skipUnless(
    DATABASE_URL,
    "REVIEWBOUND_TEST_DATABASE_URL is required for the real PostgreSQL gate",
)
class Phase3SchemaTests(TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        assert DATABASE_URL is not None
        result = apply_migrations(DATABASE_URL)[0]
        if result.status not in {"applied", "already_applied"}:
            raise AssertionError(f"unexpected migration result: {result}")

    def setUp(self) -> None:
        if self._testMethodName == "test_restart_fixture_survives_without_reseeding":
            return
        assert DATABASE_URL is not None
        with connect(DATABASE_URL, autocommit=True) as connection:
            connection.execute("TRUNCATE TABLE replay_runs CASCADE")

    def test_migration_application_and_safe_repeat(self) -> None:
        assert DATABASE_URL is not None
        repeated = apply_migrations(DATABASE_URL)
        self.assertEqual([item.status for item in repeated], ["already_applied"])
        with connect(DATABASE_URL) as connection:
            row = connection.execute(
                "SELECT version, name, checksum FROM schema_migrations"
            ).fetchone()
        self.assertIsNotNone(row)
        assert row is not None
        self.assertEqual(row[:2], ("0001", "investigator_workflow"))
        self.assertEqual(len(row[2]), 64)

    def test_invalid_replay_declarations_are_rejected(self) -> None:
        assert DATABASE_URL is not None
        cases = [
            (("full", 102, 140, 39, 115_790, 115_789), "replay_full_contract"),
            (("full", 103, 140, 38, 115_790, 115_790), "replay_full_contract"),
            (("smoke", 101, 102, 2, 2, 2), "replay_smoke_contract"),
            (("smoke", 102, 104, 2, 2, 2), "replay_day_count_matches_bounds"),
            (("smoke", 102, 102, 1, 0, 1), "replay_positive_counts"),
        ]
        with connect(DATABASE_URL, autocommit=True) as connection:
            for index, (values, constraint) in enumerate(cases):
                with self.subTest(values=values):
                    with self.assertRaisesRegex(errors.CheckViolation, constraint):
                        connection.execute(
                            """
                            INSERT INTO replay_runs (
                                replay_id, replay_key, replay_kind,
                                declared_start_day, declared_end_day,
                                expected_day_count, expected_event_count,
                                expected_scored_row_count, source_run_id
                            ) VALUES (
                                gen_random_uuid(), %s, %s, %s, %s, %s, %s, %s, 'source'
                            )
                            """,
                            (f"invalid-{index}", *values),
                        )

    def test_cursor_starts_zero_and_is_monotonic_and_bounded(self) -> None:
        assert DATABASE_URL is not None
        with connect(DATABASE_URL, autocommit=True) as connection:
            with self.assertRaisesRegex(errors.RaiseException, "must start at 0"):
                connection.execute(
                    """
                    INSERT INTO replay_runs (
                        replay_id, replay_key, replay_kind, declared_start_day,
                        declared_end_day, expected_day_count, expected_event_count,
                        expected_scored_row_count, playback_cursor, source_run_id
                    ) VALUES (%s, 'bad-cursor', 'smoke', 102, 102, 1, 1, 1, 1, 'source')
                    """,
                    (REPLAY_A,),
                )
            insert_complete_graph(connection, REPLAY_A)
            connection.execute(
                "UPDATE replay_runs SET intake_sealed = TRUE WHERE replay_id = %s",
                (REPLAY_A,),
            )
            with self.assertRaisesRegex(errors.RaiseException, "one event at a time"):
                connection.execute(
                    "UPDATE replay_runs SET playback_cursor = 2 WHERE replay_id = %s",
                    (REPLAY_A,),
                )
            connection.execute(
                "UPDATE replay_runs SET playback_cursor = 1 WHERE replay_id = %s",
                (REPLAY_A,),
            )
            with self.assertRaisesRegex(errors.RaiseException, "cannot move backward"):
                connection.execute(
                    "UPDATE replay_runs SET playback_cursor = 0 WHERE replay_id = %s",
                    (REPLAY_A,),
                )

    def test_sealing_rejects_missing_counts_and_wrong_event_order(self) -> None:
        assert DATABASE_URL is not None
        with connect(DATABASE_URL, autocommit=True) as connection:
            insert_replay(
                connection,
                REPLAY_A,
                replay_key="order-test",
                expected_events=2,
                expected_scores=2,
            )
            with self.assertRaisesRegex(errors.RaiseException, "event count does not reconcile"):
                connection.execute(
                    "UPDATE replay_runs SET intake_sealed = TRUE WHERE replay_id = %s",
                    (REPLAY_A,),
                )
            insert_transaction(connection, REPLAY_A, 1002, 1, 8_812_802, 102)
            insert_transaction(connection, REPLAY_A, 1001, 2, 8_812_801, 102)
            insert_score(connection, REPLAY_A, SCORE_A, 1002)
            insert_score(connection, REPLAY_A, SCORE_B, 1001)
            with self.assertRaisesRegex(errors.RaiseException, "deterministic event order"):
                connection.execute(
                    "UPDATE replay_runs SET intake_sealed = TRUE WHERE replay_id = %s",
                    (REPLAY_A,),
                )

    def test_sealed_snapshot_and_natural_order_are_immutable(self) -> None:
        assert DATABASE_URL is not None
        with connect(DATABASE_URL, autocommit=True) as connection:
            insert_complete_graph(connection, REPLAY_A)
            with self.assertRaisesRegex(errors.RaiseException, "immutable event identity or order"):
                connection.execute(
                    """
                    UPDATE replay_transactions SET event_ordinal = 2
                    WHERE replay_id = %s AND transaction_id = 1001
                    """,
                    (REPLAY_A,),
                )
            connection.execute(
                "UPDATE replay_runs SET intake_sealed = TRUE WHERE replay_id = %s",
                (REPLAY_A,),
            )
            with self.assertRaisesRegex(errors.RaiseException, "sealed replay snapshot"):
                connection.execute(
                    """
                    UPDATE replay_transactions
                    SET permitted_facts = '{"TransactionAmt": "99"}'
                    WHERE replay_id = %s AND transaction_id = 1001
                    """,
                    (REPLAY_A,),
                )
            with self.assertRaisesRegex(errors.RaiseException, "sealed replay snapshot"):
                connection.execute(
                    "DELETE FROM score_records WHERE replay_id = %s", (REPLAY_A,)
                )
            with self.assertRaisesRegex(errors.RaiseException, "immutable replay declaration"):
                connection.execute(
                    "UPDATE replay_runs SET expected_event_count = 2 WHERE replay_id = %s",
                    (REPLAY_A,),
                )

    def test_identifiers_and_replay_state_transitions_are_immutable_ordered(self) -> None:
        assert DATABASE_URL is not None
        with connect(DATABASE_URL, autocommit=True) as connection:
            insert_complete_graph(connection, REPLAY_A)
            with self.assertRaisesRegex(errors.RaiseException, "immutable score identity"):
                connection.execute(
                    "UPDATE score_records SET score_id = gen_random_uuid() WHERE replay_id = %s",
                    (REPLAY_A,),
                )
            with self.assertRaisesRegex(errors.RaiseException, "only a sealed replay"):
                connection.execute(
                    "UPDATE replay_runs SET replay_state = 'active' WHERE replay_id = %s",
                    (REPLAY_A,),
                )
            connection.execute(
                "UPDATE replay_runs SET intake_sealed = TRUE WHERE replay_id = %s",
                (REPLAY_A,),
            )
            connection.execute(
                "UPDATE replay_runs SET replay_state = 'active' WHERE replay_id = %s",
                (REPLAY_A,),
            )
            with self.assertRaisesRegex(errors.RaiseException, "cannot move backward"):
                connection.execute(
                    "UPDATE replay_runs SET replay_state = 'preparing' WHERE replay_id = %s",
                    (REPLAY_A,),
                )
            connection.execute(
                "UPDATE replay_runs SET playback_cursor = 1 WHERE replay_id = %s",
                (REPLAY_A,),
            )
            connection.execute(
                "UPDATE replay_runs SET replay_state = 'completed' WHERE replay_id = %s",
                (REPLAY_A,),
            )
            with self.assertRaisesRegex(errors.RaiseException, "irreversible"):
                connection.execute(
                    "UPDATE replay_runs SET replay_state = 'active' WHERE replay_id = %s",
                    (REPLAY_A,),
                )

    def test_outcome_requires_transaction_and_stays_separate(self) -> None:
        assert DATABASE_URL is not None
        with connect(DATABASE_URL, autocommit=True) as connection:
            insert_replay(connection, REPLAY_A, replay_key="outcome-test")
            with self.assertRaises(errors.ForeignKeyViolation):
                insert_outcome(connection, REPLAY_A, 9999)
            columns = {
                row[0]
                for row in connection.execute(
                    """
                    SELECT column_name FROM information_schema.columns
                    WHERE table_schema = 'public'
                      AND table_name IN (
                          'replay_transactions', 'score_records',
                          'case_recommendations'
                      )
                    """
                ).fetchall()
            }
        self.assertFalse({"historical_outcome", "is_fraud", "label"} & columns)

    def test_replay_scoped_provenance_blocks_cross_replay_references(self) -> None:
        assert DATABASE_URL is not None
        with connect(DATABASE_URL, autocommit=True) as connection:
            insert_complete_graph(connection, REPLAY_A)
            insert_replay(connection, REPLAY_B, replay_key="replay-b")
            insert_transaction(connection, REPLAY_B, 2001, 1, 8_812_803, 102)
            insert_score(connection, REPLAY_B, SCORE_B, 2001)
            insert_policy(connection, REPLAY_B, POLICY_B)
            insert_recommendation(
                connection, REPLAY_B, RECOMMENDATION_B, 2001, SCORE_B, POLICY_B
            )
            insert_outcome(connection, REPLAY_B, 2001, 0)
            with self.assertRaises(errors.ForeignKeyViolation):
                connection.execute(
                    """
                    INSERT INTO analyst_decisions (
                        replay_id, decision_id, recommendation_id, action, reason
                    ) VALUES (%s, %s, %s, 'investigate', 'cross replay must fail')
                    """,
                    (REPLAY_B, DECISION_A, RECOMMENDATION_A),
                )
            with self.assertRaises(errors.ForeignKeyViolation):
                insert_transaction(connection, REPLAY_B, 2002, 2, 8_812_804, 102)
                insert_recommendation(
                    connection,
                    REPLAY_B,
                    UUID("00000000-0000-0000-0000-0000000000ff"),
                    2002,
                    SCORE_A,
                    POLICY_B,
                )

    def test_one_immutable_decision_and_reveal_with_valid_content(self) -> None:
        assert DATABASE_URL is not None
        with connect(DATABASE_URL, autocommit=True) as connection:
            insert_complete_graph(connection, REPLAY_A)
            for action, reason in (("approve", "invalid action"), ("dismiss", "   ")):
                with self.subTest(action=action, reason=reason):
                    with self.assertRaises(errors.CheckViolation):
                        connection.execute(
                            """
                            INSERT INTO analyst_decisions (
                                replay_id, decision_id, recommendation_id,
                                action, reason
                            ) VALUES (%s, %s, %s, %s, %s)
                            """,
                            (REPLAY_A, DECISION_A, RECOMMENDATION_A, action, reason),
                        )
            connection.execute(
                """
                INSERT INTO analyst_decisions (
                    replay_id, decision_id, recommendation_id, action, reason
                ) VALUES (%s, %s, %s, 'investigate', 'synthetic reason')
                """,
                (REPLAY_A, DECISION_A, RECOMMENDATION_A),
            )
            connection.execute(
                """
                INSERT INTO outcome_reveals (
                    replay_id, reveal_id, recommendation_id, decision_id,
                    transaction_id
                ) VALUES (%s, %s, %s, %s, 1001)
                """,
                (REPLAY_A, REVEAL_A, RECOMMENDATION_A, DECISION_A),
            )
            with self.assertRaises(errors.UniqueViolation):
                connection.execute(
                    """
                    INSERT INTO analyst_decisions (
                        replay_id, decision_id, recommendation_id, action, reason
                    ) VALUES (%s, gen_random_uuid(), %s, 'dismiss', 'second decision')
                    """,
                    (REPLAY_A, RECOMMENDATION_A),
                )
            with self.assertRaisesRegex(errors.RaiseException, "immutable analyst_decisions"):
                connection.execute(
                    "UPDATE analyst_decisions SET reason = 'changed' WHERE decision_id = %s",
                    (DECISION_A,),
                )
            with self.assertRaisesRegex(errors.RaiseException, "immutable outcome_reveals"):
                connection.execute(
                    "DELETE FROM outcome_reveals WHERE reveal_id = %s", (REVEAL_A,)
                )

    def test_reconnect_recovers_identical_records_and_cursor(self) -> None:
        assert DATABASE_URL is not None
        query = """
            SELECT replay_kind, declared_start_day, declared_end_day,
                   expected_event_count, intake_sealed, playback_cursor
            FROM replay_runs WHERE replay_id = %s
        """
        with connect(DATABASE_URL, autocommit=True) as connection:
            insert_complete_graph(connection, REPLAY_A)
            connection.execute(
                "UPDATE replay_runs SET intake_sealed = TRUE WHERE replay_id = %s",
                (REPLAY_A,),
            )
            connection.execute(
                "UPDATE replay_runs SET playback_cursor = 1 WHERE replay_id = %s",
                (REPLAY_A,),
            )
            before = connection.execute(query, (REPLAY_A,)).fetchone()
        with connect(DATABASE_URL) as reopened:
            after = reopened.execute(query, (REPLAY_A,)).fetchone()
        self.assertEqual(after, before)
        self.assertEqual(after, ("smoke", 102, 102, 1, True, 1))

    def test_injected_failure_rolls_back_provenance_graph(self) -> None:
        assert DATABASE_URL is not None
        with self.assertRaisesRegex(RuntimeError, "injected failure"):
            with connect(DATABASE_URL) as connection:
                with connection.transaction():
                    insert_replay(connection, REPLAY_A, replay_key="rollback")
                    insert_transaction(connection, REPLAY_A, 1001, 1, 8_812_801, 102)
                    insert_score(connection, REPLAY_A, SCORE_A, 1001)
                    insert_policy(connection, REPLAY_A, POLICY_A)
                    insert_recommendation(
                        connection,
                        REPLAY_A,
                        RECOMMENDATION_A,
                        1001,
                        SCORE_A,
                        POLICY_A,
                    )
                    raise RuntimeError("injected failure")
        with connect(DATABASE_URL) as connection:
            counts = connection.execute(
                """
                SELECT
                    (SELECT count(*) FROM replay_runs),
                    (SELECT count(*) FROM replay_transactions),
                    (SELECT count(*) FROM score_records),
                    (SELECT count(*) FROM policy_versions),
                    (SELECT count(*) FROM case_recommendations)
                """
            ).fetchone()
        self.assertEqual(counts, (0, 0, 0, 0, 0))

    def test_failed_migration_is_atomic(self) -> None:
        assert DATABASE_URL is not None
        broken = Migration(
            version="9999",
            name="forced_failure",
            sql="CREATE TABLE migration_must_rollback (id integer); SELECT missing_symbol;",
        )
        with connect(DATABASE_URL, autocommit=True) as connection:
            with self.assertRaises(errors.UndefinedColumn):
                apply_migration(connection, broken)
            installed = connection.execute(
                "SELECT to_regclass('public.migration_must_rollback')"
            ).fetchone()
            recorded = connection.execute(
                "SELECT count(*) FROM schema_migrations WHERE version = '9999'"
            ).fetchone()
        self.assertEqual(installed, (None,))
        self.assertEqual(recorded, (0,))

    def test_restart_fixture_seed(self) -> None:
        assert DATABASE_URL is not None
        with connect(DATABASE_URL, autocommit=True) as connection:
            insert_complete_graph(connection, RESTART_REPLAY)
            connection.execute(
                "UPDATE replay_runs SET intake_sealed = TRUE WHERE replay_id = %s",
                (RESTART_REPLAY,),
            )
            connection.execute(
                "UPDATE replay_runs SET playback_cursor = 1 WHERE replay_id = %s",
                (RESTART_REPLAY,),
            )

    def test_restart_fixture_survives_without_reseeding(self) -> None:
        assert DATABASE_URL is not None
        with connect(DATABASE_URL) as connection:
            record = connection.execute(
                """
                SELECT replay_key, intake_sealed, playback_cursor,
                       (SELECT count(*) FROM case_recommendations
                        WHERE replay_id = replay_runs.replay_id)
                FROM replay_runs WHERE replay_id = %s
                """,
                (RESTART_REPLAY,),
            ).fetchone()
        self.assertEqual(record, (f"replay-{RESTART_REPLAY}", True, 1, 1))
