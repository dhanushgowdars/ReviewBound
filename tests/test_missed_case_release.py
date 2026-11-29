from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from decimal import Decimal
import json
import os
from threading import Event
from urllib.parse import urlencode
from uuid import uuid4
import unittest
from unittest.mock import patch

from api.db import apply_migrations, connect
from api.main import create_app
from api.repositories.replay import persist_snapshot, stable_uuid
from api.services.case_workflow import CaseWorkflow, MutationConflict
from api.services.period_completion import CompletionConflict, PeriodCompletionService
from core.review_policy import POLICY_VERSION, Selection
from pipeline.prepare_replay import Provenance, ReplayDeclaration, ReplayEvent


DSN = os.environ.get("REVIEWBOUND_P3_T8_TEST_DATABASE_URL")
FORBIDDEN = {"historical_outcome", "outcome", "label", "missed", "positive"}


def request(app, method, path, *, payload=None, query=None, headers=None):
    async def invoke():
        body = b"" if payload is None else json.dumps(payload).encode()
        sent, delivered = [], False

        async def receive():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": body, "more_body": False}
            return {"type": "http.disconnect"}

        async def send(message):
            sent.append(message)

        raw_headers = [(b"host", b"testserver")]
        if payload is not None:
            raw_headers.append((b"content-type", b"application/json"))
        raw_headers.extend((key.lower().encode(), value.encode()) for key, value in (headers or {}).items())
        await app({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": method, "scheme": "http", "path": path,
            "raw_path": path.encode(), "query_string": urlencode(query or {}).encode(),
            "headers": raw_headers, "client": ("127.0.0.1", 1),
            "server": ("testserver", 80), "root_path": "",
        }, receive, send)
        status = next(item["status"] for item in sent if item["type"] == "http.response.start")
        raw = b"".join(item.get("body", b"") for item in sent if item["type"] == "http.response.body")
        return status, json.loads(raw or b"null")

    return asyncio.run(invoke())


def assert_no_release_fields(test, value):
    if isinstance(value, dict):
        for key, nested in value.items():
            test.assertNotIn(str(key).lower(), FORBIDDEN)
            assert_no_release_fields(test, nested)
    elif isinstance(value, list):
        for nested in value:
            assert_no_release_fields(test, nested)


