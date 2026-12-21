"""Target A Shop API application.

Exposes:
- GET /health (reports healthy/degraded based on actual Target A PostgreSQL reachability)
- GET /api/products (read-only PostgreSQL query)
- GET /api/orders (read-only PostgreSQL join query)
- GET /metrics (Prometheus-compatible text exposition)
- GET /observability/telemetry (read-only contract-compatible event feed)
- GET /observability/dependencies (read-only configured service dependency metadata)

Contains ZERO scenario-control or failure-injection endpoints.
"""

from __future__ import annotations

import logging
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException, Query, Request, Response, status
from fastapi.responses import PlainTextResponse

from app.config import ShopSettings, get_shop_settings
from app.db import ShopDatabase
from app.telemetry import TelemetryBuffer

logger = logging.getLogger("target_a.shop_api")


def create_shop_app(settings: ShopSettings | None = None) -> FastAPI:
    cfg = settings or get_shop_settings()
    logging.basicConfig(
        level=getattr(logging, cfg.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )

    db = ShopDatabase(cfg)
    telemetry = TelemetryBuffer(cfg)

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        telemetry.record_change(
            name="shop_api_startup",
            change_type="deployment",
            summary="Target A Shop API started",
            actor="simulator-startup",
            revision="0.1.0",
        )
        telemetry.record_heartbeat(alive=True)
        try:
            yield
        finally:
            db.dispose()

    app = FastAPI(
        title="Target A Shop API (Simulated)",
        version="0.1.0",
        description="Disposable simulated Shop API backed by its own PostgreSQL database.",
        lifespan=lifespan,
    )
    app.state.db = db
    app.state.telemetry = telemetry
    app.state.last_health_status = "unknown"

    @app.middleware("http")
    async def trace_middleware(request: Request, call_next) -> Response:
        trace_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.state.trace_id = trace_id
        response: Response = await call_next(request)
        response.headers["X-Request-ID"] = trace_id
        return response

    @app.get("/health")
    def get_health(request: Request) -> dict[str, Any]:
        started = time.perf_counter()
        db_ok, err = db.check_health()
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        snapshot = db.get_pool_snapshot() if db_ok else db.get_pool_snapshot()

        if db_ok:
            saturated = (
                snapshot.pg_active_connections is not None
                and snapshot.pg_max_connections is not None
                and snapshot.pg_active_connections >= max(1, int(snapshot.pg_max_connections * 0.85))
            )
            health_status = "degraded" if saturated else "healthy"
            details = (
                "PostgreSQL connection pool near capacity"
                if saturated
                else "All Target A dependencies healthy"
            )
        else:
            health_status = "unhealthy"
            details = f"PostgreSQL connection acquisition failed ({err})"

        telemetry.record_heartbeat(alive=True)
        telemetry.record_service_health(
            health_status=health_status,
            latency_ms=elapsed_ms,
            details=details,
        )
        if app.state.last_health_status != health_status:
            telemetry.record_change(
                name="shop_health_transition",
                change_type="scenario_injection" if health_status != "healthy" else "other",
                summary=f"Target A health transitioned to {health_status}",
                actor="simulator-observer",
                payload={"previous_status": app.state.last_health_status, "health_status": health_status},
            )
            app.state.last_health_status = health_status
        if not db_ok:
            telemetry.record_log(
                name="health_check_failure",
                message=details,
                level="ERROR",
                trace_id=request.state.trace_id,
            )

        return {
            "status": health_status,
            "simulated": True,
            "target_id": str(cfg.target_id),
            "service": cfg.service_name,
            "database_connected": db_ok,
            "pool": {
                "pool_size": snapshot.pool_size,
                "checked_out": snapshot.checked_out,
                "overflow": snapshot.overflow,
                "pg_active_connections": snapshot.pg_active_connections,
                "pg_max_connections": snapshot.pg_max_connections,
            },
        }

    @app.get("/api/products")
    def list_products(request: Request) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            items = db.list_products()
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            snapshot = db.get_pool_snapshot()
            telemetry.observe_request(
                operation="GET /api/products",
                trace_id=request.state.trace_id,
                duration_ms=elapsed_ms,
                ok=True,
                snapshot=snapshot,
            )
            return {"simulated": True, "items": items, "count": len(items)}
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            snapshot = db.get_pool_snapshot()
            telemetry.observe_request(
                operation="GET /api/products",
                trace_id=request.state.trace_id,
                duration_ms=elapsed_ms,
                ok=False,
                snapshot=snapshot,
                error_name=type(exc).__name__,
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Target A database connection unavailable.",
            ) from None

    @app.get("/api/orders")
    def list_orders(request: Request) -> dict[str, Any]:
        started = time.perf_counter()
        try:
            items = db.list_orders()
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            snapshot = db.get_pool_snapshot()
            telemetry.observe_request(
                operation="GET /api/orders",
                trace_id=request.state.trace_id,
                duration_ms=elapsed_ms,
                ok=True,
                snapshot=snapshot,
            )
            return {"simulated": True, "items": items, "count": len(items)}
        except Exception as exc:
            elapsed_ms = (time.perf_counter() - started) * 1000.0
            snapshot = db.get_pool_snapshot()
            telemetry.observe_request(
                operation="GET /api/orders",
                trace_id=request.state.trace_id,
                duration_ms=elapsed_ms,
                ok=False,
                snapshot=snapshot,
                error_name=type(exc).__name__,
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Target A database connection unavailable.",
            ) from None

    @app.get("/metrics", response_class=PlainTextResponse)
    def prometheus_metrics() -> str:
        snapshot = db.get_pool_snapshot()
        lines = [
            "# HELP shop_db_pool_size Configured SQLAlchemy pool size",
            "# TYPE shop_db_pool_size gauge",
            f"shop_db_pool_size {snapshot.pool_size}",
            "# HELP shop_db_pool_checked_out Active checked-out connections",
            "# TYPE shop_db_pool_checked_out gauge",
            f"shop_db_pool_checked_out {snapshot.checked_out}",
            "# HELP shop_db_pool_overflow Overflow connections currently in use",
            "# TYPE shop_db_pool_overflow gauge",
            f"shop_db_pool_overflow {snapshot.overflow}",
            "# HELP shop_requests_total Total shop API requests observed",
            "# TYPE shop_requests_total counter",
            f"shop_requests_total {telemetry.total_requests}",
            "# HELP shop_db_errors_total Total database connection acquisition failures",
            "# TYPE shop_db_errors_total counter",
            f"shop_db_errors_total {telemetry.total_db_errors}",
            "# HELP shop_last_request_duration_ms Last observed request latency in ms",
            "# TYPE shop_last_request_duration_ms gauge",
            f"shop_last_request_duration_ms {telemetry.last_latency_ms:.3f}",
        ]
        if snapshot.pg_active_connections is not None:
            lines.extend(
                [
                    "# HELP target_a_pg_active_connections Active PostgreSQL connections",
                    "# TYPE target_a_pg_active_connections gauge",
                    f"target_a_pg_active_connections {snapshot.pg_active_connections}",
                ]
            )
        if snapshot.pg_max_connections is not None:
            lines.extend(
                [
                    "# HELP target_a_pg_max_connections PostgreSQL max_connections setting",
                    "# TYPE target_a_pg_max_connections gauge",
                    f"target_a_pg_max_connections {snapshot.pg_max_connections}",
                ]
            )
        return "\n".join(lines) + "\n"

    @app.get("/observability/telemetry")
    def read_telemetry(
        event_type: str | None = Query(default=None),
        limit: int = Query(default=100, ge=1, le=500),
    ) -> dict[str, Any]:
        events = telemetry.list_events(event_type=event_type, limit=limit)
        return {
            "simulated": True,
            "target_id": str(cfg.target_id),
            "count": len(events),
            "events": events,
        }

    @app.get("/observability/dependencies")
    def read_dependencies() -> dict[str, Any]:
        return {
            "simulated": True,
            "target_id": str(cfg.target_id),
            "provenance": "simulator_configuration",
            "services": [
                {"service_id": str(cfg.api_service_id), "name": cfg.service_name, "type": "api"},
                {"service_id": str(cfg.db_service_id), "name": cfg.db_service_name, "type": "database"},
            ],
            "edges": [
                {
                    "source_service_id": str(cfg.api_service_id),
                    "source": cfg.service_name,
                    "destination_service_id": str(cfg.db_service_id),
                    "destination": cfg.db_service_name,
                    "provenance": "simulator_configuration",
                }
            ],
        }

    return app


app = create_shop_app()
