"""FastAPI application entry point for the platform (Phase 2 contracts and database)."""

import logging
import re
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from app.api import incidents_router, telemetry_router
from app.api.investigations import router as investigations_router
from app.api.reports import router as reports_router
from app.core.config import Settings, get_settings
from app.db.session import (
    DatabaseConnectionError,
    DatabaseNotConfiguredError,
    DatabaseStatus,
    check_database_connectivity,
    dispose_engine,
)

logger = logging.getLogger("platform.api")

_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
PHASE_NUMBER = 3


class HealthResponse(BaseModel):
    """Structured response for the health endpoint."""

    status: Literal["ok", "degraded"]
    platform: str
    phase: int
    request_id: str
    llm_provider: Literal["none", "ollama", "azure_openai", "groq", "gemini"]
    database_status: DatabaseStatus


def _resolve_request_id(header_value: str | None) -> str:
    if header_value and _REQUEST_ID_PATTERN.match(header_value):
        return header_value
    return str(uuid.uuid4())


def create_app(settings: Settings | None = None) -> FastAPI:
    """Construct and configure the FastAPI application."""
    cfg = settings or get_settings()

    logging.basicConfig(
        level=getattr(logging, cfg.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    logger.info("Starting %s with config summary=%s", cfg.platform_name, cfg.public_summary())

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            dispose_engine()

    app = FastAPI(
        title=cfg.platform_name,
        version="0.4.0-alpha",
        description=(
            "Read-only, system-agnostic incident root cause analysis platform. "
            "Phase 4A: deterministic persisted-telemetry incident detection."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def correlation_id_middleware(request: Request, call_next) -> Response:
        request_id = _resolve_request_id(request.headers.get("X-Request-ID"))
        request.state.request_id = request_id
        response: Response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        return response

    @app.exception_handler(DatabaseNotConfiguredError)
    @app.exception_handler(DatabaseConnectionError)
    async def database_unavailable_handler(request: Request, _exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", _resolve_request_id(None))
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Internal database is unavailable.", "request_id": request_id},
            headers={"X-Request-ID": request_id},
        )

    @app.get("/api/v1/health", response_model=HealthResponse, tags=["health"])
    def get_health(request: Request) -> HealthResponse:
        db_status = check_database_connectivity(cfg)
        overall_status: Literal["ok", "degraded"] = (
            "degraded" if db_status == "unavailable" else "ok"
        )
        return HealthResponse(
            status=overall_status,
            platform=cfg.platform_name,
            phase=PHASE_NUMBER,
            request_id=request.state.request_id,
            llm_provider=cfg.llm_provider,
            database_status=db_status,
        )

    app.include_router(telemetry_router)
    app.include_router(incidents_router)
    app.include_router(investigations_router)
    app.include_router(reports_router)

    return app


app = create_app()
