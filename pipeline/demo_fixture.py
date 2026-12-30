"""The invented 200-payment day used by the synthetic demo.

Nothing here comes from IEEE-CIS or from a real person. Names use the reserved ".example"
domain or a DEMO- prefix. Amounts are invented rupees.

The three positive labels are placed by hand at ranks 1, 3 and 11, so that a small budget
finds one, a larger budget finds two, and one is missed at every budget shown. They teach
the idea of a budget. They measure nothing about any model. See docs/SYNTHETIC_DEMO.md.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict
from functools import cache
from hashlib import sha256
import json

from core.demo_scorer import DemoPayment


# Inside the day range the replay tables already accept, so no historical rule is loosened.
DEMO_DAY = 120
DAY_SECONDS = 86400
DAY_PAYMENTS = 200
FIRST_HISTORY_ID = 9_000_000_001
FIRST_DAY_ID = 9_000_100_001
FIXTURE_SHA256 = "5d3addd8b1440fe78ee0dcc84a4084e8d033f85ed98dfa6188ea94da9adbcc30"

PRODUCTS = ("Groceries", "Electronics", "Travel", "Fashion", "Home", "Bills", "Dining")
EMAILS = ("post.example", "inbox.example", "quickmail.example", "officepost.example")

# card: (earlier payments, usual amount in rupees, home region, card type, payer email)
STORY_CARDS = {
    138: (23, 2_400, 3, "credit", "inbox.example"),
    112: (8, 14_000, 1, "credit", "post.example"),
    151: (0, 0, 5, "debit", "quickmail.example"),
    127: (3, 900, 2, "debit", "post.example"),
    104: (26, 3_100, 4, "credit", "officepost.example"),
    145: (7, 1_900, 6, "debit", "inbox.example"),
    133: (0, 0, 2, "credit", "post.example"),
    119: (4, 1_500, 1, "debit", "post.example"),
    157: (11, 8_200, 3, "credit", "inbox.example"),
    108: (0, 0, 4, "debit", "inbox.example"),
    141: (12, 3_000, 5, "debit", "post.example"),
    122: (2, 1_300, 6, "debit", "quickmail.example"),
}

# (time, card, amount, product, region, receiver email, positive label)
# Region None and email None are missing values. Ordered by the rank each is built to take.
STORIES = (
    # Three small payments, then a large one from a region this long-used card never used.
    ("19:12:08", 138, 24_999.0, "Electronics", 9, "quickmail.example", 1),
    # A late-night booking, far above usual, but from the usual region on a familiar card.
    ("01:47:31", 112, 68_500.0, "Travel", 1, "officepost.example", 0),
    # A first payment. There is nothing to compare it with, which the score cannot settle.
    ("03:21:55", 151, 54_000.0, "Electronics", 5, "post.example", 1),
    ("14:05:19", 127, 4_850.0, "Fashion", 7, "post.example", 0),
    ("11:38:42", 104, 27_400.0, "Travel", 8, "officepost.example", 0),
    ("16:52:27", 145, 8_990.0, "Home", 2, "inbox.example", 0),
    ("12:26:03", 133, 21_500.0, "Electronics", 2, "inbox.example", 0),
    ("18:33:50", 119, 6_400.0, "Fashion", 1, "post.example", 0),
    ("10:14:36", 157, 23_750.0, "Home", 6, "inbox.example", 0),
    ("02:58:14", 108, 7_200.0, "Bills", 4, "inbox.example", 0),
    # Only a little unusual. Every budget shown misses it.
    ("13:41:07", 141, 7_450.0, "Groceries", 2, "post.example", 1),
    ("20:09:44", 122, 3_300.0, "Dining", 6, "inbox.example", 0),
)
# Ordinary payments that happen shortly before two of the stories.
LEAD_UPS = (
    ("18:31:16", 138, 149.0, "Bills", None, "inbox.example"),
    ("18:44:02", 138, 99.0, "Bills", 3, "inbox.example"),
    ("18:57:49", 138, 249.0, "Dining", None, "inbox.example"),
    ("01:09:20", 112, 640.0, "Dining", 1, "post.example"),
    ("01:22:58", 112, 12_300.0, "Travel", 1, "officepost.example"),
)
# How busy each hour is, from midnight.
HOUR_WEIGHTS = (3, 2, 1, 1, 1, 2, 4, 7, 9, 10, 11, 11, 12, 11, 9, 9, 10, 11, 13, 14, 13, 10, 7, 5)


def _draw(limit: int, *key: object) -> int:
    """A repeatable number from 0 to limit-1, the same on every Python version."""
    text = ":".join(map(str, ("reviewbound-demo-v1", *key)))
    return int.from_bytes(sha256(text.encode()).digest()[:8], "big") % limit


def _pick(options: Sequence, *key: object):
    return options[_draw(len(options), *key)]


def _card(number: int) -> str:
    return f"DEMO-CARD-{number}"


def _region(number: int | None) -> str | None:
    return None if number is None else f"DEMO-REGION-{number}"


def _seconds(clock: str) -> int:
    hours, minutes, seconds = map(int, clock.split(":"))
    return hours * 3600 + minutes * 60 + seconds


def _profiles() -> dict[int, tuple[int, int, int, str, str]]:
    profiles = dict(STORY_CARDS)
    for number in range(101, 161):
        profiles.setdefault(number, (
            _pick((0, 1, 2, 4, 6, 9, 14, 21, 28, 34), "count", number),
            _pick((350, 600, 900, 1_400, 2_100, 3_200, 4_800), "usual", number),
            1 + _draw(6, "region", number),
            _pick(("credit", "debit"), "type", number),
            _pick(EMAILS, "email", number),
        ))
    return profiles


def _number(first: int, rows: list[tuple]) -> list[tuple[DemoPayment, int]]:
    """IDs follow time order only, so an ID says nothing about the payment."""
    return [
        (DemoPayment(first + index, *row[:-1]), row[-1])
        for index, row in enumerate(sorted(rows, key=lambda row: (row[0], str(row[1:-1]))))
    ]


@cache
def _history() -> tuple[DemoPayment, ...]:
    rows = []
    for number, (count, usual, region, kind, email) in _profiles().items():
        for index in range(count):
            key = ("history", number, index)
            when = (DEMO_DAY - 1 - _draw(60, *key, "day")) * DAY_SECONDS
            when += 6 * 3600 + _draw(17 * 3600, *key, "second")
            amount = float(round(usual * (70 + _draw(61, *key, "amount")) / 100))
            rows.append((when, amount, _pick(PRODUCTS, *key, "product"), _card(number), kind,
                         _region(region), email, email, 0))
    return tuple(payment for payment, _ in _number(FIRST_HISTORY_ID, rows))


@cache
def _day() -> tuple[tuple[DemoPayment, int], ...]:
    profiles = _profiles()
    start = DEMO_DAY * DAY_SECONDS

    def row(when, card, amount, product, region, receiver, label=0):
        kind, email = profiles[card][3:]
        return (start + when, amount, product, _card(card), kind, _region(region), email,
                receiver, label)

    rows = [row(_seconds(clock), *rest) for clock, *rest in (*STORIES, *LEAD_UPS)]
    hours = [hour for hour, weight in enumerate(HOUR_WEIGHTS) for _ in range(weight)]
    ordinary = [number for number in profiles if number not in STORY_CARDS]
    previous = 0
    for index in range(DAY_PAYMENTS - len(rows)):
        key = ("day", index)
        card = _pick(ordinary, *key, "card")
        count, usual, home, kind, email = profiles[card]
        # Most amounts are close to usual. About one in eight is two to three times higher.
        percent = 45 + _draw(116, *key, "amount")
        if count and _draw(8, *key, "larger") == 0:
            percent = 210 + _draw(90, *key, "larger amount")
        when = _pick(hours, *key, "hour") * 3600 + _draw(3600, *key, "second")
        if index % 23 == 22:
            when = previous  # Busy systems do record two payments in the same second.
        previous = when
        receiver = email if _draw(7, *key, "receiver") else _pick(EMAILS, *key, "other")
        missing = _draw(100, *key, "missing")
        rows.append((
            start + when,
            None if missing < 3 else float(round(usual * percent / 100)),
            _pick(PRODUCTS, *key, "product"),
            None if 3 <= missing < 6 else _card(card),
            kind,
            None if 6 <= missing < 12 else _region(home),
            email,
            None if 12 <= missing < 18 else receiver,
            0,
        ))
    return tuple(_number(FIRST_DAY_ID, rows))


def demo_history() -> list[DemoPayment]:
    """Earlier payments. They give each card a past and are never scored or shown as cases."""
    return list(_history())


def demo_day() -> list[DemoPayment]:
    return [payment for payment, _ in _day()]


# Only the outcome writer may use this. The scorer and the ordinary API never receive it.
DEMO_LABELLED_IDS = frozenset(payment.transaction_id for payment, label in _day() if label)


def fixture_sha256(
    history: Sequence[DemoPayment] | None = None, day: Sequence[DemoPayment] | None = None,
) -> str:
    """Identity of the payments. It leaves out the labels, so it can be shown safely."""
    payload = [
        [asdict(payment) for payment in (demo_history() if history is None else history)],
        [asdict(payment) for payment in (demo_day() if day is None else day)],
    ]
    return sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
