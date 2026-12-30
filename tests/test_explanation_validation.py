"""FA-14, step 4 of D-028: an explanation is checked against this case's own saved inputs.

An independent review found the record check circular: the explanation's owner row was read with
the same filters as the explanation itself, so a newer version appended for case A with case B's
contributions (A's ids, a correct id and a recomputed digest) passed every check but the facts
check, and in the demo that check compared only the amount. Each test here tampers with a saved
record in one way and sees the check that guards it fail, and real-shaped correct records still
pass for both sources. Public CI only: every payment is invented.

Uses the T2b demo and historical databases (REVIEWBOUND_T2B_DEMO_TEST_DATABASE_URL and
REVIEWBOUND_T2B_HISTORICAL_TEST_DATABASE_URL), as tests/test_demo_sessions.py does.
"""

from __future__ import annotations

import copy
from dataclasses import replace
import unittest
from uuid import NAMESPACE_URL, UUID, uuid5

from psycopg.types.json import Jsonb

from api.db import connect
from api.services.case_queries import CaseQueryService
from api.services.investigation import InvestigationService
from core import investigation as inv
from core.demo_scorer import explain_payment, score_payments
from pipeline.demo_fixture import demo_day, demo_history
from test_demo_sessions import DEMO_DSN, HISTORICAL_DSN, DemoSessionCase
from test_investigation import InvestigationCase

CHECK_NAMES = [
    "missing_count", "saved_missing_matches_values", "explanation_version_known",
    "single_explanation_version", "explanation_belongs_to_case", "explanation_digest",
    "contributions_add_up", "top_reasons_are_saved_parts", "score_matches_explanation",
    "facts_match_explanation", "inputs_match_case", "explanation_missing_matches_facts",
]


def tampered(case, owner, group=None, **changes):
    """The case's explanation with one part changed everywhere it appears, its digest worked out
    again and saved as the owner's, as someone editing the saved record would."""
    case, owner = copy.deepcopy(case), dict(owner)
    explanation = case["explanation"]
    for name in ("groups", "top_positive", "top_negative"):
        for item in explanation[name]:
            if item["group"] == group:
                item.update(changes)
    explanation["content_digest"] = inv.explanation_digest(explanation)
    owner["content_digest"] = explanation["content_digest"]
    return case, owner


def with_explanation(case, owner, explanation, version=None):
    """Attach another explanation to the case, under `version`, with a fresh digest."""
    case, owner = copy.deepcopy(case), dict(owner)
    explanation = copy.deepcopy(explanation)
    if version is not None:
        explanation["explanation_version"] = version
        owner.update(explanation_version=version, versions=[version])
    explanation["content_digest"] = inv.explanation_digest(explanation)
    owner["content_digest"] = explanation["content_digest"]
    case["explanation"] = explanation
    return case, owner


def append_version(dsn, replay_id, case, explanation, version):
    """Append one more explanation version for `case`, as the review's reproduction did: the case's
    own ids, the id the repository would give it, and a digest worked out again."""
    explanation = {**copy.deepcopy(explanation), "explanation_version": version}
    digest = inv.explanation_digest(explanation)
    provenance = case["provenance"]
    with connect(dsn) as connection:
        score_id = connection.execute(
            "SELECT score_id FROM case_recommendations WHERE replay_id=%s AND recommendation_id=%s",
            (replay_id, case["recommendation_id"])).fetchone()[0]
        connection.execute("""
            INSERT INTO model_explanations
                (replay_id, explanation_id, recommendation_id, score_id, explanation_version,
                 source_hash, feature_version, feature_hash, preprocessor_version,
                 preprocessor_hash, model_version, model_hash, base_value, raw_margin,
                 reconciliation_error, grouped_contributions, top_positive, top_negative,
                 interpretation, content_digest)
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""", (
            replay_id, uuid5(NAMESPACE_URL, f"reviewbound:explanation:{replay_id}:"
                                            f"{case['recommendation_id']}:{version}"),
            case["recommendation_id"], score_id, version, provenance["source_hash"],
            provenance["feature_version"], provenance["feature_hash"],
            provenance["preprocessor_version"], provenance["preprocessor_hash"],
            provenance["model_version"], provenance["model_hash"], explanation["base_value"],
            explanation["raw_margin"], explanation["reconciliation_error"],
            Jsonb(explanation["groups"]), Jsonb(explanation["top_positive"]),
            Jsonb(explanation["top_negative"]), explanation["interpretation"], digest))


