"""Synthetic demo: formula, fixture and allocation. Needs no database or private file."""

from __future__ import annotations

from dataclasses import fields, replace
from inspect import signature
import json
import unittest

from core.demo_scorer import (
    BASE_POINTS, DEMO_MODEL_VERSION, DemoPayment, explain_payment, score_payments,
)
from core.review_policy import allocate_daily
from pipeline.demo_fixture import (
    DEMO_DAY, DEMO_LABELLED_IDS, FIXTURE_SHA256, demo_day, demo_history, fixture_sha256,
)


DAY = 86400
START = DEMO_DAY * DAY


def payment(identifier, when, amount=100.0, **changes):
    values = dict(
        transaction_id=identifier, transaction_dt=when, amount=amount, product="Home",
        card="DEMO-CARD-901", card_type="debit", region="DEMO-REGION-1",
        payer_email="post.example", receiver_email="post.example",
    )
    return DemoPayment(**{**values, **changes})


def scored(history, day):
    return {item.payment.transaction_id: item for item in score_payments(history, day)}


def points(item, group):
    return next(part for part in item.parts if part.group == group)


class DemoScorerTests(unittest.TestCase):
    def test_every_score_is_exactly_the_base_plus_its_parts(self):
        for item in score_payments(demo_history(), demo_day()):
            self.assertEqual(item.score, BASE_POINTS + sum(part.points for part in item.parts))
            explanation = explain_payment(item)
            self.assertEqual(0.0, explanation.reconciliation_error)
            self.assertEqual(float(item.score), explanation.raw_margin)
            self.assertEqual(
                explanation.raw_margin,
                explanation.base_value + sum(g.contribution for g in explanation.groups),
            )

    def test_first_payment_has_no_comparison_and_says_so(self):
        item = scored([], [payment(1, START + 40000, 700.0)])[1]
        self.assertTrue(points(item, "amount_vs_usual").missing)
        self.assertEqual(0, points(item, "amount_vs_usual").points)
        self.assertTrue(points(item, "region").missing)
        self.assertEqual(15, points(item, "card_history").points)
        self.assertEqual(0, points(item, "card_history").value)

    def test_missing_inputs_add_nothing_and_are_marked(self):
        history = [payment(i, START - DAY + i) for i in range(1, 7)]
        item = scored(history, [payment(
            50, START + 40000, None, card=None, region=None, receiver_email=None,
        )])[50]
        for group in ("amount_vs_usual", "amount_size", "card_history", "recent_payments",
                      "region", "email_match"):
            part = points(item, group)
            self.assertTrue(part.missing, group)
            self.assertEqual(0, part.points, group)
            self.assertIsNone(part.value, group)
        self.assertEqual(BASE_POINTS, item.score)

    def test_payments_in_the_same_second_cannot_see_each_other(self):
        together = [payment(1, START + 40000), payment(2, START + 40000)]
        result = scored([], together)
        self.assertEqual([0, 0], [points(result[i], "card_history").value for i in (1, 2)])
        self.assertEqual([0, 0], [points(result[i], "recent_payments").value for i in (1, 2)])
        later = scored([], [*together, payment(3, START + 40001)])
        self.assertEqual(2, points(later[3], "recent_payments").value)

    def test_later_payments_cannot_change_an_earlier_score(self):
        day = demo_day()
        full = scored(demo_history(), day)
        for size in (1, 40, 120, 199):
            for identifier, item in scored(demo_history(), day[:size]).items():
                if day[size].transaction_dt != item.payment.transaction_dt:
                    self.assertEqual(full[identifier], item)

    def test_input_order_does_not_matter_and_wrong_order_of_history_is_rejected(self):
        self.assertEqual(
            score_payments(demo_history(), demo_day()),
            score_payments(demo_history()[::-1], demo_day()[::-1]),
        )
        with self.assertRaisesRegex(ValueError, "history"):
            score_payments([payment(1, START + 10)], [payment(2, START + 10)])

    def test_invalid_values_and_repeated_ids_are_rejected(self):
        for bad in (float("nan"), float("inf"), -1.0):
            with self.assertRaises(ValueError):
                score_payments([], [payment(1, START, bad)])
        with self.assertRaisesRegex(ValueError, "unique"):
            score_payments([], [payment(1, START), payment(1, START + 1)])

    def test_scorer_has_no_way_to_receive_a_label(self):
        names = {field.name for field in fields(DemoPayment)}
        self.assertFalse(names & {"label", "outcome", "is_fraud", "isFraud", "story"})
        self.assertEqual(["history", "day"], list(signature(score_payments).parameters))

    def test_formula_is_never_named_after_the_trained_model(self):
        text = json.dumps([
            explain_payment(item).to_payload()
            for item in score_payments(demo_history(), demo_day())
        ]).lower() + DEMO_MODEL_VERSION
        for word in ("lightgbm", "ieee", "probability", "fraud", "label", "outcome"):
            self.assertNotIn(word, text)


