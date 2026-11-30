"""The single mutation route exposed by the dedicated webhook application."""

from __future__ import annotations

import asyncio
from functools import partial
from time import monotonic
from uuid import UUID

import anyio
from fastapi import APIRouter, Header, Query, Request
from fastapi.responses import JSONResponse

from api.repositories.test_mode import EvidenceNotFound, NoteConflict, ReceiptConflict
from api.schemas import (
    TestModeEvidenceDetail, TestModeEvidencePage, TestModeNoteReceipt,
    TestModeNoteRequest, WebhookReceiptResponse,
)
from api.services.test_mode import InvalidSignature, InvalidWebhook, ReceiptDeadline


router = APIRouter()
evidence_router = APIRouter(prefix="/test-mode", tags=["test-mode-evidence"])


def _service(request: Request):
    service = getattr(request.app.state, "test_mode_service", None)
    if service is None:
        service = request.app.state.test_mode_service_factory()
        request.app.state.test_mode_service = service
    return service


@router.post("/webhooks/razorpay")
async def receive_razorpay_webhook(request: Request):
    service = _service(request)
    budget = service.settings.ingress_budget_seconds
    deadline = monotonic() + budget

    async def bounded_receive():
        body = bytearray()
        async for chunk in request.stream():
            body.extend(chunk)
            if len(body) > 262_144:
                return JSONResponse(
                    status_code=413, content={"detail": "webhook too large"}
                )
        raw = bytes(body)
        call = partial(
            service.receive,
            raw,
            request.headers.get("x-razorpay-signature"),
            request.headers.get("x-razorpay-event-id"),
            deadline=deadline,
        )
        receipt = await anyio.to_thread.run_sync(
            call, abandon_on_cancel=True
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

    try:
        return await asyncio.wait_for(
            bounded_receive(), timeout=budget
        )
    except TimeoutError:
        return JSONResponse(
            status_code=503, content={"detail": "receipt deadline exceeded"}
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


@evidence_router.get("/events", response_model=TestModeEvidencePage)
async def list_test_mode_evidence(
    request: Request,
    limit: int = Query(default=25, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    try:
        total, items = await anyio.to_thread.run_sync(
            partial(_service(request).list_evidence, limit=limit, offset=offset)
        )
        return TestModeEvidencePage(
            total=total, limit=limit, offset=offset, items=items
        )
    except Exception:
        return JSONResponse(status_code=503, content={"detail": "evidence unavailable"})


@evidence_router.get("/events/{receipt_id}", response_model=TestModeEvidenceDetail)
async def get_test_mode_evidence(receipt_id: UUID, request: Request):
    try:
        evidence = await anyio.to_thread.run_sync(
            _service(request).get_evidence, receipt_id
        )
        return TestModeEvidenceDetail(**evidence)
    except EvidenceNotFound:
        return JSONResponse(status_code=404, content={"detail": "evidence not found"})
    except Exception:
        return JSONResponse(status_code=503, content={"detail": "evidence unavailable"})


@evidence_router.post(
    "/events/{receipt_id}/notes", response_model=TestModeNoteReceipt,
    status_code=201,
)
async def append_test_mode_note(
    receipt_id: UUID,
    body: TestModeNoteRequest,
    request: Request,
    idempotency_key: str = Header(
        alias="Idempotency-Key", min_length=1, max_length=220,
        pattern=r"^[A-Za-z0-9._:-]+$",
    ),
):
    try:
        result = await anyio.to_thread.run_sync(
            _service(request).append_note,
            receipt_id, body.note_text, idempotency_key,
        )
        response = TestModeNoteReceipt(**result.__dict__)
        return JSONResponse(
            status_code=200 if result.exact_retry else 201,
            content=response.model_dump(mode="json"),
        )
    except EvidenceNotFound:
        return JSONResponse(status_code=404, content={"detail": "evidence not found"})
    except NoteConflict:
        return JSONResponse(status_code=409, content={"detail": "idempotency conflict"})
    except Exception:
        return JSONResponse(status_code=503, content={"detail": "note unavailable"})
