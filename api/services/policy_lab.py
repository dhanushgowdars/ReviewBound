"""Fail-closed access to the immutable P4-T6 Policy Lab release."""

from __future__ import annotations

import math

import json
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from api.config import PolicyLabSettings
from core import review_economics
from pipeline.build_policy_lab import (
    CAPACITIES,
    EXPECTED_HASHES,
    RECONSTRUCTION_BOOTSTRAP_SAMPLE_SHA256,
    RECONSTRUCTION_HASHES,
    RELEASE_ID,
    RANKERS,
    validate_public_release,
)
from scripts.inspect_dataset import sha256_file


ARTIFACT_DIGEST = "5dab9b3dd0001f6406dff81feb03aff09e3f6d02c255f6258810ab39a8d9afd9"
RECONSTRUCTION_ARTIFACT_DIGEST = "3d982c3b1886e1c70f190086bf61c910a676f5634af07780da70e90d5538d0d2"
POLICY_SOURCE_HASH = "7d97ca89e5c34a1a1e2f5bea80b59932c1f14e8a1ddc5fb147d77fa4e33855fa"
HISTORICAL_BUILDER_SHA256 = "43bb005d5389b784c49bede0e7daf886d46b841170659c40b5f7092386704ecf"
RECONSTRUCTION_BUILDER_SHA256 = "1ee1c2b4afd6162d606410b8173be8abd6d10b3674bb272a2ac7a334405baa47"
EXPECTED_COHORT = {
    "first_day": 102, "last_day": 140, "day_count": 39,
    "eligible_rows": 115_790, "positive_labels": 4_551,
    "negative_labels": 111_239,
}
EXPECTED_RANKERS = [
    {"ranker_id": "historical_amount_rule", "implementation": "core.rules.rank_rule", "version": "amount-relative-v1"},
    {"ranker_id": "lightgbm_selected_626", "implementation": "LightGBM 4.6.0", "version": "626 iterations"},
]
HISTORICAL_IDENTITY = {
    "digest": ARTIFACT_DIGEST,
    "input_sha256": {key: EXPECTED_HASHES[key] for key in (
        "p1_rules_report", "p2_lightgbm_report", "p2_analysis",
        "p2_checkpoint", "p2_manifest", "stability_report",
    )},
    "configuration_sha256": EXPECTED_HASHES["p2_configuration"],
    "source_sha256": {"transaction": EXPECTED_HASHES["transaction_source"],
                      "identity": EXPECTED_HASHES["identity_source"]},
    "model_sha256": EXPECTED_HASHES["model"],
    "preprocessor_sha256": EXPECTED_HASHES["preprocessor"],
    "bootstrap_sample_sha256": EXPECTED_HASHES["bootstrap_sample_identity"],
    "builder_sha256": HISTORICAL_BUILDER_SHA256,
}
RECONSTRUCTION_IDENTITY = {
    "digest": RECONSTRUCTION_ARTIFACT_DIGEST,
    "input_sha256": {key: RECONSTRUCTION_HASHES[key] for key in (
        "p1_rules_report", "p2_lightgbm_report", "p2_analysis",
        "p2_checkpoint", "p2_manifest", "stability_report",
    )},
    "configuration_sha256": RECONSTRUCTION_HASHES["p2_configuration"],
    "source_sha256": {"transaction": RECONSTRUCTION_HASHES["transaction_source"],
                      "identity": RECONSTRUCTION_HASHES["identity_source"]},
    "model_sha256": RECONSTRUCTION_HASHES["model"],
    "preprocessor_sha256": RECONSTRUCTION_HASHES["preprocessor"],
    "bootstrap_sample_sha256": RECONSTRUCTION_BOOTSTRAP_SAMPLE_SHA256,
    "builder_sha256": RECONSTRUCTION_BUILDER_SHA256,
}


class PolicyLabUnavailable(RuntimeError):
    pass


class PolicyLabRequestError(ValueError):
    pass


def _text(value: Decimal) -> str:
    return format(value, "f")


def _decimal(value: object, name: str) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise PolicyLabRequestError(f"invalid {name}") from exc
    if not result.is_finite():
        raise PolicyLabRequestError(f"invalid {name}")
    return result


