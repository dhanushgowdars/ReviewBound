"""A slow, separate calculator for the 23 proposed inputs.

It scans every payment for every answer and uses exact fractions and the statistics module.
It shares no code with experiments/features.py, so agreement is evidence and not repetition.
"""

from fractions import Fraction
import statistics

HOUR, DAY = 3_600, 86_400
K = ("card1", "card2", "card3", "card5", "card6", "addr1")
P = ("card1", "addr1", "P_emaildomain")
CARDS = K[:-1]


def reference(rows):
    return [_one(row, rows) for row in rows]


def _same(names, a, b):
    return all(a[n] != "" and a[n] == b[n] for n in names)


def _one(now, rows):
    t = int(now["TransactionDT"])
    before = [r for r in rows if int(r["TransactionDT"]) < t]

    def recent(seconds, group):
        return [r for r in group if t - int(r["TransactionDT"]) <= seconds]

    known_k, known_p, known_cards = (all(now[n] != "" for n in names) for names in (K, P, CARDS))
    mine = [r for r in before if _same(K, now, r)]
    pair = [r for r in before if _same(P, now, r)]
    cards = [r for r in before if _same(CARDS, now, r)]
    amount = Fraction(now["TransactionAmt"]) if now["TransactionAmt"] != "" else None
    money = lambda group: [Fraction(r["TransactionAmt"]) for r in group if r["TransactionAmt"] != ""]

    out = {}
    for label, seconds in (("1h", HOUR), ("24h", DAY), ("7d", 7 * DAY)):
        out[f"k_count_{label}"] = len(recent(seconds, mine)) if known_k else None
        out[f"p_count_{label}"] = len(recent(seconds, pair)) if known_p else None
    for label, seconds in (("24h", DAY), ("7d", 7 * DAY)):
        group = recent(seconds, mine)
        out[f"k_amount_sum_{label}"] = (
            None if not known_k or (group and not money(group)) else sum(money(group)))
        out[f"k_same_amount_{label}"] = (
            None if not known_k or amount is None else sum(v == amount for v in money(group)))
    for name, known, group in (("k", known_k, mine), ("p", known_p, pair)):
        out[f"{name}_seconds_since_last"] = (
            t - max(int(r["TransactionDT"]) for r in group) if known and group else None)

    past = money(mine)
    out["k_amount_ratio"] = out["k_amount_distance"] = None
    if known_k and amount is not None and len(past) >= 3:
        mean = sum(past) / len(past)
        if mean >= 1:
            out["k_amount_ratio"] = amount / mean
        out["k_amount_distance"] = float(amount - mean) / max(float(statistics.stdev(past)), 1.0)
    out["amount_decimal_part"] = amount - int(amount) if amount is not None else None

    def is_new(field, known, group):
        seen = {r[field] for r in group if r[field] != ""}
        return None if not known or now[field] == "" or not seen else int(now[field] not in seen)

    out["k_new_payer_domain"] = is_new("P_emaildomain", known_k, mine)
    out["cards_new_region"] = is_new("addr1", known_cards, cards)
    out["k_new_product"] = is_new("ProductCD", known_k, mine)
    week = len(recent(7 * DAY, mine))
    out["k_speed_up"] = Fraction(7 * len(recent(DAY, mine)), week) if known_k and week else None

    distinct = lambda field, group: len({r[field] for r in recent(7 * DAY, group)} - {""})
    out["k_payer_domains_7d"] = distinct("P_emaildomain", mine) if known_k else None
    out["cards_regions_7d"] = distinct("addr1", cards) if known_cards else None
    out["same_charge_cards_24h"] = (
        None if amount is None or now["ProductCD"] == "" else len({
            tuple(r[n] for n in K) for r in recent(DAY, before)
            if r["TransactionAmt"] != "" and Fraction(r["TransactionAmt"]) == amount
            and r["ProductCD"] == now["ProductCD"] and all(r[n] != "" for n in K)}))
    out["relative_hour"] = t // HOUR % 24
    return out
