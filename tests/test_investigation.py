"""Step 3 of D-028 (WP-4 part A): reasons, behaviour, checks, the evidence brief, the next case,
and the blind decision, for both sources. Public CI only: every payment is invented.

Uses the T2b demo and historical databases (REVIEWBOUND_T2B_DEMO_TEST_DATABASE_URL and
REVIEWBOUND_T2B_HISTORICAL_TEST_DATABASE_URL), as tests/test_demo_sessions.py does.
"""

from __future__ import annotations

from contextlib import redirect_stdout
import copy
import io
import math
import os
import re
import unittest
from unittest.mock import patch
from uuid import UUID

from psycopg.conninfo import conninfo_to_dict
from psycopg.errors import ReadOnlySqlTransaction

from api.db import connect
from api.repositories.explanations import ExplanationRecord, ExplanationRepository
from api.repositories.replay import persist_snapshot
from api.services.case_queries import CaseQueryService
from api.services.investigation import InvestigationService
from core import investigation as inv
from core.explanations import explain_native_contributions
from core.review_policy import allocate_daily
from pipeline.prepare_replay import Provenance, ReplayDeclaration, ReplayEvent
from test_demo_sessions import DEMO_DSN, HISTORICAL_DSN, DemoSessionCase, cases_of, new_key

FORBIDDEN_KEYS = {"historical_outcome", "synthetic_outcome", "outcome", "isfraud", "is_fraud"}
NUMBER = re.compile(r"(?<![\w.])-?\d+(?:\.\d+)?")
FEATURES = ("numeric__TransactionAmt", "numeric__card1_prior_count",
            "numeric__card1_prior_mean_amount", "missing__missingindicator_addr1")


def _facts(index: int) -> dict:
    return {
        "TransactionAmt": float(10 + index), "ProductCD": "W" if index % 2 else "C",
        "card1": str(1000 + index % 7), "card2": None, "card3": None, "card4": "visa",
        "card5": None, "card6": "debit", "addr1": None if index % 5 == 0 else str(100 + index % 3),
        "addr2": None, "P_emaildomain": "example.test", "R_emaildomain": None,
    }


def historical_run(dsn: str) -> tuple[str, dict]:
    """Two invented days, 300 and 200 payments, scored by a known margin, each case with its own
    explanation from the same inputs the payment was saved with."""
    events, vectors, margins, history = [], {}, {}, {}
    for index in range(500):
        day = 102 if index < 300 else 103
        facts = _facts(index)
        earlier = history.setdefault(facts["card1"], [])
        vector = {**facts, "card1_prior_count": len(earlier),
                  "card1_prior_mean_amount": sum(earlier) / len(earlier) if earlier else None}
        contributions = (0.002 * facts["TransactionAmt"], -0.01 * len(earlier), 0.05,
                         0.3 if facts["addr1"] is None else -0.1)
        base = -4.0
        margin = base + math.fsum(contributions)
        transaction_id = 7001 + index
        vectors[transaction_id] = (vector, contributions, base, margin)
        missing = tuple(name for name, value in facts.items() if value is None)
        events.append(ReplayEvent(transaction_id, day * 86_400 + index, day, facts, missing, {},
                                  int(index % 97 == 0), index + 1, 1.0 / (1.0 + math.exp(-margin))))
        earlier.append(facts["TransactionAmt"])
        margins[transaction_id] = margin
    selections = allocate_daily(({"TransactionID": e.transaction_id, "TransactionDT": e.transaction_dt,
                                  "score": e.risk_score} for e in events), "0.01", closed_before=104 * 86_400)
    provenance = Provenance("a" * 64, "b" * 64, "invented-inputs", "c" * 64, "invented-preprocessor",
                            "d" * 64, "invented-model", "e" * 64, "f" * 64)
    saved = persist_snapshot(dsn, ReplayDeclaration("investigation-test", "smoke", 102, 103, 2, 500, 500),
                             "investigation-test", events, selections, provenance)
    repository = ExplanationRepository(dsn)
    names = ("source_hash", "feature_version", "feature_hash", "preprocessor_version",
             "preprocessor_hash", "model_version", "model_hash")
    records = []
    for target in repository.targets(saved.replay_id):
        vector, contributions, base, margin = vectors[target.transaction_id]
        explanation = explain_native_contributions(
            FEATURES, (*contributions, base),
            {name: vector[name] for name in (*inv.FACT_FIELDS, "card1_prior_count",
                                              "card1_prior_mean_amount")},
            raw_margin=margin)
        records.append(ExplanationRecord.from_explanation(
            target.replay_id, target.recommendation_id, target.score_id, explanation,
            **{name: getattr(target, name) for name in names}))
    repository.persist(records)
    advance(dsn, saved.replay_id, 300)
    return str(saved.replay_id), margins


