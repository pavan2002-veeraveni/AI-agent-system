# Testing Report

## Test Environment
- OS: Windows
- Python: 3.13.15 (`pytest 9.2.0`, `pytest-asyncio 1.5.0`)
- Node.js: v24.13.0 (`vitest`, `vite`)
- LLM mode in automated tests: Deterministic `demo-fallback` and explicit mock invalid-JSON LLM (zero external network calls).

## Backend Automated Test Suite (`pytest -v backend/tests`)

**Result: 32 passed, 0 failed (10.73s)**

| Group | Test Case | Expected | Actual | Status |
|---|---|---|---|---|
| API & Scenario | `test_health_and_system_info` | 200 OK, no secrets exposed | Passed | PASS |
| API & Scenario | `test_assistant_l0_and_l1_conversation_persistence` | L0 stateless, L1 persists messages & reads memory | Passed | PASS |
| API & Scenario | `test_tools_endpoints_and_validation` | `2**10=1024`, `__import__('os')` returns 403 | Passed | PASS |
| API & Scenario | `test_agent_run_and_dashboard_metrics` | L3 sums `notes.txt` (=2412), updates live dashboard KPIs | Passed | PASS |
| API & Scenario | `test_scenario_b_approval_gate_csv_artifact_and_safe_replay` | Pauses pre-approval (404 artifact), writes CSV on approve, T002 & T006 escalated, replay skips write | Passed | PASS |
| API & Scenario | `test_approval_rejection_blocks_execution` | Reject cancels write; artifact remains 404 | Passed | PASS |
| L0 & Memory | `test_l0_cannot_read_notes_txt` | Explicitly refuses due to missing tool access | Passed | PASS |
| L0 & Memory | `test_memory_persists_across_independent_processes` | Subprocess B recalls `30 December 2026` saved by Subprocess A | Passed | PASS |
| L0 & Memory | `test_overwrite_protection` | Raises `ConflictError` when `allow_overwrite=False` | Passed | PASS |
| L3 Agent | `test_reads_notes_and_sums_numbers_with_two_tools` | Calls `read_file` + `calculator`, returns `2412` + trace | Passed | PASS |
| L3 Agent | `test_step_limit_stops_impossible_goal` | Stops at `max_steps=3`, logs `step_limit` event | Passed | PASS |
| L3 Agent | `test_invalid_json_decision_recorded_and_recovered` | Logs `schema_validation` event, recovers cleanly | Passed | PASS |
| L3 Agent | `test_memory_tools_remember_and_recall_via_agent` | Saves and recalls deadline via tool calls | Passed | PASS |
| L4 Multi-Agent | `test_l4_revises_plan_after_failure_and_completes` | Failure triggers `replan#1`, recovers on `notes.txt` | Passed | PASS |
| Guardrails | `test_timeout_guardrail` | Raises `ToolTimeoutError` after 0.05s | Passed | PASS |
| Guardrails | `test_retry_exponential_backoff_succeeds_on_third_attempt` | Retries 3 times with delays `[0.02, 0.04]` | Passed | PASS |
| Guardrails | `test_secret_redaction` | Redacts API keys, bearer tokens, passwords | Passed | PASS |
| Tools | `test_power_two_to_ten` / `basic_arithmetic_and_unary` | `1024`, `-200` | Passed | PASS |
| Tools | `test_rejects_code_injection_import` / `function_calls` / `div0` | Rejected safely without `eval()` | Passed | PASS |
| Tools | `test_read_notes_txt` / `blocks_path_traversal` / `blocks_absolute_path` / `missing_file` | Sandboxed properly | Passed | PASS |
| Tools | `test_word_count` / `describe_tools` / missing/extra/invalid args / approval gate | All enforced | Passed | PASS |

## L0 vs L3 Comparison Evidence (Live OpenRouter `openai/gpt-4o-mini`)

- **Task 1 (L0 Stateless)**: Prompt *"How many words are in the file notes.txt?"* → `"I cannot access files or perform actions like reading local files. You can check the word count in the file \"notes.txt\" using a text editor or a command line tool. If you need help with that, let me know!"`
- **Task 3 (L3 Autonomous — Trace `b3a666b9-0fd3-4300-9582-5fbf68b2060d`)**: Goal *"Read notes.txt, sum every number in it, and report the total."* → Calls `read_file("notes.txt")` (2.75s), calls `calculator("1250 + 450 + 300 + 175 + 225 + 12")` (1.71s), returns **`"2412"`** (`status: completed`, `steps: 3`, `llm_provider: openrouter`).
- Also verified in deterministic `demo-fallback` mode (`58812dc1-f1c6-43fb-a40f-926c04ae3967`).

## Failures Encountered & Fixed
See [IMPLEMENTATION_GUIDE.md](IMPLEMENTATION_GUIDE.md#documented-failure--fix-scenario-b--test-verification) for the three real failures caught during execution and how each was fixed before re-running tests.
