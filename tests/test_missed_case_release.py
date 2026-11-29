from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import json
import os
from urllib.parse import urlencode
from uuid import uuid4
import unittest

from api.db import apply_migrations, connect
from api.main import create_app
from api.repositories.replay import persist_snapshot, stable_uuid
from api.services.case_workflow import CaseWorkflow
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

    def _seed(self, key):
        declaration = ReplayDeclaration(key, "smoke", 102, 103, 2, 6, 6)
        outcomes = (1, 0, 1, 1, 0, 1)
        events = [ReplayEvent(
            transaction_id=1001 + offset,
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
            Selection(1001, 102 * 86400, .9, 102, 1, POLICY_VERSION, Decimal("0.01"), "selected positive"),
            Selection(1005, 103 * 86400 + 1, .86, 103, 1, POLICY_VERSION, Decimal("0.01"), "selected negative"),
        ]
        provenance = Provenance(
            "a" * 64, "b" * 64, "feature-v1", "c" * 64,
            "preprocessor-v1", "d" * 64, "model-v1", "e" * 64, "f" * 64,
        )
        replay = persist_snapshot(DSN, declaration, "source-run-v1", events, selections, provenance)
        return {
            "replay_id": replay.replay_id,
            "selected_positive": stable_uuid("recommendation", key, 1001),
            "selected_negative": stable_uuid("recommendation", key, 1005),
        }

    def advance_to_end(self):
        replay_id = self.seed["replay_id"]
        for cursor in range(6):
            status, body = request(
                self.app, "POST", f"/replays/{replay_id}/advance",
                payload={"expected_cursor": cursor, "target_cursor": cursor + 1},
            )
            self.assertEqual(200, status, body)

    def complete(self, app=None):
        replay_id = self.seed["replay_id"]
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
            "eligible_scored_rows": 6, "selected_rows": 2, "selected_positive_rows": 1,
            "missed_positive_rows": 3, "total_positive_rows": 4,
            "decided_selected_rows": 0, "undecided_selected_rows": 2,
        }, released["reconciliation"])
        self.assertEqual("IEEE-CIS historical replay", released["context"])
        self.assertEqual("completed-period historical outcomes", released["release_context"])
        self.assertEqual("uncalibrated risk score", released["items"][0]["risk_score_interpretation"])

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
