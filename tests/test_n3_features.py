"""B1.1: the 38 N3 inputs in the product, under feature contract 2. Invented payments only.

No dataset, model, score or label file is read. Agreement here is synthetic evidence. Equality
with the saved research values on real payments is a separate local check.
"""

from __future__ import annotations

from fractions import Fraction
import hashlib
import json
import math
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
from unittest import TestCase

import numpy as np

from core.features import ALLOWED_CURRENT_FIELDS, batch_features
from core.n3_features import (
    BEHAVIOUR_INPUTS, CATEGORY_INPUTS, EXCLUDED_INPUTS, FEATURE_VERSION, N3_INPUTS,
    NUMERIC_INPUTS, RELEASED_CATEGORY_INPUTS, RELEASED_NUMERIC_INPUTS, SOURCE_FIELDS,
    SOURCE_SHA256, N3FeatureReplay, batch_n3_features, numeric_matrix, verify_sources,
)
from experiments.encoding import fit_encoder
from experiments.features import FAMILIES, recent_behaviour
from experiments.table import build_table
from tests.experiment_fixtures import DAY, payment, random_payments
from tests.reference_recent_behaviour import reference

ROOT = Path(__file__).resolve().parents[1]
FROZEN = ROOT / "docs/research/m4-model-selection/m4b_frozen.json"
HOUR, WEEK = 3_600, 7 * DAY
EXCLUDED_SOURCES = ("C1", "C14", "D1", "D15", "M4", "V1", "V258", "dist1", "dist2",
                    "id_01", "id_31", "DeviceType", "DeviceInfo")


def by_id(rows, vectors):
    return {row["TransactionID"]: vector for row, vector in zip(rows, vectors, strict=True)}


def replay_by_second(rows, order=None):
    """Feed one complete second at a time, in time order, with rows inside a second in `order`."""
    order = order or (lambda group: group)
    replay, result = N3FeatureReplay(), {}
    for when in sorted({int(r["TransactionDT"]) for r in rows}):
        group = order([r for r in rows if int(r["TransactionDT"]) == when])
        result.update(by_id(group, replay.process_timestamp(group)))
    return result


def same(a, b):
    """Equal values, with missing equal to missing and NaN never used for missing."""
    if a is None or b is None:
        return a is b
    return a == b


# ---- safety checks, written once and run against the product and against broken versions ----

def leaks_from_the_future(compute, rows):
    """Payments at or after an earlier payment's second must not change its values."""
    full = compute(rows)
    times = [int(r["TransactionDT"]) for r in rows]
    problems = []
    for cut in sorted(set(times))[1::7]:
        kept = [i for i, t in enumerate(times) if t < cut]
        changed = [r if t < cut else dict(r, TransactionAmt="777", ProductCD="Z")
                   for r, t in zip(rows, times)]
        for variant in ([rows[i] for i in kept], changed):
            values = compute(variant)
            position = {r["TransactionID"]: i for i, r in enumerate(variant)}
            for i in kept:
                if values[position[rows[i]["TransactionID"]]] != full[i]:
                    problems.append((cut, rows[i]["TransactionID"]))
    return problems


def leaks_within_a_second(compute, rows):
    """Changing or removing one payment must not change another payment in the same second."""
    full = compute(rows)
    problems = []
    for i, row in enumerate(rows):
        partners = [j for j, other in enumerate(rows)
                    if j != i and other["TransactionDT"] == row["TransactionDT"]]
        if not partners:
            continue
        altered = rows[:]
        altered[i] = dict(row, TransactionAmt="1234.5", P_emaildomain="z.test", ProductCD="R")
        values = compute(altered)
        removed = compute(rows[:i] + rows[i + 1:])
        for j in partners:
            if values[j] != full[j] or removed[j - (j > i)] != full[j]:
                problems.append((row["TransactionID"], rows[j]["TransactionID"]))
    return problems


