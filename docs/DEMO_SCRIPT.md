# Demonstration Video Script

Duration: ~5–7 minutes

1. **Introduction & Architecture (30s)**
   - Show the Dashboard (`/`) running live metrics from the backend database.
   - Briefly explain the separation: React frontend, FastAPI engine, PostgreSQL/SQLAlchemy DB.

2. **L0 Stateless Assistant vs L3 Autonomous Agent (60s)**
   - Open **AI Assistant** (`/assistant`) in **L0 Stateless** mode.
   - Ask: *"How many words are in the file notes.txt?"* → Point out the refusal due to zero tool access.
   - Switch to **Agent Playground** (`/playground`), select preset **L3: Read & Sum notes.txt**, and click **Execute Agent**.
   - Highlight the two tool calls (`read_file` → `calculator`) and the exact real total **`2412`**.

3. **L2 Tool Registry & Guardrails (60s)**
   - Open **Tools Registry** (`/tools`), inspect JSON schemas and `[REQUIRES APPROVAL]` badge on `write_file`.
   - Execute `calculator` with `{"expression": "2**10"}` → `1024`.
   - Execute `calculator` with `{"expression": "__import__('os')"}` → blocked (`403 security_violation`).

4. **L1 Persistent Memory (45s)**
   - In **Agent Playground**, run *"My project deadline is 30 December 2026."* (calls `remember`).
   - Open **Memory Explorer** (`/memory`) to confirm DB persistence.
   - Switch to **AI Assistant** → **L1 Memory**, ask *"What is my project deadline?"* → recalls `30 December 2026`.

5. **Step-Limit Guardrail (30s)**
   - Run preset **L3: Step-limit guardrail test** → terminates cleanly with `step_limit_reached`.

6. **Scenario B – AI Support Ticket Router & Approval Gate (90s)**
   - Open **Scenario Runner** (`/scenarios`), inspect `tickets.json`, click **Run Ticket Router**.
   - Show it paused at **Explicit Approval Required** (10 tickets, 2 outage escalations: `T002`, `T006`).
   - Click **Approve & Write CSV**, preview the generated CSV, and download `routing.csv`.

7. **L4 Multi-Agent Self-Correction (45s)**
   - In **Agent Playground**, run preset **L4: Fail → Replan → Recover**.
   - Open **Trace Viewer** (`/traces`), show the initial failed `read_file`, planner `replan#1`, recovery on `notes.txt`, and final completion.

8. **Trace Replay & Guardrail Monitor (30s)**
   - Click **Safe Replay Plan** to prove `write_file` steps require fresh approval.
   - Open **Guardrail Monitor** (`/guardrails`) to show the complete audit trail.
