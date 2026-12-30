"""P4-T9 cross-feature gate using only synthetic replay/Test Mode fixtures."""

from __future__ import annotations

import asyncio
from decimal import Decimal
import hashlib
import json
import os
from pathlib import Path
import unittest

from api.config import PolicyLabSettings, TestModeSettings
from api.db import apply_migrations, connect
from api.main import create_app
from api.repositories.replay import persist_snapshot
from api.repositories.test_mode import TestModeRepository
from core.review_policy import POLICY_VERSION, Selection
from pipeline.prepare_replay import Provenance, ReplayDeclaration, ReplayEvent
from private_artifacts import requires_private


DSN = os.environ.get("REVIEWBOUND_P4_T9_TEST_DATABASE_URL")
ROOT = Path(__file__).resolve().parents[1]
ARTIFACT = ROOT / "artifacts/p4_t6_policy_lab/release.json"
RELEASE_ID = "p4-t6-development-validation-v1"
DIGEST = "3d982c3b1886e1c70f190086bf61c910a676f5634af07780da70e90d5538d0d2"
RANKERS = {"historical_amount_rule", "lightgbm_selected_626"}
CAPACITIES = {"0.005": 562, "0.01": 1143, "0.02": 2299, "0.05": 5773}


def configured_release_path() -> Path:
    """Use the verified external bundle when configured; retain the local default."""
    try:
        return PolicyLabSettings.from_environment().release_path
    except RuntimeError:
        return ARTIFACT


def request(app, method, path, *, payload=None):
    async def invoke():
        body = b"" if payload is None else json.dumps(payload).encode()
        messages, delivered = [], False

        async def receive():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": body, "more_body": False}
            return {"type": "http.disconnect"}

        async def send(message):
            messages.append(message)

        await app({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": method, "scheme": "http", "path": path,
            "raw_path": path.encode(), "query_string": b"",
            "headers": [(b"host", b"test"), (b"content-type", b"application/json")],
            "client": ("127.0.0.1", 1), "server": ("test", 80), "root_path": "",
        }, receive, send)
        status = next(x["status"] for x in messages if x["type"] == "http.response.start")
        raw = b"".join(x.get("body", b"") for x in messages if x["type"] == "http.response.body")
        return status, json.loads(raw or b"null")

    return asyncio.run(invoke())


