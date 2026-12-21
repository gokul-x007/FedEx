"""Operationally separate failure injector service for Target A simulator only.

SECURITY BOUNDARY:
- Runs on Target A's simulator network only.
- The incident intelligence platform has NO credentials, routes, or network access to this service.
"""

from __future__ import annotations

from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from pydantic import BaseModel, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

from controller import ConnectionExhaustionController


class InjectorSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="INJECTOR_", extra="ignore", case_sensitive=False)

    target_db_url: SecretStr = Field(
        default=SecretStr(
            "postgresql://shop_user:shop_local_dev_only@localhost:5433/target_a_shop"
        )
    )
    default_hold_connections: int = Field(default=18, ge=1, le=100)


class ExhaustionStartRequest(BaseModel):
    hold_connections: int | None = Field(default=None, ge=1, le=100)


def create_injector_app(settings: InjectorSettings | None = None) -> FastAPI:
    cfg = settings or InjectorSettings()
    controller = ConnectionExhaustionController(cfg.target_db_url.get_secret_value())

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        try:
            yield
        finally:
            controller.stop()

    app = FastAPI(
        title="Target A Failure Injector (Simulator-Only)",
        version="0.1.0",
        description="Isolated fault injector for disposable Target A containers only.",
        lifespan=lifespan,
    )
    app.state.controller = controller

    @app.get("/health")
    def health() -> dict[str, object]:
        return {"status": "ok", "scope": "simulator_only", **controller.status()}

    @app.get("/scenarios/status")
    def scenario_status() -> dict[str, object]:
        return controller.status()

    @app.post("/scenarios/db-exhaustion/start")
    def start_db_exhaustion(body: ExhaustionStartRequest | None = None) -> dict[str, object]:
        count = (
            body.hold_connections
            if body is not None and body.hold_connections is not None
            else cfg.default_hold_connections
        )
        return controller.start(count=count)

    @app.post("/scenarios/db-exhaustion/stop")
    def stop_db_exhaustion() -> dict[str, object]:
        return controller.stop()

    return app


app = create_injector_app()
