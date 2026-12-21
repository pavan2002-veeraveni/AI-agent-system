"""End-to-end live integration audit for the Agentic AI Platform (Vite proxy -> FastAPI -> DB)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
FRONTEND_ROOT = REPO_ROOT / "frontend"


def fetch(
    url: str,
    method: str = "GET",
    data: dict | None = None,
    headers: dict[str, str] | None = None,
) -> tuple[int, dict[str, str], str]:
    hdrs = {"Content-Type": "application/json"}
    if headers:
        hdrs.update(headers)
    body = json.dumps(data).encode("utf-8") if data is not None else None
    req = urllib.request.Request(url, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.status, dict(resp.headers), resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as err:
        return err.code, dict(err.headers), err.read().decode("utf-8", errors="replace")
    except Exception as exc:
        return -1, {}, f"{type(exc).__name__}: {exc}"


def main() -> int:
    env_be = os.environ.copy()
    be = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(BACKEND_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        env=env_be,
    )
    fe = subprocess.Popen(
        ["cmd", "/c", "npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173"],
        cwd=str(FRONTEND_ROOT),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    failures: list[str] = []
    try:
        st_be, st_fe = -1, -1
        for _ in range(40):
            st_be, _, _ = fetch("http://127.0.0.1:8000/api/v1/health")
            st_fe, _, _ = fetch("http://127.0.0.1:5173/")
            if st_be == 200 and st_fe == 200:
                break
            time.sleep(0.5)

        print(f"DIRECT_BE_HEALTH: HTTP {st_be}")
        print(f"DIRECT_FE_INDEX:  HTTP {st_fe}")
        if st_be != 200:
            failures.append(f"Backend health check returned {st_be}")
        if st_fe != 200:
            failures.append(f"Frontend index returned {st_fe}")

        # Verify Vite /api proxy -> FastAPI across all read endpoints
        get_paths = [
            "/api/v1/health",
            "/api/v1/dashboard/summary",
            "/api/v1/dashboard/analytics",
            "/api/v1/dashboard/system-info",
            "/api/v1/tools",
            "/api/v1/memory",
            "/api/v1/agent/runs",
            "/api/v1/traces",
            "/api/v1/scenarios/support-router/input",
            "/api/v1/approvals/pending",
            "/api/v1/guardrails/events",
            "/api/v1/guardrails/summary",
            "/api/v1/assistant/conversations",
        ]
        for path in get_paths:
            st, _hdrs, body = fetch(f"http://127.0.0.1:5173{path}")
            print(f"PROXY GET {path}: HTTP {st} ({len(body)} bytes)")
            if st != 200:
                failures.append(f"PROXY GET {path} -> HTTP {st}: {body[:200]}")

        # Verify CORS preflight for both 127.0.0.1:5173 and localhost:5173
        for origin in ("http://127.0.0.1:5173", "http://localhost:5173"):
            st_cors, hdrs_cors, _ = fetch(
                "http://127.0.0.1:8000/api/v1/health",
                method="OPTIONS",
                headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "GET",
                },
            )
            acao = hdrs_cors.get("access-control-allow-origin") or hdrs_cors.get(
                "Access-Control-Allow-Origin"
            )
            print(f"CORS OPTIONS {origin}: HTTP {st_cors} allow-origin={acao}")
            if st_cors != 200 or acao != origin:
                failures.append(f"CORS failed for {origin}: HTTP {st_cors} acao={acao}")

        # Verify error propagation & tool execution guardrails through Vite proxy
        st_404, _, body_404 = fetch("http://127.0.0.1:5173/api/v1/tools/nonexistent")
        print(f"PROXY 404: HTTP {st_404} {body_404[:120]}")
        if st_404 != 404:
            failures.append(f"Expected 404 for unknown tool, got {st_404}")

        st_403, _, body_403 = fetch(
            "http://127.0.0.1:5173/api/v1/tools/calculator/execute",
            method="POST",
            data={"arguments": {"expression": "__import__('os')"}},
        )
        print(f"PROXY 403 AST: HTTP {st_403} {body_403[:120]}")
        if st_403 != 403:
            failures.append(f"Expected 403 for AST injection, got {st_403}")

        st_calc, _, body_calc = fetch(
            "http://127.0.0.1:5173/api/v1/tools/calculator/execute",
            method="POST",
            data={"arguments": {"expression": "2**10"}},
        )
        print(f"PROXY CALC: HTTP {st_calc} {body_calc[:120]}")
        if st_calc != 200 or "1024" not in body_calc:
            failures.append(f"Expected 200/1024 for calculator, got {st_calc} {body_calc}")

        # Verify OpenAPI schema & Swagger docs
        st_docs, _, _ = fetch("http://127.0.0.1:8000/docs")
        st_openapi, _, body_openapi = fetch("http://127.0.0.1:8000/openapi.json")
        print(f"OPENAPI_DOCS: HTTP {st_docs}, openapi.json: HTTP {st_openapi} ({len(body_openapi)} bytes)")
        if st_docs != 200 or st_openapi != 200:
            failures.append(f"OpenAPI/Docs unavailable: docs={st_docs} openapi={st_openapi}")

        # Verify system-info exposes NO secret keys
        st_info, _, body_info = fetch("http://127.0.0.1:5173/api/v1/dashboard/system-info")
        info_json = json.loads(body_info) if st_info == 200 else {}
        leaked = [k for k in info_json if "key" in k.lower() or "secret" in k.lower() or "password" in k.lower()]
        print(f"SYSTEM_INFO_SECRET_KEYS: {leaked}, db_dialect={info_json.get('database_dialect')}, llm_provider={info_json.get('llm_provider')}")
        if any("api_key" in k.lower() or "secret" in k.lower() or "password" in k.lower() for k in info_json):
            failures.append(f"Secret key field exposed in system-info: {leaked}")

        # Verify Approval idempotency check: re-approving an already resolved request returns 409
        st_apps, _, body_apps = fetch("http://127.0.0.1:5173/api/v1/approvals")
        approvals = json.loads(body_apps) if st_apps == 200 else []
        resolved = [a for a in approvals if a.get("status") in ("approved", "rejected")]
        if resolved:
            aid = resolved[0]["id"]
            st_dup, _, body_dup = fetch(f"http://127.0.0.1:5173/api/v1/approvals/{aid}/approve", method="POST")
            print(f"APPROVAL_IDEMPOTENCY ({aid[:8]}): HTTP {st_dup} {body_dup[:120]}")
            if st_dup != 409:
                failures.append(f"Expected 409 on duplicate approval, got {st_dup}")

        # Check database_url dialect from backend directly
        st_mem_create, _, body_mem = fetch(
            "http://127.0.0.1:5173/api/v1/memory",
            method="POST",
            data={"key": "_audit_probe_key", "value": "ok", "memory_type": "audit", "scope": "audit"},
        )
        st_mem_get, _, body_get = fetch("http://127.0.0.1:5173/api/v1/memory/_audit_probe_key")
        st_mem_del, _, _ = fetch("http://127.0.0.1:5173/api/v1/memory/_audit_probe_key", method="DELETE")
        print(f"MEMORY_CRUD_ROUNDTRIP: create={st_mem_create} get={st_mem_get} delete={st_mem_del}")
        if (st_mem_create, st_mem_get, st_mem_del) != (201, 200, 200):
            failures.append(f"Memory CRUD failed: create={st_mem_create} get={st_mem_get} delete={st_mem_del}")

        print(f"\nAUDIT_FAILURES: {len(failures)}")
        for f in failures:
            print("  FAIL:", f)
        return 1 if failures else 0
    finally:
        be.terminate()
        fe.terminate()
        try:
            be.wait(timeout=5)
            fe.wait(timeout=5)
        except Exception:
            be.kill()
            fe.kill()


if __name__ == "__main__":
    raise SystemExit(main())
