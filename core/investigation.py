"""Evidence for one case, built only from what was saved for it (step 3 of D-028, WP-4 part A).

Everything here is deterministic and reads nothing: the same saved case gives the same reasons,
checks and brief. No sentence states an outcome, a verdict or a chance of fraud. The score is
described only as an ordering signal. The synthetic source is described as a points formula,
never as a model.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from hashlib import sha256
import json
import math
from typing import Any, Iterable, Mapping, Sequence

from core.demo_scorer import BASE_POINTS, DEMO_EXPLANATION_VERSION
from core.explanations import DEFAULT_TOP_GROUPS, EXPLANATION_VERSION, RECONCILIATION_TOLERANCE

BRIEF_VERSION = "evidence-brief-v1"
FACT_FIELDS = (
    "TransactionAmt", "ProductCD", "card1", "card2", "card3", "card4",
    "card5", "card6", "addr1", "addr2", "P_emaildomain", "R_emaildomain",
)
# The synthetic source records only these facts; the others are not part of an invented payment.
SYNTHETIC_RECORDED = (
    "TransactionAmt", "ProductCD", "card1", "card6", "addr1", "P_emaildomain", "R_emaildomain",
)
HISTORICAL_LABELS = {
    "TransactionAmt": "Transaction amount", "ProductCD": "Product code",
    **{f"card{n}": f"card{n} masked attribute" for n in range(1, 7)},
    "addr1": "addr1 masked attribute", "addr2": "addr2 masked attribute",
    "P_emaildomain": "Payer email domain", "R_emaildomain": "Receiver email domain",
}
SYNTHETIC_LABELS = {
    "TransactionAmt": "Amount", "ProductCD": "What was bought", "card1": "Card",
    "card2": "Card detail 2", "card3": "Card detail 3", "card4": "Card network",
    "card5": "Card detail 5", "card6": "Card type", "addr1": "Billing region",
    "addr2": "Billing country", "P_emaildomain": "Payer email provider",
    "R_emaildomain": "Receiver email provider",
}
HISTORICAL_BEHAVIOUR = {
    "card1_prior_count": "Earlier payments with the same card1 value",
    "card1_prior_mean_amount": "Average amount of those earlier payments",
    "proxy_prior_count": "Earlier payments with the same card1, addr1 and payer email domain",
    "proxy_prior_mean_amount": "Average amount of those earlier payments",
}
SYNTHETIC_BEHAVIOUR = ("amount_vs_usual", "card_history", "recent_payments", "region")
# The only explanation each source ever saves. Any other version is stale, unknown or added later.
KNOWN_EXPLANATION_VERSIONS = {False: EXPLANATION_VERSION, True: DEMO_EXPLANATION_VERSION}
# Written on every recommendation when it is saved, before its explanation exists. Not rewritten.
RECOMMENDATION_PLACEHOLDER = "pending-p3-t5"
HISTORY_PAIRS = (("card1", "card1_prior_count", "card1_prior_mean_amount"),
                 ("proxy", "proxy_prior_count", "proxy_prior_mean_amount"))
HISTORICAL_GROUPS = frozenset((*FACT_FIELDS, *HISTORICAL_BEHAVIOUR))
SYNTHETIC_PARTS = ("amount_vs_usual", "amount_size", "card_history", "recent_payments", "region",
                   "email_match", "time_of_day")
# Formula parts that follow from the payment alone, whatever history the run had.
PAYMENT_ONLY_PARTS = ("amount_size", "email_match", "time_of_day")
# For the points formula: each part that is missing exactly when these facts are missing (any of them).
SYNTHETIC_MISSING_EXACT = {
    "amount_size": ("TransactionAmt",), "card_history": ("card1",), "recent_payments": ("card1",),
    "email_match": ("P_emaildomain", "R_emaildomain"), "time_of_day": (),
}
# Parts that must be missing when one of these facts is missing (they can also be missing otherwise).
SYNTHETIC_MISSING_IMPLIED = {"amount_vs_usual": ("TransactionAmt", "card1"), "region": ("addr1", "card1")}
MAX_POSITIVE, MAX_NEGATIVE = 3, 2
# A0's feature version, as core/model_catalog.py names it (a test checks they agree). Its input
# contract has these four history values, and its explanations carry every input group.
A0_FEATURE_VERSION = "p1-t2-point-in-time"
# The twelve record checks, in the order they run. The laptop check requires every one of them.
REQUIRED_CHECKS = (
    "missing_count", "saved_missing_matches_values", "explanation_version_known",
    "single_explanation_version", "explanation_belongs_to_case", "explanation_digest",
    "contributions_add_up", "top_reasons_are_saved_parts", "score_matches_explanation",
    "facts_match_explanation", "inputs_match_case", "explanation_missing_matches_facts",
)
SCORE_TOLERANCE = 1e-9
WORDS_NEVER_USED = ("safe", "guilty", "fraud", "chance", "probability", "likely", "innocent")
CLOSING = "The score only orders the review list. It does not say what happened."


@dataclass(frozen=True)
class FactEvidence:
    field: str
    label: str
    value: str | int | float | None
    status: str  # present, missing, or not_recorded


@dataclass(frozen=True)
class Reason:
    group: str
    display_name: str
    direction: str  # raised or lowered
    contribution: float
    actual_value: str | int | float | None
    missing: bool
    sentence: str


@dataclass(frozen=True)
class BehaviourItem:
    key: str
    label: str
    value: str | int | float | None
    missing: bool
    source: str  # model_input, formula_part or derived
    inputs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Check:
    check: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class BriefSentence:
    kind: str
    text: str
    refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Brief:
    brief_version: str
    sentences: tuple[BriefSentence, ...]
    digest: str


@dataclass(frozen=True)
class Investigation:
    facts: tuple[FactEvidence, ...]
    missing_count: int
    reasons: tuple[Reason, ...]
    behaviour: tuple[BehaviourItem, ...]
    checks: tuple[Check, ...]
    consistent: bool
    brief: Brief
    extra: dict[str, Any] = field(default_factory=dict)

    def to_payload(self) -> dict[str, Any]:
        return asdict(self)


def number_text(value: object, digits: int | None = None) -> str:
    """One way to write a number in every sentence, so a test can find it in the saved values."""
    if isinstance(value, bool):
        return str(int(value))
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        if digits is not None:
            text = f"{value:.{digits}f}"
        elif value.is_integer():
            return str(int(value))
        else:
            text = f"{value:.6f}"
        return text.rstrip("0").rstrip(".") if "." in text else text
    return str(value)


def _value_text(value: object) -> str:
    return "missing" if value is None else number_text(value)


def facts_evidence(permitted: Mapping[str, Any], missing_fields: Sequence[str],
                   synthetic: bool) -> tuple[FactEvidence, ...]:
    """Each permitted fact, saying whether it is present, missing, or not part of this source."""
    labels = SYNTHETIC_LABELS if synthetic else HISTORICAL_LABELS
    recorded = SYNTHETIC_RECORDED if synthetic else FACT_FIELDS
    missing = set(missing_fields)
    result = []
    for name in FACT_FIELDS:
        value = permitted.get(name)
        if name not in recorded:
            status = "not_recorded"
        elif value is None or name in missing:
            status = "missing"
        else:
            status = "present"
        result.append(FactEvidence(name, labels[name], value, status))
    return tuple(result)


def _reason_sentence(item: Mapping[str, Any], synthetic: bool) -> str:
    name, value = item["display_name"], item["actual_value"]
    amount = abs(float(item["contribution"]))
    if synthetic:
        verb = "added" if item["contribution"] > 0 else "took away"
        if item["missing"] or value is None:
            return f"{name} was not known for this payment. That {verb} {number_text(amount)} points."
        return f"{name}: {_value_text(value)}. That {verb} {number_text(amount)} points."
    verb = "raised" if item["contribution"] > 0 else "lowered"
    if item["missing"] or value is None:
        return f"{name} was missing. Its absence {verb} the ranking score by {number_text(amount, 4)}."
    return f"{name} was {_value_text(value)}. It {verb} the ranking score by {number_text(amount, 4)}."


def strongest_reasons(explanation: Mapping[str, Any] | None, synthetic: bool) -> tuple[Reason, ...]:
    """The strongest saved reasons in each direction, as fixed sentences with their actual values."""
    if not explanation:
        return ()
    chosen = [*explanation.get("top_positive", [])[:MAX_POSITIVE],
              *explanation.get("top_negative", [])[:MAX_NEGATIVE]]
    return tuple(
        Reason(item["group"], item["display_name"],
               "raised" if item["contribution"] > 0 else "lowered",
               float(item["contribution"]), item["actual_value"], bool(item["missing"]),
               _reason_sentence(item, synthetic))
        for item in chosen if item["contribution"] != 0
    )


def behaviour_evidence(explanation: Mapping[str, Any] | None, permitted: Mapping[str, Any],
                       synthetic: bool) -> tuple[BehaviourItem, ...]:
    """The card's earlier behaviour as the ranker saw it, from the saved inputs only."""
    if not explanation:
        return ()
    groups = {item["group"]: item for item in explanation.get("groups", [])}
    if synthetic:
        return tuple(
            BehaviourItem(key, groups[key]["display_name"], groups[key]["actual_value"],
                          bool(groups[key]["missing"]), "formula_part")
            for key in SYNTHETIC_BEHAVIOUR if key in groups
        )
    items = [
        BehaviourItem(key, label, groups[key]["actual_value"], bool(groups[key]["missing"]), "model_input")
        for key, label in HISTORICAL_BEHAVIOUR.items() if key in groups
    ]
    amount = permitted.get("TransactionAmt")
    mean = groups.get("card1_prior_mean_amount", {}).get("actual_value")
    if isinstance(amount, (int, float)) and isinstance(mean, (int, float)) and mean > 0:
        items.append(BehaviourItem(
            "amount_vs_card1_average", "This amount compared with that card1 average",
            round(float(amount) / float(mean), 2), False, "derived",
            ("TransactionAmt", "card1_prior_mean_amount")))
    return tuple(items)


