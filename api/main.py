"""ReviewBound FastAPI application factory."""

from __future__ import annotations

from collections.abc import Callable
import os

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from psycopg.conninfo import conninfo_to_dict
from starlette._utils import get_route_path  # The router's own rule for the path it matches.
from starlette.exceptions import HTTPException as StarletteHTTPException

from api.db import connect
from api.routes.cases import router as cases_router
from api.routes.demo import router as demo_router
from api.routes.merchant import merchant_factory, router as merchant_router
from api.routes.replays import router as replays_router
from api.routes.review_desk import refund_factory, review_desk_factory, router as review_desk_router
from api.routes.reviewer_auth import install_reviewer_guard, reviewer_auth_factory, router as reviewer_auth_router
from api.routes.webhooks import evidence_router
from api.config import DemoSettings, PolicyLabSettings, TestModeSettings
from api.services.case_queries import CaseQueryService
from api.services.demo_sessions import DemoError, DemoSessionService
from api.services.test_mode import TestModeService
from api.routes.policies import router as policies_router
from api.routes.research_evidence import router as research_evidence_router


def historical_only(request: Request) -> None:
    """Hide every run when the main database holds demo runs. Demo runs need their own routes.

    A database holds one source for life, so one answer is enough.
    """
    state = request.app.state
    if getattr(state, "main_is_synthetic", None) is None:
        try:
            with connect(state.case_queries.dsn) as connection:
                row = connection.execute(
                    "SELECT replay_kind='synthetic_demo' FROM replay_runs LIMIT 1").fetchone()
        except Exception:
            # TB-3: without its own answer the guard cannot know, so no run route answers.
            # Nothing is remembered, so the next request checks again.
            raise HTTPException(503, "historical runs are unavailable") from None
        state.main_is_synthetic = row[0] if row else None
    if state.main_is_synthetic:
        raise HTTPException(404, "replay not found")


def serves_synthetic_demo_only(dsn: str | None, demo: DemoSettings | None) -> bool:
    """True when the main database is the demo database, as `scripts/local_app.py demo` sets it
    up and as a hosted demo would be (docs/DEMO_API.md). Read from settings, never the database.

    A main database that is missing or cannot be read counts as the demo's: the safe answer.
    """
    if demo is None:
        return False
    main = dsn or os.environ.get("REVIEWBOUND_DATABASE_URL")
    try:
        main_name = conninfo_to_dict(main).get("dbname") if main else None
        demo_name = conninfo_to_dict(demo.url).get("dbname")
    except Exception:
        return True
    return main_name is None or main_name in {demo_name, demo.expected_database}


def install_synthetic_demo_isolation(application: FastAPI, routers) -> None:
    """TB-9, TB-10, TB-11: on the synthetic demo only these routers answer. Every other route,
    the merchant desk, reviewer sign-in, Test Mode, historical runs and the documentation pages,
    answers the same 404 as a missing route before anything reads a database. The path is the one
    the router matches, so an ASGI root path changes nothing.
    """
    patterns = tuple(route.path_regex for router in routers for route in router.routes)

    @application.middleware("http")
    async def synthetic_demo_only(request: Request, call_next):
        path = get_route_path(request.scope)
        if not any(pattern.match(path) for pattern in patterns):
            return JSONResponse(status_code=404, content={"detail": "Not Found"})
        return await call_next(request)


def create_app(
    dsn: str | None = None,
    *,
    query_observer: Callable[[str], None] | None = None,
    advancement_hook: Callable[[str], None] | None = None,
    test_mode_settings: TestModeSettings | None = None,
    policy_lab_settings: PolicyLabSettings | None = None,
    demo_settings: DemoSettings | None = None,
) -> FastAPI:
    application = FastAPI(title="ReviewBound", version="3.0")
    application.state.case_queries = CaseQueryService(
        dsn, query_observer=query_observer, advancement_hook=advancement_hook
    )
    application.state.test_mode_service_factory = lambda: TestModeService(
        dsn, test_mode_settings or TestModeSettings.from_environment()
    )
    application.state.merchant_order_service_factory = merchant_factory(dsn, test_mode_settings)
    application.state.review_desk_service_factory = review_desk_factory(dsn, test_mode_settings)
    application.state.refund_service_factory = refund_factory(dsn, test_mode_settings)
    application.state.reviewer_auth_service_factory = reviewer_auth_factory(dsn, test_mode_settings)
    install_reviewer_guard(application)
    application.state.policy_lab_settings = policy_lab_settings
    demo = demo_settings or DemoSettings.from_environment()
    application.state.demo_sessions = DemoSessionService(demo) if demo else None

    def demo_headers(request: Request) -> dict[str, str] | None:
        # docs/DEMO_API.md: every demo response has Cache-Control: no-store, the framework's own included.
        path = get_route_path(request.scope)
        return {"Cache-Control": "no-store"} if path == "/demo" or path.startswith("/demo/") else None

    @application.exception_handler(RequestValidationError)
    async def request_validation_error(request: Request, _error: RequestValidationError):
        return JSONResponse(status_code=422, headers=demo_headers(request),
                            content={"detail": "request validation failed"})

    @application.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, error: StarletteHTTPException):
        response = await http_exception_handler(request, error)
        if demo_headers(request):
            response.headers["Cache-Control"] = "no-store"
        return response

    @application.exception_handler(DemoError)
    async def demo_error(_request: Request, error: DemoError):
        headers = {"Cache-Control": "no-store"}
        if error.status == 429:
            headers["Retry-After"] = "60"
        return JSONResponse(status_code=error.status, headers=headers,
                            content={"detail": error.message, "code": error.code})

    @application.exception_handler(Exception)
    async def internal_error(request: Request, _error: Exception):
        return JSONResponse(status_code=500, headers=demo_headers(request), content={"detail": "request failed"})

    historical = [Depends(historical_only)]
    application.include_router(replays_router, dependencies=historical)
    application.include_router(cases_router, dependencies=historical)
    application.include_router(demo_router)
    application.include_router(evidence_router)
    # Committed historical results only: no database, so no historical_only guard (journey B5).
    application.include_router(research_evidence_router)
    application.include_router(policies_router)
    application.include_router(merchant_router)
    application.include_router(review_desk_router)
    application.include_router(reviewer_auth_router)
    if serves_synthetic_demo_only(dsn, demo):
        # Added last, so it runs first, before the reviewer guard.
        install_synthetic_demo_isolation(
            application, (demo_router, policies_router, research_evidence_router))
    return application


app = create_app()
