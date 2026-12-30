"""Stage 5 core: eligibility, the live queue in minutes, and decision checks, on invented cases."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from itertools import product
import random
from unittest import TestCase

from core import review_queue as rq
from core.review_queue import Case, QueueRefused, build_queue, check_decision, eligibility

T0 = datetime(2026, 12, 26, 9, 0, tzinfo=timezone.utc)


def case(i, band="some", amount=1_000, status="captured", state="not_dispatched", dispatch_hours=48, paid_minutes=0,
         currency="INR"):
    return Case(f"order_{i:04d}", band, amount, currency, status, state,
                None if dispatch_hours is None else T0 + timedelta(hours=dispatch_hours),
                T0 + timedelta(minutes=paid_minutes))


class Eligibility(TestCase):
    def test_every_payment_and_fulfilment_state(self):
        expected = {
            ("captured", "not_dispatched"): (("release", "verify", "hold_dispatch", "cancel"), True),
            ("captured", None): (("release", "verify", "hold"), True),
            ("authorized", "not_dispatched"): (("release", "verify", "hold"), True),
            ("authorized", None): (("release", "verify", "hold"), True),
        }
        for status, state in product((None, "authorized", "captured", "failed"),
                                     (None, "not_dispatched", "dispatched", "delivered", "cancelled")):
            with self.subTest(status=status, state=state):
                result = eligibility(status, state)
                if (status, state) in expected:
                    self.assertEqual(expected[(status, state)], (result.actions, result.can_still_act))
                elif status in (None, "failed") or state == "cancelled":
                    self.assertEqual(((), False), (result.actions, result.can_still_act))
                else:
                    self.assertEqual((("record_evidence", "contact_customer"), False),
                                     (result.actions, result.can_still_act))
        for bad in (("refunded", None), ("captured", "lost")):
            with self.subTest(bad=bad), self.assertRaises(QueueRefused):
                eligibility(*bad)

    def test_no_money_action_in_this_release(self):
        for status, state in product(("authorized", "captured"), (None, "not_dispatched")):
            self.assertNotIn("refund", eligibility(status, state).actions)
            self.assertNotIn("capture", eligibility(status, state).actions)


class LiveQueue(TestCase):
    def test_order_is_band_then_value_then_deadline_then_payment_time_then_id(self):
        cases = [case(1, "some", 50_000), case(2, "strong", 100), case(3, "some", 50_000, dispatch_hours=2),
                 case(4, "none_found", 10**9), case(5, "some", 100, dispatch_hours=1), case(6, "strong", 100,
                 paid_minutes=-5), case(7, "some", 50_000, dispatch_hours=None)]
        queue = build_queue(cases, 1_000, cutoffs={"INR": (1_000, 10_000)})
        self.assertEqual(("order_0006", "order_0002", "order_0003", "order_0001", "order_0007", "order_0005",
                          "order_0004"), queue.to_review)

    def test_value_and_deadline_never_lift_an_order_above_a_stronger_band(self):
        queue = build_queue([case(1, "some", 10**9, dispatch_hours=1), case(2, "strong", 1, dispatch_hours=500)],
                            100, cutoffs={"INR": (10, 100)})
        self.assertEqual(("order_0002", "order_0001"), queue.to_review)

    def test_the_minutes_set_the_line_and_the_rest_is_listed(self):
        for orders in (5, 40, 100, 3_000):
            with self.subTest(orders=orders):
                cases = [case(i, random.Random(i).choice(list(rq.BAND_ORDER))) for i in range(orders)]
                queue = build_queue(cases, 20)
                self.assertEqual(min(5, orders), len(queue.to_review))
                self.assertEqual(orders - len(queue.to_review), len(queue.not_enough_time))
                self.assertEqual(orders, len(set(queue.to_review) | set(queue.not_enough_time)))

    def test_same_input_same_order_and_no_order_twice(self):
        cases = [case(i, random.Random(i).choice(list(rq.BAND_ORDER)), random.Random(i).randrange(10**6))
                 for i in range(200)]
        shuffled = cases[:]
        random.Random(9).shuffle(shuffled)
        self.assertEqual(build_queue(cases, 60, cutoffs={"INR": (1_000, 100_000)}),
                         build_queue(shuffled, 60, cutoffs={"INR": (1_000, 100_000)}))
        with self.assertRaisesRegex(QueueRefused, "appears twice"):
            build_queue([case(1), case(1)], 20)

    def test_nothing_to_do_is_a_separate_list(self):
        queue = build_queue([case(1), case(2, state="dispatched"), case(3, status="failed"),
                             case(4, state="cancelled")], 20)
        self.assertEqual(("order_0001",), queue.to_review)
        self.assertEqual(("order_0002", "order_0003", "order_0004"), queue.nothing_to_do)

    def test_an_extra_review_needs_a_reason_and_is_counted_apart(self):
        cases = [case(i) for i in range(8)]
        queue = build_queue(cases, 20, overrides={"order_0007": "Large first order from a new country"})
        self.assertEqual(5, len(queue.to_review))
        self.assertEqual((("order_0007", "Large first order from a new country"),), queue.overrides)
        self.assertNotIn("order_0007", queue.not_enough_time)
        for bad in ({"order_0007": " "}, {"order_0000": "inside the line"}):
            with self.subTest(bad=bad), self.assertRaises(QueueRefused):
                build_queue(cases, 20, overrides=bad)

    def test_value_groups_follow_each_currency_s_own_cutoffs(self):
        cutoffs = {"INR": (50_000, 500_000), "USD": (5_000, 50_000)}
        self.assertEqual("high", rq.value_group(60_000, "USD", cutoffs))
        self.assertEqual("medium", rq.value_group(60_000, "INR", cutoffs))
        self.assertEqual("unknown", rq.value_group(60_000, "EUR", cutoffs))
        self.assertEqual("unknown", rq.value_group(60_000, None, cutoffs))
        self.assertEqual("unknown", rq.value_group(60_000, "INR", None))
        queue = build_queue([case(1, amount=60_000, currency="INR"), case(2, amount=60_000, currency="USD"),
                             case(3, amount=10**9, currency="EUR")], 100, cutoffs=cutoffs)
        self.assertEqual(("order_0002", "order_0001", "order_0003"), queue.to_review)

    def test_planning_time_becomes_the_merchant_s_median_after_twenty_valid_reviews(self):
        self.assertEqual(4.0, rq.planning_minutes([2.0] * 19))
        self.assertEqual(2.0, rq.planning_minutes([2.0] * 20))
        # Reviews of no time, or left open past an hour, do not count toward the 20.
        self.assertEqual(4.0, rq.planning_minutes([2.0] * 18 + [0.0, 61.0, -1.0, True]))
        self.assertEqual(3.0, rq.planning_minutes([3.0] * 20 + [500.0] * 30))
        self.assertEqual(10, build_queue([case(i) for i in range(30)], 20, own_review_minutes=[2.0] * 20).capacity)

    def test_bad_inputs_are_refused(self):
        for minutes in (-1, 1_441, True, "20"):
            with self.subTest(minutes=minutes), self.assertRaises(QueueRefused):
                build_queue([case(1)], minutes)
        with self.assertRaises(QueueRefused):
            build_queue([case(1, band="probably")], 20)
        with self.assertRaises(QueueRefused):
            build_queue([Case("order_x", "some", 1, "INR", "captured", "not_dispatched", datetime(2026, 1, 1), None)], 20)
        with self.assertRaises(QueueRefused):
            rq.value_group(5, "INR", {"INR": (10, 1)})


class Decisions(TestCase):
    ARGS = dict(seen_version=3, current_version=3, seen_payment_status="captured",
                current_payment_status="captured", fulfilment_state="not_dispatched")

    def test_an_allowed_decision_with_a_reason_passes(self):
        check_decision("hold_dispatch", "Address and card country differ", **self.ARGS)

    def test_a_reason_is_required(self):
        for reason in (None, "", "   "):
            with self.subTest(reason=reason), self.assertRaisesRegex(QueueRefused, "needs a reason"):
                check_decision("release", reason, **self.ARGS)

    def test_a_decision_on_old_facts_is_refused(self):
        for change in ({"current_version": 4}, {"current_payment_status": "failed"}):
            with self.subTest(change=change), self.assertRaisesRegex(QueueRefused, "has changed"):
                check_decision("release", "Looks fine", **{**self.ARGS, **change})

    def test_a_decision_the_state_does_not_allow_is_refused(self):
        with self.assertRaisesRegex(QueueRefused, "not allowed"):
            check_decision("cancel", "Customer asked", **{**self.ARGS, "fulfilment_state": "dispatched"})
        with self.assertRaisesRegex(QueueRefused, "unknown decision"):
            check_decision("refund", "Customer asked", **self.ARGS)

    def test_release_waits_until_critical_data_problems_are_resolved_with_no_bypass(self):
        for problems in (("payment_amount_differs",), ("items_total_differs",), rq.CRITICAL_DATA_PROBLEMS):
            with self.subTest(problems=problems), self.assertRaisesRegex(QueueRefused, "resolve the data problem"):
                check_decision("release", "Checked", critical_problems=problems, **self.ARGS)
        for action in ("verify", "hold_dispatch", "cancel"):
            check_decision(action, "Checking", critical_problems=rq.CRITICAL_DATA_PROBLEMS, **self.ARGS)
        check_decision("release", "Corrected order received", critical_problems=(), **self.ARGS)
        with self.assertRaisesRegex(QueueRefused, "unknown data problem"):
            check_decision("verify", "x", critical_problems=("something_else",), **self.ARGS)
        self.assertFalse(any("confirm" in name.lower() or "bypass" in name.lower() for name in dir(rq)))