def _canonical(payload: Mapping[str, Any]) -> str:
    return sha256(json.dumps(payload, sort_keys=True, separators=(",", ":"),
                             allow_nan=False).encode("utf-8")).hexdigest()


def explanation_digest(explanation: Mapping[str, Any]) -> str:
    """The digest the explanation was saved with, worked out again from its saved fields."""
    return _canonical({name: explanation[name] for name in (
        "explanation_version", "base_value", "raw_margin", "reconciliation_error",
        "groups", "top_positive", "top_negative", "interpretation")})


def _same(left: object, right: object) -> bool:
    if isinstance(left, (int, float)) and isinstance(right, (int, float)) \
            and not isinstance(left, bool) and not isinstance(right, bool):
        return math.isclose(float(left), float(right), rel_tol=1e-12, abs_tol=1e-12)
    return left == right


def _whole(value: object) -> int | None:
    """A saved count as a whole number, or None when it is not one."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return int(value) if float(value).is_integer() else None


def _missing_checks(case: Mapping[str, Any], facts: Sequence[FactEvidence], synthetic: bool,
                    missing_count: int | None) -> list[Check]:
    """The facts shown as missing, the saved missing_fields, the saved values and the count agree."""
    shown_missing = sorted(item.field for item in facts if item.status == "missing")
    saved_missing = sorted(case["missing_fields"])
    count = len(shown_missing) if missing_count is None else missing_count
    count_ok = (shown_missing == saved_missing and len(set(saved_missing)) == len(saved_missing)
                and count == len(shown_missing))
    recorded = SYNTHETIC_RECORDED if synthetic else FACT_FIELDS
    permitted = case["permitted_facts"]
    empty = sorted(name for name in recorded if permitted.get(name) is None)
    return [
        Check("missing_count", count_ok,
              f"{len(saved_missing)} saved as missing; {len(shown_missing)} shown as missing; "
              f"missing count {count}"),
        Check("saved_missing_matches_values", empty == saved_missing,
              f"{len(empty)} recorded facts have no saved value; {len(saved_missing)} saved as missing"),
    ]


def _explanation_missing(explanation: Mapping[str, Any], facts: Sequence[FactEvidence],
                         synthetic: bool) -> Check:
    """The explanation's missing parts say the same as the facts shown as missing."""
    shown = {item.field for item in facts if item.status == "missing"}
    groups = {item["group"]: item for item in explanation["groups"]}
    wrong = sorted(name for name, item in groups.items()
                   if bool(item["missing"]) != (item["actual_value"] is None))
    if synthetic:
        for part, names in SYNTHETIC_MISSING_EXACT.items():
            if part in groups and bool(groups[part]["missing"]) != any(name in shown for name in names):
                wrong.append(part)
        for part, names in SYNTHETIC_MISSING_IMPLIED.items():
            if part in groups and any(name in shown for name in names) and not groups[part]["missing"]:
                wrong.append(part)
    else:
        wrong.extend(name for name in FACT_FIELDS
                     if name in groups and bool(groups[name]["missing"]) != (name in shown))
    wrong = sorted(set(wrong))
    return Check("explanation_missing_matches_facts", not wrong,
                 f"{len(groups)} explanation parts compared with the {len(shown)} facts shown as missing"
                 + (f"; different: {', '.join(wrong)}" if wrong else ""))


