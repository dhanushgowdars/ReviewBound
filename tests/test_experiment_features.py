"""Point-in-time rules for the 23 proposed inputs, on invented payments."""

import math
from pathlib import Path
import random
from unittest import TestCase

from core.features import batch_features
from experiments.features import FAMILIES, NAMES, SPECS, RecentBehaviour, recent_behaviour
from experiments.plan import plan_sha256
from tests.experiment_fixtures import DAY, payment, random_payments
from tests.reference_recent_behaviour import reference

HOUR = 3_600


def last(*rows):
    return recent_behaviour(list(rows))[-1]


class WindowTests(TestCase):
    def test_lower_edges_include_exactly_the_window_length(self):
        t = 20 * DAY
        for name, seconds in (("1h", HOUR), ("24h", DAY), ("7d", 7 * DAY)):
            for offset, expected in ((seconds + 1, 0), (seconds, 1), (seconds - 1, 1), (1, 1), (0, 0)):
                with self.subTest(window=name, offset=offset):
                    value = last(payment(1, t - offset), payment(2, t))
                    self.assertEqual(expected, value[f"k_count_{name}"])
                    self.assertEqual(expected, value[f"p_count_{name}"])

    def test_windows_expire_and_are_not_revived(self):
        rows = [payment(1, DAY, "5"), payment(2, DAY + 60, "7"), payment(3, 9 * DAY, "9")]
        value = last(*rows)
        self.assertEqual((0, 0, 0, 0), tuple(value[n] for n in (
            "k_count_7d", "k_amount_sum_7d", "k_same_amount_7d", "k_payer_domains_7d")))
        self.assertEqual(8 * DAY - 60, value["k_seconds_since_last"])  # Long silence is kept.
        self.assertIsNone(value["k_speed_up"])

    def test_hand_worked_example(self):
        t = 10 * DAY
        value = last(
            payment(1, t - 3 * DAY, "10"), payment(2, t - 7_200, "20", P_emaildomain="b.test"),
            payment(3, t - 600, "30"), payment(4, t, "120.5"))
        expected = {
            "k_count_1h": 1, "k_count_24h": 2, "k_count_7d": 3, "p_count_1h": 1, "p_count_24h": 1,
            "p_count_7d": 2, "k_amount_sum_24h": 50, "k_amount_sum_7d": 60,
            "k_seconds_since_last": 600, "p_seconds_since_last": 600, "k_amount_ratio": 6.025,
            "k_amount_distance": 10.05, "k_same_amount_24h": 0, "k_same_amount_7d": 0,
            "amount_decimal_part": .5, "k_new_payer_domain": 0, "cards_new_region": 0,
            "k_new_product": 0, "k_speed_up": 14 / 3, "k_payer_domains_7d": 2,
            "cards_regions_7d": 1, "same_charge_cards_24h": 0, "relative_hour": 0}
        self.assertEqual(set(NAMES), set(expected))
        for name, number in expected.items():
            self.assertAlmostEqual(number, value[name], 12, name)


