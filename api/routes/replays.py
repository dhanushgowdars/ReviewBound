from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request

from api.debrief_schemas import DebriefResponse
from api.schemas import (
    AdvanceRequest, CompleteReplayRequest, CompleteReplayResponse, EventPage,
    MissedCasePage, PageLimit, PageOffset, ReplayReference, ReplayResponse,
    RunSummaryResponse,
)
from api.services.case_queries import PlaybackConflict, ReplayNotFound
from api.services.debrief import (
    DebriefNotFound, DebriefNotReady, DebriefService, DebriefUnreconciled,
)
from api.services.period_completion import (
    CompletionConflict, CompletionNotFound, PeriodCompletionService,
)


router = APIRouter()


def _service(request: Request):
    return request.app.state.case_queries


def _completion(request: Request):
    queries = _service(request)
    return PeriodCompletionService(
        queries.dsn, query_observer=queries.query_observer
    )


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


@router.get("/replays/{replay_id}/summary", response_model=RunSummaryResponse)
def run_summary(replay_id: UUID, request: Request):
    try:
        return _service(request).run_summary(replay_id)
    except ReplayNotFound:
        raise HTTPException(404, "replay not found") from None
    except Exception:
        raise HTTPException(500, "request failed") from None


@router.get("/replays/{replay_id}/events", response_model=EventPage)
def replay_events(
    replay_id: UUID,
    request: Request,
    limit: PageLimit = 50,
    offset: PageOffset = 0,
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


@router.post("/replays/{replay_id}/complete", response_model=CompleteReplayResponse)
def complete_replay(replay_id: UUID, body: CompleteReplayRequest, request: Request):
    try:
        return _completion(request).complete(
            replay_id, body.confirm_end_active_review
        )
    except CompletionNotFound:
        raise HTTPException(404, "replay not found") from None
    except CompletionConflict:
        raise HTTPException(409, "replay cannot be completed") from None
    except Exception:
        raise HTTPException(503, "replay completion unavailable") from None


@router.get("/replays/{replay_id}/missed-cases", response_model=MissedCasePage)
def missed_cases(
    replay_id: UUID, request: Request,
    limit: PageLimit = 100, offset: PageOffset = 0,
):
    try:
        return _completion(request).missed_cases(replay_id, limit, offset)
    except CompletionNotFound:
        raise HTTPException(404, "replay not found") from None
    except CompletionConflict:
        raise HTTPException(409, "completed-period review is unavailable") from None
    except Exception:
        raise HTTPException(500, "request failed") from None


@router.get("/replays/{replay_id}/debrief", response_model=DebriefResponse)
def debrief(replay_id: UUID, request: Request):
    """T4 and FA-29: found, unnecessary and missed, with examples and the four budgets.
    Only after completion; before it, nothing is read beyond the run's state. A read that does
    not reconcile with the run's declared and saved counts is refused, never served."""
    queries = _service(request)
    try:
        return DebriefService(queries.dsn, query_observer=queries.query_observer).debrief(replay_id)
    except DebriefNotFound:
        raise HTTPException(404, "replay not found") from None
    except DebriefNotReady:
        raise HTTPException(409, "the debrief opens only after the run is completed") from None
    except DebriefUnreconciled:
        raise HTTPException(503, "debrief unavailable") from None
    except Exception:
        raise HTTPException(500, "request failed") from None
