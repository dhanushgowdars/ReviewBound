from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from api.schemas import PolicyLabScenarioRequest, PolicyLabScenarioResponse
from api.services.policy_lab import PolicyLabRequestError, PolicyLabService, PolicyLabUnavailable


router = APIRouter()


def _service(request: Request) -> PolicyLabService:
    settings = request.app.state.policy_lab_settings
    if settings is None:
        from api.config import PolicyLabSettings
        settings = PolicyLabSettings.from_environment()
    return PolicyLabService(settings)


@router.get("/evaluations/{release_id}")
def get_evaluation(release_id: str, request: Request):
    try:
        return _service(request).release(release_id)
    except PolicyLabRequestError:
        raise HTTPException(404, "release not found") from None
    except Exception:
        raise HTTPException(503, "policy lab release unavailable") from None


@router.post("/policies/simulate", response_model=PolicyLabScenarioResponse)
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
