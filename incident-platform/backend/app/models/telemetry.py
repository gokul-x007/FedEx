"""Universal Pydantic v2 telemetry contracts for the platform (Phase 2).

Supports six event types:
- metric
- log
- trace
- heartbeat
- service_health
- change

All timestamps must be timezone-aware and are normalized to UTC.
Secret-bearing keys are rejected from provenance labels and payloads.
"""

from __future__ import annotations

import math
from datetime import UTC, datetime
from typing import Annotated, Any, Literal
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, field_validator

TelemetryEventType = Literal[
    "metric",
    "log",
    "trace",
    "heartbeat",
    "service_health",
    "change",
]

# Explicit credential key names rejected anywhere in labels or structured payloads.
# Kept targeted so benign keys (e.g., token_count, auth_latency_ms) remain valid.
_FORBIDDEN_SECRET_KEYS = frozenset(
    {
        "password",
        "passwd",
        "secret",
        "secret_key",
        "api_key",
        "apikey",
        "access_token",
        "refresh_token",
        "id_token",
        "auth_token",
        "private_key",
        "client_secret",
        "authorization",
        "bearer",
        "connection_string",
        "database_url",
        "dsn",
    }
)


def _ensure_timezone_aware_utc(value: datetime) -> datetime:
    """Reject naive datetimes and normalize aware datetimes to UTC."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Timestamp must be timezone-aware (naive timestamps are rejected).")
    return value.astimezone(UTC)


def _reject_secret_keys(obj: Any, path: str = "") -> None:
    """Recursively reject explicit credential keys inside mappings/lists."""
    if isinstance(obj, dict):
        for raw_key, val in obj.items():
            key = str(raw_key).strip().lower()
            full_path = f"{path}.{raw_key}" if path else str(raw_key)
            if key in _FORBIDDEN_SECRET_KEYS:
                raise ValueError(f"Potential secret field '{full_path}' is not allowed in telemetry.")
            _reject_secret_keys(val, full_path)
    elif isinstance(obj, list):
        for idx, item in enumerate(obj):
            _reject_secret_keys(item, f"{path}[{idx}]")


class TelemetryProvenance(BaseModel):
    """Source identity and provenance metadata attached to a telemetry record."""

    model_config = ConfigDict(extra="forbid")

    is_simulated: bool = False
    collector: str | None = Field(default=None, max_length=120)
    source_ref: str | None = Field(default=None, max_length=250)
    labels: dict[str, str] = Field(default_factory=dict)

    @field_validator("labels")
    @classmethod
    def validate_labels_no_secrets(cls, value: dict[str, str]) -> dict[str, str]:
        _reject_secret_keys(value, "labels")
        return value


class BaseTelemetryEvent(BaseModel):
    """Common fields shared by every telemetry contract."""

    model_config = ConfigDict(extra="forbid", populate_by_name=True)

    event_id: UUID = Field(default_factory=uuid4)
    target_id: UUID
    service_id: UUID | None = None
    event_type: TelemetryEventType
    name: str = Field(min_length=1, max_length=200)
    occurred_at: datetime
    observed_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    source: str = Field(min_length=1, max_length=150)
    provenance: TelemetryProvenance = Field(default_factory=TelemetryProvenance)
    payload: dict[str, Any] = Field(default_factory=dict)

    @field_validator("name", "source")
    @classmethod
    def validate_non_blank(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Field must not be blank.")
        return stripped

    @field_validator("occurred_at", "observed_at")
    @classmethod
    def validate_aware_timestamp(cls, value: datetime) -> datetime:
        return _ensure_timezone_aware_utc(value)

    @field_validator("payload")
    @classmethod
    def validate_payload_no_secrets(cls, value: dict[str, Any]) -> dict[str, Any]:
        _reject_secret_keys(value, "payload")
        return value


class MetricEvent(BaseTelemetryEvent):
    """Numeric time-series measurement."""

    event_type: Literal["metric"] = "metric"
    value: float
    unit: str | None = Field(default=None, max_length=50)

    @field_validator("value", mode="before")
    @classmethod
    def validate_numeric_value(cls, value: Any) -> float:
        if isinstance(value, bool):
            raise ValueError("Metric value must be numeric, not boolean.")
        if isinstance(value, (int, float)):
            numeric = float(value)
        elif isinstance(value, str):
            raise ValueError("Metric value must be a JSON number, not a string.")
        else:
            raise ValueError("Metric value must be numeric.")
        if not math.isfinite(numeric):
            raise ValueError("Metric value must be finite (NaN and Infinity are rejected).")
        return numeric


class LogEvent(BaseTelemetryEvent):
    """Structured application or infrastructure log event."""

    event_type: Literal["log"] = "log"
    message: str = Field(min_length=1)
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    trace_id: str | None = Field(default=None, max_length=128)
    span_id: str | None = Field(default=None, max_length=128)

    @field_validator("message")
    @classmethod
    def validate_message_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Log message must not be blank.")
        return value


class TraceEvent(BaseTelemetryEvent):
    """Distributed trace span event preserving dependency identifiers."""

    event_type: Literal["trace"] = "trace"
    trace_id: str = Field(min_length=1, max_length=128)
    span_id: str = Field(min_length=1, max_length=128)
    parent_span_id: str | None = Field(default=None, max_length=128)
    duration_ms: float | None = Field(default=None, ge=0)
    status: Literal["OK", "ERROR", "UNSET"] = "UNSET"
    upstream_service: str | None = Field(default=None, max_length=150)
    downstream_service: str | None = Field(default=None, max_length=150)

    @field_validator("duration_ms")
    @classmethod
    def validate_duration_finite(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("duration_ms must be finite.")
        return value


class HeartbeatEvent(BaseTelemetryEvent):
    """Liveness heartbeat signal emitted by or observed for a service."""

    event_type: Literal["heartbeat"] = "heartbeat"
    alive: bool
    interval_seconds: float | None = Field(default=None, gt=0)
    sequence: int | None = Field(default=None, ge=0)


class ServiceHealthEvent(BaseTelemetryEvent):
    """Explicit service health check observation."""

    event_type: Literal["service_health"] = "service_health"
    health_status: Literal["healthy", "degraded", "unhealthy", "unknown"]
    latency_ms: float | None = Field(default=None, ge=0)
    details: str | None = None

    @field_validator("latency_ms")
    @classmethod
    def validate_latency_finite(cls, value: float | None) -> float | None:
        if value is not None and not math.isfinite(value):
            raise ValueError("latency_ms must be finite.")
        return value


class ChangeEvent(BaseTelemetryEvent):
    """Deployment, configuration change, restart, or equivalent change event."""

    event_type: Literal["change"] = "change"
    change_type: Literal[
        "deployment",
        "config_change",
        "restart",
        "scaling",
        "scenario_injection",
        "other",
    ]
    summary: str = Field(min_length=1)
    actor: str | None = Field(default=None, max_length=150)
    revision: str | None = Field(default=None, max_length=128)

    @field_validator("summary")
    @classmethod
    def validate_summary_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Change summary must not be blank.")
        return value


TelemetryEvent = Annotated[
    MetricEvent
    | LogEvent
    | TraceEvent
    | HeartbeatEvent
    | ServiceHealthEvent
    | ChangeEvent,
    Field(discriminator="event_type"),
]

telemetry_event_adapter: TypeAdapter[TelemetryEvent] = TypeAdapter(TelemetryEvent)


def parse_telemetry_event(data: dict[str, Any] | str | bytes) -> TelemetryEvent:
    """Validate and deserialize a dictionary or JSON payload into a TelemetryEvent."""
    if isinstance(data, (str, bytes)):
        return telemetry_event_adapter.validate_json(data)
    return telemetry_event_adapter.validate_python(data)