def _historical_inputs(groups: Mapping[str, Mapping[str, Any]],
                       inputs: Mapping[str, Any]) -> tuple[list[str], int]:
    """Problems with the history values, checked against this run's own earlier payments.

    The ranker's history also saw payments from before the run, so a count can be larger than the
    run's own count, never smaller. A history whose key (card1, or card1 with addr1 and payer email)
    is missing must be missing. No count of zero has an average; an earlier amount gives one."""
    problems, compared = [], 0
    counts: dict[str, int] = {}
    for key, count_group, mean_group in HISTORY_PAIRS:
        if count_group not in groups and mean_group not in groups:
            continue
        compared += (count_group in groups) + (mean_group in groups)
        earlier = inputs.get(key)
        count_value = groups.get(count_group, {}).get("actual_value")
        mean_value = groups.get(mean_group, {}).get("actual_value")
        if earlier is None:
            problems.extend(name for name, value in ((count_group, count_value), (mean_group, mean_value))
                            if name in groups and value is not None)
            continue
        if count_group in groups:
            count = _whole(count_value)
            if count is None or count < earlier["earlier"]:
                problems.append(count_group)
                continue
            counts[key] = count
            if mean_group in groups and count == 0 and mean_value is not None:
                problems.append(mean_group)
        if mean_group in groups:
            if earlier["earlier_with_amount"] > 0 and not isinstance(mean_value, (int, float)):
                problems.append(mean_group)
            if mean_value is not None and (isinstance(mean_value, bool) or not isinstance(mean_value, (int, float))
                                           or not math.isfinite(float(mean_value))):
                problems.append(mean_group)
    if "card1" in counts and "proxy" in counts and counts["proxy"] > counts["card1"]:
        problems.append("proxy_prior_count")
    problems.extend(_peer_problems(counts, inputs.get("peers") or {}))
    return problems, compared


