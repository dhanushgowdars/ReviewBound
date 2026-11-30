from __future__ import annotations

import asyncio
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
import json
import os
from threading import Event
from urllib.parse import urlencode
from uuid import UUID, uuid4
import unittest

from api.db import apply_migrations, connect
from api.main import create_app
from api.repositories.replay import persist_snapshot, stable_uuid
from api.services.case_workflow import CaseWorkflow
from core.review_policy import POLICY_VERSION, Selection
from pipeline.prepare_replay import Provenance, ReplayDeclaration, ReplayEvent


DSN = os.environ.get("REVIEWBOUND_P3_T4_TEST_DATABASE_URL")
FORBIDDEN = {"historical_outcome", "outcome", "isfraud", "label", "found", "missed"}


def _request(
    app, method, path, *, query=None, payload=None, raw_body=None, headers=None,
):
    async def invoke():
        if payload is not None and raw_body is not None:
            raise ValueError("payload and raw_body are mutually exclusive")
        body = (
            raw_body if raw_body is not None
            else b"" if payload is None
            else json.dumps(payload).encode("utf-8")
        )
        sent = []
        delivered = False

        async def receive():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": body, "more_body": False}
            return {"type": "http.disconnect"}

        async def send(message):
            sent.append(message)

        raw_headers = [(b"host", b"testserver")]
        if payload is not None or raw_body is not None:
            raw_headers.append((b"content-type", b"application/json"))
        raw_headers.extend(
            (name.lower().encode("ascii"), value.encode("utf-8"))
            for name, value in (headers or {}).items()
        )
        try:
            await app({
                "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
                "method": method, "scheme": "http", "path": path,
                "raw_path": path.encode("ascii"),
                "query_string": urlencode(query or {}).encode("ascii"),
                "headers": raw_headers, "client": ("127.0.0.1", 12345),
                "server": ("testserver", 80), "root_path": "",
            }, receive, send)
        except Exception:
            if not any(item["type"] == "http.response.start" for item in sent):
                raise
        status = next(item["status"] for item in sent if item["type"] == "http.response.start")
        response = b"".join(
            item.get("body", b"") for item in sent if item["type"] == "http.response.body"
        )
        return status, json.loads(response or b"null")

    return asyncio.run(invoke())


def _forbidden_absent(test, value):
    if isinstance(value, dict):
        for key, nested in value.items():
            test.assertNotIn(str(key).lower(), FORBIDDEN)
            _forbidden_absent(test, nested)
    elif isinstance(value, list):
        for nested in value:
            _forbidden_absent(test, nested)


