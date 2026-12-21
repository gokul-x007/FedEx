"""Versioned API routers for the platform."""

from app.api.incidents import router as incidents_router
from app.api.telemetry import router as telemetry_router

__all__ = ["incidents_router", "telemetry_router"]
