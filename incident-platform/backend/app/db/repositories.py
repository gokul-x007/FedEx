"""Parameterized repository layer for the platform's internal database.

Rules:
- Strictly ORM / parameterized queries (no arbitrary SQL execution interface).
- Zero target-system mutation or shell execution methods.
- Zero access to external ground-truth evaluation labels.
- Missing records return None on get_* or raise RecordNotFoundError on mutations.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import (
    ApprovalDecision,
    AuditEvent,
    DependencyEdge,
    Evidence,
    Hypothesis,
    Incident,
    Report,
    Service,
    Target,
    TelemetryEventRecord,
)
from app.models.telemetry import (
    LogEvent,
    MetricEvent,
    TelemetryEvent,
    TraceEvent,
    ServiceHealthEvent,
)


class RecordNotFoundError(LookupError):
    """Raised when a requested internal database record does not exist."""


class RelationshipIntegrityError(ValueError):
    """Raised when existing records cannot be safely linked together."""


def _require_incident(session: Session, incident_id: UUID) -> Incident:
    incident = session.get(Incident, incident_id)
    if incident is None:
        raise RecordNotFoundError(f"Incident {incident_id} not found.")
    return incident


def _require_service_for_target(session: Session, service_id: UUID, target_id: UUID) -> Service:
    service = session.get(Service, service_id)
    if service is None:
        raise RecordNotFoundError(f"Service {service_id} not found.")
    if service.target_id != target_id:
        raise RelationshipIntegrityError(
            f"Service {service_id} does not belong to target {target_id}."
        )
    return service


class TargetRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        slug: str,
        name: str,
        environment: str = "simulated",
        is_simulated: bool = True,
        description: str | None = None,
    ) -> Target:
        target = Target(
            slug=slug,
            name=name,
            environment=environment,
            is_simulated=is_simulated,
            description=description,
        )
        self._session.add(target)
        self._session.flush()
        return target

    def get_by_id(self, target_id: UUID) -> Target | None:
        return self._session.get(Target, target_id)

    def get_by_slug(self, slug: str) -> Target | None:
        stmt = select(Target).where(Target.slug == slug)
        return self._session.scalars(stmt).first()

    def list_all(self) -> list[Target]:
        stmt = select(Target).order_by(Target.created_at.asc())
        return list(self._session.scalars(stmt).all())

    def delete(self, target_id: UUID) -> None:
        target = self._session.get(Target, target_id)
        if target is None:
            raise RecordNotFoundError(f"Target {target_id} not found.")
        self._session.delete(target)
        self._session.flush()


class ServiceRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        target_id: UUID,
        name: str,
        service_type: str = "service",
        expected_heartbeat_seconds: float | None = None,
    ) -> Service:
        service = Service(
            target_id=target_id,
            name=name,
            service_type=service_type,
            expected_heartbeat_seconds=expected_heartbeat_seconds,
        )
        self._session.add(service)
        self._session.flush()
        return service

    def get_by_id(self, service_id: UUID) -> Service | None:
        return self._session.get(Service, service_id)

    def get_by_target_and_name(self, target_id: UUID, name: str) -> Service | None:
        stmt = select(Service).where(Service.target_id == target_id, Service.name == name)
        return self._session.scalars(stmt).first()

    def list_by_target(self, target_id: UUID) -> list[Service]:
        stmt = (
            select(Service)
            .where(Service.target_id == target_id)
            .order_by(Service.name.asc())
        )
        return list(self._session.scalars(stmt).all())


class TelemetryEventRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create_from_contract(self, event: TelemetryEvent) -> TelemetryEventRecord:
        trace_id: str | None = None
        span_id: str | None = None
        numeric_value: float | None = None
        unit: str | None = None
        message: str | None = None

        if isinstance(event, MetricEvent):
            numeric_value = event.value
            unit = event.unit
        elif isinstance(event, LogEvent):
            message = event.message
            trace_id = event.trace_id
            span_id = event.span_id
        elif isinstance(event, TraceEvent):
            trace_id = event.trace_id
            span_id = event.span_id

        # Preserve validated event-specific fields used by downstream detection.
        # payload is the contract's explicit extension map, so merge rather than
        # replace it. Service health status is a first-class contract field.
        payload = dict(event.payload)
        if isinstance(event, ServiceHealthEvent):
            payload["health_status"] = event.health_status
            if event.latency_ms is not None:
                payload["latency_ms"] = event.latency_ms
            if event.details is not None:
                payload["details"] = event.details

        if event.service_id is not None:
            _require_service_for_target(self._session, event.service_id, event.target_id)

        record = TelemetryEventRecord(
            event_id=event.event_id,
            target_id=event.target_id,
            service_id=event.service_id,
            event_type=event.event_type,
            name=event.name,
            occurred_at=event.occurred_at,
            observed_at=event.observed_at,
            source=event.source,
            is_simulated=event.provenance.is_simulated,
            trace_id=trace_id,
            span_id=span_id,
            numeric_value=numeric_value,
            unit=unit,
            message=message,
            provenance=event.provenance.model_dump(mode="json"),
            payload=payload,
        )
        self._session.add(record)
        self._session.flush()
        return record

    def get_by_id(self, record_id: UUID) -> TelemetryEventRecord | None:
        return self._session.get(TelemetryEventRecord, record_id)

    def get_by_event_id(self, event_id: UUID) -> TelemetryEventRecord | None:
        stmt = select(TelemetryEventRecord).where(TelemetryEventRecord.event_id == event_id)
        return self._session.scalars(stmt).first()

    def list_by_target(
        self,
        target_id: UUID,
        *,
        event_type: str | None = None,
        since: datetime | None = None,
        until: datetime | None = None,
        limit: int = 500,
    ) -> list[TelemetryEventRecord]:
        stmt = select(TelemetryEventRecord).where(TelemetryEventRecord.target_id == target_id)
        if event_type is not None:
            stmt = stmt.where(TelemetryEventRecord.event_type == event_type)
        if since is not None:
            stmt = stmt.where(TelemetryEventRecord.occurred_at >= since)
        if until is not None:
            stmt = stmt.where(TelemetryEventRecord.occurred_at <= until)
        stmt = stmt.order_by(TelemetryEventRecord.occurred_at.asc()).limit(max(1, min(limit, 5000)))
        return list(self._session.scalars(stmt).all())


class DependencyEdgeRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def record_observation(self, *, target_id: UUID, source_service_id: UUID,
                           destination_service_id: UUID, observed_at: datetime,
                           provenance: str, evidence_source: str) -> bool:
        """Insert the first observation atomically; retain its actual timestamp."""
        from sqlalchemy.dialects.postgresql import insert

        _require_service_for_target(self._session, source_service_id, target_id)
        _require_service_for_target(self._session, destination_service_id, target_id)
        if source_service_id == destination_service_id:
            raise RelationshipIntegrityError("Dependency endpoints must differ.")
        statement = insert(DependencyEdge).values(
            target_id=target_id, source_service_id=source_service_id,
            destination_service_id=destination_service_id, observed_at=observed_at,
            provenance=provenance, evidence_source=evidence_source,
        ).on_conflict_do_nothing(index_elements=["target_id", "source_service_id", "destination_service_id", "provenance"]).returning(DependencyEdge.id)
        return self._session.scalar(statement) is not None

    def create(
        self,
        *,
        target_id: UUID,
        source_service_id: UUID,
        destination_service_id: UUID,
        observed_at: datetime,
        provenance: str,
        evidence_source: str,
        confidence: float | None = None,
    ) -> DependencyEdge:
        _require_service_for_target(self._session, source_service_id, target_id)
        _require_service_for_target(self._session, destination_service_id, target_id)
        edge = DependencyEdge(
            target_id=target_id,
            source_service_id=source_service_id,
            destination_service_id=destination_service_id,
            observed_at=observed_at,
            provenance=provenance,
            evidence_source=evidence_source,
            confidence=confidence,
        )
        self._session.add(edge)
        self._session.flush()
        return edge

    def get_by_id(self, edge_id: UUID) -> DependencyEdge | None:
        return self._session.get(DependencyEdge, edge_id)

    def list_by_target(self, target_id: UUID) -> list[DependencyEdge]:
        stmt = (
            select(DependencyEdge)
            .where(DependencyEdge.target_id == target_id)
            .order_by(DependencyEdge.observed_at.asc())
        )
        return list(self._session.scalars(stmt).all())


class IncidentRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        target_id: UUID,
        title: str,
        window_start: datetime,
        description: str | None = None,
        severity: str = "medium",
        status: str = "open",
        correlation_id: str | None = None,
        window_end: datetime | None = None,
    ) -> Incident:
        if window_end is not None and window_end < window_start:
            raise RelationshipIntegrityError("Incident window_end must not precede window_start.")
        incident = Incident(
            target_id=target_id,
            title=title,
            description=description,
            severity=severity,
            status=status,
            correlation_id=correlation_id,
            window_start=window_start,
            window_end=window_end,
        )
        self._session.add(incident)
        self._session.flush()
        return incident

    def get_by_id(self, incident_id: UUID) -> Incident | None:
        return self._session.get(Incident, incident_id)

    def list_all(self, *, target_id: UUID | None = None, limit: int = 100) -> list[Incident]:
        stmt = select(Incident)
        if target_id is not None:
            stmt = stmt.where(Incident.target_id == target_id)
        stmt = stmt.order_by(Incident.created_at.desc()).limit(max(1, min(limit, 1000)))
        return list(self._session.scalars(stmt).all())

    def update_status(self, incident_id: UUID, status: str) -> Incident:
        incident = self._session.get(Incident, incident_id)
        if incident is None:
            raise RecordNotFoundError(f"Incident {incident_id} not found.")
        incident.status = status
        self._session.flush()
        return incident


class HypothesisRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        incident_id: UUID,
        title: str,
        category: str,
        suspected_service_id: UUID | None = None,
        status: str = "proposed",
        description: str | None = None,
        expected_observations: list[Any] | None = None,
        raw_score: float | None = None,
        component_scores: dict[str, Any] | None = None,
    ) -> Hypothesis:
        incident = _require_incident(self._session, incident_id)
        if suspected_service_id is not None:
            _require_service_for_target(self._session, suspected_service_id, incident.target_id)
        hypothesis = Hypothesis(
            incident_id=incident_id,
            target_id=incident.target_id,
            suspected_service_id=suspected_service_id,
            title=title,
            category=category,
            status=status,
            description=description,
            expected_observations=expected_observations or [],
            raw_score=raw_score,
            component_scores=component_scores or {},
        )
        self._session.add(hypothesis)
        self._session.flush()
        return hypothesis

    def get_by_id(self, hypothesis_id: UUID) -> Hypothesis | None:
        return self._session.get(Hypothesis, hypothesis_id)

    def list_by_incident(self, incident_id: UUID) -> list[Hypothesis]:
        stmt = (
            select(Hypothesis)
            .where(Hypothesis.incident_id == incident_id)
            .order_by(Hypothesis.created_at.asc())
        )
        return list(self._session.scalars(stmt).all())

    def update_status(self, hypothesis_id: UUID, status: str) -> Hypothesis:
        hypothesis = self._session.get(Hypothesis, hypothesis_id)
        if hypothesis is None:
            raise RecordNotFoundError(f"Hypothesis {hypothesis_id} not found.")
        hypothesis.status = status
        self._session.flush()
        return hypothesis


class EvidenceRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        incident_id: UUID,
        stance: str,
        summary: str,
        observed_at: datetime,
        hypothesis_id: UUID | None = None,
        telemetry_event_id: UUID | None = None,
        details: dict[str, Any] | None = None,
    ) -> Evidence:
        incident = _require_incident(self._session, incident_id)
        if hypothesis_id is not None:
            hypothesis = self._session.get(Hypothesis, hypothesis_id)
            if hypothesis is None:
                raise RecordNotFoundError(f"Hypothesis {hypothesis_id} not found.")
            if hypothesis.incident_id != incident_id:
                raise RelationshipIntegrityError(
                    f"Hypothesis {hypothesis_id} does not belong to incident {incident_id}."
                )
        if telemetry_event_id is not None:
            telemetry_event = self._session.get(TelemetryEventRecord, telemetry_event_id)
            if telemetry_event is None:
                raise RecordNotFoundError(f"Telemetry event {telemetry_event_id} not found.")
            if telemetry_event.target_id != incident.target_id:
                raise RelationshipIntegrityError(
                    f"Telemetry event {telemetry_event_id} does not belong to incident target."
                )
        evidence_values: dict[str, Any] = dict(
            incident_id=incident_id,
            hypothesis_id=hypothesis_id,
            telemetry_event_id=telemetry_event_id,
            stance=stance,
            summary=summary,
            details=details or {},
            observed_at=observed_at,
        )
        # target_id was added by unapplied Phase 2.1 migration 0002. The ORM
        # mapping is for 0002, while the deployed/test database may be at 0001;
        # construct only columns present in the actual bound table.
        from sqlalchemy import inspect

        evidence_columns = {column["name"] for column in inspect(self._session.get_bind()).get_columns("evidence")}
        if "target_id" in evidence_columns:
            evidence_values["target_id"] = incident.target_id
        evidence = Evidence(**evidence_values)
        self._session.add(evidence)
        self._session.flush()
        return evidence

    def get_by_id(self, evidence_id: UUID) -> Evidence | None:
        return self._session.get(Evidence, evidence_id)

    def list_by_incident(self, incident_id: UUID) -> list[Evidence]:
        stmt = (
            select(Evidence)
            .where(Evidence.incident_id == incident_id)
            .order_by(Evidence.observed_at.asc())
        )
        return list(self._session.scalars(stmt).all())

    def list_by_hypothesis(self, hypothesis_id: UUID) -> list[Evidence]:
        stmt = (
            select(Evidence)
            .where(Evidence.hypothesis_id == hypothesis_id)
            .order_by(Evidence.observed_at.asc())
        )
        return list(self._session.scalars(stmt).all())


class ReportRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def create(
        self,
        *,
        incident_id: UUID,
        diagnosis_status: str,
        formula_version: str,
        version: int = 1,
        selected_cause: str | None = None,
        selected_hypothesis_id: UUID | None = None,
        confidence_score: float | None = None,
        calibration_version: str | None = None,
        component_scores: dict[str, Any] | None = None,
        supporting_evidence_ids: list[str] | None = None,
        contradicting_evidence_ids: list[str] | None = None,
        alternatives_ruled_out: list[Any] | None = None,
        timeline: list[Any] | None = None,
        blast_radius: dict[str, Any] | None = None,
        impact: str | None = None,
        missing_information: list[Any] | None = None,
        is_simulated: bool = True,
        llm_explanation_metadata: dict[str, Any] | None = None,
    ) -> Report:
        _require_incident(self._session, incident_id)
        if selected_hypothesis_id is not None:
            hypothesis = self._session.get(Hypothesis, selected_hypothesis_id)
            if hypothesis is None:
                raise RecordNotFoundError(f"Hypothesis {selected_hypothesis_id} not found.")
            if hypothesis.incident_id != incident_id:
                raise RelationshipIntegrityError(
                    f"Hypothesis {selected_hypothesis_id} does not belong to incident {incident_id}."
                )
        report = Report(
            incident_id=incident_id,
            version=version,
            diagnosis_status=diagnosis_status,
            selected_cause=selected_cause,
            selected_hypothesis_id=selected_hypothesis_id,
            confidence_score=confidence_score,
            calibration_version=calibration_version,
            formula_version=formula_version,
            component_scores=component_scores or {},
            supporting_evidence_ids=supporting_evidence_ids or [],
            contradicting_evidence_ids=contradicting_evidence_ids or [],
            alternatives_ruled_out=alternatives_ruled_out or [],
            timeline=timeline or [],
            blast_radius=blast_radius or {},
            impact=impact,
            missing_information=missing_information or [],
            is_simulated=is_simulated,
            llm_explanation_metadata=llm_explanation_metadata,
        )
        self._session.add(report)
        self._session.flush()
        return report

    def get_by_id(self, report_id: UUID) -> Report | None:
        return self._session.get(Report, report_id)

    def get_latest_by_incident(self, incident_id: UUID) -> Report | None:
        stmt = (
            select(Report)
            .where(Report.incident_id == incident_id)
            .order_by(Report.version.desc())
            .limit(1)
        )
        return self._session.scalars(stmt).first()

    def list_by_incident(self, incident_id: UUID) -> list[Report]:
        stmt = (
            select(Report)
            .where(Report.incident_id == incident_id)
            .order_by(Report.version.asc())
        )
        return list(self._session.scalars(stmt).all())


class AuditEventRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def record(
        self,
        *,
        scope: str,
        category: str,
        operation: str,
        allowed: bool,
        occurred_at: datetime,
        incident_id: UUID | None = None,
        target_id: UUID | None = None,
        adapter_name: str | None = None,
        resource: str | None = None,
        correlation_id: str | None = None,
        details: dict[str, Any] | None = None,
    ) -> AuditEvent:
        if incident_id is not None:
            incident = _require_incident(self._session, incident_id)
            if target_id is not None and target_id != incident.target_id:
                raise RelationshipIntegrityError(
                    f"Target {target_id} does not belong to incident {incident_id}."
                )
            target_id = incident.target_id
        event = AuditEvent(
            incident_id=incident_id,
            target_id=target_id,
            scope=scope,
            category=category,
            adapter_name=adapter_name,
            operation=operation,
            resource=resource,
            allowed=allowed,
            correlation_id=correlation_id,
            details=details or {},
            occurred_at=occurred_at,
        )
        self._session.add(event)
        self._session.flush()
        return event

    def get_by_id(self, audit_id: UUID) -> AuditEvent | None:
        return self._session.get(AuditEvent, audit_id)

    def list_by_incident(self, incident_id: UUID) -> list[AuditEvent]:
        stmt = (
            select(AuditEvent)
            .where(AuditEvent.incident_id == incident_id)
            .order_by(AuditEvent.occurred_at.asc())
        )
        return list(self._session.scalars(stmt).all())

    def summary(self, *, incident_id: UUID | None = None) -> dict[str, int]:
        stmt = select(AuditEvent.category, func.count(AuditEvent.id)).group_by(AuditEvent.category)
        if incident_id is not None:
            stmt = stmt.where(AuditEvent.incident_id == incident_id)
        counts = {row[0]: int(row[1]) for row in self._session.execute(stmt).all()}
        return {
            "target_read_attempt": counts.get("target_read_attempt", 0),
            "target_read_success": counts.get("target_read_success", 0),
            "target_read_failure": counts.get("target_read_failure", 0),
            "target_write_blocked": counts.get("target_write_blocked", 0),
            "target_write_success": counts.get("target_write_success", 0),
            "internal_db_write": counts.get("internal_db_write", 0),
        }


class ApprovalDecisionRepository:
    """Record-keeping-only repository for human approval decisions (no execution hooks)."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def record(
        self,
        *,
        incident_id: UUID,
        package_version: str,
        decision: str,
        approver: str,
        decided_at: datetime,
        report_id: UUID | None = None,
        rationale: str | None = None,
    ) -> ApprovalDecision:
        _require_incident(self._session, incident_id)
        if report_id is not None:
            report = self._session.get(Report, report_id)
            if report is None:
                raise RecordNotFoundError(f"Report {report_id} not found.")
            if report.incident_id != incident_id:
                raise RelationshipIntegrityError(
                    f"Report {report_id} does not belong to incident {incident_id}."
                )
        entry = ApprovalDecision(
            incident_id=incident_id,
            report_id=report_id,
            package_version=package_version,
            decision=decision,
            approver=approver,
            rationale=rationale,
            decided_at=decided_at,
        )
        self._session.add(entry)
        self._session.flush()
        return entry

    def get_by_id(self, decision_id: UUID) -> ApprovalDecision | None:
        return self._session.get(ApprovalDecision, decision_id)

    def list_by_incident(self, incident_id: UUID) -> list[ApprovalDecision]:
        stmt = (
            select(ApprovalDecision)
            .where(ApprovalDecision.incident_id == incident_id)
            .order_by(ApprovalDecision.decided_at.asc())
        )
        return list(self._session.scalars(stmt).all())