@unittest.skipUnless(DSN, "set REVIEWBOUND_P3_T4_TEST_DATABASE_URL")
class DecisionRevealApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        apply_migrations(DSN)

    def setUp(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute("TRUNCATE replay_runs CASCADE")
        self.primary = self._seed("workflow-primary")
        self.other = self._seed("workflow-other")
        self.app = self._app()
        self._advance_to(self.app, self.primary["replay_id"], 100)

    def _app(self, *, observer=None, hook=None):
        app = create_app(DSN)
        app.state.case_workflow = CaseWorkflow(
            DSN, query_observer=observer, mutation_hook=hook
        )
        return app

    def _seed(self, key):
        declaration = ReplayDeclaration(key, "smoke", 102, 103, 2, 200, 200)
        events = []
        for offset in range(200):
            day = 102 + offset // 100
            within_day = offset % 100
            transaction_id = 1001 + offset
            outcome = offset % 2
            events.append(ReplayEvent(
                transaction_id, day * 86400 + within_day, day,
                {"TransactionAmt": float(within_day + 1), "ProductCD": "W",
                 "card1": "1000", "card2": None, "card3": None, "card4": None,
                 "card5": None, "card6": None, "addr1": "10", "addr2": None,
                 "P_emaildomain": "example.test", "R_emaildomain": None},
                ("card2", "card3", "card4", "card5", "card6", "addr2",
                 "R_emaildomain"), {}, outcome, offset + 1, 0.9 - offset / 1000,
            ))
        selections = [
            Selection(1001, 102 * 86400, 0.9, 102, 1, POLICY_VERSION,
                      Decimal("0.01"), "synthetic day 102 first"),
            Selection(1002, 102 * 86400 + 1, 0.899, 102, 2, POLICY_VERSION,
                      Decimal("0.01"), "synthetic day 102 second"),
            Selection(1101, 103 * 86400, 0.8, 103, 1, POLICY_VERSION,
                      Decimal("0.01"), "synthetic day 103 future"),
        ]
        provenance = Provenance(
            "a" * 64, "b" * 64, "feature-v1", "c" * 64,
            "preprocessor-v1", "d" * 64, "model-v1", "e" * 64, "f" * 64,
        )
        persisted = persist_snapshot(
            DSN, declaration, "source-run-v1", events, selections, provenance
        )
        return {
            "replay_id": persisted.replay_id,
            "case_1": stable_uuid("recommendation", key, 1001),
            "case_2": stable_uuid("recommendation", key, 1002),
            "future_case": stable_uuid("recommendation", key, 1101),
        }

    def _advance_to(self, app, replay_id, target):
        current = _request(
            app, "POST", "/replays", payload={"replay_id": str(replay_id)}
        )[1]["playback_cursor"]
        for cursor in range(current, target):
            status, _ = _request(
                app, "POST", f"/replays/{replay_id}/advance",
                payload={"expected_cursor": cursor, "target_cursor": cursor + 1},
            )
            self.assertEqual(200, status)

    @staticmethod
    def _headers(key):
        return {"Idempotency-Key": key}

    def _decision(self, app=None, *, case=None, replay=None, key="decision-key", action="investigate",
                  reason=" review   this case "):
        app = app or self.app
        return _request(
            app, "POST", f"/cases/{case or self.primary['case_1']}/decisions",
            payload={"replay_id": str(replay or self.primary["replay_id"]),
                     "action": action, "reason": reason},
            headers=self._headers(key),
        )

    def _reveal(self, app=None, *, case=None, replay=None, key="reveal-key"):
        app = app or self.app
        return _request(
            app, "POST", f"/cases/{case or self.primary['case_1']}/reveal",
            payload={"replay_id": str(replay or self.primary["replay_id"])},
            headers=self._headers(key),
        )

    def _workflow_state(self, app=None, *, case=None, replay=None):
        return _request(
            app or self.app, "GET",
            f"/cases/{case or self.primary['case_1']}/workflow-state",
            query={"replay_id": str(replay or self.primary["replay_id"])},
        )

    def _revealed_outcome(self, app=None, *, case=None, replay=None):
        return _request(
            app or self.app, "GET",
            f"/cases/{case or self.primary['case_1']}/revealed-outcome",
            query={"replay_id": str(replay or self.primary["replay_id"])},
        )

    def test_recovery_reads_are_gated_outcome_safe_and_write_free(self):
        queries = []
        observed = self._app(observer=queries.append)
        status, state = self._workflow_state(observed)
        self.assertEqual(200, status)
        self.assertEqual({"decision": None, "reveal": None}, {
            "decision": state["decision"], "reveal": state["reveal"],
        })
        _forbidden_absent(self, state)
        self.assertNotIn("restricted_transaction_outcomes", "\n".join(queries).lower())

        queries.clear()
        status, body = self._revealed_outcome(observed)
        self.assertEqual(409, status)
        _forbidden_absent(self, body)
        self.assertNotIn("restricted_transaction_outcomes", "\n".join(queries).lower())

        decision_status, decision = self._decision()
        self.assertEqual(200, decision_status)
        queries.clear()
        status, state = self._workflow_state(observed)
        self.assertEqual(200, status)
        self.assertEqual(decision, state["decision"])
        self.assertIsNone(state["reveal"])
        _forbidden_absent(self, state)
        self.assertNotIn("restricted_transaction_outcomes", "\n".join(queries).lower())

        queries.clear()
        self.assertEqual(409, self._revealed_outcome(observed)[0])
        self.assertNotIn("restricted_transaction_outcomes", "\n".join(queries).lower())
        reveal_status, reveal = self._reveal()
        self.assertEqual(200, reveal_status)

        with connect(DSN) as connection:
            before = connection.execute(
                """SELECT (SELECT count(*) FROM analyst_decisions),
                          (SELECT count(*) FROM outcome_reveals),
                          (SELECT count(*) FROM audit_events
                            WHERE event_type IN ('decision_saved','outcome_revealed'))"""
            ).fetchone()
        queries.clear()
        status, recovered = self._workflow_state(observed)
        self.assertEqual(200, status)
        self.assertEqual(decision, recovered["decision"])
        self.assertEqual(reveal["reveal_id"], recovered["reveal"]["reveal_id"])
        self.assertNotIn("historical_outcome", recovered["reveal"])
        _forbidden_absent(self, recovered)
        self.assertNotIn("restricted_transaction_outcomes", "\n".join(queries).lower())

        status, recovered_outcome = self._revealed_outcome(observed)
        self.assertEqual(200, status)
        self.assertEqual(reveal, recovered_outcome)
        with connect(DSN) as connection:
            after = connection.execute(
                """SELECT (SELECT count(*) FROM analyst_decisions),
                          (SELECT count(*) FROM outcome_reveals),
                          (SELECT count(*) FROM audit_events
                            WHERE event_type IN ('decision_saved','outcome_revealed'))"""
            ).fetchone()
        self.assertEqual(before, after)

        openapi = self.app.openapi()
        self.assertIn(
            "/cases/{recommendation_id}/workflow-state", openapi["paths"]
        )
        self.assertIn(
            "/cases/{recommendation_id}/revealed-outcome", openapi["paths"]
        )

    def test_recovery_reads_reject_unknown_cross_replay_and_future_cases(self):
        targets = [
            {"case": uuid4()},
            {"case": self.other["case_1"], "replay": self.primary["replay_id"]},
            {"case": self.primary["future_case"]},
        ]
        for target in targets:
            with self.subTest(target=target):
                status, state = self._workflow_state(**target)
                self.assertIn(status, {404, 409})
                _forbidden_absent(self, state)
                status, outcome = self._revealed_outcome(**target)
                self.assertIn(status, {404, 409})
                _forbidden_absent(self, outcome)

    def test_reveal_gate_validation_visibility_and_nonactive_replay(self):
        queries = []
        observed = self._app(observer=queries.append)
        status, body = self._reveal(observed)
        self.assertEqual(409, status)
        _forbidden_absent(self, body)
        self.assertNotIn("restricted_transaction_outcomes", "\n".join(queries).lower())

        self.assertEqual(422, self._decision(action="approve")[0])
        self.assertEqual(422, self._decision(reason=" \t\n ")[0])
        self.assertEqual(422, _request(
            self.app, "POST", f"/cases/{self.primary['case_1']}/decisions",
            payload={"replay_id": str(self.primary["replay_id"]),
                     "action": "dismiss", "reason": "valid"},
        )[0])
        self.assertEqual(422, self._decision(key="   ")[0])
        self.assertIn(self._decision(case=uuid4())[0], {404, 409})
        self.assertIn(self._decision(
            case=self.other["case_1"], replay=self.primary["replay_id"]
        )[0], {404, 409})
        self.assertIn(self._decision(case=self.primary["future_case"])[0], {404, 409})

        self._advance_to(self.app, self.primary["replay_id"], 200)
        with connect(DSN) as connection:
            with connection.transaction():
                connection.execute(
                    "UPDATE replay_runs SET replay_state='completed' WHERE replay_id=%s",
                    (self.primary["replay_id"],),
                )
        self.assertEqual(409, self._decision()[0])
        self.assertEqual(409, self._reveal()[0])

    def test_decision_idempotency_conflicts_audit_and_restart(self):
        status, decision = self._decision()
        self.assertEqual(200, status)
        self.assertEqual("review this case", decision["reason"])
        self.assertEqual((status, decision), self._decision())
        self.assertEqual(409, self._decision(action="dismiss")[0])
        self.assertEqual(409, self._decision(case=self.primary["case_2"])[0])
        self.assertEqual(409, self._decision(key="second-decision-key")[0])
        with connect(DSN) as connection:
            counts = connection.execute(
                """SELECT (SELECT count(*) FROM analyst_decisions),
                          (SELECT count(*) FROM audit_events WHERE event_type='decision_saved')"""
            ).fetchone()
        self.assertEqual((1, 1), counts)
        recreated = self._app()
        self.assertEqual((status, decision), self._decision(recreated))

    def test_raw_request_bytes_define_decision_and_reveal_idempotency(self):
        replay_id = str(self.primary["replay_id"])
        case_1 = self.primary["case_1"]
        first_decision = (
            f'{{"replay_id":"{replay_id}","action":"investigate",'
            '"reason":" review   this case "}'
        ).encode("utf-8")
        status, decision = _request(
            self.app, "POST", f"/cases/{case_1}/decisions",
            raw_body=first_decision, headers=self._headers("raw-decision"),
        )
        self.assertEqual(200, status)
        self.assertEqual("review this case", decision["reason"])
        self.assertEqual((status, decision), _request(
            self.app, "POST", f"/cases/{case_1}/decisions",
            raw_body=first_decision, headers=self._headers("raw-decision"),
        ))
        whitespace_variant = first_decision.replace(
            b' review   this case ', b'review this case'
        )
        self.assertEqual(409, _request(
            self.app, "POST", f"/cases/{case_1}/decisions",
            raw_body=whitespace_variant, headers=self._headers("raw-decision"),
        )[0])

        case_2 = self.primary["case_2"]
        ordered = (
            f'{{"replay_id":"{replay_id}","action":"dismiss",'
            '"reason":"not suspicious"}'
        ).encode("utf-8")
        reordered = (
            f'{{"reason":"not suspicious","action":"dismiss",'
            f'"replay_id":"{replay_id}"}}'
        ).encode("utf-8")
        self.assertEqual(200, _request(
            self.app, "POST", f"/cases/{case_2}/decisions",
            raw_body=ordered, headers=self._headers("json-bytes"),
        )[0])
        self.assertEqual(409, _request(
            self.app, "POST", f"/cases/{case_2}/decisions",
            raw_body=reordered, headers=self._headers("json-bytes"),
        )[0])

        reveal_body = f'{{"replay_id":"{replay_id}"}}'.encode("utf-8")
        status, reveal = _request(
            self.app, "POST", f"/cases/{case_1}/reveal", raw_body=reveal_body,
            headers=self._headers("raw-reveal"),
        )
        self.assertEqual(200, status)
        self.assertEqual((status, reveal), _request(
            self.app, "POST", f"/cases/{case_1}/reveal", raw_body=reveal_body,
            headers=self._headers("raw-reveal"),
        ))
        self.assertEqual(409, _request(
            self.app, "POST", f"/cases/{case_1}/reveal",
            raw_body=f'{{ "replay_id": "{replay_id}" }}'.encode("utf-8"),
            headers=self._headers("raw-reveal"),
        )[0])

        with connect(DSN) as connection:
            counts = connection.execute(
                """SELECT (SELECT count(*) FROM analyst_decisions),
                          (SELECT count(*) FROM outcome_reveals),
                          (SELECT count(*) FROM audit_events
                            WHERE event_type='decision_saved'),
                          (SELECT count(*) FROM audit_events
                            WHERE event_type='outcome_revealed'),
                          (SELECT count(*) FROM idempotency_requests)"""
            ).fetchone()
            saved = connection.execute(
                """SELECT action, reason FROM analyst_decisions
                    WHERE replay_id=%s ORDER BY action""",
                (self.primary["replay_id"],),
            ).fetchall()
        self.assertEqual((2, 1, 2, 1, 3), counts)
        self.assertEqual(
            [("dismiss", "not suspicious"), ("investigate", "review this case")],
            saved,
        )

    def test_concurrent_decisions_have_one_winner_and_one_audit(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            identical = list(pool.map(lambda _: self._decision(), range(2)))
        self.assertEqual([200, 200], sorted(item[0] for item in identical))
        with connect(DSN) as connection:
            self.assertEqual((1, 1), connection.execute(
                """SELECT (SELECT count(*) FROM analyst_decisions),
                          (SELECT count(*) FROM audit_events WHERE event_type='decision_saved')"""
            ).fetchone())

        with connect(DSN, autocommit=True) as connection:
            connection.execute("TRUNCATE replay_runs CASCADE")
        self.primary = self._seed("workflow-primary")
        self.app = self._app()
        self._advance_to(self.app, self.primary["replay_id"], 100)
        with ThreadPoolExecutor(max_workers=2) as pool:
            competing = [
                pool.submit(self._decision, key="key-a", action="dismiss"),
                pool.submit(self._decision, key="key-b", action="escalate"),
            ]
            results = [future.result() for future in competing]
        self.assertEqual([200, 409], sorted(item[0] for item in results))
        with connect(DSN) as connection:
            self.assertEqual((1, 1), connection.execute(
                """SELECT (SELECT count(*) FROM analyst_decisions),
                          (SELECT count(*) FROM audit_events WHERE event_type='decision_saved')"""
            ).fetchone())

    def test_reveal_retry_concurrency_rollback_restart_and_outcome_immutability(self):
        self.assertEqual(200, self._decision()[0])
        with connect(DSN) as connection:
            original = connection.execute(
                """SELECT historical_outcome FROM restricted_transaction_outcomes
                    WHERE replay_id=%s AND transaction_id=1001""",
                (self.primary["replay_id"],),
            ).fetchone()[0]

        def fail(stage):
            if stage == "after_reveal":
                raise RuntimeError("internal outcome detail")

        failed = self._app(hook=fail)
        status, body = self._reveal(failed, key="retryable-reveal")
        self.assertEqual(503, status)
        _forbidden_absent(self, body)
        with connect(DSN) as connection:
            self.assertEqual((0, 0), connection.execute(
                """SELECT (SELECT count(*) FROM outcome_reveals),
                          (SELECT count(*) FROM audit_events WHERE event_type='outcome_revealed')"""
            ).fetchone())

        with ThreadPoolExecutor(max_workers=2) as pool:
            first_reveals = list(pool.map(
                lambda key: self._reveal(key=key),
                ("retryable-reveal", "concurrent-first-reveal"),
            ))
        self.assertEqual([200, 200], sorted(item[0] for item in first_reveals))
        self.assertEqual(first_reveals[0][1], first_reveals[1][1])
        status, revealed = first_reveals[0]
        self.assertEqual(original, revealed["historical_outcome"])
        self.assertEqual((status, revealed), self._reveal(key="retryable-reveal"))
        self.assertEqual((status, revealed), self._reveal(key="another-reveal-key"))
        self.assertEqual(409, self._reveal(
            case=self.primary["case_2"], key="retryable-reveal"
        )[0])
        with ThreadPoolExecutor(max_workers=2) as pool:
            repeated = list(pool.map(
                lambda key: self._reveal(key=key), ("concurrent-a", "concurrent-b")
            ))
        self.assertEqual([200, 200], sorted(item[0] for item in repeated))
        with connect(DSN) as connection:
            self.assertEqual((1, 1, original), connection.execute(
                """SELECT (SELECT count(*) FROM outcome_reveals),
                          (SELECT count(*) FROM audit_events WHERE event_type='outcome_revealed'),
                          (SELECT historical_outcome FROM restricted_transaction_outcomes
                            WHERE replay_id=%s AND transaction_id=1001)""",
                (self.primary["replay_id"],),
            ).fetchone())
            idempotency_payloads = connection.execute(
                """SELECT response_payload FROM idempotency_requests
                    WHERE operation='reveal'"""
            ).fetchall()
        self.assertTrue(all(
            "historical_outcome" not in payload for payload, in idempotency_payloads
        ))
        recreated = self._app()
        self.assertEqual((status, revealed), self._reveal(recreated, key="retryable-reveal"))
        ordinary = _request(
            recreated, "GET", f"/cases/{self.primary['case_1']}",
            query={"replay_id": str(self.primary["replay_id"])},
        )[1]
        _forbidden_absent(self, ordinary)

    def test_reveal_cannot_observe_rolled_back_uncommitted_decision(self):
        decision_inserted = Event()
        release = Event()
        reveal_started = Event()
        reveal_queries = []

        def decision_hook(stage):
            if stage == "after_decision":
                decision_inserted.set()
                self.assertTrue(release.wait(5))
                raise RuntimeError("rollback decision")

        def reveal_observer(sql):
            reveal_queries.append(sql)
            if "FOR UPDATE" in sql and "replay_runs" in sql:
                reveal_started.set()

        decision_app = self._app(hook=decision_hook)
        reveal_app = self._app(observer=reveal_observer)
        with ThreadPoolExecutor(max_workers=2) as pool:
            decision_future = pool.submit(self._decision, decision_app, key="blocked-decision")
            self.assertTrue(decision_inserted.wait(5))
            reveal_future = pool.submit(self._reveal, reveal_app, key="blocked-reveal")
            self.assertTrue(reveal_started.wait(5))
            self.assertFalse(reveal_future.done())
            release.set()
            decision_result = decision_future.result(timeout=5)
            reveal_result = reveal_future.result(timeout=5)
        self.assertEqual(503, decision_result[0])
        self.assertEqual(409, reveal_result[0])
        self.assertNotIn("restricted_transaction_outcomes", "\n".join(reveal_queries).lower())
        with connect(DSN) as connection:
            self.assertEqual((0, 0, 0), connection.execute(
                """SELECT (SELECT count(*) FROM analyst_decisions),
                          (SELECT count(*) FROM outcome_reveals),
                          (SELECT count(*) FROM audit_events
                            WHERE event_type IN ('decision_saved','outcome_revealed'))"""
            ).fetchone())
        self.assertEqual(200, self._decision(key="blocked-decision")[0])
        with connect(DSN) as connection:
            self.assertEqual((1, 1), connection.execute(
                """SELECT (SELECT count(*) FROM analyst_decisions),
                          (SELECT count(*) FROM audit_events WHERE event_type='decision_saved')"""
            ).fetchone())

    def test_audit_chain_has_required_provenance_without_outcome(self):
        self.assertEqual(200, self._decision()[0])
        self.assertEqual(200, self._reveal()[0])
        with connect(DSN) as connection:
            rows = connection.execute(
                """SELECT event_type, recommendation_id, decision_id, reveal_id,
                          payload, recorded_at
                     FROM audit_events
                    WHERE event_type IN ('decision_saved','outcome_revealed')
                    ORDER BY audit_event_id"""
            ).fetchall()
        self.assertEqual(["decision_saved", "outcome_revealed"], [row[0] for row in rows])
        required = {
            "replay_id", "recommendation_id", "transaction_id", "score_id",
            "source_hash", "feature_version", "feature_hash", "preprocessor_version",
            "preprocessor_hash", "model_version", "model_hash", "policy_version",
            "policy_hash",
        }
        self.assertTrue(required <= set(rows[0][4]))
        self.assertTrue({"action", "reason", "decision_id"} <= set(rows[0][4]))
        self.assertTrue(required | {"decision_id", "reveal_id"} <= set(rows[1][4]))
        for row in rows:
            self.assertIsNotNone(row[5])
            _forbidden_absent(self, row[4])


if __name__ == "__main__":
    unittest.main()
