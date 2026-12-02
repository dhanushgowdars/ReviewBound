"""ReviewBound FastAPI application factory."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from api.routes.cases import router as cases_router
from api.routes.replays import router as replays_router
from api.routes.webhooks import evidence_router
from api.config import PolicyLabSettings, TestModeSettings
from api.services.case_queries import CaseQueryService
from api.services.test_mode import TestModeService
from api.routes.policies import router as policies_router


def create_app(
    dsn: str | None = None,
    *,
    query_observer: Callable[[str], None] | None = None,
    advancement_hook: Callable[[str], None] | None = None,
    test_mode_settings: TestModeSettings | None = None,
    policy_lab_settings: PolicyLabSettings | None = None,
) -> FastAPI:
    application = FastAPI(title="ReviewBound", version="3.0")
    application.state.case_queries = CaseQueryService(
        dsn, query_observer=query_observer, advancement_hook=advancement_hook
    )
    application.state.test_mode_service_factory = lambda: TestModeService(
        dsn, test_mode_settings or TestModeSettings.from_environment()
    )
    application.state.policy_lab_settings = policy_lab_settings

    @application.exception_handler(RequestValidationError)
    async def request_validation_error(_request: Request, _error: RequestValidationError):
        return JSONResponse(status_code=422, content={"detail": "request validation failed"})

    @application.exception_handler(Exception)
    async def internal_error(_request: Request, _error: Exception):
        return JSONResponse(status_code=500, content={"detail": "request failed"})

    application.include_router(replays_router)
    application.include_router(cases_router)
    application.include_router(evidence_router)
    application.include_router(policies_router)
    return application


app = create_app()