@unittest.skipUnless(DSN, "set REVIEWBOUND_P3_T8_TEST_DATABASE_URL")
class MissedCaseReleaseTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        apply_migrations(DSN)

    def setUp(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute("TRUNCATE replay_runs CASCADE")
        self.seed = self._seed("completion-primary")
        self.app = self._app()

    def _app(self, observer=None):
        app = create_app(DSN, query_observer=observer)
        app.state.case_workflow = CaseWorkflow(DSN, query_observer=observer)
        return app

    def _seed(self, key, *, base=1001, selected_outcome=1, single_selection=False):
        declaration = ReplayDeclaration(key, "smoke", 102, 103, 2, 6, 6)
        outcomes = (selected_outcome, 0, 1, 1, 0, 1)
        events = [ReplayEvent(
            transaction_id=base + offset,
            transaction_dt=(102 + offset // 3) * 86400 + offset % 3,
            relative_day=102 + offset // 3,
            permitted_facts={
                "TransactionAmt": float(offset + 1), "ProductCD": "W", "card1": "1000",
                "card2": None, "card3": None, "card4": None, "card5": None,
                "card6": None, "addr1": "10", "addr2": None,
                "P_emaildomain": "example.test", "R_emaildomain": None,
            },
            missing_fields=("card2", "card3", "card4", "card5", "card6", "addr2", "R_emaildomain"),
            features={}, outcome=outcomes[offset], ordinal=offset + 1,
            risk_score=0.9 - offset / 100,
        ) for offset in range(6)]
        selections = [
            Selection(base, 102 * 86400, .9, 102, 1, POLICY_VERSION, Decimal("0.01"), "selected case"),
        ]
        if not single_selection:
            selections.append(Selection(
                base + 4, 103 * 86400 + 1, .86, 103, 1, POLICY_VERSION,
                Decimal("0.01"), "selected negative",
            ))
        provenance = Provenance(
            "a" * 64, "b" * 64, "feature-v1", "c" * 64,
            "preprocessor-v1", "d" * 64, "model-v1", "e" * 64, "f" * 64,
        )
        replay = persist_snapshot(DSN, declaration, "source-run-v1", events, selections, provenance)
        return {
            "replay_id": replay.replay_id,
            "selected_positive": stable_uuid("recommendation", key, base),
            "selected_negative": stable_uuid("recommendation", key, base + 4),
        }

    def advance_to_end(self, seed=None, app=None):
        seed, app = seed or self.seed, app or self.app
        replay_id = seed["replay_id"]
        for cursor in range(6):
            status, body = request(
                app, "POST", f"/replays/{replay_id}/advance",
                payload={"expected_cursor": cursor, "target_cursor": cursor + 1},
            )
            self.assertEqual(200, status, body)

    def complete(self, app=None, seed=None):
        replay_id = (seed or self.seed)["replay_id"]
        return request(
            app or self.app, "POST", f"/replays/{replay_id}/complete",
            payload={"confirm_end_active_review": True},
        )

    def test_active_release_is_409_before_any_restricted_outcome_query(self):
        queries = []
        status, body = request(
            self._app(queries.append), "GET",
            f"/replays/{self.seed['replay_id']}/missed-cases",
        )
        self.assertEqual(409, status)
        assert_no_release_fields(self, body)
        joined = "\n".join(queries).lower()
        self.assertNotIn("restricted_transaction_outcomes", joined)
        self.assertNotIn("historical_outcome", joined)

    def test_completion_requires_confirmation_final_cursor_and_reconciliation(self):
        replay_id = self.seed["replay_id"]
        self.assertEqual(422, request(
            self.app, "POST", f"/replays/{replay_id}/complete", payload={}
        )[0])
        self.assertEqual(409, request(
            self.app, "POST", f"/replays/{replay_id}/complete",
            payload={"confirm_end_active_review": False},
        )[0])
        self.assertEqual(409, self.complete()[0])
        with connect(DSN) as connection:
            state = connection.execute(
                "SELECT replay_state, playback_cursor, completed_at FROM replay_runs WHERE replay_id=%s",
                (replay_id,),
            ).fetchone()
        self.assertEqual(("active", 0, None), state)

        unsealed = uuid4()
        with connect(DSN) as connection, connection.transaction():
            connection.execute("""
                INSERT INTO replay_runs
                    (replay_id,replay_key,replay_kind,declared_start_day,declared_end_day,
                     expected_day_count,expected_event_count,expected_scored_row_count,source_run_id)
                VALUES (%s,%s,'smoke',102,102,1,1,1,'source')
            """, (unsealed, f"unsealed-{unsealed}"))
        self.assertEqual(409, request(
            self.app, "POST", f"/replays/{unsealed}/complete",
            payload={"confirm_end_active_review": True},
        )[0])

    def test_release_excludes_selected_and_reconciles_frozen_parent_queue(self):
        self.advance_to_end()
        status, completed = self.complete()
        self.assertEqual(200, status, completed)
        self.assertEqual("completed", completed["replay_state"])
        self.assertEqual(6, completed["playback_cursor"])

        status, released = request(
            self.app, "GET", f"/replays/{self.seed['replay_id']}/missed-cases"
        )
        self.assertEqual(200, status, released)
        self.assertEqual([1003, 1004, 1006], [item["transaction_id"] for item in released["items"]])
        self.assertEqual({1}, {item["historical_outcome"] for item in released["items"]})
        self.assertEqual({102, 103}, {item["relative_day"] for item in released["items"]})
        self.assertEqual({
            "eligible_scored_rows": 6, "selected_rows": 2,
            "missed_positive_rows": 3,
            "decided_selected_rows": 0, "undecided_selected_rows": 2,
        }, released["reconciliation"])
        self.assertEqual("IEEE-CIS historical replay", released["context"])
        self.assertEqual("completed-period historical outcomes", released["release_context"])
        self.assertEqual("uncalibrated risk score", released["items"][0]["risk_score_interpretation"])

    def test_undecided_selected_label_cannot_change_public_completed_response(self):
        def public_release(selected_outcome):
            with connect(DSN, autocommit=True) as connection:
                connection.execute("TRUNCATE replay_runs CASCADE")
            seed = self._seed(
                "single-selected-label-isolation", selected_outcome=selected_outcome,
                single_selection=True,
            )
            app = self._app()
            self.advance_to_end(seed, app)
            self.assertEqual(200, self.complete(app, seed)[0])
            status, body = request(
                app, "GET", f"/replays/{seed['replay_id']}/missed-cases"
            )
            self.assertEqual(200, status, body)
            body.pop("completed_at")
            return body

        selected_zero = public_release(0)
        selected_one = public_release(1)
        self.assertEqual(selected_zero, selected_one)
        self.assertEqual(
            [1003, 1004, 1006],
            [item["transaction_id"] for item in selected_one["items"]],
        )
        self.assertEqual(3, selected_one["reconciliation"]["missed_positive_rows"])
        self.assertNotIn("selected_positive_rows", selected_one["reconciliation"])
        self.assertNotIn("total_positive_rows", selected_one["reconciliation"])

    def test_duplicate_concurrent_completion_has_one_transition_and_audit(self):
        self.advance_to_end()
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: self.complete(), range(2)))
        self.assertEqual([200, 200], sorted(status for status, _ in results))
        self.assertEqual(results[0][1], results[1][1])
        self.assertEqual((200, results[0][1]), self.complete())
        with connect(DSN) as connection:
            counts = connection.execute("""
                SELECT (SELECT count(*) FROM audit_events WHERE event_type='replay_completed'),
                       (SELECT count(*) FROM idempotency_requests WHERE operation='complete'),
                       (SELECT count(*) FROM replay_runs WHERE replay_state='completed')
            """).fetchone()
        self.assertEqual((1, 1, 1), counts)

    def test_completion_blocks_mutations_and_survives_restart(self):
        self.advance_to_end()
        self.assertEqual(200, self.complete()[0])
        replay_id = self.seed["replay_id"]
        self.assertEqual(409, request(
            self.app, "POST", f"/replays/{replay_id}/advance",
            payload={"expected_cursor": 5, "target_cursor": 6},
        )[0])
        headers = {"Idempotency-Key": "after-completion"}
        self.assertEqual(409, request(
            self.app, "POST", f"/cases/{self.seed['selected_positive']}/decisions",
            payload={"replay_id": str(replay_id), "action": "dismiss", "reason": "late"},
            headers=headers,
        )[0])
        self.assertEqual(409, request(
            self.app, "POST", f"/cases/{self.seed['selected_positive']}/reveal",
            payload={"replay_id": str(replay_id)}, headers=headers,
        )[0])
        recreated = self._app()
        status, replay = request(recreated, "POST", "/replays", payload={"replay_id": str(replay_id)})
        self.assertEqual((200, "completed", 6), (status, replay["replay_state"], replay["playback_cursor"]))
        self.assertEqual(200, request(recreated, "GET", f"/replays/{replay_id}/missed-cases")[0])

    def test_failure_after_state_update_rolls_back_completion_graph_and_retry_succeeds(self):
        self.advance_to_end()
        replay_id = self.seed["replay_id"]

        def fail(stage):
            if stage == "after_state_update":
                raise RuntimeError("injected completion failure")

        with self.assertRaises(RuntimeError):
            PeriodCompletionService(DSN, completion_hook=fail).complete(replay_id, True)
        with connect(DSN) as connection:
            state = connection.execute(
                "SELECT replay_state,completed_at FROM replay_runs WHERE replay_id=%s",
                (replay_id,),
            ).fetchone()
            counts = connection.execute("""
                SELECT (SELECT count(*) FROM audit_events
                         WHERE replay_id=%s AND event_type='replay_completed'),
                       (SELECT count(*) FROM idempotency_requests
                         WHERE replay_id=%s AND operation='complete')
            """, (replay_id, replay_id)).fetchone()
        self.assertEqual(("active", None), state)
        self.assertEqual((0, 0), counts)
        receipt = PeriodCompletionService(DSN).complete(replay_id, True)
        self.assertEqual("completed", receipt["replay_state"])
        with connect(DSN) as connection:
            self.assertEqual((1, 1), connection.execute("""
                SELECT (SELECT count(*) FROM audit_events
                         WHERE replay_id=%s AND event_type='replay_completed'),
                       (SELECT count(*) FROM idempotency_requests
                         WHERE replay_id=%s AND operation='complete')
            """, (replay_id, replay_id)).fetchone())

    def _assert_completion_wins_race(self, seed, mutation):
        entered, release, mutation_started = Event(), Event(), Event()

        def hook(stage):
            if stage == "after_state_update":
                entered.set()
                if not release.wait(5):
                    raise TimeoutError("completion race release timed out")

        service = PeriodCompletionService(DSN, completion_hook=hook)
        with ThreadPoolExecutor(max_workers=2) as pool:
            completion = pool.submit(service.complete, seed["replay_id"], True)
            self.assertTrue(entered.wait(5), "completion did not reach locked state update")

            def run_mutation():
                mutation_started.set()
                return mutation()

            competing = pool.submit(run_mutation)
            self.assertTrue(mutation_started.wait(2))
            with self.assertRaises(FutureTimeout):
                competing.result(timeout=.2)
            release.set()
            self.assertEqual("completed", completion.result(timeout=5)["replay_state"])
            with self.assertRaises(MutationConflict):
                competing.result(timeout=5)

    def test_completion_serializes_against_decision_and_reveal_on_separate_connections(self):
        self.advance_to_end()
        workflow = CaseWorkflow(DSN)
        replay_id, case_id = self.seed["replay_id"], self.seed["selected_positive"]
        decision_body = json.dumps({
            "replay_id": str(replay_id), "action": "investigate", "reason": "race",
        }).encode()
        self._assert_completion_wins_race(self.seed, lambda: workflow.decide(
            replay_id, case_id, "investigate", "race", "decision-race", decision_body,
        ))

        with connect(DSN, autocommit=True) as connection:
            connection.execute("TRUNCATE replay_runs CASCADE")
        reveal_seed = self._seed("completion-reveal-race", base=2001)
        reveal_app = self._app()
        self.advance_to_end(reveal_seed, reveal_app)
        workflow = CaseWorkflow(DSN)
        reveal_replay, reveal_case = reveal_seed["replay_id"], reveal_seed["selected_positive"]
        workflow.decide(
            reveal_replay, reveal_case, "investigate", "saved before race",
            "reveal-race-decision", json.dumps({
                "replay_id": str(reveal_replay), "action": "investigate",
                "reason": "saved before race",
            }).encode(),
        )
        reveal_body = json.dumps({"replay_id": str(reveal_replay)}).encode()
        self._assert_completion_wins_race(reveal_seed, lambda: workflow.reveal(
            reveal_replay, reveal_case, "reveal-race", reveal_body,
        ))
        with connect(DSN) as connection:
            self.assertEqual(0, connection.execute(
                "SELECT count(*) FROM outcome_reveals WHERE replay_id=%s",
                (reveal_replay,),
            ).fetchone()[0])

    def test_existing_workflow_survives_completion_and_saved_mutation_retries_are_rejected(self):
        self.advance_to_end()
        replay_id, case_id = self.seed["replay_id"], self.seed["selected_positive"]
        decision_payload = {
            "replay_id": str(replay_id), "action": "investigate", "reason": "preserve me",
        }
        reveal_payload = {"replay_id": str(replay_id)}
        headers = {"Idempotency-Key": "preserved-decision"}
        self.assertEqual(200, request(
            self.app, "POST", f"/cases/{case_id}/decisions",
            payload=decision_payload, headers=headers,
        )[0])
        self.assertEqual(200, request(
            self.app, "POST", f"/cases/{case_id}/reveal",
            payload=reveal_payload, headers={"Idempotency-Key": "preserved-reveal"},
        )[0])
        before_state = request(
            self.app, "GET", f"/cases/{case_id}/workflow-state",
            query={"replay_id": str(replay_id)},
        )
        before_outcome = request(
            self.app, "GET", f"/cases/{case_id}/revealed-outcome",
            query={"replay_id": str(replay_id)},
        )
        with connect(DSN) as connection:
            before_counts = connection.execute("""
                SELECT (SELECT count(*) FROM analyst_decisions WHERE replay_id=%s),
                       (SELECT count(*) FROM outcome_reveals WHERE replay_id=%s),
                       (SELECT count(*) FROM audit_events WHERE replay_id=%s
                         AND event_type IN ('decision_saved','outcome_revealed'))
            """, (replay_id, replay_id, replay_id)).fetchone()
        self.assertEqual(200, self.complete()[0])
        recreated = self._app()
        self.assertEqual(before_state, request(
            recreated, "GET", f"/cases/{case_id}/workflow-state",
            query={"replay_id": str(replay_id)},
        ))
        self.assertEqual(before_outcome, request(
            recreated, "GET", f"/cases/{case_id}/revealed-outcome",
            query={"replay_id": str(replay_id)},
        ))
        self.assertEqual(409, request(
            recreated, "POST", f"/cases/{case_id}/decisions",
            payload=decision_payload, headers=headers,
        )[0])
        self.assertEqual(409, request(
            recreated, "POST", f"/cases/{case_id}/reveal",
            payload=reveal_payload, headers={"Idempotency-Key": "preserved-reveal"},
        )[0])
        with connect(DSN) as connection:
            after_counts = connection.execute("""
                SELECT (SELECT count(*) FROM analyst_decisions WHERE replay_id=%s),
                       (SELECT count(*) FROM outcome_reveals WHERE replay_id=%s),
                       (SELECT count(*) FROM audit_events WHERE replay_id=%s
                         AND event_type IN ('decision_saved','outcome_revealed'))
            """, (replay_id, replay_id, replay_id)).fetchone()
        self.assertEqual(before_counts, after_counts)

    def test_replay_isolation_and_completion_reconciliation_mismatch_fail_closed(self):
        other = self._seed("completion-other-period", base=3001, selected_outcome=0)
        other_app = self._app()
        self.advance_to_end(self.seed, self.app)
        self.advance_to_end(other, other_app)
        self.assertEqual(200, self.complete()[0])
        self.assertEqual(200, self.complete(other_app, other)[0])
        primary = request(
            self.app, "GET", f"/replays/{self.seed['replay_id']}/missed-cases"
        )[1]
        secondary = request(
            other_app, "GET", f"/replays/{other['replay_id']}/missed-cases"
        )[1]
        self.assertTrue(all(item["transaction_id"] < 2000 for item in primary["items"]))
        self.assertTrue(all(item["transaction_id"] >= 3000 for item in secondary["items"]))
        self.assertEqual({102, 103}, {item["relative_day"] for item in primary["items"]})

        mismatch = self._seed("completion-mismatch", base=4001)
        mismatch_app = self._app()
        self.advance_to_end(mismatch, mismatch_app)
        service = PeriodCompletionService(DSN)
        actual = service.repository.completion_reconciliation
        with connect(DSN) as connection:
            counts = actual(connection, mismatch["replay_id"])
        bad_counts = (counts[0] - 1, *counts[1:])
        with patch.object(service.repository, "completion_reconciliation", return_value=bad_counts):
            with self.assertRaises(CompletionConflict):
                service.complete(mismatch["replay_id"], True)
        with connect(DSN) as connection:
            self.assertEqual(("active", None), connection.execute(
                "SELECT replay_state,completed_at FROM replay_runs WHERE replay_id=%s",
                (mismatch["replay_id"],),
            ).fetchone())

    def test_full_replay_declaration_is_fixed_at_39_days_and_115790_rows(self):
        with connect(DSN) as connection:
            for values in ((38, 115790, 115790), (39, 115789, 115790), (39, 115790, 115789)):
                with self.subTest(values=values), self.assertRaises(Exception), connection.transaction():
                    connection.execute("""
                        INSERT INTO replay_runs
                            (replay_id,replay_key,replay_kind,declared_start_day,declared_end_day,
                             expected_day_count,expected_event_count,expected_scored_row_count,source_run_id)
                        VALUES (%s,%s,'full',102,140,%s,%s,%s,'source')
                    """, (uuid4(), f"invalid-full-{uuid4()}", *values))


if __name__ == "__main__":
    unittest.main()
