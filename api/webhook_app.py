"""Dedicated Test Mode webhook ASGI application with no product read surface."""

from __future__ import annotations

from fastapi import FastAPI

from api.config import TestModeSettings
from api.routes.webhooks import router
from api.services.test_mode import TestModeService


def create_webhook_app(
    dsn: str | None = None, *, settings: TestModeSettings | None = None
) -> FastAPI:
    application = FastAPI(
        title="ReviewBound Test Mode Receiver",
        version="4.0",
        openapi_url=None,
        docs_url=None,
        redoc_url=None,
    )

    def configured_service() -> TestModeService:
        return TestModeService(dsn, settings or TestModeSettings.from_environment())

    application.state.test_mode_service_factory = configured_service
    if settings is not None:
        application.state.test_mode_service = configured_service()
    application.include_router(router)
    return application


app = create_webhook_app()
