"""Step 4 of D-028 (WP-4 part B, item 1; T4 and FA-29): the debrief of a completed run.

For both sources: what the saved review list found, the reviews that were not needed, the
missed cases, a few examples of each, and the same counts at the four budgets. Nothing before
completion, and only for the run's owner. Public CI only: every payment is invented.

Uses the T2b demo and historical databases (REVIEWBOUND_T2B_DEMO_TEST_DATABASE_URL and
REVIEWBOUND_T2B_HISTORICAL_TEST_DATABASE_URL), as tests/test_demo_sessions.py does.

Every figure is worked out again here from the saved rows, with the shared allocator called
once per budget, and compared with the answer.
"""

from __future__ import annotations

from decimal import Decimal
import json
from pathlib import Path
import re
import unittest
from uuid import uuid4

from api.db import connect
from api.main import create_app
from api.repositories.replay import persist_snapshot
from core import debrief as core_debrief
from core.review_policy import allocate_daily
from pipeline.demo_fixture import DEMO_LABELLED_IDS
from pipeline.prepare_replay import Provenance, ReplayDeclaration, ReplayEvent
from test_demo_sessions import DEMO_DSN, HISTORICAL_DSN, Browser, DemoSessionCase, new_key

ROOT = Path(__file__).resolve().parents[1]
BUDGETS = ("0.005", "0.01", "0.02", "0.05")
DAYS = {102: 250, 103: 400, 104: 150}
DEMO_WORDS = ("fraud", "ieee", "lightgbm", "historical", "uncalibrated", "saving", "probability")


def _facts(index: int) -> dict:
    return {
        "TransactionAmt": float(5 + index % 41), "ProductCD": "W" if index % 3 else "C",
        "card1": str(2000 + index % 11), "card2": None, "card3": None, "card4": "visa",
        "card5": None, "card6": "debit", "addr1": None if index % 6 == 0 else str(200 + index % 4),
        "addr2": None, "P_emaildomain": "example.test", "R_emaildomain": None,
    }


def invented_replay(dsn: str, key: str = "debrief-test") -> str:
    """Three invented days (250, 400 and 150 payments). Scores repeat, so ties are decided by the
    shared rule. Positives sit at the top, in the middle and near the bottom of each day."""
    events, ordinal = [], 0
    for day, size in DAYS.items():
        for position in range(size):
            ordinal += 1
            score = round(((position * 37) % size) / size, 2)  # Two decimals: many ties.
            outcome = int(position % 23 == 0 or (position * 37) % size in (size - 1, size - 3))
            facts = _facts(ordinal)
            missing = tuple(name for name, value in facts.items() if value is None)
            events.append(ReplayEvent(90_000 + ordinal, day * 86_400 + position // 2, day, facts,
                                      missing, {}, outcome, ordinal, score))
    selections = allocate_daily(
        ({"TransactionID": e.transaction_id, "TransactionDT": e.transaction_dt, "score": e.risk_score}
         for e in events), "0.01", closed_before=105 * 86_400)
    provenance = Provenance("a" * 64, "b" * 64, "invented-inputs", "c" * 64, "invented-preprocessor",
                            "d" * 64, "invented-model", "e" * 64, "f" * 64)
    saved = persist_snapshot(dsn, ReplayDeclaration(key, "smoke", 102, 104, 3, ordinal, ordinal),
                             key, events, selections, provenance)
    return str(saved.replay_id)


def advance(dsn: str, replay_id: str, target: int) -> None:
    with connect(dsn) as connection:
        cursor = connection.execute("SELECT playback_cursor FROM replay_runs WHERE replay_id=%s",
                                    (replay_id,)).fetchone()[0]
        for step in range(cursor + 1, target + 1):
            connection.execute("UPDATE replay_runs SET playback_cursor=%s WHERE replay_id=%s",
                               (step, replay_id))


