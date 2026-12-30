"""Stage 5 review desk: the live queue in minutes, case locks, extra reviews and decisions (D-018).

Test Mode integration data only (D-021). The merchant scope comes from the server's settings. Bands
come from the frozen behaviour rules; the queue and the decisions never enter benchmark figures.
No refund, capture or Razorpay call happens here.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import re
from statistics import median
from uuid import UUID

from api.config import TestModeSettings
from api.repositories.merchant_orders import OrderNotFound
from api.repositories.review_desk import ReviewDeskRepository
from core import behaviour_rules as rules
from core import case_file as cf
from core import merchant_contract as contract
from core import review_queue as rq

DATA_LABEL = "Test Mode integration data. Never evidence of fraud-detection accuracy (D-021)"
REVIEWER = re.compile(r"[A-Za-z0-9._ -]{1,64}")
CURRENCY = re.compile(r"[A-Z]{3}")
MAX_REASON = 500
STATUS_PREFERENCE = {"captured": 0, "authorized": 1, "failed": 2}
PAYMENT_ID = re.compile(r"[A-Za-z0-9_]{1,255}")
REASON_CODE = re.compile(r"[a-z0-9_]{1,64}")


class DeskRefused(Exception):
    """A fixed code and HTTP status. Never a value from the request."""

    def __init__(self, status: int, code: str, detail: str):
        super().__init__(code)
        self.status, self.code, self.detail = status, code, detail


@dataclass(frozen=True)
class Item:
    case: rq.Case
    version: int
    payment_id: str | None
    payment_status: str | None
    fulfilment_state: str | None
    assessment: rules.Assessment | None
    critical: tuple[str, ...]
    registered_at: datetime
    earlier_count: int | None = None
    earlier_median: float | None = None
    orders_last_24h: int | None = None
    customer_ref: str | None = None


def _text(body: dict, key: str, limit: int, pattern: re.Pattern | None = None, required: bool = True):
    value = body.get(key)
    if value is None and not required:
        return None
    if not isinstance(value, str) or not value.strip() or len(value) > limit \
            or (pattern is not None and not pattern.fullmatch(value)):
        raise DeskRefused(422, f"invalid_{key}", f"{key} is missing or not valid")
    return value.strip() if pattern is None else value


def _minutes(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 1440:
        raise DeskRefused(422, "invalid_minutes", "minutes must be between 0 and 1,440")
    return float(value)


def _body(body: object, allowed: set[str]) -> dict:
    if not isinstance(body, dict):
        raise DeskRefused(422, "invalid_body", "the body must be a JSON object")
    if set(body) - allowed:
        raise DeskRefused(422, "unknown_field", "the body has a field this request does not take")
    return body


def _choose_payment(payments: list) -> tuple | None:
    """Captured first, then authorised, then failed; the latest of those."""
    if not payments:
        return None
    return sorted(payments, key=lambda p: (STATUS_PREFERENCE.get(p[2], 9), -p[5].timestamp(), p[1]))[0]


def build_items(snapshot: dict) -> tuple[list[Item], list[str]]:
    """Every current order with a linked payment, assessed by the frozen rules. Then those with none."""
    by_order: dict[str, list] = {}
    for row in snapshot["payments"]:
        by_order.setdefault(row[0], []).append(row)
    history: dict[tuple[str, str], list[tuple[datetime, int]]] = {}
    for order_id, _, registered_at, order in snapshot["orders"]:
        ref = (order.get("customer") or {}).get("customer_ref")
        if ref:
            history.setdefault((ref, order["currency"]), []).append((registered_at, order["amount"]))
    items, waiting = [], []
    for order_id, version, registered_at, order in snapshot["orders"]:
        chosen = _choose_payment(by_order.get(order_id, []))
        if chosen is None:
            waiting.append(order_id)  # No payment yet: not a review case (stage 3 note).
            continue
        customer = order.get("customer") or {}
        ref = customer.get("customer_ref")
        mine = history.get((ref, order["currency"]), []) if ref else []
        earlier = [amount for when, amount in mine if when < registered_at]
        recent = sum(1 for when, _ in mine if registered_at - timedelta(hours=24) < when <= registered_at)
        matches = contract.payment_matches_order(order, chosen[3], chosen[4])
        items_match = contract.items_total_matches(order)
        critical = tuple(name for name, bad in (("payment_amount_differs", matches is False),
                                                ("items_total_differs", items_match is False)) if bad)
        facts = rules.Facts(
            scope="test_mode", amount=order["amount"], currency=order["currency"], customer_ref=ref,
            earlier_count=len(earlier) if ref else None,
            earlier_median=float(median(earlier)) if earlier else None,
            orders_last_24h=recent if ref else None,
            merchant_chargebacks=customer.get("chargeback_count"),
            billing_country=(order.get("billing_address") or {}).get("country"),
            shipping_country=(order.get("shipping_address") or {}).get("country"),
            merchant_order_count=customer.get("order_count"), payment_linked=True,
            payment_amount_matches=matches, items_total_matches=items_match)
        assessment = rules.assess(facts)
        fulfilment = order.get("fulfilment") or {}
        dispatch_by = fulfilment.get("dispatch_by")
        case = rq.Case(order_id, assessment.band, order["amount"], order["currency"], chosen[2],
                       fulfilment.get("state"), datetime.fromisoformat(dispatch_by) if dispatch_by else None,
                       chosen[5], chosen[1])
        items.append(Item(case, version, chosen[1], chosen[2], fulfilment.get("state"), assessment, critical,
                          registered_at, facts.earlier_count, facts.earlier_median, facts.orders_last_24h, ref))
    return items, waiting


class ReviewDeskService:
    def __init__(self, dsn: str | None, settings: TestModeSettings):
        self.repository = ReviewDeskRepository(
            dsn, environment=settings.environment, account_fingerprint=settings.account_fingerprint)

    # ---- the queue ---------------------------------------------------------------------------

    @staticmethod
    def _queue(snapshot: dict, minutes: float) -> tuple[rq.Queue, dict[str, Item], list[str]]:
        items, waiting = build_items(snapshot)
        queue = rq.build_queue([item.case for item in items], minutes, cutoffs=snapshot["cutoffs"],
                               own_review_minutes=snapshot["review_minutes"])
        return queue, {item.case.order_id: item for item in items}, waiting

    @staticmethod
    def _card(item: Item, snapshot: dict) -> dict:
        allowed = rq.eligibility(item.payment_status, item.fulfilment_state)
        lock = snapshot["locks"].get(item.case.order_id)
        a = item.assessment
        return {
            "order_id": item.case.order_id, "order_version": item.version,
            "band": a.band, "band_wording": a.band_wording, "points": a.total,
            "reasons": [reason.sentence for reason in a.reasons], "data_problems": list(a.data_problems),
            "critical_data_problems": list(item.critical), "evidence_quality": a.evidence_quality,
            "not_checked": list(a.not_checked), "rules_version": a.definitions,
            "amount": item.case.amount, "currency": item.case.currency,
            "value_group": rq.value_group(item.case.amount, item.case.currency, snapshot["cutoffs"]),
            "payment_id": item.payment_id, "payment_status": item.payment_status,
            "fulfilment_state": item.fulfilment_state, "dispatch_by": item.case.dispatch_by,
            "actions": list(allowed.actions), "note": allowed.note,
            "locked_by": lock[0] if lock else None, "lock_expires_at": lock[1] if lock else None,
        }

    def queue_view(self, minutes: object) -> dict:
        minutes = _minutes(minutes)
        with self.repository.connect() as connection:
            snapshot = self.repository.snapshot(connection)
        queue, items, waiting = self._queue(snapshot, minutes)
        valid = rq.valid_review_minutes(snapshot["review_minutes"])
        return {
            "data_label": DATA_LABEL, "read_at": snapshot["now"], "minutes_available": minutes,
            "minutes_per_case": queue.minutes_each, "capacity": queue.capacity,
            "planning_basis": ("median of your valid reviews" if len(valid) >= rq.OWN_MEDIAN_AFTER
                               else f"4 minutes until {rq.OWN_MEDIAN_AFTER} valid reviews"),
            "valid_reviews": len(valid),
            "to_review": [self._card(items[i], snapshot) for i in queue.to_review],
            "not_enough_time": [self._card(items[i], snapshot) for i in queue.not_enough_time],
            "nothing_to_do": [{"order_id": i, "note": rq.eligibility(items[i].payment_status,
                                                                      items[i].fulfilment_state).note}
                              for i in queue.nothing_to_do],
            "waiting_for_payment": waiting,
            "extra_reviews_last_24h": snapshot["extra_reviews_24h"],
            "value_cutoffs": {code: {"medium_from": low, "high_from": high}
                              for code, (low, high) in sorted(snapshot["cutoffs"].items())},
        }

    def set_cutoffs(self, currency: str, body: object) -> dict:
        if not CURRENCY.fullmatch(currency or ""):
            raise DeskRefused(422, "invalid_currency", "currency must be three capital letters")
        data = _body(body, {"medium_from", "high_from"})
        values = []
        for key in ("medium_from", "high_from"):
            value = data.get(key)
            if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= contract.MAX_AMOUNT:
                raise DeskRefused(422, f"invalid_{key}", f"{key} must be whole minor units")
            values.append(value)
        if values[0] > values[1]:
            raise DeskRefused(422, "cutoffs_out_of_order", "medium_from may not be above high_from")
        self.repository.set_cutoffs(currency, *values)
        return {"data_label": DATA_LABEL, "currency": currency, "medium_from": values[0], "high_from": values[1]}

    # ---- locks -------------------------------------------------------------------------------

    def open_case(self, order_id: str, body: object) -> dict:
        data = _body(body, {"reviewer", "minutes_available", "override_reason"})
        reviewer = _text(data, "reviewer", 64, REVIEWER)
        minutes = _minutes(data.get("minutes_available"))
        reason = _text(data, "override_reason", MAX_REASON, required=False)
        repo = self.repository
        with repo.connect() as connection, connection.transaction():
            repo.lock_order(connection, order_id)
            snapshot = repo.snapshot(connection)
            if not any(row[0] == order_id for row in snapshot["orders"]):
                raise OrderNotFound
            queue, items, _ = self._queue(snapshot, minutes)
            item = items.get(order_id)
            if item is None or not rq.eligibility(item.payment_status, item.fulfilment_state).actions:
                raise DeskRefused(409, "nothing_to_review", "this order has no successful payment to review")
            held = repo.current_lock(connection, order_id)
            if held is not None and held[8] and held[1] != reviewer:
                raise DeskRefused(409, "case_locked", "another reviewer has this case open")
            below = order_id in queue.not_enough_time
            if below and reason is None:
                raise DeskRefused(409, "override_reason_needed",
                                  "this order is below the line for the minutes given: an extra review needs a reason")
            if held is not None:
                repo.drop_lock(connection, order_id)  # Expired, or the same reviewer opening again.
            if below:
                repo.add_override(connection, order_id, item.version, reviewer, reason, minutes)
            token, opened_at, expires_at, longest = repo.add_lock(
                connection, order_id, reviewer, item.version, item.payment_id, item.payment_status)
            snapshot["locks"][order_id] = (reviewer, expires_at)
            return {"data_label": DATA_LABEL, "lock_token": str(token), "opened_at": opened_at,
                    "expires_at": expires_at, "longest_until": longest, "extra_review": below,
                    "case": self._card(item, snapshot)}

    def _held(self, connection, order_id: str, data: dict):
        reviewer = _text(data, "reviewer", 64, REVIEWER)
        try:
            token = UUID(str(data.get("lock_token")))
        except ValueError:
            raise DeskRefused(422, "invalid_lock_token", "lock_token is missing or not valid") from None
        held = self.repository.current_lock(connection, order_id)
        if held is None or held[0] != token or held[1] != reviewer:
            raise DeskRefused(409, "lock_not_held", "this case is not open for you. Open it again")
        if not held[8]:
            raise DeskRefused(409, "lock_expired", "the case lock ended. Open the case again")
        return reviewer, token, held

    def renew_case(self, order_id: str, body: object) -> dict:
        data = _body(body, {"reviewer", "lock_token"})
        with self.repository.connect() as connection, connection.transaction():
            self.repository.lock_order(connection, order_id)
            self._held(connection, order_id, data)
            expires_at, longest = self.repository.renew_lock(connection, order_id)
            return {"data_label": DATA_LABEL, "expires_at": expires_at, "longest_until": longest}

    # ---- decisions ---------------------------------------------------------------------------

    def decide(self, order_id: str, body: object) -> dict:
        data = _body(body, {"reviewer", "lock_token", "action", "reason"})
        action = data.get("action")
        reason = data.get("reason")
        if isinstance(reason, str) and len(reason) > MAX_REASON:
            raise DeskRefused(422, "reason_too_long", "the reason is too long")
        repo = self.repository
        with repo.connect() as connection, connection.transaction():
            repo.lock_order(connection, order_id)
            reviewer, token, held = self._held(connection, order_id, data)
            snapshot = repo.snapshot(connection)
            items, _ = build_items(snapshot)
            item = next((i for i in items if i.case.order_id == order_id), None)
            current_version = next(row[1] for row in snapshot["orders"] if row[0] == order_id)
            try:
                rq.check_decision(
                    action if isinstance(action, str) else "", reason if isinstance(reason, str) else None,
                    seen_version=held[2], current_version=current_version,
                    seen_payment_status=held[4], current_payment_status=item.payment_status if item else None,
                    fulfilment_state=item.fulfilment_state if item else None,
                    critical_problems=item.critical if item else ())
            except rq.QueueRefused as refused:
                raise _decision_refusal(str(refused)) from None
            decision_id, decided_at = repo.add_decision(
                connection, order_id=order_id, version=current_version, payment_id=item.payment_id,
                payment_status=item.payment_status, fulfilment_state=item.fulfilment_state, action=action,
                reason=reason.strip(), reviewer=reviewer, lock_token=token, band=item.assessment.band,
                rules_version=item.assessment.definitions, critical_problems=list(item.critical),
                opened_at=held[5])
            repo.drop_lock(connection, order_id)
            return {"data_label": DATA_LABEL, "decision_id": decision_id, "order_id": order_id,
                    "order_version": current_version, "action": action, "decided_by": reviewer,
                    "decided_at": decided_at, "note": "Recorded only. No money moved and nothing was sent to Razorpay."}

    def case_file(self, order_id: str) -> dict:
        """FA-25, FA-26, FA-30 to FA-32: one order's evidence, with IDs, for a reviewer or the assistant."""
        repo = self.repository
        with repo.connect() as connection:
            snapshot = repo.snapshot(connection)
            row = next((r for r in snapshot["orders"] if r[0] == order_id), None)
            if row is None:
                raise OrderNotFound
            outcomes = repo.outcomes(connection)
            decisions = repo.decisions(connection, order_id)
            last = repo.last_decisions(connection)
            history = repo.outcome_history(connection, [p[1] for p in snapshot["payments"] if p[0] == order_id])
            facts_at = connection.execute(
                """SELECT facts_updated_at FROM merchant_order_versions
                    WHERE (environment, account_fingerprint, order_id, version) = (%s, %s, %s, %s)""",
                (*repo.scope, order_id, row[1])).fetchone()[0]
        return assemble_case_file(snapshot, order_id, facts_at=facts_at, outcomes=outcomes, decisions=decisions,
                                  last_decisions=last, history=history)


    def record_outcome(self, payment_id: str, body: object) -> dict:
        """FA-30: append one outcome. Unknown stays unknown until something is recorded."""
        data = _body(body, {"outcome", "source", "reason_code", "recorded_by"})
        if not PAYMENT_ID.fullmatch(payment_id or ""):
            raise DeskRefused(404, "payment_not_found", "payment not found")
        outcome, source = data.get("outcome"), data.get("source")
        if source not in cf.OUTCOME_SOURCES:
            raise DeskRefused(422, "invalid_source", "source must be test_mode_sample, synthetic_demo or merchant_entry")
        reason_code = data.get("reason_code")
        if reason_code is not None and (not isinstance(reason_code, str) or not REASON_CODE.fullmatch(reason_code)):
            raise DeskRefused(422, "invalid_reason_code", "reason_code must be lower-case letters, digits or _")
        recorded_by = _text(data, "recorded_by", 64, REVIEWER)
        repo = self.repository
        with repo.connect() as connection, connection.transaction():
            found = repo.lock_payment(connection, payment_id)
            if found is None:
                raise DeskRefused(404, "payment_not_found", "payment not found")
            current = repo.current_outcome(connection, payment_id)
            try:
                cf.check_outcome(current, outcome if isinstance(outcome, str) else "", payment_age_days=found[1])
            except cf.CaseFileRefused as refused:
                code = ("invalid_outcome" if "unknown outcome" in str(refused)
                        else "too_early" if "120 days" in str(refused) else "outcome_out_of_order")
                raise DeskRefused(409 if code != "invalid_outcome" else 422, code, str(refused)) from None
            outcome_id, recorded_at = repo.add_outcome(connection, payment_id, outcome, current, source,
                                                       reason_code, recorded_by)
            return {"data_label": DATA_LABEL, "outcome_id": outcome_id, "payment_id": payment_id,
                    "previous_outcome": current, "outcome": outcome, "wording": cf.OUTCOMES[outcome],
                    "source": cf.OUTCOME_SOURCES[source], "recorded_at": recorded_at,
                    "note": "Recorded only. The earlier decision is unchanged, and outcomes are never used for training"}