class Checking:
    """Shared by both sources: read a case and its owner record, run the checks."""

    synthetic = False

    def case_and_owner(self, replay, recommendation):
        replay, recommendation = UUID(str(replay)), UUID(str(recommendation))
        case = self.service.cases.get_case(replay, recommendation)
        with connect(self.service.cases.dsn) as connection:
            owner = self.service._explanation_owner(connection, replay, recommendation)
        case["score_id"] = owner.pop("case_score_id")
        return case, owner

    def checks(self, case, owner, facts=None, missing_count=None):
        facts = facts or inv.facts_evidence(case["permitted_facts"], case["missing_fields"], self.synthetic)
        return {c.check: c for c in inv.consistency_checks(case, owner, facts, self.synthetic, missing_count)}

    def failed(self, case, owner, **kwargs):
        return {name for name, check in self.checks(case, owner, **kwargs).items() if not check.passed}


class HistoricalExplanationTests(Checking, InvestigationCase):
    def setUp(self):
        super().setUp()
        self.cases = self.historical_cases()
        self.replay = UUID(self.run)

    def first(self):
        return self.case_and_owner(self.replay, self.cases[0]["recommendation_id"])

    def test_every_correct_case_passes_all_twelve_checks(self):
        for item in self.cases:
            case, owner = self.case_and_owner(self.replay, item["recommendation_id"])
            checks = self.checks(case, owner)
            self.assertEqual(CHECK_NAMES, list(checks))
            self.assertEqual(set(), {name for name, c in checks.items() if not c.passed}, checks)
            self.assertEqual([inv.KNOWN_EXPLANATION_VERSIONS[False]], owner["versions"])
            self.assertIn("history values compared", checks["inputs_match_case"].detail)

    def test_an_explanation_copied_from_another_case_is_found(self):
        # Two released cases of the invented run have the same score, as real ties do, so the
        # score check alone cannot tell their explanations apart.
        source, _ = self.first()
        case, owner = self.case_and_owner(self.replay, self.cases[1]["recommendation_id"])
        self.assertEqual(source["risk_score"], case["risk_score"])
        copied, copied_owner = with_explanation(case, owner, source["explanation"])
        self.assertTrue(copied_owner["id_matches"])
        self.assertEqual({"facts_match_explanation", "inputs_match_case"}, self.failed(copied, copied_owner))
        # Given this case's own facts too, the copy still carries the other card's shorter history:
        # fewer earlier payments than this run itself holds before this payment.
        groups = {g["group"]: g for g in case["explanation"]["groups"]}
        for name in inv.FACT_FIELDS:
            copied, copied_owner = tampered(copied, copied_owner, name,
                                            actual_value=groups[name]["actual_value"],
                                            missing=groups[name]["missing"])
        failed = self.checks(copied, copied_owner)
        self.assertEqual({"inputs_match_case"}, {n for n, c in failed.items() if not c.passed})
        self.assertIn("card1_prior_count", failed["inputs_match_case"].detail)

    def test_a_second_version_appended_from_another_case_is_found_and_never_shown(self):
        case, _ = self.first()
        other, _ = self.case_and_owner(self.replay, self.cases[1]["recommendation_id"])
        append_version(HISTORICAL_DSN, self.replay, case, other["explanation"], "swap-v9")
        path = f"/cases/{case['recommendation_id']}"
        shown = self.get(path, replay_id=self.run)[1]
        self.assertEqual(case["explanation"], shown["explanation"])
        body = self.get(f"{path}/investigation", replay_id=self.run)[1]
        self.assertFalse(body["consistent"])
        self.assertEqual(inv.KNOWN_EXPLANATION_VERSIONS[False], body["explanation_version"])
        failed = {c["check"]: c["detail"] for c in body["checks"] if not c["passed"]}
        self.assertEqual({"single_explanation_version": "2 explanation versions saved for this case"}, failed)

    def test_the_laptop_check_counts_an_appended_version_as_a_failing_case(self):
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
        import investigation_check
        case, _ = self.first()
        other, _ = self.case_and_owner(self.replay, self.cases[1]["recommendation_id"])
        append_version(HISTORICAL_DSN, self.replay, case, other["explanation"], "swap-v9")
        checked, passing, failures, examples = investigation_check.check_replay(self.service, self.replay)
        self.assertEqual((5, 4, {"single_explanation_version": 1}), (checked, passing, dict(failures)))
        self.assertEqual([f"{case['recommendation_id']}: single_explanation_version "
                          "(2 explanation versions saved for this case)"], examples)

    def test_an_unknown_or_stale_version_is_found(self):
        case, owner = self.first()
        for version in ("swap-v9", "native-grouped-associations-v0", inv.KNOWN_EXPLANATION_VERSIONS[True]):
            renamed, renamed_owner = with_explanation(case, owner, case["explanation"], version)
            self.assertEqual({"explanation_version_known"}, self.failed(renamed, renamed_owner), version)

    def test_a_recommendation_naming_another_version_is_found(self):
        case, owner = self.first()
        self.assertEqual(inv.RECOMMENDATION_PLACEHOLDER, case["explanation_version"])
        self.assertEqual(set(), self.failed({**case, "explanation_version": inv.KNOWN_EXPLANATION_VERSIONS[False]}, owner))
        self.assertEqual({"explanation_version_known"},
                         self.failed({**case, "explanation_version": "native-grouped-associations-v2"}, owner))

    def test_two_versions_for_one_case_are_found(self):
        case, owner = self.first()
        self.assertEqual({"single_explanation_version"},
                         self.failed(case, {**owner, "versions": [*owner["versions"], "swap-v9"]}))
        self.assertEqual({"single_explanation_version"}, self.failed(case, {**owner, "versions": []}))

    def test_each_fact_value_changed_is_found(self):
        case, owner = self.first()
        for name in inv.FACT_FIELDS:
            value = case["permitted_facts"][name]
            if value is None:
                continue
            changed = value + 1 if isinstance(value, (int, float)) else f"{value}-other"
            self.assertEqual({"facts_match_explanation"},
                             self.failed(*tampered(case, owner, name, actual_value=changed)), name)

    def test_each_history_value_that_contradicts_the_run_is_found(self):
        case, owner = self.first()
        groups = {g["group"]: g for g in case["explanation"]["groups"]}
        count = groups["card1_prior_count"]["actual_value"]
        self.assertGreater(owner["inputs"]["card1"]["earlier"], 0)
        self.assertEqual(count, owner["inputs"]["card1"]["earlier"])
        for changes in ({"actual_value": count - 1}, {"actual_value": 2.5}, {"actual_value": "many"}):
            self.assertEqual({"inputs_match_case"},
                             self.failed(*tampered(case, owner, "card1_prior_count", **changes)), changes)
        # A larger count can come from payments before the run, so it is not refused. Payments
        # before the run add to every case with the same card1, so the run's other cases with this
        # card carry the larger count too (finding 3 of 28 December 2026).
        larger, larger_owner = tampered(case, owner, "card1_prior_count", actual_value=count + 3)
        peers = {key: [{**peer, "count": peer["count"] + 3} for peer in items]
                 for key, items in owner["inputs"]["peers"].items()}
        self.assertEqual(set(), self.failed(larger, {**larger_owner, "inputs": {**owner["inputs"], "peers": peers}}))
        # Only this case's count larger contradicts the other cases with the same card1.
        self.assertTrue(owner["inputs"]["peers"]["card1"])
        self.assertEqual({"inputs_match_case"}, self.failed(larger, larger_owner))
        # Earlier amounts exist in this run, so the average cannot be missing.
        self.assertIn("inputs_match_case", self.failed(*tampered(
            case, owner, "card1_prior_mean_amount", actual_value=None, missing=True)))

    def test_a_history_for_a_missing_key_and_a_proxy_above_its_card_are_found(self):
        case, owner = self.first()
        self.assertEqual({"inputs_match_case"},
                         self.failed(case, {**owner, "inputs": {"card1": None, "proxy": None}}))
        count = {g["group"]: g for g in case["explanation"]["groups"]}["card1_prior_count"]["actual_value"]
        extra = copy.deepcopy(case["explanation"])
        for group, value in (("proxy_prior_count", count + 1), ("proxy_prior_mean_amount", 5.0)):
            extra["groups"].append({"group": group, "display_name": group, "contribution": 0.0,
                                    "actual_value": value, "missing": False})
        proxy = {**owner["inputs"], "proxy": {"earlier": 0, "earlier_with_amount": 0}}
        above, above_owner = with_explanation(case, {**owner, "inputs": proxy}, extra)
        self.assertEqual({"inputs_match_case"}, self.failed(above, above_owner))
        self.assertIn("proxy_prior_count", self.checks(above, above_owner)["inputs_match_case"].detail)
        within, within_owner = tampered(above, above_owner, "proxy_prior_count", actual_value=count)
        self.assertEqual(set(), self.failed(within, within_owner))
        self.assertEqual({"inputs_match_case"},
                         self.failed(within, {**within_owner, "inputs": {**proxy, "proxy": None}}))

    def test_an_unknown_or_absent_part_is_found(self):
        case, owner = self.first()
        absent = copy.deepcopy(case["explanation"])
        absent["groups"] = [g for g in absent["groups"] if g["group"] != "card4"]
        absent["base_value"] += {g["group"]: g for g in case["explanation"]["groups"]}["card4"]["contribution"]
        self.assertEqual({"facts_match_explanation", "inputs_match_case"},
                         self.failed(*with_explanation(case, owner, absent)))
        unknown = copy.deepcopy(case["explanation"])
        unknown["groups"].append({"group": "device_type", "display_name": "Device", "contribution": 0.0,
                                  "actual_value": "phone", "missing": False})
        self.assertEqual({"inputs_match_case"}, self.failed(*with_explanation(case, owner, unknown)))

    def test_without_the_cases_own_inputs_the_check_fails(self):
        case, owner = self.first()
        self.assertEqual({"inputs_match_case"}, self.failed(case, {**owner, "inputs": None}))

    def test_a_top_reason_that_differs_from_its_saved_part_is_found(self):
        case, owner = self.first()
        changed = copy.deepcopy(case["explanation"])
        changed["top_positive"][0]["contribution"] += 0.25
        self.assertEqual({"top_reasons_are_saved_parts"}, self.failed(*with_explanation(case, owner, changed)))