def advance(dsn, replay_id, target):
    """Play the run forward to `target`, one payment at a time, as the database requires."""
    with connect(dsn) as connection:
        cursor = connection.execute("SELECT playback_cursor FROM replay_runs WHERE replay_id=%s",
                                    (replay_id,)).fetchone()[0]
        for step in range(cursor + 1, target + 1):
            connection.execute("UPDATE replay_runs SET playback_cursor=%s WHERE replay_id=%s",
                               (step, replay_id))


def _all_numbers(texts):
    return [token for text in texts for token in NUMBER.findall(text)]


def _no_outcome(test, value):
    if isinstance(value, dict):
        for key, nested in value.items():
            test.assertNotIn(str(key).lower(), FORBIDDEN_KEYS)
            _no_outcome(test, nested)
    elif isinstance(value, list):
        for nested in value:
            _no_outcome(test, nested)


class InvestigationCase(DemoSessionCase):
    def setUp(self):
        super().setUp()
        self.run, self.margins = historical_run(HISTORICAL_DSN)
        self.service = InvestigationService(CaseQueryService(HISTORICAL_DSN))

    def get(self, path, **query):
        from urllib.parse import urlencode
        return self.visitor_browser().send("GET", f"{path}?{urlencode(query)}" if query else path)

    def visitor_browser(self):
        from test_demo_sessions import Browser
        return Browser(self.app)

    def historical_cases(self):
        advance(HISTORICAL_DSN, self.run, 500)
        status, page = self.get("/cases", replay_id=self.run, limit=50)
        self.assertEqual(200, status, page)
        return page["items"]