def depends_on_input_order(compute, rows, seed=0):
    """Shuffling rows, and renumbering IDs inside a second, must not change any value."""
    expected = by_id(rows, compute(rows))
    shuffled = rows[:]
    random.Random(seed).shuffle(shuffled)
    problems = [r["TransactionID"] for r, v in zip(shuffled, compute(shuffled))
                if v != expected[r["TransactionID"]]]
    # Reverse the ID order inside every second. The new IDs stay unique and unused.
    renamed, back = [], {}
    for when in sorted({r["TransactionDT"] for r in rows}):
        group = [r for r in rows if r["TransactionDT"] == when]
        for row, new in zip(group, reversed([str(900_000 + int(r["TransactionID"])) for r in group])):
            renamed.append(dict(row, TransactionID=new))
            back[new] = row["TransactionID"]
    problems += [back[r["TransactionID"]] for r, v in zip(renamed, compute(renamed))
                 if v != expected[back[r["TransactionID"]]]]
    return problems


def reads_labels_or_outcomes(compute, rows):
    """A label must be refused or ignored. Outcome-like fields must change nothing."""
    expected = compute(rows)
    problems = []
    for seed in range(2):
        rng = random.Random(seed)
        labelled = [dict(r, isFraud=str(rng.randrange(2))) for r in rows]
        try:
            if compute(labelled) != expected:
                problems.append("isFraud changed a value")
        except ValueError:
            pass  # Refused, as the product does.
        noisy = [dict(r, analyst_decision=rng.choice(("fraud", "legitimate")),
                      fraud_outcome=str(rng.randrange(2)), score=str(rng.random()),
                      chargeback="1") for r in rows]
        if compute(noisy) != expected:
            problems.append("an outcome field changed a value")
    return problems


def wrong_window_edges(compute):
    """A window of w seconds before t covers t - w <= s < t, for K and P counts."""
    problems = []
    t = 20 * DAY
    for label, seconds in (("1h", HOUR), ("24h", DAY), ("7d", WEEK)):
        for offset, expected in ((seconds + 1, 0), (seconds, 1), (seconds - 1, 1), (1, 1), (0, 0)):
            value = compute([payment(1, t - offset), payment(2, t)])[1]
            for name in (f"k_count_{label}", f"p_count_{label}"):
                if value[name] != expected:
                    problems.append((name, offset))
    return problems


def wrong_schema(compute):
    vector = compute([payment(1, DAY)])[0]
    return [] if tuple(vector) == N3_INPUTS else [tuple(vector)]


SAFETY_CHECKS = (leaks_from_the_future, leaks_within_a_second, depends_on_input_order,
                 reads_labels_or_outcomes)


# ---- deliberately broken calculators: each safety check must catch at least one ----

def _toy(rows, *, earlier, inside, extra=lambda row, now: 0):
    """A slow calculator of a few inputs, with the time rules supplied by the caller."""
    keyed = lambda r: tuple(r[n] for n in ("card1", "card2", "card3", "card5", "card6", "addr1"))
    out = []
    for now in rows:
        t = int(now["TransactionDT"])
        mine = [r for r in rows if r is not now and keyed(r) == keyed(now)
                and earlier(int(r["TransactionDT"]), t, r, now)]
        vector = dict.fromkeys(N3_INPUTS)
        for label, w in (("1h", HOUR), ("24h", DAY), ("7d", WEEK)):
            count = sum(inside(t - int(r["TransactionDT"]), w) for r in mine)
            vector[f"k_count_{label}"] = vector[f"p_count_{label}"] = count + extra(now, mine)
        vector["k_amount_sum_24h"] = float(sum(Fraction(r["TransactionAmt"] or "0") for r in mine
                                               if inside(t - int(r["TransactionDT"]), DAY)))
        out.append(vector)
    return out


