"""Deterministic reports and record-only human review of recommendations."""
from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal
from uuid import UUID, NAMESPACE_URL, uuid5

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db import get_db_session
from app.db.models import ApprovalDecision, AuditEvent, Evidence, Hypothesis, Incident, Report, TelemetryEventRecord
from app.db.repositories import ApprovalDecisionRepository, AuditEventRepository, ReportRepository
from app.investigation.engine import latest

router = APIRouter(prefix="/api/v1/incidents", tags=["reports"])
FORMAT = "phase4c-v1"


class DecisionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    decision: Literal["approved", "rejected"]
    reviewer: str = Field(min_length=1, max_length=150)
    reason: str | None = Field(default=None, max_length=2000)

    @field_validator("reviewer")
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Reviewer must not be blank.")
        return value


def _locked(session: Session, incident_id: UUID) -> None:
    session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": f"phase4c:{incident_id}"})


def _incident(session: Session, incident_id: UUID) -> Incident:
    result = session.get(Incident, incident_id)
    if result is None:
        raise HTTPException(404, "Incident not found.")
    return result


def _report(session: Session, incident_id: UUID, report_id: UUID) -> Report:
    result = session.get(Report, report_id)
    if result is None or result.incident_id != incident_id or result.formula_version != FORMAT:
        raise HTTPException(404, "Report not found.")
    return result


def _validate_snapshot(session: Session, incident: Incident, snapshot: dict) -> None:
    if snapshot.get("incident_id") != str(incident.id) or not snapshot.get("run_id"):
        raise HTTPException(422, "Investigation snapshot is invalid.")
    try:
        UUID(snapshot["run_id"])
        if snapshot.get("status") not in {"diagnosed", "inconclusive"}:
            raise ValueError("Invalid diagnosis status.")
        hypothesis_ids = {UUID(item["id"]) for item in snapshot.get("hypotheses", [])}
        evidence_ids = {UUID(ref) for item in snapshot.get("hypotheses", []) for key in ("supporting_evidence_ids", "contradictory_evidence_ids") for ref in item.get(key, [])}
        telemetry_ids = {UUID(item["telemetry_id"]) for item in snapshot.get("timeline", [])}
        if len(hypothesis_ids) > 20 or len(evidence_ids) > 1000 or len(telemetry_ids) > 500:
            raise ValueError("Snapshot exceeds limits.")
        hypotheses = session.scalars(select(Hypothesis).where(Hypothesis.id.in_(hypothesis_ids), Hypothesis.incident_id == incident.id, Hypothesis.target_id == incident.target_id)).all()
        evidence = session.scalars(select(Evidence).where(Evidence.id.in_(evidence_ids), Evidence.incident_id == incident.id, Evidence.target_id == incident.target_id)).all()
        telemetry = session.scalars(select(TelemetryEventRecord.id).where(TelemetryEventRecord.id.in_(telemetry_ids), TelemetryEventRecord.target_id == incident.target_id)).all()
        if len(hypotheses) != len(hypothesis_ids) or len(evidence) != len(evidence_ids) or len(telemetry) != len(telemetry_ids):
            raise ValueError("References are outside incident scope.")
        allowed_hypotheses = {item.id for item in hypotheses}
        if any(item.hypothesis_id not in allowed_hypotheses for item in evidence):
            raise ValueError("Evidence is not linked to a snapshot hypothesis.")
        for item in snapshot.get("hypotheses", []):
            ids = {str(row.id) for row in evidence if row.hypothesis_id == UUID(item["id"])}
            if not set(item.get("supporting_evidence_ids", []) + item.get("contradictory_evidence_ids", [])) <= ids:
                raise ValueError("Hypothesis evidence mismatch.")
            for stance, key in (("supporting", "supporting_evidence_ids"), ("contradicting", "contradictory_evidence_ids")):
                allowed = {str(row.id) for row in evidence if row.hypothesis_id == UUID(item["id"]) and row.stance == stance}
                if not set(item.get(key, [])) <= allowed:
                    raise ValueError("Hypothesis evidence stance mismatch.")
        if not set(snapshot.get("supporting_evidence_ids", []) + snapshot.get("contradictory_evidence_ids", [])) <= {str(item.id) for item in evidence}:
            raise ValueError("Diagnosis references invalid evidence.")
        selected = next((item for item in snapshot.get("hypotheses", []) if item.get("title") == snapshot.get("root_cause")), None)
        if snapshot["status"] == "diagnosed" and (selected is None or not selected.get("supporting_evidence_ids") or
                not set(snapshot.get("supporting_evidence_ids", [])) <= set(selected["supporting_evidence_ids"])):
            raise ValueError("Diagnosis evidence does not match the selected hypothesis.")
        if snapshot["status"] == "inconclusive" and snapshot.get("root_cause") is not None:
            raise ValueError("Inconclusive snapshot contains a cause.")
        for step in snapshot.get("causal_chain", []):
            if not {UUID(ref) for ref in step.get("telemetry_ids", [])} <= telemetry_ids:
                raise ValueError("Causal chain contains unselected telemetry.")
    except (ValueError, KeyError, TypeError):
        raise HTTPException(422, "Investigation snapshot references are invalid.") from None