class HistoricalInvestigationTests(InvestigationCase):
    def test_every_explanation_belongs_to_its_case_and_reconciles_with_the_saved_records(self):
        cases = self.historical_cases()
        self.assertEqual(5, len(cases))
        for case in cases:
            status, body = self.get(f"/cases/{case['recommendation_id']}/investigation", replay_id=self.run)
            self.assertEqual(200, status, body)
            self.assertEqual((case["recommendation_id"], case["transaction_id"]),
                             (body["recommendation_id"], body["transaction_id"]))
            self.assertTrue(body["consistent"], body["checks"])
            self.assertEqual(case["explanation"]["content_digest"], body["explanation_digest"])
            self.assertEqual(case["risk_score"], body["risk_score"])
            shown_missing = [fact["field"] for fact in body["facts"] if fact["status"] == "missing"]
            self.assertEqual(sorted(case["missing_fields"]), sorted(shown_missing))
            self.assertEqual(len(case["missing_fields"]), body["missing_count"])
            facts = {fact["field"]: fact["value"] for fact in body["facts"]}
            self.assertEqual(case["permitted_facts"], facts)
            self.assertAlmostEqual(1 / (1 + math.exp(-self.margins[case["transaction_id"]])),
                                   body["risk_score"], places=12)
            _no_outcome(self, body)

    def test_reasons_use_only_saved_names_and_values_and_no_verdict_words(self):
        case = self.historical_cases()[0]
        body = self.get(f"/cases/{case['recommendation_id']}/investigation", replay_id=self.run)[1]
        groups = {item["group"]: item for item in case["explanation"]["groups"]}
        self.assertTrue(body["reasons"])
        for reason in body["reasons"]:
            saved = groups[reason["group"]]
            self.assertEqual((saved["display_name"], saved["contribution"], saved["actual_value"]),
                             (reason["display_name"], reason["contribution"], reason["actual_value"]))
            self.assertIn(saved["display_name"], reason["sentence"])
            allowed = {inv.number_text(abs(saved["contribution"]), 4)}
            if saved["actual_value"] is not None:
                allowed.add(inv.number_text(saved["actual_value"]))
            names = set(NUMBER.findall(saved["display_name"]))
            self.assertLessEqual(set(_all_numbers([reason["sentence"]])), allowed | names, reason)
        texts = [r["sentence"] for r in body["reasons"]] + [s["text"] for s in body["brief"]["sentences"]]
        self.assertEqual(set(), inv.words_used(texts))

    def test_the_brief_is_made_by_code_and_is_the_same_every_time(self):
        case = self.historical_cases()[1]
        first = self.get(f"/cases/{case['recommendation_id']}/investigation", replay_id=self.run)[1]
        second = self.get(f"/cases/{case['recommendation_id']}/investigation", replay_id=self.run)[1]
        self.assertEqual(first["brief"], second["brief"])
        kinds = [sentence["kind"] for sentence in first["brief"]["sentences"]]
        self.assertEqual("why_here", kinds[0])
        self.assertIn("missing", kinds)
        self.assertIn("check", kinds)
        self.assertEqual("boundary", kinds[-1])
        opening = first["brief"]["sentences"][0]["text"]
        self.assertIn(f"rank {case['daily_rank']} of {case['daily_capacity']}", opening)
        self.assertIn(inv.number_text(case["risk_score"], 6), opening)
        self.assertNotIn("points", " ".join(s["text"] for s in first["brief"]["sentences"]))

    def test_behaviour_comes_from_the_saved_inputs_and_history_only_from_earlier_payments(self):
        for case in self.historical_cases():
            body = self.get(f"/cases/{case['recommendation_id']}/investigation", replay_id=self.run)[1]
            groups = {item["group"]: item for item in case["explanation"]["groups"]}
            behaviour = {item["key"]: item for item in body["behaviour"]}
            self.assertEqual(groups["card1_prior_count"]["actual_value"], behaviour["card1_prior_count"]["value"])
            history = body["card_history"]
            self.assertTrue(history["available"])
            # The invented run starts with no earlier history, so here the two counts agree.
            self.assertEqual(groups["card1_prior_count"]["actual_value"], history["total_earlier"])
            self.assertIn("before the replay period", history["scope"])
            for item in history["items"]:
                self.assertLess(item["transaction_dt"], case["transaction_dt"])
            if "amount_vs_card1_average" in behaviour:
                derived = behaviour["amount_vs_card1_average"]
                self.assertEqual(["TransactionAmt", "card1_prior_mean_amount"], derived["inputs"])
                self.assertEqual(round(case["permitted_facts"]["TransactionAmt"]
                                       / groups["card1_prior_mean_amount"]["actual_value"], 2), derived["value"])

    def test_a_case_not_yet_released_has_no_investigation(self):
        with connect(HISTORICAL_DSN) as connection:
            later = connection.execute("""
                SELECT cr.recommendation_id FROM case_recommendations cr
                  JOIN replay_transactions rt USING (replay_id, transaction_id)
                 WHERE cr.replay_id=%s AND rt.relative_day=103 LIMIT 1""", (self.run,)).fetchone()[0]
        path = f"/cases/{later}/investigation"
        self.assertEqual(404, self.get(path, replay_id=self.run)[0])
        self.assertEqual(3, self.get("/cases/next-undecided", replay_id=self.run)[1]["released_cases"])
        advance(HISTORICAL_DSN, self.run, 500)
        self.assertEqual(200, self.get(path, replay_id=self.run)[0])

    def test_next_undecided_crosses_pages_in_queue_order_and_says_when_none_is_left(self):
        cases = self.historical_cases()
        order = [case["recommendation_id"] for case in cases]
        body = self.get("/cases/next-undecided", replay_id=self.run)[1]
        self.assertEqual((order[0], 1, 5, 5, False),
                         (body["recommendation_id"], body["queue_position"], body["released_cases"],
                          body["undecided_cases"], body["none_left"]))
        from test_demo_sessions import Browser
        browser = Browser(self.app)
        for index, case in enumerate(order[:4]):
            status, saved = browser.send("POST", f"/cases/{case}/decisions",
                                         {"replay_id": self.run, "action": "dismiss", "reason": "Seen."},
                                         {"Idempotency-Key": new_key()})
            self.assertEqual(200, status, saved)
        body = self.get("/cases/next-undecided", replay_id=self.run, after=order[0])[1]
        self.assertEqual((order[4], 5, 1), (body["recommendation_id"], body["queue_position"],
                                             body["undecided_cases"]))
        browser.send("POST", f"/cases/{order[4]}/decisions",
                     {"replay_id": self.run, "action": "escalate", "reason": "Look again."},
                     {"Idempotency-Key": new_key()})
        body = self.get("/cases/next-undecided", replay_id=self.run)[1]
        self.assertEqual((None, None, 0, True), (body["recommendation_id"], body["queue_position"],
                                                 body["undecided_cases"], body["none_left"]))

    def test_decide_before_reveal_reason_required_versions_kept_label_unchanged(self):
        from test_demo_sessions import Browser
        case = self.historical_cases()[0]
        target = case["recommendation_id"]
        browser = Browser(self.app)
        with connect(HISTORICAL_DSN) as connection:
            labels_before = connection.execute(
                "SELECT transaction_id, historical_outcome FROM restricted_transaction_outcomes ORDER BY 1").fetchall()
        for path in (f"/cases/{target}/revealed-outcome",):
            self.assertEqual(409, self.get(path, replay_id=self.run)[0])
        status, _ = browser.send("POST", f"/cases/{target}/reveal", {"replay_id": self.run},
                                 {"Idempotency-Key": new_key()})
        self.assertEqual(409, status)
        status, _ = browser.send("POST", f"/cases/{target}/decisions",
                                 {"replay_id": self.run, "action": "investigate", "reason": "   "},
                                 {"Idempotency-Key": new_key()})
        self.assertEqual(422, status)
        body = self.get(f"/cases/{target}/investigation", replay_id=self.run)[1]
        self.assertEqual([], body["case_history"])
        status, decision = browser.send("POST", f"/cases/{target}/decisions",
                                        {"replay_id": self.run, "action": "investigate",
                                         "reason": "Amount is far above this card's usual."},
                                        {"Idempotency-Key": new_key()})
        self.assertEqual(200, status, decision)
        status, revealed = browser.send("POST", f"/cases/{target}/reveal", {"replay_id": self.run},
                                        {"Idempotency-Key": new_key()})
        self.assertEqual(200, status, revealed)
        body = self.get(f"/cases/{target}/investigation", replay_id=self.run)[1]
        _no_outcome(self, body)
        self.assertEqual(["decision_saved", "outcome_revealed"], [e["event_type"] for e in body["case_history"]])
        for event in body["case_history"]:
            self.assertEqual((case["provenance"]["model_version"], case["provenance"]["model_hash"],
                              case["provenance"]["policy_version"], case["provenance"]["policy_hash"]),
                             (event["model_version"], event["model_hash"], event["policy_version"],
                              event["policy_hash"]))
        self.assertEqual("investigate", body["case_history"][0]["action"])
        self.assertEqual(decision["decision_id"], body["case_history"][1]["decision_id"])
        self.assertTrue(body["decision_saved"] and body["outcome_revealed"])
        with connect(HISTORICAL_DSN) as connection:
            labels_after = connection.execute(
                "SELECT transaction_id, historical_outcome FROM restricted_transaction_outcomes ORDER BY 1").fetchall()
        self.assertEqual(labels_before, labels_after)


