"""One small, strict loader for A0 and N3 (B1.3). N3 is not active: a historical replay asks for A0 only.

The compatibility check runs first and opens no file. A0 then loads through `FrozenModelRuntime`,
unchanged. N3 loads only through `verify_package` with `approved_n3()`. Both give the same small
interface. Nothing falls back: if the model asked for is refused or fails, nothing is scored.
`pipeline/prepare_replay.py` gets A0 here, so a replay cannot be scored without these checks.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
import math
from pathlib import Path

import numpy as np

from core.model_catalog import ModelEntry, ModelRefused, check_compatibility, unaccepted_n3_amounts

ROOT = Path(__file__).resolve().parents[1]
A0_DIRECTORY = ROOT / "artifacts/p2_t2_lightgbm_full"
N3_DIRECTORY = ROOT / "artifacts/n3_package"


@dataclass(frozen=True)
class LoadedModel:
    """Names, versions, hashes and `score(vectors)`. Nothing else is shared between the two.

    `runtime` is A0's verified runtime, which a replay needs for its provenance and reasons. N3 has none.
    """

    name: str
    version: str
    feature_version: str
    hashes: Mapping[str, str]
    reasons_available: bool
    reasons: str
    _score: Callable[[Sequence[Mapping[str, object]]], np.ndarray] = field(repr=False)
    _amounts: Callable[[Iterable[object]], int] = field(repr=False)
    runtime: object | None = field(default=None, repr=False)

    def check_amounts(self, amounts: Iterable[object]) -> None:
        """Refuse, with a count, source amounts this model does not accept. A0 accepts all, as today."""
        refused = self._amounts(amounts)
        if refused:
            raise ModelRefused("amount_not_accepted", refused)

    def score(self, vectors: Sequence[Mapping[str, object]]) -> np.ndarray:
        return self._score(vectors)


def _a0(entry: ModelEntry, directory: Path, root: Path) -> LoadedModel:
    from api.model_runtime import FrozenModelRuntime

    runtime = FrozenModelRuntime(directory, repository_root=root)
    return LoadedModel(
        entry.name, runtime.model_version, runtime.feature_version,
        {"model": runtime.model_hash, "preprocessor": runtime.preprocessor_hash,
         "features": runtime.feature_hash},
        True, entry.reasons,
        lambda vectors: np.asarray(runtime.score(vectors), dtype=float), lambda amounts: 0, runtime)


def _n3_score(verified):
    def score(vectors):
        # An amount N3 cannot accept is refused before scoring. Decimals are checked on the
        # source text by `check_amounts`, because a number has already lost them.
        refused = sum(1 for vector in vectors if _bad_number(vector.get("TransactionAmt")))
        if refused:
            raise ModelRefused("amount_not_accepted", refused)
        return np.asarray(verified.score(vectors), dtype=float)
    return score


def _bad_number(value: object) -> bool:
    if value is None:
        return False
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return True
    return math.isnan(value) or not math.isfinite(value) or value < 0


def _n3(entry: ModelEntry, directory: Path, root: Path, expected) -> LoadedModel:
    from core import n3_package as pkg

    approved = expected is None
    verified = pkg.verify_package(directory, pkg.approved_n3() if approved else expected, root=root)
    if approved and not verified.approved:
        raise ModelRefused("model_files_refused")
    return LoadedModel(
        entry.name if verified.approved else verified.name, verified.version, entry.feature_version,
        {"manifest": verified.manifest_sha256, "model": verified.model_sha256,
         "codes": verified.encoder_sha256},
        False, entry.reasons, _n3_score(verified), unaccepted_n3_amounts)


def load_model(model: str, *, data_source: str, feature_version: str, a0_directory: Path | None = None,
               n3_directory: Path | None = None, root: Path | None = None,
               synthetic_n3_for_tests=None) -> LoadedModel:
    """Check name, source and feature version, then load exactly that model, or refuse.

    `synthetic_n3_for_tests` is for tests only: a synthetic package expectation. It never
    produces a model named N3 and is refused if it claims to be the approved one.
    """
    entry = check_compatibility(model, data_source, feature_version)
    root = Path(root) if root is not None else ROOT
    if synthetic_n3_for_tests is not None:
        from core.n3_package import APPROVED

        if entry.name != "N3" or synthetic_n3_for_tests.kind == APPROVED:
            raise ModelRefused("model_files_refused")
    try:
        if entry.name == "A0":
            return _a0(entry, Path(a0_directory or A0_DIRECTORY), root)
        return _n3(entry, Path(n3_directory or N3_DIRECTORY), root, synthetic_n3_for_tests)
    except ModelRefused:
        raise
    except (OSError, ValueError, KeyError, RuntimeError) as error:
        raise ModelRefused("model_files_refused") from error
