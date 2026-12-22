"""Bounded polling collector which submits only to the Phase 3A ingest API."""
from __future__ import annotations

import logging
import hashlib
import os
import signal
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import UUID
from sqlalchemy import select, text
from app.db.models import AuditEvent

import httpx

from app.adapters.target_a import AdapterError, ReadOnlyTargetAAdapters
from app.db import AuditEventRepository, DependencyEdgeRepository, ServiceRepository, get_session_factory

logger = logging.getLogger("platform.collection")
CAPABILITIES = ("read_metrics", "read_logs", "read_traces", "read_change_events", "read_heartbeats", "read_service_health")
TARGET_A_ID = UUID("11111111-1111-4111-8111-111111111111")
APPROVED_INGEST_URL = "http://backend:8000/api/v1/telemetry/events"

@dataclass
class CollectionResult:
    received: int = 0
    accepted: int = 0
    deduplicated: int = 0
    failures: int = 0

class TelemetryCollector:
    def __init__(self, adapters: ReadOnlyTargetAAdapters, ingest_url: str = APPROVED_INGEST_URL, batch_size: int = 100, audit_writer=None, dependency_writer=None) -> None:
        if ingest_url != APPROVED_INGEST_URL: raise ValueError("Telemetry ingestion destination is not approved.")
        self.adapters, self.ingest_url, self.batch_size = adapters, ingest_url, max(1, min(batch_size, 100))
        self.audit_writer = audit_writer or self._audit; self.last_status = "starting"
        self.dependency_writer = dependency_writer or self._persist_dependencies

    def _persist_dependencies(self, dependencies) -> None:
        if dependencies.target_id != TARGET_A_ID:
            raise AdapterError("Dependency target mismatch.")
        observed_at = datetime.now(UTC)
        with get_session_factory()() as session:
            services = ServiceRepository(session)
            for service in dependencies.services:
                registered = services.get_by_id(service.service_id)
                if registered is None or registered.target_id != TARGET_A_ID or registered.name != service.name:
                    raise AdapterError("Dependency service ownership mismatch.")
            repo = DependencyEdgeRepository(session)
            for edge in dependencies.edges:
                repo.record_observation(target_id=TARGET_A_ID, source_service_id=edge.source_service_id,
                    destination_service_id=edge.destination_service_id, observed_at=observed_at,
                    provenance=edge.provenance, evidence_source="target_a_observability_dependencies")
                # Store at most one actual observation per edge per UTC minute.
                # A transaction lock prevents concurrent collectors duplicating it.
                bucket = observed_at.replace(second=0, microsecond=0)
                identity = f"dependency:{TARGET_A_ID}:{edge.source_service_id}:{edge.destination_service_id}:{edge.provenance}:{bucket.isoformat()}"
                identity_key = "dependency:" + hashlib.sha256(identity.encode()).hexdigest()
                session.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:identity, 0))"), {"identity": identity})
                existing = session.scalar(select(AuditEvent.id).where(
                    AuditEvent.target_id == TARGET_A_ID, AuditEvent.operation == "dependency_observation",
                    AuditEvent.correlation_id == identity_key))
                if existing is None:
                    AuditEventRepository(session).record(scope="platform_internal", category="internal_db_write",
                        operation="dependency_observation", allowed=True, occurred_at=observed_at,
                        target_id=TARGET_A_ID, correlation_id=identity_key, details={
                            "source_service_id": str(edge.source_service_id), "destination_service_id": str(edge.destination_service_id),
                            "provenance": edge.provenance, "bucket": bucket.isoformat()})
            session.commit()

    def _audit(self, capability: str, category: str, details: dict[str, int | str]) -> None:
        try:
            with get_session_factory()() as session:
                AuditEventRepository(session).record(scope="target_operation", category=category, operation=capability, allowed=True, occurred_at=datetime.now(UTC), target_id=TARGET_A_ID, adapter_name="target_a_read_only", resource="telemetry_bridge", details=details)
                session.commit()
        except Exception:
            logger.warning("Collection audit persistence failed safely.")

    def poll_once(self) -> CollectionResult:
        result = CollectionResult()
        with httpx.Client(timeout=5.0, follow_redirects=False) as client:
            for capability in CAPABILITIES:
                try:
                    self.audit_writer(capability, "target_read_attempt", {"result":"started"})
                    events = self.adapters.read(capability, client)
                    result.received += len(events)
                    for start in range(0, len(events), self.batch_size):
                        response = client.post(self.ingest_url, json={"events": events[start:start + self.batch_size]})
                        if response.status_code not in (200, 201):
                            result.failures += 1
                            continue
                        body = response.json()
                        result.accepted += int(body.get("accepted_count", 0))
                        result.deduplicated += int(body.get("deduplicated_count", 0))
                    self.audit_writer(capability, "target_read_success", {"result":"success", "events":len(events)})
                except (AdapterError, httpx.HTTPError, ValueError):
                    result.failures += 1
                    self.audit_writer(capability, "target_read_failure", {"result":"failed", "failure_category":"source_or_ingest"})
                    logger.warning("Collection source failed safely: %s", capability)
            try:
                self.audit_writer("read_dependencies", "target_read_attempt", {"result": "started"})
                dependencies = self.adapters.read_dependencies(client)
                self.dependency_writer(dependencies)
                self.audit_writer("read_dependencies", "target_read_success", {"result": "success", "edges": len(dependencies.edges)})
            except Exception as exc:
                result.failures += 1
                self.audit_writer("read_dependencies", "target_read_failure", {"result": "failed", "failure_category": "source_or_persistence"})
                logger.warning("Dependency collection failed safely (%s).", type(exc).__name__)
        self.last_status = "degraded" if result.failures else "healthy"
        return result

def run() -> None:
    logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
    interval = max(1.0, float(os.getenv("COLLECTION_INTERVAL_SECONDS", "10")))
    collector = TelemetryCollector(
        ReadOnlyTargetAAdapters(os.getenv("TELEMETRY_BRIDGE_URL", "http://telemetry-bridge:8010")),
        os.getenv("TELEMETRY_INGEST_URL", APPROVED_INGEST_URL),
        int(os.getenv("COLLECTION_BATCH_SIZE", "100")),
    )
    running = True
    def stop(*_: object) -> None:
        nonlocal running
        running = False
    signal.signal(signal.SIGTERM, stop); signal.signal(signal.SIGINT, stop)
    while running:
        outcome = collector.poll_once()
        logger.info("collection received=%s accepted=%s deduplicated=%s failures=%s", outcome.received, outcome.accepted, outcome.deduplicated, outcome.failures)
        for _ in range(int(interval * 10)):
            if not running: break
            time.sleep(0.1)

if __name__ == "__main__": run()