class LocalCheckScriptTests(InvestigationCase):
    def test_the_laptop_check_script_passes_every_released_case(self):
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
        import investigation_check
        self.historical_cases()
        checked, passing, failures, examples = investigation_check.check_replay(self.service, UUID(self.run))
        self.assertEqual((5, 5, {}, []), (checked, passing, dict(failures), examples))


class LocalCheckTargetTests(InvestigationCase):
    """The laptop check opens the database it was asked for, only reads it, and names it.

    REVIEWBOUND_DATABASE_URL is often set on a developer's computer. It once won over --database,
    so asking for one database checked another.
    """

    def setUp(self):
        super().setUp()
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
        import investigation_check
        import local_app
        self.script = investigation_check
        settings = {"REVIEWBOUND_LOCAL_POSTGRES_PORT": "55441", "REVIEWBOUND_LOCAL_POSTGRES_PASSWORD": "unused"}
        patcher = patch.object(local_app, "local_settings", return_value=settings)
        patcher.start()
        self.addCleanup(patcher.stop)

    def environment(self, **values):
        kept = {k: v for k, v in os.environ.items()
                if k not in ("REVIEWBOUND_DATABASE_URL", "REVIEWBOUND_LOCAL_POSTGRES_URL")}
        return patch.dict(os.environ, {**kept, **values}, clear=True)

    def run_script(self, *words):
        printed = io.StringIO()
        with redirect_stdout(printed):
            code = self.script.main(list(words))
        return code, printed.getvalue()

    def test_a_named_database_wins_over_the_environment(self):
        with self.environment(REVIEWBOUND_DATABASE_URL="postgresql://someone@127.0.0.1:55443/another"):
            target = conninfo_to_dict(self.script.target_dsn("reviewbound_acceptance"))
        self.assertEqual(("reviewbound_acceptance", "55441"), (target["dbname"], target["port"]))

    def test_without_a_name_the_environment_is_used_and_then_the_app_database(self):
        with self.environment(REVIEWBOUND_DATABASE_URL="postgresql://someone@127.0.0.1:55443/another"):
            target = conninfo_to_dict(self.script.target_dsn(None))
        self.assertEqual(("another", "55443"), (target["dbname"], target["port"]))
        with self.environment():
            self.assertEqual("reviewbound_app", conninfo_to_dict(self.script.target_dsn(None))["dbname"])

    def test_the_whole_command_checks_the_named_database_and_says_which(self):
        self.historical_cases()
        name = conninfo_to_dict(HISTORICAL_DSN)["dbname"]
        with self.environment(REVIEWBOUND_DATABASE_URL=DEMO_DSN, REVIEWBOUND_LOCAL_POSTGRES_URL=HISTORICAL_DSN):
            code, printed = self.run_script("--database", name, "--replay", self.run)
        self.assertEqual(0, code, printed)
        self.assertIn(f"Database: {name} on ", printed.splitlines()[0])
        self.assertIn(f"PASS replay {self.run}: 5 released cases checked, 5 with every check passing", printed)

    def test_a_replay_not_played_to_its_end_is_incomplete_unless_asked_for(self):
        name = conninfo_to_dict(HISTORICAL_DSN)["dbname"]
        with self.environment(REVIEWBOUND_LOCAL_POSTGRES_URL=HISTORICAL_DSN):
            code, printed = self.run_script("--database", name, "--replay", self.run)
            self.assertEqual(1, code, printed)
            self.assertIn(f"INCOMPLETE replay {self.run}:", printed)
            self.assertIn("saved cases not released yet", printed)
            code, printed = self.run_script("--database", name, "--replay", self.run, "--released-only")
        self.assertEqual(0, code, printed)
        self.assertIn(f"PASS replay {self.run}:", printed)

    def test_the_check_cannot_write(self):
        with self.environment(REVIEWBOUND_LOCAL_POSTGRES_URL=HISTORICAL_DSN):
            dsn = self.script.target_dsn(conninfo_to_dict(HISTORICAL_DSN)["dbname"])
        with connect(dsn) as connection, self.assertRaises(ReadOnlySqlTransaction):
            connection.execute("DELETE FROM replay_runs")

    def test_another_database_answering_is_refused(self):
        with self.environment(REVIEWBOUND_LOCAL_POSTGRES_URL=HISTORICAL_DSN), \
                patch.object(self.script, "opened_database", return_value="another"):
            code, printed = self.run_script("--database", conninfo_to_dict(HISTORICAL_DSN)["dbname"])
        self.assertEqual(1, code)
        self.assertTrue(printed.startswith("REFUSED"), printed)
        self.assertNotIn("PASS", printed)

    def test_a_database_that_cannot_be_reached_gives_one_plain_line(self):
        with self.environment(REVIEWBOUND_LOCAL_POSTGRES_URL=HISTORICAL_DSN):
            code, printed = self.run_script("--database", "reviewbound_not_there")
        self.assertEqual(1, code)
        self.assertEqual(1, len(printed.splitlines()), printed)
        self.assertTrue(printed.startswith("REFUSED could not open database reviewbound_not_there on "), printed)


