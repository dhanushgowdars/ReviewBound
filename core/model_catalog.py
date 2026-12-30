"""The two models ReviewBound knows, A0 and N3, and the check that runs before either loads (B1.3, FA-08).

One fixed table. There is no registry, plugin or setting that adds a model. A caller states the
model it wants and the data source and feature version of its data. All three must match the
table before any model file is opened. Only the historical IEEE-CIS dataset is accepted: merchant,
synthetic and Test Mode data are refused for both models (D-016).

A refusal carries a fixed code and one plain sentence. It never names a path, a hash, a payment
or an amount. N3 is not active: a historical replay asks for A0 only (`pipeline/prepare_replay.py`).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from types import MappingProxyType

HISTORICAL = "ieee-cis-historical"
KNOWN_SOURCES = (HISTORICAL, "merchant", "synthetic", "test_mode")  # Every other source is refused too.
A0_FEATURE_VERSION = "p1-t2-point-in-time"   # api/model_runtime.FEATURE_VERSION; checked by a test.

from core.n3_features import FEATURE_VERSION as N3_FEATURE_VERSION  # noqa: E402

MESSAGES = {
    "unknown_model": "This model is not known. Only A0 and N3 can be loaded.",
    "unsuitable_data_source":
        "No trained model is available for this payment. It has not been trained on this type of data.",
    "feature_version_mismatch": "These inputs were made for a different model. Nothing was scored.",
    "model_files_refused": "The model files did not pass their checks. Nothing was scored.",
    "amount_not_accepted": "Some amounts are not accepted by this model. Nothing was scored.",
}


class ModelRefused(Exception):
    """A fixed code, a fixed sentence and, for amounts, a count. Nothing else."""

    def __init__(self, code: str, count: int | None = None):
        super().__init__(MESSAGES[code] if count is None else f"{MESSAGES[code]} Refused: {count}.")
        self.code, self.message, self.count = code, MESSAGES[code], count


@dataclass(frozen=True)
class ModelEntry:
    name: str
    version: str
    feature_version: str
    data_source: str
    currency_label: str
    amounts: str
    verified_by: str
    reasons: str


CATALOG: Mapping[str, ModelEntry] = MappingProxyType({
    "A0": ModelEntry(
        name="A0", version="lightgbm-4.6.0-626", feature_version=A0_FEATURE_VERSION,
        data_source=HISTORICAL, currency_label="TransactionAmt, as the dataset gives it, with no currency",
        amounts="as A0 accepts today, unchanged",
        verified_by="FrozenModelRuntime: file hashes, selected-policy manifest and source hashes",
        reasons="A0's recorded explanations"),
    "N3": ModelEntry(
        name="N3", version="n3-lightgbm-4.6.0-626", feature_version=N3_FEATURE_VERSION,
        data_source=HISTORICAL, currency_label="TransactionAmt, as the dataset gives it, with no currency",
        amounts="D-023: missing, or finite, not negative and at most six decimals, as source text",
        verified_by="verify_package with approved_n3(): every byte against the approved hashes",
        reasons="none yet: exact N3 reasons are B1.4"),
})


def check_compatibility(model: str, data_source: str, feature_version: str) -> ModelEntry:
    """Refuse a wrong name, source or feature version. Opens no file."""
    entry = CATALOG.get(model) if isinstance(model, str) else None
    if entry is None:
        raise ModelRefused("unknown_model")
    if data_source != entry.data_source:
        raise ModelRefused("unsuitable_data_source")
    if feature_version != entry.feature_version:
        raise ModelRefused("feature_version_mismatch")
    return entry


def unaccepted_n3_amounts(amounts: Iterable[object]) -> int:
    """How many source amounts N3 does not accept (D-023). Uses the research calculator's own check."""
    from experiments.features import _units

    refused = 0
    for amount in amounts:
        try:
            _units(amount)
        except ValueError:
            refused += 1
    return refused
