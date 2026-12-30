"""Finding 5 of 28 December 2026 (T4 and FA-29): the debrief reconciles the rows it read with
the run's own declaration before it answers.

A completed run declares how many payments, days and scores it holds; its saved review list
records the policy's share. The debrief must read every payment once, each with one score and
one outcome, and every case of the review list as a recommendation. A read that comes up short,
or holds rows the declaration does not, is refused, never served as if complete.

Uses the T2b demo and historical databases (REVIEWBOUND_T2B_DEMO_TEST_DATABASE_URL and
REVIEWBOUND_T2B_HISTORICAL_TEST_DATABASE_URL), as tests/test_debrief.py does.

Public CI only: every payment is invented. The saved rows are changed here as a database
superuser with triggers switched off (`session_replication_role = replica`), which the
application can never do, to stand for a partial or corrupted store.
"""

from __future__ import annotations

import unittest

from api.db import connect
from core import debrief as core_debrief
from test_debrief import DebriefCase, saved_rows
from test_demo_sessions import DEMO_DSN, HISTORICAL_DSN

REFUSAL = (503, "debrief unavailable")


def tamper(dsn: str, *statements: tuple[str, tuple]) -> None:
    """Change saved rows past every trigger, as a damaged or partly copied store would be."""
    with connect(dsn) as connection, connection.transaction():
        connection.execute("SET LOCAL session_replication_role = replica")
        for sql, parameters in statements:
            connection.execute(sql, parameters)


class CoreReconciliationTests(unittest.TestCase):
    """No database: the pure check."""

    def payments(self, days=(102, 103), per_day=200):
        result, identifier = [], 50_000
        for day in days:
            for position in range(per_day):
                identifier += 1
                rank = position + 1 if position < per_day // 100 else None
                result.append(core_debrief.Payment(identifier, day * 86_400 + position,
                                                   float(per_day - position), int(position == 5),
                                                   rank, "dismiss" if rank == 1 else None))
        return result

    def declared(self, payments, **changes):
        queued = sum(p.daily_rank is not None for p in payments)
        decided = sum(p.action is not None for p in payments)
        counts = {"expected_day_count": 2, "expected_event_count": len(payments),
                  "expected_scored_row_count": len(payments), "events": len(payments),
                  "scores": len(payments), "outcomes": len(payments),
                  "recommendations": queued, "decisions": decided, "policies": 1,
                  "capacity_share": "0.01"}
        return core_debrief.SavedCounts(**{**counts, **changes})

    def test_a_complete_read_passes(self):
        payments = self.payments()
        core_debrief.reconcile(payments, self.declared(payments))

    def test_a_duplicated_payment_is_refused(self):
        payments = self.payments()
        doubled = payments + [payments[10]]
        with self.assertRaises(core_debrief.DebriefMismatch):
            core_debrief.reconcile(doubled, self.declared(payments))
        with self.assertRaises(core_debrief.DebriefMismatch):  # Even if the counts were inflated too.
            core_debrief.reconcile(doubled, self.declared(doubled))

    def test_a_short_read_is_refused(self):
        payments = self.payments()
        with self.assertRaises(core_debrief.DebriefMismatch):
            core_debrief.reconcile(payments[1:], self.declared(payments))

    def test_each_saved_count_must_match(self):
        payments = self.payments()
        right = self.declared(payments)
        for name in ("expected_day_count", "expected_event_count", "expected_scored_row_count",
                     "events", "scores", "outcomes", "recommendations", "decisions", "policies"):
            for change in (-1, 1):
                with self.subTest(name=name, change=change), \
                        self.assertRaises(core_debrief.DebriefMismatch):
                    core_debrief.reconcile(payments, self.declared(
                        payments, **{name: getattr(right, name) + change}))

    def test_every_queued_case_is_a_recommendation_in_rank_order(self):
        payments = self.payments()
        missing = [p if p.daily_rank != 2 else core_debrief.Payment(
            p.transaction_id, p.transaction_dt, p.score, p.outcome, None, None) for p in payments]
        with self.assertRaises(core_debrief.DebriefMismatch):
            core_debrief.reconcile(missing, self.declared(missing))
        repeated = [p if p.daily_rank != 2 else core_debrief.Payment(
            p.transaction_id, p.transaction_dt, p.score, p.outcome, 1, None) for p in payments]
        with self.assertRaises(core_debrief.DebriefMismatch):
            core_debrief.reconcile(repeated, self.declared(repeated))

    def test_a_decision_without_a_recommendation_is_refused(self):
        payments = self.payments()
        stray = [p if p.transaction_id != payments[50].transaction_id else core_debrief.Payment(
            p.transaction_id, p.transaction_dt, p.score, p.outcome, None, "escalate")
            for p in payments]
        with self.assertRaises(core_debrief.DebriefMismatch):
            core_debrief.reconcile(stray, self.declared(stray))


