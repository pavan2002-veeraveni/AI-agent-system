from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.dependencies import get_db, get_tool_registry
from app.api.routes import (
    agent,
    approvals,
    assistant,
    dashboard,
    guardrails,
    memory,
    scenarios,
    tools,
    traces,
)
from app.core.config import get_settings
from app.core.exceptions import AppError
from app.core.logging import configure_logging
from app.database.connection import SessionLocal, init_db
from app.database.repositories.repos import ToolRepository


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging()
    settings = get_settings()
    settings.ensure_directories()
    init_db()
    # Sync registered tools metadata into PostgreSQL tools table
    registry = get_tool_registry()
    db = SessionLocal()
    try:
        repo = ToolRepository(db)
        for tool in registry.list_tools():
            repo.sync_tool(
                name=tool.name,
                description=tool.description,
                argument_schema=tool.argument_schema,
                is_enabled=tool.is_enabled,
                requires_approval=tool.requires_approval,
            )
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Agentic AI Platform API",
        description="Progressive L0 → L4 Agentic AI Platform with PostgreSQL persistence, guardrails, approvals, traces, and Scenario B (Support Ticket Router).",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": exc.error_code,
                "message": exc.message,
                "details": exc.details,
            },
        )

    @app.get(f"{settings.api_prefix}/health", tags=["Health"])
    def health(db: Session = Depends(get_db)) -> JSONResponse:
        db_status = "connected"
        try:
            db.execute(text("SELECT 1"))
        except Exception:
            db_status = "disconnected"
        status_code = 200 if db_status == "connected" else 503
        payload = {
            "status": "ok" if db_status == "connected" else "degraded",
            "app": settings.app_name,
            "llm_provider": settings.effective_llm_provider,
            "database_status": db_status,
            "database_dialect": settings.effective_database_url.split("://", 1)[0],
            "redis_configured": bool(settings.redis_url),
        }
        return JSONResponse(status_code=status_code, content=payload)

    prefix = settings.api_prefix
    app.include_router(dashboard.router, prefix=prefix)
    app.include_router(assistant.router, prefix=prefix)
    app.include_router(agent.router, prefix=prefix)
    app.include_router(tools.router, prefix=prefix)
    app.include_router(memory.router, prefix=prefix)
    app.include_router(traces.router, prefix=prefix)
    app.include_router(scenarios.router, prefix=prefix)
    app.include_router(approvals.router, prefix=prefix)
    app.include_router(guardrails.router, prefix=prefix)

    return app


app = create_app()
