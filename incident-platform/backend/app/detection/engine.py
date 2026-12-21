"""Deterministic Phase 4A incident detection over persisted telemetry only."""

from __future__ import annotations

import re
import hashlib
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import MetaData, Table, and_, func, select, text
from sqlalchemy.orm import Session

from app.db.models import Incident, TelemetryEventRecord


MIN_METRIC_SAMPLES = 3
SUSTAINED_WINDOW = timedelta(minutes=5)
ERROR_WINDOW = timedelta(minutes=5)
CORRELATION_WINDOW = timedelta(minutes=5)
# Configurable MVP policy constants. Connection thresholds are fractions of
# reported pool capacity; error-rate thresholds are ratios.
CONNECTION_HIGH = 0.90
CONNECTION_CRITICAL = 0.95
ERROR_RATE_HIGH = 0.05
ERROR_RATE_CRITICAL = 0.10
ERROR_PATTERNS = (
    re.compile(r"remaining connection slots", re.IGNORECASE),
    re.compile(r"connection (pool|limit).*(exhaust|saturat|full)", re.IGNORECASE),
    re.compile(r"too many connections", re.IGNORECASE),
)


@dataclass(frozen=True)
class Finding:
    category: str
    severity: str
    service_id: UUID
    occurred_at: datetime
    reason: str
    events: tuple[TelemetryEventRecord, ...]
    metric_name: str | None = None


_CATEGORY_CODES = {"sustained_metric_threshold": "smt"}


def _category_code(category: str) -> str:
    return _CATEGORY_CODES.get(category, category)


def _key_prefix(target_id: UUID, service_id: UUID, category: str, metric_name: str | None = None, *, legacy: bool = False) -> str:
    encoded_category = _category_code(category)
    metric_part = f":m{hashlib.sha256(metric_name.encode()).hexdigest()[:12]}" if metric_name else ""
    return f"{'p4a' if legacy else 'p4'}:{target_id.hex}:{service_id.hex}:{encoded_category}{metric_part}:"


def _key(target_id: UUID, service_id: UUID, category: str, occurrence_id: UUID, metric_name: str | None = None) -> str:
    # UUID hex and compact category/metric tokens fit the 128-character column.
    return f"{_key_prefix(target_id, service_id, category, metric_name)}{occurrence_id.hex}"


def _evidence_table(session: Session) -> Table:
    # Reflection is intentional compatibility with the enforced 0001 schema.
    return Table("evidence", MetaData(), autoload_with=session.get_bind())


def _take_target_lock(session: Session, target_id: UUID) -> None:
    """Serialize detector transactions for one target without schema changes."""
    session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:lock_key, 0))"),
        {"lock_key": f"phase4a-detection:{target_id}"},
    )


def _health_status(event: TelemetryEventRecord) -> str | None:
    value = event.payload.get("health_status")
    return value if isinstance(value, str) else None


def _metric_threshold(event: TelemetryEventRecord, *, critical: bool = False) -> float | None:
    """Return an explicit supported threshold; unknown metrics are ignored."""
    if event.name == "pg_connections_active":
        pool_max = event.payload.get("pool_max")
        if isinstance(pool_max, (int, float)) and not isinstance(pool_max, bool) and pool_max > 0:
            return float(pool_max) * (CONNECTION_CRITICAL if critical else CONNECTION_HIGH)
    if event.name in {"error_rate", "error_rate_ratio"}:
        return ERROR_RATE_CRITICAL if critical else ERROR_RATE_HIGH
    return None


