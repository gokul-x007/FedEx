"""Phase 4A incident detection and read-only incident API."""
from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict
from sqlalchemy import MetaData, Table, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import TargetRepository, get_db_session
from app.db.models import Incident
from app.detection.engine import detect_for_target

router = APIRouter(prefix="/api/v1/incidents", tags=["incidents"])
Severity = Literal["low", "medium", "high", "critical"]
IncidentStatus = Literal["open", "collecting", "analyzing", "diagnosed", "inconclusive", "closed"]


class DetectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    target_id: UUID


class IncidentResponse(BaseModel):
    id: UUID
    target_id: UUID
    category: str
    severity: Severity
    status: IncidentStatus
    title: str
    reason: str | None
    detection_timestamp: datetime
    resolved_timestamp: datetime | None
    affected_service_id: UUID | None = None


class DetectionResponse(BaseModel):
    status: Literal["completed"] = "completed"
    created_incident_ids: list[UUID]
    touched_incident_ids: list[UUID]
    evidence_added: int
    finding_count: int


def _category(incident: Incident) -> str:
    parts = (incident.correlation_id or "").split(":")
    if len(parts) in {5, 6}:
        code = parts[3]
        return "sustained_metric_threshold" if code == "smt" else code
    return "unknown"


def _service_id(session: Session, incident: Incident) -> UUID | None:
    evidence = Table("evidence", MetaData(), autoload_with=session.get_bind())
    if "details" not in evidence.c:
        return None
    row = session.execute(select(evidence.c.details).where(evidence.c.incident_id == incident.id).limit(1)).scalar()
    if not isinstance(row, dict) or not row.get("service_id"):
        return None
    try:
        return UUID(str(row["service_id"]))
    except ValueError:
        return None


def _serialize(session: Session, incident: Incident) -> IncidentResponse:
    return IncidentResponse(
        id=incident.id, target_id=incident.target_id, category=_category(incident), severity=incident.severity,
        status=incident.status, title=incident.title, reason=incident.description,
        detection_timestamp=incident.window_start, resolved_timestamp=incident.window_end,
        affected_service_id=_service_id(session, incident),
    )


@router.post("/detect", response_model=DetectionResponse, status_code=status.HTTP_200_OK)
def run_detection(payload: DetectionRequest, session: Session = Depends(get_db_session)) -> DetectionResponse:
    if TargetRepository(session).get_by_id(payload.target_id) is None:
        raise HTTPException(status_code=404, detail="Target not found.")
    try:
        result = detect_for_target(session, payload.target_id)
        session.commit()
    except SQLAlchemyError as exc:
        session.rollback()
        raise HTTPException(status_code=503, detail="Internal database is unavailable.") from None
    return DetectionResponse(**result)


@router.get("", response_model=list[IncidentResponse])
def list_incidents(
    status: IncidentStatus | None = None,
    severity: Severity | None = None,
    target_id: UUID | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_db_session),
) -> list[IncidentResponse]:
    stmt = select(Incident)
    if status is not None:
        stmt = stmt.where(Incident.status == status)
    if severity is not None:
        stmt = stmt.where(Incident.severity == severity)
    if target_id is not None:
        stmt = stmt.where(Incident.target_id == target_id)
    incidents = session.scalars(stmt.order_by(Incident.window_start.desc()).limit(limit)).all()
    return [_serialize(session, incident) for incident in incidents]


@router.get("/{incident_id}", response_model=IncidentResponse)
def get_incident(incident_id: UUID, session: Session = Depends(get_db_session)) -> IncidentResponse:
    incident = session.get(Incident, incident_id)
    if incident is None:
        raise HTTPException(status_code=404, detail="Incident not found.")
    return _serialize(session, incident)
