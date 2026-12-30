"""Step 4 of D-028: the research evidence (FA-01) and the Policy Lab chart (FA-27), from committed files.

Pure reading of the committed, aggregate result files under ``docs/results/``. Nothing here trains,
scores, opens a label or reads a private file. Every figure is copied from its file, never recomputed,
so a test can compare each one with the file it came from. Rows, IDs, labels, scores, daily cells,
review-list digests and dataset hashes in those files are never copied.

The answers are historical research results. They are shown beside the synthetic demo, labelled
historical, and never as the demo's own results.
"""

from __future__ import annotations

import hashlib
import json
import math
from collections.abc import Mapping
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
RESULTS_ROOT = ROOT / "docs/results"
FINAL_RESULT = "final-test/final_result.json"
FINAL_FROZEN = "final-test/final_frozen.json"
BRIDGE_RESULT = "bridge-test/bridge_result.json"
SOURCE_FILES = (FINAL_RESULT, FINAL_FROZEN, BRIDGE_RESULT)
# FA-01: the SHA-256 of each committed file, recorded when it was made (final_result.json as locked in
# experiments/final_test.py, bridge_result.json as recorded in docs/phases/s3-bridge-local-check.md).
# The committed location is refused unless every file is byte for byte the recorded one, so an edit
# that keeps a valid shape still shows nothing. Invented files read from another folder, which only
# tests and the saved-example generator name, are not results and are not pinned.
COMMITTED_SHA256 = {
    FINAL_RESULT: "8067976acc64a6cfab76e64f082bbe93e5ef9f6351fedb7be3abd8224f1a934a",
    FINAL_FROZEN: "80ddd0618b22f3b1584cb33158fc160b5a73d2a3cf2afc15c9cfb5df3086608a",
    BRIDGE_RESULT: "618c2afef798e1a45affc83f16a4a2b42ba3989eca6508e9d8f86daa916a5b27",
}

# The sentences that were written into the committed files when each result was made. A file that
# says anything else is not the committed result, so nothing is shown.
HELD_OUT_OUTCOME = "N3 failed. The failure is published and A0 stays, without being called the winner"
BRIDGE_SENTENCE = "The testable part of our rules was measured on real labels. The rest was not."
BRIDGE_LIMITS = ("Development evidence only, never a final-test result. Historical proxy results do not "
                 "establish real merchant effectiveness.")
BUDGETS = ("0.005", "0.01", "0.02", "0.05")
MEASURES = ("precision", "recall", "false_positives_per_1000")

EVIDENCE_KIND = "historical"
EVIDENCE_LABEL = ("Historical research results on a public, anonymised card-payment dataset. "
                  "They are not the synthetic demo's results.")

METHODS = {
    "a0": {
        "name": "A0",
        "status": "historical_research_baseline",
        "description": "A0, the historical research baseline. It did not meet the D-008 limits on the "
                       "held-out days and is not approved for live payments.",
    },
    "n3": {
        "name": "N3",
        "status": "evaluated_not_adopted",
        "description": "N3, evaluated and not adopted. It failed both D-008 limits on the held-out days "
                       "and stays inactive.",
    },
    "amount_rule": {
        "name": "Amount rule",
        "status": "comparison_rule",
        "description": "The historical amount rule, a fixed comparison. It is not a trained model.",
    },
}
HELD_OUT_ORDER = ("n3", "a0", "amount_rule")
DEVELOPMENT_ORDER = ("a0", "n3", "amount_rule")

MODEL_LIMITS = (
    "A0 is the historical research baseline. It is not approved for live payments.",
    "A0 and N3 score only the historical dataset they were made for. They never score merchant, "
    "synthetic or Test Mode payments.",
    "Neither model met the D-008 limits on the held-out days. A0 stays because the candidate failed, "
    "not because it passed.",
    "Every N3 minus A0 interval on the held-out days includes zero. The test does not show N3 better "
    "than A0.",
    "Development figures helped choose the models and are higher than the held-out figures. They are "
    "never mixed with them.",
    "The intervals describe variation within the historical period. They are not production "
    "uncertainty and say nothing about real merchants.",
    "Not money saved: a found fraud label does not prove that a review would have prevented a loss.",
    "Not Razorpay data: the labels come from a public, anonymised dataset.",
    "Not probabilities: scores only rank payments.",
)

# D-009: the Policy Lab compares exactly these two rankers at exactly these four capacities.
POLICY_LAB_RANKERS = (("amount_rule", "historical_amount_rule"), ("a0", "lightgbm_selected_626"))