def _findings(events: list[TelemetryEventRecord]) -> list[Finding]:
    by_service: dict[UUID, list[TelemetryEventRecord]] = {}
    for event in events:
        if event.service_id is not None:
            by_service.setdefault(event.service_id, []).append(event)

    results: list[Finding] = []
    for service_id, service_events in by_service.items():
        health = [event for event in service_events if event.event_type == "service_health"]
        health_transition: Finding | None = None
        if len(health) >= 2:
            latest = health[-1]
            # Retain the transition while subsequent unhealthy samples arrive.
            baseline = next((i for i in range(len(health) - 2, -1, -1)
                             if _health_status(health[i]) == "healthy"), None)
            latest_status = _health_status(latest)
            if baseline is not None and latest_status in {"degraded", "unhealthy"}:
                episode = health[baseline:]
                severity = "critical" if any(_health_status(item) == "unhealthy" for item in episode) else "high"
                health_transition = Finding(
                    "service_health", severity, service_id, episode[1].occurred_at,
                    f"Service health transitioned from healthy to {latest_status}.", tuple(episode),
                )

        metrics: dict[str, list[TelemetryEventRecord]] = {}
        for event in service_events:
            if event.event_type == "metric" and event.numeric_value is not None and _metric_threshold(event) is not None:
                metrics.setdefault(event.name, []).append(event)
        for name, values in metrics.items():
            recent = values[-MIN_METRIC_SAMPLES:]
            if len(recent) == MIN_METRIC_SAMPLES:
                threshold = _metric_threshold(recent[-1])
                if (
                    threshold is not None
                    and recent[-1].occurred_at - recent[0].occurred_at <= SUSTAINED_WINDOW
                    and all(item.numeric_value is not None and item.numeric_value >= _metric_threshold(item) for item in recent)
                ):
                    critical_threshold = _metric_threshold(recent[-1], critical=True)
                    severity = "critical" if recent[-1].numeric_value >= critical_threshold else "high"
                    results.append(Finding(
                        "sustained_metric_threshold", severity, service_id, recent[-1].occurred_at,
                        f"{name} exceeded its configured threshold for {MIN_METRIC_SAMPLES} consecutive samples.", tuple(recent), name,
                    ))

        latest_healthy = next((item for item in reversed(health) if _health_status(item) == "healthy"), None)
        errors = [
            event for event in service_events
            if event.event_type == "log" and event.message and any(pattern.search(event.message) for pattern in ERROR_PATTERNS)
            and (latest_healthy is None or event.occurred_at > latest_healthy.occurred_at)
        ]
        recent_errors = errors[-2:]
        error_finding: Finding | None = None
        if len(recent_errors) == 2 and recent_errors[-1].occurred_at - recent_errors[0].occurred_at <= ERROR_WINDOW:
            error_finding = Finding(
                "repeated_error_log", "high", service_id, recent_errors[-1].occurred_at,
                "Repeated connection-capacity error logs were observed within five minutes.", tuple(recent_errors),
            )

        # Signals on the same service close in time are correlated as one incident;
        # their distinct findings retain their own event evidence and categories.
        if (
            health_transition
            and error_finding
            and health_transition.reason.endswith("unhealthy.")
            and all(any(pattern.search(event.message or "") for pattern in ERROR_PATTERNS) for event in error_finding.events)
            and abs(health_transition.occurred_at - error_finding.occurred_at) <= CORRELATION_WINDOW
        ):
            results.append(Finding(
                "service_health", health_transition.severity, service_id,
                max(health_transition.occurred_at, error_finding.occurred_at),
                f"{health_transition.reason} Related repeated error evidence: {error_finding.reason}",
                health_transition.events + error_finding.events,
            ))
        else:
            if health_transition:
                results.append(health_transition)
            if error_finding:
                results.append(error_finding)
    return results


def _latest_health_is_recovered(events: list[TelemetryEventRecord], service_id: UUID) -> TelemetryEventRecord | None:
    health = [event for event in events if event.service_id == service_id and event.event_type == "service_health"]
    if health and _health_status(health[-1]) == "healthy":
        return health[-1]
    return None


def _find_or_create_incident(session: Session, target_id: UUID, finding: Finding, occurrence_id: UUID) -> tuple[Incident, bool]:
    correlation_id = _key(target_id, finding.service_id, finding.category, occurrence_id, finding.metric_name)
    legacy_correlation_id = correlation_id.replace("p4:", "p4a:", 1)
    incident = session.scalars(select(Incident).where(Incident.correlation_id.in_((correlation_id, legacy_correlation_id)))).first()
    if incident is None:
        incident = Incident(
            target_id=target_id,
            title=f"{finding.category.replace('_', ' ')}: {finding.severity}",
            description=finding.reason,
            severity=finding.severity,
            status="open",
            correlation_id=correlation_id,
            window_start=finding.occurred_at,
        )
        session.add(incident)
        session.flush()
        return incident, True
    if incident.status != "closed" and finding.severity == "critical":
        incident.severity = finding.severity
    return incident, False


def _condition_incidents(session: Session, target_id: UUID, finding: Finding) -> list[Incident]:
    prefix = (_key_prefix(target_id, finding.service_id, finding.category, finding.metric_name),
              _key_prefix(target_id, finding.service_id, finding.category, finding.metric_name, legacy=True))
    return list(session.scalars(select(Incident).where(
        Incident.target_id == target_id,
        Incident.correlation_id.like(prefix[0] + "%") | Incident.correlation_id.like(prefix[1] + "%"),
    ).order_by(Incident.created_at.desc())).all())