@unittest.skipUnless(DSN, "set REVIEWBOUND_P4_T9_TEST_DATABASE_URL")
class Phase4IntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        apply_migrations(DSN)

    def setUp(self):
        with connect(DSN, autocommit=True) as connection:
            connection.execute("TRUNCATE replay_runs CASCADE")
            connection.execute(
                "TRUNCATE test_mode_receipts, test_mode_entity_states, "
                "test_mode_audit_events, test_mode_note_idempotency, test_mode_notes CASCADE"
            )
        events = [ReplayEvent(
            transaction_id=9001, transaction_dt=102 * 86400, relative_day=102,
            permitted_facts={"TransactionAmt": 10}, missing_fields=(), features={},
            outcome=1, ordinal=1, risk_score=.9,
        )]
        provenance = Provenance(
            "a" * 64, "b" * 64, "feature-v1", "c" * 64,
            "preprocessor-v1", "d" * 64, "model-v1", "e" * 64, "f" * 64,
        )
        self.replay = persist_snapshot(
            DSN, ReplayDeclaration("p4-t9-synthetic", "smoke", 102, 102, 1, 1, 1),
            "p4-t9-source", events,
            [Selection(9001, 102 * 86400, .9, 102, 1, POLICY_VERSION,
                       Decimal("0.01"), "synthetic 1% selection")], provenance,
        )
        self.fixture_settings = TestModeSettings(
            evidence_source="local_fixture", account_fingerprint="9" * 64,
            webhook_secret="p4-t9-local-fixture-secret",
        )
        self.test_mode = TestModeRepository(
            DSN, environment="test", account_fingerprint="9" * 64,
            evidence_source="local_fixture",
        )
        self.test_mode.store_receipt({
            "environment": "test", "evidence_source": "local_fixture",
            "account_fingerprint": "9" * 64, "event_id": "evt_p4_t9_fixture",
            "raw_body_sha256": hashlib.sha256(b"p4-t9").hexdigest(),
            "event_type": "payment.authorized", "order_id": "order_fixture",
            "payment_id": "pay_fixture", "entity_status": "authorized",
            "amount": 100, "currency": "INR", "provider_event_created_at": None,
            "provider_entity_created_at": None,
        })
        self.app = create_app(
            DSN, test_mode_settings=self.fixture_settings,
            policy_lab_settings=PolicyLabSettings(release_path=configured_release_path()),
        )

    def snapshot(self):
        with connect(DSN) as connection:
            tables = (
                "replay_runs", "replay_transactions", "score_records",
                "case_recommendations", "analyst_decisions", "outcome_reveals",
                "audit_events", "test_mode_receipts", "test_mode_notes",
                "test_mode_audit_events",
            )
            counts = {table: connection.execute(
                f"SELECT count(*) FROM {table}"  # fixed internal allowlist
            ).fetchone()[0] for table in tables}
            replay = connection.execute(
                "SELECT playback_cursor,replay_state FROM replay_runs WHERE replay_id=%s",
                (self.replay.replay_id,),
            ).fetchone()
            policy = connection.execute(
                "SELECT policy_name,capacity_share FROM policy_versions WHERE replay_id=%s",
                (self.replay.replay_id,),
            ).fetchall()
        return counts, replay, policy

    @requires_private(configured_release_path())
    def test_release_scenario_and_feature_isolation(self):
        before = self.snapshot()
        status, release = request(self.app, "GET", f"/evaluations/{RELEASE_ID}")
        self.assertEqual(200, status)
        self.assertEqual(DIGEST, release["artifact_digest"])
        self.assertEqual(RANKERS, {item["ranker_id"] for item in release["rankers"]})
        self.assertEqual(CAPACITIES, {
            capacity: next(cell["reviewed"] for cell in release["cells"]
                           if cell["ranker_id"] == "lightgbm_selected_626"
                           and cell["capacity"] == capacity)
            for capacity in CAPACITIES
        })
        for capacity, reviewed in CAPACITIES.items():
            self.assertEqual({reviewed}, {
                cell["reviewed"] for cell in release["cells"]
                if cell["capacity"] == capacity
            })
        serialized = json.dumps(release).lower()
        for forbidden in ("transactionid", "recommendation_id", "selected_ids", "score", "threshold", "final_test", "provider"):
            self.assertNotIn(forbidden, serialized)
        self.assertEqual(404, request(self.app, "GET", "/evaluations/unknown")[0])

        payload = {
            "release_id": RELEASE_ID, "ranker_id": "lightgbm_selected_626",
            "capacity": "0.01", "review_cost": "0.0001",
            "false_positive_friction": "1.2345", "prevention_fraction": "0.425001",
        }
        first = request(self.app, "POST", "/policies/simulate", payload=payload)
        second = request(self.app, "POST", "/policies/simulate", payload=payload)
        self.assertEqual(first, second)
        self.assertEqual(200, first[0])
        scenario = first[1]
        self.assertEqual(payload["review_cost"], scenario["assumptions"]["review_cost"])
        expected = (
            Decimal(scenario["formula_terms"]["prevention_fraction_times_known_found_positive_amount_dataset_usd"])
            - Decimal(scenario["formula_terms"]["review_cost_times_reviews"])
            - Decimal(scenario["formula_terms"]["false_positive_friction_times_unnecessary_reviews"])
        )
        self.assertEqual(expected, Decimal(scenario["estimated_scenario_value_dataset_usd"]))
        self.assertEqual(before, self.snapshot())

        status, evidence = request(self.app, "GET", "/test-mode/events")
        self.assertEqual(200, status)
        self.assertEqual("local_fixture", evidence["items"][0]["evidence_source"])
        evidence_text = json.dumps(evidence).lower()
        for forbidden in ("precision", "recall", "risk_score", "historical_outcome", "capture", "refund", "hold"):
            self.assertNotIn(forbidden, evidence_text)
        self.assertNotIn("test_mode", serialized)
        self.assertEqual(before, self.snapshot())


if __name__ == "__main__":
    unittest.main()
