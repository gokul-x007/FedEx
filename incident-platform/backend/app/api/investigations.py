"""Incident investigation endpoints."""
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import get_db_session
from app.investigation.engine import investigate, latest
from app.db.models import AuditEvent

router = APIRouter(prefix="/api/v1/incidents", tags=["investigations"])


@router.get("/{incident_id}/investigation/history")
def investigation_history(incident_id: UUID, session: Session = Depends(get_db_session)) -> list[dict]:
    try:
        rows = session.scalars(select(AuditEvent).where(
            AuditEvent.incident_id == incident_id, AuditEvent.operation == "phase4b_investigation"
        ).order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc()).limit(50)).all()
        return [row.details for row in rows]
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Internal database is unavailable.") from None


@router.post("/{incident_id}/investigation")
def start_investigation(incident_id: UUID, refresh: bool = False, session: Session = Depends(get_db_session)) -> dict:
    try:
        result = investigate(session, incident_id, refresh=refresh)
        if result is None:
            raise HTTPException(status_code=404, detail="Incident not found.")
        session.commit()
        return result
    except SQLAlchemyError:
        session.rollback()
        raise HTTPException(status_code=503, detail="Internal database is unavailable.") from None


@router.get("/{incident_id}/investigation")
def get_investigation(incident_id: UUID, session: Session = Depends(get_db_session)) -> dict:
    try:
        result = latest(session, incident_id)
        if result is None:
            raise HTTPException(status_code=404, detail="Investigation not found.")
        return result
    except SQLAlchemyError:
        raise HTTPException(status_code=503, detail="Internal database is unavailable.") from None