class ColdStartAndMissingTests(TestCase):
    def test_first_payment_has_zero_counts_and_no_invented_history(self):
        value = last(payment(1, DAY, "12.25"))
        for name in ("k_count_1h", "k_count_24h", "k_count_7d", "p_count_7d", "k_amount_sum_24h",
                     "k_same_amount_7d", "k_payer_domains_7d", "cards_regions_7d",
                     "same_charge_cards_24h"):
            self.assertEqual(0, value[name], name)
        for name in ("k_seconds_since_last", "p_seconds_since_last", "k_amount_ratio",
                     "k_amount_distance", "k_new_payer_domain", "cards_new_region",
                     "k_new_product", "k_speed_up"):
            self.assertIsNone(value[name], name)

    def test_missing_key_parts_never_share_history(self):
        for field in ("card1", "card2", "card3", "card5", "card6", "addr1"):
            rows = [payment(i, DAY + i, **{field: ""}) for i in range(4)]
            with self.subTest(field=field):
                for value in recent_behaviour(rows):
                    for name in NAMES:
                        if name.startswith("k_"):
                            self.assertIsNone(value[name], name)
        rows = [payment(i, DAY + i, card1="", addr1="", P_emaildomain="") for i in range(4)]
        for value in recent_behaviour(rows):
            for name in NAMES:
                if name.startswith(("k_", "p_", "cards_")):
                    self.assertIsNone(value[name], name)
            self.assertEqual(0, value["same_charge_cards_24h"])

    def test_too_few_amounts_zero_mean_and_missing_amounts(self):
        t = 5 * DAY
        two = [payment(1, t - 3, "4"), payment(2, t - 2, "6")]
        self.assertIsNone(last(*two, payment(3, t, "10"))["k_amount_ratio"])
        third_missing = [*two, payment(3, t - 1, "")]
        value = last(*third_missing, payment(4, t, "10"))
        self.assertIsNone(value["k_amount_ratio"])
        self.assertEqual((3, 10), (value["k_count_24h"], value["k_amount_sum_24h"]))
        zeros = [payment(i, t - i, "0") for i in (3, 2, 1)]
        value = last(*zeros, payment(9, t, "10"))
        self.assertIsNone(value["k_amount_ratio"])           # No meaningful denominator.
        self.assertEqual(10, value["k_amount_distance"])     # Spread floor of one dollar.
        value = last(*[payment(i, t - i, "4") for i in (3, 2, 1)], payment(9, t, ""))
        for name in ("k_amount_ratio", "k_amount_distance", "k_same_amount_24h",
                     "amount_decimal_part", "same_charge_cards_24h"):
            self.assertIsNone(value[name], name)
        self.assertIsNone(last(payment(1, t - 1, ""), payment(2, t, "1"))["k_amount_sum_24h"])

    def test_new_value_needs_something_to_compare_with(self):
        t = 3 * DAY
        value = last(payment(1, t - 5, P_emaildomain=""), payment(2, t, P_emaildomain="b.test"))
        self.assertIsNone(value["k_new_payer_domain"])
        value = last(payment(1, t - 5), payment(2, t, P_emaildomain="b.test", ProductCD="C"))
        self.assertEqual((1, 1), (value["k_new_payer_domain"], value["k_new_product"]))
        value = last(payment(1, t - 5), payment(2, t, addr1="999"))
        self.assertEqual(1, value["cards_new_region"])
        self.assertIsNone(value["k_new_product"])  # A new region also makes a new K.

    def test_invalid_input_is_refused(self):
        for bad in ("abc", "nan", "inf", "-5", "1.0000001"):
            with self.subTest(amount=bad), self.assertRaises(ValueError):
                recent_behaviour([payment(1, DAY, bad)])
        with self.assertRaises(ValueError):
            recent_behaviour([payment(1, DAY), payment(1, DAY + 5)])
        with self.assertRaises(ValueError):
            recent_behaviour([payment(1, "12.5")])

    def test_unrelated_cards_do_not_change_card_history(self):
        mine = [payment(1, DAY), payment(2, DAY + 50)]
        noise = [payment(10 + i, DAY + i, card1=str(2_000 + i)) for i in range(40)]
        clean, noisy = last(*mine), recent_behaviour(mine[:1] + noise + mine[1:])[-1]
        noisy["same_charge_cards_24h"] = clean["same_charge_cards_24h"]
        self.assertEqual(clean, noisy)


