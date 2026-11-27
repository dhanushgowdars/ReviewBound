from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request

from api.schemas import (
    AdvanceRequest, EventPage, PageLimit, PageOffset, ReplayReference, ReplayResponse,
)
from api.services.case_queries import PlaybackConflict, ReplayNotFound


router = APIRouter()


def _service(request: Request):
    return request.app.state.case_queries


@router.post("/replays", response_model=ReplayResponse)
def reference_replay(body: ReplayReference, request: Request):
    try:
        return _service(request).get_replay(body.replay_id)
    except ReplayNotFound:
        raise HTTPException(404, "replay not found") from None
    except PlaybackConflict:
        raise HTTPException(409, "replay is unavailable") from None
    except Exception:
        raise HTTPException(500, "request failed") from None


@router.get("/replays/{replay_id}/events", response_model=EventPage)
def replay_events(
    replay_id: UUID,
    request: Request,
    limit: PageLimit = Query(50),
    offset: PageOffset = Query(0),
):
    try:
        page = _service(request).list_events(replay_id, limit, offset)
        return page.__dict__
    except ReplayNotFound:
        raise HTTPException(404, "replay not found") from None
    except PlaybackConflict:
        raise HTTPException(409, "replay is unavailable") from None
    except Exception:
        raise HTTPException(500, "request failed") from None


@router.post("/replays/{replay_id}/advance", response_model=ReplayResponse)
def advance_replay(replay_id: UUID, body: AdvanceRequest, request: Request):
    try:
        return _service(request).advance(
            replay_id, body.expected_cursor, body.target_cursor
        )
    except ReplayNotFound:
        raise HTTPException(404, "replay not found") from None
    except PlaybackConflict:
        raise HTTPException(409, "playback advancement conflict") from None
    except Exception:
        raise HTTPException(503, "playback advancement unavailable") from None
