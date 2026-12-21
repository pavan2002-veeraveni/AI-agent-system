from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.database import connection
from app.tools import create_default_tool_registry


@pytest.fixture()
def temp_db(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_agentic.db"
    db_url = f"sqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("LLM_DEMO_FALLBACK", "true")
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setenv("OPENAI_API_KEY", "")
    monkeypatch.setenv("OPENAI_BASE_URL", "")
    monkeypatch.setenv("ARTIFACTS_DIR", str(tmp_path / "artifacts"))
    monkeypatch.setenv("TRACES_DIR", str(tmp_path / "traces"))
    get_settings.cache_clear()
    connection.reconfigure_database(db_url)
    connection.init_db()
    yield db_url
    connection.engine.dispose()
    get_settings.cache_clear()


@pytest.fixture()
def db_session(temp_db: str):
    session = connection.SessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def tool_registry(temp_db: str):
    return create_default_tool_registry(session_factory=connection.SessionLocal)


@pytest.fixture()
def client(temp_db: str, monkeypatch: pytest.MonkeyPatch):
    from app.api import dependencies
    from app.main import create_app

    dependencies.get_tool_registry.cache_clear()
    app = create_app()
    with TestClient(app) as test_client:
        yield test_client
    dependencies.get_tool_registry.cache_clear()