def assemble_case_file(snapshot: dict, order_id: str, *, facts_at: datetime, outcomes: dict | None = None,
                       decisions: list | None = None, last_decisions: dict | None = None,
                       history: list | None = None, data_label: str = DATA_LABEL) -> dict:
    """The case file of one order from a snapshot. Pure: the service and the stage 6 harness both use it."""
    outcomes, last = outcomes or {}, last_decisions or {}
    row = next((r for r in snapshot["orders"] if r[0] == order_id), None)
    if row is None:
        raise OrderNotFound
    items, _ = build_items(snapshot)
    item = next((i for i in items if i.case.order_id == order_id), None)
    if item is None:
        raise DeskRefused(409, "nothing_to_review", "this order has no payment yet, so it has no case file")
    payments = [cf.Payment(p[1], p[2], p[3], p[4], p[5], outcomes.get(p[1], "unknown"))
                for p in sorted((p for p in snapshot["payments"] if p[0] == order_id), key=lambda p: (p[5], p[1]))]
    related = []
    if item.customer_ref:
        by_order = {i.case.order_id: i for i in items}
        for other_id, _, registered_at, other in snapshot["orders"]:
            if other_id != order_id and (other.get("customer") or {}).get("customer_ref") == item.customer_ref:
                linked = by_order.get(other_id)
                related.append(cf.Related(other_id, other["amount"], other["currency"], registered_at,
                                          linked.payment_status if linked else None, last.get(other_id),
                                          outcomes.get(linked.payment_id, "unknown") if linked else "unknown"))
    allowed = rq.eligibility(item.payment_status, item.fulfilment_state)
    return cf.build_case_file(
        order=row[3], order_version=row[1], facts_updated_at=facts_at, payments=payments,
        chosen_payment_id=item.payment_id, assessment=item.assessment, critical=item.critical,
        actions=allowed.actions, action_note=allowed.note, earlier_count=item.earlier_count,
        earlier_median=item.earlier_median, orders_last_24h=item.orders_last_24h,
        related=sorted(related, key=lambda r: (r.registered_at, r.order_id)),
        decisions=[{"decision_id": d[0], "order_version": d[1], "action": d[2], "reason": d[3],
                    "reviewer": d[4], "band": d[5], "decided_at": d[6]} for d in (decisions or [])],
        read_at=snapshot["now"], data_label=data_label,
        outcome_history=[{"payment_id": h[0], "previous_outcome": h[1], "outcome": h[2],
                          "source": cf.OUTCOME_SOURCES[h[3]], "reason_code": h[4], "recorded_at": h[5]}
                         for h in (history or [])])


def _decision_refusal(message: str) -> DeskRefused:
    for words, status, code in (("has changed", 409, "case_changed"),
                                ("resolve the data problem", 409, "data_problem_unresolved"),
                                ("not allowed", 409, "action_not_allowed"),
                                ("needs a reason", 422, "reason_required"),
                                ("unknown decision", 422, "unknown_action")):
        if words in message:
            return DeskRefused(status, code, message)
    return DeskRefused(422, "decision_refused", "the decision was refused")