class HistoricalMissingFactTests(Checking, InvestigationCase):
    """The facts shown as missing, the saved missing_fields, the saved values, the explanation's
    missing parts and missing_count all agree; each disagreement is found."""

    def setUp(self):
        super().setUp()
        self.case, self.owner = self.case_and_owner(UUID(self.run), self.historical_cases()[0]["recommendation_id"])
        self.assertTrue(self.case["missing_fields"])

    def present(self):
        return next(name for name in inv.FACT_FIELDS if self.case["permitted_facts"][name] is not None)

    def test_a_fact_shown_as_missing_that_was_saved_present_is_found(self):
        facts = list(inv.facts_evidence(self.case["permitted_facts"], self.case["missing_fields"], False))
        index = next(i for i, f in enumerate(facts) if f.field == self.present())
        facts[index] = replace(facts[index], status="missing")
        self.assertEqual({"missing_count", "explanation_missing_matches_facts"},
                         self.failed(self.case, self.owner, facts=tuple(facts)))

    def test_a_wrong_missing_count_is_found(self):
        right = len(self.case["missing_fields"])
        self.assertEqual(set(), self.failed(self.case, self.owner, missing_count=right))
        for wrong in (0, right - 1, right + 1):
            self.assertEqual({"missing_count"}, self.failed(self.case, self.owner, missing_count=wrong))

    def test_saved_missing_fields_that_disagree_with_the_saved_values_are_found(self):
        name = self.present()
        extra = {**self.case, "missing_fields": [*self.case["missing_fields"], name]}
        self.assertEqual({"saved_missing_matches_values", "explanation_missing_matches_facts"},
                         self.failed(extra, self.owner))
        repeated = {**self.case, "missing_fields": [*self.case["missing_fields"], self.case["missing_fields"][0]]}
        self.assertEqual({"missing_count", "saved_missing_matches_values"}, self.failed(repeated, self.owner))

    def test_an_explanation_part_whose_missing_flag_disagrees_is_found(self):
        missing = self.case["missing_fields"][0]
        self.assertEqual({"explanation_missing_matches_facts"},
                         self.failed(*tampered(self.case, self.owner, missing, missing=False)))
        present = self.present()
        self.assertEqual({"explanation_missing_matches_facts"},
                         self.failed(*tampered(self.case, self.owner, present, missing=True)))