class HistoricalReconciliationTests(DebriefCase):
    def unqueued(self, outcome: int | None = None) -> dict:
        rows = saved_rows(HISTORICAL_DSN, self.run)
        return next(r for r in rows if r["recommendation_id"] is None
                    and (outcome is None or r["outcome"] == outcome))

    def answer(self, browser) -> tuple[int, str | None]:
        status, body = browser.send("GET", f"/replays/{self.run}/debrief")
        return status, body.get("detail")

    def test_a_complete_run_is_still_served(self):
        browser = self.finish_historical()
        self.assertEqual(200, self.answer(browser)[0])

    def test_a_payment_without_its_outcome_is_refused(self):
        browser = self.finish_historical()
        row = self.unqueued(outcome=1)
        tamper(HISTORICAL_DSN, ("DELETE FROM restricted_transaction_outcomes "
                                "WHERE replay_id=%s AND transaction_id=%s",
                                (self.run, row["transaction_id"])))
        self.assertEqual(REFUSAL, self.answer(browser))

    def test_a_payment_without_its_score_is_refused(self):
        browser = self.finish_historical()
        row = self.unqueued()
        tamper(HISTORICAL_DSN, ("DELETE FROM score_records WHERE replay_id=%s AND transaction_id=%s",
                                (self.run, row["transaction_id"])))
        self.assertEqual(REFUSAL, self.answer(browser))

    def test_a_missing_recommendation_is_refused(self):
        browser = self.finish_historical()
        rows = saved_rows(HISTORICAL_DSN, self.run)
        undecided = next(r for r in rows if r["recommendation_id"] and r["action"] is None)
        tamper(HISTORICAL_DSN, ("DELETE FROM case_recommendations "
                                "WHERE replay_id=%s AND recommendation_id=%s",
                                (self.run, undecided["recommendation_id"])))
        self.assertEqual(REFUSAL, self.answer(browser))

    def test_a_payment_outside_the_declaration_is_refused(self):
        browser = self.finish_historical()
        row = self.unqueued()
        extra = 999_999
        tamper(
            HISTORICAL_DSN,
            ("INSERT INTO replay_transactions (replay_id,transaction_id,event_ordinal,transaction_dt,"
             "relative_day,permitted_facts,missing_fields) SELECT replay_id,%s,100000,"
             "transaction_dt,relative_day,permitted_facts,missing_fields FROM replay_transactions "
             "WHERE replay_id=%s AND transaction_id=%s", (extra, self.run, row["transaction_id"])),
            ("INSERT INTO score_records (replay_id,score_id,transaction_id,risk_score,scored_at,"
             "source_hash,feature_version,feature_hash,preprocessor_version,preprocessor_hash,"
             "model_version,model_hash) SELECT replay_id,gen_random_uuid(),%s,risk_score,scored_at,"
             "source_hash,feature_version,feature_hash,preprocessor_version,preprocessor_hash,"
             "model_version,model_hash FROM score_records WHERE replay_id=%s AND transaction_id=%s",
             (extra, self.run, row["transaction_id"])),
            ("INSERT INTO restricted_transaction_outcomes (replay_id,transaction_id,historical_outcome)"
             " VALUES (%s,%s,0)", (self.run, extra)),
        )
        self.assertEqual(REFUSAL, self.answer(browser))


class DemoReconciliationTests(DebriefCase):
    def test_a_demo_payment_without_its_outcome_is_refused(self):
        browser, _, run, cases = self.visitor()
        self.finish(browser, run, cases)
        path = f"/demo/runs/{run}/debrief"
        self.assertEqual(200, browser.send("GET", path)[0])
        row = next(r for r in saved_rows(DEMO_DSN, run) if r["recommendation_id"] is None)
        tamper(DEMO_DSN, ("DELETE FROM restricted_transaction_outcomes "
                          "WHERE replay_id=%s AND transaction_id=%s", (run, row["transaction_id"])))
        status, body = browser.send("GET", path)
        self.assertEqual((503, "demo_unavailable"), (status, body["code"]))
        self.assertEqual(["code", "detail"], sorted(body))


if __name__ == "__main__":
    unittest.main()
