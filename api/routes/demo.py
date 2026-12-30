"""Routes for the synthetic demo. Every one checks the visitor before touching a run."""

from __future__ import annotations

import json
from typing import Annotated
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, Request, Response

from api.debrief_schemas import DemoDebriefResponse
from api.demo_schemas import (
    DemoDecisionRequest, DemoMissedCasePage, DemoOutcome, DemoProblem, DemoRun, DemoSession,
    EmptyRequest, StartAgainRequest,
)
from api.schemas import (
    CasePage, CaseResponse, CompleteReplayRequest, DecisionResponse, InvestigationResponse,
    NextCaseResponse, PageLimit, PageOffset, WorkflowStateResponse,
)
from api.services.demo_sessions import DemoError, DemoSessionService, Visitor, demo_errors


MAX_BODY_BYTES = 16_384
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}


def demo_service(request: Request, response: Response) -> DemoSessionService:
    """Checks that apply to every demo request, before any session is looked up."""
    response.headers["Cache-Control"] = "no-store"
    service = request.app.state.demo_sessions
    if service is None:
        raise DemoError("demo_unavailable")
    settings, host = service.settings, request.headers.get("host", "")
    if not settings.cookie_secure and urlsplit(f"//{host}").hostname not in LOCAL_HOSTS:
        raise DemoError("demo_unavailable")  # Plain-HTTP cookies are for local work only.
    if request.method != "GET":
        origin = request.headers.get("origin", "")
        same_site = urlsplit(origin).scheme in {"http", "https"} and urlsplit(origin).netloc == host
        if not same_site and origin not in settings.allowed_origins:
            raise DemoError("wrong_origin")
        length = request.headers.get("content-length", "")
        if not length.isdigit():
            raise DemoError("length_required")
        if int(length) > MAX_BODY_BYTES:
            raise DemoError("too_large")
    return service


Service = Annotated[DemoSessionService, Depends(demo_service)]


def cookie_name(service: DemoSessionService) -> str:
    # Browsers accept a __Host- cookie only when it is Secure, host-only and site-wide.
    return "__Host-reviewbound_demo" if service.settings.cookie_secure else "reviewbound_demo"


def session_token(request: Request, service: Service) -> str | None:
    return request.cookies.get(cookie_name(service))


Token = Annotated[str | None, Depends(session_token)]


def current_visitor(service: Service, token: Token) -> Visitor:
    with demo_errors():
        return service.visitor(token)


CurrentVisitor = Annotated[Visitor, Depends(current_visitor)]


def owned_run(replay_id: UUID, service: Service, visitor: CurrentVisitor) -> UUID:
    with demo_errors():
        service.require_run(visitor, replay_id)
    return replay_id


OwnedRun = Annotated[UUID, Depends(owned_run)]
IdempotencyKey = Annotated[str, Header(alias="Idempotency-Key", min_length=1, max_length=200)]
StartKey = Annotated[str, Header(alias="Start-Key", pattern=r"^[A-Za-z0-9_-]{32,128}$")]
router = APIRouter(prefix="/demo", tags=["Synthetic demo"], responses={
    status: {"model": DemoProblem} for status in (401, 403, 404, 409, 411, 413, 429, 503)})


def _address(request: Request) -> str | None:
    """The direct connection's address, for TB-1. X-Forwarded-For is not trusted (DEMO_API.md)."""
    return request.client.host if request.client else None


def _outcome(value: dict) -> dict:
    """Rename the stored field, so an invented answer is never called historical."""
    result = {k: v for k, v in value.items() if k not in {
        "historical_outcome", "evidence_source", "context", "release_context",
        "risk_score_interpretation"}}
    return {**result, "synthetic_outcome": value["historical_outcome"]}


def _body(value: DemoDecisionRequest | EmptyRequest) -> bytes:
    return json.dumps(value.model_dump(), sort_keys=True).encode()


@router.get("/session", response_model=DemoSession)
def read_session(service: Service, token: Token):
    with demo_errors():
        return service.session(token)


@router.post("/start", response_model=DemoSession)
def start(body: EmptyRequest, start_key: StartKey, service: Service, token: Token,
          response: Response, request: Request):
    with demo_errors():
        visitor, issued = service.start(token, start_key, _address(request))
        view = service.view(visitor)
    if issued:
        response.set_cookie(
            cookie_name(service), issued, max_age=service.settings.session_seconds, path="/",
            secure=service.settings.cookie_secure, httponly=True, samesite="strict")
    return view


@router.post("/start-again", response_model=DemoSession)
def start_again(body: StartAgainRequest, service: Service, visitor: CurrentVisitor, request: Request):
    with demo_errors():
        service.start_again(visitor, body.after_replay_id, body.confirm_new_run, _address(request))
        return service.view(visitor)


@router.get("/runs/{replay_id}", response_model=DemoRun)
def read_run(replay_id: UUID, service: Service, visitor: CurrentVisitor):
    with demo_errors():
        return service.run(visitor, replay_id)


@router.get("/runs/{replay_id}/cases", response_model=CasePage)
def list_cases(run: OwnedRun, service: Service, limit: PageLimit = 50,
               offset: PageOffset = 0):
    with demo_errors():
        return service.cases.list_cases(run, limit, offset).__dict__


@router.get("/runs/{replay_id}/next-case", response_model=NextCaseResponse)
def next_case(run: OwnedRun, service: Service, after: UUID | None = Query(None)):
    """T3b for the demo: the next case with no decision, in queue order."""
    with demo_errors():
        return service.investigations.next_undecided(run, after)


@router.get("/runs/{replay_id}/cases/{recommendation_id}/investigation",
            response_model=InvestigationResponse)
def read_investigation(run: OwnedRun, recommendation_id: UUID, service: Service):
    """FA-14 for the demo: reasons, behaviour, checks and the brief. Never an outcome."""
    with demo_errors():
        return service.investigations.investigation(run, recommendation_id)


@router.get("/runs/{replay_id}/cases/{recommendation_id}", response_model=CaseResponse)
def read_case(run: OwnedRun, recommendation_id: UUID, service: Service):
    with demo_errors():
        return service.cases.get_case(run, recommendation_id)


@router.get("/runs/{replay_id}/cases/{recommendation_id}/workflow-state",
            response_model=WorkflowStateResponse)
def read_workflow_state(run: OwnedRun, recommendation_id: UUID, service: Service):
    with demo_errors():
        return service.workflow.workflow_state(run, recommendation_id)


@router.post("/runs/{replay_id}/cases/{recommendation_id}/decisions",
             response_model=DecisionResponse)
def save_decision(run: OwnedRun, recommendation_id: UUID, body: DemoDecisionRequest,
                  key: IdempotencyKey, service: Service):
    with demo_errors():
        return service.workflow.decide(
            run, recommendation_id, body.action, body.reason, key, _body(body))


@router.post("/runs/{replay_id}/cases/{recommendation_id}/reveal", response_model=DemoOutcome)
def reveal(run: OwnedRun, recommendation_id: UUID, body: EmptyRequest, key: IdempotencyKey,
           service: Service):
    with demo_errors():
        return _outcome(service.workflow.reveal(run, recommendation_id, key, _body(body)))


@router.get("/runs/{replay_id}/cases/{recommendation_id}/revealed-outcome",
            response_model=DemoOutcome)
def read_outcome(run: OwnedRun, recommendation_id: UUID, service: Service):
    with demo_errors():
        return _outcome(service.workflow.revealed_outcome(run, recommendation_id))


@router.post("/runs/{replay_id}/complete", response_model=DemoRun)
def complete(run: OwnedRun, body: CompleteReplayRequest, service: Service,
             visitor: CurrentVisitor):
    with demo_errors():
        return service.complete(visitor, run, body.confirm_end_active_review)


@router.get("/runs/{replay_id}/missed-cases", response_model=DemoMissedCasePage)
def missed_cases(run: OwnedRun, service: Service, limit: PageLimit = 100,
                 offset: PageOffset = 0):
    with demo_errors():
        page = service.completion.missed_cases(run, limit, offset)
        return {**page, "items": [_outcome(item) for item in page["items"]]}


@router.get("/runs/{replay_id}/debrief", response_model=DemoDebriefResponse)
def debrief(run: OwnedRun, service: Service):
    """T4 for the demo: invented positives found, reviews not needed and positives missed, with
    examples and the four budgets. Only after completion, and only for the run's own visitor."""
    with demo_errors():
        return service.debrief(run)
