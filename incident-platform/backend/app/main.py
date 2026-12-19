"""FastAPI application entry point for the platform (Phase 1 foundation)."""

import logging
import re
import uuid
from typing import Literal

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.core.config import Settings, get_settings

logger = logging.getLogger("platform.api")

_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._-]{1,128}$")
PHASE_NUMBER = 1


class HealthResponse(BaseModel):
    """Structured response for the Phase 1 health endpoint."""

    status: Literal["ok"]
    platform: str
    phase: int
    request_id: str
    llm_provider: Literal["none", "ollama", "azure_openai"]
    database_status: Literal["not_configured_in_phase_1"]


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

    app = FastAPI(
        title=cfg.platform_name,
        version="0.1.0",
        description=(
            "Read-only, system-agnostic incident root cause analysis platform. "
            "Phase 1 foundation: health endpoint only."
        ),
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

    @app.get("/api/v1/health", response_model=HealthResponse, tags=["health"])
    def get_health(request: Request) -> HealthResponse:
        # Phase 1 does not open or verify a PostgreSQL connection.
        return HealthResponse(
            status="ok",
            platform=cfg.platform_name,
            phase=PHASE_NUMBER,
            request_id=request.state.request_id,
            llm_provider=cfg.llm_provider,
            database_status="not_configured_in_phase_1",
        )

    return app


app = create_app()
