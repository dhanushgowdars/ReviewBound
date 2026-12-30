from __future__ import annotations

import asyncio
from copy import deepcopy
from decimal import Decimal
import json
from pathlib import Path
from urllib.parse import urlencode
import unittest
from unittest.mock import patch

from api.config import PolicyLabSettings
from api.main import create_app
from api.schemas import PolicyLabScenarioResponse
from api.services.policy_lab import PolicyLabService, PolicyLabUnavailable
from api.services.policy_lab import (
    HISTORICAL_IDENTITY,
    RECONSTRUCTION_ARTIFACT_DIGEST,
    RECONSTRUCTION_IDENTITY,
)
from private_artifacts import requires_private


ROOT = Path(__file__).resolve().parents[1]
ARTIFACT = ROOT / "artifacts/p4_t6_policy_lab/release.json"
RELEASE_ID = "p4-t6-development-validation-v1"


def configured_release_path() -> Path:
    """Use the verified external bundle when configured; retain the local default."""
    try:
        return PolicyLabSettings.from_environment().release_path
    except RuntimeError:
        return ARTIFACT


requires_release = requires_private(configured_release_path())


def request(app, method, path, *, payload=None):
    async def invoke():
        body = b"" if payload is None else json.dumps(payload).encode()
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

        await app({
            "type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
            "method": method, "scheme": "http", "path": path,
            "raw_path": path.encode(), "query_string": urlencode({}).encode(),
            "headers": [(b"host", b"testserver"), (b"content-type", b"application/json")],
            "client": ("127.0.0.1", 1), "server": ("testserver", 80), "root_path": "",
        }, receive, send)
        status = next(item["status"] for item in messages if item["type"] == "http.response.start")
        raw = b"".join(item.get("body", b"") for item in messages if item["type"] == "http.response.body")
        return status, json.loads(raw or b"null")

    return asyncio.run(invoke())


