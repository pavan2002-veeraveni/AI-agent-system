# Implementation Guide

## Environment Setup

1. Copy `backend/.env.example` to `backend/.env`.
2. Configure either:
   - **PostgreSQL (recommended / Docker)**: `DATABASE_URL=postgresql+psycopg://postgres:password@localhost:5432/agentic_ai`
   - **SQLite (local quick evaluation)**: `DATABASE_URL=sqlite:///./agentic_ai.db`
3. Optionally configure a live OpenAI-compatible model:
   - OpenAI: set `OPENAI_API_KEY` and `LLM_MODEL=gpt-4o-mini`.
   - Ollama local server: set `OPENAI_BASE_URL=http://localhost:11434/v1` and `LLM_MODEL=llama3.2`.

## Database Migrations

```bash
cd backend
alembic upgrade head
```

## Running Tests

```bash
# Backend
pytest -v backend/tests

# Frontend
cd frontend
npm test
npm run build
```

## Documented Failure & Fix (Scenario B & Test Verification)

1. **Driver Import Failure (`psycopg` v3 missing on local Windows host)**
   - *Symptom*: `ModuleNotFoundError: No module named 'psycopg'` when loading `connection.py` while `psycopg2` was installed.
   - *Fix*: Added `_normalize_database_url()` in `backend/app/database/connection.py` to transparently fall back to `postgresql+psycopg2://` if `psycopg` v3 is absent.
2. **Scenario B Resume Step Numbering & Replay Count**
   - *Symptom*: When Scenario B resumed after user approval, step numbers restarted at `1`, producing duplicate step numbers and `skipped_write_operations == 2`.
   - *Fix*: Updated `SupportTicketRouterScenario.execute()` to continue step numbering from `len(self.runs.get_steps(run.id))`, keeping trace steps strictly chronological while still flagging every mutating `write_file` step as `requires_fresh_approval` during safe replay.
3. **Cross-Process Memory Test Binding**
   - *Symptom*: Subprocess script imported `SessionLocal` by value before calling `reconfigure_database()`, binding to the old engine.
   - *Fix*: Imported the `connection` module and invoked `connection.SessionLocal()` dynamically after reconfiguration.
4. **Scenario B Substring False Positive (`T010`: "downtime" matched `"down"`)**
   - *Symptom*: Ticket `T010` (*"How to rotate API keys without downtime"*) was misclassified as `bug` because raw substring `"down"` matched `"downtime"`, and `T007` matched `"configuration guidance"` before `"documentation"`.
   - *Fix*: Added word-boundary matching (`_keyword_hit`) and replaced raw `"down"` with explicit outage phrases (`"service down"`, `"portal is down"`), then added regression assertions for `T007` and `T010` in `test_api_and_scenario.py`.