STRICT = dict(earlier=lambda s, t, r, now: s < t, inside=lambda age, w: age <= w)
MUTANTS = {
    "counts payments in the same second": dict(
        STRICT, earlier=lambda s, t, r, now: s <= t),
    "counts earlier IDs in the same second": dict(
        STRICT, earlier=lambda s, t, r, now: s < t or (s == t and
                                                         int(r["TransactionID"]) < int(now["TransactionID"]))),
    "counts future payments": dict(STRICT, earlier=lambda s, t, r, now: True),
    "reads the label": dict(STRICT, extra=lambda now, mine: int(now.get("isFraud") or 0)),
    "reads an analyst decision": dict(
        STRICT, extra=lambda now, mine: int(now.get("analyst_decision") == "fraud")),
    "leaves out a payment exactly one window ago": dict(STRICT, inside=lambda age, w: age < w),
}


class SchemaTests(TestCase):
    def test_the_38_inputs_are_the_frozen_n3_inputs_in_order(self):
        frozen = json.loads(FROZEN.read_text(encoding="utf-8"))["n3"]["inputs"]
        self.assertEqual(tuple(frozen), N3_INPUTS)
        self.assertEqual((38, 5, 10, 23, 28, 10), (
            len(N3_INPUTS), len(RELEASED_NUMERIC_INPUTS), len(RELEASED_CATEGORY_INPUTS),
            len(BEHAVIOUR_INPUTS), len(NUMERIC_INPUTS), len(CATEGORY_INPUTS)))
        self.assertEqual(set(N3_INPUTS), set(NUMERIC_INPUTS) | set(CATEGORY_INPUTS))
        self.assertEqual(BEHAVIOUR_INPUTS, tuple(n for names in FAMILIES.values() for n in names))
        self.assertEqual(("card1",), EXCLUDED_INPUTS)
        self.assertNotIn("card1", N3_INPUTS)
        self.assertEqual("n3-feature-contract-v2", FEATURE_VERSION)

    def test_every_vector_has_exactly_the_38_inputs_in_order_and_simple_types(self):
        rows = random_payments(1, 150)
        for vector in batch_n3_features(rows):
            self.assertEqual(N3_INPUTS, tuple(vector))
            for name in CATEGORY_INPUTS:
                self.assertTrue(vector[name] is None or isinstance(vector[name], str), name)
            for name in NUMERIC_INPUTS:
                value = vector[name]
                if value is not None:
                    self.assertIsInstance(value, (int, float), name)
                    self.assertNotIsInstance(value, bool, name)
                    self.assertTrue(math.isfinite(value), name)
            self.assertIsNotNone(vector["relative_hour"])

    def test_raw_card1_groups_history_but_is_never_an_input(self):
        rows = [payment(1, DAY, card1="1001"), payment(2, DAY + 5, card1="1001"),
                payment(3, DAY + 9, card1="1002")]
        vectors = batch_n3_features(rows)
        self.assertEqual([0, 1, 0], [v["card1_prior_count"] for v in vectors])
        self.assertEqual([0, 1, 0], [v["k_count_1h"] for v in vectors])
        for vector in vectors:
            self.assertNotIn("card1", vector)
            self.assertNotIn("1001", [v for v in vector.values() if isinstance(v, str)])

    def test_only_permitted_source_fields_are_read(self):
        self.assertEqual(("TransactionID", "TransactionDT") + ALLOWED_CURRENT_FIELDS, SOURCE_FIELDS)
        rows = random_payments(2, 120)
        expected = batch_n3_features(rows)
        rng = random.Random(3)
        noisy = [dict(r, **{name: str(rng.randrange(1_000)) for name in EXCLUDED_SOURCES})
                 for r in rows]
        self.assertEqual(expected, batch_n3_features(noisy))

    def test_relative_hour_is_a_dataset_cycle_and_never_missing(self):
        for when in (0, 1, 3_599, 3_600, 86_399, 86_400, 5 * DAY + 13 * HOUR + 59):
            vector = batch_n3_features([payment(1, when, "", card1="", addr1="")])[0]
            self.assertEqual(when // HOUR % 24, vector["relative_hour"])
            self.assertIsInstance(vector["relative_hour"], int)


class SourceTests(TestCase):
    def test_the_calculators_are_the_ones_n3_was_confirmed_with(self):
        identity = json.loads(FROZEN.read_text(encoding="utf-8"))["identity"]["code_sha256"]
        for relative, wanted in SOURCE_SHA256.items():
            self.assertEqual(identity[relative], wanted, relative)
        verify_sources()

    def test_a_changed_calculator_is_refused(self):
        with tempfile.TemporaryDirectory() as folder:
            for relative in SOURCE_SHA256:
                target = Path(folder) / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, target)
            verify_sources(folder)
            for relative in SOURCE_SHA256:
                target = Path(folder) / relative
                kept = target.read_bytes()
                target.write_bytes(kept + b"\n")
                with self.subTest(relative=relative), self.assertRaisesRegex(ValueError, "changed"):
                    verify_sources(folder)
                target.write_bytes(kept)