class PolicyLabApiTests(unittest.TestCase):
    def setUp(self):
        self.release_path = configured_release_path()
        settings = PolicyLabSettings(release_path=self.release_path)
        self.app = create_app(policy_lab_settings=settings)

    def tearDown(self):
        pass

    @requires_release
    def test_immutable_release_is_exact_and_deterministic(self):
        expected = json.loads(self.release_path.read_text())
        first = request(self.app, "GET", f"/evaluations/{RELEASE_ID}")
        second = request(self.app, "GET", f"/evaluations/{RELEASE_ID}")
        self.assertEqual((200, expected), first)
        self.assertEqual(first, second)
        self.assertEqual("development_validation_analysis", first[1]["result_kind"])
        self.assertNotIn("TransactionID", json.dumps(first[1]))
        self.assertNotIn("selected_ids", json.dumps(first[1]))

    def test_unknown_and_tampered_release_fail_closed(self):
        self.assertEqual((404, {"detail": "release not found"}), request(self.app, "GET", "/evaluations/unknown"))
        with patch("api.services.policy_lab.RECONSTRUCTION_ARTIFACT_DIGEST", "0" * 64):
            status, body = request(self.app, "GET", f"/evaluations/{RELEASE_ID}")
            self.assertEqual((503, {"detail": "policy lab release unavailable"}), (status, body))
        self.app.state.policy_lab_settings = PolicyLabSettings(release_path=Path("missing-release.json"))
        status, body = request(self.app, "GET", f"/evaluations/{RELEASE_ID}")
        self.assertEqual((503, {"detail": "policy lab release unavailable"}), (status, body))
        self.assertNotIn("missing-release", json.dumps(body))

    def test_historical_and_reconstructed_identity_sets_are_explicit(self):
        self.assertNotEqual(HISTORICAL_IDENTITY["digest"], RECONSTRUCTION_IDENTITY["digest"])
        self.assertNotEqual(
            HISTORICAL_IDENTITY["configuration_sha256"],
            RECONSTRUCTION_IDENTITY["configuration_sha256"],
        )
        self.assertNotEqual(
            HISTORICAL_IDENTITY["preprocessor_sha256"],
            RECONSTRUCTION_IDENTITY["preprocessor_sha256"],
        )
        self.assertEqual(
            RECONSTRUCTION_ARTIFACT_DIGEST,
            RECONSTRUCTION_IDENTITY["digest"],
        )

    @requires_release
    def test_reconstructed_provenance_mutation_fails_closed(self):
        release = json.loads(self.release_path.read_text(encoding="utf-8"))
        release["provenance"]["preprocessor_sha256"] = "0" * 64
        with patch.object(Path, "read_text", return_value=json.dumps(release)):
            with self.assertRaises(PolicyLabUnavailable):
                PolicyLabService(PolicyLabSettings(release_path=ARTIFACT))._load_verified()

    @requires_release
    def test_scenario_arithmetic_exposes_assumptions_and_terms(self):
        payload = {
            "release_id": RELEASE_ID, "ranker_id": "lightgbm_selected_626", "capacity": "0.01",
            "review_cost": "2.00", "false_positive_friction": "3.00", "prevention_fraction": "0.5",
        }
        status, body = request(self.app, "POST", "/policies/simulate", payload=payload)
        self.assertEqual(200, status, body)
        self.assertEqual("49087.030", body["estimated_scenario_value_dataset_usd"])
        self.assertEqual(payload["review_cost"], body["assumptions"]["review_cost"])
        self.assertEqual("53176.030", body["formula_terms"]["prevention_fraction_times_known_found_positive_amount_dataset_usd"])
        self.assertEqual("2286.00", body["formula_terms"]["review_cost_times_reviews"])
        self.assertEqual("1803.00", body["formula_terms"]["false_positive_friction_times_unnecessary_reviews"])
        self.assertEqual("complete", body["estimate_status"])
        self.assertEqual("supplied_assumptions_not_observed_savings", body["limitations"]["scenario_basis"])
        self.assertEqual((status, body), request(self.app, "POST", "/policies/simulate", payload=payload))

    def test_schema_rejects_filters_ids_bad_ranges_and_overrides(self):
        base = {
            "release_id": RELEASE_ID, "ranker_id": "historical_amount_rule", "capacity": "0.01",
            "review_cost": "1", "false_positive_friction": "1", "prevention_fraction": "0.5",
        }
        for extra in ({"row_id": 1}, {"date": 102}, {"cohort": {"first_day": 1}}, {"reviewed": 1}):
            status, _ = request(self.app, "POST", "/policies/simulate", payload={**base, **extra})
            self.assertEqual(422, status)
        for key, value in (("review_cost", "-1"), ("false_positive_friction", "-1"), ("prevention_fraction", "1.01")):
            status, _ = request(self.app, "POST", "/policies/simulate", payload={**base, key: value})
            self.assertEqual(422, status)
        for key, value in (("ranker_id", "other"), ("capacity", "0.03")):
            status, _ = request(self.app, "POST", "/policies/simulate", payload={**base, key: value})
            self.assertEqual(422, status)

    @requires_release
    def test_decimal_inputs_are_bounded_ordinary_unsigned_strings(self):
        base = {
            "release_id": RELEASE_ID, "ranker_id": "historical_amount_rule", "capacity": "0.01",
            "review_cost": "1", "false_positive_friction": "1", "prevention_fraction": "0.5",
        }
        invalid_costs = (
            "1e5", "1E5", "1e100000", "10000000", "1000000.0001",
            "0.00000", "+1", "-1", " 1", "1 ", "", ".", ".5", "1.",
            "1..0", "NaN", "Infinity", True, 1, 0.1,
        )
        for value in invalid_costs:
            with self.subTest(value=value):
                self.assertEqual(422, request(
                    self.app, "POST", "/policies/simulate",
                    payload={**base, "review_cost": value},
                )[0])
        for value in ("1e-1", "1E-1", "0.0000001", "+0.5", " 0.5", True, 1, 0.5):
            with self.subTest(prevention=value):
                self.assertEqual(422, request(
                    self.app, "POST", "/policies/simulate",
                    payload={**base, "prevention_fraction": value},
                )[0])
        valid = [
            {**base, "review_cost": "0", "false_positive_friction": "1000000.0000"},
            {**base, "review_cost": "0.0001", "prevention_fraction": "1.000000"},
            {**base, "review_cost": "12.3456", "prevention_fraction": "0.123456"},
        ]
        for payload in valid:
            with self.subTest(payload=payload):
                self.assertEqual(200, request(self.app, "POST", "/policies/simulate", payload=payload)[0])

    @requires_release
    def test_scenario_response_has_recursive_exact_schema(self):
        payload = {
            "release_id": RELEASE_ID, "ranker_id": "lightgbm_selected_626", "capacity": "0.01",
            "review_cost": "2.00", "false_positive_friction": "3.00", "prevention_fraction": "0.5",
        }
        status, body = request(self.app, "POST", "/policies/simulate", payload=payload)
        self.assertEqual(200, status)
        self.assertEqual({
            "release_id", "ranker_id", "capacity", "assumptions", "measured",
            "formula_terms", "estimated_scenario_value_dataset_usd", "estimate_status",
            "scenario_label", "marginal_break_even", "limitations",
        }, set(body))
        self.assertEqual({"review_cost", "false_positive_friction", "prevention_fraction"}, set(body["assumptions"]))
        self.assertEqual({"reviewed", "unnecessary_reviews", "found_positive_amount_coverage"}, set(body["measured"]))
        self.assertEqual({"known_count", "missing_count", "known_amount_sum_dataset_usd"}, set(body["measured"]["found_positive_amount_coverage"]))
        self.assertEqual({
            "prevention_fraction_times_known_found_positive_amount_dataset_usd",
            "review_cost_times_reviews", "false_positive_friction_times_unnecessary_reviews",
        }, set(body["formula_terms"]))
        self.assertEqual({
            "from_capacity", "to_capacity", "incremental_reviews",
            "incremental_unnecessary_reviews", "incremental_assumed_cost_dataset_usd",
            "amount_coverage", "state", "break_even_prevention_fraction",
        }, set(body["marginal_break_even"][0]))
        self.assertEqual({
            "status", "known_amount_sum_dataset_usd", "missing_count", "missing_amount_treatment",
        }, set(body["marginal_break_even"][0]["amount_coverage"]))
        self.assertEqual({
            "scenario_basis", "amount_units", "amount_interpretation",
            "missing_amount_treatment", "inference_boundary",
        }, set(body["limitations"]))
        changed = deepcopy(body)
        changed["measured"]["unexpected"] = "forbidden"
        with self.assertRaisesRegex(ValueError, "extra"):
            PolicyLabScenarioResponse.model_validate(changed)

    @requires_release
    def test_marginal_response_schema_enforces_state_invariants(self):
        payload = {
            "release_id": RELEASE_ID, "ranker_id": "lightgbm_selected_626", "capacity": "0.01",
            "review_cost": "2.00", "false_positive_friction": "3.00", "prevention_fraction": "0.5",
        }
        status, body = request(self.app, "POST", "/policies/simulate", payload=payload)
        self.assertEqual(200, status)

        invalid = []
        changed = deepcopy(body)
        changed["marginal_break_even"][0].update(
            state="incomplete_amount_coverage", break_even_prevention_fraction="0.5",
        )
        changed["marginal_break_even"][0]["amount_coverage"].update(status="incomplete", missing_count=1)
        invalid.append(changed)
        changed = deepcopy(body)
        changed["marginal_break_even"][0].update(
            state="calculated", break_even_prevention_fraction=None,
        )
        invalid.append(changed)
        changed = deepcopy(body)
        changed["marginal_break_even"][0].update(
            state="incomplete_amount_coverage", break_even_prevention_fraction=None,
        )
        changed["marginal_break_even"][0]["amount_coverage"].update(status="complete", missing_count=0)
        invalid.append(changed)
        for candidate in invalid:
            with self.assertRaises(ValueError):
                PolicyLabScenarioResponse.model_validate(candidate)

        valid_states = {
            "calculated": "0.5",
            "no_finite_break_even": None,
            "undefined_indifferent": None,
            "zero_cost_break_even": "0",
            "impossible_above_100_percent": "1.0001",
            "already_non_worse_at_zero_percent": "0",
            "incomplete_amount_coverage": None,
        }
        for state, fraction in valid_states.items():
            candidate = deepcopy(body)
            marginal = candidate["marginal_break_even"][0]
            marginal.update(state=state, break_even_prevention_fraction=fraction)
            marginal["amount_coverage"].update(
                status="incomplete" if state == "incomplete_amount_coverage" else "complete",
                missing_count=1 if state == "incomplete_amount_coverage" else 0,
            )
            with self.subTest(state=state):
                PolicyLabScenarioResponse.model_validate(candidate)

    @requires_release
    def test_incomplete_amount_coverage_is_not_zero_imputed(self):
        service = PolicyLabService(PolicyLabSettings(release_path=self.release_path))
        release = service._load_verified()
        cell = next(x for x in release["cells"] if x["ranker_id"] == "lightgbm_selected_626" and x["capacity"] == "0.01")
        cell["amount_coverage"]["found_positives"]["missing_count"] = 2
        service._load_verified = lambda: deepcopy(release)
        result = service.simulate(
            release_id=RELEASE_ID, ranker_id="lightgbm_selected_626", capacity="0.01",
            review_cost=Decimal(0), friction=Decimal(0), prevention_fraction=Decimal(1),
        )
        self.assertEqual("incomplete_amount_coverage", result["estimate_status"])
        self.assertEqual("106352.06", result["estimated_scenario_value_dataset_usd"])

    @requires_release
    def test_marginal_break_even_states(self):
        service = PolicyLabService(PolicyLabSettings(release_path=self.release_path))
        release = service._load_verified()
        def result(amount, missing, reviews, fp, review_cost, friction):
            fake = deepcopy(release)
            fake["adjacent_capacity_marginals"] = [{
                "ranker_id": "historical_amount_rule", "from_capacity": "0.005", "to_capacity": "0.01",
                "incremental_known_found_positive_amount_dataset_usd": amount,
                "incremental_reviews": reviews, "incremental_tp": 1, "incremental_fp": fp,
                "marginal_precision": 0.1, "incremental_missing_found_positive_amount_count": missing,
            }]
            return service._break_even(fake, "historical_amount_rule", review_cost, friction)[0]
        self.assertEqual("calculated", result("100", 0, 10, 0, Decimal("2"), Decimal("0"))["state"])
        self.assertEqual("no_finite_break_even", result("0", 0, 10, 0, Decimal("2"), Decimal("0"))["state"])
        undefined = result("0", 0, 0, 0, Decimal("2"), Decimal("0"))
        self.assertEqual("undefined_indifferent", undefined["state"])
        self.assertIsNone(undefined["break_even_prevention_fraction"])
        self.assertEqual("zero_cost_break_even", result("100", 0, 10, 0, Decimal("0"), Decimal("0"))["state"])
        self.assertEqual("impossible_above_100_percent", result("1", 0, 10, 0, Decimal("1"), Decimal("0"))["state"])
        self.assertEqual("already_non_worse_at_zero_percent", result("100", 0, 10, 0, Decimal("-1"), Decimal("0"))["state"])
        for amount, review_cost in (("100", Decimal("2")), ("1", Decimal("1")), ("100", Decimal("0"))):
            incomplete = result(amount, 1, 10, 0, review_cost, Decimal("0"))
            self.assertEqual("incomplete_amount_coverage", incomplete["state"])
            self.assertIsNone(incomplete["break_even_prevention_fraction"])
            self.assertEqual({
                "status": "incomplete", "known_amount_sum_dataset_usd": amount,
                "missing_count": 1, "missing_amount_treatment": "not_imputed_as_zero",
            }, incomplete["amount_coverage"])

    @requires_release
    def test_malformed_marginal_missing_counts_fail_closed(self):
        service = PolicyLabService(PolicyLabSettings(release_path=self.release_path))
        release = service._load_verified()
        for value in (-1, True, "1", 1.5):
            fake = deepcopy(release)
            fake["adjacent_capacity_marginals"][0]["incremental_missing_found_positive_amount_count"] = value
            with self.subTest(value=value), self.assertRaises(PolicyLabUnavailable):
                service._break_even(fake, "historical_amount_rule", Decimal(1), Decimal(1))
            with (
                self.subTest(artifact_value=value),
                patch.object(Path, "read_text", return_value=json.dumps(fake)),
                patch("api.services.policy_lab.validate_public_release"),
                self.assertRaises(PolicyLabUnavailable),
            ):
                service._load_verified()
        for value in ("-1", "bad", float("inf"), True):
            fake = deepcopy(release)
            fake["adjacent_capacity_marginals"][0]["incremental_known_found_positive_amount_dataset_usd"] = value
            with self.subTest(amount=value), self.assertRaises(PolicyLabUnavailable):
                service._break_even(fake, "historical_amount_rule", Decimal(1), Decimal(1))

    def test_replay_and_test_mode_routes_are_not_changed_by_policy_api(self):
        self.assertEqual(404, request(self.app, "GET", "/evaluations/other")[0])
        self.assertEqual(503, request(self.app, "GET", "/test-mode/events")[0])


if __name__ == "__main__":
    unittest.main()
