from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.core.config import get_settings
from app.services.dashboard_service import get_dashboard_analytics, get_dashboard_summary

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary")
def summary(db: Session = Depends(get_db)) -> dict:
    return get_dashboard_summary(db)


@router.get("/analytics")
def analytics(db: Session = Depends(get_db)) -> dict:
    return get_dashboard_analytics(db)


@router.get("/system-info")
def system_info() -> dict:
    """Expose non-secret runtime settings so the UI shows active provider and guardrails."""
    s = get_settings()
    db_scheme = s.effective_database_url.split("://", 1)[0]
    return {
        "app_env": s.app_env,
        "llm_provider": s.effective_llm_provider,
        "llm_model": s.llm_model,
        "has_live_llm_credentials": s.has_live_llm_credentials,
        "database_dialect": db_scheme,
        "max_steps": s.max_steps,
        "model_max_retries": s.model_max_retries,
        "tool_timeout_seconds": s.tool_timeout_seconds,
        "max_replans": s.max_replans,
    }
