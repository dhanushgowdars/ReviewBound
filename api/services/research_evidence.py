"""Read-only access to the committed research results (FA-01) and the public Policy Lab chart (FA-27).

The files are committed and aggregate, so these answers need no database, no private file and no
model, and they work beside the synthetic demo, labelled historical.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from api.services.policy_lab import EXPECTED_COHORT, EXPECTED_RANKERS
from core import research_evidence
from core.research_evidence import EvidenceUnavailable

__all__ = ["EvidenceUnavailable", "ResearchEvidenceService"]


class ResearchEvidenceService:
    def __init__(self, results_root: Path | None = None):
        # None reads the committed docs/results. The saved examples point it at invented copies.
        self.results_root = results_root

    def evidence(self) -> dict[str, Any]:
        return research_evidence.research_evidence(self.results_root)

    def policy_lab_comparison(self) -> dict[str, Any]:
        return research_evidence.policy_lab_comparison(EXPECTED_COHORT, EXPECTED_RANKERS, self.results_root)
