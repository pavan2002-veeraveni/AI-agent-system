# Agentic AI Platform — From AI Assistants to Autonomous AI Agents

A modular, full-stack Agentic AI Platform demonstrating the five-level evolution from a **stateless LLM assistant (L0)** to a **multi-agent planner–executor system with self-correction (L4)**, backed by a **FastAPI** engine, **PostgreSQL** persistence (with optional SQLite quick-start for local evaluation), **React + TypeScript + Tailwind CSS** dashboard, structured execution traces, six mandatory guardrails, and **Scenario B – AI Support Ticket Router**.

## Architecture Overview

- **Frontend (`frontend/`)**: React 18, Vite, TypeScript, Tailwind CSS, Lucide React, React Router DOM, TanStack Query, Axios, Recharts.
- **Backend (`backend/`)**: Python 3.10+, FastAPI, Pydantic v2, OpenAI Python SDK configured for **OpenRouter** (or any OpenAI-compatible model endpoint), SQLAlchemy 2.0, Alembic migrations, Pytest.
- **Database**: PostgreSQL 16+ (primary, native `UUID` and `JSONB`), with seamless SQLite fallback via `DATABASE_URL` when PostgreSQL isn't configured locally. Optional Redis profile included in Docker Compose (core app works without Redis).

## Five Levels of AI Capability

| Level | System | Implementation |
|---|---|---|
| **L0** | Stateless Assistant | `backend/app/agents/assistant.py` (`StatelessAssistant`) — single prompt, zero memory, zero tools |
| **L1** | Assistant with Memory | `backend/app/memory/*` — persisted conversations + durable key-value long-term memory (`remember`/`recall`) |
| **L2** | Tool-Calling Assistant | `backend/app/tools/*` — typed JSON-schema tool registry with strict validation, timeouts, and approval gating |
| **L3** | Autonomous Agent | `backend/app/agents/agent.py` — bounded Reason → Act → Observe loop (`MAX_STEPS=8`) with full JSON traces |
| **L4** | Multi-Agent System | `backend/app/agents/planner.py`, `executor.py`, `orchestrator.py` — Planner–Executor with failure detection & replanning |

---

## Quick Start (Local Development)

### 1. Backend

```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\activate
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
copy .env.example .env   # or cp .env.example .env
```

Edit `backend/.env`:
- Set `OPENROUTER_API_KEY` (default, with `OPENROUTER_BASE_URL=https://openrouter.ai/api/v1` and `LLM_MODEL=openai/gpt-4o-mini`) or alternatively `OPENAI_API_KEY` / local Ollama `OPENAI_BASE_URL=http://localhost:11434/v1`.
- Set `DATABASE_URL` to PostgreSQL (`postgresql+psycopg2://postgres:password@127.0.0.1:5432/agentic_ai`) or temporarily `sqlite:///./agentic_ai.db`.
- If no API key is configured and `LLM_DEMO_FALLBACK=true`, the backend runs a clearly labeled deterministic local engine (`demo-fallback`) that still executes the real agent loop, calls real tools on actual files, enforces all guardrails, and never hardcodes answers.

Run migrations and start the API:

```bash
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

### 2. Frontend

```bash
cd frontend
npm install
npm run dev
```

Open:
- **Frontend UI**: http://localhost:5173
- **Backend API**: http://localhost:8000
- **Swagger / OpenAPI Docs**: http://localhost:8000/docs

### 3. Docker Compose

```bash
docker compose up --build
# Optional Redis profile:
docker compose --profile with-redis up --build
```

### 4. Tests & Evidence Scripts

```bash
# Backend unit, integration, guardrail, cross-process memory & scenario tests
pytest -v backend/tests

# End-to-end demo suite (exports traces + artifacts/routing.csv)
python backend/scripts/run_demos.py

# Reproducible guardrail, schema, secret-scan & cross-process memory evidence
python backend/scripts/capture_evidence.py

