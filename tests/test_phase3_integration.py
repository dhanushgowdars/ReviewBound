from __future__ import annotations

import asyncio
from decimal import Decimal
import json
import os
import sys
from urllib.parse import urlencode
from uuid import UUID
import unittest

from api.db import apply_migrations, connect
from api.main import create_app
from api.repositories.replay import persist_snapshot, stable_uuid
from core.review_policy import POLICY_VERSION, Selection
from pipeline.prepare_replay import Provenance, ReplayDeclaration, ReplayEvent


DSN = os.environ.get("REVIEWBOUND_P3_T9_TEST_DATABASE_URL")
FORBIDDEN_ORDINARY_KEYS = {
    "isfraud", "label", "historical_outcome", "outcome", "found", "missed",
    "positive", "true_positive", "false_positive", "tp", "fp",
}


def request(app, method, path, *, payload=None, query=None, headers=None):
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

        raw_headers = [(b"host", b"testserver")]
        if payload is not None:
            raw_headers.append((b"content-type", b"application/json"))
        raw_headers.extend(
            (key.lower().encode("ascii"), value.encode("ascii"))
            for key, value in (headers or {}).items()
        )
        await app({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": method, "scheme": "http", "path": path,
            "raw_path": path.encode("ascii"),
            "query_string": urlencode(query or {}).encode("ascii"),
            "headers": raw_headers, "client": ("127.0.0.1", 1),
            "server": ("testserver", 80), "root_path": "",
        }, receive, send)
        status = next(
            message["status"] for message in messages
            if message["type"] == "http.response.start"
        )
        response = b"".join(
            message.get("body", b"") for message in messages
            if message["type"] == "http.response.body"
        )
        return status, json.loads(response or b"null")

    return asyncio.run(invoke())


def assert_ordinary_label_free(test, value):
    if isinstance(value, dict):
        for key, nested in value.items():
            test.assertNotIn(str(key).lower(), FORBIDDEN_ORDINARY_KEYS)
            assert_ordinary_label_free(test, nested)
    elif isinstance(value, list):
        for nested in value:
            assert_ordinary_label_free(test, nested)


async def _serve_asgi(dsn: str, host: str, port: int) -> None:
    """Dependency-free localhost HTTP harness for the real browser gate."""
    app = create_app(dsn)

    async def handle(reader, writer):
        try:
            head = await reader.readuntil(b"\r\n\r\n")
            lines = head[:-4].split(b"\r\n")
            method, target, _version = lines[0].decode("ascii").split(" ", 2)
            headers = []
            content_length = 0
            for line in lines[1:]:
                name, value = line.split(b":", 1)
                normalized = name.strip().lower()
                cleaned = value.strip()
                headers.append((normalized, cleaned))
                if normalized == b"content-length":
                    content_length = int(cleaned)
            body = await reader.readexactly(content_length) if content_length else b""
            path, _, query = target.partition("?")
            delivered = False
            response_status = 500
            response_headers = []
            response_body = []

            async def receive():
                nonlocal delivered
                if not delivered:
                    delivered = True
                    return {"type": "http.request", "body": body, "more_body": False}
                return {"type": "http.disconnect"}

            async def send(message):
                nonlocal response_status, response_headers
                if message["type"] == "http.response.start":
                    response_status = message["status"]
                    response_headers = list(message.get("headers", []))
                elif message["type"] == "http.response.body":
                    response_body.append(message.get("body", b""))

            await app({
                "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
                "method": method, "scheme": "http", "path": path,
                "raw_path": path.encode("ascii"), "query_string": query.encode("ascii"),
                "headers": headers, "client": writer.get_extra_info("peername"),
                "server": (host, port), "root_path": "",
            }, receive, send)
            payload = b"".join(response_body)
            filtered = [
                (name, value) for name, value in response_headers
                if name.lower() not in {b"content-length", b"connection"}
            ]
            filtered.extend([
                (b"content-length", str(len(payload)).encode("ascii")),
                (b"connection", b"close"),
            ])
            status_line = f"HTTP/1.1 {response_status} response\r\n".encode("ascii")
            header_bytes = b"".join(
                name + b": " + value + b"\r\n" for name, value in filtered
            )
            writer.write(status_line + header_bytes + b"\r\n" + payload)
            await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()

    server = await asyncio.start_server(handle, host, port)
    async with server:
        await server.serve_forever()


