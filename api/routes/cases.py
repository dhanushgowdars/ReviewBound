from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request

from api.schemas import CasePage, CaseResponse, PageLimit, PageOffset
from api.services.case_queries import PlaybackConflict, ReplayNotFound


router = APIRouter()


def _service(request: Request):
    return request.app.state.case_queries


@router.get("/cases", response_model=CasePage)
def list_cases(
    request: Request,
    replay_id: UUID = Query(...),
    limit: PageLimit = Query(50),
    offset: PageOffset = Query(0),
):
    try:
        return _service(request).list_cases(replay_id, limit, offset).__dict__
    except ReplayNotFound:
        raise HTTPException(404, "replay not found") from None
    except PlaybackConflict:
        raise HTTPException(409, "replay is unavailable") from None
    except Exception:
        raise HTTPException(500, "request failed") from None


@router.get("/cases/{recommendation_id}", response_model=CaseResponse)
def get_case(recommendation_id: UUID, request: Request, replay_id: UUID = Query(...)):
    try:
        return _service(request).get_case(replay_id, recommendation_id)
    except ReplayNotFound:
        raise HTTPException(404, "case not found") from None
    except PlaybackConflict:
        raise HTTPException(409, "replay is unavailable") from None
    except Exception:
        raise HTTPException(500, "request failed") from None