# Frontend tests & production build
cd frontend
npm test
npm run build
```

---

## Assessment Evidence (Tasks 1–6 & Stretch Task)

### Task 1 — Stateless Baseline (L0)

Live OpenRouter (`openai/gpt-4o-mini`) output for `"How many words are in the file notes.txt?"`:

```text
I cannot access files or perform actions like reading local files. You can check the word count in the file "notes.txt" using a text editor or a command line tool. If you need help with that, let me know!
```

**Missing capabilities (two sentences):** The stateless L0 baseline is missing **tools** (it has no filesystem access or registered functions to inspect `notes.txt`) and an **agent loop** (it cannot act, observe real results, and iterate toward a verified answer). It also lacks **state/memory**, because every call receives only the single current prompt with no retained history or persistent facts.

### Task 2 — Tools with Real Schemas (`describe_tools()`)

Exact output from `python backend/scripts/capture_evidence.py`:

```text
- read_file: Read a UTF-8 text file from the sandboxed workspace directory. Blocks path traversal and oversized files.
  required: [path]
  schema: {'type': 'object', 'properties': {'path': {'type': 'string', 'minLength': 1, 'description': "Relative file path inside workspace/, e.g. 'notes.txt'."}}, 'required': ['path'], 'additionalProperties': False}
- word_count: Count whitespace-separated words in a text string and return the numerical count.
  required: [text]
  schema: {'type': 'object', 'properties': {'text': {'type': 'string', 'description': 'Text content whose words will be counted.'}}, 'required': ['text'], 'additionalProperties': False}
- calculator: Safely evaluate an arithmetic expression (+, -, *, /, **, unary -) using Python AST parsing.
  required: [expression]
  schema: {'type': 'object', 'properties': {'expression': {'type': 'string', 'minLength': 1, 'description': "Arithmetic expression to evaluate, e.g. '2**10' or '1250 + 450'."}}, 'required': ['expression'], 'additionalProperties': False}
- remember: Persist a durable key-value fact into PostgreSQL long-term memory across restarts.
  required: [key, value]
  schema: {'type': 'object', 'properties': {'key': {'type': 'string', 'minLength': 1, 'description': 'Unique memory key.'}, 'value': {'type': 'string', 'minLength': 1, 'description': 'Value to store.'}, 'memory_type': {'type': 'string', 'description': 'Category such as fact, preference, or project.'}, 'scope': {'type': 'string', 'description': 'Scope such as global or conversation id.'}, 'allow_overwrite': {'type': 'boolean', 'description': 'Whether an existing key may be updated.'}}, 'required': ['key', 'value'], 'additionalProperties': False}
- recall: Retrieve a durable fact by key from PostgreSQL long-term memory.
  required: [key]
  schema: {'type': 'object', 'properties': {'key': {'type': 'string', 'minLength': 1, 'description': 'Memory key to look up.'}}, 'required': ['key'], 'additionalProperties': False}
- write_file [REQUIRES APPROVAL]: Write a generated output file inside the artifacts/ directory. Always requires explicit user approval before executing.
  required: [path, content]
  schema: {'type': 'object', 'properties': {'path': {'type': 'string', 'minLength': 1, 'description': "Relative output filename inside artifacts/, e.g. 'routing.csv'."}, 'content': {'type': 'string', 'description': 'UTF-8 file content to write.'}}, 'required': ['path', 'content'], 'additionalProperties': False}
