from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.exceptions import ApprovalRequiredError
from app.core.security import sanitize_arguments
from app.database.models.entities import ApprovalRequest
from app.database.repositories.repos import ApprovalRepository, GuardrailRepository


class ApprovalGuard:
    """Enforces explicit, auditable human approval before write/delete tools execute."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.approvals = ApprovalRepository(db)
        self.guardrails = GuardrailRepository(db)

    def require_approval(
        self,
        *,
        tool_name: str,
        requested_action: str,
        arguments: dict[str, Any],
        run_id: uuid.UUID | None = None,
        approval_id: uuid.UUID | None = None,
    ) -> ApprovalRequest | None:
        """
        Verify that an explicit approved request exists matching this tool + run.
        If not, create a pending request, record a guardrail event, and raise ApprovalRequiredError.
        """
        sanitized = sanitize_arguments(arguments)
        if approval_id is not None:
            existing = self.approvals.get(approval_id)
            if (
                existing is not None
                and existing.status == "approved"
                and existing.tool_name == tool_name
                and (run_id is None or existing.run_id == run_id)
            ):
                return existing

        req = self.approvals.create(
            run_id=run_id,
            tool_name=tool_name,
            requested_action=requested_action,
            arguments=sanitized,
        )
        self.guardrails.record(
            run_id=run_id,
            event_type="approval_required",
            severity="warning",
            description=f"Execution paused: tool '{tool_name}' requires explicit user approval (request {req.id}).",
        )
        raise ApprovalRequiredError(
            f"Approval required before executing '{tool_name}'.",
            details={"approval_id": str(req.id), "tool_name": tool_name},
        )
