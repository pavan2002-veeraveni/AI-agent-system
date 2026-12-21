# API Documentation (`/api/v1`)

Interactive OpenAPI / Swagger UI is served live at `http://localhost:8000/docs`.

## Error Response Format

All application errors return a consistent JSON structure:

```json
{
  "error": "security_violation",
  "message": "Path traversal blocked: '../secret.txt' escapes permitted directory.",
  "details": {}
}
```

## Endpoints

### Health & System
- `GET /api/v1/health` — Service health and effective LLM provider.
- `GET /api/v1/dashboard/summary` — Live KPI totals from DB.
- `GET /api/v1/dashboard/analytics` — Time trends, status/tool/level distributions, durations.
- `GET /api/v1/dashboard/system-info` — Non-secret runtime configuration and guardrail thresholds.

### Assistant (L0 / L1)
- `POST /api/v1/assistant/chat` — Body: `{ prompt, mode: "L0"|"L1", conversation_id? }`.
- `GET /api/v1/assistant/conversations` — Paginated conversation list.
- `GET /api/v1/assistant/conversations/{id}` — Full conversation message history.
- `DELETE /api/v1/assistant/conversations/{id}` — Delete conversation and cascade messages.

### Agent (L2 / L3 / L4)
- `POST /api/v1/agent/run` — Body: `{ goal, agent_level: "L2"|"L3"|"L4", max_steps? }`.
- `GET /api/v1/agent/runs` — Filterable by `agent_level`, `status`, paginated via `limit`/`offset`.
- `GET /api/v1/agent/runs/{id}` — Run metadata + ordered execution steps.
- `GET /api/v1/agent/runs/{id}/steps` — Steps only.
- `POST /api/v1/agent/runs/{id}/cancel` — Cancel active or awaiting-approval run.

### Tools Registry (L2)
- `GET /api/v1/tools` — All registered tools with JSON schemas and DB execution counts.
- `GET /api/v1/tools/{name}` — Single tool schema and metadata.
- `POST /api/v1/tools/{name}/execute` — Guarded direct execution (`arguments`, optional `approval_id`).

### Memory (L1)
- `GET /api/v1/memory` — List all durable facts (filter by `scope`, `memory_type`).
- `POST /api/v1/memory` — Create/update memory (`key`, `value`, `memory_type`, `scope`, `allow_overwrite`).
- `GET /api/v1/memory/{key}` — Recall fact by key.
- `DELETE /api/v1/memory/{key}` — Delete fact by key.

### Traces & Safe Replay
- `GET /api/v1/traces` — List exported traces.
- `GET /api/v1/traces/{run_id}` — Full trace payload.
- `GET /api/v1/traces/{run_id}/download` — Download JSON file attachment.
- `POST /api/v1/traces/{run_id}/replay-plan` — Generates safe replay plan marking mutating tools as `requires_fresh_approval`.

### Scenario B – Support Ticket Router
- `GET /api/v1/scenarios/support-router/input` — Preview `workspace/tickets.json`.
- `POST /api/v1/scenarios/support-router/run` — Classify tickets, verify counts via calculator, pause at approval gate before writing `routing.csv`.
- `GET /api/v1/scenarios/support-router/results/{run_id}` — Retrieve classification summary.
- `GET /api/v1/scenarios/support-router/artifacts/{run_id}` — Download generated `routing.csv` (404 until approved).

### Approvals & Guardrails
- `GET /api/v1/approvals/pending` — Pending human approval queue.
- `GET /api/v1/approvals` — All approval requests.
- `POST /api/v1/approvals/{id}/approve` — Explicitly approve and execute linked operation.
- `POST /api/v1/approvals/{id}/reject` — Reject and prevent execution.
- `GET /api/v1/guardrails/events` — Filterable audit log (`event_type`, `severity`).
- `GET /api/v1/guardrails/summary` — Counts grouped by type and severity.
