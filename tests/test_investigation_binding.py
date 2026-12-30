"""FA-14, the owner's local findings of 28 December 2026 on the record checks (findings 2, 3 and 6).

2. "Removing the strongest explanation reason and recomputing the digest passed all 62 tested
   cases." The top reasons were only checked to be saved parts, not to be the strongest ones.
3. "Forged copied explanations were detected in only 54 of 62 cases." Another case's explanation,
   given this case's ids, a correct id and a recomputed digest, passed every check when the two
   payments had the same facts and the same score: repeated payments on one card, as real bursts
   are, which a tree model scores the same. Only their history values differ, and those were only
   checked against a lower bound.
6. "Investigation verification can report success despite incomplete required coverage."

Each finding is reproduced here on invented data with the real shape: explanations made by
core/explanations.py from point-in-time vectors made by core/features.py (all sixteen groups,
repeated card keys, same-second payments, missing values and tied scores). Public CI only.

Uses the T2b demo and historical databases (REVIEWBOUND_T2B_DEMO_TEST_DATABASE_URL and
REVIEWBOUND_T2B_HISTORICAL_TEST_DATABASE_URL), as tests/test_demo_sessions.py does.
"""

from __future__ import annotations

from contextlib import redirect_stdout
import copy
import io
import math
import sys
from pathlib import Path
import unittest
from unittest.mock import patch
from uuid import UUID

from psycopg.conninfo import conninfo_to_dict

from api.db import connect
from api.repositories.explanations import ExplanationRecord, ExplanationRepository
from api.repositories.replay import persist_snapshot
from api.services.case_queries import CaseQueryService
from api.services.investigation import InvestigationService
from core import investigation as inv
from core.explanations import explain_native_contributions
from core.features import batch_features
from core.model_catalog import A0_FEATURE_VERSION
from core.review_policy import allocate_daily
from pipeline.prepare_replay import Provenance, ReplayDeclaration, ReplayEvent
from test_demo_sessions import DEMO_DSN, HISTORICAL_DSN, DemoSessionCase
from test_explanation_validation import CHECK_NAMES, with_explanation
from test_investigation import advance

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import investigation_check  # noqa: E402

# One transformed column per input group, as the frozen preprocessor gives (one-hot columns map
# back to their group, the missing indicator to addr1).
FEATURES = (
    "numeric__TransactionAmt", "numeric__card1_prior_count", "numeric__card1_prior_mean_amount",
    "numeric__proxy_prior_count", "numeric__proxy_prior_mean_amount", "categorical__ProductCD_W",
    "categorical__card4_visa", "categorical__card6_debit", "missing__missingindicator_addr1",
    "categorical__P_emaildomain_burst.test", "categorical__card5_226",
)
BASE = -6.0
PER_DAY = 1000


def _contributions(vector):
    """Step functions of the inputs, as a tree model's are: nearby values score the same."""
    amount, count = vector["TransactionAmt"], vector["card1_prior_count"]
    mean, proxy = vector["card1_prior_mean_amount"], vector["proxy_prior_count"]
    return (
        2.0 if amount is not None and amount >= 400 else -0.5,
        -0.25 if count is None else 1.0 if count >= 3 else 0.25 if count else -0.125,
        0.5 if mean is not None and mean >= 300 else 0.0,
        -0.2 if proxy is None else 0.75 if proxy >= 2 else -0.1,
        0.125 if vector["proxy_prior_mean_amount"] is None else -0.0625,
        0.375 if vector["ProductCD"] == "W" else -0.375,
        0.0625 if vector["card4"] == "visa" else -0.0625,
        0.0,
        0.5 if vector["addr1"] is None else -0.25,
        0.25 if vector["P_emaildomain"] == "burst.test" else -0.125,
        2.0 if vector["card5"] == "226" else 0.0,
    )


def _background(index):
    return {
        "TransactionAmt": float(10 + (index * 37) % 450), "ProductCD": "W" if index % 3 else "C",
        "card1": str(2000 + index % 211), "card2": None if index % 4 else "150.0", "card3": "150.0",
        "card4": "visa" if index % 2 else "mastercard", "card5": None, "card6": "debit",
        "addr1": None if index % 9 == 0 else str(200 + index % 5), "addr2": "87.0",
        "P_emaildomain": "example.test" if index % 6 else None, "R_emaildomain": None,
    }