def _recommendations(snapshot: dict, incident: Incident) -> list[dict]:
    status = snapshot.get("status")
    selected = next((h for h in snapshot.get("hypotheses", []) if h.get("title") == snapshot.get("root_cause")), None)
    category = selected.get("category") if selected and status == "diagnosed" else "verification"
    templates = {
        "capacity": ("Review connection capacity", "Have an authorized operator verify connection pressure and capacity before considering any change.", "Reduce sustained connection pressure after operator validation."),
        "availability": ("Review service availability", "Have an authorized operator inspect service health and dependent observations before selecting any response.", "Improve service availability after operator validation."),
        "verification": ("Collect and review additional evidence", "Have an authorized operator verify the missing observations and escalate if needed.", "Reduce uncertainty before selecting corrective action."),
    }
    title, description, benefit = templates.get(category, templates["verification"])
    retrospective = incident.status == "closed"
    return [{"id": str(uuid5(NAMESPACE_URL, f"phase4c:{snapshot['run_id']}:{category}")), "title": title,
        "description": description, "related_hypothesis_id": selected.get("id") if selected and status == "diagnosed" else None,
        "supporting_evidence_ids": selected.get("supporting_evidence_ids", []) if selected and status == "diagnosed" else [],
        "rationale": "Based on the selected investigation hypothesis; causation remains an inference." if selected and status == "diagnosed" else "The investigation is inconclusive; avoid assuming a cause.",
        "priority": "medium" if retrospective else "high", "expected_benefit": benefit,
        "risks": ["Operator action may have unintended effects."], "impact": "Impact requires human assessment.",
        "prerequisites": ["Review evidence and obtain appropriate authorization."],
        "validation_plan": ["An authorized operator should validate relevant telemetry and service health."],
        "rollback_plan": ["The operator must prepare and verify a situation-specific rollback before any change."],
        "human_approval_required": True, "execution_status": "not_executed",
        "context": "retrospective" if retrospective else "ongoing"}]


def _decision_map(session: Session, report: Report) -> dict[str, ApprovalDecision]:
    rows = session.scalars(select(ApprovalDecision).where(ApprovalDecision.report_id == report.id, ApprovalDecision.incident_id == report.incident_id).order_by(ApprovalDecision.decided_at)).all()
    return {row.package_version: row for row in rows}


def _view(session: Session, report: Report) -> dict:
    data = dict(report.blast_radius["phase4c"])
    decisions = _decision_map(session, report)
    recs = []
    for item in data["recommendations"]:
        decision = decisions.get(item["id"])
        recs.append({**item, "approval_status": decision.decision if decision else "pending_review",
                     "review": {"decision_id": str(decision.id), "reviewer": decision.approver, "reason": decision.rationale, "decided_at": decision.decided_at.isoformat(), "reviewer_identity_verified": False} if decision else None})
    return {"id": str(report.id), "incident_id": str(report.incident_id), "version": report.version,
            "created_at": report.created_at.isoformat(), **data, "recommendations": recs,
            "remediation_executed": False}


@router.post("/{incident_id}/reports")
def create_report(incident_id: UUID, session: Session = Depends(get_db_session)) -> dict:
    try:
        _locked(session, incident_id)
        incident = _incident(session, incident_id)
        snapshot = latest(session, incident_id)
        if snapshot is None:
            raise HTTPException(409, "An investigation is required before generating a report.")
        _validate_snapshot(session, incident, snapshot)
        reports = session.scalars(select(Report).where(Report.incident_id == incident_id).order_by(Report.version.desc()).limit(1000)).all()
        for report in reports:
            if report.formula_version == FORMAT and report.blast_radius.get("phase4c", {}).get("investigation_snapshot_id") == snapshot["run_id"]:
                return _view(session, report)
        selected = next((h for h in snapshot.get("hypotheses", []) if h.get("title") == snapshot.get("root_cause")), None)
        if snapshot.get("status") == "diagnosed" and (not selected or not selected.get("supporting_evidence_ids")):
            raise HTTPException(422, "Diagnosed investigation lacks supported hypothesis.")
        parts = (incident.correlation_id or "").split(":")
        category = ("sustained_metric_threshold" if len(parts) > 3 and parts[3] == "smt" else parts[3]) if len(parts) > 3 else "unknown"
        data = {"investigation_snapshot_id": snapshot["run_id"], "incident_status": incident.status, "incident_title": incident.title,
            "severity": incident.severity, "category": category, "affected_services": snapshot.get("affected_services", []),
            "executive_summary": "Investigation identified a supported candidate cause requiring human review." if selected else "Investigation is inconclusive; additional evidence is needed.",
            "diagnosis_status": snapshot.get("status"), "root_cause": snapshot.get("root_cause"), "confidence": snapshot.get("confidence"),
            "confidence_label": "uncalibrated heuristic, not a statistical probability", "hypotheses": snapshot.get("hypotheses", []),
            "timeline": snapshot.get("timeline", []), "dependencies": snapshot.get("dependencies", []), "causal_chain": snapshot.get("causal_chain", []),
            "recovery_observations": snapshot.get("recovery_observations", []), "supporting_evidence_ids": snapshot.get("supporting_evidence_ids", []),
            "contradictory_evidence_ids": snapshot.get("contradictory_evidence_ids", []), "missing_evidence": snapshot.get("missing_evidence", []),
            "provider_status": snapshot.get("provider_status", "unknown"), "limitations": snapshot.get("limitations", []),
            "recommendations": _recommendations(snapshot, incident)}
        report = ReportRepository(session).create(incident_id=incident.id, version=(reports[0].version + 1 if reports else 1),
            diagnosis_status=snapshot["status"], formula_version=FORMAT, selected_cause=snapshot.get("root_cause"),
            selected_hypothesis_id=UUID(selected["id"]) if selected else None, confidence_score=snapshot.get("confidence"),
            component_scores=selected.get("confidence_components", {}) if selected else {},
            supporting_evidence_ids=snapshot.get("supporting_evidence_ids", []), contradicting_evidence_ids=snapshot.get("contradictory_evidence_ids", []),
            timeline=snapshot.get("timeline", []), blast_radius={"phase4c": data}, missing_information=snapshot.get("missing_evidence", []),
            is_simulated=all(item.get("is_simulated", False) for item in snapshot.get("timeline", [])) if snapshot.get("timeline") else False)
        AuditEventRepository(session).record(scope="platform_internal", category="internal_db_write", operation="phase4c_report_created", allowed=True,
            incident_id=incident.id, occurred_at=datetime.now(UTC), details={"report_id": str(report.id), "snapshot_id": snapshot["run_id"]})
        session.commit()
        return _view(session, report)
    except SQLAlchemyError:
        session.rollback()
        raise HTTPException(503, "Internal database is unavailable.") from None


