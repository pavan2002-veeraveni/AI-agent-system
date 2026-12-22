from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import JSON, Engine, create_engine, event
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.database.base import Base

JSONBType = JSON().with_variant(JSONB(), "postgresql")


def _normalize_database_url(database_url: str) -> str:
    """If psycopg v3 isn't installed but psycopg2 is, transparently use psycopg2 driver."""
    if database_url.startswith("postgresql+psycopg://"):
        try:
            import psycopg  # noqa: F401
        except ImportError:
            try:
                import psycopg2  # noqa: F401

                return database_url.replace("postgresql+psycopg://", "postgresql+psycopg2://", 1)
            except ImportError:
                pass
    return database_url


def _build_engine(database_url: str) -> Engine:
    resolved_url = _normalize_database_url(database_url)
    connect_args: dict = {}
    engine_kwargs: dict = {"pool_pre_ping": True, "future": True}
    if resolved_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    else:
        engine_kwargs["pool_size"] = 5
        engine_kwargs["max_overflow"] = 10

    eng = create_engine(resolved_url, connect_args=connect_args, **engine_kwargs)

    if resolved_url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _enable_sqlite_fks(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return eng


engine: Engine = _build_engine(get_settings().effective_database_url)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def reconfigure_database(database_url: str) -> None:
    """Reconfigure engine and SessionLocal (used by tests and CLI scripts)."""
    global engine, SessionLocal
    engine.dispose()
    engine = _build_engine(database_url)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def init_db() -> None:
    """Ensure all ORM tables exist (Alembic migrations are used in production)."""
    from app.database import models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
