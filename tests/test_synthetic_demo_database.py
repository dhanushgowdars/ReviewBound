"""Synthetic demo in PostgreSQL and through the API. Runs in public CI: no private file."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from decimal import Decimal
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import psycopg
from psycopg.conninfo import conninfo_to_dict

from api.config import PolicyLabSettings, TestModeSettings
from api.db import apply_migration, apply_migrations, connect, discover_migrations
from api.main import create_app
from api.repositories.replay import persist_snapshot
from api.services import policy_lab
from core.demo_scorer import DEMO_MODEL_VERSION
from core.review_policy import POLICY_VERSION, Selection
from pipeline.build_policy_lab import add_artifact_digest, derive_adjacent_marginals
from pipeline.demo_fixture import DEMO_DAY, DEMO_LABELLED_IDS, FIXTURE_SHA256
from pipeline.metrics import __file__ as METRICS_FILE
from pipeline.prepare_demo import (
    DEMO_DATABASE, DEMO_REPLAY_KEY, DemoTargetError, prepare_demo_run, setup_demo_database,
)
from pipeline.prepare_replay import Provenance, ReplayDeclaration, ReplayEvent
from scripts.inspect_dataset import sha256_file
from test_phase3_integration import assert_ordinary_label_free, request


DEMO_DSN = os.environ.get("REVIEWBOUND_T2A_DEMO_TEST_DATABASE_URL")
HISTORICAL_DSN = os.environ.get("REVIEWBOUND_T2A_HISTORICAL_TEST_DATABASE_URL")
UPGRADE_DSN = os.environ.get("REVIEWBOUND_T2A_UPGRADE_TEST_DATABASE_URL")
READY = unittest.skipUnless(DEMO_DSN and HISTORICAL_DSN and UPGRADE_DSN, "set the T2a databases")
TABLES = (
    "replay_runs", "replay_transactions", "score_records", "policy_versions",
    "case_recommendations", "restricted_transaction_outcomes", "analyst_decisions",
    "outcome_reveals", "audit_events", "idempotency_requests", "model_explanations",
)
SYNTHETIC_CONTEXT = "Synthetic demo: invented payments"


def database_name(dsn):
    return conninfo_to_dict(dsn)["dbname"]


def empty(dsn):
    with connect(dsn, autocommit=True) as connection:
        connection.execute("DROP SCHEMA public CASCADE")
        connection.execute("CREATE SCHEMA public")


def contents(dsn):
    with connect(dsn) as connection:
        return {
            table: connection.execute(
                f"SELECT count(*), md5(string_agg(t::text, '' ORDER BY t::text)) FROM {table} t"
            ).fetchone() for table in TABLES
        }


def seed_historical(dsn, key="t2a-historical", model="model-v1", kind="smoke", count=1):
    events = [ReplayEvent(
        transaction_id=7001 + i, transaction_dt=102 * 86400 + i, relative_day=102,
        permitted_facts={"TransactionAmt": 10}, missing_fields=(), features={}, outcome=1,
        ordinal=i + 1, risk_score=.9 - i / 1000,
    ) for i in range(count)]
    return persist_snapshot(
        dsn, ReplayDeclaration(key, kind, 102, 102, 1, count, count), f"{key}-source", events,
        [Selection(7001, 102 * 86400, .9, 102, 1, POLICY_VERSION, Decimal("0.01"), "rank 1")],
        Provenance("a" * 64, "b" * 64, "feature-v1", "c" * 64, "preprocessor-v1", "d" * 64,
                   model, "e" * 64, "f" * 64),
    )


def synthetic_policy_release():
    """An invented Policy Lab file that passes the same checks as the private one."""
    interval = {"point": .1, "lower": .05, "upper": .2, "defined_draws": 2000}

    def cell(ranker, capacity, reviewed, tp):
        def amount(count):
            return {"known_count": count, "missing_count": 0,
                    "known_amount_sum_dataset_usd": count * 10.0}
        return {
            "ranker_id": ranker, "capacity": capacity, "eligible_rows": 115790,
            "reviewed": reviewed, "tp": tp, "fp": reviewed - tp, "fn": 4551 - tp,
            "tn": 111239 - reviewed + tp, "precision": interval, "recall": interval,
            "false_positives_per_1000": interval,
            "capacity_ceiling": {"maximum_found": min(reviewed, 4551), "ceiling_recall": .1,
                                 "actual_found_divided_by_maximum": .1},
            "amount_coverage": {
                "cohort_positives": amount(4551), "found_positives": amount(tp),
                "missed_positives": amount(4551 - tp), "unnecessary_reviews": amount(reviewed - tp),
            },
        }

    sizes = {"0.005": (500, 50), "0.01": (1000, 90), "0.02": (2000, 150), "0.05": (5000, 260)}
    cells, marginals = [], []
    for ranker in (item["ranker_id"] for item in policy_lab.EXPECTED_RANKERS):
        by_capacity = {c: cell(ranker, c, *values) for c, values in sizes.items()}
        cells.extend(by_capacity.values())
        marginals.extend(derive_adjacent_marginals(ranker, by_capacity, list(sizes)))
    identity = policy_lab.RECONSTRUCTION_IDENTITY
    return add_artifact_digest({
        "schema_version": 1, "release_id": policy_lab.RELEASE_ID,
        "result_kind": "development_validation_analysis",
        "analysis_release_choice": "D-009-choice-A", "cohort": policy_lab.EXPECTED_COHORT,
        "capacities": list(sizes), "rankers": policy_lab.EXPECTED_RANKERS, "cells": cells,
        "ranker_comparisons": [], "adjacent_capacity_marginals": marginals,
        "cohort_positive_amount_coverage": {
            "known_count": 4551, "missing_count": 0, "known_amount_sum_dataset_usd": 45510.0},
        "limitations": ["Invented values for an isolation test."],
        "bootstrap": {
            "seed": 20_261_126, "draws": 2000, "unique_days": 39, "method": "invented",
            "sample_indices_sha256": identity["bootstrap_sample_sha256"],
            "reused_lightgbm_intervals": True, "derived_rule_and_paired_intervals": True,
        },
        "provenance": {
            **{name: identity[name] for name in (
                "input_sha256", "configuration_sha256", "source_sha256", "model_sha256",
                "preprocessor_sha256")},
            "policy_sha256": policy_lab.POLICY_SOURCE_HASH,
            "code_sha256": {"builder": identity["builder_sha256"],
                            "metrics": sha256_file(Path(METRICS_FILE))},
        },
    })


def shared_api():
    """The shared routes over the demo database, with only their outer guard switched off.

    test_demo_sessions.py checks the guard. Here the point is what the shared layer returns.
    """
    app = create_app(DEMO_DSN)
    app.state.main_is_synthetic = False
    return app


@READY
class MigrationTests(unittest.TestCase):
    def setUp(self):
        empty(UPGRADE_DSN)

    def test_upgrade_keeps_every_historical_row_and_rule(self):
        migrations = list(discover_migrations())
        with connect(UPGRADE_DSN, autocommit=True) as connection:
            for migration in migrations[:4]:
                apply_migration(connection, migration)
        seed_historical(UPGRADE_DSN)
        rules = """
            SELECT conrelid::regclass::text, conname, pg_get_constraintdef(oid)
              FROM pg_constraint WHERE connamespace='public'::regnamespace"""
        triggers = """
            SELECT tgrelid::regclass::text, tgname, pg_get_triggerdef(oid)
              FROM pg_trigger WHERE NOT tgisinternal"""
        functions = """
            SELECT 'function', proname, md5(prosrc)
              FROM pg_proc WHERE pronamespace='public'::regnamespace"""
        with connect(UPGRADE_DSN) as connection:
            old = [set(connection.execute(q).fetchall()) for q in (rules, triggers, functions)]
        before = contents(UPGRADE_DSN)
        with connect(UPGRADE_DSN, autocommit=True) as connection:
            self.assertEqual("applied", apply_migration(connection, migrations[4]).status)
        self.assertEqual(before, contents(UPGRADE_DSN))
        with connect(UPGRADE_DSN) as connection:
            new = [set(connection.execute(q).fetchall()) for q in (rules, triggers, functions)]
        # One rule is replaced, to allow the new kind. Nothing else is removed or edited.
        self.assertEqual({"replay_kind_valid"}, {row[1] for row in old[0] - new[0]})
        self.assertEqual([set(), set()], [old[1] - new[1], old[2] - new[2]])
        seed_historical(UPGRADE_DSN, key="after-upgrade")

    def test_database_rejects_a_demo_run_of_any_other_shape(self):
        apply_migrations(UPGRADE_DSN)
        for start, end, days, count in (
            (120, 120, 1, 199), (120, 121, 2, 200), (101, 101, 1, 200), (142, 142, 1, 200),
        ):
            with self.subTest(start=start, end=end, count=count), self.assertRaises(
                psycopg.errors.CheckViolation
            ), connect(UPGRADE_DSN) as connection:
                connection.execute(
                    """INSERT INTO replay_runs (replay_id, replay_key, replay_kind,
                           declared_start_day, declared_end_day, expected_day_count,
                           expected_event_count, expected_scored_row_count, source_run_id)
                       VALUES (gen_random_uuid(), 'bad', 'synthetic_demo',
                               %s, %s, %s, %s, %s, 'bad')""", (start, end, days, count, count),
                )


@READY
class DemoDatabaseTests(unittest.TestCase):
    def setUp(self):
        for dsn in (DEMO_DSN, HISTORICAL_DSN):
            empty(dsn)
        self.name = database_name(DEMO_DSN)

    def demo(self):
        return setup_demo_database(DEMO_DSN, expected_database=self.name)

    def finish_day(self, replay_id):
        """Only the last step matters here, so move the cursor without 200 HTTP calls."""
        with connect(DEMO_DSN, autocommit=True) as connection:
            for cursor in range(1, 201):
                connection.execute(
                    "UPDATE replay_runs SET playback_cursor=%s WHERE replay_id=%s",
                    (cursor, replay_id),
                )

    def test_command_has_one_fixed_target(self):
        self.assertEqual("reviewbound_demo", DEMO_DATABASE)
        with self.assertRaisesRegex(DemoTargetError, self.name):
            setup_demo_database(DEMO_DSN)
        with connect(DEMO_DSN) as connection:
            self.assertEqual((None,), connection.execute(
                "SELECT to_regclass('schema_migrations')").fetchone())

    def test_setup_refuses_a_historical_database_without_changing_it(self):
        with connect(HISTORICAL_DSN, autocommit=True) as connection:
            for migration in list(discover_migrations())[:4]:
                apply_migration(connection, migration)
        seed_historical(HISTORICAL_DSN)
        before = contents(HISTORICAL_DSN)
        with self.assertRaisesRegex(DemoTargetError, "historical"):
            setup_demo_database(HISTORICAL_DSN, expected_database=database_name(HISTORICAL_DSN))
        self.assertEqual(before, contents(HISTORICAL_DSN))
        with connect(HISTORICAL_DSN) as connection:
            self.assertEqual((4,), connection.execute(
                "SELECT count(*) FROM schema_migrations").fetchone())

    def test_setup_refuses_a_database_that_is_not_reviewbound(self):
        with connect(DEMO_DSN, autocommit=True) as connection:
            connection.execute("CREATE TABLE someone_elses_data (id integer)")
        with self.assertRaisesRegex(DemoTargetError, "other tables"):
            self.demo()

    def test_one_database_cannot_hold_both_sources(self):
        self.demo()
        with self.assertRaisesRegex(psycopg.Error, "one evidence source"):
            seed_historical(DEMO_DSN)
        apply_migrations(HISTORICAL_DSN)
        seed_historical(HISTORICAL_DSN)
        with self.assertRaisesRegex(DemoTargetError, "historical"):
            prepare_demo_run(
                HISTORICAL_DSN, "x", expected_database=database_name(HISTORICAL_DSN))

    def test_two_first_runs_from_different_sources_cannot_both_win(self):
        apply_migrations(DEMO_DSN)
        insert = """
            INSERT INTO replay_runs (replay_id, replay_key, replay_kind, declared_start_day,
                declared_end_day, expected_day_count, expected_event_count,
                expected_scored_row_count, source_run_id)
            VALUES (gen_random_uuid(), %s, %s, 120, 120, 1, 200, 200, 'race')"""
        with ThreadPoolExecutor(1) as pool, connect(DEMO_DSN) as first:
            first.execute(insert, ("first", "synthetic_demo"))

            def second():
                with connect(DEMO_DSN) as connection:
                    connection.execute(insert, ("second", "smoke"))

            waiting = pool.submit(second)
            with self.assertRaises(FutureTimeout):
                waiting.result(timeout=1)
            first.commit()
            with self.assertRaisesRegex(psycopg.Error, "one evidence source"):
                waiting.result(timeout=10)

    def test_database_rejects_a_scorer_from_the_other_source(self):
        apply_migrations(HISTORICAL_DSN)
        with self.assertRaisesRegex(psycopg.Error, "demo points"):
            seed_historical(HISTORICAL_DSN, model=DEMO_MODEL_VERSION)
        apply_migrations(DEMO_DSN)
        with self.assertRaisesRegex(psycopg.Error, "demo points"):
            seed_historical(DEMO_DSN, model="lightgbm-4.6.0-626", kind="synthetic_demo", count=200)

    def test_repeated_setup_changes_nothing(self):
        first = self.demo()
        before = contents(DEMO_DSN)
        second = self.demo()
        self.assertEqual((first.replay_id, False, True),
                         (second.replay_id, first.existing, second.existing))
        self.assertEqual(before, contents(DEMO_DSN))
        self.assertEqual(
            {"replay_runs": 1, "replay_transactions": 200, "score_records": 200,
             "case_recommendations": 2, "restricted_transaction_outcomes": 200,
             "model_explanations": 2, "analyst_decisions": 0, "outcome_reveals": 0},
            {name: before[name][0] for name in (
                "replay_runs", "replay_transactions", "score_records", "case_recommendations",
                "restricted_transaction_outcomes", "model_explanations", "analyst_decisions",
                "outcome_reveals")},
        )

    def test_setup_repairs_a_stop_before_explanations_were_saved(self):
        apply_migrations(DEMO_DSN)
        with patch("pipeline.prepare_demo.ExplanationRepository.persist",
                   side_effect=RuntimeError("stopped")), self.assertRaises(RuntimeError):
            self.demo()
        self.assertEqual(0, contents(DEMO_DSN)["model_explanations"][0])
        self.assertTrue(self.demo().existing)
        self.assertEqual(2, contents(DEMO_DSN)["model_explanations"][0])

    def test_two_runs_share_the_day_but_not_their_progress(self):
        first = self.demo()
        second = prepare_demo_run(DEMO_DSN, "visitor-2", expected_database=self.name)
        self.assertNotEqual(first.replay_id, second.replay_id)
        app = shared_api()
        self.finish_day(first.replay_id)
        for run, total in ((first, 2), (second, 0)):
            status, page = request(app, "GET", "/cases", query={"replay_id": run.replay_id})
            self.assertEqual((200, total), (status, page["total"]))

    def test_saved_records_stay_unchangeable(self):
        run = self.demo()
        for statement in (
            "UPDATE restricted_transaction_outcomes SET historical_outcome=0",
            "DELETE FROM restricted_transaction_outcomes",
            "UPDATE score_records SET risk_score=1",
            "DELETE FROM model_explanations",
            "DELETE FROM audit_events",
            "UPDATE replay_runs SET replay_kind='smoke'",
        ):
            with self.subTest(statement), self.assertRaises(psycopg.Error), \
                    connect(DEMO_DSN) as connection:
                connection.execute(statement)
        self.assertEqual(run.replay_id, self.demo().replay_id)

    def test_api_marks_every_response_and_hides_answers_until_allowed(self):
        run = self.demo()
        app = shared_api()
        rid = str(run.replay_id)
        seen = []

        def call(method, path, expected=200, **kwargs):
            status, body = request(app, method, path, **kwargs)
            self.assertEqual(expected, status, (path, body))
            return body

        def ordinary(*args, **kwargs):
            body = call(*args, **kwargs)
            assert_ordinary_label_free(self, body)
            seen.append(body)
            return body

        replay = ordinary("POST", "/replays", payload={"replay_id": rid})
        self.assertEqual(("synthetic", SYNTHETIC_CONTEXT, "synthetic_demo"),
                         tuple(replay[k] for k in ("evidence_source", "context", "replay_kind")))
        moved = ordinary("POST", f"/replays/{rid}/advance",
                         payload={"expected_cursor": 0, "target_cursor": 1})
        self.assertEqual("synthetic", moved["evidence_source"])
        self.assertEqual("synthetic", ordinary("GET", f"/replays/{rid}/summary")["evidence_source"])
        events = ordinary("GET", f"/replays/{rid}/events", query={"limit": 100})
        self.assertEqual("synthetic", events["evidence_source"])
        self.assertTrue(any(item["missing_fields"] for item in events["items"]))
        self.assertEqual({"Demo points total"},
                         {item["risk_score_interpretation"] for item in events["items"]})
        call("GET", f"/replays/{rid}/missed-cases", 409)

        with connect(DEMO_DSN, autocommit=True) as connection:
            for cursor in range(2, 201):
                connection.execute("UPDATE replay_runs SET playback_cursor=%s", (cursor,))
        page = ordinary("GET", "/cases", query={"replay_id": rid})
        self.assertEqual("synthetic", page["evidence_source"])
        self.assertEqual([1, 2], [case["daily_rank"] for case in page["items"]])
        answers = []
        for case in page["items"]:
            path = f"/cases/{case['recommendation_id']}"
            detail = ordinary("GET", path, query={"replay_id": rid})
            self.assertEqual(("synthetic", SYNTHETIC_CONTEXT, DEMO_MODEL_VERSION), (
                detail["evidence_source"], detail["context"],
                detail["provenance"]["model_version"]))
            reasons = detail["explanation"]
            self.assertEqual(detail["risk_score"], reasons["base_value"] + sum(
                group["contribution"] for group in reasons["groups"]))
            reveal = {"payload": {"replay_id": rid}, "headers": {"Idempotency-Key": "r"}}
            call("POST", f"{path}/reveal", 409, **reveal)
            call("GET", f"{path}/revealed-outcome", 409, query={"replay_id": rid})
            ordinary("POST", f"{path}/decisions", headers={"Idempotency-Key": path},
                     payload={"replay_id": rid, "action": "investigate", "reason": "Checked."})
            reveal["headers"] = {"Idempotency-Key": f"reveal-{path}"}
            shown = call("POST", f"{path}/reveal", **reveal)
            self.assertEqual(shown, call("POST", f"{path}/reveal", **reveal))
            again = call("GET", f"{path}/revealed-outcome", query={"replay_id": rid})
            self.assertEqual(("synthetic", "synthetic"),
                             (shown["evidence_source"], again["evidence_source"]))
            answers.append(shown["historical_outcome"])
        self.assertEqual([1, 0], answers)
        finished = call("POST", f"/replays/{rid}/complete",
                        payload={"confirm_end_active_review": True})
        self.assertEqual("synthetic", finished["evidence_source"])
        missed = call("GET", f"/replays/{rid}/missed-cases")
        self.assertEqual(("synthetic", SYNTHETIC_CONTEXT, 2), (
            missed["evidence_source"], missed["context"], missed["total"]))
        self.assertNotIn("historical", missed["release_context"])
        self.assertLessEqual({i["transaction_id"] for i in missed["items"]}, DEMO_LABELLED_IDS)

        text = json.dumps([*seen, finished, missed]).lower()
        for word in ("lightgbm", "ieee", "fraud", "uncalibrated"):
            self.assertNotIn(word, text)
        self.assertIn(FIXTURE_SHA256, text)

    def test_historical_responses_keep_their_words(self):
        apply_migrations(HISTORICAL_DSN)
        run = seed_historical(HISTORICAL_DSN)
        app = create_app(HISTORICAL_DSN)
        rid = str(run.replay_id)
        _, replay = request(app, "POST", "/replays", payload={"replay_id": rid})
        self.assertEqual(("historical", "IEEE-CIS historical replay"),
                         (replay["evidence_source"], replay["context"]))
        request(app, "POST", f"/replays/{rid}/advance",
                payload={"expected_cursor": 0, "target_cursor": 1})
        _, page = request(app, "GET", "/cases", query={"replay_id": rid})
        self.assertEqual(
            ("historical", "IEEE-CIS historical replay", "uncalibrated risk score"),
            tuple(page["items"][0][k] for k in (
                "evidence_source", "context", "risk_score_interpretation")))

    def test_demo_does_not_leak_into_policy_lab_or_test_mode(self):
        """Public twin of test_release_scenario_and_feature_isolation, with an invented file."""
        self.demo()
        release = synthetic_policy_release()
        settings = TestModeSettings(
            evidence_source="local_fixture", account_fingerprint="9" * 64,
            webhook_secret="t2a-local-fixture-secret")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "release.json"
            path.write_text(json.dumps(release), encoding="utf-8")
            app = create_app(DEMO_DSN, test_mode_settings=settings,
                             policy_lab_settings=PolicyLabSettings(release_path=path))
            before = contents(DEMO_DSN)
            with patch.object(policy_lab, "RECONSTRUCTION_ARTIFACT_DIGEST",
                              release["artifact_digest"]):
                status, shown = request(app, "GET", f"/evaluations/{policy_lab.RELEASE_ID}")
                self.assertEqual((200, release), (status, shown))
                payload = {
                    "release_id": policy_lab.RELEASE_ID, "ranker_id": "lightgbm_selected_626",
                    "capacity": "0.01", "review_cost": "0.5",
                    "false_positive_friction": "0.1", "prevention_fraction": "0.5",
                }
                status, scenario = request(app, "POST", "/policies/simulate", payload=payload)
                self.assertEqual(200, status)
                # 0.5 of 900 found, less 1000 reviews at 0.5 and 910 false alarms at 0.1.
                self.assertEqual(
                    Decimal("-141"), Decimal(scenario["estimated_scenario_value_dataset_usd"]))
            # Without the substituted digest the invented file is refused.
            self.assertNotEqual(
                200, request(app, "GET", f"/evaluations/{policy_lab.RELEASE_ID}")[0])
            status, evidence = request(app, "GET", "/test-mode/events")
            self.assertEqual((200, 0), (status, evidence["total"]))
            self.assertEqual(before, contents(DEMO_DSN))
        text = json.dumps([shown, scenario, evidence]).lower()
        for word in ("synthetic_demo", "demo-points", "demo-card", "transaction_id",
                     "recommendation_id", "historical_outcome"):
            self.assertNotIn(word, text)

    def test_changed_payments_cannot_reuse_a_saved_run(self):
        self.demo()
        with patch("pipeline.prepare_demo.fixture_sha256", return_value="0" * 64), \
                self.assertRaisesRegex(ValueError, "conflicting"):
            self.demo()
        self.assertEqual("synthetic-demo-base", DEMO_REPLAY_KEY)
        self.assertEqual(120, DEMO_DAY)


if __name__ == "__main__":
    unittest.main()