def saved_rows(dsn: str, replay_id: str) -> list[dict]:
    """Every payment of the run with its saved score, queue place, decision and outcome."""
    with connect(dsn) as connection:
        rows = connection.execute("""
            SELECT rt.transaction_id, rt.transaction_dt, sr.risk_score, ro.historical_outcome,
                   cr.recommendation_id, cr.daily_rank, ad.action, rt.permitted_facts,
                   rt.missing_fields, rt.relative_day, rt.event_ordinal
              FROM replay_transactions rt
              JOIN score_records sr USING (replay_id, transaction_id)
              JOIN restricted_transaction_outcomes ro USING (replay_id, transaction_id)
              LEFT JOIN case_recommendations cr USING (replay_id, transaction_id)
              LEFT JOIN analyst_decisions ad
                ON ad.replay_id = cr.replay_id AND ad.recommendation_id = cr.recommendation_id
             WHERE rt.replay_id = %s ORDER BY rt.event_ordinal""", (replay_id,)).fetchall()
    names = ("transaction_id", "transaction_dt", "risk_score", "outcome", "recommendation_id",
             "daily_rank", "action", "permitted_facts", "missing_fields", "relative_day",
             "event_ordinal")
    return [dict(zip(names, row)) for row in rows]


def recompute(rows: list[dict]) -> dict:
    """The debrief's figures from saved rows alone, with allocate_daily called for each budget."""
    positives = {r["transaction_id"] for r in rows if r["outcome"] == 1}
    queue = {r["transaction_id"] for r in rows if r["recommendation_id"] is not None}
    closed = (max(r["transaction_dt"] for r in rows) // 86_400 + 1) * 86_400
    budgets = []
    for budget in BUDGETS:
        chosen = {s.transaction_id for s in allocate_daily(
            ({"TransactionID": r["transaction_id"], "TransactionDT": r["transaction_dt"],
              "score": r["risk_score"]} for r in rows), budget, closed_before=closed)}
        budgets.append({"budget": budget, "active": budget == "0.01", "reviewed": len(chosen),
                        "found": len(chosen & positives), "unnecessary": len(chosen - positives),
                        "missed": len(positives - chosen)})
        if budget == "0.01":
            active = chosen
    decided = [r for r in rows if r["action"] is not None]
    return {
        "totals": {
            "payments": len(rows), "positives": len(positives), "reviewed": len(queue),
            "found": len(queue & positives), "unnecessary": len(queue - positives),
            "missed": len(positives - queue), "decided": len(decided),
            "undecided": len(queue) - len(decided),
        },
        "decisions": [{"action": action,
                       "found": sum(r["action"] == action and r["outcome"] == 1 for r in rows),
                       "unnecessary": sum(r["action"] == action and r["outcome"] == 0 for r in rows)}
                      for action in ("dismiss", "investigate", "escalate")],
        "budgets": budgets,
        "reconciliation": {"saved_queue": len(queue), "recomputed_active_queue": len(active),
                           "same_cases": active == queue},
    }


def _text(value) -> str:
    return json.dumps(value).lower()


class CoreDebriefTests(unittest.TestCase):
    """No database: the pure part, against the shared allocator called once per budget."""

    def payments(self):
        result = []
        for index in range(900):
            day = 102 + index % 3
            result.append(core_debrief.Payment(
                transaction_id=10_000 + index, transaction_dt=day * 86_400 + index // 3,
                score=float((index * 7919) % 50) / 10, outcome=int(index % 17 == 0),
                daily_rank=None, action=None))
        return result

    def test_each_budget_is_the_allocator_at_that_budget(self):
        payments = self.payments()
        rows = [{"TransactionID": p.transaction_id, "TransactionDT": p.transaction_dt,
                 "score": p.score} for p in payments]
        positives = {p.transaction_id for p in payments if p.outcome}
        result = core_debrief.compare_budgets(payments)
        self.assertEqual(list(BUDGETS), [item.budget for item in result.budgets])
        for item in result.budgets:
            chosen = {s.transaction_id for s in allocate_daily(rows, item.budget, closed_before=105 * 86_400)}
            self.assertEqual(chosen, set(result.chosen[item.budget]), item.budget)
            self.assertEqual((len(chosen), len(chosen & positives), len(chosen - positives),
                              len(positives - chosen)),
                             (item.reviewed, item.found, item.unnecessary, item.missed), item.budget)
            self.assertEqual(item.found + item.unnecessary, item.reviewed)
            self.assertEqual(item.found + item.missed, len(positives))

    def test_day_rank_follows_the_shared_ranking(self):
        payments = self.payments()
        result = core_debrief.compare_budgets(payments)
        full = allocate_daily(({"TransactionID": p.transaction_id, "TransactionDT": p.transaction_dt,
                                "score": p.score} for p in payments), 1, closed_before=105 * 86_400)
        self.assertEqual({s.transaction_id: (s.rank, s.day) for s in full},
                         {k: (v[0], v[1]) for k, v in result.day_rank.items()})

    def test_no_payments_gives_zero_counts(self):
        result = core_debrief.compare_budgets([])
        self.assertEqual([(0, 0, 0, 0)] * 4, [(b.reviewed, b.found, b.unnecessary, b.missed)
                                              for b in result.budgets])

    def test_wording_keeps_the_two_sources_apart(self):
        synthetic = _text(core_debrief.wording(True, "demo-points-v1"))
        for word in DEMO_WORDS:
            self.assertNotIn(word, synthetic)
        self.assertIn("points formula", synthetic)
        self.assertIn("synthetic", synthetic)
        historical = _text(core_debrief.wording(False, "invented-model"))
        self.assertIn("fraud", historical)
        self.assertIn("no savings are claimed", historical)


class DebriefCase(DemoSessionCase):
    def setUp(self):
        super().setUp()
        self.run = invented_replay(HISTORICAL_DSN)
        self.payments = sum(DAYS.values())

    def browser(self, app=None):
        return Browser(app or self.app)

    def decide(self, browser, case, action):
        status, body = browser.send(
            "POST", f"/cases/{case}/decisions",
            {"replay_id": self.run, "action": action, "reason": "An invented reason."},
            {"Idempotency-Key": new_key()})
        self.assertEqual(200, status, body)

    def finish_historical(self):
        advance(HISTORICAL_DSN, self.run, self.payments)
        rows = saved_rows(HISTORICAL_DSN, self.run)
        queue = sorted((r for r in rows if r["recommendation_id"]), key=lambda r: r["event_ordinal"])
        positive = next(r for r in queue if r["outcome"] == 1)
        negative = next(r for r in queue if r["outcome"] == 0)
        browser = self.browser()
        self.decide(browser, positive["recommendation_id"], "dismiss")
        self.decide(browser, negative["recommendation_id"], "escalate")
        status, body = browser.send("POST", f"/replays/{self.run}/complete",
                                    {"confirm_end_active_review": True})
        self.assertEqual(200, status, body)
        return browser


class HistoricalDebriefTests(DebriefCase):
    def test_refused_before_completion_without_reading_any_outcome(self):
        seen = []
        app = create_app(HISTORICAL_DSN, query_observer=seen.append, demo_settings=self.settings())
        browser = self.browser(app)
        for target in (0, 300, self.payments):
            advance(HISTORICAL_DSN, self.run, target)
            seen.clear()
            status, body = browser.send("GET", f"/replays/{self.run}/debrief")
            self.assertEqual(409, status, body)
            self.assertIn("completed", body["detail"])
            self.assertNotIn("restricted_transaction_outcomes", " ".join(seen))
            self.assertNotRegex(_text(body), r"found|missed|outcome")
        status, body = browser.send("GET", f"/replays/{uuid4()}/debrief")
        self.assertEqual((404, "replay not found"), (status, body["detail"]))

    def test_every_figure_reconciles_with_saved_rows(self):
        browser = self.finish_historical()
        status, body = browser.send("GET", f"/replays/{self.run}/debrief")
        self.assertEqual(200, status, body)
        rows = saved_rows(HISTORICAL_DSN, self.run)
        expected = recompute(rows)
        totals = {k: v for k, v in body["totals"].items() if k != "revealed"}
        self.assertEqual(expected["totals"], totals)
        self.assertEqual(0, body["totals"]["revealed"])
        self.assertEqual(expected["decisions"], body["decisions"])
        self.assertEqual(expected["budgets"], body["budgets"])
        self.assertEqual(expected["reconciliation"], body["reconciliation"])
        self.assertTrue(body["reconciliation"]["same_cases"])
        # The active budget repeats the saved review list exactly.
        active = next(b for b in body["budgets"] if b["active"])
        self.assertEqual((active["reviewed"], active["found"], active["missed"]),
                         (body["totals"]["reviewed"], body["totals"]["found"], body["totals"]["missed"]))
        # The three days give floor(b x payments) at each budget.
        for item in body["budgets"]:
            share = Decimal(item["budget"])
            self.assertEqual(sum(int(share * size) for size in DAYS.values()), item["reviewed"])
        # This invented day misses something at every budget, and finds more as it grows.
        self.assertTrue(all(b["missed"] > 0 for b in body["budgets"]))
        self.assertGreater(body["budgets"][-1]["found"], body["budgets"][0]["found"])
        self.assertEqual(("historical", "0.01", self.payments),
                         (body["evidence_source"], body["active_budget"], body["totals"]["payments"]))

    def test_examples_are_saved_rows_in_their_own_group(self):
        browser = self.finish_historical()
        body = browser.send("GET", f"/replays/{self.run}/debrief")[1]
        by_id = {r["transaction_id"]: r for r in saved_rows(HISTORICAL_DSN, self.run)}
        limit = body["example_limit"]
        self.assertEqual(3, limit)
        expected_sizes = {name: min(limit, body["totals"][name]) for name in ("found", "unnecessary", "missed")}
        self.assertEqual(expected_sizes, {name: len(items) for name, items in body["examples"].items()})
        for group, items in body["examples"].items():
            for item in items:
                row = by_id[item["transaction_id"]]
                selected = row["recommendation_id"] is not None
                self.assertEqual({"found": (True, 1), "unnecessary": (True, 0), "missed": (False, 1)}[group],
                                 (selected, row["outcome"]), group)
                self.assertEqual(
                    (row["risk_score"], row["daily_rank"], row["action"], row["relative_day"],
                     row["event_ordinal"], row["transaction_dt"], list(row["missing_fields"])),
                    (item["risk_score"], item["daily_rank"], item["decision_action"],
                     item["relative_day"], item["event_ordinal"], item["transaction_dt"],
                     item["missing_fields"]))
                self.assertEqual(None if row["recommendation_id"] is None else str(row["recommendation_id"]),
                                 item["recommendation_id"])
                self.assertEqual(row["permitted_facts"], item["permitted_facts"])
                self.assertEqual(DAYS[row["relative_day"]], item["day_payments"])
        # Missed examples are the missed payments the ranking put highest.
        missed = sorted((r for r in by_id.values() if r["outcome"] == 1 and r["recommendation_id"] is None),
                        key=lambda r: (-r["risk_score"], r["transaction_dt"], r["transaction_id"]))
        self.assertEqual([r["transaction_id"] for r in missed[:limit]],
                         [item["transaction_id"] for item in body["examples"]["missed"]])
        # The dismissed positive is shown with what the reviewer chose.
        self.assertIn("dismiss", [item["decision_action"] for item in body["examples"]["found"]])

    def test_same_answer_after_restart_and_words_name_the_source(self):
        browser = self.finish_historical()
        first = browser.send("GET", f"/replays/{self.run}/debrief")[1]
        again = self.browser(self.make_app()).send("GET", f"/replays/{self.run}/debrief")[1]
        self.assertEqual(first, again)
        self.assertEqual(("frauds found", "unnecessary reviews", "missed frauds"),
                         tuple(first["wording"][k] for k in ("found", "unnecessary", "missed")))
        self.assertIn("not a chance of fraud", first["wording"]["scorer"])
        self.assertIn("no savings are claimed", first["wording"]["note"].lower())
        self.assertEqual("invented-model", first["provenance"]["model_version"])
        self.assertEqual("IEEE-CIS historical replay", first["context"])

    def test_historical_route_never_reaches_a_demo_run(self):
        _, _, demo_run, _ = self.visitor()
        for app in (self.app, create_app(DEMO_DSN, demo_settings=self.settings())):
            self.assertEqual(404, self.browser(app).send("GET", f"/replays/{demo_run}/debrief")[0])


class DemoDebriefTests(DebriefCase):
    def committed_table(self) -> dict:
        """The 'What each budget finds' table of docs/SYNTHETIC_DEMO.md."""
        text = (ROOT / "docs" / "SYNTHETIC_DEMO.md").read_text(encoding="utf-8")
        section = text.split("## What each budget finds", 1)[1].split("\n## ", 1)[0]
        table = {}
        for line in section.splitlines():
            cells = [cell.strip().strip("*") for cell in line.strip().strip("|").split("|")]
            if len(cells) == 4 and re.fullmatch(r"[\d.]+%( \(active\))?", cells[0]):
                share = Decimal(cells[0].split("%")[0]) / 100
                table[format(share.normalize(), "f")] = tuple(int(cell) for cell in cells[1:])
        self.assertEqual(4, len(table))
        return table

    def test_refused_before_completion_and_for_anyone_else(self):
        browser, _, run, cases = self.visitor()
        path = f"/demo/runs/{run}/debrief"
        status, body = browser.send("GET", path)
        self.assertEqual((409, "debrief_not_ready"), (status, body["code"]))
        for case in cases:
            browser.decide(run, case)
            browser.reveal(run, case)
        status, body = browser.send("GET", path)  # Ready to complete is still not completed.
        self.assertEqual((409, "debrief_not_ready"), (status, body["code"]))
        self.assertEqual(["code", "detail"], sorted(body))
        self.assertEqual(200, browser.complete(run)[0])
        self.assertEqual(200, browser.send("GET", path)[0])
        stranger, *_ = self.visitor()
        answers = {json.dumps(stranger.send("GET", f"/demo/runs/{target}/debrief"))
                   for target in (run, str(self.base.replay_id), str(uuid4()))}
        self.assertEqual(1, len(answers))
        self.assertIn("[404", answers.pop())
        nobody = Browser(self.app)
        self.assertEqual((401, "session_required"),
                         (lambda s, b: (s, b["code"]))(*nobody.send("GET", path)))

    def test_matches_the_committed_table_and_the_saved_rows(self):
        browser, _, run, cases = self.visitor()
        self.finish(browser, run, cases)
        status, body = browser.send("GET", f"/demo/runs/{run}/debrief")
        self.assertEqual(200, status, body)
        table = self.committed_table()
        self.assertEqual(table, {b["budget"]: (b["reviewed"], b["found"], b["missed"]) for b in body["budgets"]})
        expected = recompute(saved_rows(DEMO_DSN, run))
        totals = {k: v for k, v in body["totals"].items() if k != "revealed"}
        self.assertEqual(expected["totals"], totals)
        self.assertEqual(2, body["totals"]["revealed"])
        self.assertEqual(expected["budgets"], body["budgets"])
        self.assertEqual(expected["decisions"], body["decisions"])
        self.assertEqual(expected["reconciliation"], body["reconciliation"])
        self.assertEqual((200, 3, 2, 1, 1, 2), tuple(body["totals"][k] for k in (
            "payments", "positives", "reviewed", "found", "unnecessary", "missed")))
        examples = body["examples"]
        self.assertEqual([1], [item["daily_rank"] for item in examples["found"]])
        self.assertEqual([2], [item["daily_rank"] for item in examples["unnecessary"]])
        self.assertEqual(2, len(examples["missed"]))
        self.assertLessEqual({item["transaction_id"] for item in examples["missed"]}, DEMO_LABELLED_IDS)
        self.assertEqual([3, 11], [item["day_rank"] for item in examples["missed"]])

    def test_every_word_says_synthetic_and_names_the_points_formula(self):
        browser, _, run, cases = self.visitor()
        self.finish(browser, run, cases)
        body = browser.send("GET", f"/demo/runs/{run}/debrief")[1]
        self.assertEqual(("synthetic", "invented_for_demo"), (body["evidence_source"], body["outcome_basis"]))
        self.assertIn("synthetic", body["context"].lower())
        self.assertIn("points formula", body["wording"]["scorer"])
        self.assertIn("not a trained model", body["wording"]["scorer"])
        text = _text(body)
        for word in DEMO_WORDS:
            self.assertNotIn(word, text)
        self.assertEqual(body, browser.send("GET", f"/demo/runs/{run}/debrief")[1])


if __name__ == "__main__":
    unittest.main()