def _active_incident(session: Session, target_id: UUID, finding: Finding) -> Incident | None:
    for incident in _condition_incidents(session, target_id, finding):
        if incident.status != "closed" and incident.window_start <= finding.occurred_at:
            return incident
    return None


def _condition_recovery(incident: Incident, events: list[TelemetryEventRecord]) -> TelemetryEventRecord | None:
    """Find explicit recovery after the incident started, scoped to its condition."""
    parts = (incident.correlation_id or "").split(":")
    if len(parts) not in {5, 6} or parts[0] not in {"p4", "p4a"}:
        return None
    relevant = [event for event in events if event.service_id is not None
                and event.service_id.hex == parts[2] and event.occurred_at > incident.window_start]
    if parts[3] == "service_health":
        return next((event for event in relevant if event.event_type == "service_health"
                     and _health_status(event) == "healthy"), None)
    if parts[3] != "smt" or len(parts) != 6:
        return None  # Legacy metric IDs without identity cannot be safely resolved.
    normal: list[TelemetryEventRecord] = []
    for event in relevant:
        if event.event_type != "metric" or f"m{hashlib.sha256(event.name.encode()).hexdigest()[:12]}" != parts[4]:
            continue
        threshold = _metric_threshold(event)
        if threshold is None or event.numeric_value is None or event.numeric_value >= threshold:
            normal.clear()
            continue
        normal.append(event)
        normal = normal[-MIN_METRIC_SAMPLES:]
        if len(normal) == MIN_METRIC_SAMPLES and normal[-1].occurred_at - normal[0].occurred_at <= SUSTAINED_WINDOW:
            return event
    return None


def _add_evidence_once(session: Session, incident: Incident, finding: Finding) -> int:
    table = _evidence_table(session)
    added = 0
    for event in finding.events:
        already_exists = session.scalar(select(func.count()).select_from(table).where(
            and_(table.c.incident_id == incident.id, table.c.telemetry_event_id == event.id)
        ))
        if already_exists:
            continue
        # Keep persistence and relationship checks in the existing repository.
        from app.db.repositories import EvidenceRepository

        EvidenceRepository(session).create(
            incident_id=incident.id,
            telemetry_event_id=event.id,
            stance="supporting",
            summary=finding.reason,
            details={"category": finding.category, "service_id": str(finding.service_id), "metric_name": finding.metric_name, "rule": "phase4a"},
            observed_at=event.occurred_at,
        )
        added += 1
    return added


def detect_for_target(session: Session, target_id: UUID) -> dict[str, object]:
    """Run detection atomically for a target and return only internal IDs/counts."""
    _take_target_lock(session, target_id)
    events = list(session.scalars(
        select(TelemetryEventRecord).where(TelemetryEventRecord.target_id == target_id)
        .order_by(TelemetryEventRecord.occurred_at.desc(), TelemetryEventRecord.id.desc()).limit(5000)
    ).all())
    events.sort(key=lambda event: (event.occurred_at, event.id.hex))
    created: list[UUID] = []
    touched: list[UUID] = []
    evidence_added = 0
    # Resolve existing episodes before evaluating new findings, including recovery
    # followed by another breach between two detection runs.
    for incident in session.scalars(select(Incident).where(
        Incident.target_id == target_id, Incident.status != "closed",
        Incident.correlation_id.like("p4:%") | Incident.correlation_id.like("p4a:%"),
    )).all():
        recovery = _condition_recovery(incident, events)
        if recovery is not None:
            incident.status = "closed"
            incident.window_end = recovery.occurred_at
            touched.append(incident.id)
    session.flush()
    findings = _findings(events)
    # Correlation is decided from event identity before any incident is written.
    # Health transition + repeated matching connection errors is the sole MVP pair.
    processed: set[UUID] = set()
    for finding in findings:
        occurrence_id = finding.events[-1].id
        if all(event.id in processed for event in finding.events):
            continue
        if any(incident.status == "closed" and incident.window_end is not None
               and finding.occurred_at <= incident.window_end
               for incident in _condition_incidents(session, target_id, finding)):
            continue
        incident = _active_incident(session, target_id, finding)
        is_new = False
        if incident is None:
            incident, is_new = _find_or_create_incident(session, target_id, finding, occurrence_id)
        if incident.status == "closed":
            continue
        if finding.severity == "critical":
            incident.severity = "critical"
        processed.update(event.id for event in finding.events)
        if is_new:
            created.append(incident.id)
        if incident.id not in touched:
            touched.append(incident.id)
        evidence_added += _add_evidence_once(session, incident, finding)

    session.flush()
    return {"created_incident_ids": created, "touched_incident_ids": touched, "evidence_added": evidence_added, "finding_count": len(findings)}