def _peer_problems(counts: Mapping[str, int], peers: Mapping[str, Sequence[Mapping[str, Any]]]) -> list[str]:
    """This case's history counts against the saved explanations of the run's other cases with the
    same key (card1, or card1 with addr1 and payer email).

    The ranker counts every earlier payment it saw, so between two payments with the same key its
    count grows by at least the run's own payments with that key in between (from the earlier
    payment's second, which counts it, up to the later one's), and two payments in the same second
    have the same count. Another case's longer or shorter history copied onto this one breaks
    that, even when the facts and the score are the same, as repeated payments on one card are."""
    problems = []
    for key, count_group, _ in HISTORY_PAIRS:
        mine = counts.get(key)
        if mine is None:
            continue
        for peer in peers.get(key) or ():
            theirs = _whole(peer.get("count"))
            between = peer.get("between")
            if theirs is None or not isinstance(between, int):
                continue
            order = peer.get("order")
            if (order == "same" and mine != theirs or order == "before" and mine - theirs < between
                    or order == "after" and theirs - mine < between):
                problems.append(count_group)
                break
    return problems


def _synthetic_inputs(explanation: Mapping[str, Any], groups: Mapping[str, Mapping[str, Any]],
                      inputs: Mapping[str, Any]) -> tuple[list[str], str]:
    """Each formula part, worked out again from the payment (and the run, where possible)."""
    problems = []
    if not _same(explanation["base_value"], float(BASE_POINTS)):
        problems.append("base_value")
    for part in inputs.get("parts", ()):
        saved = groups.get(part["group"])
        if saved is None or not (
                saved["display_name"] == part["display_name"]
                and _same(saved["contribution"], part["contribution"])
                and _same(saved["actual_value"], part["actual_value"])
                and bool(saved["missing"]) == bool(part["missing"])):
            problems.append(part["group"])
    if inputs.get("scope") == "run" and not _same(explanation["raw_margin"], inputs.get("score")):
        problems.append("raw_margin")
    where = {"run": "the payment and the run's own data", "payment": "the payment alone"}[inputs["scope"]]
    return problems, f"{len(inputs.get('parts', ()))} formula parts worked out again from {where}"


