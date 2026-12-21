"""PostgreSQL engine, session lifecycle, and safe connectivity checks.

Strictly connects ONLY to the platform's internal database.
Never logs or returns database credentials, usernames, or DSN strings.
"""

from __future__ import annotations

import logging
from collections.abc import Generator
from typing import Literal

from sqlalchemy import Engine, create_engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings

logger = logging.getLogger("platform.db")

DatabaseStatus = Literal["connected", "not_configured", "unavailable"]


class DatabaseNotConfiguredError(RuntimeError):
    """Raised when an internal database operation is requested without DATABASE_URL."""


class DatabaseConnectionError(RuntimeError):
    """Raised when connecting to the internal database fails (message omits secrets)."""


_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None
_configured_url: str | None = None


def create_db_engine(database_url: str) -> Engine:
    """Create a pooled SQLAlchemy 2.0 engine with conservative timeouts."""
    connect_args: dict[str, object] = {}
    if database_url.startswith("postgresql"):
        connect_args["connect_timeout"] = 5

    return create_engine(
        database_url,
        pool_pre_ping=True,
        pool_size=5,
        max_overflow=10,
        pool_timeout=5,
        future=True,
        connect_args=connect_args,
    )


def get_engine(settings: Settings | None = None) -> Engine:
    """Return a cached SQLAlchemy engine for the platform's internal database."""
    global _engine, _session_factory, _configured_url
    cfg = settings or get_settings()
    if cfg.database_url is None:
        raise DatabaseNotConfiguredError("Internal platform database URL is not configured.")

    raw_url = cfg.database_url.get_secret_value()
    if _engine is None or _configured_url != raw_url:
        if _engine is not None:
            _engine.dispose()
        _engine = create_db_engine(raw_url)
        _session_factory = sessionmaker(
            bind=_engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
            class_=Session,
        )
        _configured_url = raw_url
    return _engine


def get_session_factory(settings: Settings | None = None) -> sessionmaker[Session]:
    """Return the SQLAlchemy sessionmaker bound to the internal platform engine."""
    get_engine(settings)
    if _session_factory is None:
        raise DatabaseNotConfiguredError("Internal platform database session factory unavailable.")
    return _session_factory


def get_db_session() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped session with safe rollback and close."""
    factory = get_session_factory()
    session = factory()
    try:
        yield session
    except SQLAlchemyError as exc:
        session.rollback()
        logger.error("Internal database error (%s); transaction rolled back.", type(exc).__name__)
        raise DatabaseConnectionError("Internal database operation failed.") from None
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_database_connectivity(settings: Settings | None = None) -> DatabaseStatus:
    """Verify internal PostgreSQL reachability via a minimal read-only SELECT 1 probe."""
    cfg = settings or get_settings()
    if cfg.database_url is None:
        return "not_configured"

    try:
        engine = get_engine(cfg)
        with engine.connect() as conn:
            conn.execute(select(1))
        return "connected"
    except SQLAlchemyError as exc:
        # Log only the exception class name — never raw error text that could embed DSN parts.
        logger.warning("Internal database connectivity check failed (%s).", type(exc).__name__)
        return "unavailable"
    except OSError as exc:
        logger.warning("Internal database connectivity check failed (%s).", type(exc).__name__)
        return "unavailable"


def dispose_engine() -> None:
    """Dispose the cached engine pool cleanly during shutdown or test teardown."""
    global _engine, _session_factory, _configured_url
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
    _configured_url = None
