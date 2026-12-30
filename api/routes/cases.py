from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from starlette.concurrency import run_in_threadpool

from api.schemas import (
    MAX_DECISION_BODY_BYTES, MAX_IDEMPOTENCY_KEY, CasePage, CaseResponse, DecisionRequest,
    DecisionResponse, InvestigationResponse, NextCaseResponse, PageLimit, PageOffset,
    RevealedOutcomeResponse, RevealRequest, RevealResponse, WorkflowStateResponse,
)
from api.services.case_queries import PlaybackConflict, ReplayNotFound
from api.services.case_workflow import CaseWorkflow, MutationConflict, MutationNotFound
from api.services.investigation import InvestigationService


router = APIRouter()


def _service(request: Request):
    return request.app.state.case_queries


def _workflow(request: Request):
    existing = getattr(request.app.state, "case_workflow", None)
    if existing is not None:
        return existing
    query_service = _service(request)
    workflow = CaseWorkflow(
        query_service.dsn, query_observer=query_service.query_observer
    )
    request.app.state.case_workflow = workflow
    return workflow


def _investigations(request: Request) -> InvestigationService:
    existing = getattr(request.app.state, "investigations", None)
    if existing is None:
        query_service = _service(request)
        existing = InvestigationService(query_service, query_observer=query_service.query_observer)
        request.app.state.investigations = existing
    return existing


async def _limited_body(request: Request) -> None:
    """Refuse a decision or reveal body over 16 KB, as the demo does, before anything is saved."""
    length = request.headers.get("content-length", "")
    if length.isdigit() and int(length) > MAX_DECISION_BODY_BYTES:
        raise HTTPException(413, "request too large")
    if len(await request.body()) > MAX_DECISION_BODY_BYTES:
        raise HTTPException(413, "request too large")


def _idempotency_key(value: str | None) -> str:
    if value is None or not value.strip():
        raise HTTPException(422, "Idempotency-Key is required")
    return value.strip()


@router.get("/cases", response_model=CasePage)
def list_cases(
    request: Request,
    replay_id: UUID = Query(...),
    limit: PageLimit = 50,
    offset: PageOffset = 0,
):
    try:
        return _service(request).list_cases(replay_id, limit, offset).__dict__
    except ReplayNotFound:
        raise HTTPException(404, "replay not found") from None
    except PlaybackConflict:
        raise HTTPException(409, "replay is unavailable") from None
    except Exception:
        raise HTTPException(500, "request failed") from None


@router.get("/cases/next-undecided", response_model=NextCaseResponse)
def next_undecided(request: Request, replay_id: UUID = Query(...), after: UUID | None = Query(None)):
    """T3b: the next released case with no decision, across pages, in queue order."""
    try:
        return _investigations(request).next_undecided(replay_id, after)
    except ReplayNotFound:
        raise HTTPException(404, "replay not found") from None
    except PlaybackConflict:
        raise HTTPException(409, "replay is unavailable") from None
    except Exception:
        raise HTTPException(500, "request failed") from None


@router.get("/cases/{recommendation_id}/investigation", response_model=InvestigationResponse)
def get_investigation(recommendation_id: UUID, request: Request, replay_id: UUID = Query(...)):
    """FA-14, T3a: reasons, behaviour, checks and the evidence brief for one released case."""
    try:
        return _investigations(request).investigation(replay_id, recommendation_id)
    except ReplayNotFound:
        raise HTTPException(404, "case not found") from None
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


@router.get(
    "/cases/{recommendation_id}/workflow-state",
    response_model=WorkflowStateResponse,
)
def get_workflow_state(
    recommendation_id: UUID, request: Request, replay_id: UUID = Query(...),
):
    try:
        return _workflow(request).workflow_state(replay_id, recommendation_id)
    except MutationNotFound:
        raise HTTPException(404, "case workflow not found") from None
    except MutationConflict:
        raise HTTPException(409, "case workflow unavailable") from None
    except Exception:
        raise HTTPException(500, "request failed") from None


@router.get(
    "/cases/{recommendation_id}/revealed-outcome",
    response_model=RevealedOutcomeResponse,
)
def get_revealed_outcome(
    recommendation_id: UUID, request: Request, replay_id: UUID = Query(...),
):
    try:
        return _workflow(request).revealed_outcome(replay_id, recommendation_id)
    except MutationNotFound:
        raise HTTPException(404, "case workflow not found") from None
    except MutationConflict:
        raise HTTPException(409, "revealed outcome unavailable") from None
    except Exception:
        raise HTTPException(500, "request failed") from None


@router.post("/cases/{recommendation_id}/decisions", response_model=DecisionResponse,
             dependencies=[Depends(_limited_body)])
async def save_decision(
    recommendation_id: UUID,
    body: DecisionRequest,
    request: Request,
    idempotency_key: str | None = Header(None, alias="Idempotency-Key",
                                         max_length=MAX_IDEMPOTENCY_KEY),
):
    key = _idempotency_key(idempotency_key)
    request_body = await request.body()
    try:
        return await run_in_threadpool(
            _workflow(request).decide,
            body.replay_id, recommendation_id, body.action, body.reason, key,
            request_body,
        )
    except MutationNotFound:
        raise HTTPException(404, "case not found") from None
    except MutationConflict:
        raise HTTPException(409, "decision conflict") from None
    except Exception:
        raise HTTPException(503, "decision unavailable") from None


@router.post(
    "/cases/{recommendation_id}/reveal",
    response_model=RevealResponse,
    dependencies=[Depends(_limited_body)],
)
async def reveal_outcome(
    recommendation_id: UUID,
    body: RevealRequest,
    request: Request,
    idempotency_key: str | None = Header(None, alias="Idempotency-Key",
                                         max_length=MAX_IDEMPOTENCY_KEY),
):
    key = _idempotency_key(idempotency_key)
    request_body = await request.body()
    try:
        return await run_in_threadpool(
            _workflow(request).reveal,
            body.replay_id, recommendation_id, key, request_body,
        )
    except MutationNotFound:
        raise HTTPException(404, "case not found") from None
    except MutationConflict:
        raise HTTPException(409, "reveal conflict") from None
    except Exception:
        raise HTTPException(503, "reveal unavailable") from None
