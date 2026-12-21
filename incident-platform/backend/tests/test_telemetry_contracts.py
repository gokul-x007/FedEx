"""Phase 2 tests for universal Pydantic v2 telemetry contracts."""

from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.models.telemetry import (
    ChangeEvent,
    HeartbeatEvent,
    LogEvent,
    MetricEvent,
    ServiceHealthEvent,
    TelemetryProvenance,
    TraceEvent,
    parse_telemetry_event,
)

UTC_NOW = datetime(2026, 12, 19, 6, 0, 0, tzinfo=UTC)
IST = timezone(timedelta(hours=5, minutes=30))


def _common(event_type: str, name: str = "sample") -> dict:
    return {
        "target_id": str(uuid4()),
        "service_id": str(uuid4()),
        "event_type": event_type,
        "name": name,
        "occurred_at": UTC_NOW.isoformat(),
        "observed_at": UTC_NOW.isoformat(),
        "source": "simulator:test",
        "provenance": {
            "is_simulated": True,
            "collector": "unit-test",
            "labels": {"env": "test"},
        },
        "payload": {"token_count": 12},
    }


def test_all_six_telemetry_types_parse_and_round_trip() -> None:
    samples = [
        ({**_common("metric", "db_connections_active"), "value": 42, "unit": "count"}, MetricEvent),
        ({**_common("log", "app_log"), "message": "connection timeout", "level": "ERROR"}, LogEvent),
        (
            {
                **_common("trace", "GET /orders"),
                "trace_id": "trace-001",
                "span_id": "span-001",
                "parent_span_id": "span-000",
                "duration_ms": 125.5,
                "status": "ERROR",
                "upstream_service": "api",
                "downstream_service": "postgres",
            },
            TraceEvent,
        ),
        (
            {
                **_common("heartbeat", "api_heartbeat"),
                "alive": True,
                "interval_seconds": 10.0,
                "sequence": 7,
            },
            HeartbeatEvent,
        ),
        (
            {
                **_common("service_health", "readiness"),
                "health_status": "degraded",
                "latency_ms": 48.2,
                "details": "pool near limit",
            },
            ServiceHealthEvent,
        ),
        (
            {
                **_common("change", "config_update"),
                "change_type": "config_change",
                "summary": "Reduced DB pool size from 20 to 5",
                "actor": "test-runner",
                "revision": "rev-2",
            },
            ChangeEvent,
        ),
    ]

    for raw, expected_cls in samples:
        parsed = parse_telemetry_event(raw)
        assert isinstance(parsed, expected_cls)
        assert parsed.occurred_at.tzinfo == UTC
        assert parsed.observed_at.tzinfo == UTC
        assert parsed.provenance.is_simulated is True

        # JSON serialization / deserialization round-trip
        json_text = parsed.model_dump_json()
        reparsed = parse_telemetry_event(json_text)
        assert reparsed == parsed


def test_optional_service_id_allowed() -> None:
    data = _common("change", "cluster_restart")
    data.pop("service_id")
    data.update({"change_type": "restart", "summary": "Target restart"})

    event = parse_telemetry_event(data)
    assert isinstance(event, ChangeEvent)
    assert event.service_id is None


def test_aware_non_utc_timestamp_normalized_to_utc() -> None:
    aware_ist = datetime(2026, 12, 19, 11, 30, 0, tzinfo=IST)
    data = {**_common("heartbeat"), "occurred_at": aware_ist.isoformat(), "alive": True}

    event = parse_telemetry_event(data)
    assert event.occurred_at == datetime(2026, 12, 19, 6, 0, 0, tzinfo=UTC)


@pytest.mark.parametrize("field_name", ["occurred_at", "observed_at"])
def test_naive_timestamp_rejected(field_name: str) -> None:
    data = {**_common("heartbeat"), "alive": True, field_name: "2026-12-19T11:30:00"}

    with pytest.raises(ValidationError, match="timezone-aware"):
        parse_telemetry_event(data)


def test_invalid_timestamp_rejected() -> None:
    data = {**_common("heartbeat"), "alive": True, "occurred_at": "not-a-timestamp"}

    with pytest.raises(ValidationError):
        parse_telemetry_event(data)


@pytest.mark.parametrize("bad_value", [True, False, "42", float("nan"), float("inf"), float("-inf")])
def test_metric_rejects_non_numeric_or_non_finite_values(bad_value: object) -> None:
    data = {**_common("metric", "cpu_usage"), "value": bad_value}

    with pytest.raises(ValidationError):
        parse_telemetry_event(data)


def test_missing_required_fields_rejected() -> None:
    # Log without message
    with pytest.raises(ValidationError):
        parse_telemetry_event(_common("log"))

    # Trace without trace_id / span_id
    with pytest.raises(ValidationError):
        parse_telemetry_event(_common("trace"))

    # Blank name
    with pytest.raises(ValidationError):
        parse_telemetry_event({**_common("heartbeat", "   "), "alive": True})

    # Unknown event type
    with pytest.raises(ValidationError):
        parse_telemetry_event(_common("unknown_kind"))


def test_secret_keys_rejected_in_payload_and_labels() -> None:
    with pytest.raises(ValidationError, match="secret"):
        parse_telemetry_event({**_common("log"), "message": "hi", "payload": {"password": "abc"}})

    with pytest.raises(ValidationError, match="secret"):
        parse_telemetry_event(
            {
                **_common("log"),
                "message": "hi",
                "payload": {"nested": {"api_key": "xyz"}},
            }
        )

    with pytest.raises(ValidationError, match="secret"):
        TelemetryProvenance(labels={"authorization": "Bearer abc"})
