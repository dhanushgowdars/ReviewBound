"""Stage 4 behaviour rules, on invented facts only. Points and thresholds are proposed, not frozen."""

from __future__ import annotations

from dataclasses import replace
from itertools import combinations
import re
from unittest import TestCase
from unittest.mock import patch

from core import behaviour_rules as br
from core.behaviour_rules import Facts, RulesRefused, assess

COMPLETE = Facts(scope="test_mode", amount=5_000, currency="INR", customer_ref="c-1",
                 earlier_count=3, earlier_median=5_000.0, orders_last_24h=1, failed_attempts_before_paid=0,
                 merchant_chargebacks=0, razorpay_disputes=0, billing_country="IN", shipping_country="IN",
                 merchant_order_count=3, payment_linked=True, payment_amount_matches=True,
                 items_total_matches=True)
FIRING = {"BR-1": {"failed_attempts_before_paid": 3}, "BR-2": {"orders_last_24h": 3},
          "BR-3": {"amount": 15_000}, "BR-4": {"merchant_chargebacks": 1},
          "BR-5": {"shipping_country": "AE"}}


def with_rules(*rules: str) -> Facts:
    change = {}
    for rule in rules:
        change.update(FIRING[rule])
    return replace(COMPLETE, **change)


class BehaviourRules(TestCase):
    """BR-1's own behaviour is tested with its switch on, as it will run after the Razorpay check."""

    def setUp(self):
        switch = patch.object(br, "BR1_ENABLED_FOR_MERCHANTS", True)
        switch.start()
        self.addCleanup(switch.stop)

    def test_a_complete_quiet_order_is_none_found_with_good_evidence(self):
        result = assess(COMPLETE)
        self.assertEqual(("none_found", 0, "good", ()), (result.band, result.total, result.evidence_quality,
                                                          result.reasons))
        self.assertIn("does not mean the order is safe", result.band_wording)

    def test_each_rule_fires_alone_with_its_points(self):
        for rule in FIRING:
            with self.subTest(rule=rule):
                result = assess(with_rules(rule))
                self.assertEqual([rule], [reason.rule for reason in result.reasons])
                self.assertEqual(br.RULES[rule][1], result.total)

    def test_no_single_rule_or_group_reaches_strong_and_every_combination_adds_up(self):
        for size in range(len(FIRING) + 1):
            for rules in combinations(FIRING, size):
                with self.subTest(rules=rules):
                    result = assess(with_rules(*rules))
                    groups = {br.RULES[rule][0] for rule in rules}
                    expected = sum(min(sum(br.RULES[r][1] for r in rules if br.RULES[r][0] == g),
                                       br.GROUP_CAPS.get(g, 10**6)) for g in groups)
                    self.assertEqual(expected, result.total)
                    if len(groups) <= 1:
                        self.assertNotEqual("strong", result.band)
        self.assertEqual(85, assess(with_rules(*FIRING)).total)

    def test_the_burst_cap_keeps_two_related_signals_below_strong(self):
        result = assess(with_rules("BR-1", "BR-2"))
        self.assertEqual((30, "some"), (result.total, result.band))
        self.assertEqual("strong", assess(with_rules("BR-2", "BR-3")).band)

    def test_every_total_has_one_band(self):
        self.assertEqual({"none_found"}, {br.band_for(t) for t in range(0, 10)})
        self.assertEqual({"some"}, {br.band_for(t) for t in range(10, 35)})
        self.assertEqual({"strong"}, {br.band_for(t) for t in range(35, 200)})
        for bad in (-1, 1.5, True):
            with self.subTest(bad=bad), self.assertRaises(RulesRefused):
                br.band_for(bad)

    def test_missing_facts_add_nothing_and_lower_evidence_quality(self):
        bare = Facts(scope="test_mode", amount=900_000, currency="INR")
        result = assess(bare)
        self.assertEqual((0, "none_found", "poor"), (result.total, result.band, result.evidence_quality))
        self.assertIn("payment attempts (not collected)", result.not_checked)
        partial = replace(COMPLETE, shipping_country=None)
        self.assertEqual(("partial", 0), (assess(partial).evidence_quality, assess(partial).total))

    def test_class_b_not_collected_caps_evidence_at_partial_and_leaves_br1_off(self):
        facts = replace(COMPLETE, failed_attempts_before_paid=None, razorpay_disputes=None)
        result = assess(facts)
        self.assertEqual(("partial", 0), (result.evidence_quality, result.total))

    def test_a_new_customer_adds_nothing(self):
        new = replace(COMPLETE, earlier_count=0, earlier_median=None, orders_last_24h=1, merchant_order_count=0, amount=10**9)
        self.assertEqual(0, assess(new).total)
        few = replace(COMPLETE, earlier_count=2, earlier_median=100.0, amount=10**9)  # Fewer than three earlier orders.
        self.assertEqual(0, assess(few).total)

    def test_data_problems_are_shown_and_never_scored(self):
        result = assess(replace(COMPLETE, payment_amount_matches=False, items_total_matches=False))
        self.assertEqual((0, "none_found", 2), (result.total, result.band, len(result.data_problems)))

    def test_disputes_from_both_sources_count_once_and_name_each(self):
        result = assess(replace(COMPLETE, merchant_chargebacks=1, razorpay_disputes=2))
        self.assertEqual(25, result.total)
        self.assertIn("merchant's records", result.reasons[0].sentence)
        self.assertIn("Razorpay's records", result.reasons[0].sentence)

    def test_age_is_shown_and_never_changes_points(self):
        fresh = assess(replace(with_rules("BR-2"), ages={"orders": 120}))
        old = assess(replace(with_rules("BR-2"), ages={"orders": 9 * 86_400}))
        self.assertEqual(fresh.total, old.total)
        self.assertIn("2 minutes ago", fresh.reasons[0].sentence)
        self.assertIn("216 hours ago", old.reasons[0].sentence)

    def test_only_test_mode_or_invented_orders_and_each_is_labelled(self):
        self.assertEqual("Test Mode data", assess(COMPLETE).scope_label)
        self.assertEqual("Invented orders", assess(replace(COMPLETE, scope="synthetic_demo")).scope_label)
        for scope in ("live", "ieee-cis-historical", "merchant", ""):
            with self.subTest(scope=scope), self.assertRaisesRegex(RulesRefused, "only on Test Mode"):
                assess(replace(COMPLETE, scope=scope))

    def test_same_facts_same_result(self):
        facts = with_rules("BR-2", "BR-4", "BR-5")
        self.assertEqual(assess(facts), assess(facts))

    def test_no_probability_or_safe_claim_in_any_wording(self):
        texts = [*br.BANDS.values()]
        for size in range(len(FIRING) + 1):
            for rules in combinations(FIRING, size):
                result = assess(replace(with_rules(*rules), payment_amount_matches=False))
                texts += [r.sentence for r in result.reasons] + list(result.data_problems)
        for text in texts:
            with self.subTest(text=text):
                self.assertNotRegex(text, r"%|probab|likel|chance|fraud")
                self.assertFalse(re.search(r"\bsafe\b", text) and "does not mean" not in text)

    def test_the_frozen_values_are_the_owner_s(self):
        self.assertTrue(br.DEFINITIONS_FROZEN)
        self.assertEqual("behaviour-rules-v1", assess(COMPLETE).definitions)
        self.assertEqual({"BR-1": 30, "BR-2": 20, "BR-3": 20, "BR-4": 25, "BR-5": 10, "BR-6": 0},
                         {rule: points for rule, (_, points) in br.RULES.items()})
        self.assertEqual(({"Burst": 30}, 35, 10), (br.GROUP_CAPS, br.STRONG, br.SOME))

    def test_only_the_bridge_test_and_the_review_desk_use_the_rules(self):
        from pathlib import Path

        root = Path(br.__file__).resolve().parents[1]
        users = sorted(str(p.relative_to(root)).replace("\\", "/") for p in root.rglob("*.py")
                       if p.parts[len(root.parts)] not in ("tests", ".venv", "node_modules")
                       and re.search(r"^\s*(from|import)\s+core(\.behaviour_rules| import behaviour_rules)",
                                     p.read_text(encoding="utf-8", errors="replace"), re.MULTILINE))
        # Stage 5: the review desk service bands Test Mode orders. Nothing in the final test or the
        # benchmark code may import the rules.
        self.assertEqual(["api/services/review_desk.py", "experiments/bridge_test.py"], users)


