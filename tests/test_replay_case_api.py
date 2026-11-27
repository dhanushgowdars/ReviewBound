from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import json
import os
from urllib.parse import urlencode
from uuid import UUID, uuid4
import unittest

from api.db import apply_migrations, connect
from api.main import create_app
from api.repositories.replay import persist_snapshot, stable_uuid
from core.review_policy import POLICY_VERSION, Selection
from pipeline.prepare_replay import Provenance, ReplayDeclaration, ReplayEvent


DSN = os.environ.get("REVIEWBOUND_P3_T3_TEST_DATABASE_URL")
FORBIDDEN_KEYS = {
    "isfraud", "label", "historical_outcome", "outcome", "found", "missed",
    "true_positive", "false_positive", "tp", "fp",
}


def _request(app, method, path, *, query=None, payload=None):
    async def invoke():
        body = b"" if payload is None else json.dumps(payload).encode("utf-8")
        messages = []
        delivered = False

        async def receive():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": body, "more_body": False}
            return {"type": "http.disconnect"}

        async def send(message):
            messages.append(message)

        headers = [(b"host", b"testserver")]
        if payload is not None:
            headers.append((b"content-type", b"application/json"))
        query_string = urlencode(query or {}, doseq=True).encode("ascii")
        try:
            await app({
                "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
                "method": method, "scheme": "http", "path": path,
                "raw_path": path.encode("ascii"), "query_string": query_string,
                "headers": headers, "client": ("127.0.0.1", 12345),
                "server": ("testserver", 80), "root_path": "",
            }, receive, send)
        except Exception:
            if not any(item["type"] == "http.response.start" for item in messages):
                raise
        status = next(item["status"] for item in messages if item["type"] == "http.response.start")
        response_body = b"".join(
            item.get("body", b"") for item in messages if item["type"] == "http.response.body"
        )
        return status, json.loads(response_body or b"null")

    return asyncio.run(invoke())


def _assert_forbidden_absent(test, value):
    if isinstance(value, dict):
        for key, nested in value.items():
            test.assertNotIn(str(key).lower(), FORBIDDEN_KEYS)
            _assert_forbidden_absent(test, nested)
    elif isinstance(value, list):
        for nested in value:
            _assert_forbidden_absent(test, nested)