BURST = {"TransactionAmt": 450.0, "ProductCD": "W", "card1": "4444", "card2": None, "card3": "150.0",
         "card4": "visa", "card5": None, "card6": "debit", "addr1": "299", "addr2": "87.0",
         "P_emaildomain": "burst.test", "R_emaildomain": None}
# A burst with no card1: no history at all, so every copy among them is the same explanation.
NO_CARD = {**BURST, "card1": None, "TransactionAmt": 470.0, "addr1": None, "card5": "226"}


def _rows():
    """Two invented days of PER_DAY payments, nine seconds apart. Each day has a burst of identical
    payments on one card at different seconds, three of them in one second, one more on the same
    card with another amount, and two identical payments with card1 missing."""
    rows = []
    for day in (102, 103):
        start = day * 86_400
        special = {offset: BURST for offset in (10, 100, 190, 280, 370, 460, 461, 462)}
        special[463] = {**BURST, "TransactionAmt": 460.0}  # Same leaf, other amount: facts differ.
        special[600] = special[700] = NO_CARD
        for offset in range(PER_DAY):
            # Offsets 461 and 462 share offset 460's second.
            second = 460 * 9 if offset in (461, 462) else offset * 9
            rows.append({"TransactionID": day * 100_000 + offset, "TransactionDT": start + second,
                         **(special.get(offset) or _background(day * 10_000 + offset))})
    return rows


def binding_run(dsn, key="binding-test", released=True):
    rows = _rows()
    vectors = batch_features(rows)
    events, explained = [], {}
    for ordinal, (row, vector) in enumerate(zip(rows, vectors), start=1):
        contributions = _contributions(vector)
        margin = BASE + math.fsum(contributions)
        facts = {name: row[name] for name in inv.FACT_FIELDS}
        missing = tuple(name for name, value in facts.items() if value is None)
        events.append(ReplayEvent(row["TransactionID"], row["TransactionDT"], row["TransactionDT"] // 86_400,
                                  facts, missing, {}, 0, ordinal, 1.0 / (1.0 + math.exp(-margin))))
        explained[row["TransactionID"]] = (vector, contributions, margin)
    selections = allocate_daily(({"TransactionID": e.transaction_id, "TransactionDT": e.transaction_dt,
                                  "score": e.risk_score} for e in events), "0.01", closed_before=104 * 86_400)
    provenance = Provenance("a" * 64, "b" * 64, A0_FEATURE_VERSION, "c" * 64, "invented-preprocessor",
                            "d" * 64, "invented-model", "e" * 64, "f" * 64)
    saved = persist_snapshot(dsn, ReplayDeclaration(key, "smoke", 102, 103, 2, len(events), len(events)),
                             key, events, selections, provenance)
    repository = ExplanationRepository(dsn)
    names = ("source_hash", "feature_version", "feature_hash", "preprocessor_version",
             "preprocessor_hash", "model_version", "model_hash")
    records = []
    for target in repository.targets(saved.replay_id):
        vector, contributions, margin = explained[target.transaction_id]
        explanation = explain_native_contributions(FEATURES, (*contributions, BASE), vector, raw_margin=margin)
        records.append(ExplanationRecord.from_explanation(
            target.replay_id, target.recommendation_id, target.score_id, explanation,
            **{name: getattr(target, name) for name in names}))
    repository.persist(records)
    if released:
        advance(dsn, saved.replay_id, len(events))
    return saved.replay_id


def content(explanation):
    return {key: value for key, value in explanation.items() if key != "content_digest"}


class BindingCase(DemoSessionCase):
    synthetic = False

    def setUp(self):
        super().setUp()
        self.replay = binding_run(HISTORICAL_DSN)
        self.service = InvestigationService(CaseQueryService(HISTORICAL_DSN))
        self.ids = [item["recommendation_id"] for item in self.service.cases.list_cases(self.replay, 200, 0).items]

    def case_and_owner(self, recommendation, service=None, replay=None):
        service, replay = service or self.service, replay or self.replay
        case = service.cases.get_case(replay, UUID(str(recommendation)))
        with connect(service.cases.dsn) as connection:
            owner = service._explanation_owner(connection, replay, UUID(str(recommendation)))
        case["score_id"] = owner.pop("case_score_id")
        return case, owner

    def failed(self, case, owner, synthetic=None):
        synthetic = self.synthetic if synthetic is None else synthetic
        facts = inv.facts_evidence(case["permitted_facts"], case["missing_fields"], synthetic)
        return {c.check for c in inv.consistency_checks(case, owner, facts, synthetic) if not c.passed}


