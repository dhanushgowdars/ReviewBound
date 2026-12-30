"""What was known about a proxy, and the queues and intervals built on it."""

from unittest import TestCase

import numpy as np

from core.review_policy import allocate_daily
from experiments.diagnostics import (
    DAY, block_bootstrap, daily_slots, known_first_queue, known_history, rule_queue, top_per_day,
)
from experiments.encoding import Encoded
from experiments.trainers import LightGBMTrainer
from experiments.plan import ORIGINAL, SEEDS
from dataclasses import replace


def groups(rows, delay=0):
    proxy, times, labels = zip(*rows)
    group, latest = known_history(proxy, np.array(times), np.array(labels), delay)
    return list(group), list(latest)


class HistoryTests(TestCase):
    def test_groups_and_the_strict_time_rule(self):
        rows = [("a", 10, 0), ("a", 20, 1), ("a", 20, 0), ("a", 21, 0), ("", 22, 1), ("", 23, 0),
                ("b", 30, 1), ("b", 30, 1)]
        self.assertEqual((["U", "S0", "S0", "S1", "Missing", "Missing", "U", "U"],
                          [-1, -1, -1, 20, -1, -1, -1, -1]), groups(rows))

    def test_a_delayed_label_needs_strictly_more_than_the_delay(self):
        for extra, expected in ((-1, "S0"), (0, "S0"), (1, "S1")):
            self.assertEqual(expected, groups(
                [("a", 100, 1), ("a", 100 + 7 * DAY + extra, 0)], 7)[0][1])

    def test_the_latest_available_fraud_is_used(self):
        rows = [("a", 0, 1), ("a", 5 * DAY, 1), ("a", 9 * DAY, 0)]
        self.assertEqual([5 * DAY, 0, -1], [groups(rows, d)[1][2] for d in (0, 7, 14)])

    def test_later_labels_order_and_other_proxies_change_nothing(self):
        rng = np.random.default_rng(3)
        rows = [(f"p{rng.integers(6)}", int(t), int(rng.random() < .3))
                for t in np.sort(rng.integers(0, 40, 200))]
        base = groups(rows)
        cut = next(i for i in range(100, 200) if rows[i][1] > rows[i - 1][1])
        flipped = rows[:cut] + [(p, t, 1 - y) for p, t, y in rows[cut:]]
        self.assertEqual(base[0][:cut], groups(flipped)[0][:cut])
        order = rng.permutation(200)
        shuffled = groups([rows[i] for i in order])
        self.assertEqual([base[0][i] for i in order], shuffled[0])
        self.assertEqual([base[1][i] for i in order], shuffled[1])
        # A slow recount straight from the definition.
        for i, (p, t, _) in enumerate(rows):
            before = [r for r in rows if r[0] == p and r[1] < t]
            expected = "U" if not before else "S1" if any(r[2] for r in before) else "S0"
            self.assertEqual(expected, base[0][i])


class QueueTests(TestCase):
    def test_top_per_day_equals_the_released_allocator(self):
        rng = np.random.default_rng(1)
        n = 3_000
        times = np.sort(rng.integers(DAY, 6 * DAY, n))
        ids, scores = rng.permutation(n) + 1, rng.integers(0, 40, n) / 40  # Many ties.
        days = times // DAY
        mine = set(ids[top_per_day(days, times, ids, daily_slots(days), scores)].tolist())
        released = allocate_daily([{"TransactionID": int(i), "TransactionDT": int(t), "score": float(s)}
                                   for i, t, s in zip(ids, times, scores)], "0.01", closed_before=6 * DAY)
        self.assertEqual({item.transaction_id for item in released}, mine)

    def test_rule_takes_recent_known_risk_then_a0(self):
        ids, times = np.arange(1, 7), np.arange(100, 106)
        latest = np.array([-1, 50, 90, -1, 91, -1])  # Ages: 51, 12, 13 for IDs 2, 3, 5.
        a0 = np.array([.1, .2, .1, .9, .3, .8])
        pick = lambda queue, n: ids[queue(np.zeros(6, int), times, ids, {0: n}, latest, a0)].tolist()
        self.assertEqual([[3], [3, 5], [2, 3, 5], [2, 3, 4, 5]], [pick(rule_queue, n) for n in (1, 2, 3, 4)])
        self.assertEqual([[5], [2, 5]], [pick(known_first_queue, n) for n in (1, 2)])

    def test_excluding_payments_keeps_slots_or_leaves_them_empty(self):
        ids, days = np.arange(4), np.zeros(4, int)
        allowed = np.array([False, True, False, True])
        chosen = top_per_day(days, ids, ids, {0: 3}, np.array([9, 1, 8, 2]), allowed=allowed)
        self.assertEqual([1, 3], ids[chosen].tolist())


class BlockTests(TestCase):
    def test_blocks_stay_inside_windows_and_keep_neighbours(self):
        # One full-length block leaves no choice. A block across windows would mix 1s and 100s.
        result = block_bootstrap([[1, 2, 3], [100, 200, 300]], 3)
        self.assertEqual((606, 606, 606), (result["point"], result["low"], result["high"]))
        # Neighbours cancel, so any pair starting on an even day sums to zero.
        paired = block_bootstrap([[5, -5] * 10], 2, draws=500)
        self.assertLessEqual(paired["high"], 50)
        single = block_bootstrap([[5, -5] * 10], 1, draws=500)
        self.assertGreater(single["high"] - single["low"], 20)
        self.assertEqual(single, block_bootstrap([[5, -5] * 10], 1, draws=500))
        with self.assertRaises(ValueError):
            block_bootstrap([[1, 2]], 3)


class UnseenCategoryTests(TestCase):
    """How the installed LightGBM routes the codes our encoder sends. Invented rows only."""

    def test_unseen_rare_and_missing_routes(self):
        rng = np.random.default_rng(2)
        codes = rng.choice(6, 6_000).astype(np.float32)        # 0 is "missing" and does occur.
        codes[:8] = np.arange(100, 108)                         # Eight values seen once each.
        labels = (rng.random(6_000) < np.where(codes == 0, .7, np.where(codes == 3, .6, .1))).astype(int)
        shape = lambda values: Encoded(np.array(values, np.float32)[:, None], ("card1",), (0,))
        ask = [0, 3, 1, 100, 107, 200, 9_999, np.nan, -1]
        fitted = LightGBMTrainer().fit_predict("B", replace(ORIGINAL, trees=30), 30, SEEDS[0],
                                              shape(codes), labels, shape(ask))
        missing, risky, plain, rare, rare2, unseen, unseen2, nan, negative = fitted.scores
        self.assertEqual(unseen, unseen2)                 # Every unseen code gets one answer,
        self.assertEqual({rare, rare2}, {unseen})         # shared with values LightGBM dropped,
        self.assertEqual((nan, negative), (unseen, unseen))
        self.assertGreater(missing, .5)                   # while our missing code is learned.
        self.assertNotEqual(missing, unseen)
        self.assertGreater(risky, plain)
        self.assertLess(fitted.facts["categories_kept_by_lightgbm"]["card1"], 14)