class TimeSafetyTests(TestCase):
    def test_the_product_passes_every_safety_check(self):
        for seed in range(6):
            rows = random_payments(seed, 120, days=(2, 9)[seed % 2], step=(1_800, 7_200)[seed % 2])
            for check in SAFETY_CHECKS:
                with self.subTest(seed=seed, check=check.__name__):
                    self.assertEqual([], check(batch_n3_features, rows))
        self.assertEqual([], wrong_window_edges(batch_n3_features))
        self.assertEqual([], wrong_schema(batch_n3_features))

    def test_the_fixtures_really_have_shared_seconds_and_window_edges(self):
        rows = random_payments(1, 120, days=9, step=7_200)
        times = [int(r["TransactionDT"]) for r in rows]
        self.assertGreater(len(times) - len(set(times)), 20)
        edges = sum(b - a in (HOUR, DAY, WEEK) for i, a in enumerate(times) for b in times[i + 1:])
        self.assertGreater(edges, 20)

    def test_each_safety_check_catches_a_deliberately_broken_calculator(self):
        rows = random_payments(4, 80, days=9, step=7_200)
        correct = lambda r: _toy(r, **STRICT)
        for check in SAFETY_CHECKS:
            self.assertEqual([], check(correct, rows), check.__name__)
        self.assertEqual([], wrong_window_edges(correct))
        caught = {}
        for name, rules in MUTANTS.items():
            broken = lambda r, rules=rules: _toy(r, **rules)
            caught[name] = [check.__name__ for check in SAFETY_CHECKS if check(broken, rows)]
            if wrong_window_edges(broken):
                caught[name].append("wrong_window_edges")
        self.assertEqual({
            # The edge check also holds a payment in the same second, which must count 0.
            "counts payments in the same second": ["leaks_within_a_second", "wrong_window_edges"],
            "counts earlier IDs in the same second": ["leaks_within_a_second",
                                                      "depends_on_input_order",
                                                      "wrong_window_edges"],
            "counts future payments": ["leaks_from_the_future", "leaks_within_a_second",
                                       "wrong_window_edges"],
            "reads the label": ["reads_labels_or_outcomes"],
            "reads an analyst decision": ["reads_labels_or_outcomes"],
            "leaves out a payment exactly one window ago": ["wrong_window_edges"],
        }, caught)
        self.assertTrue(wrong_schema(lambda r: [dict(card1="1", **v) for v in batch_n3_features(r)]))

    def test_a_payment_one_second_earlier_counts_and_one_in_the_same_second_never_does(self):
        t = 10 * DAY
        earlier, tied = batch_n3_features([payment(1, t - 1, "5"), payment(2, t, "7")]), \
            batch_n3_features([payment(1, t, "5"), payment(2, t, "7")])
        self.assertEqual((1, 1, 1, 5.0), tuple(earlier[1][n] for n in (
            "card1_prior_count", "proxy_prior_count", "k_count_1h", "k_amount_sum_24h")))
        for vector in tied:
            self.assertEqual((0, 0, 0, 0), tuple(vector[n] for n in (
                "card1_prior_count", "proxy_prior_count", "k_count_1h", "k_amount_sum_24h")))
            self.assertIsNone(vector["k_seconds_since_last"])
            self.assertIsNone(vector["card1_prior_mean_amount"])

    def test_all_time_history_and_windows_expire_independently(self):
        rows = [payment(1, DAY, "5"), payment(2, DAY + 60, "7"), payment(3, 9 * DAY, "9")]
        value = batch_n3_features(rows)[-1]
        self.assertEqual((2, 6.0, 2, 6.0), tuple(value[n] for n in (
            "card1_prior_count", "card1_prior_mean_amount", "proxy_prior_count",
            "proxy_prior_mean_amount")))
        self.assertEqual((0, 0, 0, 0), tuple(value[n] for n in (
            "k_count_7d", "k_amount_sum_7d", "k_same_amount_7d", "k_payer_domains_7d")))
        self.assertEqual(8 * DAY - 60, value["k_seconds_since_last"])
        self.assertIsNone(value["k_speed_up"])


