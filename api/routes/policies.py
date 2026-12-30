from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request

from api.evidence_schemas import EconomicsRequest, EconomicsResponse, PolicyLabComparisonResponse
from api.routes.research_evidence import evidence_service
from api.schemas import PolicyLabReleaseResponse, PolicyLabScenarioRequest, PolicyLabScenarioResponse
from api.services.policy_lab import (
    PolicyLabRequestError, PolicyLabService, PolicyLabUnavailable, review_economics_scenario,
)
from api.services.research_evidence import EvidenceUnavailable
from core.review_economics import EconomicsRefused


MAX_POLICY_BODY_BYTES = 16_384


async def limited_body(request: Request) -> None:
    """The Policy Lab's POST answers read at most 16 KB, like the demo and the decision routes."""
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > MAX_POLICY_BODY_BYTES:
        raise HTTPException(413, "request too large")
    if len(await request.body()) > MAX_POLICY_BODY_BYTES:
        raise HTTPException(413, "request too large")


router = APIRouter()


def _service(request: Request) -> PolicyLabService:
    settings = request.app.state.policy_lab_settings
    if settings is None:
        from api.config import PolicyLabSettings
        settings = PolicyLabSettings.from_environment()
    return PolicyLabService(settings)


@router.get("/evaluations/{release_id}", response_model=PolicyLabReleaseResponse)
def get_evaluation(release_id: str, request: Request):
    try:
        return _service(request).release(release_id)
    except PolicyLabRequestError:
        raise HTTPException(404, "release not found") from None
    except Exception:
        raise HTTPException(503, "policy lab release unavailable") from None


@router.post("/policies/simulate", response_model=PolicyLabScenarioResponse, dependencies=[Depends(limited_body)])
def simulate_policy(body: PolicyLabScenarioRequest, request: Request):
    try:
        return _service(request).simulate(
            release_id=body.release_id, ranker_id=body.ranker_id,
            capacity=body.capacity, review_cost=body.review_cost,
            friction=body.false_positive_friction,
            prevention_fraction=body.prevention_fraction,
        )
    except PolicyLabRequestError as exc:
        if str(exc) == "release not found":
            raise HTTPException(404, "release not found") from None
        raise HTTPException(422, "invalid policy scenario") from None
    except Exception:
        raise HTTPException(503, "policy lab release unavailable") from None


@router.get("/policies/budget-comparison", response_model=PolicyLabComparisonResponse)
def get_budget_comparison(request: Request):
    """FA-27: the chart, D-009's two rankers at its four budgets, from a committed file. No private file."""
    try:
        return evidence_service(request).policy_lab_comparison()
    except EvidenceUnavailable:
        raise HTTPException(503, "policy lab comparison unavailable") from None


@router.post("/policies/review-economics", response_model=EconomicsResponse, dependencies=[Depends(limited_body)])
def review_economics(body: EconomicsRequest):
    """FA-19: break-even as a range from the reader's own cost assumptions. Claims no savings."""
    fraud_share = None if body.fraud_share is None else (
        body.fraud_share.model_dump() if hasattr(body.fraud_share, "model_dump") else body.fraud_share)
    try:
        return review_economics_scenario(body.assumptions.model_dump(), fraud_share)
    except EconomicsRefused as refused:
        raise HTTPException(422, str(refused)) from None
