"""SQLAlchemy 2.0 ORM models for the platform's internal PostgreSQL database.

STRICT SEPARATION:
- These tables belong strictly to the platform's internal persistence store.
- Ground-truth evaluation labels must NEVER be stored in these tables or
  exposed to the diagnosis workflow.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin

# Enum-like check sets kept explicit and portable without rigid PG ENUM migration locks.
TELEMETRY_EVENT_TYPES = (
    "metric",
    "log",
    "trace",
    "heartbeat",
    "service_health",
    "change",
)
INCIDENT_STATUSES = ("open", "collecting", "analyzing", "diagnosed", "inconclusive", "closed")
HYPOTHESIS_STATUSES = ("proposed", "supported", "weakened", "rejected")
EVIDENCE_STANCES = ("supporting", "contradicting", "contextual", "missing_signal")
DIAGNOSIS_STATUSES = ("diagnosed", "inconclusive")
AUDIT_SCOPES = ("target_operation", "platform_internal")
AUDIT_CATEGORIES = (
    "target_read_attempt",
    "target_read_success",
    "target_read_failure",
    "target_write_blocked",
    "target_write_success",
    "internal_db_write",
)
APPROVAL_DECISIONS = ("approved", "rejected", "deferred")


def _sql_in(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{v}'" for v in values)
    return f"{column} IN ({quoted})"


class Target(TimestampMixin, Base):
    """Registered target system metadata (never contains target write credentials)."""

    __tablename__ = "targets"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    slug: Mapped[str] = mapped_column(String(100), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    environment: Mapped[str] = mapped_column(String(50), nullable=False, default="simulated")
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)

    services: Mapped[list[Service]] = relationship(
        back_populates="target",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    telemetry_events: Mapped[list[TelemetryEventRecord]] = relationship(
        back_populates="target",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    dependency_edges: Mapped[list[DependencyEdge]] = relationship(
        back_populates="target",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    incidents: Mapped[list[Incident]] = relationship(back_populates="target")
    audit_events: Mapped[list[AuditEvent]] = relationship(back_populates="target")


class Service(TimestampMixin, Base):
    """Service belonging to a target system."""

    __tablename__ = "services"
    __table_args__ = (
        UniqueConstraint("target_id", "name", name="target_id_name"),
        UniqueConstraint("id", "target_id", name="uq_services_id_target_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    target_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("targets.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    service_type: Mapped[str] = mapped_column(String(80), nullable=False, default="service")
    expected_heartbeat_seconds: Mapped[float | None] = mapped_column(Float, nullable=True)

    target: Mapped[Target] = relationship(back_populates="services")
    telemetry_events: Mapped[list[TelemetryEventRecord]] = relationship(
        back_populates="service",
        foreign_keys="TelemetryEventRecord.service_id",
        passive_deletes=True,
    )


class TelemetryEventRecord(TimestampMixin, Base):
    """Persisted universal telemetry record derived from a validated telemetry contract."""

    __tablename__ = "telemetry_events"
    __table_args__ = (
        CheckConstraint(_sql_in("event_type", TELEMETRY_EVENT_TYPES), name="valid_event_type"),
        UniqueConstraint("id", "target_id", name="uq_telemetry_events_id_target_id"),
        ForeignKeyConstraint(
            ["service_id", "target_id"],
            ["services.id", "services.target_id"],
            name="fk_telemetry_events_service_target_consistent",
            ondelete="SET NULL (service_id)",
        ),
        Index(
            "ix_telemetry_events_target_type_occurred",
            "target_id",
            "event_type",
            "occurred_at",
        ),
        Index(
            "ix_telemetry_events_target_service_occurred",
            "target_id",
            "service_id",
            "occurred_at",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    event_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        unique=True,
        index=True,
        nullable=False,
    )
    target_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("targets.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    service_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        index=True,
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
    )
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    source: Mapped[str] = mapped_column(String(150), nullable=False)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    trace_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    span_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    numeric_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    provenance: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    target: Mapped[Target] = relationship(back_populates="telemetry_events")
    service: Mapped[Service | None] = relationship(
        back_populates="telemetry_events",
        foreign_keys=[service_id],
    )


class DependencyEdge(TimestampMixin, Base):
    """Directed dependency edge between two services with explicit provenance."""

    __tablename__ = "dependency_edges"
    __table_args__ = (
        UniqueConstraint(
            "target_id",
            "source_service_id",
            "destination_service_id",
            "provenance",
            name="target_src_dst_provenance",
        ),
        CheckConstraint("source_service_id <> destination_service_id", name="no_self_edge"),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0.0 AND confidence <= 1.0)",
            name="confidence_bounds",
        ),
        ForeignKeyConstraint(
            ["source_service_id", "target_id"],
            ["services.id", "services.target_id"],
            name="fk_dependency_edges_source_service_target_consistent",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["destination_service_id", "target_id"],
            ["services.id", "services.target_id"],
            name="fk_dependency_edges_destination_service_target_consistent",
            ondelete="CASCADE",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    target_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("targets.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    source_service_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        index=True,
        nullable=False,
    )
    destination_service_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        index=True,
        nullable=False,
    )
    observed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
    )
    provenance: Mapped[str] = mapped_column(String(64), nullable=False)
    evidence_source: Mapped[str] = mapped_column(String(200), nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float, nullable=True)

    target: Mapped[Target] = relationship(back_populates="dependency_edges")
    source_service: Mapped[Service] = relationship(foreign_keys=[source_service_id])
    destination_service: Mapped[Service] = relationship(foreign_keys=[destination_service_id])


class Incident(TimestampMixin, Base):
    """Incident investigation record (contains NO ground-truth evaluation labels)."""

    __tablename__ = "incidents"
    __table_args__ = (
        CheckConstraint(_sql_in("status", INCIDENT_STATUSES), name="valid_status"),
        CheckConstraint(
            "window_end IS NULL OR window_end >= window_start",
            name="valid_window",
        ),
        UniqueConstraint("id", "target_id", name="uq_incidents_id_target_id"),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    target_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("targets.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    severity: Mapped[str] = mapped_column(String(32), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="open")
    correlation_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    window_end: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    target: Mapped[Target] = relationship(back_populates="incidents")
    hypotheses: Mapped[list[Hypothesis]] = relationship(
        back_populates="incident",
        cascade="all, delete-orphan",
        passive_deletes=True,
        foreign_keys="Hypothesis.incident_id",
    )
    evidence_items: Mapped[list[Evidence]] = relationship(
        back_populates="incident",
        cascade="all, delete-orphan",
        passive_deletes=True,
        foreign_keys="Evidence.incident_id",
    )
    reports: Mapped[list[Report]] = relationship(
        back_populates="incident",
        cascade="all, delete-orphan",
        passive_deletes=True,
        foreign_keys="Report.incident_id",
    )
    audit_events: Mapped[list[AuditEvent]] = relationship(
        back_populates="incident",
        foreign_keys="AuditEvent.incident_id",
        passive_deletes=True,
    )
    approval_decisions: Mapped[list[ApprovalDecision]] = relationship(
        back_populates="incident",
        cascade="all, delete-orphan",
        passive_deletes=True,
        foreign_keys="ApprovalDecision.incident_id",
    )


class Hypothesis(TimestampMixin, Base):
    """Candidate root-cause hypothesis linked to an incident."""

    __tablename__ = "hypotheses"
    __table_args__ = (
        UniqueConstraint("incident_id", "title", name="incident_id_title"),
        UniqueConstraint("id", "incident_id", name="uq_hypotheses_id_incident_id"),
        UniqueConstraint("id", "target_id", name="uq_hypotheses_id_target_id"),
        CheckConstraint(_sql_in("status", HYPOTHESIS_STATUSES), name="valid_status"),
        CheckConstraint(
            "raw_score IS NULL OR (raw_score >= 0.0 AND raw_score <= 1.0)",
            name="raw_score_bounds",
        ),
        ForeignKeyConstraint(
            ["incident_id", "target_id"],
            ["incidents.id", "incidents.target_id"],
            name="fk_hypotheses_incident_target_consistent",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["suspected_service_id", "target_id"],
            ["services.id", "services.target_id"],
            name="fk_hypotheses_suspected_service_target_consistent",
            ondelete="SET NULL (suspected_service_id)",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    incident_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        index=True,
        nullable=False,
    )
    suspected_service_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    target_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(250), nullable=False)
    category: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(String(32), index=True, nullable=False, default="proposed")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    expected_observations: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    raw_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    component_scores: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)

    incident: Mapped[Incident] = relationship(
        back_populates="hypotheses",
        foreign_keys=[incident_id],
    )
    suspected_service: Mapped[Service | None] = relationship(foreign_keys=[suspected_service_id])
    evidence_items: Mapped[list[Evidence]] = relationship(
        back_populates="hypothesis",
        foreign_keys="Evidence.hypothesis_id",
        passive_deletes=True,
    )


class Evidence(TimestampMixin, Base):
    """Source-linked evidence supporting, contradicting, or contextualizing a hypothesis."""

    __tablename__ = "evidence"
    __table_args__ = (
        CheckConstraint(_sql_in("stance", EVIDENCE_STANCES), name="valid_stance"),
        ForeignKeyConstraint(
            ["incident_id", "target_id"],
            ["incidents.id", "incidents.target_id"],
            name="fk_evidence_incident_target_consistent",
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["hypothesis_id", "incident_id"],
            ["hypotheses.id", "hypotheses.incident_id"],
            name="fk_evidence_hypothesis_incident_consistent",
            ondelete="SET NULL (hypothesis_id)",
        ),
        ForeignKeyConstraint(
            ["telemetry_event_id", "target_id"],
            ["telemetry_events.id", "telemetry_events.target_id"],
            name="fk_evidence_telemetry_target_consistent",
            ondelete="RESTRICT",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    incident_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        index=True,
        nullable=False,
    )
    hypothesis_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        index=True,
        nullable=True,
    )
    telemetry_event_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        index=True,
        nullable=True,
    )
    target_id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), index=True, nullable=False)
    stance: Mapped[str] = mapped_column(String(32), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    incident: Mapped[Incident] = relationship(
        back_populates="evidence_items",
        foreign_keys=[incident_id],
    )
    hypothesis: Mapped[Hypothesis | None] = relationship(
        back_populates="evidence_items",
        foreign_keys=[hypothesis_id],
    )
    telemetry_event: Mapped[TelemetryEventRecord | None] = relationship(
        foreign_keys=[telemetry_event_id]
    )


class Report(TimestampMixin, Base):
    """Versioned deterministic diagnosis report (LLM metadata optional and non-authoritative)."""

    __tablename__ = "reports"
    __table_args__ = (
        UniqueConstraint("incident_id", "version", name="incident_id_version"),
        UniqueConstraint("id", "incident_id", name="uq_reports_id_incident_id"),
        CheckConstraint(_sql_in("diagnosis_status", DIAGNOSIS_STATUSES), name="valid_status"),
        CheckConstraint("version >= 1", name="positive_version"),
        CheckConstraint(
            "confidence_score IS NULL OR (confidence_score >= 0.0 AND confidence_score <= 1.0)",
            name="confidence_bounds",
        ),
        ForeignKeyConstraint(
            ["selected_hypothesis_id", "incident_id"],
            ["hypotheses.id", "hypotheses.incident_id"],
            name="fk_reports_selected_hypothesis_incident_consistent",
            ondelete="SET NULL (selected_hypothesis_id)",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    incident_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("incidents.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    diagnosis_status: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    selected_cause: Mapped[str | None] = mapped_column(String(250), nullable=True)
    selected_hypothesis_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        nullable=True,
    )
    confidence_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    calibration_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    formula_version: Mapped[str] = mapped_column(String(64), nullable=False)
    component_scores: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    supporting_evidence_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    contradicting_evidence_ids: Mapped[list[str]] = mapped_column(
        JSONB,
        nullable=False,
        default=list,
    )
    alternatives_ruled_out: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    timeline: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    blast_radius: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    impact: Mapped[str | None] = mapped_column(Text, nullable=True)
    missing_information: Mapped[list[Any]] = mapped_column(JSONB, nullable=False, default=list)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    llm_explanation_metadata: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    incident: Mapped[Incident] = relationship(
        back_populates="reports",
        foreign_keys=[incident_id],
    )
    selected_hypothesis: Mapped[Hypothesis | None] = relationship(
        foreign_keys=[selected_hypothesis_id]
    )
    approval_decisions: Mapped[list[ApprovalDecision]] = relationship(
        back_populates="report",
        foreign_keys="ApprovalDecision.report_id",
        passive_deletes=True,
    )


class AuditEvent(TimestampMixin, Base):
    """Audit log distinguishing target operations from platform-internal database writes."""

    __tablename__ = "audit_events"
    __table_args__ = (
        CheckConstraint(_sql_in("scope", AUDIT_SCOPES), name="valid_scope"),
        CheckConstraint(_sql_in("category", AUDIT_CATEGORIES), name="valid_category"),
        Index("ix_audit_events_scope_category", "scope", "category"),
        CheckConstraint(
            "incident_id IS NULL OR target_id IS NOT NULL",
            name="incident_requires_target",
        ),
        ForeignKeyConstraint(
            ["incident_id", "target_id"],
            ["incidents.id", "incidents.target_id"],
            name="fk_audit_events_incident_target_consistent",
            ondelete="SET NULL (incident_id)",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    incident_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        index=True,
        nullable=True,
    )
    target_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("targets.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    scope: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    adapter_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    operation: Mapped[str] = mapped_column(String(120), nullable=False)
    resource: Mapped[str | None] = mapped_column(String(250), nullable=True)
    allowed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(String(128), index=True, nullable=True)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
    )

    incident: Mapped[Incident | None] = relationship(
        back_populates="audit_events",
        foreign_keys=[incident_id],
    )
    target: Mapped[Target | None] = relationship(back_populates="audit_events")


class ApprovalDecision(TimestampMixin, Base):
    """Advisory, record-keeping-only human approval decisions (never executes changes)."""

    __tablename__ = "approval_decisions"
    __table_args__ = (
        CheckConstraint(_sql_in("decision", APPROVAL_DECISIONS), name="valid_decision"),
        ForeignKeyConstraint(
            ["report_id", "incident_id"],
            ["reports.id", "reports.incident_id"],
            name="fk_approval_decisions_report_incident_consistent",
            ondelete="SET NULL (report_id)",
        ),
    )

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True, default=uuid4)
    incident_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("incidents.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    report_id: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        index=True,
        nullable=True,
    )
    package_version: Mapped[str] = mapped_column(String(64), nullable=False)
    decision: Mapped[str] = mapped_column(String(32), nullable=False)
    approver: Mapped[str] = mapped_column(String(150), nullable=False)
    rationale: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    incident: Mapped[Incident] = relationship(
        back_populates="approval_decisions",
        foreign_keys=[incident_id],
    )
    report: Mapped[Report | None] = relationship(
        back_populates="approval_decisions",
        foreign_keys=[report_id],
    )
