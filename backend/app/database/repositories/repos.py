from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.database.models.entities import (
    AgentRun,
    AgentStep,
    ApprovalRequest,
    Conversation,
    ExecutionTrace,
    GeneratedArtifact,
    GuardrailEvent,
    MemoryRecord,
    Message,
    ToolRecord,
)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class ConversationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, title: str = "New Conversation") -> Conversation:
        conv = Conversation(title=title.strip()[:255] or "New Conversation")
        self.db.add(conv)
        self.db.commit()
        self.db.refresh(conv)
        return conv

    def get(self, conv_id: uuid.UUID) -> Conversation | None:
        return self.db.get(Conversation, conv_id)

    def list_all(self, limit: int = 50, offset: int = 0) -> list[Conversation]:
        stmt = (
            select(Conversation)
            .order_by(desc(Conversation.updated_at))
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(stmt).all())

    def delete(self, conv_id: uuid.UUID) -> bool:
        conv = self.get(conv_id)
        if not conv:
            return False
        self.db.delete(conv)
        self.db.commit()
        return True

    def add_message(self, conversation_id: uuid.UUID, role: str, content: str) -> Message:
        msg = Message(conversation_id=conversation_id, role=role, content=content)
        self.db.add(msg)
        conv = self.get(conversation_id)
        if conv:
            conv.updated_at = _utcnow()
        self.db.commit()
        self.db.refresh(msg)
        return msg

    def get_messages(self, conversation_id: uuid.UUID) -> list[Message]:
        stmt = (
            select(Message)
            .where(Message.conversation_id == conversation_id)
            .order_by(Message.created_at)
        )
        return list(self.db.scalars(stmt).all())


class AgentRunRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        goal: str,
        agent_level: str,
        llm_provider: str,
        conversation_id: uuid.UUID | None = None,
        status: str = "running",
    ) -> AgentRun:
        run = AgentRun(
            goal=goal,
            agent_level=agent_level,
            llm_provider=llm_provider,
            conversation_id=conversation_id,
            status=status,
        )
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return run

    def get(self, run_id: uuid.UUID) -> AgentRun | None:
        return self.db.get(AgentRun, run_id)

    def list_all(
        self,
        limit: int = 50,
        offset: int = 0,
        agent_level: str | None = None,
        status: str | None = None,
    ) -> list[AgentRun]:
        stmt = select(AgentRun)
        if agent_level:
            stmt = stmt.where(AgentRun.agent_level == agent_level)
        if status:
            stmt = stmt.where(AgentRun.status == status)
        stmt = stmt.order_by(desc(AgentRun.started_at)).limit(limit).offset(offset)
        return list(self.db.scalars(stmt).all())

    def update(
        self,
        run: AgentRun,
        *,
        status: str | None = None,
        total_steps: int | None = None,
        final_answer: str | None = None,
        error_message: str | None = None,
        completed: bool = False,
    ) -> AgentRun:
        if status is not None:
            run.status = status
        if total_steps is not None:
            run.total_steps = total_steps
        if final_answer is not None:
            run.final_answer = final_answer
        if error_message is not None:
            run.error_message = error_message
        if completed:
            run.completed_at = _utcnow()
        self.db.add(run)
        self.db.commit()
        self.db.refresh(run)
        return run

    def add_step(
        self,
        run_id: uuid.UUID,
        step_number: int,
        action: str,
        status: str,
        observation: str | None = None,
        tool_name: str | None = None,
        tool_arguments: dict[str, Any] | None = None,
        execution_duration: float = 0.0,
        role: str = "agent",
    ) -> AgentStep:
        step = AgentStep(
            run_id=run_id,
            step_number=step_number,
            role=role,
            action=action,
            tool_name=tool_name,
            tool_arguments=tool_arguments,
            observation=observation,
            status=status,
            execution_duration=execution_duration,
        )
        self.db.add(step)
        self.db.commit()
        self.db.refresh(step)
        return step

    def get_steps(self, run_id: uuid.UUID) -> list[AgentStep]:
        stmt = (
            select(AgentStep)
            .where(AgentStep.run_id == run_id)
            .order_by(AgentStep.step_number, AgentStep.created_at)
        )
        return list(self.db.scalars(stmt).all())


class MemoryRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def get_by_key(self, key: str) -> MemoryRecord | None:
        stmt = select(MemoryRecord).where(MemoryRecord.memory_key == key)
        return self.db.scalar(stmt)

    def upsert(
        self,
        key: str,
        value: str,
        memory_type: str = "fact",
        scope: str = "global",
        allow_overwrite: bool = True,
    ) -> tuple[MemoryRecord, bool]:
        existing = self.get_by_key(key)
        if existing:
            if not allow_overwrite:
                return existing, False
            existing.memory_value = value
            existing.memory_type = memory_type
            existing.scope = scope
            existing.updated_at = _utcnow()
            self.db.add(existing)
            self.db.commit()
            self.db.refresh(existing)
            return existing, True
        record = MemoryRecord(
            memory_key=key,
            memory_value=value,
            memory_type=memory_type,
            scope=scope,
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record, True

    def list_all(self, scope: str | None = None, memory_type: str | None = None) -> list[MemoryRecord]:
        stmt = select(MemoryRecord)
        if scope:
            stmt = stmt.where(MemoryRecord.scope == scope)
        if memory_type:
            stmt = stmt.where(MemoryRecord.memory_type == memory_type)
        stmt = stmt.order_by(desc(MemoryRecord.updated_at))
        return list(self.db.scalars(stmt).all())

    def delete(self, key: str) -> bool:
        existing = self.get_by_key(key)
        if not existing:
            return False
        self.db.delete(existing)
        self.db.commit()
        return True

    def count(self) -> int:
        return int(self.db.scalar(select(func.count(MemoryRecord.id))) or 0)


class ToolRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def sync_tool(
        self,
        name: str,
        description: str,
        argument_schema: dict[str, Any],
        is_enabled: bool,
        requires_approval: bool,
    ) -> ToolRecord:
        existing = self.db.scalar(select(ToolRecord).where(ToolRecord.name == name))
        if existing:
            existing.description = description
            existing.argument_schema = argument_schema
            existing.is_enabled = is_enabled
            existing.requires_approval = requires_approval
            self.db.add(existing)
            self.db.commit()
            self.db.refresh(existing)
            return existing
        record = ToolRecord(
            name=name,
            description=description,
            argument_schema=argument_schema,
            is_enabled=is_enabled,
            requires_approval=requires_approval,
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        return record

    def execution_counts(self) -> dict[str, int]:
        rows = self.db.execute(
            select(AgentStep.tool_name, func.count(AgentStep.id))
            .where(AgentStep.tool_name.is_not(None))
            .group_by(AgentStep.tool_name)
        ).all()
        return {name: int(count) for name, count in rows if name}


class TraceRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def upsert(
        self,
        run_id: uuid.UUID,
        trace_data: dict[str, Any],
        trace_file_path: str | None = None,
    ) -> ExecutionTrace:
        existing = self.db.scalar(select(ExecutionTrace).where(ExecutionTrace.run_id == run_id))
        if existing:
            existing.trace_data = trace_data
            if trace_file_path is not None:
                existing.trace_file_path = trace_file_path
            self.db.add(existing)
            self.db.commit()
            self.db.refresh(existing)
            return existing
        trace = ExecutionTrace(
            run_id=run_id,
            trace_data=trace_data,
            trace_file_path=trace_file_path,
        )
        self.db.add(trace)
        self.db.commit()
        self.db.refresh(trace)
        return trace

    def get_by_run_id(self, run_id: uuid.UUID) -> ExecutionTrace | None:
        return self.db.scalar(select(ExecutionTrace).where(ExecutionTrace.run_id == run_id))

    def list_all(self, limit: int = 50, offset: int = 0) -> list[ExecutionTrace]:
        stmt = (
            select(ExecutionTrace)
            .order_by(desc(ExecutionTrace.created_at))
            .limit(limit)
            .offset(offset)
        )
        return list(self.db.scalars(stmt).all())


class GuardrailRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def record(
        self,
        event_type: str,
        description: str,
        severity: str = "warning",
        run_id: uuid.UUID | None = None,
    ) -> GuardrailEvent:
        event = GuardrailEvent(
            run_id=run_id,
            event_type=event_type,
            description=description,
            severity=severity,
        )
        self.db.add(event)
        self.db.commit()
        self.db.refresh(event)
        return event

    def list_all(
        self,
        limit: int = 100,
        event_type: str | None = None,
        severity: str | None = None,
    ) -> list[GuardrailEvent]:
        stmt = select(GuardrailEvent)
        if event_type:
            stmt = stmt.where(GuardrailEvent.event_type == event_type)
        if severity:
            stmt = stmt.where(GuardrailEvent.severity == severity)
        stmt = stmt.order_by(desc(GuardrailEvent.created_at)).limit(limit)
        return list(self.db.scalars(stmt).all())

    def summary(self) -> dict[str, Any]:
        by_type_rows = self.db.execute(
            select(GuardrailEvent.event_type, func.count(GuardrailEvent.id)).group_by(
                GuardrailEvent.event_type
            )
        ).all()
        by_sev_rows = self.db.execute(
            select(GuardrailEvent.severity, func.count(GuardrailEvent.id)).group_by(
                GuardrailEvent.severity
            )
        ).all()
        total = int(self.db.scalar(select(func.count(GuardrailEvent.id))) or 0)
        return {
            "total": total,
            "by_type": {k: int(v) for k, v in by_type_rows},
            "by_severity": {k: int(v) for k, v in by_sev_rows},
        }


class ApprovalRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        tool_name: str,
        requested_action: str,
        arguments: dict[str, Any],
        run_id: uuid.UUID | None = None,
    ) -> ApprovalRequest:
        req = ApprovalRequest(
            run_id=run_id,
            tool_name=tool_name,
            requested_action=requested_action,
            arguments=arguments,
            status="pending",
        )
        self.db.add(req)
        self.db.commit()
        self.db.refresh(req)
        return req

    def get(self, approval_id: uuid.UUID) -> ApprovalRequest | None:
        return self.db.get(ApprovalRequest, approval_id)

    def list_by_status(self, status: str | None = "pending") -> list[ApprovalRequest]:
        stmt = select(ApprovalRequest)
        if status:
            stmt = stmt.where(ApprovalRequest.status == status)
        stmt = stmt.order_by(desc(ApprovalRequest.requested_at))
        return list(self.db.scalars(stmt).all())

    def resolve(self, req: ApprovalRequest, status: str) -> ApprovalRequest:
        req.status = status
        req.resolved_at = _utcnow()
        self.db.add(req)
        self.db.commit()
        self.db.refresh(req)
        return req


class ArtifactRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(
        self,
        run_id: uuid.UUID,
        file_name: str,
        file_type: str,
        storage_path: str,
    ) -> GeneratedArtifact:
        art = GeneratedArtifact(
            run_id=run_id,
            file_name=file_name,
            file_type=file_type,
            storage_path=storage_path,
        )
        self.db.add(art)
        self.db.commit()
        self.db.refresh(art)
        return art

    def list_by_run(self, run_id: uuid.UUID) -> list[GeneratedArtifact]:
        stmt = select(GeneratedArtifact).where(GeneratedArtifact.run_id == run_id)
        return list(self.db.scalars(stmt).all())