class ContractTests(unittest.TestCase):
    def test_the_a0_feature_version_and_history_inputs_are_a0s(self):
        from pipeline.preprocess import HISTORY_NUMERIC_FIELDS
        self.assertEqual(A0_FEATURE_VERSION, inv.A0_FEATURE_VERSION)
        self.assertEqual(set(HISTORY_NUMERIC_FIELDS), set(inv.HISTORICAL_BEHAVIOUR))
        self.assertEqual(CHECK_NAMES, list(inv.REQUIRED_CHECKS))


class RealShapedRunTests(BindingCase):
    def test_the_run_has_the_shapes_the_findings_need_and_every_case_passes(self):
        self.assertEqual(20, len(self.ids))
        cases = [self.case_and_owner(item) for item in self.ids]
        keys = [case["permitted_facts"]["card1"] for case, _ in cases]
        self.assertGreaterEqual(keys.count("4444"), 6)
        self.assertGreaterEqual(keys.count(None), 2)
        for case, owner in cases:
            self.assertEqual(set(inv.HISTORICAL_GROUPS), {g["group"] for g in case["explanation"]["groups"]})
            self.assertEqual(set(), self.failed(case, owner), case["transaction_id"])
            status = self.service.investigation(self.replay, case["recommendation_id"])
            self.assertTrue(status["consistent"])


class StrongestReasonTests(BindingCase):
    """Finding 2: the top reasons must be the strongest saved parts, in order, not any subset."""

    def test_removing_the_strongest_reason_is_found_in_every_case(self):
        for recommendation in self.ids:
            case, owner = self.case_and_owner(recommendation)
            for side in ("top_positive", "top_negative"):
                if not case["explanation"][side]:
                    continue
                removed = copy.deepcopy(case["explanation"])
                removed[side] = removed[side][1:]
                self.assertEqual({"top_reasons_are_saved_parts"},
                                 self.failed(*with_explanation(case, owner, removed)), (recommendation, side))

    def test_reordered_or_weaker_top_reasons_are_found(self):
        case, owner = self.case_and_owner(self.ids[0])
        explanation = case["explanation"]
        self.assertGreater(len(explanation["top_positive"]), 1)
        swapped = copy.deepcopy(explanation)
        swapped["top_positive"][0], swapped["top_positive"][1] = swapped["top_positive"][1], swapped["top_positive"][0]
        self.assertEqual({"top_reasons_are_saved_parts"}, self.failed(*with_explanation(case, owner, swapped)))
        groups = {g["group"]: g for g in explanation["groups"]}
        shown = {g["group"] for g in explanation["top_positive"]}
        weaker = next((g for g in explanation["groups"] if g["group"] not in shown and g["contribution"] > 0), None)
        if weaker is None:  # Every positive part is shown; drop the weakest shown instead.
            replaced = copy.deepcopy(explanation)
            replaced["top_positive"] = replaced["top_positive"][:-1]
        else:
            replaced = copy.deepcopy(explanation)
            replaced["top_positive"][0] = dict(groups[weaker["group"]])
        self.assertEqual({"top_reasons_are_saved_parts"}, self.failed(*with_explanation(case, owner, replaced)))


