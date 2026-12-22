from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    """Centralized environment-based configuration. Never hardcode secrets."""

    model_config = SettingsConfigDict(
        env_file=str(BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development", alias="APP_ENV")
    app_name: str = "Agentic AI Platform"
    api_prefix: str = "/api/v1"

    # Primary DB: PostgreSQL
    database_url: str = Field(
        default="postgresql+psycopg2://postgres:password@localhost:5432/agentic_ai",
        alias="DATABASE_URL",
    )

    # OpenRouter (default) / OpenAI-compatible LLM settings (never hardcode secrets)
    openrouter_api_key: Optional[str] = Field(default=None, alias="OPENROUTER_API_KEY")
    openrouter_base_url: str = Field(
        default="https://openrouter.ai/api/v1", alias="OPENROUTER_BASE_URL"
    )
    openrouter_site_url: str = Field(default="http://localhost:5173", alias="OPENROUTER_SITE_URL")
    openrouter_app_name: str = Field(default="Agentic AI Platform", alias="OPENROUTER_APP_NAME")
    openai_api_key: Optional[str] = Field(default=None, alias="OPENAI_API_KEY")
    openai_base_url: Optional[str] = Field(default=None, alias="OPENAI_BASE_URL")
    llm_model: str = Field(default="openai/gpt-4o-mini", alias="LLM_MODEL")
    llm_demo_fallback: bool = Field(default=True, alias="LLM_DEMO_FALLBACK")
    llm_request_timeout_seconds: float = Field(default=30.0, alias="LLM_REQUEST_TIMEOUT_SECONDS")

    # Guardrail limits
    max_steps: int = Field(default=8, ge=1, le=50, alias="MAX_STEPS")
    model_max_retries: int = Field(default=3, ge=1, le=10, alias="MODEL_MAX_RETRIES")
    model_retry_base_delay_seconds: float = Field(
        default=0.8, ge=0.01, le=10.0, alias="MODEL_RETRY_BASE_DELAY_SECONDS"
    )
    tool_timeout_seconds: float = Field(default=5.0, ge=0.05, le=120.0, alias="TOOL_TIMEOUT_SECONDS")
    max_file_read_bytes: int = Field(default=262_144, ge=1024, le=5_242_880, alias="MAX_FILE_READ_BYTES")
    max_replans: int = Field(default=3, ge=0, le=10, alias="MAX_REPLANS")

    # Storage paths
    workspace_dir: str = Field(default="workspace", alias="WORKSPACE_DIR")
    artifacts_dir: str = Field(default="artifacts", alias="ARTIFACTS_DIR")
    traces_dir: str = Field(default="traces", alias="TRACES_DIR")

    # URLs & CORS
    frontend_url: str = Field(default="http://localhost:5173", alias="FRONTEND_URL")
    backend_url: str = Field(default="http://localhost:8000", alias="BACKEND_URL")

    # Optional Redis
    redis_url: Optional[str] = Field(default=None, alias="REDIS_URL")

    @property
    def is_vercel(self) -> bool:
        return bool(os.environ.get("VERCEL"))

    @property
    def effective_database_url(self) -> str:
        url = (self.database_url or "").strip()
        # Normalize legacy postgres:// scheme emitted by some managed providers
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+psycopg2://", 1)
        elif url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+psycopg2://", 1)
        # On Vercel serverless, localhost Postgres is unreachable; use /tmp SQLite unless cloud DB URL is set
        if self.is_vercel and ("localhost" in url or "127.0.0.1" in url or not url):
            return "sqlite:////tmp/agentic_ai.db"
        return url

    @property
    def resolved_workspace_dir(self) -> Path:
        p = Path(self.workspace_dir)
        return (p if p.is_absolute() else BACKEND_ROOT / p).resolve()

    @property
    def resolved_artifacts_dir(self) -> Path:
        if self.is_vercel and self.artifacts_dir == "artifacts":
            return Path("/tmp/artifacts")
        p = Path(self.artifacts_dir)
        return (p if p.is_absolute() else BACKEND_ROOT / p).resolve()

    @property
    def resolved_traces_dir(self) -> Path:
        if self.is_vercel and self.traces_dir == "traces":
            return Path("/tmp/traces")
        p = Path(self.traces_dir)
        return (p if p.is_absolute() else BACKEND_ROOT / p).resolve()

    @property
    def effective_api_key(self) -> Optional[str]:
        if self.openrouter_api_key and self.openrouter_api_key.strip():
            return self.openrouter_api_key.strip()
        if self.openai_api_key and self.openai_api_key.strip():
            return self.openai_api_key.strip()
        return None

    @property
    def effective_base_url(self) -> Optional[str]:
        if self.openrouter_api_key and self.openrouter_api_key.strip():
            return (self.openrouter_base_url or "https://openrouter.ai/api/v1").strip()
        if self.openai_base_url and self.openai_base_url.strip():
            return self.openai_base_url.strip()
        return None

    @property
    def is_openrouter(self) -> bool:
        if self.openrouter_api_key and self.openrouter_api_key.strip():
            return True
        return bool(
            self.openai_base_url
            and "openrouter.ai" in self.openai_base_url.lower()
            and self.effective_api_key
        )

    @property
    def has_live_llm_credentials(self) -> bool:
        if self.effective_api_key:
            return True
        if self.openai_base_url and self.openai_base_url.strip():
            url = self.openai_base_url.lower()
            return "localhost" in url or "127.0.0.1" in url
        return False

    @property
    def effective_llm_provider(self) -> str:
        if self.has_live_llm_credentials:
            return "openrouter" if self.is_openrouter else "openai-compatible"
        return "demo-fallback" if self.llm_demo_fallback else "unconfigured"

    @property
    def cors_origins(self) -> list[str]:
        origins = [self.frontend_url.rstrip("/")]
        if self.app_env == "development":
            for extra in ("http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:4173"):
                if extra not in origins:
                    origins.append(extra)
        return origins

    def ensure_directories(self) -> None:
        for d in (self.resolved_artifacts_dir, self.resolved_traces_dir):
            try:
                d.mkdir(parents=True, exist_ok=True)
            except OSError:
                pass
        try:
            self.resolved_workspace_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            pass


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings
