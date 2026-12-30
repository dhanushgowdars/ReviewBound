"""Stage 5 review desk routes: the live queue, value cutoffs, case locks, decisions, case files and outcomes.

Test Mode integration data only (D-021). The merchant scope is the server's configured Test Mode
account; a request cannot name one. Errors give a fixed code and never repeat a sent value. Nothing
here moves money or calls Razorpay.
"""

from __future__ import annotations

from functools import partial
import json
import logging
import re

import anyio
from fastapi import APIRouter, Depends, Request
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse

from api.config import TestModeSettings
from api.db import is_busy
from api.routes.reviewer_auth import require_reviewer
from api.repositories.merchant_orders import OrderNotFound, PaymentNotFound
from api.services.review_desk import DeskRefused, ReviewDeskService
from core import review_economics
from core.merchant_contract import ORDER_ID

LOG = logging.getLogger("reviewbound.review_desk")
# TB-9: a second check behind the reviewer guard in api/routes/reviewer_auth.py.
router = APIRouter(prefix="/merchant", tags=["review-desk"], dependencies=[Depends(require_reviewer)])
NO_STORE = {"Cache-Control": "no-store"}
MAX_BODY = 8_192
PAYMENT_ID = re.compile(r"[A-Za-z0-9_]{1,255}")


def _error(status: int, code: str, detail: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"detail": detail, "code": code}, headers=NO_STORE)


def _ok(status: int, body: dict) -> JSONResponse:
    return JSONResponse(status_code=status, content=jsonable_encoder(body), headers=NO_STORE)


def _service(request: Request, name: str = "review_desk"):
    state = request.app.state
    service = getattr(state, f"{name}_service", None)
    if service is None:
        try:
            service = getattr(state, f"{name}_service_factory")()
        except (RuntimeError, ValueError):
            return None
        setattr(state, f"{name}_service", service)
    return service


async def _json(request: Request):
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > MAX_BODY:
            raise DeskRefused(413, "body_too_large", "request too large")
    try:
        return json.loads(bytes(body).decode("utf-8"), parse_constant=_refuse_constant)
    except (UnicodeDecodeError, ValueError):
        raise DeskRefused(422, "invalid_json", "the body is not valid JSON") from None


def _refuse_constant(_name: str):
    raise ValueError("NaN and Infinity are not JSON")


def _signed_in(request: Request, body: object, field: str) -> object:
    """Name the signed-in reviewer in the body. A name the client sends is refused, never trusted."""
    if isinstance(body, dict):
        if {"reviewer", "recorded_by"} & set(body):
            raise DeskRefused(422, "reviewer_from_sign_in", "the reviewer is the signed-in account. Leave it out")
        reviewer = getattr(request.state, "reviewer", None)
        if reviewer is None:
            raise DeskRefused(401, "sign_in_required", "sign in first")
        body = {**body, field: reviewer.username}
    return body


async def _run(request: Request, method: str, *args, status: int = 200, read_body: bool = True,
               service_name: str = "review_desk", who: str | None = None):
    service = _service(request, service_name)
    if service is None:
        return _error(503, "merchant_scope_not_configured", "the review desk is not configured")
    try:
        if read_body:
            body = await _json(request)
            args = (*args, _signed_in(request, body, who) if who else body)
        result = await anyio.to_thread.run_sync(partial(getattr(service, method), *args))
    except DeskRefused as refused:
        return _error(refused.status, refused.code, refused.detail)
    except OrderNotFound:
        return _error(404, "order_not_found", "order not found")
    except PaymentNotFound:
        return _error(404, "payment_not_found", "payment not found")
    except Exception as error:
        if is_busy(error):
            response = _error(503, "busy_try_again", "busy, try again")
            response.headers["Retry-After"] = "2"
            return response
        LOG.error("review desk %s failed: %s", method, type(error).__name__)  # The type only, never a value.
        return _error(503, "review_desk_unavailable", "the review desk is unavailable")
    return _ok(status, result)


@router.get("/queue")
async def read_queue(request: Request, minutes: float | None = None):
    if minutes is None:
        return _error(422, "invalid_minutes", "give the minutes available for review")
    return await _run(request, "queue_view", minutes, read_body=False)


@router.put("/value-cutoffs/{currency}")
async def put_cutoffs(currency: str, request: Request):
    return await _run(request, "set_cutoffs", currency)


@router.post("/cases/{order_id}/open")
async def open_case(order_id: str, request: Request):
    if not ORDER_ID.fullmatch(order_id):
        return _error(404, "order_not_found", "order not found")
    return await _run(request, "open_case", order_id, status=201, who="reviewer")


@router.post("/cases/{order_id}/renew")
async def renew_case(order_id: str, request: Request):
    if not ORDER_ID.fullmatch(order_id):
        return _error(404, "order_not_found", "order not found")
    return await _run(request, "renew_case", order_id, who="reviewer")


@router.post("/cases/{order_id}/decisions")
async def decide(order_id: str, request: Request):
    if not ORDER_ID.fullmatch(order_id):
        return _error(404, "order_not_found", "order not found")
    return await _run(request, "decide", order_id, status=201, who="reviewer")


@router.get("/cases/{order_id}/file")
async def case_file(order_id: str, request: Request):
    if not ORDER_ID.fullmatch(order_id):
        return _error(404, "order_not_found", "order not found")
    return await _run(request, "case_file", order_id, read_body=False)


@router.post("/payments/{payment_id}/outcomes")
async def record_outcome(payment_id: str, request: Request):
    return await _run(request, "record_outcome", payment_id, status=201, who="recorded_by")


@router.post("/payments/{payment_id}/refunds")
async def propose_refund(payment_id: str, request: Request):
    if not PAYMENT_ID.fullmatch(payment_id):
        return _error(404, "payment_not_found", "payment not found")
    return await _run(request, "propose", payment_id, status=201, service_name="refund", who="reviewer")


@router.post("/refunds/{intent_id}/confirm")
async def confirm_refund(intent_id: int, request: Request):
    return await _run(request, "confirm", intent_id, service_name="refund", who="reviewer")


@router.get("/refunds/{intent_id}")
async def read_refund(intent_id: int, request: Request):
    return await _run(request, "read", intent_id, read_body=False, service_name="refund")


@router.post("/economics/break-even")
async def economics(request: Request):
    try:
        body = await _json(request)
        if not isinstance(body, dict) or set(body) - {"assumptions", "fraud_share"}:
            raise DeskRefused(422, "invalid_body", "give assumptions and, if you like, fraud_share")
        result = review_economics.break_even(body.get("assumptions") or {}, body.get("fraud_share"))
    except DeskRefused as refused:
        return _error(refused.status, refused.code, refused.detail)
    except review_economics.EconomicsRefused as refused:
        return _error(422, "invalid_assumptions", str(refused))
    return _ok(200, result)


def review_desk_factory(dsn: str | None, settings: TestModeSettings | None):
    return lambda: ReviewDeskService(dsn, settings or TestModeSettings.from_environment())


def refund_factory(dsn: str | None, settings: TestModeSettings | None):
    from api.services.refunds import RefundService

    return lambda: RefundService(dsn, settings or TestModeSettings.from_environment())
