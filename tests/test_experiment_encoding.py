"""Encoders learn from fitting rows only and keep missing, rare and unseen apart."""

from unittest import TestCase

import numpy as np

from core.features import batch_features
from experiments.encoding import ENCODINGS, RARE_BELOW, fit_encoder
from experiments.features import FAMILIES, NAMES, recent_behaviour
from experiments.table import build_table
from pipeline.preprocess import CATEGORICAL_FIELDS, INPUT_FIELDS, fit_preprocessor
from tests.experiment_fixtures import DAY, payment, random_payments


def dense(encoded):
    values = encoded.values
    return values.toarray() if hasattr(values, "toarray") else values


class TableTests(TestCase):
    def test_table_equals_both_calculators_and_refuses_labels(self):
        rows = random_payments(11, 200)
        table = build_table(iter(rows))
        self.assertEqual(batch_features(rows), table.released)
        expected = np.array([[np.nan if v[n] is None else v[n] for n in NAMES]
                             for v in recent_behaviour(rows)], np.float32)
        np.testing.assert_array_equal(expected, table.recent)
        with self.assertRaises(ValueError):
            build_table([dict(rows[0], isFraud="0")])


class EncoderTests(TestCase):
    def setUp(self):
        self.payments = random_payments(12, 400)
        self.table = build_table(self.payments)
        self.fit, self.later = np.arange(250), np.arange(250, 400)

    def test_one_hot_without_new_inputs_is_exactly_the_released_preprocessor(self):
        released = fit_preprocessor(self.table.released[:250])
        encoder = fit_encoder("one_hot", self.table, self.fit)
        self.assertEqual(released.feature_names, encoder.names)
        for rows in (self.fit, self.later):
            expected = released.transform([self.table.released[i] for i in rows])
            actual = encoder.transform(self.table, rows).values
            for part in ("data", "indices", "indptr"):
                np.testing.assert_array_equal(getattr(expected, part), getattr(actual, part))

    def test_later_rows_cannot_change_what_was_learned(self):
        altered = build_table(self.payments[:250] + [
            dict(row, card1="new", ProductCD="new", P_emaildomain="new") for row in self.payments[250:]])
        for encoding in ENCODINGS:
            one = fit_encoder(encoding, self.table, self.fit, tuple(FAMILIES))
            two = fit_encoder(encoding, altered, self.fit, tuple(FAMILIES))
            self.assertEqual(one.describe(), two.describe())
            np.testing.assert_array_equal(dense(one.transform(self.table, self.fit)),
                                          dense(two.transform(altered, self.fit)))

    def test_missing_unseen_and_rare_values(self):
        rows = [payment(i, DAY + i, card1="common" if i < RARE_BELOW else "rare",
                        card4="" if i == 0 else "visa") for i in range(RARE_BELOW + 5)]
        rows.append(payment(900, 2 * DAY, card1="never", card4="never", amount=""))
        rows.append(payment(901, 2 * DAY + 1, card1="", card4=""))
        table = build_table(rows)
        fit, new = np.arange(RARE_BELOW + 5), np.array([RARE_BELOW + 5, RARE_BELOW + 6])
        native = fit_encoder("native", table, fit)
        at = native.names.index
        seen, later = native.transform(table, fit).values, native.transform(table, new).values
        self.assertEqual({1., 2.}, set(seen[:, at("card1")]))
        self.assertEqual([3., 0.], list(later[:, at("card1")]))     # Unseen, then missing.
        self.assertEqual([2., 0.], list(later[:, at("card4")]))
        self.assertTrue(np.isnan(later[0, at("TransactionAmt")]))   # Not filled in.
        grouped = fit_encoder("native_grouped", table, fit)
        at = grouped.names.index
        seen, later = grouped.transform(table, fit).values, grouped.transform(table, new).values
        self.assertEqual([1., 2.], [seen[0, at("card1")], seen[-1, at("card1")]])
        self.assertEqual([2., 0.], list(later[:, at("card1")]))     # Unseen joins rare.
        share = later[:, at("card1_fitting_share")]
        self.assertEqual(0, share[0])
        self.assertTrue(np.isnan(share[1]))
        self.assertAlmostEqual(5 / (RARE_BELOW + 5), float(seen[-1, at("card1_fitting_share")]), 6)

    def test_every_code_column_is_declared_as_a_category(self):
        for encoding in ("native", "native_grouped"):
            encoded = fit_encoder(encoding, self.table, self.fit).transform(self.table, self.fit)
            self.assertEqual(CATEGORICAL_FIELDS, tuple(encoded.names[i] for i in encoded.categorical))

    def test_families_switch_independently_and_columns_trace_to_inputs(self):
        for encoding in ENCODINGS:
            plain = fit_encoder(encoding, self.table, self.fit)
            for family, names in FAMILIES.items():
                encoder = fit_encoder(encoding, self.table, self.fit, (family,))
                self.assertEqual(plain.names + names, encoder.names)
                encoded = encoder.transform(self.table, self.later)
                np.testing.assert_array_equal(
                    dense(encoded)[:, -len(names):],
                    self.table.recent[np.ix_(self.later, [NAMES.index(n) for n in names])])
            sources = {encoder.source_of(column) for column in encoder.names}
            self.assertEqual(set(INPUT_FIELDS) | set(FAMILIES["time"]), sources)
            bare = fit_encoder(encoding, self.table, self.fit, released_history=False)
            self.assertFalse([n for n in bare.names if "prior" in n])

    def test_repeating_gives_the_same_bytes_and_bad_requests_fail(self):
        for encoding in ENCODINGS:
            runs = [fit_encoder(encoding, build_table(self.payments), self.fit, ("amount",))
                    for _ in range(2)]
            self.assertEqual(runs[0].describe(), runs[1].describe())
        for bad in (("target", ()), ("native", ("graph",)), ("native", ("time", "time"))):
            with self.assertRaises(ValueError):
                fit_encoder(bad[0], self.table, self.fit, bad[1])
        with self.assertRaises(ValueError):
            fit_encoder("native", self.table, np.array([], int))