class ChecksFindMismatchesTests(InvestigationCase):
    """Each consistency check fails when the record it guards is changed."""

    def case_and_owner(self):
        case = self.historical_cases()[0]
        replay, rec = UUID(self.run), UUID(case["recommendation_id"])
        full = self.service.cases.get_case(replay, rec)
        with connect(HISTORICAL_DSN) as connection:
            owner = self.service._explanation_owner(connection, replay, rec)
        full["score_id"] = owner.pop("case_score_id")
        return full, owner

    def failed(self, case, owner, synthetic=False):
        facts = inv.facts_evidence(case["permitted_facts"], case["missing_fields"], synthetic)
        return {c.check for c in inv.consistency_checks(case, owner, facts, synthetic) if not c.passed}

    def test_the_untouched_case_passes(self):
        case, owner = self.case_and_owner()
        self.assertEqual(set(), self.failed(case, owner))

    def test_a_changed_fact_is_found(self):
        case, owner = self.case_and_owner()
        case["permitted_facts"]["TransactionAmt"] += 1
        self.assertEqual({"facts_match_explanation"}, self.failed(case, owner))

    def test_a_wrong_missing_count_is_found(self):
        case, owner = self.case_and_owner()
        case["missing_fields"] = case["missing_fields"][1:]
        self.assertIn("missing_count", self.failed(case, owner))

    def test_a_changed_contribution_is_found(self):
        case, owner = self.case_and_owner()
        case["explanation"] = copy.deepcopy(case["explanation"])
        case["explanation"]["groups"][0]["contribution"] += 0.5
        # The changed part is now among the strongest raises but is not a saved top reason, so the
        # top reasons check finds it too (finding 2 of 28 December 2026).
        self.assertEqual({"explanation_digest", "contributions_add_up", "top_reasons_are_saved_parts"},
                         self.failed(case, owner))

    def test_a_changed_score_is_found(self):
        case, owner = self.case_and_owner()
        case["risk_score"] += 0.001
        self.assertEqual({"score_matches_explanation"}, self.failed(case, owner))

    def test_another_cases_explanation_is_found(self):
        case, owner = self.case_and_owner()
        other = self.historical_cases()[1]
        owner = {**owner, "recommendation_id": UUID(other["recommendation_id"])}
        self.assertEqual({"explanation_belongs_to_case"}, self.failed(case, owner))
        self.assertEqual({"explanation_belongs_to_case"},
                         self.failed(case, {**self.case_and_owner()[1], "id_matches": False}))
        self.assertEqual({"explanation_belongs_to_case"},
                         self.failed(case, {**self.case_and_owner()[1], "model_hash": "0" * 64}))


