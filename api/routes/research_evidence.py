"""FA-01: the research evidence, from committed result files only. No database and no private file."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from api.evidence_schemas import ResearchEvidenceResponse
from api.services.research_evidence import EvidenceUnavailable, ResearchEvidenceService


router = APIRouter()


def evidence_service(request: Request) -> ResearchEvidenceService:
    return ResearchEvidenceService(getattr(request.app.state, "research_results_root", None))


# Included before the Policy Lab router, so this fixed path is matched before /evaluations/{release_id}.
@router.get("/evaluations/research-evidence", response_model=ResearchEvidenceResponse)
def get_research_evidence(request: Request):
    try:
        return evidence_service(request).evidence()
    except EvidenceUnavailable:
        raise HTTPException(503, "research evidence unavailable") from None