class FailedAttemptsOff(TestCase):
    """The owner's rule: BR-1 stays off for merchant orders until the Razorpay verification passes."""

    def test_br1_is_off_and_listed_as_not_checked(self):
        self.assertFalse(br.BR1_ENABLED_FOR_MERCHANTS)
        result = assess(with_rules("BR-1"))
        self.assertEqual((0, ()), (result.total, result.reasons))
        self.assertIn("payment attempts (rule off until the Razorpay check passes)", result.not_checked)
        self.assertEqual("partial", result.evidence_quality)


class BridgePoints(TestCase):
    def test_same_points_as_the_rules_and_no_band_or_app_output(self):
        facts = replace(COMPLETE, scope="historical_bridge", failed_attempts_before_paid=None,
                        merchant_chargebacks=None, razorpay_disputes=None, orders_last_24h=3, amount=15_000,
                        shipping_country="AE")
        self.assertEqual(50, br.bridge_points(facts))
        with self.assertRaisesRegex(RulesRefused, "only on Test Mode"):
            assess(facts)

    def test_untestable_facts_are_refused(self):
        with self.assertRaisesRegex(RulesRefused, "cannot test attempts or disputes"):
            br.bridge_points(replace(COMPLETE, scope="historical_bridge"))

    def test_refused_unless_frozen(self):
        with patch.object(br, "DEFINITIONS_FROZEN", False), self.assertRaisesRegex(RulesRefused, "frozen"):
            br.bridge_points(replace(COMPLETE, failed_attempts_before_paid=None, merchant_chargebacks=None,
                                     razorpay_disputes=None))

    def test_earlier_summary(self):
        self.assertEqual((3, 5_000.0), br.earlier_summary([6_000, 4_000, 5_000]))
        self.assertEqual((0, None), br.earlier_summary([]))
