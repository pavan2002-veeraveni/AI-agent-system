# System Design – Agentic AI Platform

## 1. Problem Statement

Conventional AI assistants operate as stateless prompt-completion engines: they cannot inspect files, invoke external tools, retain durable facts across sessions, pursue multi-step goals, or recover from failures. This platform demonstrates the engineering progression from a **stateless assistant (L0)** to a **memory-enabled assistant (L1)**, **tool-calling assistant (L2)**, **autonomous Reason → Act → Observe agent (L3)**, and **multi-agent planner–executor system with self-correction (L4)**.

## 2. Core Requirements & Traceability

| Requirement | Level | Module | Verification |
|---|---|---|---|
| Stateless single-turn completion | L0 | `app/agents/assistant.py` | Unit + API + `notes.txt` demo |
| Short-term & persistent long-term memory | L1 | `app/memory/*`, `app/tools/memory_tools.py` | Cross-process restart test |
| Typed tool registry & JSON schemas | L2 | `app/tools/registry.py`, `file_tools.py`, `calculator.py`, `artifact_tools.py` | AST calculator, path traversal, schema unit tests |
| Autonomous Reason→Act→Observe loop | L3 | `app/agents/agent.py` | `notes.txt` sum demo + impossible goal step-limit test |
| 6 Guardrails (steps, timeout, retry, schema, approval, secrets) | L2–L4 | `app/guards/*`, `app/core/*` | Unit + guardrail event audit |
| Scenario B: AI Support Ticket Router | L3 | `app/scenarios/support_ticket_router/` | Classification, outage escalation, approval-gated `routing.csv` |
| Planner–Executor self-correction | L4 | `app/agents/planner.py`, `executor.py`, `orchestrator.py` | Forced failure → replan → success trace |
| Structured traceability & safe replay | All | `app/traces/*` | DB + JSON export + replay skips writes without approval |
| Responsive web UI | All | `frontend/` | Vitest + live API integration |

## 3. High-Level Architecture

```text
                        USER (Browser)
                              |
                              v
               React + Vite + TypeScript UI
           (Dashboard, Assistant, Playground,
           Tools, Memory, Runs, Traces, Scenario,
                  Guardrails, Settings)
                              |
                     HTTP / JSON (REST)
                              |
                              v
                 FastAPI API Gateway (/api/v1)
                              |
       +----------------------+----------------------+
       |                      |                      |
       v                      v                      v
 AssistantService        AgentService          MemoryService
  (L0 / L1 chat)    (L2 / L3 / L4 / Scenario)   (PostgreSQL)
       |                      |                      |
       |                      v                      |
       |              AgentOrchestrator              |
       |                      |                      |
       |           +----------+----------+           |
       |           |                     |           |
       |           v                     v           |
       |     PlannerAgent          ExecutorAgent     |
       |           |                     |           |
       |           +----------+----------+           |
       |                      |                      |
       |                      v                      |
       |             Guardrails Layer                |
       |     (Schema, Approval, Timeout, Retry,      |
       |         Step Limit, Secret Hygiene)         |
       |                      |                      |
       |                      v                      |
       |                Tool Registry                |
       |  (read_file, word_count, calculator,        |
       |   remember, recall, write_file)             |
       |                      |                      |
       +----------------------+----------------------+
                              |
                              v
                        TraceManager
                              |
                  +-----------+-----------+
                  |                       |
                  v                       v
            PostgreSQL DB         backend/traces/*.json
          (10 ORM tables)       backend/artifacts/*.csv
```

## 4. Agent Execution Lifecycle (L3)

1. Create an `agent_runs` record in PostgreSQL with status `running`.
2. Build context with system prompt, tool descriptions from `ToolRegistry.describe_tools()`, optional short-term history, and the user goal.
3. Repeat up to `MAX_STEPS` (default `8`):
   - Call `LLMClient.decide()` with exponential-backoff retry (up to `MODEL_MAX_RETRIES=3`, delays `0.8s`, `1.6s`).
   - Validate JSON output against `AgentDecision` Pydantic schema. Invalid JSON generates a corrective observation and logs a `schema_validation` guardrail event.
   - If `action == "final"`, persist the final answer, export trace, and mark run `completed`.
   - Validate tool name, enabled flag, required arguments, types, and absence of unexpected arguments against the tool's JSON schema.
   - If `tool.requires_approval` is true (e.g., `write_file`), create an `approval_requests` row (`pending`), pause run (`awaiting_approval`), record guardrail event, and wait for explicit user approval via `/api/v1/approvals/{id}/approve` or `/reject`.
   - Execute tool inside `asyncio.wait_for(..., timeout=TOOL_TIMEOUT_SECONDS)`. Timeouts record a `tool_timeout` guardrail event and return a controlled observation.
   - Record `agent_steps` row with concise action explanation, sanitized arguments, observation, duration, and status. Never store hidden chain-of-thought.
4. If loop reaches `MAX_STEPS` without `final`, record a `step_limit` guardrail event, save trace, and return status `step_limit_reached`.

## 5. Multi-Agent Self-Correction (L4)

- **PlannerAgent** decomposes the goal into an ordered JSON plan (`PlanStep[]`) with task descriptions, suggested tools, and completion criteria.
- **ExecutorAgent** executes each step using the guarded `ToolRegistry` and returns structured `StepExecutionResult`.
- After each step, **PlannerAgent.review_and_replan()** inspects the result:
  - On `success`: advances to the next pending task (or synthesizes final answer when all tasks complete).
  - On `failure`: emits a revised remaining plan (up to a bounded `max_replans` cap), logs the revision event into the trace, and hands control back to `ExecutorAgent`.

## 6. LLM Integration Strategy

- Default integration uses the official `openai` Python SDK against any OpenAI-compatible endpoint (`OPENAI_API_KEY`, `OPENAI_BASE_URL`, `LLM_MODEL`).
- When no API key is configured and `LLM_DEMO_FALLBACK=true`, the client activates a transparent, deterministic local engine (`provider="demo-fallback"`) that still executes the real agent loop, calls real tools on actual files, enforces all guardrails, and never hardcodes answers. Every trace and API response indicates the active provider so real LLM and demo modes are never confused.

## 7. Security Boundaries & Guardrails

1. **Path Traversal Protection**: `read_file` resolves canonical paths against `WORKSPACE_DIR`; `write_file` resolves canonical paths against `ARTIFACTS_DIR` (or explicitly allowed workspace subdir) and rejects `..`, absolute escapes, and symlink escapes.
2. **AST Calculator**: Parses arithmetic expressions with Python's `ast.parse(..., mode="eval")` allowing only numeric constants and `+`, `-`, `*`, `/`, `**`, unary `+`/`-`. Zero `eval()`/`exec()`.
3. **Human-in-the-Loop Approvals**: Write/delete operations require an auditable DB approval linked to the exact `run_id`, tool name, and arguments. Replay never auto-executes writes.
4. **Secret Hygiene**: All credentials come from environment variables; logs redact keys matching sensitive patterns; frontend never receives API keys.
5. **CORS & Parameterized Queries**: Restricted origins via `FRONTEND_URL`; all SQL uses SQLAlchemy ORM parameterized statements.
