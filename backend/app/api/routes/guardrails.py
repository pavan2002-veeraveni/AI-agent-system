from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.dependencies import get_db
from app.database.repositories.repos import GuardrailRepository

router = APIRouter(prefix="/guardrails", tags=["Guardrails"])


@router.get("/events")
def list_events(
    limit: int = Query(default=100, ge=1, le=500),
    event_type: str | None = None,
    severity: str | None = None,
    db: Session = Depends(get_db),
) -> list[dict]:
    events = GuardrailRepository(db).list_all(
        limit=limit,
        event_type=event_type,
        severity=severity,
    )
    return [
        {
            "id": str(e.id),
            "run_id": str(e.run_id) if e.run_id else None,
            "event_type": e.event_type,
            "description": e.description,
            "severity": e.severity,
            "created_at": e.created_at.isoformat() if e.created_at else None,
        }
        for e in events
    ]


@router.get("/summary")
def guardrail_summary(db: Session = Depends(get_db)) -> dict:
    return GuardrailRepository(db).summary()