class InvarianceTests(TestCase):
    def test_future_payments_change_nothing_earlier(self):
        for seed in range(8):
            rows = random_payments(seed)
            full = recent_behaviour(rows)
            for cut in (1, 40, 90):
                while cut < len(rows) and rows[cut]["TransactionDT"] == rows[cut - 1]["TransactionDT"]:
                    cut += 1
                self.assertEqual(recent_behaviour(rows[:cut]), full[:cut])
                changed = [dict(row, TransactionAmt="777", card1="9", ProductCD="Z") for row in rows[cut:]]
                self.assertEqual(recent_behaviour(rows[:cut] + changed)[:cut], full[:cut])

    def test_same_second_payments_cannot_see_or_reorder_each_other(self):
        rows = random_payments(3, 150, days=3, step=7_200)
        by_id = {r["TransactionID"]: v for r, v in zip(rows, recent_behaviour(rows))}
        shuffled = rows[:]
        random.Random(4).shuffle(shuffled)
        engine, stream = RecentBehaviour(), {}
        for when in sorted({int(r["TransactionDT"]) for r in rows}):
            group = [r for r in shuffled if int(r["TransactionDT"]) == when]
            stream.update({r["TransactionID"]: v for r, v in zip(group, engine.process_timestamp(group))})
        self.assertEqual(by_id, stream)
        self.assertEqual([by_id[r["TransactionID"]] for r in shuffled], recent_behaviour(shuffled))
        for i, row in enumerate(rows):
            if sum(r["TransactionDT"] == row["TransactionDT"] for r in rows) > 1:
                altered = rows[:]
                altered[i] = dict(row, TransactionAmt="1234", card1="77")
                other = next(j for j, r in enumerate(rows)
                             if j != i and r["TransactionDT"] == row["TransactionDT"])
                self.assertEqual(recent_behaviour(altered)[other],
                                 by_id[rows[other]["TransactionID"]])
                break

    def test_labels_and_excluded_columns_are_ignored(self):
        rows = random_payments(5)
        noisy = [dict(r, isFraud=str(i % 2), C1="9", D1="4", id_01="x") for i, r in enumerate(rows)]
        self.assertEqual(recent_behaviour(rows), recent_behaviour(noisy))

    def test_a_second_split_between_batches_fails_loudly(self):
        engine = RecentBehaviour()
        engine.process_timestamp([payment(1, DAY)])
        with self.assertRaises(ValueError):
            engine.process_timestamp([payment(2, DAY)])
        with self.assertRaises(ValueError):
            engine.process_timestamp([payment(3, DAY + 1), payment(4, DAY + 2)])


class ReferenceTests(TestCase):
    def test_engine_equals_the_independent_calculator(self):
        compared = edges = 0
        for seed in range(60):
            rows = random_payments(seed, 120, days=(2, 10, 25)[seed % 3])
            times = [int(r["TransactionDT"]) for r in rows]
            edges += sum(b - a in (HOUR, DAY, 7 * DAY) for i, a in enumerate(times) for b in times[i:])
            for fast, slow in zip(recent_behaviour(rows), reference(rows), strict=True):
                self.assertEqual(set(slow), set(fast))
                for name, expected in slow.items():
                    if expected is None or fast[name] is None:
                        self.assertIs(expected, fast[name], (seed, name))
                    else:
                        self.assertTrue(math.isfinite(fast[name]))
                        self.assertTrue(math.isclose(expected, fast[name], rel_tol=1e-12, abs_tol=1e-12),
                                        (seed, name, float(expected), fast[name]))
                    compared += 1
        self.assertEqual(60 * 120 * 23, compared)
        self.assertGreater(edges, 1_000)  # The fixtures really do land on window edges.


class RegistryTests(TestCase):
    def test_registry_is_complete_and_uses_permitted_fields_only(self):
        self.assertEqual((23, 23), (len(SPECS), len(set(NAMES))))
        self.assertEqual(NAMES, tuple(n for names in FAMILIES.values() for n in names))
        self.assertEqual({"velocity": 10, "amount": 5, "change": 4, "sharing": 3, "time": 1},
                         {k: len(v) for k, v in FAMILIES.items()})
        for spec in SPECS:
            for field, value in vars(spec).items():
                self.assertTrue(value, (spec.name, field))
            self.assertLessEqual(set(spec.sources), {
                "TransactionDT", "TransactionAmt", "ProductCD", "card1", "card2", "card3",
                "card5", "card6", "addr1", "P_emaildomain"})

    def test_the_written_reference_matches_the_code(self):
        folder = Path(__file__).resolve().parents[1] / "docs/research/m2-feature-engineering"
        reference = (folder / "FEATURE_REFERENCE.md").read_text(encoding="utf-8")
        for spec in SPECS:
            for text in (f"| `{spec.name}` | {spec.formula} | {spec.window} |", spec.wording):
                self.assertIn(text, reference)
        matrix_page = (folder / "EXPERIMENT_MATRIX.md").read_text(encoding="utf-8")
        self.assertIn(plan_sha256(), matrix_page)

    def test_new_names_do_not_collide_with_the_released_inputs(self):
        self.assertFalse(set(NAMES) & set(batch_features([payment(1, DAY)])[0]))
