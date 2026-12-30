"""Step 4 of D-028: the Policy Lab chart (T5, FA-27) and review economics (FA-19).

What the Policy Lab already gave before step 4, and the tests that prove it:
  GET /evaluations/{release_id}  the verified D-009 release, fail closed
      test_policy_lab_api (release, tamper, provenance), test_synthetic_demo_database
      test_demo_does_not_leak_into_policy_lab_or_test_mode (public twin with an invented file)
  POST /policies/simulate        the dataset-dollar cost scenario on that release
      test_policy_lab_api (arithmetic, schema, marginal break-even, incomplete coverage)
Both need the release file, which is not committed. Step 4 adds the two answers that were missing:
the chart from a committed file, so it also answers beside the public demo, and the review economics
calculation of core/review_economics.py, read-only, in the lab.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path
import re
import shutil
import tempfile
import unittest

from api.main import create_app
from api.services import policy_lab
from core import research_evidence as evidence
from core import review_economics
from pipeline.build_policy_lab import PUBLIC_NESTED_FIELDS, PROHIBITED_FIELDS
from private_artifacts import requires_private
from test_policy_lab_api import configured_release_path, request

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "docs/results"
CHART = "/policies/budget-comparison"
ECONOMICS = "/policies/review-economics"
ASSUMPTIONS = {"net_loss_per_fraud": {"low": 1000, "high": 2000}, "catch_rate": 0.8, "stoppable_rate": 0.9,
               "review_cost": 40, "good_order_cost": {"low": 5, "high": 20}}
LABELS = {"Historical rule": "historical_amount_rule", "LightGBM 626": "lightgbm_selected_626"}
CAPACITY = {"0.5%": "0.005", "1%": "0.01", "2%": "0.02", "5%": "0.05"}


def d009_table() -> dict[tuple[str, str], dict]:
    """The committed D-009 result table in docs/PHASE_4_POLICY_LAB_RESULTS.md."""
    text = (ROOT / "docs/PHASE_4_POLICY_LAB_RESULTS.md").read_text(encoding="utf-8")
    rows = {}
    number = r"([\d,.]+)"
    pattern = re.compile(
        rf"^\| (Historical rule|LightGBM 626) \| ([\d.]+%) \| {number} \| {number} \| {number} \| "
        rf"{number}% \({number}%–{number}%\) \| {number}% \| {number} \({number}–{number}\) \|$", re.M)
    for match in pattern.finditer(text):
        values = [float(v.replace(",", "")) for v in match.groups()[2:]]
        rows[(LABELS[match.group(1)], CAPACITY[match.group(2)])] = dict(zip(
            ("reviewed", "tp", "fp", "precision", "precision_lower", "precision_upper", "recall",
             "fp1000", "fp1000_lower", "fp1000_upper"), values))
    return rows


def keys(value) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for item in value.values() for k in keys(item)}
    if isinstance(value, list):
        return {k for item in value for k in keys(item)}
    return set()


class PolicyLabChartTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(None)

    def chart(self, app=None):
        status, body = request(app or self.app, "GET", CHART)
        self.assertEqual(200, status, body)
        return body

    def test_every_cell_equals_the_committed_d009_table(self):
        table = d009_table()
        self.assertEqual(8, len(table))
        cells = {(c["ranker_id"], c["capacity"]): c for c in self.chart()["cells"]}
        self.assertEqual(set(table), set(cells))
        for key, row in table.items():
            cell = cells[key]
            with self.subTest(cell=key):
                self.assertEqual((row["reviewed"], row["tp"], row["fp"]), (cell["reviewed"], cell["tp"], cell["fp"]))
                self.assertEqual(cell["reviewed"], cell["tp"] + cell["fp"])
                for name, value in (("precision", cell["precision"]["point"]),
                                    ("precision_lower", cell["precision"]["lower"]),
                                    ("precision_upper", cell["precision"]["upper"]),
                                    ("recall", cell["recall"]["point"])):
                    self.assertEqual(row[name], round(100 * value, 3), name)
                for name, value in (("fp1000", cell["false_positives_per_1000"]["point"]),
                                    ("fp1000_lower", cell["false_positives_per_1000"]["lower"]),
                                    ("fp1000_upper", cell["false_positives_per_1000"]["upper"])):
                    self.assertEqual(row[name], round(value, 3), name)

    def test_every_cell_equals_its_committed_file(self):
        bridge = json.loads((RESULTS / evidence.BRIDGE_RESULT).read_text(encoding="utf-8"))
        source = {"historical_amount_rule": "amount_rule", "lightgbm_selected_626": "a0"}
        for cell in self.chart()["cells"]:
            budget = bridge["budgets"][cell["capacity"]]
            key = source[cell["ranker_id"]]
            self.assertEqual((budget["reviews"], budget["found"][key]), (cell["reviewed"], cell["tp"]))
            for measure in evidence.MEASURES:
                saved = budget["candidates"][key][measure]
                self.assertEqual((saved["point_estimate"], saved["interval"]["lower"], saved["interval"]["upper"]),
                                 tuple(cell[measure][k] for k in ("point", "lower", "upper")))

    def test_its_fixed_values_are_d009s(self):
        chart = self.chart()
        self.assertEqual(policy_lab.EXPECTED_COHORT, chart["cohort"])
        self.assertEqual(["0.005", "0.01", "0.02", "0.05"], chart["capacities"])
        self.assertEqual(policy_lab.EXPECTED_RANKERS,
                         [{k: r[k] for k in ("ranker_id", "implementation", "version")} for r in chart["rankers"]])
        self.assertEqual(("development_validation_analysis", "D-009-choice-A"),
                         (chart["result_kind"], chart["analysis_release_choice"]))
        self.assertIn("Never final performance", chart["never_final_performance"])
        self.assertEqual("historical", chart["evidence_kind"])

    def test_nothing_is_exposed_that_d009_does_not_allow(self):
        chart = self.chart()
        cell_keys = keys(chart["cells"])
        self.assertLessEqual(cell_keys, PUBLIC_NESTED_FIELDS | {"defined_draws"})
        self.assertFalse(keys(chart) & PROHIBITED_FIELDS)
        self.assertEqual({"historical_amount_rule", "lightgbm_selected_626"}, {c["ranker_id"] for c in chart["cells"]})
        text = json.dumps(chart).lower()
        for word in ("n3", "behaviour", "rules_found", "groups", "identity", "dataset_usd", "saving"):
            self.assertNotIn(word, text)
        self.assertEqual("historical_research_baseline", chart["rankers"][1]["status"])

    @requires_private(configured_release_path())
    def test_every_cell_equals_the_verified_release(self):
        """On the owner's computer: the chart and the private D-009 release hold the same figures."""
        from api.config import PolicyLabSettings
        release = policy_lab.PolicyLabService(
            PolicyLabSettings(release_path=configured_release_path())).release(policy_lab.RELEASE_ID)
        cells = {(c["ranker_id"], c["capacity"]): c for c in release["cells"]}
        for cell in self.chart()["cells"]:
            saved = cells[(cell["ranker_id"], cell["capacity"])]
            self.assertEqual((saved["reviewed"], saved["tp"], saved["fp"]), (cell["reviewed"], cell["tp"], cell["fp"]))
            for measure in evidence.MEASURES:
                for bound in ("point", "lower", "upper"):
                    self.assertAlmostEqual(saved[measure][bound], cell[measure][bound], places=12)

    def test_it_answers_beside_the_demo_without_the_private_release(self):
        app = create_app(None)
        app.state.main_is_synthetic = True
        self.assertIsNone(app.state.policy_lab_settings)
        self.assertEqual(8, len(self.chart(app)["cells"]))

    def test_a_changed_file_shows_nothing(self):
        for edit in (lambda d: d.update(payments=1), lambda d: d.update(days=[100, 140]),
                     lambda d: d["budgets"]["0.01"]["found"].update(a0=99999),
                     lambda d: d["budgets"]["0.01"]["candidates"]["a0"]["precision"].update(point_estimate=0.9)):
            with self.subTest(edit=edit), tempfile.TemporaryDirectory() as folder:
                shutil.copytree(RESULTS, folder, dirs_exist_ok=True)
                data = json.loads((RESULTS / evidence.BRIDGE_RESULT).read_text(encoding="utf-8"))
                edit(data)
                (Path(folder) / evidence.BRIDGE_RESULT).write_text(json.dumps(data), encoding="utf-8")
                app = create_app(None)
                app.state.research_results_root = Path(folder)
                self.assertEqual((503, {"detail": "policy lab comparison unavailable"}), request(app, "GET", CHART))

    def test_the_existing_release_route_still_answers_after_step_4(self):
        """The fixed research-evidence path sits beside /evaluations/{release_id} without taking it."""
        from test_synthetic_demo_database import synthetic_policy_release
        from unittest.mock import patch
        from api.config import PolicyLabSettings
        release = synthetic_policy_release()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "release.json"
            path.write_text(json.dumps(release), encoding="utf-8")
            app = create_app(None, policy_lab_settings=PolicyLabSettings(release_path=path))
            with patch.object(policy_lab, "RECONSTRUCTION_ARTIFACT_DIGEST", release["artifact_digest"]):
                self.assertEqual((200, release), request(app, "GET", f"/evaluations/{policy_lab.RELEASE_ID}"))
            self.assertEqual("historical", request(app, "GET", "/evaluations/research-evidence")[1]["evidence_kind"])

    def test_the_answers_have_typed_schemas(self):
        paths = self.app.openapi()["paths"]
        for method, path in (("get", CHART), ("post", ECONOMICS)):
            schema = paths[path][method]["responses"]["200"]["content"]["application/json"]["schema"]
            self.assertIn("$ref", schema)


class ReviewEconomicsTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(None)

    def post(self, payload, app=None):
        return request(app or self.app, "POST", ECONOMICS, payload=payload)

    def test_it_is_the_calculation_of_core_review_economics_as_built(self):
        for assumptions, share in ((ASSUMPTIONS, None), (ASSUMPTIONS, 0.1), (ASSUMPTIONS, {"low": 0.02, "high": 0.2}),
                                   ({"net_loss_per_fraud": 1000, "catch_rate": 0.5, "stoppable_rate": 0.5,
                                     "review_cost": 400, "good_order_cost": 50}, None)):
            with self.subTest(assumptions=assumptions, share=share):
                status, body = self.post({"assumptions": assumptions, "fraud_share": share})
                self.assertEqual(200, status, body)
                built = review_economics.break_even(assumptions, share)
                self.assertEqual(built["break_even_share"], body["break_even_share"])
                self.assertEqual(built["never_pays_for_some_assumptions"], body["never_pays_for_some_assumptions"])
                self.assertEqual((built["label"], built["sentence"], built["note"]),
                                 (body["label"], body["sentence"], body["note"]))
                self.assertEqual(built.get("net_per_review"), body["net_per_review"])

    def test_it_is_a_range_labelled_as_assumptions_and_claims_no_savings(self):
        status, body = self.post({"assumptions": ASSUMPTIONS})
        self.assertEqual(200, status)
        self.assertEqual(("assumptions", "Your assumptions", "supplied_assumptions_not_observed_savings"),
                         (body["evidence_kind"], body["label"], body["scenario_basis"]))
        self.assertLess(body["break_even_share"]["low"], body["break_even_share"]["high"])
        self.assertIsNone(body["fraud_share"])
        self.assertIsNone(body["net_per_review"])
        self.assertEqual([(n, v["low"] if isinstance(v, dict) else v, v["high"] if isinstance(v, dict) else v)
                          for n, v in ASSUMPTIONS.items()],
                         [(i["name"], i["low"], i["high"]) for i in body["inputs"]])
        text = json.dumps(body).lower()
        self.assertEqual(text.count("saving"), text.count("not a saving") + text.count("not_observed_savings"))
        self.assertIn("not a forecast and not a saving", text)

    def test_assumptions_that_never_pay_are_said_plainly(self):
        status, body = self.post({"assumptions": {**ASSUMPTIONS, "net_loss_per_fraud": 0, "good_order_cost": 0}})
        self.assertEqual(200, status)
        self.assertIsNone(body["break_even_share"])
        self.assertIn("does not pay for itself", body["sentence"])

    def test_bad_assumptions_are_refused_with_a_fixed_reason(self):
        for change, detail in ((dict(catch_rate=1.5), "catch_rate is a share between 0 and 1"),
                               (dict(review_cost=-1), "review_cost must be zero or more"),
                               (dict(net_loss_per_fraud={"low": 5, "high": 1}), "net_loss_per_fraud: low may not be above high")):
            with self.subTest(change=change):
                self.assertEqual((422, {"detail": detail}), self.post({"assumptions": {**ASSUMPTIONS, **change}}))
        for payload in ({"assumptions": {**ASSUMPTIONS, "extra": 1}},
                        {"assumptions": {k: v for k, v in ASSUMPTIONS.items() if k != "catch_rate"}},
                        {"assumptions": {**ASSUMPTIONS, "catch_rate": "0.5"}},
                        {"assumptions": {**ASSUMPTIONS, "catch_rate": True}},
                        {"assumptions": ASSUMPTIONS, "release_id": "p4-t6-development-validation-v1"},
                        {"assumptions": ASSUMPTIONS, "fraud_share": 2}):
            with self.subTest(payload=payload):
                self.assertEqual(422, self.post(payload)[0])

    def test_no_fraud_share_is_filled_in_from_history_and_no_file_is_read(self):
        app = create_app(None)
        app.state.main_is_synthetic = True
        app.state.research_results_root = Path("/nonexistent")
        status, body = self.post({"assumptions": copy.deepcopy(ASSUMPTIONS)}, app)
        self.assertEqual(200, status)
        self.assertIsNone(body["fraud_share"])
        self.assertTrue(any("No fraud share is filled in" in line for line in body["limitations"]))