class DemoInvestigationTests(DemoSessionCase):
    def test_the_demo_names_the_points_formula_and_counts_only_recorded_facts_as_missing(self):
        browser, session, run, cases = self.visitor()
        for case_id in cases:
            status, case = browser.send("GET", f"/demo/runs/{run}/cases/{case_id}")
            self.assertEqual(200, status, case)
            status, body = browser.send("GET", f"/demo/runs/{run}/cases/{case_id}/investigation")
            self.assertEqual(200, status, body)
            self.assertEqual("synthetic", body["evidence_source"])
            self.assertTrue(body["consistent"], body["checks"])
            statuses = {fact["field"]: fact["status"] for fact in body["facts"]}
            self.assertEqual("not_recorded", statuses["card2"])
            self.assertEqual(sorted(case["missing_fields"]),
                             sorted(f for f, s in statuses.items() if s == "missing"))
            texts = [s["text"] for s in body["brief"]["sentences"]] + [r["sentence"] for r in body["reasons"]]
            self.assertIn("points formula", texts[0])
            self.assertNotIn("model", " ".join(texts).lower())
            self.assertEqual(set(), inv.words_used(texts))
            self.assertEqual(case["risk_score"], body["risk_score"])
            groups = {g["group"]: g for g in case["explanation"]["groups"]}
            for item in body["behaviour"]:
                self.assertEqual(groups[item["key"]]["actual_value"], item["value"])
            _no_outcome(self, body)

    def test_the_demo_next_case_and_another_visitors_run(self):
        browser, session, run, cases = self.visitor()
        status, body = browser.send("GET", f"/demo/runs/{run}/next-case")
        self.assertEqual((200, cases[0], 2), (status, body["recommendation_id"], body["undecided_cases"]))
        self.assertEqual(200, browser.decide(run, cases[0])[0])
        body = browser.send("GET", f"/demo/runs/{run}/next-case")[1]
        self.assertEqual(cases[1], body["recommendation_id"])
        stranger, _, _, _ = self.visitor()
        for path in (f"/demo/runs/{run}/next-case", f"/demo/runs/{run}/cases/{cases[0]}/investigation"):
            status, refused = stranger.send("GET", path)
            self.assertEqual((404, "not_found"), (status, refused["code"]))

    def test_the_demo_still_reveals_only_after_a_decision(self):
        browser, session, run, cases = self.visitor()
        status, body = browser.reveal(run, cases[0])
        self.assertEqual(409, status)
        status, body = browser.decide(run, cases[0], reason=" ")
        self.assertEqual(422, status)
        self.assertEqual(200, browser.decide(run, cases[0])[0])
        self.assertEqual(200, browser.reveal(run, cases[0])[0])
        status, body = browser.send("GET", f"/demo/runs/{run}/cases/{cases[0]}/investigation")
        _no_outcome(self, body)
        self.assertEqual(["decision_saved", "outcome_revealed"], [e["event_type"] for e in body["case_history"]])


class SentenceRulesTests(unittest.TestCase):
    def test_numbers_are_written_one_way(self):
        self.assertEqual(["117", "49.5", "0.1235", "3"],
                         [inv.number_text(117.0), inv.number_text(49.5), inv.number_text(0.12345, 4),
                          inv.number_text(3)])

    def test_missing_values_get_their_own_sentence(self):
        item = {"group": "addr1", "display_name": "addr1 masked attribute", "contribution": 0.3,
                "actual_value": None, "missing": True}
        explanation = {"top_positive": [item], "top_negative": []}
        reason = inv.strongest_reasons(explanation, synthetic=False)[0]
        self.assertEqual("addr1 masked attribute was missing. Its absence raised the ranking score by 0.3.",
                         reason.sentence)

    def test_the_verdict_word_check_catches_each_word(self):
        for word in inv.WORDS_NEVER_USED:
            self.assertEqual({word}, inv.words_used([f"This payment is {word}."]))


if __name__ == "__main__":
    unittest.main()