class DemoExplanationTests(Checking, DemoSessionCase):
    synthetic = True

    def setUp(self):
        super().setUp()
        self.service = InvestigationService(CaseQueryService(DEMO_DSN))
        self.browser, _, self.run, self.case_ids = self.visitor()
        self.scored = score_payments(demo_history(), demo_day())

    def own(self, index=0):
        return self.case_and_owner(self.run, self.case_ids[index])

    def test_every_correct_demo_case_passes_and_the_whole_formula_is_worked_out_again(self):
        for case_id in self.case_ids:
            case, owner = self.case_and_owner(self.run, case_id)
            checks = self.checks(case, owner)
            self.assertEqual(CHECK_NAMES, list(checks))
            self.assertEqual(set(), {name for name, c in checks.items() if not c.passed}, checks)
            self.assertEqual("run", owner["inputs"]["scope"])
            self.assertEqual(list(inv.SYNTHETIC_PARTS), [p["group"] for p in owner["inputs"]["parts"]])
            self.assertIn("the payment and the run's own data", checks["inputs_match_case"].detail)
            status, body = self.browser.send("GET", f"/demo/runs/{self.run}/cases/{case_id}/investigation")
            self.assertEqual(200, status, body)
            self.assertTrue(body["consistent"], body["checks"])
            self.assertEqual(len(CHECK_NAMES), len(body["checks"]))

    def test_a_foreign_explanation_with_the_same_amount_and_total_is_found(self):
        """The review's reproduction: another payment's parts, given this payment's amount and
        brought to this payment's total. Before, only the amount was compared, so most passed."""
        case, owner = self.own()
        total = float(case["risk_score"])
        passed_before = 0
        for item in self.scored:
            if item.payment.transaction_id == case["transaction_id"]:
                continue
            foreign = explain_payment(item).to_payload()
            groups = [dict(g) for g in foreign["groups"]]
            parts = {g["group"]: g for g in groups}
            parts["amount_size"]["actual_value"] = case["permitted_facts"]["TransactionAmt"]
            parts["amount_size"]["missing"] = case["permitted_facts"]["TransactionAmt"] is None
            parts["time_of_day"]["contribution"] += total - float(item.score)
            ordered = sorted(groups, key=lambda g: (-abs(g["contribution"]), g["group"]))
            forged = {**{key: foreign[key] for key in (
                "explanation_version", "base_value", "reconciliation_error", "interpretation")},
                "raw_margin": total, "groups": groups,
                "top_positive": [g for g in ordered if g["contribution"] > 0],
                "top_negative": [g for g in ordered if g["contribution"] < 0]}
            failed = self.failed(*with_explanation(case, owner, forged))
            self.assertIn("inputs_match_case", failed, item.payment.transaction_id)
            passed_before += failed == {"inputs_match_case"}
        # Every other check passes for most of them, as the review found.
        self.assertGreater(passed_before, 100)

    def test_each_formula_part_changed_is_found(self):
        case, owner = self.own()
        for group in inv.SYNTHETIC_PARTS:
            saved = {g["group"]: g for g in case["explanation"]["groups"]}[group]
            if saved["actual_value"] is None:
                continue
            value = saved["actual_value"]
            changed = value + 1 if isinstance(value, (int, float)) else f"{value}x"
            expected = {"inputs_match_case"} | ({"facts_match_explanation"} if group == "amount_size" else set())
            self.assertEqual(expected, self.failed(*tampered(case, owner, group, actual_value=changed)), group)

    def test_points_moved_between_parts_with_the_same_total_are_found(self):
        case, owner = self.own()
        moved = copy.deepcopy(case["explanation"])
        groups = {g["group"]: g for g in moved["groups"]}
        groups["time_of_day"]["contribution"] += 3.0
        groups["email_match"]["contribution"] -= 3.0
        moved["top_positive"] = [groups[g["group"]] for g in moved["top_positive"]]
        moved["top_negative"] = [groups[g["group"]] for g in moved["top_negative"]]
        failed = self.failed(*with_explanation(case, owner, moved))
        self.assertIn("inputs_match_case", failed)
        self.assertNotIn("contributions_add_up", failed)
        self.assertNotIn("score_matches_explanation", failed)

    def test_an_absent_or_unknown_formula_part_is_found(self):
        case, owner = self.own()
        absent = copy.deepcopy(case["explanation"])
        absent["groups"] = [g for g in absent["groups"] if g["group"] != "time_of_day"]
        absent["base_value"] += {g["group"]: g for g in case["explanation"]["groups"]}["time_of_day"]["contribution"]
        absent["top_positive"] = [g for g in absent["top_positive"] if g["group"] != "time_of_day"]
        self.assertIn("inputs_match_case", self.failed(*with_explanation(case, owner, absent)))

    def test_without_the_fixture_only_the_payments_own_parts_are_worked_out(self):
        case, owner = self.own()
        with connect(DEMO_DSN) as connection:
            inputs = self.service._formula_parts(connection, UUID(self.run), case["transaction_id"], "0" * 64)
        self.assertEqual("payment", inputs["scope"])
        self.assertEqual(list(inv.PAYMENT_ONLY_PARTS), [p["group"] for p in inputs["parts"]])
        local = {**owner, "inputs": inputs}
        self.assertEqual(set(), self.failed(case, local))
        self.assertIn("the payment alone", self.checks(case, local)["inputs_match_case"].detail)
        value = {g["group"]: g for g in case["explanation"]["groups"]}["time_of_day"]["actual_value"]
        self.assertEqual({"inputs_match_case"},
                         self.failed(*tampered(case, local, "time_of_day", actual_value=f"{value}x")))
        self.assertEqual({"inputs_match_case"}, self.failed(case, {**owner, "inputs": {"scope": None}}))

    def test_a_second_demo_version_is_found_and_never_shown(self):
        case, _ = self.own()
        other, _ = self.own(1)
        append_version(DEMO_DSN, UUID(self.run), case, other["explanation"], "demo-points-explanation-v0")
        status, shown = self.browser.send("GET", f"/demo/runs/{self.run}/cases/{case['recommendation_id']}")
        self.assertEqual(200, status, shown)
        self.assertEqual(case["explanation"]["content_digest"], shown["explanation"]["content_digest"])
        status, body = self.browser.send(
            "GET", f"/demo/runs/{self.run}/cases/{case['recommendation_id']}/investigation")
        self.assertEqual(200, status, body)
        self.assertEqual({"single_explanation_version"},
                         {c["check"] for c in body["checks"] if not c["passed"]})

    def test_demo_missing_parts_agree_with_the_missing_facts(self):
        case, owner = self.own()
        # The formula never leaves the time of day missing, so both the rule and the formula refuse it.
        self.assertEqual({"explanation_missing_matches_facts", "inputs_match_case"},
                         self.failed(*tampered(case, owner, "time_of_day", missing=True)))
        # A missing amount must make the amount part missing.
        facts = list(inv.facts_evidence(case["permitted_facts"], case["missing_fields"], True))
        index = next(i for i, f in enumerate(facts) if f.field == "TransactionAmt")
        facts[index] = replace(facts[index], status="missing")
        self.assertIn("explanation_missing_matches_facts", self.failed(case, owner, facts=tuple(facts)))
        self.assertIn("missing_count", self.failed(case, owner, facts=tuple(facts)))

    def test_every_demo_payment_with_a_missing_fact_has_matching_missing_parts(self):
        """Real-shaped records: the formula's own output always agrees with the missing rules."""
        from pipeline.prepare_demo import FACT_NAMES
        seen = 0
        for item in self.scored:
            facts = {name: getattr(item.payment, field) for name, field in FACT_NAMES.items()}
            missing = [name for name, value in facts.items() if value is None]
            seen += bool(missing)
            explanation = explain_payment(item).to_payload()
            explanation["groups"] = [dict(g) for g in explanation["groups"]]
            evidence = inv.facts_evidence(facts, missing, True)
            self.assertTrue(inv._explanation_missing(explanation, evidence, True).passed, item.payment)
        self.assertGreater(seen, 10)


if __name__ == "__main__":
    unittest.main()