@unittest.skipUnless(DSN, "set REVIEWBOUND_P3_T3_TEST_DATABASE_URL")
class ReplayCaseApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        apply_migrations(DSN)

    def setUp(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute("TRUNCATE replay_runs CASCADE")
        self.primary = self._seed("api-primary")

    def _seed(self, key, *, flip_outcomes=False):
        declaration = ReplayDeclaration(key, "smoke", 102, 103, 2, 200, 200)
        events = []
        for offset in range(200):
            day = 102 + offset // 100
            within_day = offset % 100
            transaction_id = 1001 + offset
            transaction_dt = day * 86400 + within_day
            score = 0.99 if within_day == 0 else 0.1
            outcome = (offset % 2) ^ int(flip_outcomes)
            events.append(ReplayEvent(
                transaction_id=transaction_id,
                transaction_dt=transaction_dt,
                relative_day=day,
                permitted_facts={
                    "TransactionAmt": float(within_day + 1), "ProductCD": "W",
                    "card1": "1000", "card2": None, "card3": None, "card4": None,
                    "card5": None, "card6": None, "addr1": "10", "addr2": None,
                    "P_emaildomain": "example.test", "R_emaildomain": None,
                    "metadata": {"isFraud": outcome, "password": "must-not-leak"},
                },
                missing_fields=("card2", "card3", "card4", "card5", "card6", "addr2",
                                "R_emaildomain"),
                features={}, outcome=outcome, ordinal=offset + 1, risk_score=score,
            ))
        selections = [
            Selection(1001, 102 * 86400, 0.99, 102, 1, POLICY_VERSION,
                      Decimal("0.01"), "day 102 synthetic selection"),
            Selection(1101, 103 * 86400, 0.99, 103, 1, POLICY_VERSION,
                      Decimal("0.01"), "day 103 synthetic selection"),
        ]
        provenance = Provenance(
            transaction_hash="a" * 64, identity_hash="b" * 64,
            feature_version="feature-v1", feature_hash="c" * 64,
            preprocessor_version="preprocessor-v1", preprocessor_hash="d" * 64,
            model_version="model-v1", model_hash="e" * 64, policy_hash="f" * 64,
        )
        persisted = persist_snapshot(
            DSN, declaration, "source-run-v1", events, selections, provenance
        )
        return {
            "replay_id": persisted.replay_id,
            "case_day_102": stable_uuid("recommendation", key, 1001),
            "case_day_103": stable_uuid("recommendation", key, 1101),
        }

    def _advance_to(self, app, replay_id, target):
        status, replay = _request(
            app, "POST", "/replays", payload={"replay_id": str(replay_id)}
        )
        self.assertEqual(200, status, replay)
        for cursor in range(replay["playback_cursor"], target):
            status, body = _request(
                app, "POST", f"/replays/{replay_id}/advance",
                payload={"expected_cursor": cursor, "target_cursor": cursor + 1},
            )
            self.assertEqual(200, status, body)

    def test_schema_label_isolation_reads_and_errors(self):
        queries = []
        app = create_app(DSN, query_observer=queries.append)
        replay_id = self.primary["replay_id"]
        status, replay = _request(app, "POST", "/replays", payload={"replay_id": str(replay_id)})
        self.assertEqual(200, status)
        self.assertEqual(0, replay["playback_cursor"])
        self.assertTrue(replay["intake_sealed"])

        status, events = _request(
            app, "GET", f"/replays/{replay_id}/events", query={"limit": 2, "offset": 0}
        )
        self.assertEqual(200, status)
        self.assertEqual(2, len(events["items"]))
        self.assertNotIn("metadata", events["items"][0]["permitted_facts"])
        status, cases = _request(app, "GET", "/cases", query={"replay_id": str(replay_id)})
        self.assertEqual((200, 0), (status, len(cases["items"])))
        status, error = _request(
            app, "GET", f"/cases/{self.primary['case_day_102']}",
            query={"replay_id": str(replay_id)},
        )
        self.assertEqual(404, status)

        status, openapi = _request(app, "GET", "/openapi.json")
        self.assertEqual(200, status)
        for payload in (replay, events, cases, error):
            _assert_forbidden_absent(self, payload)
        schemas = openapi["components"]["schemas"]
        ordinary_schemas = {
            "ReplayReference", "ReplayResponse", "PermittedFacts", "Provenance",
            "EventResponse", "EventPage", "CaseResponse", "CasePage",
            "DecisionRequest", "DecisionResponse", "RevealRequest",
        }
        self.assertTrue(ordinary_schemas <= set(schemas))
        for name in ordinary_schemas:
            _assert_forbidden_absent(self, schemas[name])
        reveal_path = openapi["paths"]["/cases/{recommendation_id}/reveal"]["post"]
        reveal_schema = reveal_path["responses"]["200"]["content"][
            "application/json"
        ]["schema"]
        self.assertEqual(
            "#/components/schemas/RevealResponse", reveal_schema["$ref"]
        )
        self.assertIn("historical_outcome", schemas["RevealResponse"]["properties"])
        joined_queries = "\n".join(queries).lower()
        self.assertNotIn("restricted_transaction_outcomes", joined_queries)
        self.assertNotIn("historical_outcome", joined_queries)
        self.assertNotIn("postgresql://", json.dumps(error).lower())
        def fail_query(_sql):
            raise RuntimeError("postgresql://user:secret@internal/database")

        broken = create_app(DSN, query_observer=fail_query)
        broken_status, broken_error = _request(
            broken, "POST", "/replays", payload={"replay_id": str(replay_id)}
        )
        self.assertEqual(500, broken_status)
        self.assertEqual({"detail": "request failed"}, broken_error)
        with connect(DSN) as connection:
            self.assertEqual(0, connection.execute(
                "SELECT playback_cursor FROM replay_runs WHERE replay_id=%s", (replay_id,)
            ).fetchone()[0])

    def test_closed_day_visibility_pagination_and_cross_replay_fail_closed(self):
        other = self._seed("api-other")
        app = create_app(DSN)
        replay_id = self.primary["replay_id"]
        self._advance_to(app, replay_id, 100)
        status, cases = _request(
            app, "GET", "/cases", query={"replay_id": str(replay_id), "limit": 1, "offset": 0}
        )
        self.assertEqual(200, status)
        self.assertEqual([str(self.primary["case_day_102"])],
                         [item["recommendation_id"] for item in cases["items"]])
        self.assertEqual(1, cases["total"])
        paged_status, paged = _request(
            app, "GET", "/cases",
            query={"replay_id": str(replay_id), "limit": 1, "offset": 1},
        )
        self.assertEqual((200, []), (paged_status, paged["items"]))
        self.assertEqual(404, _request(
            app, "GET", f"/cases/{self.primary['case_day_103']}",
            query={"replay_id": str(replay_id)},
        )[0])
        self.assertEqual(404, _request(
            app, "GET", f"/cases/{other['case_day_102']}",
            query={"replay_id": str(replay_id)},
        )[0])
        self._advance_to(app, replay_id, 199)
        self.assertEqual(1, _request(
            app, "GET", "/cases", query={"replay_id": str(replay_id)}
        )[1]["total"])
        self.assertEqual(404, _request(
            app, "GET", f"/cases/{self.primary['case_day_103']}",
            query={"replay_id": str(replay_id)},
        )[0])
        self._advance_to(app, replay_id, 200)
        status, cases = _request(app, "GET", "/cases", query={"replay_id": str(replay_id)})
        self.assertEqual((200, 2), (status, cases["total"]))
        self.assertEqual(200, _request(
            app, "GET", f"/cases/{self.primary['case_day_103']}",
            query={"replay_id": str(replay_id)},
        )[0])
        self.assertEqual(409, _request(
            app, "POST", f"/replays/{replay_id}/advance",
            payload={"expected_cursor": 200, "target_cursor": 201},
        )[0])
        with connect(DSN) as connection:
            with connection.transaction():
                connection.execute(
                    "UPDATE replay_runs SET replay_state='completed' WHERE replay_id=%s",
                    (replay_id,),
                )
        self.assertEqual(409, _request(
            app, "POST", f"/replays/{replay_id}/advance",
            payload={"expected_cursor": 199, "target_cursor": 200},
        )[0])

    def test_advancement_validation_retry_conflicts_and_failed_transaction(self):
        replay_id = self.primary["replay_id"]
        app = create_app(DSN)
        invalid = [
            {"expected_cursor": True, "target_cursor": 1},
            {"expected_cursor": "0", "target_cursor": 1},
            {"expected_cursor": 0, "target_cursor": 1, "extra": 2},
            {"expected_cursor": 0},
        ]
        for payload in invalid:
            self.assertEqual(422, _request(
                app, "POST", f"/replays/{replay_id}/advance", payload=payload
            )[0])
        self.assertEqual(422, _request(
            app, "POST", "/replays",
            payload={"replay_id": str(replay_id), "capacity": 0.5},
        )[0])
        success = _request(
            app, "POST", f"/replays/{replay_id}/advance",
            payload={"expected_cursor": 0, "target_cursor": 1},
        )
        self.assertEqual((200, 1), (success[0], success[1]["playback_cursor"]))
        retry = _request(
            app, "POST", f"/replays/{replay_id}/advance",
            payload={"expected_cursor": 0, "target_cursor": 1},
        )
        self.assertEqual((200, 1), (retry[0], retry[1]["playback_cursor"]))
        for payload in (
            {"expected_cursor": 0, "target_cursor": 2},
            {"expected_cursor": 1, "target_cursor": 0},
            {"expected_cursor": 1, "target_cursor": 3},
        ):
            status, body = _request(
                app, "POST", f"/replays/{replay_id}/advance", payload=payload
            )
            self.assertEqual(409, status)
            _assert_forbidden_absent(self, body)

        def fail(stage):
            if stage == "after_update":
                raise RuntimeError("secret database detail")

        failed_app = create_app(DSN, advancement_hook=fail)
        status, body = _request(
            failed_app, "POST", f"/replays/{replay_id}/advance",
            payload={"expected_cursor": 1, "target_cursor": 2},
        )
        self.assertEqual(503, status)
        self.assertNotIn("secret", json.dumps(body).lower())
        with connect(DSN) as connection:
            self.assertEqual(1, connection.execute(
                "SELECT playback_cursor FROM replay_runs WHERE replay_id=%s", (replay_id,)
            ).fetchone()[0])

        unsealed_id = uuid4()
        with connect(DSN) as connection:
            with connection.transaction():
                connection.execute(
                    """INSERT INTO replay_runs
                       (replay_id,replay_key,replay_kind,declared_start_day,declared_end_day,
                        expected_day_count,expected_event_count,expected_scored_row_count,source_run_id)
                       VALUES (%s,%s,'smoke',102,102,1,1,1,'unsealed-source')""",
                    (unsealed_id, f"unsealed-{unsealed_id}"),
                )
        self.assertEqual(409, _request(
            app, "POST", f"/replays/{unsealed_id}/advance",
            payload={"expected_cursor": 0, "target_cursor": 1},
        )[0])
        self.assertEqual(409, _request(
            app, "POST", "/replays", payload={"replay_id": str(unsealed_id)},
        )[0])

    def test_concurrent_advancement_has_one_durable_position(self):
        app = create_app(DSN)
        replay_id = self.primary["replay_id"]
        request = lambda payload: _request(
            app, "POST", f"/replays/{replay_id}/advance", payload=payload
        )
        with ThreadPoolExecutor(max_workers=2) as pool:
            identical = list(pool.map(request, [
                {"expected_cursor": 0, "target_cursor": 1},
                {"expected_cursor": 0, "target_cursor": 1},
            ]))
        self.assertEqual([200, 200], sorted(item[0] for item in identical))
        with connect(DSN) as connection:
            self.assertEqual(1, connection.execute(
                "SELECT playback_cursor FROM replay_runs WHERE replay_id=%s", (replay_id,)
            ).fetchone()[0])

        other = self._seed("api-competing")
        other_id = other["replay_id"]
        request_other = lambda payload: _request(
            app, "POST", f"/replays/{other_id}/advance", payload=payload
        )
        with ThreadPoolExecutor(max_workers=2) as pool:
            competing = list(pool.map(request_other, [
                {"expected_cursor": 0, "target_cursor": 1},
                {"expected_cursor": 0, "target_cursor": 2},
            ]))
        self.assertEqual([200, 409], sorted(item[0] for item in competing))
        with connect(DSN) as connection:
            self.assertEqual(1, connection.execute(
                "SELECT playback_cursor FROM replay_runs WHERE replay_id=%s", (other_id,)
            ).fetchone()[0])

    def test_recreation_and_reopened_connection_recover_cursor_case_and_provenance(self):
        replay_id = self.primary["replay_id"]
        app = create_app(DSN)
        self._advance_to(app, replay_id, 100)
        original = _request(app, "GET", "/cases", query={"replay_id": str(replay_id)})
        recreated = create_app(DSN)
        recovered = _request(
            recreated, "GET", "/cases", query={"replay_id": str(replay_id)}
        )
        self.assertEqual(original, recovered)
        status, replay = _request(
            recreated, "POST", "/replays", payload={"replay_id": str(replay_id)}
        )
        self.assertEqual((200, 100), (status, replay["playback_cursor"]))
        with connect(DSN) as reopened:
            self.assertEqual(100, reopened.execute(
                "SELECT playback_cursor FROM replay_runs WHERE replay_id=%s", (replay_id,)
            ).fetchone()[0])
        self.assertEqual("e" * 64, recovered[1]["items"][0]["provenance"]["model_hash"])

    def test_isolated_outcome_changes_cannot_change_ordinary_responses(self):
        replay_id = self.primary["replay_id"]
        app = create_app(DSN)
        self._advance_to(app, replay_id, 100)
        before = (
            _request(app, "POST", "/replays", payload={"replay_id": str(replay_id)}),
            _request(app, "GET", f"/replays/{replay_id}/events", query={"limit": 3}),
            _request(app, "GET", "/cases", query={"replay_id": str(replay_id)}),
            _request(app, "GET", f"/cases/{self.primary['case_day_102']}",
                     query={"replay_id": str(replay_id)}),
        )
        with connect(DSN, autocommit=True) as connection:
            connection.execute("TRUNCATE replay_runs CASCADE")
        flipped = self._seed("api-primary", flip_outcomes=True)
        app = create_app(DSN)
        self._advance_to(app, flipped["replay_id"], 100)
        after = (
            _request(app, "POST", "/replays", payload={"replay_id": str(flipped["replay_id"])}),
            _request(app, "GET", f"/replays/{flipped['replay_id']}/events", query={"limit": 3}),
            _request(app, "GET", "/cases", query={"replay_id": str(flipped["replay_id"])}),
            _request(app, "GET", f"/cases/{flipped['case_day_102']}",
                     query={"replay_id": str(flipped["replay_id"])}),
        )
        self.assertEqual(before, after)


if __name__ == "__main__":
    unittest.main()