class LabelTests(TestCase):
    def test_a_label_is_refused_in_batch_and_replay(self):
        rows = [payment(1, DAY), dict(payment(2, DAY + 1), isFraud="0")]
        with self.assertRaisesRegex(ValueError, "labels"):
            batch_n3_features(rows)
        replay = N3FeatureReplay()
        replay.process_timestamp([payment(1, DAY)])
        with self.assertRaisesRegex(ValueError, "labels"):
            replay.process_timestamp([rows[1]])

    def test_outcomes_and_decisions_change_nothing(self):
        self.assertEqual([], reads_labels_or_outcomes(batch_n3_features, random_payments(8, 120)))


class MissingAndFirstTests(TestCase):
    def test_the_very_first_payment(self):
        value = batch_n3_features([payment(1, 2 * DAY + 5 * HOUR, "12.25")])[0]
        expected = {
            "TransactionAmt": 12.25, "card1_prior_count": 0, "card1_prior_mean_amount": None,
            "proxy_prior_count": 0, "proxy_prior_mean_amount": None, "ProductCD": "W",
            "card2": "20", "card3": "30", "card4": "visa", "card5": "50", "card6": "debit",
            "addr1": "300", "addr2": "87", "P_emaildomain": "a.test", "R_emaildomain": None,
            "k_count_1h": 0, "k_count_24h": 0, "k_count_7d": 0, "p_count_1h": 0,
            "p_count_24h": 0, "p_count_7d": 0, "k_amount_sum_24h": 0.0, "k_amount_sum_7d": 0.0,
            "k_seconds_since_last": None, "p_seconds_since_last": None, "k_amount_ratio": None,
            "k_amount_distance": None, "k_same_amount_24h": 0, "k_same_amount_7d": 0,
            "amount_decimal_part": 0.25, "k_new_payer_domain": None, "cards_new_region": None,
            "k_new_product": None, "k_speed_up": None, "k_payer_domains_7d": 0,
            "cards_regions_7d": 0, "same_charge_cards_24h": 0, "relative_hour": 5}
        self.assertEqual(N3_INPUTS, tuple(expected))
        for name in N3_INPUTS:
            self.assertTrue(same(expected[name], value[name]), (name, value[name]))

    def test_a_card_never_seen_before_gets_no_borrowed_history(self):
        rows = [payment(i, DAY + i * 60, "20") for i in range(1, 6)]
        rows.append(payment(9, DAY + 600, "20", card1="5555"))
        value = batch_n3_features(rows)[-1]
        self.assertEqual((0, 0, 0, 0, 0.0), tuple(value[n] for n in (
            "card1_prior_count", "proxy_prior_count", "k_count_7d", "p_count_7d", "k_amount_sum_7d")))
        for name in ("card1_prior_mean_amount", "k_amount_ratio", "k_amount_distance",
                     "k_seconds_since_last", "k_new_product", "k_speed_up"):
            self.assertIsNone(value[name], name)
        self.assertEqual(1, value["same_charge_cards_24h"])  # A charge across cards is not card history.

    def test_missing_values_are_missing_never_zero_and_never_shared(self):
        for blank in ("", "   ", None):
            rows = [payment(i, DAY + i, card1=blank, addr1=blank, P_emaildomain=blank,
                            ProductCD=blank, card4=blank) for i in range(1, 4)]
            for value in batch_n3_features(rows):
                for name in ("card1_prior_count", "card1_prior_mean_amount", "proxy_prior_count",
                             "proxy_prior_mean_amount", "ProductCD", "card4", "addr1",
                             "P_emaildomain", "same_charge_cards_24h", "cards_regions_7d"):
                    self.assertIsNone(value[name], (blank, name))
                for name in BEHAVIOUR_INPUTS:
                    if name.startswith(("k_", "p_")):
                        self.assertIsNone(value[name], (blank, name))
        missing = batch_n3_features([payment(1, DAY, "7"), payment(2, DAY + 9, "")])[1]
        for name in ("TransactionAmt", "amount_decimal_part", "k_amount_ratio", "k_same_amount_24h",
                     "same_charge_cards_24h"):
            self.assertIsNone(missing[name], name)
        self.assertEqual((1, 7.0, 1, 7.0), tuple(missing[n] for n in (
            "card1_prior_count", "card1_prior_mean_amount", "k_count_1h", "k_amount_sum_24h")))

    def test_blank_text_and_none_mean_the_same(self):
        rows = random_payments(6, 90)
        as_none = [{k: (None if v == "" else v) for k, v in r.items()} for r in rows]
        padded = [{k: (" " if v == "" else v) for k, v in r.items()} for r in rows]
        expected = batch_n3_features(rows)
        self.assertEqual(expected, batch_n3_features(as_none))
        self.assertEqual(expected, batch_n3_features(padded))

    def test_unknown_category_text_is_kept_for_the_code_table(self):
        value = batch_n3_features([payment(1, DAY, card4="never-seen-network", P_emaildomain=" new.test ")])[0]
        self.assertEqual(("never-seen-network", "new.test"), (value["card4"], value["P_emaildomain"]))

    def test_invalid_payments_are_refused(self):
        for bad in ("abc", "nan", "inf", "-5", "1.0000001"):
            with self.subTest(amount=bad), self.assertRaises(ValueError):
                batch_n3_features([payment(1, DAY, bad)])
        for rows in ([payment(1, DAY), payment(1, DAY + 5)], [payment(1, "12.5")],
                     [payment("x", DAY)], [payment(1, -1)]):
            with self.assertRaises(ValueError):
                batch_n3_features(rows)

    def test_the_supported_amount_domain_is_refused_exactly_never_rounded(self):
        """Missing, or a finite, non-negative amount with at most six decimals. The rule is the
        frozen research calculator's. Nothing is rounded, cut, replaced or sent to A0 instead."""
        from decimal import Decimal
        for good, value in (("", None), ("0", 0.0), ("-0", 0.0), ("49.99", 49.99),
                            ("1.000001", 1.000001), ("1e-6", 0.000001), (49.99, 49.99),
                            (Decimal("12.500000"), 12.5), (7, 7.0)):
            with self.subTest(amount=good):
                vector = batch_n3_features([payment(1, DAY, good)])[0]
                self.assertEqual(value, vector["TransactionAmt"])
        for bad in ("-0.01", "1.0000001", "0.30000000000000004", 0.1 + 0.2, -5.0, "1e400",
                    "nan", "inf", "abc", True):
            with self.subTest(amount=bad), self.assertRaises(ValueError):
                batch_n3_features([payment(1, DAY, bad)])
        # A0 keeps its own wider rule, unchanged: negative and long amounts are still accepted.
        self.assertEqual([-0.01, 0.1 + 0.2], [v["TransactionAmt"] for v in batch_features(
            [payment(1, DAY, "-0.01"), payment(2, DAY + 1, 0.1 + 0.2)])])

    def test_a_rejected_second_leaves_the_replay_unusable(self):
        for bad in ([payment(2, DAY + 5, "-1")], [payment(2, DAY)], [payment(1, DAY + 5)]):
            replay = N3FeatureReplay()
            replay.process_timestamp([payment(1, DAY)])
            with self.assertRaises(ValueError):
                replay.process_timestamp(bad)
            with self.assertRaisesRegex(RuntimeError, "start a new replay"):
                replay.process_timestamp([payment(3, DAY + 10)])
        replay = N3FeatureReplay()
        replay.process_timestamp([payment(1, DAY)])
        with self.assertRaises(ValueError):
            replay.process_timestamp([payment(2, DAY + 1), payment(3, DAY + 2)])