```

Unit tests prove `calculator("2**10") == "1024"`, `calculator("__import__('os')")` is rejected via AST allow-listing, missing/extra args are rejected, unknown tools are rejected, and `../requirements.txt` path traversal is blocked.

### Task 3 — Autonomous Agent Loop (L3) & Live OpenRouter Trace

Live OpenRouter (`openai/gpt-4o-mini`) run **`3a84c861-73de-4ee5-b924-a5e5c0b1b4b8`** ([trace file](backend/traces/3a84c861-73de-4ee5-b924-a5e5c0b1b4b8.json)) for `"Read notes.txt, sum every number in it, and report the total."`:
- **Step 1 (`read_file`)**: read `notes.txt` → retrieved real contents.
- **Step 2 (`calculator`)**: evaluated `1250 + 450 + 300 + 175 + 225 + 12` → observation `2412`.
- **Step 3 (`final`)**: returned **`"2412"`** (`status: completed`, `total_steps: 3`, `llm_provider: openrouter`).

Live OpenRouter step-limit proof: run **`61e07354-8db8-4810-a626-fd2a0caa61da`** ([trace file](backend/traces/61e07354-8db8-4810-a626-fd2a0caa61da.json)) terminated cleanly with `step_limit_reached` after hitting `MAX_STEPS=3`.

**Task 1 vs. Task 3 comparison:** Given a question about `notes.txt`, the Task 1 stateless assistant immediately admitted it could not read local files or execute actions, because a single LLM completion has no grounding outside its prompt. In Task 3, the exact same model operates inside a bounded Reason → Act → Observe loop with registered tools: it autonomously chooses `read_file` to inspect the workspace, extracts the six real numbers (`1250, 450, 300, 175, 225, 12`), passes their sum to the AST `calculator`, observes `2412`, and chooses `action="final"` only after verifying the result. This demonstrates the core shift from text generation to grounded, goal-driven execution.

### Task 4 — Memory and State (L1)

Verified across two independent OS processes with **live OpenRouter**:
- **Process 1 (`remember`)**: [`backend/traces/6fd6af31-c7f2-46c4-8a1d-13e449cba0a3.json`](backend/traces/6fd6af31-c7f2-46c4-8a1d-13e449cba0a3.json) — stored `project_deadline = 30 December 2026`.
- **Process 2 (`recall`)**: [`backend/traces/a22cd67d-59a8-4638-aa02-a8ba51354575.json`](backend/traces/a22cd67d-59a8-4638-aa02-a8ba51354575.json) — recalled **`30 December 2026`** cleanly in a brand-new OS process.

Structured JSON trace snapshots are persisted both in the database (`execution_traces`) and under `backend/traces/<run_id>.json`.

### Task 5 — Six Guardrail Log Excerpts

1. **Step limit** (`backend/traces/4e1ba3cf-2d91-4c29-981f-8e718b93257f.json`):
   ```text
   [STEP LIMIT] Run 4e1ba3cf-2d91-4c29-981f-8e718b93257f [step_limit_reached] steps=3: Terminated after reaching MAX_STEPS limit (3) without a final answer.
   ```
2. **Tool timeout**:
   ```text
   2026-12-21 21:06:27,206 | WARNING | app.guards.timeout | Tool 'slow_tool' timed out after 0.05s
   [TIMEOUT] Tool 'slow_tool' exceeded timeout limit of 0.05s.
   ```
3. **Model retry (exponential backoff)**:
   ```text
   2026-12-21 21:06:27,206 | WARNING | app.guards.retry | Transient failure on attempt 1/3 (ConnectionError). Retrying in 0.05s.
   2026-12-21 21:06:27,269 | WARNING | app.guards.retry | Transient failure on attempt 2/3 (ConnectionError). Retrying in 0.10s.
   [RETRY RESOLVED] result=ok attempts=3
   ```
4. **Schema & AST security validation**:
   ```text
   [SCHEMA REJECT] Schema validation failed for tool 'calculator': 'expression' is a required property
   [AST SECURITY REJECT] Unsupported expression construct 'Call' rejected by AST calculator.
   [PATH TRAVERSAL REJECT] Path traversal blocked: '../requirements.txt' escapes permitted directory.
   ```
5. **User confirmation (approval gate)**:
   ```text
   [APPROVAL REQUIRED] Approval required before executing 'write_file'. (approval_id=a98d0131-10f0-47c3-a134-5bd2f9bf4ed6)
   ```
6. **Secret hygiene scan**:
   ```text
   [SECRET SCAN] files_with_keys=0 hits=[]
   ```

### Task 6 — Scenario B (AI Support Ticket Router) & Stretch Task (L4)

- **Scenario B (Live OpenRouter LLM classification)**: [`backend/traces/cf5a804f-bc73-45f5-952d-d45f82889f3b.json`](backend/traces/cf5a804f-bc73-45f5-952d-d45f82889f3b.json) (`classification_mode: "llm"`) — reads `backend/workspace/tickets.json` (10 tickets), classifies each via live OpenRouter into `billing` / `bug` / `how-to`, enforces outage escalation (`T002`, `T006`), cross-checks counts via `calculator`, pauses for explicit approval, and writes [`backend/artifacts/routing.csv`](backend/artifacts/routing.csv) (`sha256=b6da3143feac3a94`).
- **L4 Stretch Task (Live OpenRouter Planner + Executor + Self-Correction)**: [`backend/traces/8894d000-e99e-4516-8d00-9dd0374b1ff7.json`](backend/traces/8894d000-e99e-4516-8d00-9dd0374b1ff7.json) — `status: completed`, `steps: 7`, **`replans_used: 2`**, recovers from missing `missing_q4_draft.txt` to read `notes.txt` and compute **`2412`**.

---

## Reflection (~300 words)

Building this Agentic AI Platform highlighted the fundamental architectural shift separating a stateless assistant from an autonomous, production-grade agent. An L0 assistant is merely a single-shot text function: given `"How many words are in the file notes.txt?"`, it can only explain what it cannot do because it lacks perception and action. By contrast, an L3 agent wraps the model inside a bounded **Reason → Act → Observe** control loop where each decision selects a typed tool, validates its arguments, observes real-world feedback, and updates working state until a termination criterion is met.

Tool selection only becomes reliable when every capability exposes a strict JSON Schema and fails cleanly on bad inputs. Replacing `eval()` with an AST-based calculator and confining file reads and writes inside sandboxed directories proved essential so model mistakes—or adversarial strings like `__import__('os')` or `../requirements.txt`—cannot become security incidents.

Adding **persistent memory** (both conversation history and `remember`/`recall` records in SQL) transformed the system from reactive to stateful. Verifying recall in a brand-new OS process confirmed that state genuinely outlives runtime memory rather than hiding inside a Python dictionary.

Guardrails turned autonomy from risky to governable. Step limits stop infinite loops on impossible goals, asynchronous timeouts isolate slow operations, exponential-backoff retries absorb transient LLM errors without hiding permanent bugs, and human-in-the-loop approvals ensure mutating operations like writing `routing.csv` never occur without explicit consent. Equally valuable, structured execution traces—storing concise action summaries, arguments, observations, and timings without exposing hidden chain-of-thought—made debugging straightforward when issues like substring false positives (`T010` matching `"down"` inside `"downtime"`), step-numbering resets, or driver mismatches appeared.

Overall, extending the loop into an L4 planner–executor system showed that reliable autonomy is mostly disciplined systems engineering: tight interfaces, clear boundaries, auditable state, and deterministic recovery when steps fail.

---

## Documentation Index

- [SYSTEM_DESIGN.md](docs/SYSTEM_DESIGN.md)
- [ARCHITECTURE.md](docs/ARCHITECTURE.md)
- [DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md)
- [API_DOCUMENTATION.md](docs/API_DOCUMENTATION.md)
- [CODEBASE.md](docs/CODEBASE.md)
- [IMPLEMENTATION_GUIDE.md](docs/IMPLEMENTATION_GUIDE.md)
- [TESTING_REPORT.md](docs/TESTING_REPORT.md)
- [REFLECTION.md](docs/REFLECTION.md)
- [DEMO_SCRIPT.md](docs/DEMO_SCRIPT.md)
