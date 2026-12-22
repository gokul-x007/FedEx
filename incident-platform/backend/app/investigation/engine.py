"""Bounded, deterministic investigation of internal telemetry."""
from __future__ import annotations

import re
import hashlib
from datetime import UTC, datetime, timedelta
from typing import Protocol
from uuid import UUID, uuid4

from sqlalchemy import or_, select, text, func, extract
from sqlalchemy.orm import Session

from app.db.models import AuditEvent, DependencyEdge, Evidence, Hypothesis, Incident, Service, TelemetryEventRecord
from app.db.repositories import AuditEventRepository, EvidenceRepository, HypothesisRepository
from app.models.metric_normalization import connection_capacity
from app.core.config import get_settings
from app.investigation.groq import generate as groq_generate
from app.investigation.gemini import generate as gemini_generate

WINDOW = timedelta(minutes=15)
MAX_EVENTS = 500
RULE_VERSION = "phase4b-evidence-v4"
STAGES = ("understand", "plan", "retrieve", "timeline", "hypothesize", "evaluate", "diagnose")
CAPACITY = re.compile(r"remaining connection slots|too many connections|connection (?:pool|limit).*(?:exhaust|saturat|full)", re.I)


class ExplanationProvider(Protocol):
    """Future providers may explain structured findings; they cannot execute tools."""

    def generate_hypotheses(self, observations: dict) -> list[dict]: ...
    def explain(self, findings: dict) -> str: ...


def _provider_advisory(session: Session, incident: Incident, fingerprint: str, hypotheses: list[dict], status: str) -> tuple[dict | None, str]:
    """Reserve a conservative daily allowance in a separate committed transaction."""
    settings = get_settings()
    provider = settings.llm_provider
    if provider not in {"groq", "gemini"}:
        return None, "provider_disabled"
    if not getattr(settings, f"{provider}_api_key") or not getattr(settings, f"{provider}_model"):
        return None, "missing_configuration"
    # Request contains at most 40 UUIDs and fixed instructions. Reserve 4096
    # units plus the configured output cap, independent of provider accounting.
    reserved_tokens = 4096 + getattr(settings, f"{provider}_max_tokens")
    now = datetime.now(UTC)
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    key = f"llm:{incident.id}:{fingerprint}"
    with Session(session.get_bind()) as budget:
        budget.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": "phase4b:provider-budget"})
        existing = budget.scalar(select(AuditEvent.id).where(AuditEvent.operation == "phase4b_provider_attempt", AuditEvent.correlation_id == key))
        rows = budget.scalars(select(AuditEvent).where(AuditEvent.operation == "phase4b_provider_attempt", AuditEvent.occurred_at >= day, AuditEvent.occurred_at < day + timedelta(days=1))).all()
        if existing:
            return None, "snapshot_already_attempted"
        if len(rows) >= settings.llm_daily_request_budget or sum(row.details.get("reserved_tokens", 0) for row in rows) + reserved_tokens > settings.llm_daily_token_budget:
            return None, "budget_exhausted"
        AuditEventRepository(budget).record(scope="platform_internal", category="internal_db_write", operation="phase4b_provider_attempt",
            allowed=True, occurred_at=now, incident_id=incident.id, correlation_id=key,
            details={"provider": provider, "reserved_tokens": reserved_tokens})
        budget.commit()
    result = (groq_generate if provider == "groq" else gemini_generate)(settings, hypotheses, status)
    return result, "validated_advisory" if result else "provider_failure_or_invalid_output"


def latest(session: Session, incident_id: UUID) -> dict | None:
    row = session.scalars(select(AuditEvent).where(
        AuditEvent.incident_id == incident_id, AuditEvent.operation == "phase4b_investigation",
    ).order_by(AuditEvent.created_at.desc(), AuditEvent.id.desc()).limit(1)).first()
    return row.details if row else None


