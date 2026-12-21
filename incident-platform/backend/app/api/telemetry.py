"""Read-only-safe inbound telemetry ingestion API (Phase 3A).

This module exposes ONLY inbound telemetry ingestion (`POST /api/v1/telemetry/events`)
persisting validated events into the platform's internal PostgreSQL database.
It provides no target-system write, shell, SQL, or generic HTTP capabilities.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import (
    AuditEventRepository,
    RecordNotFoundError,
    RelationshipIntegrityError,
    TargetRepository,
    TelemetryEventRepository,
    get_db_session,
)
from app.models.telemetry import TelemetryEvent

logger = logging.getLogger("platform.api.telemetry")

MAX_TELEMETRY_BATCH_SIZE = 100
MAX_TELEMETRY_BODY_BYTES = 1_048_576  # 1 MiB

router = APIRouter(prefix="/api/v1/telemetry", tags=["telemetry"])


class TelemetryBatchRequest(BaseModel):
    """Bounded batch of validated telemetry events."""

    model_config = ConfigDict(extra="forbid")

    events: list[TelemetryEvent] = Field(
        min_length=1,
        max_length=MAX_TELEMETRY_BATCH_SIZE,
    )


TelemetryIngestRequest = Annotated[
    TelemetryBatchRequest | TelemetryEvent,
    Field(
        description="A single TelemetryEvent object or a bounded batch {'events': [...]}.",
    ),
]
_ingest_request_adapter: TypeAdapter[TelemetryBatchRequest | TelemetryEvent] = TypeAdapter(
    TelemetryIngestRequest
)


class TelemetryIngestResponse(BaseModel):
    """Structured ingestion result returned by POST /api/v1/telemetry/events."""

    status: Literal["accepted"]
    request_id: str
    received_count: int
    accepted_count: int
    deduplicated_count: int
    accepted_event_ids: list[UUID]
    deduplicated_event_ids: list[UUID]


async def _parse_bounded_telemetry_payload(
    request: Request,
) -> TelemetryBatchRequest | TelemetryEvent:
    """Enforce MAX_TELEMETRY_BODY_BYTES on both Content-Length and actual streamed bytes."""
    raw_length = request.headers.get("content-length")
    if raw_length is not None:
        try:
            content_length = int(raw_length)
        except ValueError:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid Content-Length header.",
            ) from None
        if content_length < 0:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid Content-Length header.",
            )
        if content_length > MAX_TELEMETRY_BODY_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"Request payload exceeds {MAX_TELEMETRY_BODY_BYTES} byte limit.",
            )

    chunks: list[bytes] = []
    total_bytes = 0
    async for chunk in request.stream():
        if not chunk:
            continue
        total_bytes += len(chunk)
        if total_bytes > MAX_TELEMETRY_BODY_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail=f"Request payload exceeds {MAX_TELEMETRY_BODY_BYTES} byte limit.",
            )
        chunks.append(chunk)

    raw_body = b"".join(chunks)
    try:
        return _ingest_request_adapter.validate_json(raw_body)
    except ValidationError as exc:
        raise RequestValidationError(exc.errors()) from None


@router.post(
    "/events",
    response_model=TelemetryIngestResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Ingest a single telemetry event or a bounded batch",
)
def ingest_telemetry_events(
    request: Request,
    response: Response,
    payload: TelemetryBatchRequest | TelemetryEvent = Depends(_parse_bounded_telemetry_payload),
    session: Session = Depends(get_db_session),
) -> TelemetryIngestResponse:
    """Validate, verify ownership, and atomically persist inbound telemetry events."""
    events: list[TelemetryEvent] = (
        payload.events if isinstance(payload, TelemetryBatchRequest) else [payload]
    )

    target_repo = TargetRepository(session)
    telemetry_repo = TelemetryEventRepository(session)
    audit_repo = AuditEventRepository(session)

    accepted_ids: list[UUID] = []
    deduplicated_ids: list[UUID] = []
    seen_in_batch: dict[UUID, UUID] = {}
    verified_targets: set[UUID] = set()

    try:
        for event in events:
            if event.target_id not in verified_targets:
                if target_repo.get_by_id(event.target_id) is None:
                    raise RecordNotFoundError(f"Target {event.target_id} not found.")
                verified_targets.add(event.target_id)

            # Check in-batch duplicates first.
            if event.event_id in seen_in_batch:
                if seen_in_batch[event.event_id] != event.target_id:
                    raise RelationshipIntegrityError(
                        f"Event ID {event.event_id} conflicts across targets in batch."
                    )
                deduplicated_ids.append(event.event_id)
                continue

            # Check persisted duplicates for idempotency.
            existing = telemetry_repo.get_by_event_id(event.event_id)
            if existing is not None:
                if existing.target_id != event.target_id:
                    raise RelationshipIntegrityError(
                        f"Event ID {event.event_id} already belongs to another target."
                    )
                seen_in_batch[event.event_id] = event.target_id
                deduplicated_ids.append(event.event_id)
                continue

            telemetry_repo.create_from_contract(event)
            seen_in_batch[event.event_id] = event.target_id
            accepted_ids.append(event.event_id)

        if accepted_ids:
            audit_target_id = next(iter(verified_targets)) if len(verified_targets) == 1 else None
            audit_repo.record(
                scope="platform_internal",
                category="internal_db_write",
                operation="ingest_telemetry_events",
                allowed=True,
                occurred_at=datetime.now(UTC),
                target_id=audit_target_id,
                correlation_id=getattr(request.state, "request_id", None),
                details={
                    "received_count": len(events),
                    "accepted_count": len(accepted_ids),
                    "deduplicated_count": len(deduplicated_ids),
                },
            )

        session.commit()
    except RecordNotFoundError as exc:
        session.rollback()
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from None
    except RelationshipIntegrityError as exc:
        session.rollback()
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from None
    except IntegrityError as exc:
        session.rollback()
        logger.warning("Telemetry ingestion integrity error (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Telemetry event conflicts with existing database constraints.",
        ) from None
    except SQLAlchemyError as exc:
        session.rollback()
        logger.error("Telemetry ingestion database error (%s).", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Internal database is unavailable.",
        ) from None

    if not accepted_ids:
        response.status_code = status.HTTP_200_OK

    return TelemetryIngestResponse(
        status="accepted",
        request_id=getattr(request.state, "request_id", ""),
        received_count=len(events),
        accepted_count=len(accepted_ids),
        deduplicated_count=len(deduplicated_ids),
        accepted_event_ids=accepted_ids,
        deduplicated_event_ids=deduplicated_ids,
    )
