"""Twenty-three experimental inputs describing recent behaviour (P-011).

Every input comes from columns the feature contract already permits. Only payments from
strictly earlier seconds count. A window of w seconds before time t covers t-w <= s < t.

Three shared windows hold the last hour, day and week of payments. Each payment enters and
leaves a window once, so the work per payment does not grow with history. Amounts are kept as
whole millionths of a dollar, so running totals never drift from a fresh recount.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from itertools import groupby
import math

from core.features import _category, _id, _time


HOUR, DAY = 3_600, 86_400
WEEK = 7 * DAY
UNITS = 1_000_000
MINIMUM_AMOUNTS = 3
CARD_FIELDS = ("card1", "card2", "card3", "card5", "card6")
K_FIELDS = CARD_FIELDS + ("addr1",)
P_FIELDS = ("card1", "addr1", "P_emaildomain")
KEY_FIELDS = CARD_FIELDS + ("addr1", "P_emaildomain", "ProductCD")


@dataclass(frozen=True)
class FeatureSpec:
    name: str
    family: str
    sources: tuple[str, ...]
    formula: str
    window: str
    missing: str
    cold_start: str
    meaning: str
    wording: str
    dtype: str = "float64, missing as NaN"
    available: str = "When the payment is scored: its own fields and strictly earlier payments"
    cost: str = "Constant work per payment"
    contract_change: str = "Add this derived history input (P-011)"


def _count(name, key, fields, label, window):
    return FeatureSpec(
        name, "velocity", fields + ("TransactionDT",), f"number of earlier {key} payments", window,
        f"Missing if any part of {key} is missing", "0",
        "Short bursts, such as card testing", f"{{value}} earlier payments with the same {label}")


_K, _P = "card details and region", "card, region and payer email domain"
_KT = K_FIELDS + ("TransactionAmt", "TransactionDT")
_NO_K, _NO_HISTORY = "Missing if any part of K is missing", "Missing: nothing to compare with"
SPECS: tuple[FeatureSpec, ...] = (
    _count("k_count_1h", "K", K_FIELDS, _K, "1 hour"),
    _count("k_count_24h", "K", K_FIELDS, _K, "24 hours"),
    _count("k_count_7d", "K", K_FIELDS, _K, "7 days"),
    _count("p_count_1h", "P", P_FIELDS, _P, "1 hour"),
    _count("p_count_24h", "P", P_FIELDS, _P, "24 hours"),
    _count("p_count_7d", "P", P_FIELDS, _P, "7 days"),
    FeatureSpec("k_amount_sum_24h", "velocity", _KT, "sum of known earlier K amounts", "24 hours",
                _NO_K + ", or if earlier payments exist but none has an amount", "0",
                "Fast spending", "${value} spent with these card details in the last 24 hours"),
    FeatureSpec("k_amount_sum_7d", "velocity", _KT, "sum of known earlier K amounts", "7 days",
                _NO_K + ", or if earlier payments exist but none has an amount", "0",
                "Fast spending", "${value} spent with these card details in the last 7 days"),
    FeatureSpec("k_seconds_since_last", "velocity", K_FIELDS + ("TransactionDT",),
                "t - time of the latest earlier K payment", "All earlier", _NO_K, _NO_HISTORY,
                "Very short gaps, or return after silence", "{value} since the previous payment"),
    FeatureSpec("p_seconds_since_last", "velocity", P_FIELDS + ("TransactionDT",),
                "t - time of the latest earlier P payment", "All earlier",
                "Missing if any part of P is missing", _NO_HISTORY,
                "Very short gaps, or return after silence",
                "{value} since the previous payment with this email domain"),
    FeatureSpec("k_amount_ratio", "amount", _KT, "amount / mean of known earlier K amounts",
                "All earlier", "Missing if K or the amount is missing",
                "Missing below 3 known earlier amounts, or if their mean is under $1",
                "Unusually large or small for these card details", "{value} times the usual amount"),
    FeatureSpec("k_amount_distance", "amount", _KT,
                "(amount - mean) / max(sample standard deviation, $1)", "All earlier",
                "Missing if K or the amount is missing", "Missing below 3 known earlier amounts",
                "Unusual after allowing for normal variation",
                "{value} typical steps from the usual amount"),
    FeatureSpec("k_same_amount_24h", "amount", _KT, "earlier K payments with exactly this amount",
                "24 hours", "Missing if K or the amount is missing", "0", "Repeated charges",
                "{value} earlier payments of exactly this amount in 24 hours"),
    FeatureSpec("k_same_amount_7d", "amount", _KT, "earlier K payments with exactly this amount",
                "7 days", "Missing if K or the amount is missing", "0", "Repeated charges",
                "{value} earlier payments of exactly this amount in 7 days"),
    FeatureSpec("amount_decimal_part", "amount", ("TransactionAmt",), "amount mod 1", "None",
                "Missing if the amount is missing", "Not affected by history",
                "Price pattern or currency conversion", "Amount ends in {value}",
                available="When the payment is scored: its own amount"),
    FeatureSpec("k_new_payer_domain", "change", K_FIELDS + ("P_emaildomain", "TransactionDT"),
                "1 if the payer domain was never seen with K, else 0", "All earlier",
                "Missing if K or the domain is missing", _NO_HISTORY, "Changed contact",
                "First time this email domain appears with these card details",
                cost="Constant work; keeps each domain seen per key"),
    FeatureSpec("cards_new_region", "change", K_FIELDS + ("TransactionDT",),
                "1 if addr1 was never seen with the five card fields, else 0", "All earlier",
                "Missing if a card field or addr1 is missing", _NO_HISTORY,
                "Changed billing region", "First time this region appears with these card details",
                cost="Constant work; keeps each region seen per key"),
    FeatureSpec("k_new_product", "change", K_FIELDS + ("ProductCD", "TransactionDT"),
                "1 if the product was never seen with K, else 0", "All earlier",
                "Missing if K or the product is missing", _NO_HISTORY, "Changed behaviour",
                "First time this product code appears with these card details",
                cost="Constant work; keeps each product seen per key"),
    FeatureSpec("k_speed_up", "change", K_FIELDS + ("TransactionDT",),
                "24-hour count / (7-day count / 7)", "24 hours and 7 days", _NO_K,
                "Missing if there is no K payment in 7 days",
                "Faster than its own recent normal. Always 7 when the whole week's activity is "
                "from the last day, so new keys score high",
                "{value} times its own weekly pace"),
    FeatureSpec("k_payer_domains_7d", "sharing", K_FIELDS + ("P_emaildomain", "TransactionDT"),
                "different payer domains on earlier K payments", "7 days", _NO_K, "0",
                "One set of card details, many contacts",
                "{value} email domains used with these card details in 7 days"),
    FeatureSpec("cards_regions_7d", "sharing", K_FIELDS + ("TransactionDT",),
                "different addr1 values on earlier payments with the same five card fields",
                "7 days", "Missing if a card field is missing", "0",
                "One set of card details, many regions",
                "{value} regions used with these card details in 7 days"),
    FeatureSpec("same_charge_cards_24h", "sharing", _KT + ("ProductCD",),
                "different complete K values on earlier payments with this amount and product",
                "24 hours", "Missing if the amount or product is missing", "0",
                "The same charge tried on many cards",
                "This charge appeared with {value} different card details in 24 hours"),
    FeatureSpec("relative_hour", "time", ("TransactionDT",), "floor(t / 3600) mod 24", "None",
                "Never missing", "Not affected by history",
                "Position in a repeating 24-hour cycle. The dataset does not give the real clock "
                "time, so this is not a verified local hour",
                "Hour {value} of the dataset's 24-hour cycle",
                available="When the payment is scored: its own relative time",
                contract_change="Allow a periodic input from TransactionDT, barred today (P-011)"),
)
NAMES = tuple(spec.name for spec in SPECS)
FAMILIES: dict[str, tuple[str, ...]] = {
    family: tuple(spec.name for spec in SPECS if spec.family == family)
    for family in ("velocity", "amount", "change", "sharing", "time")
}


def _units(value: object) -> int | None:
    text = _category(value)
    if text is None:
        return None
    try:
        units = Decimal(text) * UNITS
    except InvalidOperation as error:
        raise ValueError("TransactionAmt must be numeric or missing") from error
    if not units.is_finite() or units < 0 or units != units.to_integral_value():
        raise ValueError("TransactionAmt must be finite, not negative and within six decimals")
    return int(units)


def _bump(table: dict, key: object, change: int) -> int:
    """Add to a tally, dropping zeros so expired keys use no memory."""
    value = table.get(key, 0) + change
    if value:
        table[key] = value
    else:
        table.pop(key, None)
    return value


class _Window:
    """Payments in [t - seconds, t), with tallies kept in step as they enter and leave."""

    def __init__(self, seconds: int, amounts: bool, spread: str | None = None) -> None:
        self.seconds, self.amounts, self.spread = seconds, amounts, spread
        self.events: deque = deque()
        self.count: dict = {}       # key -> payments
        self.known: dict = {}       # K -> payments with an amount
        self.total: dict = {}       # K -> sum of amounts
        self.repeated: dict = {}    # (K, amount) -> payments
        self.pairs: dict = {}       # (group, member) -> payments
        self.distinct: dict = {}    # group -> different members

    def _apply(self, event: "_Payment", sign: int) -> None:
        k, p, amount = event.k, event.p, event.amount
        if k is not None:
            _bump(self.count, k, sign)
        if p is not None:
            _bump(self.count, p, sign)
        if self.amounts and k is not None and amount is not None:
            _bump(self.known, k, sign)
            _bump(self.total, k, sign * amount)
            _bump(self.repeated, (k, amount), sign)
        if self.spread == "week":
            if k is not None and event.domain is not None:
                self._member(("domain", k), event.domain, sign)
            if event.cards is not None and event.addr is not None:
                self._member(("region", event.cards), event.addr, sign)
        elif self.spread == "day":
            if k is not None and amount is not None and event.product is not None:
                self._member((amount, event.product), k, sign)

    def _member(self, group: tuple, member: object, sign: int) -> None:
        left = _bump(self.pairs, (group, member), sign)
        if left == 0 or (sign == 1 and left == 1):
            _bump(self.distinct, group, sign)

    def add(self, event: "_Payment") -> None:
        self.events.append(event)
        self._apply(event, 1)

    def expire(self, now: int) -> None:
        oldest = now - self.seconds
        while self.events and self.events[0].when < oldest:
            self._apply(self.events.popleft(), -1)


class _Payment:
    __slots__ = ("identifier", "when", "amount", "cards", "k", "p", "addr", "domain", "product")

    def __init__(self, row: Mapping[str, object], when: int) -> None:
        value = {name: _category(row.get(name)) for name in KEY_FIELDS}
        self.identifier, self.when = _id(row), when
        self.amount = _units(row.get("TransactionAmt"))
        self.addr, self.domain = value["addr1"], value["P_emaildomain"]
        self.product = value["ProductCD"]
        cards = tuple(value[name] for name in CARD_FIELDS)
        self.cards = None if None in cards else cards
        self.k = None if self.cards is None or self.addr is None else cards + (self.addr,)
        pair = (value["card1"], self.addr, self.domain)
        self.p = None if None in pair else pair


class _Past:
    """Everything ever seen for one key."""

    __slots__ = ("last", "known", "total", "squares", "domains", "products")

    def __init__(self) -> None:
        self.last = self.known = self.total = self.squares = 0
        self.domains: set[str] = set()
        self.products: set[str] = set()


def _is_new(value: str | None, seen: set[str] | None) -> int | None:
    return None if value is None or not seen else int(value not in seen)


class RecentBehaviour:
    """Step-by-step calculator. Give it one complete second of payments at a time."""

    def __init__(self) -> None:
        self._time: int | None = None
        self._seen: set[int] = set()
        self._hour = _Window(HOUR, amounts=False)
        self._day = _Window(DAY, amounts=True, spread="day")
        self._week = _Window(WEEK, amounts=True, spread="week")
        self._past: dict[tuple, _Past] = {}
        self._last_pair: dict[tuple, int] = {}
        self._regions: dict[tuple, set[str]] = {}

    def process_timestamp(self, rows: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
        if not rows:
            raise ValueError("timestamp group must not be empty")
        now = _time(rows[0])
        if self._time is not None and now <= self._time:
            raise ValueError("timestamp groups must be strictly increasing")
        if any(_time(row) != now for row in rows):
            raise ValueError("timestamp group contains different times")
        payments = [_Payment(row, now) for row in rows]
        identifiers = {item.identifier for item in payments}
        if len(identifiers) != len(payments) or identifiers & self._seen:
            raise ValueError("duplicate TransactionID")

        windows = (self._hour, self._day, self._week)
        for window in windows:
            window.expire(now)
        vectors = [self._vector(item) for item in payments]  # All see the same earlier history.
        for item in payments:
            for window in windows:
                window.add(item)
            self._remember(item)
        self._seen |= identifiers
        self._time = now
        return vectors

    def _remember(self, item: _Payment) -> None:
        if item.k is not None:
            past = self._past.setdefault(item.k, _Past())
            past.last = item.when
            if item.amount is not None:
                past.known += 1
                past.total += item.amount
                past.squares += item.amount * item.amount
            if item.domain is not None:
                past.domains.add(item.domain)
            if item.product is not None:
                past.products.add(item.product)
        if item.p is not None:
            self._last_pair[item.p] = item.when
        if item.cards is not None and item.addr is not None:
            self._regions.setdefault(item.cards, set()).add(item.addr)

    def _vector(self, item: _Payment) -> dict[str, object]:
        out: dict[str, object] = dict.fromkeys(NAMES)
        k, p, amount = item.k, item.p, item.amount
        hour, day, week = self._hour, self._day, self._week
        if k is not None:
            past = self._past.get(k)
            in_day, in_week = day.count.get(k, 0), week.count.get(k, 0)
            out["k_count_1h"], out["k_count_24h"], out["k_count_7d"] = (
                hour.count.get(k, 0), in_day, in_week)
            for window, count, name in ((day, in_day, "k_amount_sum_24h"),
                                        (week, in_week, "k_amount_sum_7d")):
                if not count or k in window.known:
                    out[name] = window.total.get(k, 0) / UNITS
            if in_week:
                out["k_speed_up"] = 7 * in_day / in_week
            out["k_payer_domains_7d"] = week.distinct.get(("domain", k), 0)
            if amount is not None:
                out["k_same_amount_24h"] = day.repeated.get((k, amount), 0)
                out["k_same_amount_7d"] = week.repeated.get((k, amount), 0)
            if past is not None:
                out["k_seconds_since_last"] = item.when - past.last
                out["k_new_payer_domain"] = _is_new(item.domain, past.domains)
                out["k_new_product"] = _is_new(item.product, past.products)
                if amount is not None and past.known >= MINIMUM_AMOUNTS:
                    self._compare_amount(out, amount, past)
        if p is not None:
            out["p_count_1h"], out["p_count_24h"], out["p_count_7d"] = (
                hour.count.get(p, 0), day.count.get(p, 0), week.count.get(p, 0))
            if p in self._last_pair:
                out["p_seconds_since_last"] = item.when - self._last_pair[p]
        if item.cards is not None:
            out["cards_regions_7d"] = week.distinct.get(("region", item.cards), 0)
            out["cards_new_region"] = _is_new(item.addr, self._regions.get(item.cards))
        if amount is not None:
            out["amount_decimal_part"] = amount % UNITS / UNITS
            if item.product is not None:
                out["same_charge_cards_24h"] = day.distinct.get((amount, item.product), 0)
        out["relative_hour"] = item.when // HOUR % 24
        return out

    @staticmethod
    def _compare_amount(out: dict[str, object], amount: int, past: _Past) -> None:
        n, total = past.known, past.total
        if total >= n * UNITS:  # A usual amount under one dollar is not a useful divisor.
            out["k_amount_ratio"] = amount * n / total
        variance = (n * past.squares - total * total) / (n * (n - 1))
        spread = max(math.sqrt(variance), UNITS)
        out["k_amount_distance"] = (amount * n - total) / n / spread


def recent_behaviour(rows: Sequence[Mapping[str, object]]) -> list[dict[str, object]]:
    """Calculate a whole list at once, returning results in the order given."""
    order = sorted(range(len(rows)), key=lambda i: (_time(rows[i]), _id(rows[i])))
    engine, result = RecentBehaviour(), [None] * len(rows)
    for _, group in groupby(order, key=lambda i: _time(rows[i])):
        positions = list(group)
        for i, vector in zip(positions, engine.process_timestamp([rows[i] for i in positions])):
            result[i] = vector
    return result