class DemoFixtureTests(unittest.TestCase):
    def setUp(self):
        self.day = demo_day()
        self.items = score_payments(demo_history(), self.day)

    def _queue(self, capacity):
        return allocate_daily(
            ({"TransactionID": i.payment.transaction_id,
              "TransactionDT": i.payment.transaction_dt, "score": i.score}
             for i in self.items),
            capacity, closed_before=(DEMO_DAY + 1) * DAY,
        )

    def test_fixture_is_exactly_reproducible(self):
        self.assertEqual(demo_day(), self.day)
        self.assertEqual(FIXTURE_SHA256, fixture_sha256())

    def test_day_is_200_ordered_payments_with_real_variety(self):
        self.assertEqual(200, len(self.day))
        self.assertEqual({DEMO_DAY}, {p.transaction_dt // DAY for p in self.day})
        self.assertTrue(all(p.transaction_dt < START for p in demo_history()))
        order = [(p.transaction_dt, p.transaction_id) for p in self.day]
        self.assertEqual(sorted(order), order)
        self.assertLess(len({p.transaction_dt for p in self.day}), 200)
        self.assertGreater(len({p.amount for p in self.day}), 150)
        self.assertGreaterEqual(len({p.transaction_dt // 3600 for p in self.day}), 20)
        for field in ("amount", "card", "region", "receiver_email"):
            self.assertTrue(any(getattr(p, field) is None for p in self.day), field)
        counts = [points(i, "card_history").value for i in self.items]
        self.assertIn(0, counts)
        self.assertTrue(any(c is not None and c >= 20 for c in counts))

    def test_every_identifier_is_plainly_fictional(self):
        for p in [*demo_history(), *self.day]:
            self.assertGreater(p.transaction_id, 9_000_000_000)
            self.assertTrue(p.card is None or p.card.startswith("DEMO-CARD-"))
            self.assertTrue(p.region is None or p.region.startswith("DEMO-REGION-"))
            for email in (p.payer_email, p.receiver_email):
                self.assertTrue(email is None or email.endswith(".example"))

    def test_labels_sit_at_ranks_1_3_and_11(self):
        ranked = self._queue("1")
        self.assertEqual(
            [1, 3, 11], [s.rank for s in ranked if s.transaction_id in DEMO_LABELLED_IDS]
        )
        # The teaching order must not depend on a tie-break.
        top = [s.score for s in ranked[:12]]
        self.assertEqual(sorted(set(top), reverse=True), top)
        # Ties do occur lower down and resolve by time, then ID.
        for first, second in zip(ranked, ranked[1:]):
            if first.score == second.score:
                self.assertLess((first.transaction_dt, first.transaction_id),
                                (second.transaction_dt, second.transaction_id))

    def test_four_budgets_give_the_agreed_results(self):
        result = {}
        for capacity in ("0.005", "0.01", "0.02", "0.05"):
            queue = self._queue(capacity)
            result[capacity] = (
                len(queue), sum(s.transaction_id in DEMO_LABELLED_IDS for s in queue),
            )
        self.assertEqual(
            {"0.005": (1, 1), "0.01": (2, 1), "0.02": (4, 2), "0.05": (10, 2)}, result
        )

    def test_both_review_cases_have_reasons_for_and_against(self):
        by_id = {i.payment.transaction_id: i for i in self.items}
        for selection in self._queue("0.01"):
            explanation = explain_payment(by_id[selection.transaction_id])
            self.assertGreaterEqual(len(explanation.top_positive), 3)
            self.assertGreaterEqual(len(explanation.top_negative), 1)

    def test_labels_leave_no_pattern_in_ids_cards_or_regions(self):
        labelled = [p for p in self.day if p.transaction_id in DEMO_LABELLED_IDS]
        self.assertEqual(3, len(labelled))
        others = [p for p in self.day if p.transaction_id not in DEMO_LABELLED_IDS]
        self.assertEqual(
            [p.transaction_id for p in self.day],
            list(range(self.day[0].transaction_id, self.day[0].transaction_id + 200)),
        )
        for field in ("product", "card_type", "payer_email", "receiver_email"):
            shared = {getattr(p, field) for p in others}
            self.assertTrue(all(getattr(p, field) in shared for p in labelled), field)
        numbers = [int(p.card.rsplit("-", 1)[1]) for p in labelled]
        self.assertGreater(max(numbers) - min(numbers), 5)

    def test_changing_a_payment_changes_the_fixture_identity(self):
        changed = [replace(self.day[0], product="Changed"), *self.day[1:]]
        self.assertNotEqual(FIXTURE_SHA256, fixture_sha256(day=changed))


if __name__ == "__main__":
    unittest.main()