def _advance_service(dsn: str, replay_id: UUID, target: int, stage_size: int) -> None:
    """Resumable one-ordinal service playback with production transactions."""
    import api.services.case_queries as case_queries

    if stage_size < 1:
        raise ValueError("stage size must be positive")
    service = case_queries.CaseQueryService(dsn)
    start = service.get_replay(replay_id)["playback_cursor"]
    if target < start:
        raise ValueError("target precedes the durable cursor")
    connection = connect(dsn)

    class BorrowedConnection:
        def __enter__(self):
            return connection

        def __exit__(self, _type, _value, _traceback):
            return False

    original_connect = case_queries.connect
    case_queries.connect = lambda _dsn: BorrowedConnection()
    try:
        print(f"playback_start={start} target={target}", flush=True)
        for cursor in range(start, target):
            result = service.advance(replay_id, cursor, cursor + 1)
            if result["playback_cursor"] != cursor + 1:
                raise RuntimeError("advance acknowledgement did not match target")
            if (cursor + 1) % stage_size == 0 or cursor + 1 == target:
                print(f"playback_checkpoint={cursor + 1}", flush=True)
    finally:
        case_queries.connect = original_connect
        connection.close()


@unittest.skipUnless(DSN, "set REVIEWBOUND_P3_T9_TEST_DATABASE_URL")
class Phase3IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        apply_migrations(DSN)

    def setUp(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute("TRUNCATE replay_runs CASCADE")
        self.queries = []
        self.app = create_app(DSN, query_observer=self.queries.append)
        self.seed = self._seed()

    def _seed(self):
        key = "p3-t9-synthetic-smoke"
        events = []
        for offset in range(200):
            relative_day = 102 + offset // 100
            within_day = offset % 100
            events.append(ReplayEvent(
                transaction_id=5001 + offset,
                transaction_dt=relative_day * 86400 + within_day,
                relative_day=relative_day,
                permitted_facts={
                    "TransactionAmt": float(within_day + 1), "ProductCD": "W",
                    "card1": "1000", "card2": None, "card3": None,
                    "card4": None, "card5": None, "card6": None,
                    "addr1": "10", "addr2": None,
                    "P_emaildomain": "example.test", "R_emaildomain": None,
                },
                missing_fields=(
                    "card2", "card3", "card4", "card5", "card6", "addr2",
                    "R_emaildomain",
                ),
                features={}, outcome=int(within_day % 10 == 0), ordinal=offset + 1,
                risk_score=0.99 if within_day == 0 else 0.1,
            ))
        selections = [
            Selection(
                5001, 102 * 86400, 0.99, 102, 1, POLICY_VERSION,
                Decimal("0.01"), "day 102 synthetic selection",
            ),
            Selection(
                5101, 103 * 86400, 0.99, 103, 1, POLICY_VERSION,
                Decimal("0.01"), "day 103 synthetic selection",
            ),
        ]
        provenance = Provenance(
            "a" * 64, "b" * 64, "feature-v1", "c" * 64,
            "preprocessor-v1", "d" * 64, "model-v1", "e" * 64, "f" * 64,
        )
        replay = persist_snapshot(
            DSN,
            ReplayDeclaration(key, "smoke", 102, 103, 2, 200, 200),
            "source-run-v1", events, selections, provenance,
        )
        return {
            "replay_id": replay.replay_id,
            "day_102_case": stable_uuid("recommendation", key, 5001),
            "day_103_case": stable_uuid("recommendation", key, 5101),
        }

    def _advance(self, start, stop, app=None):
        app = app or self.app
        replay_id = self.seed["replay_id"]
        for cursor in range(start, stop):
            status, body = request(
                app, "POST", f"/replays/{replay_id}/advance",
                payload={"expected_cursor": cursor, "target_cursor": cursor + 1},
            )
            self.assertEqual(200, status, body)

    def test_complete_durable_workflow_and_release_boundary(self):
        replay_id = self.seed["replay_id"]
        first_case = self.seed["day_102_case"]
        second_case = self.seed["day_103_case"]

        status, replay = request(
            self.app, "POST", "/replays", payload={"replay_id": str(replay_id)}
        )
        self.assertEqual((200, True, 0, "active"), (
            status, replay["intake_sealed"], replay["playback_cursor"],
            replay["replay_state"],
        ))
        status, active_release = request(
            self.app, "GET", f"/replays/{replay_id}/missed-cases"
        )
        self.assertEqual(409, status)
        assert_ordinary_label_free(self, active_release)
        status, premature = request(
            self.app, "POST", f"/replays/{replay_id}/complete",
            payload={"confirm_end_active_review": True},
        )
        self.assertEqual(409, status)
        assert_ordinary_label_free(self, premature)
        self.assertNotIn(
            "restricted_transaction_outcomes", "\n".join(self.queries).lower()
        )

        self._advance(0, 1)
        duplicate = request(
            self.app, "POST", f"/replays/{replay_id}/advance",
            payload={"expected_cursor": 0, "target_cursor": 1},
        )
        self.assertEqual((200, 1), (duplicate[0], duplicate[1]["playback_cursor"]))
        self._advance(1, 100)

        before_reads = request(
            self.app, "POST", "/replays", payload={"replay_id": str(replay_id)}
        )[1]["playback_cursor"]
        status, cases = request(
            self.app, "GET", "/cases", query={"replay_id": str(replay_id)}
        )
        self.assertEqual((200, 1, str(first_case)), (
            status, cases["total"], cases["items"][0]["recommendation_id"],
        ))
        self.assertEqual(404, request(
            self.app, "GET", f"/cases/{second_case}",
            query={"replay_id": str(replay_id)},
        )[0])
        status, case = request(
            self.app, "GET", f"/cases/{first_case}",
            query={"replay_id": str(replay_id)},
        )
        self.assertEqual(200, status)
        assert_ordinary_label_free(self, case)
        after_reads = request(
            self.app, "POST", "/replays", payload={"replay_id": str(replay_id)}
        )[1]["playback_cursor"]
        self.assertEqual((100, 100), (before_reads, after_reads))

        self.queries.clear()
        status, direct_reveal = request(
            self.app, "POST", f"/cases/{first_case}/reveal",
            payload={"replay_id": str(replay_id)},
            headers={"Idempotency-Key": "p3-t9-direct-reveal"},
        )
        self.assertEqual(409, status)
        assert_ordinary_label_free(self, direct_reveal)
        self.assertNotIn(
            "restricted_transaction_outcomes", "\n".join(self.queries).lower()
        )

        decision_payload = {
            "replay_id": str(replay_id), "action": "investigate",
            "reason": "Synthetic P3-T9 integration review",
        }
        decision_headers = {"Idempotency-Key": "p3-t9-decision"}
        status, decision = request(
            self.app, "POST", f"/cases/{first_case}/decisions",
            payload=decision_payload, headers=decision_headers,
        )
        self.assertEqual(200, status, decision)
        reveal_payload = {"replay_id": str(replay_id)}
        reveal_headers = {"Idempotency-Key": "p3-t9-reveal"}
        status, reveal = request(
            self.app, "POST", f"/cases/{first_case}/reveal",
            payload=reveal_payload, headers=reveal_headers,
        )
        self.assertEqual((200, 1), (status, reveal["historical_outcome"]))

        recreated = create_app(DSN)
        recovered_replay = request(
            recreated, "POST", "/replays", payload={"replay_id": str(replay_id)}
        )
        recovered_workflow = request(
            recreated, "GET", f"/cases/{first_case}/workflow-state",
            query={"replay_id": str(replay_id)},
        )
        recovered_outcome = request(
            recreated, "GET", f"/cases/{first_case}/revealed-outcome",
            query={"replay_id": str(replay_id)},
        )
        self.assertEqual((200, 100), (
            recovered_replay[0], recovered_replay[1]["playback_cursor"],
        ))
        self.assertEqual((200, decision["decision_id"]), (
            recovered_workflow[0], recovered_workflow[1]["decision"]["decision_id"],
        ))
        self.assertEqual((200, reveal["reveal_id"], 1), (
            recovered_outcome[0], recovered_outcome[1]["reveal_id"],
            recovered_outcome[1]["historical_outcome"],
        ))

        self._advance(100, 200, recreated)
        status, completed = request(
            recreated, "POST", f"/replays/{replay_id}/complete",
            payload={"confirm_end_active_review": True},
        )
        self.assertEqual((200, "completed", 200), (
            status, completed["replay_state"], completed["playback_cursor"],
        ))
        status, released = request(
            recreated, "GET", f"/replays/{replay_id}/missed-cases",
            query={"limit": 100, "offset": 0},
        )
        self.assertEqual(200, status, released)
        self.assertEqual(18, released["total"])
        self.assertEqual(18, released["reconciliation"]["missed_positive_rows"])
        self.assertEqual(2, released["reconciliation"]["selected_rows"])
        self.assertEqual(1, released["reconciliation"]["decided_selected_rows"])
        self.assertEqual(1, released["reconciliation"]["undecided_selected_rows"])
        self.assertNotIn("selected_positive_rows", released["reconciliation"])
        self.assertNotIn("total_positive_rows", released["reconciliation"])
        self.assertTrue(all(item["historical_outcome"] == 1 for item in released["items"]))
        self.assertTrue(
            {5001, 5101}.isdisjoint(
                {item["transaction_id"] for item in released["items"]}
            )
        )

        restarted = create_app(DSN)
        status, durable = request(
            restarted, "POST", "/replays", payload={"replay_id": str(replay_id)}
        )
        self.assertEqual((200, "completed", 200), (
            status, durable["replay_state"], durable["playback_cursor"],
        ))
        self.assertEqual(409, request(
            restarted, "POST", f"/replays/{replay_id}/advance",
            payload={"expected_cursor": 199, "target_cursor": 200},
        )[0])
        self.assertEqual(409, request(
            restarted, "POST", f"/cases/{first_case}/decisions",
            payload=decision_payload, headers=decision_headers,
        )[0])
        self.assertEqual(409, request(
            restarted, "POST", f"/cases/{first_case}/reveal",
            payload=reveal_payload, headers=reveal_headers,
        )[0])

        status, openapi = request(restarted, "GET", "/openapi.json")
        self.assertEqual(200, status)
        for schema_name in (
            "ReplayReference", "ReplayResponse", "PermittedFacts", "Provenance",
            "EventResponse", "EventPage", "CaseResponse", "CasePage",
            "DecisionRequest", "DecisionResponse", "RevealRequest",
        ):
            assert_ordinary_label_free(
                self, openapi["components"]["schemas"][schema_name]
            )

        with connect(DSN) as connection:
            audit_counts = dict(connection.execute("""
                SELECT event_type,count(*) FROM audit_events
                 WHERE replay_id=%s
                 GROUP BY event_type
            """, (replay_id,)).fetchall())
            mutation_audits = connection.execute("""
                SELECT event_type,payload FROM audit_events
                 WHERE replay_id=%s
                   AND event_type IN ('decision_saved','outcome_revealed')
                 ORDER BY audit_event_id
            """, (replay_id,)).fetchall()
        self.assertEqual(1, audit_counts["decision_saved"])
        self.assertEqual(1, audit_counts["outcome_revealed"])
        self.assertEqual(1, audit_counts["replay_completed"])
        required_provenance = {
            "replay_id", "recommendation_id", "transaction_id", "score_id",
            "source_hash", "feature_version", "feature_hash",
            "preprocessor_version", "preprocessor_hash", "model_version",
            "model_hash", "policy_version", "policy_hash",
        }
        self.assertEqual(
            ["decision_saved", "outcome_revealed"],
            [row[0] for row in mutation_audits],
        )
        for _, payload in mutation_audits:
            self.assertTrue(required_provenance <= set(payload))


if __name__ == "__main__":
    if len(sys.argv) == 5 and sys.argv[1] == "serve":
        asyncio.run(_serve_asgi(sys.argv[2], sys.argv[3], int(sys.argv[4])))
    elif len(sys.argv) == 6 and sys.argv[1] == "advance":
        _advance_service(
            sys.argv[2], UUID(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
        )
    else:
        unittest.main()
