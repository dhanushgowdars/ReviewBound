"""One case's investigation: evidence, consistency checks, brief, history (step 3, WP-4 part A).

Reads only. Works the same for the historical replay and the synthetic demo; the caller has
already checked who may read the run. No outcome is read here: the outcome stays behind its
reveal route.
"""

from __future__ import annotations

from bisect import bisect_left
from collections.abc import Callable
from dataclasses import asdict
from functools import cache
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from api.db import connect
from api.evidence_source import is_synthetic
from api.services.case_queries import CaseQueryService, ReplayNotFound
from core.demo_scorer import DemoPayment, explain_payment, score_payments
from core.investigation import KNOWN_EXPLANATION_VERSIONS, PAYMENT_ONLY_PARTS, investigate
from pipeline.demo_fixture import demo_history, fixture_sha256
from pipeline.prepare_demo import FACT_NAMES

HISTORY_LIMIT = 10
# The ranker's own history counts also see payments outside the run, so the two numbers differ.
HISTORY_SCOPE = {
    False: ("Earlier payments with the same card1 value among this replay's payments. The ranker's own "
            "count also includes payments from before the replay period, so it can be larger."),
    True: ("Earlier payments on this card among the 200 invented payments of this run. The points "
           "formula's count also includes the invented earlier history, so it can be larger."),
}
# Only these audit details are shown. A reveal's audit row holds no outcome, and none is added.
AUDIT_FIELDS = ("model_version", "model_hash", "policy_version", "policy_hash")