def _inputs_check(explanation: Mapping[str, Any], owner: Mapping[str, Any] | None,
                  synthetic: bool) -> Check:
    """Every input value the explanation carries equals this case's own saved input."""
    groups = {item["group"]: item for item in explanation["groups"]}
    expected = SYNTHETIC_PARTS if synthetic else None
    if synthetic:
        shape = sorted(set(groups) ^ set(expected))
    else:
        shape = sorted((set(groups) - HISTORICAL_GROUPS) | (set(FACT_FIELDS) - set(groups)))
    if len(groups) != len(explanation["groups"]):
        shape.append("repeated part")
    inputs = None if owner is None else owner.get("inputs")
    if inputs is None or synthetic and inputs.get("scope") is None:
        return Check("inputs_match_case", False,
                     "This case's own saved inputs could not be read to compare")
    if synthetic:
        problems, detail = _synthetic_inputs(explanation, groups, inputs)
    else:
        problems, compared = _historical_inputs(groups, inputs)
        peers = sum(len(items or ()) for items in (inputs.get("peers") or {}).values())
        detail = f"{compared} history values compared with this run's own earlier payments" + (
            f" and {peers} other cases of this run with the same card" if peers and problems else "")
    problems = [*shape, *problems]
    return Check("inputs_match_case", not problems,
                 detail + (f"; different: {', '.join(problems)}" if problems else ""))


