"""Step 4 of D-028, FA-01: the research evidence answer, from committed result files only.

Every figure in the answer is compared with the committed file it came from. The answer needs no
database and no private file, so it also answers beside the synthetic demo, labelled historical.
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
from core import research_evidence as evidence
from test_policy_lab_api import request

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "docs/results"
PATH = "/evaluations/research-evidence"


def committed(name: str) -> dict:
    return json.loads((RESULTS / name).read_text(encoding="utf-8"))


INVENTED_COHORT = {"first_day": 10, "last_day": 13, "day_count": 4, "eligible_rows": 1000,
                   "positive_labels": 40, "negative_labels": 960}


def invented_results(folder: Path) -> dict:
    """Invented result files with the committed files' shape, for the saved examples. Not a result.

    Returns the invented cohort that stands in for policy_lab.EXPECTED_COHORT beside them.
    """
    def measure(point):
        return {"point_estimate": point, "interval": {"lower": point - abs(point) / 2, "upper": point + abs(point) / 2},
                "defined_replicates": 100, "undefined_replicates": 0}

    def candidate(precision, recall, fp):
        return {"precision": measure(precision), "recall": measure(recall), "false_positives_per_1000": measure(fp)}

    final = {
        "candidates": {"a0": candidate(0.3, 0.1, 7.0), "amount_rule": candidate(0.05, 0.01, 9.5),
                       "n3": candidate(0.32, 0.11, 6.8)},
        "days": 4, "found": {"a0": 3, "amount_rule": 1, "n3": 4}, "frauds": 30,
        "limits": {"false_positives_upper_at_most_6": False, "precision_lower_at_least_40_percent": False},
        "outcome": evidence.HELD_OUT_OUTCOME, "passed": False, "plan": "invented", "reviews": 10,
        "paired_differences": {"n3_minus_a0": candidate(0.02, 0.01, -0.2),
                               "n3_minus_amount_rule": candidate(0.27, 0.1, -2.7)},
    }
    frozen = {"check": {"capacity": "0.01", "days": [20, 23]}, "payments": 1000, "plan": "invented",
              "rules": {"capacity": "0.01", "comparisons": ["a0", "amount_rule"], "deciding_model": "n3",
                        "draws": 100, "false_positive_ceiling": 6.0, "precision_floor": 0.4, "seed": 7}}
    budgets = {}
    for step, budget in enumerate(evidence.BUDGETS, 1):
        reviews = 5 * step
        budgets[budget] = {
            "candidates": {"a0": candidate(0.4, 0.05 * step, 3.0 * step), "amount_rule": candidate(0.1, 0.01 * step, 4.5 * step),
                           "n3": candidate(0.45, 0.06 * step, 2.75 * step), "rules": candidate(0.12, 0.012 * step, 4.4 * step)},
            "chance_found": 0.2 * step, "found": {"a0": 2 * step, "amount_rule": step, "n3": 2 * step + 1, "rules": step},
            "paired_differences": {}, "reviews": reviews,
        }
    bridge = {"budgets": budgets, "days": [INVENTED_COHORT["first_day"], INVENTED_COHORT["last_day"]],
              "definitions": "behaviour-rules-v1", "fraud_rate": 0.04, "payments": 1000,
              "sentence": evidence.BRIDGE_SENTENCE, "limits": evidence.BRIDGE_LIMITS, "shows_signal": True,
              "success_wording": "An invented sentence about when the rules show signal.",
              "tested": {"BR-2": "an invented stand-in"}, "untestable": {"BR-1": "an invented reason"}}
    for name, value in ((evidence.FINAL_RESULT, final), (evidence.FINAL_FROZEN, frozen), (evidence.BRIDGE_RESULT, bridge)):
        target = Path(folder) / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(value), encoding="utf-8")
    return dict(INVENTED_COHORT)


def numbers(value) -> list[float]:
    """Every number in a JSON value, booleans left out."""
    if isinstance(value, dict):
        return [n for item in value.values() for n in numbers(item)]
    if isinstance(value, list):
        return [n for item in value for n in numbers(item)]
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return [value]
    return []


def keys(value) -> set[str]:
    if isinstance(value, dict):
        return set(value) | {k for item in value.values() for k in keys(item)}
    if isinstance(value, list):
        return {k for item in value for k in keys(item)}
    return set()


def interval(measure: dict) -> dict:
    return {"point": measure["point_estimate"], "lower": measure["interval"]["lower"],
            "upper": measure["interval"]["upper"], "defined_draws": measure["defined_replicates"]}


class ResearchEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.app = create_app(None)
        self.final = committed(evidence.FINAL_RESULT)
        self.frozen = committed(evidence.FINAL_FROZEN)
        self.bridge = committed(evidence.BRIDGE_RESULT)

    def answer(self, app=None):
        status, body = request(app or self.app, "GET", PATH)
        self.assertEqual(200, status, body)
        return body

    def test_every_figure_in_the_answer_exists_in_a_committed_file(self):
        answer = self.answer()
        committed_numbers = set(numbers([self.final, self.frozen, self.bridge]))
        for value in numbers(answer):
            with self.subTest(value=value):
                self.assertIn(value, committed_numbers)

    def test_the_held_out_table_equals_its_file(self):
        held = self.answer()["held_out"]
        rules = self.frozen["rules"]
        self.assertEqual("held_out_final_test", held["result_kind"])
        self.assertEqual((self.frozen["check"]["days"][0], self.frozen["check"]["days"][1]),
                         (held["first_day"], held["last_day"]))
        self.assertEqual((self.final["days"], self.frozen["payments"], self.final["frauds"],
                          self.final["reviews"]),
                         (held["day_count"], held["payments"], held["fraud_labels"], held["reviews_per_method"]))
        self.assertEqual(rules["capacity"], held["budget"])
        self.assertEqual({
            "precision_lower_end_at_least": rules["precision_floor"],
            "false_positives_per_1000_upper_end_at_most": rules["false_positive_ceiling"],
            "deciding_model": rules["deciding_model"], "bootstrap_draws": rules["draws"],
            "bootstrap_seed": rules["seed"],
        }, {k: v for k, v in held["limits_set_in_advance"].items() if k != "source"})
        self.assertEqual(["n3", "a0", "amount_rule"], [m["method"] for m in held["methods"]])
        for method in held["methods"]:
            key = method["method"]
            with self.subTest(method=key):
                self.assertEqual(self.final["found"][key], method["found"])
                for measure in evidence.MEASURES:
                    self.assertEqual(interval(self.final["candidates"][key][measure]), method[measure])
        for pair in held["paired_differences"]:
            for measure in evidence.MEASURES:
                self.assertEqual(interval(self.final["paired_differences"][pair["pair"]][measure]), pair[measure])
        self.assertEqual(set(self.final["paired_differences"]), {p["pair"] for p in held["paired_differences"]})

    def test_both_failures_and_the_limits_set_in_advance_are_shown(self):
        held = self.answer()["held_out"]
        self.assertIs(False, held["passed"])
        self.assertEqual({k: False for k in self.final["limits"]},
                         {f["limit"]: f["met"] for f in held["failures"]})
        self.assertEqual(2, len(held["failures"]))
        self.assertEqual(self.final["outcome"], held["outcome"])
        n3 = held["methods"][0]
        self.assertTrue(n3["decides_the_gate"])
        self.assertEqual((False, False), (n3["meets_precision_limit"], n3["meets_false_positive_limit"]))
        a0 = held["methods"][1]
        # A0 would not have met the limits either (S5 report, section 4): 30.58% and 6.80.
        self.assertEqual((False, False), (a0["meets_precision_limit"], a0["meets_false_positive_limit"]))
        self.assertIn("Neither is dropped", held["both_failures_stand"])

    def test_the_development_results_are_labelled_development_and_equal_their_file(self):
        development = self.answer()["development"]
        self.assertEqual("development", development["result_kind"])
        self.assertIn("Development results", development["label"])
        self.assertIn("Never a final-test result", development["label"])
        self.assertEqual(self.bridge["days"], [development["first_day"], development["last_day"]])
        self.assertEqual((self.bridge["payments"], self.bridge["fraud_rate"]),
                         (development["payments"], development["fraud_rate"]))
        self.assertEqual(list(self.bridge["budgets"]), [b["budget"] for b in development["budgets"]])
        for row in development["budgets"]:
            cell = self.bridge["budgets"][row["budget"]]
            self.assertEqual(cell["reviews"], row["reviews"])
            for method in row["methods"]:
                with self.subTest(budget=row["budget"], method=method["method"]):
                    self.assertEqual(cell["found"][method["method"]], method["found"])
                    for measure in evidence.MEASURES:
                        self.assertEqual(interval(cell["candidates"][method["method"]][measure]), method[measure])
        # The two periods never share days.
        held = self.answer()["held_out"]
        self.assertLess(development["last_day"], held["first_day"])

    def test_the_bridge_result_keeps_its_fixed_sentence_and_equals_its_file(self):
        bridge = self.answer()["bridge"]
        self.assertEqual("The testable part of our rules was measured on real labels. The rest was not.",
                         bridge["sentence"])
        self.assertEqual(self.bridge["sentence"], bridge["sentence"])
        self.assertEqual(self.bridge["limits"], bridge["limits"])
        self.assertEqual(self.bridge["success_wording"], bridge["success_wording"])
        self.assertEqual(self.bridge["shows_signal"], bridge["shows_signal"])
        self.assertEqual(self.bridge["tested"], {r["rule"]: r["stand_in"] for r in bridge["tested_rules"]})
        self.assertEqual(self.bridge["untestable"], {r["rule"]: r["reason"] for r in bridge["untestable_rules"]})
        for row in bridge["budgets"]:
            cell = self.bridge["budgets"][row["budget"]]
            self.assertEqual(
                (cell["reviews"], cell["found"]["rules"], cell["found"]["amount_rule"], cell["found"]["a0"],
                 cell["found"]["n3"], cell["chance_found"]),
                (row["reviews"], row["rules_found"], row["amount_rule_found"], row["a0_found"], row["n3_found"],
                 row["found_by_chance"]))
            self.assertEqual(interval(cell["candidates"]["rules"]["precision"]), row["rules_precision"])
        # D-028: at 1%, the testable rules found 69, the amount rule 65, A0 542 and N3 599.
        one = next(row for row in bridge["budgets"] if row["budget"] == "0.01")
        self.assertEqual((69, 65, 542, 599),
                         (one["rules_found"], one["amount_rule_found"], one["a0_found"], one["n3_found"]))

    def test_a0_is_the_historical_research_baseline_and_n3_is_evaluated_and_not_adopted(self):
        answer = self.answer()
        names = {m["method"]: m for m in answer["models"]}
        self.assertEqual("historical_research_baseline", names["a0"]["status"])
        self.assertIn("historical research baseline", names["a0"]["description"])
        self.assertEqual("evaluated_not_adopted", names["n3"]["status"])
        self.assertIn("evaluated and not adopted", names["n3"]["description"])
        for section in ("held_out", "development"):
            for method in (answer[section]["methods"] if section == "held_out"
                           else [m for b in answer[section]["budgets"] for m in b["methods"]]):
                self.assertEqual(names[method["method"]]["status"], method["status"])
        text = json.dumps(answer).lower()
        for claim in ("a0 passed", "a0 is the winner", "n3 is active", "n3 adopted", "saved money",
                      "savings", "probability of fraud", "chance of fraud"):
            self.assertNotIn(claim, text)

    def test_the_models_limits_hold_a0s_own_held_out_figures(self):
        limits = self.answer()["model_limits"]
        a0 = self.final["candidates"]["a0"]
        self.assertEqual({
            "precision_lower_end": a0["precision"]["interval"]["lower"],
            "precision_lower_end_at_least": self.frozen["rules"]["precision_floor"],
            "meets_precision_limit": False,
            "false_positives_per_1000_upper_end": a0["false_positives_per_1000"]["interval"]["upper"],
            "false_positives_per_1000_upper_end_at_most": self.frozen["rules"]["false_positive_ceiling"],
            "meets_false_positive_limit": False,
        }, limits["a0_held_out_against_limits"])
        self.assertTrue(any("not approved for live payments" in s for s in limits["statements"]))
        self.assertTrue(any("never score merchant, synthetic or Test Mode" in s for s in limits["statements"]))

    def test_no_row_id_label_score_daily_cell_or_dataset_hash_is_returned(self):
        answer = self.answer()
        self.assertFalse(keys(answer) & {
            "daily", "per_day", "reviews_per_day", "review_lists", "sample_indices_sha256", "inputs_sha256",
            "frozen_sha256", "code_sha256", "artifacts", "sources", "models_sha256", "groups",
            "identity_groups", "transaction_id", "recommendation_id", "score", "scores", "label_value"})
        text = json.dumps(answer)
        hashes = set(re.findall(r"[0-9a-f]{64}", json.dumps([self.final, self.frozen, self.bridge])))
        own = {item["sha256"] for item in answer["source_files"]}
        self.assertFalse((set(re.findall(r"[0-9a-f]{64}", text)) - own) & hashes)
        self.assertEqual(3, len(own))

    def test_the_source_files_are_named_with_their_hashes(self):
        import hashlib
        for item in self.answer()["source_files"]:
            path = ROOT / item["path"]
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), item["sha256"])

    def test_it_answers_beside_the_synthetic_demo_and_without_private_files(self):
        # The main database holds demo runs: run routes are hidden, the committed evidence is not.
        app = create_app(None)
        app.state.main_is_synthetic = True
        self.assertEqual(404, request(app, "GET", "/replays/00000000-0000-4000-8000-000000000001/summary")[0])
        answer = self.answer(app)
        self.assertEqual("historical", answer["evidence_kind"])
        self.assertIn("not the synthetic demo", answer["label"])
        for item in answer["source_files"]:
            self.assertTrue(item["path"].startswith("docs/results/"))

    def test_a_changed_or_missing_file_shows_nothing(self):
        changes = {
            evidence.FINAL_RESULT: [lambda d: d.update(outcome="A0 passed"), lambda d: d.update(passed=True),
                                    lambda d: d["limits"].update(precision_lower_at_least_40_percent=True),
                                    lambda d: d["candidates"]["n3"]["precision"]["interval"].update(lower=0.41),
                                    lambda d: d["candidates"]["a0"]["recall"].update(undefined_replicates=3)],
            evidence.BRIDGE_RESULT: [lambda d: d.update(sentence="Our rules work."),
                                     lambda d: d["budgets"].pop("0.05")],
            evidence.FINAL_FROZEN: [lambda d: d["rules"].update(deciding_model="a0")],
        }
        for name, edits in changes.items():
            for index, edit in enumerate(edits):
                with self.subTest(file=name, change=index), tempfile.TemporaryDirectory() as folder:
                    shutil.copytree(RESULTS, folder, dirs_exist_ok=True)
                    data = copy.deepcopy(committed(name))
                    edit(data)
                    (Path(folder) / name).write_text(json.dumps(data), encoding="utf-8")
                    app = create_app(None)
                    app.state.research_results_root = Path(folder)
                    self.assertEqual((503, {"detail": "research evidence unavailable"}),
                                     request(app, "GET", PATH))
        with tempfile.TemporaryDirectory() as folder:
            app = create_app(None)
            app.state.research_results_root = Path(folder)
            self.assertEqual(503, request(app, "GET", PATH)[0])

    def test_a_changed_committed_file_is_refused_even_when_its_shape_is_valid(self):
        """FA-01, owner's local finding of 28 December 2026: N3's held-out found count changed from 404 to
        454 was accepted. A committed file whose bytes differ from the recorded SHA-256 shows nothing."""
        from unittest.mock import patch
        edits = {
            evidence.FINAL_RESULT: lambda d: d["found"].update(n3=d["found"]["n3"] + 50),
            evidence.FINAL_FROZEN: lambda d: d.update(payments=d["payments"] + 1),
            evidence.BRIDGE_RESULT: lambda d: d["budgets"]["0.01"]["found"].update(n3=d["budgets"]["0.01"]["found"]["n3"] + 1),
        }
        self.assertEqual(404, self.final["found"]["n3"])
        for name, edit in edits.items():
            with self.subTest(file=name), tempfile.TemporaryDirectory() as folder:
                shutil.copytree(RESULTS, folder, dirs_exist_ok=True)
                data = copy.deepcopy(committed(name))
                edit(data)
                (Path(folder) / name).write_text(json.dumps(data), encoding="utf-8")
                # Stands in for an edit of docs/results itself: the committed location now holds the copy.
                with patch.object(evidence, "RESULTS_ROOT", Path(folder)):
                    self.assertEqual((503, {"detail": "research evidence unavailable"}),
                                     request(create_app(None), "GET", PATH))
                    with self.assertRaises(evidence.EvidenceUnavailable):
                        evidence.research_evidence()
                    # The same location named explicitly is still the committed location, so still pinned.
                    with self.assertRaises(evidence.EvidenceUnavailable):
                        evidence.research_evidence(Path(folder))
                    if name == evidence.BRIDGE_RESULT:
                        self.assertEqual((503, {"detail": "policy lab comparison unavailable"}),
                                         request(create_app(None), "GET", "/policies/budget-comparison"))
        # The unchanged committed files still answer, by default and when named explicitly.
        self.assertEqual(404, self.answer()["held_out"]["methods"][0]["found"])
        self.assertEqual(404, evidence.research_evidence(RESULTS)["held_out"]["methods"][0]["found"])

    def test_the_runtime_pin_holds_the_recorded_hashes(self):
        from test_lab_refusals import COMMITTED_RESULTS
        self.assertEqual({f"docs/results/{name}": digest for name, digest in evidence.COMMITTED_SHA256.items()},
                         COMMITTED_RESULTS)

    def test_invented_copies_can_stand_in_for_the_saved_example(self):
        """The saved examples hold no measured result, so the generator points the answer at invented files."""
        with tempfile.TemporaryDirectory() as folder:
            shutil.copytree(RESULTS, folder, dirs_exist_ok=True)
            data = committed(evidence.FINAL_RESULT)
            data["found"]["a0"] = 7
            (Path(folder) / evidence.FINAL_RESULT).write_text(json.dumps(data), encoding="utf-8")
            app = create_app(None)
            app.state.research_results_root = Path(folder)
            self.assertEqual(7, self.answer(app)["held_out"]["methods"][1]["found"])

    def test_invented_files_give_examples_with_no_measured_result(self):
        """How the saved examples are made: invented files, and the invented cohort patched in."""
        from unittest.mock import patch
        from api.services import research_evidence as service
        with tempfile.TemporaryDirectory() as folder:
            cohort = invented_results(Path(folder))
            app = create_app(None)
            app.state.research_results_root = Path(folder)
            with patch.object(service, "EXPECTED_COHORT", cohort):
                shown = [self.answer(app), request(app, "GET", "/policies/budget-comparison")]
            self.assertEqual(200, shown[1][0])
        text = json.dumps(shown)
        for private in ("3a5c83ab6b3cc13d", "0d1a1f6a5db266b2", "e093cf2bd4ca0fdb", "115790", "4551",
                        "112780", "3823", "542"):
            self.assertNotIn(private, text)

    def test_the_answer_has_a_typed_schema(self):
        schema = self.app.openapi()["paths"][PATH]["get"]["responses"]["200"]["content"]["application/json"]["schema"]
        self.assertIn("$ref", schema)

    def test_the_fixed_path_is_not_taken_for_a_policy_release(self):
        self.assertEqual("historical", self.answer()["evidence_kind"])
        status, body = request(self.app, "GET", "/evaluations/unknown-release")
        self.assertIn(status, (404, 503))


if __name__ == "__main__":
    unittest.main()
