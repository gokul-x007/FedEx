"""Contract-compatible telemetry generator for Target A Shop API.

All generated events conform to the platform's Phase 2 universal telemetry contracts
(metric, log, trace, heartbeat, service_health, change) with is_simulated=True.
"""

from __future__ import annotations

from collections import deque
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

from app.config import ShopSettings
from app.db import PoolSnapshot


class TelemetryBuffer:
    """In-memory bounded ring buffer of contract-compatible simulated telemetry events."""

    def __init__(self, settings: ShopSettings) -> None:
        self._settings = settings
        self._events: deque[dict[str, Any]] = deque(maxlen=settings.max_telemetry_buffer)
        self._heartbeat_seq = 0
        self._total_requests = 0
        self._total_db_errors = 0
        self._last_latency_ms = 0.0

    @property
    def total_requests(self) -> int:
        return self._total_requests

    @property
    def total_db_errors(self) -> int:
        return self._total_db_errors

    @property
    def last_latency_ms(self) -> float:
        return self._last_latency_ms

    def _base(
        self,
        *,
        event_type: str,
        name: str,
        service_id: str | None,
        source: str,
        occurred_at: datetime | None = None,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        ts = (occurred_at or datetime.now(UTC)).astimezone(UTC)
        event: dict[str, Any] = {
            "event_id": str(uuid4()),
            "target_id": str(self._settings.target_id),
            "event_type": event_type,
            "name": name,
            "occurred_at": ts.isoformat(),
            "observed_at": datetime.now(UTC).isoformat(),
            "source": source,
            "provenance": {
                "is_simulated": True,
                "collector": "target-a-shop-api",
                "source_ref": "simulators/shop-api",
                "labels": {"target": "target-a", "environment": "simulated"},
            },
            "payload": payload or {},
        }
        if service_id is not None:
            event["service_id"] = service_id
        return event

    def record_metric(
        self,
        *,
        name: str,
        value: float,
        unit: str,
        service_id: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        event = self._base(
            event_type="metric",
            name=name,
            service_id=service_id,
            source=f"simulator:{self._settings.service_name}:metrics",
            payload=payload,
        )
        event["value"] = float(value)
        event["unit"] = unit
        self._events.append(event)
        return event

    def record_log(
        self,
        *,
        name: str,
        message: str,
        level: str,
        trace_id: str | None = None,
        span_id: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        event = self._base(
            event_type="log",
            name=name,
            service_id=str(self._settings.api_service_id),
            source=f"simulator:{self._settings.service_name}:logs",
            payload=payload,
        )
        event["message"] = message
        event["level"] = level
        if trace_id is not None:
            event["trace_id"] = trace_id
        if span_id is not None:
            event["span_id"] = span_id
        self._events.append(event)
        return event

    def record_trace(
        self,
        *,
        name: str,
        trace_id: str,
        span_id: str,
        parent_span_id: str | None,
        duration_ms: float,
        status: str,
        upstream_service: str,
        downstream_service: str,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        event = self._base(
            event_type="trace",
            name=name,
            service_id=str(self._settings.api_service_id),
            source=f"simulator:{self._settings.service_name}:otel",
            payload=payload,
        )
        event["trace_id"] = trace_id
        event["span_id"] = span_id
        event["parent_span_id"] = parent_span_id
        event["duration_ms"] = round(float(duration_ms), 3)
        event["status"] = status
        event["upstream_service"] = upstream_service
        event["downstream_service"] = downstream_service
        self._events.append(event)
        return event

    def record_heartbeat(self, *, alive: bool = True) -> dict[str, Any]:
        self._heartbeat_seq += 1
        event = self._base(
            event_type="heartbeat",
            name="shop_api_heartbeat",
            service_id=str(self._settings.api_service_id),
            source=f"simulator:{self._settings.service_name}:heartbeat",
            payload={"sequence": self._heartbeat_seq},
        )
        event["alive"] = alive
        event["interval_seconds"] = self._settings.heartbeat_interval_seconds
        event["sequence"] = self._heartbeat_seq
        self._events.append(event)
        return event

    def record_service_health(
        self,
        *,
        health_status: str,
        latency_ms: float,
        details: str,
        service_id: str | None = None,
    ) -> dict[str, Any]:
        event = self._base(
            event_type="service_health",
            name="shop_readiness",
            service_id=service_id or str(self._settings.api_service_id),
            source=f"simulator:{self._settings.service_name}:health",
            payload={"details": details},
        )
        event["health_status"] = health_status
        event["latency_ms"] = round(float(latency_ms), 3)
        event["details"] = details
        self._events.append(event)
        return event

    def record_change(
        self,
        *,
        name: str,
        change_type: str,
        summary: str,
        actor: str,
        revision: str | None = None,
        payload: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        event = self._base(
            event_type="change",
            name=name,
            service_id=str(self._settings.db_service_id),
            source=f"simulator:{self._settings.db_service_name}:changes",
            payload=payload,
        )
        event["change_type"] = change_type
        event["summary"] = summary
        event["actor"] = actor
        if revision is not None:
            event["revision"] = revision
        self._events.append(event)
        return event

    def observe_request(
        self,
        *,
        operation: str,
        trace_id: str,
        duration_ms: float,
        ok: bool,
        snapshot: PoolSnapshot,
        error_name: str | None = None,
    ) -> None:
        self._total_requests += 1
        self._last_latency_ms = duration_ms
        if not ok:
            self._total_db_errors += 1

        api_id = str(self._settings.api_service_id)
        db_id = str(self._settings.db_service_id)

        self.record_metric(
            name="http_request_duration_ms",
            value=duration_ms,
            unit="ms",
            service_id=api_id,
            payload={"operation": operation, "ok": ok},
        )
        self.record_metric(
            name="db_pool_checked_out",
            value=snapshot.checked_out,
            unit="connections",
            service_id=api_id,
            payload={"pool_size": snapshot.pool_size, "overflow": snapshot.overflow},
        )
        self.record_metric(
            name="db_connection_errors_total",
            value=self._total_db_errors,
            unit="count",
            service_id=db_id,
        )
        if snapshot.pg_active_connections is not None:
            self.record_metric(
                name="pg_active_connections",
                value=snapshot.pg_active_connections,
                unit="connections",
                service_id=db_id,
                payload={"max_connections": snapshot.pg_max_connections},
            )

        self.record_trace(
            name=operation,
            trace_id=trace_id,
            span_id=uuid4().hex[:16],
            parent_span_id=None,
            duration_ms=duration_ms,
            status="OK" if ok else "ERROR",
            upstream_service=self._settings.service_name,
            downstream_service=self._settings.db_service_name,
            payload={"error": error_name} if error_name else {},
        )

        if ok:
            self.record_log(
                name="shop_request",
                message=f"{operation} completed in {duration_ms:.2f}ms",
                level="INFO",
                trace_id=trace_id,
            )
        else:
            self.record_log(
                name="shop_db_error",
                message=(
                    f"Database connection acquisition failed during {operation}: "
                    f"{error_name or 'ConnectionError'}"
                ),
                level="ERROR",
                trace_id=trace_id,
                payload={"error_type": error_name or "ConnectionError"},
            )

    def list_events(self, *, event_type: str | None = None, limit: int = 200) -> list[dict[str, Any]]:
        items = list(self._events)
        if event_type is not None:
            items = [e for e in items if e["event_type"] == event_type]
        return items[-max(1, min(limit, self._settings.max_telemetry_buffer)) :]