def strongest_parts(groups: Sequence[Mapping[str, Any]], synthetic: bool) -> dict[str, list[dict[str, Any]]]:
    """The top reasons each source saves, chosen again from all its saved parts, as it chose them.

    A0 (core/explanations.py) keeps the DEFAULT_TOP_GROUPS largest raises and lowerings, largest
    first, ties by name. The points formula (core/demo_scorer.py) keeps every part that adds or
    takes away points, largest first, ties by name."""
    items = [dict(item) for item in groups if isinstance(item.get("contribution"), (int, float))
             and not isinstance(item.get("contribution"), bool)]
    positive = sorted((item for item in items if item["contribution"] > 0),
                      key=lambda item: (-item["contribution"], item["group"]))
    negative = sorted((item for item in items if item["contribution"] < 0),
                      key=lambda item: (item["contribution"], item["group"]))
    if synthetic:
        return {"top_positive": positive, "top_negative": negative}
    return {"top_positive": positive[:DEFAULT_TOP_GROUPS], "top_negative": negative[:DEFAULT_TOP_GROUPS]}


def check_coverage(case: Mapping[str, Any], explanation_owner: Mapping[str, Any] | None,
                   checks: Sequence[Check], synthetic: bool) -> list[str]:
    """What the checks did not cover for this case, as "code: detail". Empty when all was covered.

    Required: each of the twelve REQUIRED_CHECKS ran once, in order; for the demo, every part of
    the points formula was worked out again from the run (not only the payment's own parts); for
    A0 (its feature version), all four history values its input contract defines were compared,
    since an A0 explanation always carries every input group."""
    problems = []
    ran = [item.check for item in checks]
    if ran != list(REQUIRED_CHECKS):
        missing = [name for name in REQUIRED_CHECKS if name not in ran]
        problems.append("required_check_not_run: " + (", ".join(missing) if missing
                                                       else "not once each, in order"))
    explanation = case.get("explanation")
    inputs = None if explanation_owner is None else explanation_owner.get("inputs")
    if explanation is None or inputs is None:
        return problems
    if synthetic:
        if inputs.get("scope") != "run":
            problems.append("formula_not_worked_out_in_full: only the payment's own parts were")
    elif case.get("provenance", {}).get("feature_version") == A0_FEATURE_VERSION:
        present = {item.get("group") for item in explanation.get("groups", ())}
        problems.extend(f"history_value_not_compared: {name}"
                        for name in HISTORICAL_BEHAVIOUR if name not in present)
    return problems


