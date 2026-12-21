# Codebase Reference

## Backend Modules (`backend/app/`)

- **`core/`**:
  - `config.py`: Pydantic `BaseSettings` reading `.env`, defining paths, DB URL, LLM config, and guardrail limits.
  - `logging.py`: `SecretRedactingFilter` and `redact_secrets()` scrubbing API keys, bearer tokens, passwords, and secrets from logs.
  - `security.py`: `resolve_safe_path()` (blocks directory traversal, absolute paths, null bytes) and `sanitize_arguments()`.
  - `exceptions.py`: Typed `AppError` hierarchy mapping directly to HTTP status codes.
- **`database/`**:
  - `base.py`, `connection.py`: SQLAlchemy 2.0 declarative base, engine builder with automatic `psycopg`→`psycopg2` driver detection, SQLite FK enforcement, and `JSONBType` (`JSON().with_variant(JSONB(), "postgresql")`).
  - `models/entities.py`: All 10 normalized tables with UUID PKs, FKs, and indexes.
  - `repositories/repos.py`: Dedicated CRUD/query repositories for conversations, runs, memories, tools, traces, guardrails, approvals, and artifacts.
- **`llm/`**:
  - `schemas.py`: `AgentDecision`, `PlanTask`, `ExecutionPlan`, `PlanReview`, `TicketClassification`.
  - `prompts.py`: Centralized system prompts separated from orchestration logic.
  - `client.py`: OpenAI-compatible `AsyncOpenAI` client with bounded exponential-backoff retry plus clearly labeled deterministic `demo-fallback` mode when no API key is configured.
- **`guards/`**:
  - `timeout.py`: `run_with_timeout()` via `asyncio.wait_for`.
  - `retry.py`: `retry_async()` exponential backoff helper.
  - `validation.py`: Draft 2020-12 JSON Schema validator rejecting missing/extra/mistyped arguments.
  - `approval.py`: `ApprovalGuard` creating auditable pending requests and throwing `ApprovalRequiredError`.
- **`memory/`**:
  - `short_term.py`: In-run working memory dataclass tracking decisions & observations.
  - `long_term.py`: Database-backed `remember()` / `recall()` with overwrite protection.
  - `manager.py`: Unified facade combining conversations + long-term memory context formatting.
- **`tools/`**:
  - `registry.py`: `ToolDefinition`, `ToolRegistry` (`describe_tools()`, `validate()`, `execute()`).
  - `file_tools.py`: `read_file` and `word_count`.
  - `calculator.py`: Safe AST arithmetic evaluator (zero `eval()`/`exec()`).
  - `memory_tools.py`: `remember` and `recall`.
  - `artifact_tools.py`: Approval-gated `write_file`.
- **`agents/`**:
  - `assistant.py`: `StatelessAssistant` (L0) and `MemoryAssistant` (L1).
  - `agent.py`: `AutonomousAgent` (L2/L3 Reason → Act → Observe loop).
  - `planner.py`, `executor.py`, `orchestrator.py`: L4 multi-agent planner–executor with bounded replanning.
- **`scenarios/support_ticket_router/`**:
  - `router.py`: Dynamic ticket classification (`billing`, `bug`, `how-to`), outage escalation rule, calculator cross-check, approval-gated `routing.csv` generation.
- **`traces/`**:
  - `recorder.py`, `exporter.py`, `replay.py`: DB persistence, sanitized JSON export to `backend/traces/`, and safe replay plan generator.

## Frontend Modules (`frontend/src/`)

- `layouts/AppLayout.tsx`: Responsive dark developer-tool shell inspired by Linear/Vercel with live provider badge and pending approval counter.
- `services/api.ts` & `types/api.ts`: Centralized Axios client and strict TypeScript interfaces.
- `pages/`: 11 live API-connected screens (`Dashboard`, `Assistant`, `AgentPlayground`, `ToolsRegistry`, `MemoryExplorer`, `ExecutionHistory`, `TraceViewer`, `ScenarioRunner`, `GuardrailMonitor`, `Settings`, `Documentation`).