def investigate(session: Session, incident_id: UUID, *, refresh: bool = False) -> dict | None:
    session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key": f"phase4b:{incident_id}"})
    incident = session.get(Incident, incident_id)
    if incident is None:
        return None
    previous = latest(session, incident_id)
    if previous is not None and not refresh:
        return previous

    refs = session.execute(select(Evidence.telemetry_event_id).where(Evidence.incident_id == incident.id,
                           Evidence.hypothesis_id.is_(None), Evidence.telemetry_event_id.is_not(None)).limit(MAX_EVENTS)).scalars().all()
    cited = session.scalars(select(TelemetryEventRecord).where(TelemetryEventRecord.id.in_(refs),
                            TelemetryEventRecord.target_id == incident.target_id).limit(MAX_EVENTS)).all()
    services = {event.service_id for event in cited if event.service_id is not None}
    start = incident.window_start - WINDOW
    end = (incident.window_end or incident.window_start) + WINDOW
    edges = session.scalars(select(DependencyEdge).where(DependencyEdge.target_id == incident.target_id,
        or_(DependencyEdge.source_service_id.in_(services), DependencyEdge.destination_service_id.in_(services)))
        .order_by(DependencyEdge.observed_at.desc()).limit(100)).all() if services else []
    observations = session.scalars(select(AuditEvent).where(
        AuditEvent.target_id == incident.target_id, AuditEvent.operation == "dependency_observation",
        AuditEvent.scope == "platform_internal", AuditEvent.category == "internal_db_write",
        AuditEvent.occurred_at >= start, AuditEvent.occurred_at <= end,
    ).order_by(AuditEvent.occurred_at.desc(), AuditEvent.id.desc()).limit(500)).all() if services else []
    edge_observations = {}
    for edge in edges:
        matches = [obs for obs in observations if obs.details.get("source_service_id") == str(edge.source_service_id)
                   and obs.details.get("destination_service_id") == str(edge.destination_service_id)
                   and obs.details.get("provenance") == edge.provenance]
        if matches:
            edge_observations[edge.id] = min(matches, key=lambda obs: (abs(obs.occurred_at - incident.window_start), obs.occurred_at, obs.id))
        elif start <= edge.observed_at <= end:
            edge_observations[edge.id] = None
    edges = [edge for edge in edges if edge.id in edge_observations]
    related = set(services)
    for edge in edges:
        related.update((edge.source_service_id, edge.destination_service_id))
    events = []
    if related:
        # Per-type budgets prevent frequent health samples from hiding logs or traces.
        # Prefer events closest to the incident onset, with a stable ID tie-break.
        for kind in ("metric", "log", "trace", "service_health", "change"):
            events.extend(session.scalars(select(TelemetryEventRecord).where(
                TelemetryEventRecord.target_id == incident.target_id,
                TelemetryEventRecord.occurred_at >= start, TelemetryEventRecord.occurred_at <= end,
                TelemetryEventRecord.service_id.in_(related), TelemetryEventRecord.event_type == kind,
            ).order_by(func.abs(extract("epoch", TelemetryEventRecord.occurred_at - incident.window_start)),
                       TelemetryEventRecord.occurred_at, TelemetryEventRecord.id).limit(MAX_EVENTS // 5)).all())
    events.sort(key=lambda event: (event.occurred_at, event.id.hex))
    fingerprint = hashlib.sha256("|".join([RULE_VERSION] + sorted([str(e.id) for e in events] + [str(e.id) for e in edges] + [str(obs.id) for obs in edge_observations.values() if obs])).encode()).hexdigest()
    if previous is not None and previous.get("evidence_fingerprint") == fingerprint:
        return previous
    run_id = str(uuid4())
    audit = AuditEventRepository(session)
    for stage in STAGES[:2]:
        audit.record(scope="platform_internal", category="internal_db_write", operation="phase4b_stage", allowed=True,
                     incident_id=incident.id, occurred_at=datetime.now(UTC), details={"stage": stage, "run_id": run_id})
    timeline = [{"telemetry_id": str(e.id), "event_id": str(e.event_id), "service_id": str(e.service_id),
                 "type": e.event_type, "name": e.name, "occurred_at": e.occurred_at.isoformat(),
                 "source": e.source, "is_simulated": e.is_simulated} for e in events]
    historical = session.scalars(select(Incident.id).join(Evidence, Evidence.incident_id == Incident.id)
        .join(TelemetryEventRecord, TelemetryEventRecord.id == Evidence.telemetry_event_id)
        .where(Incident.target_id == incident.target_id, TelemetryEventRecord.target_id == incident.target_id,
        TelemetryEventRecord.service_id.in_(services), Incident.id != incident.id, Incident.window_start < incident.window_start)
        .group_by(Incident.id, Incident.window_start)
        .order_by(Incident.window_start.desc()).limit(20)).all()
    capacity_logs = [e for e in events if e.event_type == "log" and e.message and CAPACITY.search(e.message)]
    acquisition_logs = [e for e in events if e.event_type == "log" and e.message
                        and "connection acquisition failed" in e.message.lower()]
    metrics = [e for e in events if e.event_type == "metric"
               and (capacity := connection_capacity(e.name, e.numeric_value, e.unit, e.payload)) is not None
               and capacity.value >= .9 * capacity.limit]
    trace_errors = [e for e in events if e.event_type == "trace" and e.payload.get("error")]
    healthy = [e for e in events if e.event_type == "service_health" and e.payload.get("health_status") == "healthy"
               and e.occurred_at >= incident.window_start and (incident.window_end is None or e.occurred_at < incident.window_end)]
    linked = {(edge.source_service_id, edge.destination_service_id):
              (edge_observations[edge.id].occurred_at if edge_observations[edge.id] else edge.observed_at)
              for edge in edges}
    def recently_linked(source: UUID, destination: UUID, at: datetime) -> bool:
        observed_at = linked.get((source, destination))
        return observed_at is not None and abs(observed_at - at) <= timedelta(minutes=5)
    pairs = [(log, metric) for log in capacity_logs for metric in metrics
             if abs(log.occurred_at - metric.occurred_at) <= timedelta(minutes=5)
             and (log.service_id == metric.service_id or recently_linked(log.service_id, metric.service_id, log.occurred_at))]
    health_abnormal = [e for e in events if e.event_type == "service_health" and e.payload.get("health_status") in ("degraded", "unhealthy")]
    rich_pairs = []
    for log in acquisition_logs:
        for metric in metrics:
            same_series = [m for m in events if m.event_type == "metric" and m.service_id == metric.service_id
                           and m.name == metric.name and abs(m.occurred_at - log.occurred_at) <= timedelta(minutes=5)]
            sustained = any(
                all((capacity := connection_capacity(m.name, m.numeric_value, m.unit, m.payload)) is not None
                    and capacity.value >= .9 * capacity.limit for m in same_series[i:i+3])
                and same_series[i+2].occurred_at - same_series[i].occurred_at <= timedelta(minutes=5)
                for i in range(len(same_series) - 2)
            )
            if (recently_linked(log.service_id, metric.service_id, log.occurred_at) and sustained
                and abs(log.occurred_at - metric.occurred_at) <= timedelta(minutes=5)
                and any(t.service_id == log.service_id and abs(t.occurred_at - log.occurred_at) <= timedelta(minutes=5) for t in trace_errors)
                and any(h.service_id == log.service_id and abs(h.occurred_at - log.occurred_at) <= timedelta(minutes=5) for h in health_abnormal)):
                rich_pairs.append((log, metric))
    corroborated = bool(pairs or rich_pairs)
    corroborating = pairs or rich_pairs
    groups = [
        ("Connection capacity pressure", "capacity", capacity_logs + metrics + (acquisition_logs + trace_errors + health_abnormal if rich_pairs else []), healthy,
         ["Independent capacity metric" if not metrics else None, "Capacity-specific error or sustained saturation with dependent errors, trace and degraded health" if not corroborated else None]),
        ("Service availability disruption", "availability", health_abnormal + acquisition_logs + trace_errors, healthy,
         ["Independent causal evidence"]),
    ]
    hypotheses = []
    for title, category, supporting, contradicting, missing in groups:
        if not supporting:
            continue
        # Separate evidence classes are required for a supported diagnosis.
        score = min(1.0, max(0.0, (0.35 if supporting else 0) + (0.35 if category == "capacity" and corroborated else 0) - (0.15 if contradicting else 0)))
        missing = [item for item in missing if item]
        hypothesis = HypothesisRepository(session).create(incident_id=incident.id, title=f"{title} [{run_id}]", category=category,
            suspected_service_id=next(iter(sorted(services, key=str)), None), description="Observed evidence is compatible with this hypothesis; causation is not confirmed.")
        hypothesis.raw_score = score
        hypothesis.component_scores = {"support": 0.35, "independent_corroboration": 0.35 if category == "capacity" and corroborated else 0,
                                       "corroboration_rule": "sustained_saturation_dependency_acquisition_trace_health" if category == "capacity" and rich_pairs and not pairs else ("capacity_log_and_metric" if category == "capacity" and pairs else "none"),
                                       "contradiction_penalty": 0.15 if contradicting else 0, "missing": missing}
        evidence_ids = {"supporting": [], "contradicting": []}
        for stance, rows in (("supporting", supporting), ("contradicting", contradicting)):
            for event in rows:
                item = EvidenceRepository(session).create(incident_id=incident.id, hypothesis_id=hypothesis.id,
                    telemetry_event_id=event.id, stance=stance, summary=f"{stance.capitalize()} observation for {title}.",
                    observed_at=event.occurred_at, details={"rule": "phase4b", "event_type": event.event_type})
                evidence_ids[stance].append(str(item.id))
        hypotheses.append({"id": str(hypothesis.id), "title": title, "category": category, "confidence": score,
                           "affected_component": str(hypothesis.suspected_service_id) if hypothesis.suspected_service_id else None,
                           "supporting_evidence_ids": evidence_ids["supporting"], "contradictory_evidence_ids": evidence_ids["contradicting"],
                           "missing_evidence": missing, "explanation": "Uncalibrated heuristic: 0.35 for observations; up to 0.35 for independent corroboration; minus 0.15 for contradictory health.",
                           "confidence_components": hypothesis.component_scores})
    hypotheses.sort(key=lambda h: (-h["confidence"], h["title"]))
    selected = hypotheses[0] if hypotheses and hypotheses[0]["confidence"] >= .7 and (len(hypotheses) == 1 or hypotheses[0]["confidence"] > hypotheses[1]["confidence"]) else None
    provider_output, provider_reason = _provider_advisory(session, incident, fingerprint, hypotheses, "diagnosed" if selected else "inconclusive")
    audit.record(scope="platform_internal", category="internal_db_write", operation="phase4b_provider_result", allowed=True,
                 incident_id=incident.id, occurred_at=datetime.now(UTC), details={"provider": get_settings().llm_provider, "reason": provider_reason})
    chain = []
    if selected and selected["category"] == "capacity" and corroborating:
        log, metric = corroborating[0]
        chain = [{"service_id": str(metric.service_id), "condition": "Elevated observed connection utilization",
                  "start": metric.occurred_at.isoformat(), "end": metric.occurred_at.isoformat(),
                  "telemetry_ids": [str(metric.id)], "relationship": "observed", "explanation": "A capacity metric crossed the configured threshold."},
                 {"service_id": str(log.service_id), "condition": "Connection acquisition error" if rich_pairs and not pairs else "Connection-capacity error",
                  "start": log.occurred_at.isoformat(), "end": log.occurred_at.isoformat(),
                  "telemetry_ids": [str(log.id), str(metric.id)], "relationship": "inferred",
                  "explanation": "The nearby error and utilization observation are compatible; timing and dependency are not proof of cause."}]
    recovery = []
    if incident.window_end is not None:
        recovery = [{"service_id": str(e.service_id), "condition": "healthy service observation",
                     "occurred_at": e.occurred_at.isoformat(), "telemetry_id": str(e.id)}
                    for e in events if e.service_id in services and e.event_type == "service_health"
                    and e.occurred_at >= incident.window_end and e.payload.get("health_status") == "healthy"][:20]
    result = {"incident_id": str(incident.id), "run_id": run_id, "evidence_fingerprint": fingerprint, "status": "diagnosed" if selected else "inconclusive",
              "root_cause": selected["title"] if selected else None, "confidence": selected["confidence"] if selected else 0.0,
              "affected_services": [str(x) for x in sorted(services, key=str)], "timeline": timeline,
              "dependencies": [{"source_service_id": str(e.source_service_id), "destination_service_id": str(e.destination_service_id), "provenance": e.provenance,
                                "observed_at": (edge_observations[e.id].occurred_at if edge_observations[e.id] else e.observed_at).isoformat(),
                                "observation_id": str(edge_observations[e.id].id) if edge_observations[e.id] else None} for e in edges],
              "historical_incident_ids": [str(x) for x in historical], "causal_chain": chain, "recovery_observations": recovery,
              "supporting_evidence_ids": selected["supporting_evidence_ids"] if selected else [], "hypotheses": hypotheses,
              "missing_evidence": sorted({item for hypothesis in hypotheses for item in hypothesis["missing_evidence"]}) if hypotheses else ["Relevant causal observations"],
              "contradictory_evidence_ids": sorted({item for hypothesis in hypotheses for item in hypothesis["contradictory_evidence_ids"]}),
              "provider_status": "validated_advisory" if provider_output else "deterministic_fallback", "provider_reason": provider_reason,
              "provider_output": provider_output,
              "limitations": ["Temporal association alone does not establish causation.", "Confidence is an uncalibrated MVP heuristic.", "Results are a bounded snapshot; no target operations were performed.", "Dependency links are unavailable." if not edges else "Only persisted adjacent dependencies were considered."] + (["LLM provider unavailable or unconfigured; deterministic evaluation used."] if not provider_output else []),
              "stages": list(STAGES), "window_start": start.isoformat(), "window_end": end.isoformat()}
    for stage in STAGES[2:]:
        audit.record(scope="platform_internal", category="internal_db_write", operation="phase4b_stage", allowed=True,
                     incident_id=incident.id, occurred_at=datetime.now(UTC), details={"stage": stage, "run_id": run_id})
    audit.record(scope="platform_internal", category="internal_db_write", operation="phase4b_investigation", allowed=True,
                 incident_id=incident.id, occurred_at=datetime.now(UTC), details=result)
    return result