def consistency_checks(case: Mapping[str, Any], explanation_owner: Mapping[str, Any] | None,
                       facts: Sequence[FactEvidence], synthetic: bool,
                       missing_count: int | None = None) -> tuple[Check, ...]:
    """Does everything shown for this case agree with what was saved for it?

    `explanation_owner` is read from the database for this case on its own: every explanation
    version saved for it, the record's identity, and the case's own inputs (`inputs`) that the
    explanation must carry. A copied, stale or added explanation fails here even when its own
    digest and total were worked out again.
    """
    explanation = case.get("explanation")
    checks = _missing_checks(case, facts, synthetic, missing_count)
    if explanation is None:
        checks.append(Check("explanation_attached", False, "No explanation is saved for this case"))
        return tuple(checks)
    version = explanation.get("explanation_version")
    known = KNOWN_EXPLANATION_VERSIONS[synthetic]
    marker = case.get("explanation_version")
    version_ok = version == known and marker in (version, RECOMMENDATION_PLACEHOLDER)
    checks.append(Check("explanation_version_known", version_ok,
                        f"Version {version}; this source saves only {known}"
                        + ("" if marker in (version, RECOMMENDATION_PLACEHOLDER)
                           else "; the recommendation names another version")))
    versions = None if explanation_owner is None else explanation_owner.get("versions")
    single_ok = versions == [version]
    checks.append(Check("single_explanation_version", single_ok,
                        f"{len(versions or [])} explanation versions saved for this case"))
    owner_ok = explanation_owner is not None and all(
        explanation_owner.get(key) == case.get(key) for key in ("recommendation_id", "score_id")
    ) and explanation_owner.get("content_digest") == explanation.get("content_digest") \
        and explanation_owner.get("explanation_version") == version \
        and explanation_owner.get("id_matches", False)
    provenance = case.get("provenance", {})
    versions_ok = explanation_owner is not None and all(
        explanation_owner.get(key) == provenance.get(key)
        for key in ("model_version", "model_hash", "feature_version", "feature_hash"))
    checks.append(Check("explanation_belongs_to_case", owner_ok and versions_ok,
                        "Saved for this recommendation and score, with the same model and inputs"
                        if owner_ok and versions_ok else
                        "The explanation was saved for another recommendation, score or model"))
    digest_ok = explanation_digest(explanation) == explanation["content_digest"]
    checks.append(Check("explanation_digest", digest_ok,
                        "Matches its saved digest" if digest_ok else "Does not match its saved digest"))
    total = explanation["base_value"] + math.fsum(item["contribution"] for item in explanation["groups"])
    tolerance = 0.0 if synthetic else RECONCILIATION_TOLERANCE
    error = abs(total - explanation["raw_margin"])
    checks.append(Check("contributions_add_up", error <= tolerance,
                        f"Base plus every part differs from the total by {error:.3g}"))
    groups = {item["group"]: item for item in explanation["groups"]}
    tops = [*explanation["top_positive"], *explanation["top_negative"]]
    tops_ok = all(item["group"] in groups and dict(item) == dict(groups[item["group"]])
                  for item in tops) \
        and all(item["contribution"] > 0 for item in explanation["top_positive"]) \
        and all(item["contribution"] < 0 for item in explanation["top_negative"])
    strongest = strongest_parts(explanation["groups"], synthetic)
    strongest_ok = [[dict(item) for item in explanation[side]] == strongest[side]
                    for side in ("top_positive", "top_negative")] == [True, True]
    checks.append(Check("top_reasons_are_saved_parts", tops_ok and strongest_ok,
                        f"{len(tops)} top reasons, all among {len(groups)} saved parts"
                        if tops_ok and strongest_ok else
                        f"{len(tops)} top reasons; not all are the saved parts unchanged"
                        if not tops_ok else
                        f"{len(tops)} top reasons; they are not the strongest saved parts in order"))
    margin, score = float(explanation["raw_margin"]), float(case["risk_score"])
    expected = margin if synthetic else 1.0 / (1.0 + math.exp(-margin))
    gap = abs(expected - score)
    checks.append(Check("score_matches_explanation", gap <= SCORE_TOLERANCE,
                        f"Shown score and the explanation's total differ by {gap:.3g}"))
    if synthetic:
        pairs = [("TransactionAmt", "amount_size")]
    else:
        pairs = [(name, name) for name in FACT_FIELDS]
    permitted = case["permitted_facts"]
    unequal = [fact for fact, group in pairs
               if group not in groups or not _same(permitted.get(fact), groups[group]["actual_value"])]
    checks.append(Check("facts_match_explanation", not unequal,
                        f"{len(pairs)} facts compared with the explanation's inputs"
                        + (f"; different or absent: {', '.join(unequal)}" if unequal else "")))
    checks.append(_inputs_check(explanation, explanation_owner, synthetic))
    checks.append(_explanation_missing(explanation, facts, synthetic))
    return tuple(checks)


def _checks_to_suggest(reasons: Sequence[Reason], missing: Sequence[str]) -> list[BriefSentence]:
    rules = (
        (("TransactionAmt", "amount_size", "amount_vs_usual"),
         "Check whether the amount fits this card's earlier payments."),
        (("card1_prior_count", "card1_prior_mean_amount", "card_history"),
         "Check how often this card has paid before, and for how much."),
        (("proxy_prior_count", "proxy_prior_mean_amount"),
         "Check earlier payments with the same card, region and payer email."),
        (("recent_payments",), "Check the other payments on this card in the last hour."),
        (("addr1", "addr2", "region"), "Check whether the billing region is usual for this card."),
        (("P_emaildomain", "R_emaildomain", "email_match"),
         "Check whether the payer and receiver email providers fit together."),
    )
    raised = [reason.group for reason in reasons if reason.direction == "raised"]
    chosen: list[BriefSentence] = []
    for groups, text in rules:
        hits = tuple(group for group in raised if group in groups)
        if hits and len(chosen) < 2:
            chosen.append(BriefSentence("check", text, hits))
    if missing:
        chosen.append(BriefSentence("check", "Check what the missing facts would have shown.",
                                    tuple(missing)))
    if not chosen:
        chosen.append(BriefSentence("check", "Check the permitted facts against the strongest reasons."))
    return chosen


