# Database Schema – Agentic AI Platform

Primary database: **PostgreSQL 16** (with SQLAlchemy 2.0 `Uuid` and `JSON().with_variant(JSONB, "postgresql")` types so native `UUID` and `JSONB` are used on PostgreSQL while automated tests can also run seamlessly against SQLite).

Migrations are managed by **Alembic** (`backend/alembic/versions/0001_initial_schema.py`).

## Entity Relationship Diagram

```mermaid
erDiagram
    conversations ||--o{ messages : contains
    conversations ||--o{ agent_runs : scopes
    agent_runs ||--o{ agent_steps : executes
    agent_runs ||--o{ execution_traces : produces
    agent_runs ||--o{ guardrail_events : triggers
    agent_runs ||--o{ approval_requests : requests
    agent_runs ||--o{ generated_artifacts : creates
    tools {
        uuid id PK
        string name UK
        text description
        jsonb argument_schema
        boolean is_enabled
        boolean requires_approval
        timestamp created_at
    }
    memories {
        uuid id PK
        string memory_key UK
        text memory_value
        string memory_type
        string scope
        timestamp created_at
        timestamp updated_at
    }
    conversations {
        uuid id PK
        string title
        string status
        timestamp created_at
        timestamp updated_at
    }
    messages {
        uuid id PK
        uuid conversation_id FK
        string role
        text content
        timestamp created_at
    }
    agent_runs {
        uuid id PK
        uuid conversation_id FK
        text goal
        string agent_level
        string status
        int total_steps
        text final_answer
        string llm_provider
        timestamp started_at
        timestamp completed_at
        text error_message
    }
    agent_steps {
        uuid id PK
        uuid run_id FK
        int step_number
        string role
        string action
        string tool_name
        jsonb tool_arguments
        text observation
        string status
        float execution_duration
        timestamp created_at
    }
    execution_traces {
        uuid id PK
        uuid run_id FK
        jsonb trace_data
        string trace_file_path
        timestamp created_at
    }
    guardrail_events {
        uuid id PK
        uuid run_id FK
        string event_type
        text description
        string severity
        timestamp created_at
    }
    approval_requests {
        uuid id PK
        uuid run_id FK
        string tool_name
        string requested_action
        jsonb arguments
        string status
        timestamp requested_at
        timestamp resolved_at
    }
    generated_artifacts {
        uuid id PK
        uuid run_id FK
        string file_name
        string file_type
        string storage_path
        timestamp created_at
    }
```

## Table Summary & Indexes

1. **`conversations`**: Stores chat sessions for L0/L1 assistant and optional agent run scoping. Indexed on `updated_at`.
2. **`messages`**: Stores chronological user/assistant messages (`ON DELETE CASCADE`). Indexed on `(conversation_id, created_at)`.
3. **`agent_runs`**: Tracks every L0/L1/L2/L3/L4/Scenario execution with status (`running`, `awaiting_approval`, `completed`, `failed`, `step_limit_reached`, `cancelled`). Indexed on `status`, `agent_level`, `started_at`.
4. **`agent_steps`**: Ordered step log per run (`ON DELETE CASCADE`). Indexed on `(run_id, step_number)` and `tool_name`.
5. **`tools`**: Registry metadata synced from backend `ToolRegistry` at startup. Unique index on `name`.
6. **`memories`**: Durable long-term key-value memory store surviving restarts and separate processes. Unique constraint on `memory_key`, indexed on `memory_type` and `scope`.
7. **`execution_traces`**: Full JSON trace snapshots per run linked to `backend/traces/{run_id}.json`.
8. **`guardrail_events`**: Audit trail for `step_limit`, `tool_timeout`, `model_retry`, `schema_validation`, `approval_required`, `approval_approved`, `approval_rejected`, `security_violation`. Indexed on `event_type`, `severity`, `created_at`.
9. **`approval_requests`**: Explicit human-in-the-loop approval records linked to `run_id` and exact tool arguments. Indexed on `status`, `run_id`.
10. **`generated_artifacts`**: References files produced by agents (e.g., `routing.csv`) inside `backend/artifacts/`.

## Persistence Strategy

- No secrets or API keys are ever stored in the database.
- All queries use SQLAlchemy ORM parameterized bindings.
- Traces and artifacts exist both in DB metadata (`execution_traces`, `generated_artifacts`) and on disk (`backend/traces/`, `backend/artifacts/`) for portability and GitHub submission evidence.
