# Architecture Overview

The repository separates **Frontend**, **Backend**, and **Database** into independent layers communicating over clean REST contracts (`/api/v1`).

```text
agentic-ai-platform/
├── frontend/                  # React + Vite + TypeScript + Tailwind UI
│   └── src/
│       ├── components/common/ # StatusBadge, PageHeader, LoadingState, EmptyState
│       ├── layouts/           # Responsive AppLayout (sidebar, mobile drawer, header)
│       ├── pages/             # 11 full-featured application pages
│       ├── services/          # Typed Axios API client
│       ├── types/             # TypeScript API contracts
│       └── test/              # Vitest component tests
├── backend/                   # Python + FastAPI + SQLAlchemy + Alembic
│   ├── alembic/               # Database migration environment & 0001_initial_schema
│   ├── app/
│   │   ├── api/               # Routes, dependencies, Pydantic request schemas
│   │   ├── agents/            # L0/L1 Assistant, L2/L3 AutonomousAgent, L4 Planner/Executor/Orchestrator
│   │   ├── core/              # Settings, logging + secret redaction, security, exceptions
│   │   ├── database/          # Connection, 10 ORM models, repository classes
│   │   ├── guards/            # Timeout, retry, JSON schema validation, approval guard
│   │   ├── llm/               # Centralized OpenAI-compatible client, prompts, schemas
│   │   ├── memory/            # ShortTermMemory, LongTermMemory (DB), MemoryManager
│   │   ├── scenarios/         # Scenario B: Support Ticket Router
│   │   ├── services/          # Dashboard analytics aggregation
│   │   ├── tools/             # Typed ToolRegistry + 6 tools
│   │   └── traces/            # TraceRecorder, JSON exporter, safe replay planner
│   ├── scripts/run_demos.py   # Generates live traces & artifacts/routing.csv
│   ├── workspace/             # Sandboxed read-only inputs (notes.txt, tickets.json)
│   ├── artifacts/             # Approval-gated outputs (routing.csv)
│   ├── traces/                # Exported JSON trace snapshots
│   └── tests/                 # 32 unit, integration, cross-process & scenario tests
├── docs/                      # Design, schema, API, testing, reflection & demo docs
└── docker-compose.yml         # PostgreSQL + optional Redis + Backend + Frontend
```

## Key Separation Boundaries

1. **No Agent Logic in Frontend**: The React app only renders state and sends validated HTTP requests to `/api/v1`.
2. **Prompts Separated from Orchestration**: All LLM system prompts live in `backend/app/llm/prompts.py`.
3. **Centralized Guarded Tool Execution**: Both autonomous agents AND direct `/tools/{name}/execute` API requests pass through the exact same `ToolRegistry.execute()` validation, timeout, and approval pipeline.
4. **No Hidden Chain-of-Thought**: Only concise action summaries, tool selections, sanitized arguments, observations, and execution durations are persisted and displayed.
