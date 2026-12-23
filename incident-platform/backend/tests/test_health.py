"""Phase 1 tests for the FastAPI health endpoint, correlation IDs, and settings."""

import uuid

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def test_health_endpoint_defaults() -> None:
    app = create_app(Settings(_env_file=None, database_url=None))
    client = TestClient(app)

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["platform"] == "the platform"
    assert body["phase"] == 6
    assert body["llm_provider"] == "none"
    assert body["database_status"] == "not_configured"
    # Valid generated UUID4 correlation ID echoed in both body and header.
    assert uuid.UUID(body["request_id"]).version == 4
    assert response.headers["X-Request-ID"] == body["request_id"]


def test_health_preserves_valid_request_id() -> None:
    app = create_app(Settings(_env_file=None, database_url=None))
    client = TestClient(app)

    response = client.get("/api/v1/health", headers={"X-Request-ID": "req-phase1-check_01"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "req-phase1-check_01"
    assert response.json()["request_id"] == "req-phase1-check_01"


def test_health_replaces_invalid_request_id() -> None:
    app = create_app(Settings(_env_file=None, database_url=None))
    client = TestClient(app)

    response = client.get("/api/v1/health", headers={"X-Request-ID": "bad id; drop table"})

    assert response.status_code == 200
    returned_id = response.headers["X-Request-ID"]
    assert returned_id != "bad id; drop table"
    assert uuid.UUID(returned_id).version == 4
    assert response.json()["request_id"] == returned_id


def test_health_reflects_configured_llm_provider() -> None:
    settings = Settings(_env_file=None, database_url=None, llm_provider="ollama")
    app = create_app(settings)
    client = TestClient(app)

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["llm_provider"] == "ollama"
    assert response.json()["database_status"] == "not_configured"


def test_health_reports_degraded_without_leaking_db_credentials() -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://secret_user:super_secret_pw@127.0.0.1:1/missing_db",
    )
    app = create_app(settings)
    client = TestClient(app)

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "degraded"
    assert body["database_status"] == "unavailable"
    raw = response.text
    assert "secret_user" not in raw
    assert "super_secret_pw" not in raw
    assert "missing_db" not in raw


def test_settings_public_summary_hides_secrets() -> None:
    settings = Settings(
        _env_file=None,
        database_url="postgresql+psycopg://user:super-secret@localhost:5432/db",
        azure_openai_api_key="top-secret-key",
    )

    summary = settings.public_summary()

    assert summary["database_url_configured"] is True
    assert "super-secret" not in str(summary)
    assert "top-secret-key" not in str(summary)
    assert "database_url" not in summary
    assert "azure_openai_api_key" not in summary


def test_cors_allows_configured_origin() -> None:
    settings = Settings(
        _env_file=None,
        database_url=None,
        cors_origins=["http://localhost:5173"],
    )
    app = create_app(settings)
    client = TestClient(app)

    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )

    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"