class CopiedExplanationTests(BindingCase):
    """Finding 3: a copy of another case's explanation, given this case's ids, the id the repository
    would give it and a recomputed digest, is found whenever its content differs from this case's
    own. A copy with the same content is no change; that happens only for two payments with the
    same facts, the same history and the same score: the same second on one card, or no card1."""

    def test_every_copy_that_changes_the_explanation_is_found(self):
        cases = {item: self.case_and_owner(item) for item in self.ids}
        changed = same = 0
        escaped = []
        same_facts_and_score = 0
        for target, (case, owner) in cases.items():
            for source, (other, _) in cases.items():
                if source == target:
                    continue
                if (other["permitted_facts"], other["risk_score"]) == (case["permitted_facts"], case["risk_score"]):
                    same_facts_and_score += 1
                copied, copied_owner = with_explanation(case, owner, other["explanation"])
                self.assertTrue(copied_owner["id_matches"])
                failed = self.failed(copied, copied_owner)
                if content(other["explanation"]) == content(case["explanation"]):
                    same += 1
                    self.assertEqual(set(), failed)
                    self.assertEqual(other["transaction_dt"] == case["transaction_dt"]
                                     or other["permitted_facts"]["card1"] is None, True)
                    continue
                changed += 1
                if not failed:
                    escaped.append((other["transaction_id"], case["transaction_id"]))
        # The invented run holds the pairs the owner's copies escaped with.
        self.assertGreater(same_facts_and_score - same, 10)
        self.assertGreater(same, 0)
        self.assertEqual([], escaped, f"{len(escaped)} of {changed} changing copies escaped")

    def test_a_burst_copy_fails_on_the_card_history_against_the_other_burst_payments(self):
        cases = [self.case_and_owner(item) for item in self.ids]
        burst = [(c, o) for c, o in cases if c["permitted_facts"] == BURST]
        tied = max({c["risk_score"] for c, _ in burst}, key=lambda score: sum(c["risk_score"] == score for c, _ in burst))
        burst = sorted(((c, o) for c, o in burst if c["risk_score"] == tied), key=lambda pair: pair[0]["transaction_dt"])
        self.assertGreater(burst[-1][0]["transaction_dt"], burst[0][0]["transaction_dt"])
        # The later payment's longer history copied onto the earlier one: above this run's own
        # count, so the lower bound alone allowed it.
        (first, first_owner), (later, _) = burst[0], burst[-1]
        self.assertEqual((first["permitted_facts"], first["risk_score"]),
                         (later["permitted_facts"], later["risk_score"]))
        copied, copied_owner = with_explanation(first, first_owner, later["explanation"])
        checks = {c.check: c for c in inv.consistency_checks(
            copied, copied_owner, inv.facts_evidence(copied["permitted_facts"], copied["missing_fields"], False),
            False)}
        self.assertEqual({"inputs_match_case"}, {n for n, c in checks.items() if not c.passed})
        self.assertIn("card1_prior_count", checks["inputs_match_case"].detail)
        self.assertIn("other cases of this run with the same card", checks["inputs_match_case"].detail)


class CoverageTests(BindingCase):
    """Finding 6: the laptop check passes only when every released case was checked and every
    required check ran and passed, with every input the source's contract defines compared."""

    def run_script(self, *words):
        name = conninfo_to_dict(HISTORICAL_DSN)["dbname"]
        printed = io.StringIO()
        with patch.dict("os.environ", {"REVIEWBOUND_DATABASE_URL": HISTORICAL_DSN}), redirect_stdout(printed):
            code = investigation_check.main(list(words) or ["--replay", str(self.replay)])
        self.assertIn(f"Database: {name}", printed.getvalue().splitlines()[0])
        return code, printed.getvalue()

    def test_the_complete_run_passes(self):
        checked, passing, failures, examples = investigation_check.check_replay(self.service, self.replay)
        self.assertEqual((20, 20, {}, []), (checked, passing, dict(failures), examples))
        code, printed = self.run_script()
        self.assertEqual(0, code, printed)
        self.assertIn(f"PASS replay {self.replay}: 20 released cases checked, 20 with every check passing",
                      printed)

    def test_a_released_case_left_unchecked_is_not_a_pass(self):
        real = CaseQueryService.list_cases

        def short(service, replay_id, limit, offset):
            page = real(service, replay_id, limit, offset)
            return page.__class__(**{**page.__dict__, "items": page.items[1:]})
        with patch.object(CaseQueryService, "list_cases", short):
            checked, passing, failures, _ = investigation_check.check_replay(self.service, self.replay)
            code, printed = self.run_script()
        self.assertEqual((19, 19), (checked, passing))
        self.assertEqual({"released_case_not_checked": 1}, dict(failures))
        self.assertEqual(1, code)
        self.assertNotIn("PASS", printed)

    def test_a_case_checked_twice_is_not_a_pass(self):
        real = CaseQueryService.list_cases

        def doubled(service, replay_id, limit, offset):
            page = real(service, replay_id, limit, offset)
            return page.__class__(**{**page.__dict__, "items": [*page.items, page.items[0]]})
        with patch.object(CaseQueryService, "list_cases", doubled):
            _, _, failures, _ = investigation_check.check_replay(self.service, self.replay)
        self.assertEqual({"case_checked_twice": 1}, dict(failures))

    def test_a_required_check_that_did_not_run_is_not_a_pass(self):
        real = inv.consistency_checks

        def fewer(*args, **kwargs):
            return tuple(c for c in real(*args, **kwargs) if c.check != "inputs_match_case")
        with patch.object(inv, "consistency_checks", fewer):
            checked, passing, failures, examples = investigation_check.check_replay(self.service, self.replay)
            code, printed = self.run_script()
        self.assertEqual((20, 0), (checked, passing))
        self.assertEqual({"required_check_not_run": 20}, dict(failures))
        self.assertIn("inputs_match_case", examples[0])
        self.assertEqual(1, code)
        self.assertNotIn("PASS", printed)

    def test_an_a0_explanation_without_every_history_value_is_not_a_pass(self):
        """An A0 explanation carries all sixteen input groups. One without a history value passes
        the API's lenient shape rule, but the laptop check has then not compared that value."""
        case, owner = self.case_and_owner(self.ids[0])
        absent = copy.deepcopy(case["explanation"])
        dropped = next(g for g in absent["groups"] if g["group"] == "proxy_prior_mean_amount")
        absent["groups"].remove(dropped)
        absent["base_value"] += dropped["contribution"]
        for side in ("top_positive", "top_negative"):
            absent[side] = [g for g in absent[side] if g["group"] != "proxy_prior_mean_amount"]
        copied, copied_owner = with_explanation(case, owner, absent)
        investigation = inv.investigate(copied, copied_owner, False)
        self.assertTrue(investigation.consistent)
        self.assertEqual(["history_value_not_compared: proxy_prior_mean_amount"],
                         investigation.extra["coverage"]["problems"])
        whole = inv.investigate(case, owner, False)
        self.assertEqual([], whole.extra["coverage"]["problems"])

    def test_a_replay_with_no_released_case_is_not_a_pass(self):
        unplayed = binding_run(HISTORICAL_DSN, "binding-unplayed", released=False)
        code, printed = self.run_script("--replay", str(unplayed))
        self.assertEqual(1, code)
        self.assertNotIn("PASS", printed)
        self.assertIn("no released case", printed)

    def test_the_api_answer_keeps_its_shape(self):
        body = self.service.investigation(self.replay, UUID(str(self.ids[0])))
        self.assertNotIn("extra", body)
        self.assertNotIn("coverage", body)
        self.assertEqual(CHECK_NAMES, [c["check"] for c in body["checks"]])


