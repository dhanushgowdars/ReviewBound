"""Hash-verified, inference-only access to the frozen Phase 2 artifacts."""

from __future__ import annotations

from hashlib import sha256
import importlib.metadata
import json
from pathlib import Path
from typing import Mapping, Sequence

import joblib


MODEL_FILE = "lightgbm_selected.joblib"
PREPROCESSOR_FILE = "full_preprocessor.joblib"
MANIFEST_FILE = "training_manifest.json"
MODEL_VERSION = "lightgbm-4.6.0-626"
PREPROCESSOR_VERSION = "p2-t2-full"
FEATURE_VERSION = "p1-t2-point-in-time"


def sha256_file(path: Path) -> str:
    digest = sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class FrozenModelRuntime:
    """Load only after every declared hash and frozen version has passed."""

    def __init__(self, artifact_directory: Path, *, repository_root: Path | None = None):
        directory = Path(artifact_directory)
        manifest_path = directory / MANIFEST_FILE
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        expected = manifest["artifact_files_sha256"]
        model_path = directory / MODEL_FILE
        preprocessor_path = directory / PREPROCESSOR_FILE
        self.model_hash = sha256_file(model_path)
        self.preprocessor_hash = sha256_file(preprocessor_path)
        if self.model_hash != expected[MODEL_FILE]:
            raise ValueError("frozen model artifact hash mismatch")
        if self.preprocessor_hash != expected[PREPROCESSOR_FILE]:
            raise ValueError("frozen preprocessor artifact hash mismatch")
        if manifest["dependencies"].get("lightgbm") != "4.6.0":
            raise ValueError("frozen manifest does not declare LightGBM 4.6.0")
        if importlib.metadata.version("lightgbm") != "4.6.0":
            raise RuntimeError("runtime LightGBM must be 4.6.0")

        root = repository_root or Path(__file__).resolve().parents[1]
        policy_manifest = json.loads(
            (root / "artifacts/p2_t4_selection/run_manifest.json").read_text(encoding="utf-8")
        )
        authoritative_artifacts = policy_manifest["artifact_sha256"]
        if self.model_hash != authoritative_artifacts["lightgbm_selected_626"]:
            raise ValueError("frozen model hash disagrees with the selected-policy manifest")
        if self.preprocessor_hash != authoritative_artifacts["lightgbm_preprocessor"]:
            raise ValueError("frozen preprocessor hash disagrees with the selected-policy manifest")
        for relative in ("core/features.py", "core/review_policy.py", "pipeline/preprocess.py"):
            wanted = policy_manifest["provenance"]["files_sha256"][relative]
            if sha256_file(root / relative) != wanted:
                raise ValueError(f"frozen source hash mismatch: {relative}")

        # Deserialization is deliberately last.
        self.preprocessor = joblib.load(preprocessor_path)
        self.model = joblib.load(model_path)
        iterations = int(self.model.booster_.current_iteration())
        if iterations != 626:
            raise ValueError(f"frozen model has {iterations} iterations, expected 626")
        self.model_version = MODEL_VERSION
        self.preprocessor_version = PREPROCESSOR_VERSION
        self.feature_version = FEATURE_VERSION
        self.feature_hash = policy_manifest["provenance"]["files_sha256"]["core/features.py"]

    def score(self, vectors: Sequence[Mapping[str, object]]) -> list[float]:
        transformed = self.preprocessor.transform(vectors)
        return [float(value) for value in self.model.predict_proba(transformed)[:, 1]]
