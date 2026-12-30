"""Stage 8: reviewer sign-in, sign-out and the guard in front of every merchant route.

Every `/merchant` route except sign-in needs a signed-in reviewer: a session cookie (HttpOnly,
SameSite=Strict, Secure unless turned off for local http). A request that changes something must also
be sent as `application/json`, which a plain cross-site form cannot do. The server never sends a secret
or a password hash to the browser.

TB-9: the guard reads the path the router itself matches (Starlette's `get_route_path`), so a proxy
that mounts the API under a prefix (an ASGI root path) cannot skip it. Every merchant router also
carries `require_reviewer` as a second check, so no handler runs without a signed-in reviewer even
if the guard were ever bypassed.
"""

from __future__ import annotations

import json
import logging
import os

import anyio
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from starlette._utils import get_route_path  # The router's own rule for the path it matches.

from api.config import TestModeSettings
from api.db import is_busy
from api.services.review_desk import DeskRefused
from api.services.reviewer_auth import ABSOLUTE, COOKIE, ReviewerAuthService

LOG = logging.getLogger("reviewbound.reviewer_auth")
router = APIRouter(prefix="/merchant/auth", tags=["reviewer-sign-in"])
NO_STORE = {"Cache-Control": "no-store"}
OPEN = {"/merchant/auth/sign-in", "/merchant/auth/sign-out"}  # Sign-out works even after expiry.
SAFE = {"GET", "HEAD", "OPTIONS"}
MAX_BODY = 2_048


def _error(status: int, code: str, detail: str) -> JSONResponse:
    headers = dict(NO_STORE)
    if status == 503 and code == "busy_try_again":
        headers["Retry-After"] = "2"
    return JSONResponse(status_code=status, content={"detail": detail, "code": code}, headers=headers)


def _service(app) -> ReviewerAuthService | None:
    service = getattr(app.state, "reviewer_auth_service", None)
    if service is None:
        try:
            service = app.state.reviewer_auth_service_factory()
        except (RuntimeError, ValueError):
            return None
        app.state.reviewer_auth_service = service
    return service


def _cookie_secure() -> bool:
    return os.environ.get("REVIEWBOUND_REVIEWER_COOKIE_SECURE", "1") != "0"


def merchant_path(scope) -> str | None:
    """The path the router will match, if it is a merchant path. Under any ASGI root path."""
    path = get_route_path(scope)
    return path if path == "/merchant" or path.startswith("/merchant/") else None


def require_reviewer(request: Request) -> None:
    """Second check on every merchant route: the guard must have named a signed-in reviewer."""
    if getattr(request.state, "reviewer", None) is None:
        raise HTTPException(401, "sign in first", headers=NO_STORE)


def install_reviewer_guard(app) -> None:
    @app.middleware("http")
    async def reviewer_guard(request: Request, call_next):
        path = merchant_path(request.scope)
        if path is None:
            return await call_next(request)
        if request.method not in SAFE:
            kind = request.headers.get("content-type", "").split(";")[0].strip().lower()
            if kind != "application/json":
                return _error(415, "json_required", "send this request as application/json")
        if path in OPEN:
            return await call_next(request)
        service = _service(request.app)
        if service is None:
            return _error(503, "merchant_scope_not_configured", "the merchant desk is not configured")
        try:
            reviewer = await anyio.to_thread.run_sync(service.reviewer_for, request.cookies.get(COOKIE))
        except Exception as error:
            if is_busy(error):
                return _error(503, "busy_try_again", "busy, try again")
            LOG.error("reviewer check failed: %s", type(error).__name__)
            return _error(503, "sign_in_unavailable", "sign-in is unavailable")
        if reviewer is None:
            return _error(401, "sign_in_required", "sign in first")
        request.state.reviewer = reviewer
        return await call_next(request)


async def _body(request: Request):
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > MAX_BODY:
            raise DeskRefused(413, "body_too_large", "request too large")
    try:
        return json.loads(bytes(raw).decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise DeskRefused(422, "invalid_json", "the body is not valid JSON") from None


@router.post("/sign-in")
async def sign_in(request: Request):
    service = _service(request.app)
    if service is None:
        return _error(503, "merchant_scope_not_configured", "the merchant desk is not configured")
    try:
        body = await _body(request)
        result, token = await anyio.to_thread.run_sync(service.sign_in, body)
    except DeskRefused as refused:
        return _error(refused.status, refused.code, refused.detail)
    except Exception as error:
        if is_busy(error):
            return _error(503, "busy_try_again", "busy, try again")
        LOG.error("sign-in failed: %s", type(error).__name__)
        return _error(503, "sign_in_unavailable", "sign-in is unavailable")
    response = JSONResponse(status_code=200, headers=NO_STORE, content=jsonable_encoder(result))
    response.set_cookie(COOKIE, token, max_age=int(ABSOLUTE.total_seconds()), path="/", httponly=True,
                        secure=_cookie_secure(), samesite="strict")
    return response


@router.post("/sign-out")
async def sign_out(request: Request):
    service = _service(request.app)
    if service is not None:
        try:
            await anyio.to_thread.run_sync(service.sign_out, request.cookies.get(COOKIE))
        except Exception as error:
            LOG.error("sign-out failed: %s", type(error).__name__)
            return _error(503, "sign_in_unavailable", "sign-in is unavailable")
    response = JSONResponse(status_code=200, headers=NO_STORE, content={"signed_out": True})
    response.delete_cookie(COOKIE, path="/", httponly=True, secure=_cookie_secure(), samesite="strict")
    return response


@router.get("/me", dependencies=[Depends(require_reviewer)])
async def me(request: Request):
    reviewer = request.state.reviewer
    return JSONResponse(status_code=200, headers=NO_STORE,
                        content={"reviewer": {"username": reviewer.username, "display_name": reviewer.display_name}})


def reviewer_auth_factory(dsn: str | None, settings: TestModeSettings | None):
    def make() -> ReviewerAuthService:
        return ReviewerAuthService(dsn, settings or TestModeSettings.from_environment())
    return make