def evidence_brief(case: Mapping[str, Any], reasons: Sequence[Reason],
                   facts: Sequence[FactEvidence], synthetic: bool) -> Brief:
    """A short brief made by code from the saved case: what the ranker saw, what is missing, what to check."""
    rank, capacity, day = case["daily_rank"], case["daily_capacity"], case["relative_day"]
    if synthetic:
        opening = (f"The points formula gave this payment {number_text(float(case['risk_score']))} points, "
                   f"rank {rank} of {capacity} reviews for its day.")
    else:
        opening = (f"The frozen ranker placed this payment at rank {rank} of {capacity} reviews "
                   f"on relative day {day}, with a ranking score of {number_text(float(case['risk_score']), 6)}.")
    sentences = [BriefSentence("why_here", opening, ("risk_score", "daily_rank", "daily_capacity"))]
    for reason in [r for r in reasons if r.direction == "raised"][:2]:
        sentences.append(BriefSentence("raised", reason.sentence, (reason.group,)))
    for reason in [r for r in reasons if r.direction == "lowered"][:1]:
        sentences.append(BriefSentence("lowered", reason.sentence, (reason.group,)))
    missing = [item for item in facts if item.status == "missing"]
    if missing:
        names = ", ".join(item.label for item in missing)
        count = len(missing)
        sentences.append(BriefSentence(
            "missing", f"{count} permitted {'fact is' if count == 1 else 'facts are'} missing: {names}.",
            tuple(item.field for item in missing)))
    else:
        sentences.append(BriefSentence("missing", "No permitted fact is missing."))
    if not reasons:
        sentences.append(BriefSentence("raised", "No saved reasons are available for this case."))
    sentences.extend(_checks_to_suggest(reasons, [item.field for item in missing]))
    sentences.append(BriefSentence("boundary", CLOSING))
    payload = {"brief_version": BRIEF_VERSION, "sentences": [asdict(item) for item in sentences]}
    return Brief(BRIEF_VERSION, tuple(sentences), _canonical(payload))


def investigate(case: Mapping[str, Any], explanation_owner: Mapping[str, Any] | None,
                synthetic: bool) -> Investigation:
    facts = facts_evidence(case["permitted_facts"], case["missing_fields"], synthetic)
    explanation = case.get("explanation")
    reasons = strongest_reasons(explanation, synthetic)
    behaviour = behaviour_evidence(explanation, case["permitted_facts"], synthetic)
    missing_count = sum(1 for item in facts if item.status == "missing")
    checks = consistency_checks(case, explanation_owner, facts, synthetic, missing_count)
    return Investigation(
        facts=facts, missing_count=missing_count,
        reasons=reasons, behaviour=behaviour, checks=checks,
        consistent=all(item.passed for item in checks),
        brief=evidence_brief(case, reasons, facts, synthetic),
        extra={"coverage": {"checks_run": [item.check for item in checks],
                            "problems": check_coverage(case, explanation_owner, checks, synthetic)}},
    )


def words_used(texts: Iterable[str]) -> set[str]:
    """Words from WORDS_NEVER_USED that appear in the texts. Tests expect none."""
    lowered = " ".join(texts).lower()
    return {word for word in WORDS_NEVER_USED if word in lowered.split() or f"{word}." in lowered
            or f"{word}," in lowered}