if __name__ == "__main__":
    unittest.main()


class ReviewEconomicsEdgeTests(unittest.TestCase):
    """Hardening after the step 4 review: extreme inputs are refused with 422, never a 500 or a wrong sentence."""

    def setUp(self):
        self.app = create_app(None)

    def post(self, payload):
        return request(self.app, "POST", ECONOMICS, payload=payload)

    def assumptions(self, **changes):
        base = {"net_loss_per_fraud": 1000, "catch_rate": 0.8, "stoppable_rate": 0.9,
                "review_cost": 40, "good_order_cost": 5}
        base.update(changes)
        return {"assumptions": base}

    def test_a_huge_integer_is_refused_not_a_server_error(self):
        status, body = self.post(self.assumptions(net_loss_per_fraud=10 ** 400))
        self.assertEqual(422, status, body)

    def test_a_ratio_that_overflows_is_refused(self):
        status, body = self.post(self.assumptions(net_loss_per_fraud=1e10, review_cost=1e-300, good_order_cost=0))
        self.assertEqual(422, status, body)

    def test_infinite_net_per_review_is_never_sent_as_null(self):
        payload = self.assumptions(review_cost=1e308, good_order_cost=1e308)
        payload["fraud_share"] = 0
        status, body = self.post(payload)
        self.assertEqual(422, status, body)

    def test_a_cost_that_underflows_never_reads_as_free(self):
        status, body = self.post(self.assumptions(review_cost=5e-324, net_loss_per_fraud=1e308,
                                                  catch_rate=1, stoppable_rate=1))
        self.assertEqual(422, status, body)
        self.assertNotIn("costs nothing", json.dumps(body))

    def test_ordinary_values_at_the_bounds_still_answer(self):
        status, body = self.post(self.assumptions(net_loss_per_fraud=1e12, good_order_cost=0))
        self.assertEqual(200, status, body)
        status, body = self.post(self.assumptions(review_cost=0.000001))
        self.assertEqual(200, status, body)

    def test_a_body_over_16_kb_is_refused_before_it_is_used(self):
        payload = self.assumptions()
        payload["padding"] = "x" * 20_000
        status, body = self.post(payload)
        self.assertEqual(413, status, body)