class InvestigationService:
    def __init__(self, cases: CaseQueryService, *,
                 query_observer: Callable[[str], None] | None = None):
        self.cases = cases
        self.query_observer = query_observer

    def _execute(self, connection, sql: str, parameters=()):
        if self.query_observer:
            self.query_observer(sql)
        return connection.execute(sql, parameters)

    def investigation(self, replay_id: UUID, recommendation_id: UUID) -> dict[str, Any]:
        return self.investigation_with_coverage(replay_id, recommendation_id)[0]

    def investigation_with_coverage(self, replay_id: UUID,
                                    recommendation_id: UUID) -> tuple[dict[str, Any], dict[str, Any]]:
        """The API's answer, and apart from it what the checks did not cover (for the laptop check)."""
        replay = self.cases.get_replay(replay_id)
        case = self.cases.get_case(replay_id, recommendation_id)
        synthetic = is_synthetic(replay["replay_kind"])
        with connect(self.cases.dsn) as connection:
            connection.execute("SET TRANSACTION READ ONLY")
            owner = self._explanation_owner(connection, replay_id, recommendation_id)
            history = {**self._card_history(connection, replay_id, case),
                       "scope": HISTORY_SCOPE[synthetic]}
            audit = self._audit_history(connection, replay_id, recommendation_id)
        if owner is None:
            raise ReplayNotFound
        score_id = owner.pop("case_score_id")
        result = investigate({**case, "score_id": score_id}, owner if owner.get("recommendation_id") else None,
                             synthetic).to_payload()
        coverage = result.pop("extra")["coverage"]
        return {
            "replay_id": replay_id, "recommendation_id": recommendation_id,
            "transaction_id": case["transaction_id"], "evidence_source": case["evidence_source"],
            "context": case["context"], "risk_score": case["risk_score"],
            "risk_score_interpretation": case["risk_score_interpretation"],
            "explanation_version": case["attached_explanation_version"],
            "explanation_digest": None if case["explanation"] is None else case["explanation"]["content_digest"],
            **result,
            "card_history": history,
            "case_history": audit,
            "decision_saved": case["decision_saved"],
            "outcome_revealed": case["outcome_revealed"],
        }, coverage

    def _explanation_owner(self, connection, replay_id, recommendation_id) -> dict[str, Any] | None:
        """The case's explanation record, read on its own, with what it must agree with.

        Every explanation version saved for the case is listed, so a second one is seen rather than
        silently shown. The record checked is the one of the version its source saves, which is
        the one the case answer shows. `inputs` holds the case's own saved inputs: for the
        historical replay, this run's earlier payments with the same history keys; for the demo,
        every formula part worked out again from the saved payment.
        """
        case = self._execute(connection, """
            SELECT cr.score_id, rr.replay_kind, rt.transaction_id, rt.transaction_dt,
                   rt.permitted_facts, sr.source_hash
              FROM case_recommendations cr
              JOIN replay_runs rr ON rr.replay_id=cr.replay_id
              JOIN replay_transactions rt
                ON rt.replay_id=cr.replay_id AND rt.transaction_id=cr.transaction_id
              JOIN score_records sr
                ON sr.replay_id=cr.replay_id AND sr.score_id=cr.score_id
             WHERE cr.replay_id=%s AND cr.recommendation_id=%s
        """, (replay_id, recommendation_id)).fetchone()
        if case is None:
            return None
        score_id, kind, transaction_id, transaction_dt, facts, source_hash = case
        synthetic = is_synthetic(kind)
        rows = self._execute(connection, """
            SELECT explanation_id, recommendation_id, score_id, explanation_version,
                   model_version, model_hash, feature_version, feature_hash, content_digest
              FROM model_explanations
             WHERE replay_id=%s AND recommendation_id=%s
             ORDER BY explanation_version
        """, (replay_id, recommendation_id)).fetchall()
        known = KNOWN_EXPLANATION_VERSIONS[synthetic]
        row = next((item for item in rows if item[3] == known), (None,) * 9)
        expected_id = None if row[3] is None else uuid5(
            NAMESPACE_URL, f"reviewbound:explanation:{replay_id}:{recommendation_id}:{row[3]}")
        if synthetic:
            inputs = self._formula_parts(connection, replay_id, transaction_id, source_hash)
        else:
            inputs = {**self._earlier_in_run(connection, replay_id, transaction_dt, facts),
                      "peers": self._same_key_cases(connection, replay_id, recommendation_id,
                                                    transaction_dt, facts, known)}
        return {
            "case_score_id": score_id, "explanation_id": row[0], "recommendation_id": row[1],
            "score_id": row[2], "explanation_version": row[3], "model_version": row[4],
            "model_hash": row[5], "feature_version": row[6], "feature_hash": row[7],
            "content_digest": None if row[8] is None else row[8].strip(),
            "id_matches": row[0] is not None and row[0] == expected_id,
            "versions": [item[3] for item in rows],
            "inputs": inputs,
        }

    def _earlier_in_run(self, connection, replay_id, transaction_dt, facts) -> dict[str, Any]:
        """This run's payments strictly before this one with the same card1, and with the same
        card1, addr1 and payer email domain. None where the key is missing, as for the ranker."""
        def key(name):
            value = facts.get(name)
            return None if value is None or str(value).strip() == "" else str(value)
        card, region, email = key("card1"), key("addr1"), key("P_emaildomain")
        proxy = card is not None and region is not None and email is not None
        if card is None:
            return {"card1": None, "proxy": None}
        row = self._execute(connection, """
            SELECT count(*) FILTER (WHERE true),
                   count(*) FILTER (WHERE jsonb_typeof(permitted_facts->'TransactionAmt') = 'number'),
                   count(*) FILTER (WHERE %s AND permitted_facts->>'addr1' = %s
                                     AND permitted_facts->>'P_emaildomain' = %s),
                   count(*) FILTER (WHERE %s AND permitted_facts->>'addr1' = %s
                                     AND permitted_facts->>'P_emaildomain' = %s
                                     AND jsonb_typeof(permitted_facts->'TransactionAmt') = 'number')
              FROM replay_transactions
             WHERE replay_id=%s AND permitted_facts->>'card1' = %s AND transaction_dt < %s
        """, (proxy, region, email, proxy, region, email, replay_id, card, transaction_dt)).fetchone()
        return {
            "card1": {"earlier": row[0], "earlier_with_amount": row[1]},
            "proxy": {"earlier": row[2], "earlier_with_amount": row[3]} if proxy else None,
        }

    def _same_key_cases(self, connection, replay_id, recommendation_id, transaction_dt, facts,
                        version) -> dict[str, list[dict[str, Any]]]:
        """The saved history count of every other case of this run with the same card1 (and with the
        same card1, addr1 and payer email domain), with whether it came before, in the same second
        or after, and how many of the run's payments with that key lie between the two: from the
        earlier one's second, up to the later one's. Keys are compared as _earlier_in_run does."""
        def key(name):
            value = facts.get(name)
            return None if value is None or str(value).strip() == "" else str(value)
        card, region, email = key("card1"), key("addr1"), key("P_emaildomain")
        result: dict[str, list[dict[str, Any]]] = {"card1": [], "proxy": []}
        if card is None:
            return result
        proxy = region is not None and email is not None
        for name, group, matches in (
                ("card1", "card1_prior_count", True), ("proxy", "proxy_prior_count", proxy)):
            if not matches:
                continue
            same = ("{t}.permitted_facts->>'card1' = %(card)s" if name == "card1" else
                    "{t}.permitted_facts->>'card1' = %(card)s AND {t}.permitted_facts->>'addr1' = %(region)s"
                    " AND {t}.permitted_facts->>'P_emaildomain' = %(email)s")
            parameters = {"replay": replay_id, "card": card, "region": region, "email": email}
            # One read of the run's payments with this key; the counts between come from it.
            times = [row[0] for row in self._execute(connection, f"""
                SELECT transaction_dt FROM replay_transactions other
                 WHERE other.replay_id = %(replay)s AND {same.format(t="other")}
                 ORDER BY transaction_dt
            """, parameters).fetchall()]
            rows = self._execute(connection, f"""
                SELECT rt.transaction_dt,
                       (SELECT item->'actual_value' FROM jsonb_array_elements(me.grouped_contributions) item
                         WHERE item->>'group' = %(group)s LIMIT 1)
                  FROM model_explanations me
                  JOIN case_recommendations cr
                    ON cr.replay_id = me.replay_id AND cr.recommendation_id = me.recommendation_id
                  JOIN replay_transactions rt
                    ON rt.replay_id = cr.replay_id AND rt.transaction_id = cr.transaction_id
                 WHERE me.replay_id = %(replay)s AND me.explanation_version = %(version)s
                   AND me.recommendation_id <> %(recommendation)s AND {same.format(t="rt")}
                 ORDER BY rt.transaction_dt, cr.recommendation_id
            """, {**parameters, "group": group, "version": version,
                  "recommendation": recommendation_id}).fetchall()
            result[name] = [{
                "order": "before" if row[0] < transaction_dt else "same" if row[0] == transaction_dt else "after",
                "count": row[1],
                "between": bisect_left(times, max(row[0], transaction_dt))
                - bisect_left(times, min(row[0], transaction_dt)),
            } for row in rows]
        return result

    def _formula_parts(self, connection, replay_id, transaction_id, source_hash) -> dict[str, Any]:
        """Every part of the points formula for this payment, worked out again with the formula.

        When the run's saved payments with the invented history are exactly the fixture its source
        hash names, the whole formula is worked out again. Otherwise only the parts that follow
        from the payment alone (its amount, email providers and time) are."""
        rows = self._execute(connection, """
            SELECT transaction_id, transaction_dt, permitted_facts
              FROM replay_transactions WHERE replay_id=%s ORDER BY transaction_id
        """, (replay_id,)).fetchall()
        day = [DemoPayment(row[0], row[1], *(row[2].get(name) for name in FACT_NAMES)) for row in rows]
        payment = next((item for item in day if item.transaction_id == transaction_id), None)
        if payment is None:
            return {"scope": None}
        try:
            if fixture_sha256(_history(), day) == source_hash:
                scope, scored = "run", score_payments(_history(), day)
            else:
                scope, scored = "payment", score_payments([], [payment])
        except (TypeError, ValueError):
            return {"scope": None}
        item = next(entry for entry in scored if entry.payment.transaction_id == transaction_id)
        parts = [asdict(group) for group in explain_payment(item).groups]
        if scope == "payment":
            parts = [part for part in parts if part["group"] in PAYMENT_ONLY_PARTS]
        return {"scope": scope, "score": float(item.score), "parts": parts}

    def _card_history(self, connection, replay_id, case) -> dict[str, Any]:
        """Earlier payments in this run with the same card1 value, strictly before this payment."""
        card = case["permitted_facts"].get("card1")
        if card is None:
            return {"available": False, "reason": "card1 is missing for this payment",
                    "total_earlier": 0, "items": []}
        where = """
              FROM replay_transactions
             WHERE replay_id=%s AND permitted_facts->>'card1' = %s AND transaction_dt < %s
        """
        parameters = (replay_id, str(card), case["transaction_dt"])
        total = self._execute(connection, "SELECT count(*)" + where, parameters).fetchone()[0]
        rows = self._execute(connection, """
            SELECT transaction_id, relative_day, transaction_dt, permitted_facts
        """ + where + " ORDER BY transaction_dt DESC, transaction_id DESC LIMIT %s",
            (*parameters, HISTORY_LIMIT)).fetchall()
        return {
            "available": True, "reason": None, "total_earlier": total,
            "items": [{
                "transaction_id": row[0], "relative_day": row[1], "transaction_dt": row[2],
                "amount": row[3].get("TransactionAmt"), "product": row[3].get("ProductCD"),
                "region": row[3].get("addr1"), "payer_email": row[3].get("P_emaildomain"),
            } for row in rows],
        }

    def _audit_history(self, connection, replay_id, recommendation_id) -> list[dict[str, Any]]:
        rows = self._execute(connection, """
            SELECT audit_event_id, event_type, recorded_at, decision_id, reveal_id, payload
              FROM audit_events
             WHERE replay_id=%s AND recommendation_id=%s
             ORDER BY audit_event_id
        """, (replay_id, recommendation_id)).fetchall()
        return [{
            "audit_event_id": row[0], "event_type": row[1], "recorded_at": row[2],
            "decision_id": row[3], "reveal_id": row[4],
            **{name: row[5].get(name) for name in AUDIT_FIELDS},
            "action": row[5].get("action") if row[1] == "decision_saved" else None,
        } for row in rows]

    def next_undecided(self, replay_id: UUID, after: UUID | None = None) -> dict[str, Any]:
        """The next released case with no decision, in queue order, across every page."""
        self.cases.get_replay(replay_id)
        with connect(self.cases.dsn) as connection:
            connection.execute("SET TRANSACTION READ ONLY")
            rows = self._execute(connection, """
                SELECT cr.recommendation_id,
                       EXISTS (SELECT 1 FROM analyst_decisions ad
                                WHERE ad.replay_id=cr.replay_id
                                  AND ad.recommendation_id=cr.recommendation_id)
                  FROM case_recommendations cr
                  JOIN replay_transactions rt
                    ON rt.replay_id=cr.replay_id AND rt.transaction_id=cr.transaction_id
                  JOIN replay_runs rr ON rr.replay_id=cr.replay_id
                 WHERE cr.replay_id=%s
                   AND (SELECT max(day_events.event_ordinal)
                          FROM replay_transactions day_events
                         WHERE day_events.replay_id=cr.replay_id
                           AND day_events.relative_day=rt.relative_day) <= rr.playback_cursor
                 ORDER BY rt.relative_day, cr.daily_rank
            """, (replay_id,)).fetchall()
        order = [row[0] for row in rows]
        undecided = [index for index, row in enumerate(rows) if not row[1]]
        start = order.index(after) + 1 if after is not None and after in order else 0
        chosen = next((index for index in undecided if index >= start), None)
        if chosen is None and undecided:
            chosen = undecided[0]
        return {
            "replay_id": replay_id,
            "recommendation_id": None if chosen is None else order[chosen],
            "queue_position": None if chosen is None else chosen + 1,
            "released_cases": len(order), "undecided_cases": len(undecided),
            "none_left": chosen is None,
        }


@cache
def _history() -> tuple[DemoPayment, ...]:
    """The invented earlier payments every demo run is scored with. Context only, never cases."""
    return tuple(demo_history())