class ParityTests(TestCase):
    def test_batch_equals_step_by_step_replay_in_any_order_inside_a_second(self):
        for seed in range(10):
            rows = random_payments(seed, 140, days=(2, 9)[seed % 2], step=(1_800, 7_200)[seed % 2])
            batch = by_id(rows, batch_n3_features(rows))
            rng = random.Random(seed)
            self.assertEqual(batch, replay_by_second(rows))
            self.assertEqual(batch, replay_by_second(rows, lambda g: rng.sample(g, len(g))))

    def test_released_inputs_equal_a0_and_behaviour_inputs_equal_research(self):
        for seed in range(10):
            rows = random_payments(seed, 140, days=(3, 12)[seed % 2])
            product, a0, research = batch_n3_features(rows), batch_features(rows), recent_behaviour(rows)
            for vector, old, new in zip(product, a0, research, strict=True):
                for name in RELEASED_NUMERIC_INPUTS + RELEASED_CATEGORY_INPUTS:
                    self.assertTrue(same(old[name], vector[name]), (seed, name))
                for name in BEHAVIOUR_INPUTS:
                    self.assertTrue(same(new[name], vector[name]), (seed, name))
                    self.assertIs(type(new[name]), type(vector[name]), (seed, name))

    def test_behaviour_inputs_equal_the_independent_slow_calculator(self):
        compared = 0
        for seed in range(20):
            rows = random_payments(100 + seed, 100, days=(2, 10, 25)[seed % 3])
            for fast, slow in zip(batch_n3_features(rows), reference(rows), strict=True):
                for name in BEHAVIOUR_INPUTS:
                    if slow[name] is None or fast[name] is None:
                        self.assertIs(slow[name], fast[name], (seed, name))
                    else:
                        self.assertTrue(math.isclose(slow[name], fast[name], rel_tol=1e-12,
                                                     abs_tol=1e-12), (seed, name))
                    compared += 1
        self.assertEqual(20 * 100 * 23, compared)

    def test_model_matrix_equals_the_research_matrix_byte_for_byte(self):
        """The research path that built N3's rows: build_table, then the native encoder
        without raw card1 and with all five behaviour families."""
        for seed in range(6):
            rows = random_payments(200 + seed, 160, days=(3, 10)[seed % 2])
            ordered = sorted(rows, key=lambda r: (int(r["TransactionDT"]), int(r["TransactionID"])))
            table = build_table(ordered)
            everything = np.arange(len(ordered))
            encoder = fit_encoder("native", table, everything, tuple(FAMILIES),
                                  without_inputs=("card1",))
            self.assertEqual(N3_INPUTS, encoder.names)
            research = encoder.transform(table, everything).values
            product = batch_n3_features(ordered)
            numeric = [N3_INPUTS.index(n) for n in NUMERIC_INPUTS]
            self.assertEqual(research[:, numeric].tobytes(), numeric_matrix(product).tobytes(), seed)
            for name in CATEGORY_INPUTS:
                codes = np.array([encoder.vocabularies[name].code(v[name]) for v in product],
                                 dtype=np.float32)
                self.assertEqual(research[:, N3_INPUTS.index(name)].tobytes(), codes.tobytes(),
                                 (seed, name))
            self.assertTrue(np.isnan(research[:, numeric]).any())  # Missing values were exercised.

    def test_repeated_runs_and_fresh_processes_give_identical_bytes(self):
        rows = random_payments(42, 200, days=9)
        first = numeric_matrix(batch_n3_features(rows))
        self.assertEqual(first.tobytes(), numeric_matrix(batch_n3_features(rows)).tobytes())
        digest = hashlib.sha256(first.tobytes() + json.dumps(
            [[v[n] for n in CATEGORY_INPUTS] for v in batch_n3_features(rows)]).encode()).hexdigest()
        script = ("import hashlib, json; from core.n3_features import *; "
                  "from tests.experiment_fixtures import random_payments; "
                  "v = batch_n3_features(random_payments(42, 200, days=9)); "
                  "print(hashlib.sha256(numeric_matrix(v).tobytes() + json.dumps("
                  "[[x[n] for n in CATEGORY_INPUTS] for x in v]).encode()).hexdigest())")
        for seed in ("0", "1", "12345"):
            env = {**os.environ, "PYTHONHASHSEED": seed}
            out = subprocess.run([sys.executable, "-c", script], cwd=ROOT, env=env,
                                 capture_output=True, text=True, check=True).stdout.strip()
            self.assertEqual(digest, out, seed)