class EvidenceUnavailable(RuntimeError):
    """A committed file is missing or is not the committed result. A fixed reason, never a value."""


def _object(value: object) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise EvidenceUnavailable("research evidence unavailable")
    return value


def _number(value: object) -> float | int:
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise EvidenceUnavailable("research evidence unavailable")
    return value


def _count(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise EvidenceUnavailable("research evidence unavailable")
    return value


def _interval(measure: object) -> dict[str, float]:
    measure = _object(measure)
    interval = _object(measure.get("interval"))
    point, lower, upper = (_number(v) for v in (
        measure.get("point_estimate"), interval.get("lower"), interval.get("upper")))
    if measure.get("undefined_replicates") != 0 or not lower <= point <= upper:
        raise EvidenceUnavailable("research evidence unavailable")
    return {"point": point, "lower": lower, "upper": upper, "defined_draws": _count(measure.get("defined_replicates"))}


def _measures(candidate: object) -> dict[str, dict[str, float]]:
    candidate = _object(candidate)
    return {name: _interval(candidate.get(name)) for name in MEASURES}


def load_files(root: Path | None = None) -> dict[str, dict[str, Any]]:
    """Read the three committed files. Returns their parsed contents and their SHA-256.

    At the committed location (the default, or the same folder named explicitly) a file whose SHA-256
    is not the recorded one is refused before it is parsed.
    """
    root = RESULTS_ROOT if root is None else Path(root)
    try:
        pinned = root.resolve() == RESULTS_ROOT.resolve()
    except OSError:
        pinned = True
    files, digests = {}, {}
    for name in SOURCE_FILES:
        try:
            raw = (root / name).read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if pinned and digest != COMMITTED_SHA256[name]:
                raise EvidenceUnavailable("research evidence unavailable")
            value = json.loads(raw.decode("utf-8"))
        except (OSError, ValueError) as exc:
            raise EvidenceUnavailable("research evidence unavailable") from exc
        files[name] = dict(_object(value))
        digests[name] = digest
    return {"files": files, "sha256": digests}


def held_out(result: Mapping[str, Any], frozen: Mapping[str, Any]) -> dict[str, Any]:
    """The held-out final test: the table, both failures and the limits set before it was run."""
    if result.get("outcome") != HELD_OUT_OUTCOME or result.get("passed") is not False:
        raise EvidenceUnavailable("research evidence unavailable")
    rules, check = _object(frozen.get("rules")), _object(frozen.get("check"))
    limits = _object(result.get("limits"))
    precision_met = limits.get("precision_lower_at_least_40_percent")
    false_positive_met = limits.get("false_positives_upper_at_most_6")
    if precision_met is not False or false_positive_met is not False:
        raise EvidenceUnavailable("research evidence unavailable")
    floor = _number(rules.get("precision_floor"))
    ceiling = _number(rules.get("false_positive_ceiling"))
    days = check.get("days")
    if (not isinstance(days, list) or len(days) != 2 or rules.get("deciding_model") != "n3"
            or rules.get("capacity") != check.get("capacity")):
        raise EvidenceUnavailable("research evidence unavailable")
    candidates, found = _object(result.get("candidates")), _object(result.get("found"))
    methods = []
    for key in HELD_OUT_ORDER:
        measures = _measures(candidates.get(key))
        methods.append({
            "method": key, **METHODS[key], "found": _count(found.get(key)), **measures,
            "meets_precision_limit": measures["precision"]["lower"] >= floor,
            "meets_false_positive_limit": measures["false_positives_per_1000"]["upper"] <= ceiling,
            "decides_the_gate": key == rules["deciding_model"],
        })
    deciding = methods[0]
    if deciding["meets_precision_limit"] or deciding["meets_false_positive_limit"]:
        raise EvidenceUnavailable("research evidence unavailable")
    differences = []
    for pair, value in _object(result.get("paired_differences")).items():
        if pair not in ("n3_minus_a0", "n3_minus_amount_rule"):
            raise EvidenceUnavailable("research evidence unavailable")
        differences.append({"pair": pair, **_measures(value)})
    return {
        "label": "Held-out final test. Run once on days never used to choose a model, and closed for good.",
        "result_kind": "held_out_final_test",
        "first_day": _count(days[0]), "last_day": _count(days[1]),
        "day_count": _count(result.get("days")),
        "payments": _count(frozen.get("payments")),
        "fraud_labels": _count(result.get("frauds")),
        "reviews_per_method": _count(result.get("reviews")),
        "budget": str(rules["capacity"]),
        "limits_set_in_advance": {
            "precision_lower_end_at_least": floor,
            "false_positives_per_1000_upper_end_at_most": ceiling,
            "deciding_model": rules["deciding_model"],
            "bootstrap_draws": _count(rules.get("draws")),
            "bootstrap_seed": _count(rules.get("seed")),
            "source": "D-008 limits, frozen before the final test (D-019)",
        },
        "passed": False,
        "failures": [
            {"limit": "precision_lower_at_least_40_percent", "met": False,
             "sentence": "N3's precision interval did not reach 40% at its lower end."},
            {"limit": "false_positives_upper_at_most_6", "met": False,
             "sentence": "N3's false positives per 1,000 interval went above 6 at its upper end."},
        ],
        "both_failures_stand": ("At a fixed review budget the two measures move together, so the two "
                                "failures are closely related. Both are reported. Neither is dropped."),
        "outcome": HELD_OUT_OUTCOME,
        "methods": methods,
        "paired_differences": differences,
    }


def development(bridge: Mapping[str, Any]) -> dict[str, Any]:
    """The development results at the four budgets, labelled development, apart from the held-out test."""
    days, budgets = bridge.get("days"), _object(bridge.get("budgets"))
    if not isinstance(days, list) or len(days) != 2 or tuple(budgets) != BUDGETS:
        raise EvidenceUnavailable("research evidence unavailable")
    rows = []
    for budget in BUDGETS:
        cell = _object(budgets[budget])
        candidates, found = _object(cell.get("candidates")), _object(cell.get("found"))
        rows.append({
            "budget": budget, "reviews": _count(cell.get("reviews")),
            "methods": [{"method": key, "name": METHODS[key]["name"], "status": METHODS[key]["status"],
                         "found": _count(found.get(key)), **_measures(candidates.get(key))}
                        for key in DEVELOPMENT_ORDER],
        })
    return {
        "label": ("Development results. These days helped choose the models. Never a final-test result, "
                  "and never mixed with the held-out figures."),
        "result_kind": "development",
        "first_day": _count(days[0]), "last_day": _count(days[1]),
        "payments": _count(bridge.get("payments")),
        "fraud_rate": _number(bridge.get("fraud_rate")),
        "budgets": rows,
    }


def bridge_result(bridge: Mapping[str, Any]) -> dict[str, Any]:
    """The bridge test of the merchant rules on development days, with its fixed sentence."""
    if bridge.get("sentence") != BRIDGE_SENTENCE or bridge.get("limits") != BRIDGE_LIMITS:
        raise EvidenceUnavailable("research evidence unavailable")
    if not isinstance(bridge.get("shows_signal"), bool) or not isinstance(bridge.get("success_wording"), str):
        raise EvidenceUnavailable("research evidence unavailable")
    tested, untestable = _object(bridge.get("tested")), _object(bridge.get("untestable"))
    budgets = _object(bridge.get("budgets"))
    rows = []
    for budget in BUDGETS:
        cell = _object(budgets.get(budget))
        found = _object(cell.get("found"))
        rows.append({
            "budget": budget, "reviews": _count(cell.get("reviews")),
            "rules_found": _count(found.get("rules")),
            "amount_rule_found": _count(found.get("amount_rule")),
            "a0_found": _count(found.get("a0")),
            "n3_found": _count(found.get("n3")),
            "found_by_chance": _number(cell.get("chance_found")),
            "rules_precision": _interval(_object(_object(cell.get("candidates")).get("rules")).get("precision")),
        })
    return {
        "label": "Bridge test of the merchant behaviour rules on development days. Development evidence only.",
        "result_kind": "development_bridge_test",
        "rules_version": str(bridge.get("definitions")),
        "sentence": BRIDGE_SENTENCE,
        "limits": BRIDGE_LIMITS,
        "success_wording": bridge["success_wording"],
        "shows_signal": bridge["shows_signal"],
        "tested_rules": [{"rule": str(k), "stand_in": str(v)} for k, v in tested.items()],
        "untestable_rules": [{"rule": str(k), "reason": str(v)} for k, v in untestable.items()],
        "budgets": rows,
    }


def model_limits(held: Mapping[str, Any]) -> dict[str, Any]:
    """The model's limits: fixed sentences, and A0's own held-out figures against the D-008 limits."""
    a0 = next(item for item in held["methods"] if item["method"] == "a0")
    return {
        "statements": list(MODEL_LIMITS),
        "a0_held_out_against_limits": {
            "precision_lower_end": a0["precision"]["lower"],
            "precision_lower_end_at_least": held["limits_set_in_advance"]["precision_lower_end_at_least"],
            "meets_precision_limit": a0["meets_precision_limit"],
            "false_positives_per_1000_upper_end": a0["false_positives_per_1000"]["upper"],
            "false_positives_per_1000_upper_end_at_most":
                held["limits_set_in_advance"]["false_positives_per_1000_upper_end_at_most"],
            "meets_false_positive_limit": a0["meets_false_positive_limit"],
        },
    }


def research_evidence(root: Path | None = None) -> dict[str, Any]:
    """FA-01: one answer built only from the committed result files."""
    loaded = load_files(root)
    files = loaded["files"]
    held = held_out(files[FINAL_RESULT], files[FINAL_FROZEN])
    return {
        "evidence_kind": EVIDENCE_KIND,
        "label": EVIDENCE_LABEL,
        "models": [{"method": key, **METHODS[key]} for key in ("a0", "n3", "amount_rule")],
        "held_out": held,
        "development": development(files[BRIDGE_RESULT]),
        "bridge": bridge_result(files[BRIDGE_RESULT]),
        "model_limits": model_limits(held),
        "source_files": [{"path": f"docs/results/{name}", "sha256": loaded["sha256"][name]}
                         for name in SOURCE_FILES],
    }


def policy_lab_comparison(expected_cohort: Mapping[str, int],
                          expected_rankers: list[Mapping[str, str]],
                          root: Path | None = None) -> dict[str, Any]:
    """FA-27: the Policy Lab chart, D-009's two rankers at its four capacities, from a committed file.

    The development figures of the committed bridge-test file are the same counts and intervals as the
    D-009 release, which is not committed. Only fields that D-009 allows are copied: no amounts (they
    need the verified release), no N3, no merchant rules, no groups and no daily cells.
    """
    loaded = load_files(root)
    bridge = loaded["files"][BRIDGE_RESULT]
    days, budgets = bridge.get("days"), _object(bridge.get("budgets"))
    payments, fraud_rate = _count(bridge.get("payments")), _number(bridge.get("fraud_rate"))
    positives = fraud_rate * payments
    if (not isinstance(days, list) or len(days) != 2 or tuple(budgets) != BUDGETS
            or [days[0], days[1]] != [expected_cohort["first_day"], expected_cohort["last_day"]]
            or payments != expected_cohort["eligible_rows"]
            or abs(positives - expected_cohort["positive_labels"]) > 1e-6):
        raise EvidenceUnavailable("research evidence unavailable")
    identities = {item["ranker_id"]: dict(item) for item in expected_rankers}
    cells = []
    for budget in BUDGETS:
        cell = _object(budgets[budget])
        reviewed = _count(cell.get("reviews"))
        candidates, found = _object(cell.get("candidates")), _object(cell.get("found"))
        for key, ranker_id in POLICY_LAB_RANKERS:
            tp = _count(found.get(key))
            if tp > reviewed:
                raise EvidenceUnavailable("research evidence unavailable")
            cells.append({"ranker_id": ranker_id, "capacity": budget, "reviewed": reviewed,
                          "tp": tp, "fp": reviewed - tp, **_measures(candidates.get(key))})
    return {
        "evidence_kind": EVIDENCE_KIND,
        "label": EVIDENCE_LABEL,
        "result_kind": "development_validation_analysis",
        "analysis_release_choice": "D-009-choice-A",
        "never_final_performance": ("Development-validation analysis on days 102 to 140. Never final "
                                    "performance. The active replay policy stays at 1%."),
        "cohort": dict(expected_cohort),
        "capacities": list(BUDGETS),
        "rankers": [{**identities[ranker_id], "name": METHODS[key]["name"], "status": METHODS[key]["status"]}
                    for key, ranker_id in POLICY_LAB_RANKERS],
        "cells": cells,
        "amounts_note": ("Dataset-dollar amounts and the cost scenario need the verified D-009 release "
                         "and are not part of this answer."),
        "source_file": {"path": f"docs/results/{BRIDGE_RESULT}", "sha256": loaded["sha256"][BRIDGE_RESULT]},
    }