class DemoCoverageTests(DemoSessionCase):
    def test_the_demo_passes_only_when_the_whole_formula_was_worked_out(self):
        from test_demo_sessions import Browser
        browser = Browser(self.app)
        status, session = browser.start()
        self.assertEqual(200, status, session)
        replay = UUID(session["current_run"]["replay_id"])
        service = InvestigationService(CaseQueryService(DEMO_DSN))
        checked, passing, failures, _ = investigation_check.check_replay(service, replay)
        self.assertEqual((checked, {}), (passing, dict(failures)))
        self.assertGreater(checked, 0)
        with patch("api.services.investigation.fixture_sha256", return_value="0" * 64):
            checked, passing, failures, examples = investigation_check.check_replay(service, replay)
        self.assertEqual((0, {"formula_not_worked_out_in_full": checked}), (passing, dict(failures)))

    def test_removing_the_strongest_demo_reason_is_found(self):
        from test_demo_sessions import Browser, cases_of
        browser = Browser(self.app)
        status, session = browser.start()
        replay = UUID(session["current_run"]["replay_id"])
        service = InvestigationService(CaseQueryService(DEMO_DSN))
        seen = 0
        for recommendation in cases_of(session):
            case = service.cases.get_case(replay, UUID(str(recommendation)))
            with connect(DEMO_DSN) as connection:
                owner = service._explanation_owner(connection, replay, UUID(str(recommendation)))
            case["score_id"] = owner.pop("case_score_id")
            for side in ("top_positive", "top_negative"):
                if not case["explanation"][side]:
                    continue
                removed = copy.deepcopy(case["explanation"])
                removed[side] = removed[side][1:]
                forged, forged_owner = with_explanation(case, owner, removed)
                facts = inv.facts_evidence(forged["permitted_facts"], forged["missing_fields"], True)
                failed = {c.check for c in inv.consistency_checks(forged, forged_owner, facts, True) if not c.passed}
                self.assertEqual({"top_reasons_are_saved_parts"}, failed, side)
                seen += 1
        self.assertGreater(seen, 0)