class MatrixTests(TestCase):
    def test_missing_becomes_nan_and_bad_vectors_are_refused(self):
        vector = batch_n3_features([payment(1, DAY, "")])[0]
        values = numeric_matrix([vector])
        self.assertEqual((1, 28), values.shape)
        self.assertEqual(np.float32, values.dtype)
        self.assertTrue(np.isnan(values[0, NUMERIC_INPUTS.index("TransactionAmt")]))
        self.assertEqual(0, values[0, NUMERIC_INPUTS.index("card1_prior_count")])
        reordered = dict(reversed(list(vector.items())))
        for bad in (reordered, {**vector, "card1": "1001"}, {k: v for k, v in vector.items()
                                                            if k != "relative_hour"},
                    {**vector, "k_count_1h": True}, {**vector, "k_count_1h": "3"},
                    {**vector, "k_amount_ratio": float("inf")}):
            with self.assertRaises(ValueError):
                numeric_matrix([bad])


class A0RegressionTests(TestCase):
    def test_a0_values_and_fields_are_unchanged_by_running_n3(self):
        rows = random_payments(7, 150)
        before = batch_features(rows)
        batch_n3_features(rows)
        replay_by_second(rows)
        self.assertEqual(before, batch_features(rows))
        self.assertEqual(set(ALLOWED_CURRENT_FIELDS) | {
            "card1_prior_count", "card1_prior_mean_amount", "proxy_prior_count",
            "proxy_prior_mean_amount"}, set(before[0]))
        self.assertIn("card1", before[0])  # A0 still reads raw card1, as version 1 allows.

    def test_a0_runtime_and_its_source_are_untouched(self):
        from api import model_runtime
        self.assertEqual("p1-t2-point-in-time", model_runtime.FEATURE_VERSION)
        digest = hashlib.sha256((ROOT / "core/features.py").read_bytes()).hexdigest()
        self.assertEqual(SOURCE_SHA256["core/features.py"], digest)
        contract = (ROOT / "docs/FEATURE_CONTRACT.md").read_text(encoding="utf-8")
        self.assertNotIn("k_count_1h", contract)
