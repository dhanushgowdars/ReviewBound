"""Merchant order intake and views. Test Mode integration data only (D-021).

The merchant scope is the server's configured Test Mode account. A request cannot name one, and
an order body with any field the contract does not list is refused. Errors give a fixed code and,
for a contract error, the field path. They never repeat a sent value.
"""

from __future__ import annotations

from functools import partial
import json
import logging
import re

import anyio
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse

from api.config import TestModeSettings
from api.db import is_busy
from api.routes.reviewer_auth import require_reviewer
from api.merchant_schemas import MerchantError, OrderRegistration, OrderView, PaymentView
from api.repositories.merchant_orders import OrderNotFound, OrderVersionConflict, PaymentNotFound
from api.services.merchant_orders import MerchantOrderService
from core.merchant_contract import MAX_BODY_BYTES, ORDER_ID, ContractError

LOG = logging.getLogger("reviewbound.merchant")
# TB-9: a second check behind the reviewer guard in api/routes/reviewer_auth.py.
router = APIRouter(prefix="/merchant", tags=["merchant-orders"], dependencies=[Depends(require_reviewer)])
PAYMENT_ID = re.compile(r"[A-Za-z0-9_]{1,255}")
NO_STORE = {"Cache-Control": "no-store"}


def _error(status: int, detail: str, code: str, field: str | None = None) -> JSONResponse:
    body = MerchantError(detail=detail, code=code, field=field).model_dump(exclude_none=True)
    return JSONResponse(status_code=status, content=body, headers=NO_STORE)



def _unavailable(error: Exception, detail: str, code: str) -> JSONResponse:
    """A database limit was reached (503 busy, try again), or something unexpected (503, logged)."""
    if is_busy(error):
        response = _error(503, "busy, try again", "busy_try_again")
        response.headers["Retry-After"] = "2"
        return response
    LOG.error("merchant route failed: %s", type(error).__name__)  # The type only, never a value.
    return _error(503, detail, code)

def _service(request: Request) -> MerchantOrderService | None:
    state = request.app.state
    service = getattr(state, "merchant_order_service", None)
    if service is None:
        try:
            service = state.merchant_order_service_factory()
        except (RuntimeError, ValueError):
            return None  # Not configured: no merchant scope, so nothing is read or written.
        state.merchant_order_service = service
    return service


def _ok(status: int, model) -> JSONResponse:
    return JSONResponse(status_code=status, content=model.model_dump(mode="json"), headers=NO_STORE)


@router.post("/orders", response_model=OrderRegistration, responses={201: {"model": OrderRegistration}})
async def register_order(request: Request):
    service = _service(request)
    if service is None:
        return _error(503, "merchant orders are not configured", "merchant_scope_not_configured")
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > MAX_BODY_BYTES:
            return _error(413, "order too large", "order_too_large")
    try:
        parsed = json.loads(bytes(body).decode("utf-8"), parse_constant=_refuse_constant)
    except (UnicodeDecodeError, ValueError):
        return _error(422, "order is not valid JSON", "invalid_json")
    try:
        saved = await anyio.to_thread.run_sync(service.register, parsed)
    except ContractError as error:
        return _error(422, "order does not follow the contract", error.code, error.field)
    except OrderVersionConflict:
        return _error(409, "another version of this order has the same updated_at", "order_version_conflict")
    except Exception as error:
        return _unavailable(error, "orders unavailable", "orders_unavailable")
    status = 201 if saved["disposition"] in ("registered", "version_added", "late_version") else 200
    return _ok(status, OrderRegistration(**saved))


def _refuse_constant(_name: str):
    raise ValueError("NaN and Infinity are not JSON")


@router.get("/orders/{order_id}", response_model=OrderView)
async def read_order(order_id: str, request: Request):
    if not ORDER_ID.fullmatch(order_id):
        return _error(404, "order not found", "order_not_found")
    service = _service(request)
    if service is None:
        return _error(503, "merchant orders are not configured", "merchant_scope_not_configured")
    try:
        view = await anyio.to_thread.run_sync(partial(service.order_view, order_id))
    except OrderNotFound:
        return _error(404, "order not found", "order_not_found")
    except Exception as error:
        return _unavailable(error, "orders unavailable", "orders_unavailable")
    return _ok(200, OrderView(**view))


@router.get("/payments/{payment_id}", response_model=PaymentView)
async def read_payment(payment_id: str, request: Request):
    if not PAYMENT_ID.fullmatch(payment_id):
        return _error(404, "payment not found", "payment_not_found")
    service = _service(request)
    if service is None:
        return _error(503, "merchant orders are not configured", "merchant_scope_not_configured")
    try:
        view = await anyio.to_thread.run_sync(partial(service.payment_view, payment_id))
    except PaymentNotFound:
        return _error(404, "payment not found", "payment_not_found")
    except Exception as error:
        return _unavailable(error, "orders unavailable", "orders_unavailable")
    return _ok(200, PaymentView(**view))


def merchant_factory(dsn: str | None, settings: TestModeSettings | None):
    return lambda: MerchantOrderService(dsn, settings or TestModeSettings.from_environment())