def _artifact_amount(value: object, name: str) -> Decimal:
    try:
        result = _decimal(value, name)
    except PolicyLabRequestError as exc:
        raise PolicyLabUnavailable("policy lab release unavailable") from exc
    if result < 0:
        raise PolicyLabUnavailable("policy lab release unavailable")
    return result


def _artifact_missing_count(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise PolicyLabUnavailable("policy lab release unavailable")
    return value


class PolicyLabService:
    def __init__(self, settings: PolicyLabSettings):
        self.settings = settings

    def _load_verified(self) -> dict[str, Any]:
        try:
            raw = json.loads(self.settings.release_path.read_text(encoding="utf-8"))
            if not isinstance(raw, dict):
                raise ValueError("release is not an object")
            validate_public_release(raw)
            if raw.get("artifact_digest") == ARTIFACT_DIGEST:
                identity = HISTORICAL_IDENTITY
            elif raw.get("artifact_digest") == RECONSTRUCTION_ARTIFACT_DIGEST:
                identity = RECONSTRUCTION_IDENTITY
            else:
                raise ValueError("release digest mismatch")
            if raw.get("release_id") != RELEASE_ID or raw.get("result_kind") != "development_validation_analysis":
                raise ValueError("release identity mismatch")
            if raw.get("analysis_release_choice") != "D-009-choice-A":
                raise ValueError("release choice mismatch")
            if raw.get("cohort") != EXPECTED_COHORT:
                raise ValueError("cohort mismatch")
            if raw.get("capacities") != list(CAPACITIES) or raw.get("rankers") != EXPECTED_RANKERS:
                raise ValueError("ranker or capacity mismatch")
            bootstrap = raw.get("bootstrap")
            if not isinstance(bootstrap, dict) or (
                bootstrap.get("seed") != 20_261_126
                or bootstrap.get("draws") != 2_000
                or bootstrap.get("unique_days") != 39
                or bootstrap.get("sample_indices_sha256") != identity["bootstrap_sample_sha256"]
                or bootstrap.get("reused_lightgbm_intervals") is not True
                or bootstrap.get("derived_rule_and_paired_intervals") is not True
            ):
                raise ValueError("bootstrap contract mismatch")
            provenance = raw.get("provenance")
            if not isinstance(provenance, dict):
                raise ValueError("provenance missing")
            if provenance.get("input_sha256") != identity["input_sha256"]:
                raise ValueError("input provenance mismatch")
            if provenance.get("configuration_sha256") != identity["configuration_sha256"]:
                raise ValueError("configuration provenance mismatch")
            if provenance.get("source_sha256") != identity["source_sha256"]:
                raise ValueError("source provenance mismatch")
            if provenance.get("model_sha256") != identity["model_sha256"] or provenance.get("preprocessor_sha256") != identity["preprocessor_sha256"]:
                raise ValueError("model provenance mismatch")
            if provenance.get("policy_sha256") != POLICY_SOURCE_HASH:
                raise ValueError("policy provenance mismatch")
            code_hashes = provenance.get("code_sha256")
            if not isinstance(code_hashes, dict):
                raise ValueError("code provenance missing")
            root = Path(__file__).resolve().parents[2]
            if code_hashes.get("builder") != identity["builder_sha256"]:
                raise ValueError("builder provenance mismatch")
            if code_hashes.get("metrics") != sha256_file(root / "pipeline/metrics.py"):
                raise ValueError("metrics provenance mismatch")
            if sha256_file(root / "core/review_policy.py") != provenance["policy_sha256"]:
                raise ValueError("policy source changed")
            marginals = raw.get("adjacent_capacity_marginals")
            if not isinstance(marginals, list) or len(marginals) != 6:
                raise ValueError("marginal contract mismatch")
            for marginal in marginals:
                if not isinstance(marginal, dict):
                    raise ValueError("marginal contract mismatch")
                _artifact_amount(
                    marginal.get("incremental_known_found_positive_amount_dataset_usd"),
                    "incremental known amount",
                )
                _artifact_missing_count(
                    marginal.get("incremental_missing_found_positive_amount_count")
                )
            return json.loads(json.dumps(raw))
        except Exception as exc:
            if isinstance(exc, PolicyLabUnavailable):
                raise
            raise PolicyLabUnavailable("policy lab release unavailable") from exc

    def release(self, release_id: str) -> dict[str, Any]:
        if release_id != RELEASE_ID:
            raise PolicyLabRequestError("release not found")
        return self._load_verified()

    @staticmethod
    def _cell(release: dict[str, Any], ranker_id: str, capacity: str) -> dict[str, Any]:
        if ranker_id not in RANKERS or capacity not in CAPACITIES:
            raise PolicyLabRequestError("unsupported policy lab cell")
        matches = [item for item in release["cells"] if item["ranker_id"] == ranker_id and item["capacity"] == capacity]
        if len(matches) != 1:
            raise PolicyLabUnavailable("policy lab release unavailable")
        return matches[0]

    @staticmethod
    def _break_even(release: dict[str, Any], ranker_id: str, review_cost: Decimal, friction: Decimal) -> list[dict[str, Any]]:
        result = []
        for marginal in release["adjacent_capacity_marginals"]:
            if marginal["ranker_id"] != ranker_id:
                continue
            amount = _artifact_amount(
                marginal["incremental_known_found_positive_amount_dataset_usd"],
                "artifact amount",
            )
            missing = _artifact_missing_count(
                marginal["incremental_missing_found_positive_amount_count"]
            )
            reviews = int(marginal["incremental_reviews"])
            unnecessary = int(marginal["incremental_fp"])
            cost = review_cost * reviews + friction * unnecessary
            if missing:
                state, fraction = "incomplete_amount_coverage", None
            elif amount == 0 and cost == 0:
                state, fraction = "undefined_indifferent", None
            elif amount == 0 and cost > 0:
                state, fraction = "no_finite_break_even", None
            elif cost < 0:
                state, fraction = "already_non_worse_at_zero_percent", Decimal(0)
            elif cost == 0:
                state, fraction = "zero_cost_break_even", Decimal(0)
            else:
                fraction = cost / amount
                state = "impossible_above_100_percent" if fraction > 1 else "calculated"
            result.append({
                "from_capacity": marginal["from_capacity"], "to_capacity": marginal["to_capacity"],
                "incremental_reviews": reviews, "incremental_unnecessary_reviews": unnecessary,
                "incremental_assumed_cost_dataset_usd": _text(cost),
                "amount_coverage": {
                    "status": "incomplete" if missing else "complete",
                    "known_amount_sum_dataset_usd": _text(amount),
                    "missing_count": missing,
                    "missing_amount_treatment": "not_imputed_as_zero",
                },
                "state": state,
                "break_even_prevention_fraction": None if fraction is None else _text(fraction),
            })
        return result

    def simulate(self, *, release_id: str, ranker_id: str, capacity: str,
                 review_cost: Decimal, friction: Decimal, prevention_fraction: Decimal) -> dict[str, Any]:
        if release_id != RELEASE_ID:
            raise PolicyLabRequestError("release not found")
        release = self._load_verified()
        cell = self._cell(release, ranker_id, capacity)
        if review_cost < 0 or friction < 0 or prevention_fraction < 0 or prevention_fraction > 1:
            raise PolicyLabRequestError("scenario assumptions are outside the allowed range")
        coverage = cell["amount_coverage"]
        found = coverage["found_positives"]
        known_amount = _artifact_amount(found["known_amount_sum_dataset_usd"], "known amount")
        reviews = int(cell["reviewed"])
        unnecessary = int(cell["fp"])
        prevented = prevention_fraction * known_amount
        review_term = review_cost * reviews
        friction_term = friction * unnecessary
        estimate = prevented - review_term - friction_term
        missing = int(found["missing_count"])
        return {
            "release_id": release_id, "ranker_id": ranker_id, "capacity": capacity,
            "assumptions": {
                "review_cost": _text(review_cost),
                "false_positive_friction": _text(friction),
                "prevention_fraction": _text(prevention_fraction),
            },
            "measured": {
                "reviewed": reviews, "unnecessary_reviews": unnecessary,
                "found_positive_amount_coverage": {
                    "known_count": int(found["known_count"]),
                    "missing_count": missing,
                    "known_amount_sum_dataset_usd": _text(known_amount),
                },
            },
            "formula_terms": {
                "prevention_fraction_times_known_found_positive_amount_dataset_usd": _text(prevented),
                "review_cost_times_reviews": _text(review_term),
                "false_positive_friction_times_unnecessary_reviews": _text(friction_term),
            },
            "estimated_scenario_value_dataset_usd": _text(estimate),
            "estimate_status": "incomplete_amount_coverage" if missing else "complete",
            "scenario_label": "assumption_based_scenario_estimate",
            "marginal_break_even": self._break_even(release, ranker_id, review_cost, friction),
            "limitations": {
                "scenario_basis": "supplied_assumptions_not_observed_savings",
                "amount_units": "dataset USD",
                "amount_interpretation": "associated_amount_not_loss_or_prevented_loss",
                "missing_amount_treatment": "not_imputed_or_extrapolated",
                "inference_boundary": "published_aggregates_may_enable_inference_no_privacy_guarantee",
            },
        }


ECONOMICS_LIMITATIONS = (
    "Arithmetic on your own assumptions. Not a forecast and not a saving.",
    "No fraud share is filled in from the historical data. Give your own, if you like.",
    "Historical dataset dollars are never converted to rupees or mixed with these figures.",
)


ECONOMICS_LARGEST = 1e12
ECONOMICS_SMALLEST = 1e-6


def _within_bounds(assumptions: dict[str, Any], fraud_share: object | None) -> None:
    """Refuse money values beyond a trillion or tiny but not zero, where floating point gives wrong words.

    The calculation itself is core/review_economics.py, unchanged; this only keeps its input in a sane range.
    """
    def values(value: object) -> list[object]:
        return list(value.values()) if isinstance(value, dict) else [value]

    for value in [*(v for item in assumptions.values() for v in values(item)),
                  *([] if fraud_share is None else values(fraud_share))]:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        if abs(value) > ECONOMICS_LARGEST or 0 < abs(value) < ECONOMICS_SMALLEST:
            raise review_economics.EconomicsRefused("these assumptions are outside the range the calculator handles")


def review_economics_scenario(assumptions: dict[str, Any], fraud_share: object | None) -> dict[str, Any]:
    """FA-19 in the Policy Lab: core/review_economics.py as built, read-only, on the reader's assumptions.

    Raises review_economics.EconomicsRefused with a fixed reason, never a value.
    """
    try:
        result = review_economics.break_even(assumptions, fraud_share)
    except review_economics.EconomicsRefused:
        raise
    except (OverflowError, ValueError, ZeroDivisionError):
        raise review_economics.EconomicsRefused("these assumptions are outside the range the calculator handles") from None
    _within_bounds(assumptions, fraud_share)
    net = result.get("net_per_review")
    numbers = [result.get("break_even_share")] + ([] if net is None else list(dict(net).values()))
    if any(isinstance(v, float) and not math.isfinite(v) for v in numbers if v is not None):
        raise review_economics.EconomicsRefused("these assumptions are outside the range the calculator handles")

    def pair(value: object) -> dict[str, float]:
        if isinstance(value, dict):
            return {"low": float(value["low"]), "high": float(value["high"])}
        return {"low": float(value), "high": float(value)}  # type: ignore[arg-type]

    return {
        "evidence_kind": "assumptions",
        "label": result["label"],
        "scenario_basis": "supplied_assumptions_not_observed_savings",
        "calculation": "core.review_economics.break_even",
        "inputs": [{"name": name, "description": description, **pair(assumptions[name])}
                   for name, description in review_economics.INPUTS.items()],
        "fraud_share": None if fraud_share is None else pair(fraud_share),
        "break_even_share": result["break_even_share"],
        "never_pays_for_some_assumptions": result["never_pays_for_some_assumptions"],
        "sentence": result["sentence"],
        "note": result["note"],
        "net_per_review": None if net is None else dict(net),
        "limitations": list(ECONOMICS_LIMITATIONS),
    }
