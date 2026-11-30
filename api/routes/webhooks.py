"""The single mutation route exposed by the dedicated webhook application."""

from __future__ import annotations

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from api.repositories.test_mode import ReceiptConflict
from api.schemas import WebhookReceiptResponse
from api.services.test_mode import InvalidSignature, InvalidWebhook, ReceiptDeadline


router = APIRouter()


def _service(request: Request):
    service = getattr(request.app.state, "test_mode_service", None)
    if service is None:
        service = request.app.state.test_mode_service_factory()
        request.app.state.test_mode_service = service
    return service


@router.post("/webhooks/razorpay")
async def receive_razorpay_webhook(request: Request):
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > 262_144:
            return JSONResponse(status_code=413, content={"detail": "webhook too large"})
    raw = bytes(body)
    try:
        receipt = _service(request).receive(
            raw,
            request.headers.get("x-razorpay-signature"),
            request.headers.get("x-razorpay-event-id"),
        )
        response = WebhookReceiptResponse(
            receipt_id=receipt.receipt_id,
            event_id=receipt.event_id,
            event_type=receipt.event_type,
            evidence_source=receipt.evidence_source,
            environment=receipt.environment,
            processing_state=receipt.processing_state,
            duplicate_disposition="new" if receipt.created else "exact_duplicate",
            received_at=receipt.received_at,
        )
        return JSONResponse(
            status_code=201 if receipt.created else 200,
            content=response.model_dump(mode="json"),
        )
    except InvalidSignature:
        return JSONResponse(status_code=401, content={"detail": "invalid signature"})
    except InvalidWebhook:
        return JSONResponse(status_code=400, content={"detail": "invalid webhook"})
    except ReceiptConflict:
        return JSONResponse(status_code=409, content={"detail": "event identity conflict"})
    except ReceiptDeadline:
        return JSONResponse(status_code=503, content={"detail": "receipt deadline exceeded"})
    except Exception:
        return JSONResponse(status_code=503, content={"detail": "receipt unavailable"})