@router.get("/{incident_id}/reports")
def report_history(incident_id: UUID, limit: int = Query(100, ge=1, le=100), session: Session = Depends(get_db_session)) -> list[dict]:
    try:
        _incident(session, incident_id)
        rows = session.scalars(select(Report).where(Report.incident_id == incident_id, Report.formula_version == FORMAT).order_by(Report.version.desc()).limit(limit)).all()
        return [_view(session, row) for row in rows]
    except SQLAlchemyError:
        raise HTTPException(503, "Internal database is unavailable.") from None


@router.get("/{incident_id}/reports/latest")
def latest_report(incident_id: UUID, session: Session = Depends(get_db_session)) -> dict:
    rows = report_history(incident_id, 1, session)
    if not rows:
        raise HTTPException(404, "Report not found.")
    return rows[0]


@router.get("/{incident_id}/reports/{report_id}")
def report_detail(incident_id: UUID, report_id: UUID, session: Session = Depends(get_db_session)) -> dict:
    try:
        return _view(session, _report(session, incident_id, report_id))
    except SQLAlchemyError:
        raise HTTPException(503, "Internal database is unavailable.") from None


@router.get("/{incident_id}/reports/{report_id}/recommendations")
def recommendations(incident_id: UUID, report_id: UUID, session: Session = Depends(get_db_session)) -> list[dict]:
    return report_detail(incident_id, report_id, session)["recommendations"]


@router.post("/{incident_id}/reports/{report_id}/recommendations/{recommendation_id}/decisions")
def decide(incident_id: UUID, report_id: UUID, recommendation_id: UUID, payload: DecisionRequest, session: Session = Depends(get_db_session)) -> dict:
    try:
        _locked(session, incident_id)
        report = _report(session, incident_id, report_id)
        recommendation = next((item for item in report.blast_radius["phase4c"]["recommendations"] if item["id"] == str(recommendation_id)), None)
        if recommendation is None:
            raise HTTPException(404, "Recommendation not found.")
        existing = _decision_map(session, report).get(str(recommendation_id))
        if existing:
            if existing.decision != payload.decision or existing.approver != payload.reviewer or existing.rationale != payload.reason:
                raise HTTPException(409, "Recommendation already has a decision.")
        else:
            existing = ApprovalDecisionRepository(session).record(incident_id=incident_id, report_id=report_id, package_version=str(recommendation_id),
                decision=payload.decision, approver=payload.reviewer, rationale=payload.reason, decided_at=datetime.now(UTC))
            AuditEventRepository(session).record(scope="platform_internal", category="internal_db_write", operation="phase4c_approval_recorded", allowed=True,
                incident_id=incident_id, occurred_at=datetime.now(UTC), details={"report_id": str(report_id), "recommendation_id": str(recommendation_id), "decision_id": str(existing.id)})
            session.commit()
        return {"decision_id": str(existing.id), "report_id": str(report_id), "recommendation_id": str(recommendation_id),
                "decision": existing.decision, "reviewer": existing.approver, "reason": existing.rationale,
                "decided_at": existing.decided_at.isoformat(), "reviewer_identity_verified": False, "remediation_executed": False}
    except SQLAlchemyError:
        session.rollback()
        raise HTTPException(503, "Internal database is unavailable.") from None
