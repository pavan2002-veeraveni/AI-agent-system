from __future__ import annotations


class TestAPIEndpoints:
    def test_health_and_system_info(self, client):
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["database_status"] == "connected"
        assert "redis_configured" in health.json()
        info = client.get("/api/v1/dashboard/system-info")
        assert info.status_code == 200
        assert "openai_api_key" not in info.json()
        assert "openrouter_api_key" not in info.json()
        assert info.json()["max_steps"] == 8

    def test_assistant_l0_and_l1_conversation_persistence(self, client):
        l0 = client.post(
            "/api/v1/assistant/chat",
            json={"prompt": "How many words are in notes.txt?", "mode": "L0"},
        )
        assert l0.status_code == 200
        assert l0.json()["memory_used"] is False

        mem = client.post(
            "/api/v1/memory",
            json={"key": "project_deadline", "value": "30 December 2026"},
        )
        assert mem.status_code == 201

        l1 = client.post(
            "/api/v1/assistant/chat",
            json={"prompt": "What is my project deadline?", "mode": "L1"},
        )
        assert l1.status_code == 200
        conv_id = l1.json()["conversation_id"]
        assert "30 December 2026" in l1.json()["reply"]

        conv = client.get(f"/api/v1/assistant/conversations/{conv_id}")
        assert conv.status_code == 200
        assert len(conv.json()["messages"]) == 2

    def test_tools_endpoints_and_validation(self, client):
        tools = client.get("/api/v1/tools").json()
        names = {t["name"] for t in tools}
        assert {"read_file", "word_count", "calculator", "remember", "recall", "write_file"} <= names

        calc = client.post("/api/v1/tools/calculator/execute", json={"arguments": {"expression": "2**10"}})
        assert calc.status_code == 200
        assert calc.json()["output"] == "1024"

        bad = client.post(
            "/api/v1/tools/calculator/execute",
            json={"arguments": {"expression": "__import__('os')"}},
        )
        assert bad.status_code == 403

    def test_agent_run_and_dashboard_metrics(self, client):
        res = client.post(
            "/api/v1/agent/run",
            json={"goal": "Read notes.txt, sum every number in it, and report the total.", "agent_level": "L3"},
        )
        assert res.status_code == 200
        body = res.json()
        assert body["status"] == "completed"
        assert "2412" in body["final_answer"]

        summary = client.get("/api/v1/dashboard/summary").json()
        assert summary["total_runs"] >= 1
        assert summary["successful_runs"] >= 1
        assert summary["total_tool_executions"] >= 2

        replay = client.post(f"/api/v1/traces/{body['id']}/replay-plan")
        assert replay.status_code == 200

    def test_scenario_b_approval_gate_csv_artifact_and_safe_replay(self, client):
        # First call pauses at approval gate
        start = client.post("/api/v1/scenarios/support-router/run", json={})
        assert start.status_code == 200
        data = start.json()
        assert data["status"] == "awaiting_approval"
        assert data["total_tickets"] == 10
        assert data["escalated_count"] == 2  # T002 and T006 mention outage
        approval_id = data["approval_id"]
        run_id = data["run_id"]

        # Artifact does NOT exist yet before approval
        pre_art = client.get(f"/api/v1/scenarios/support-router/artifacts/{run_id}")
        assert pre_art.status_code == 404

        # Pending approvals lists this request
        pending = client.get("/api/v1/approvals/pending").json()
        assert any(p["id"] == approval_id for p in pending)

        # Approve executes write_file and generates routing.csv
        approved = client.post(f"/api/v1/approvals/{approval_id}/approve")
        assert approved.status_code == 200
        assert approved.json()["executed"] is True
        assert approved.json()["result"]["status"] == "completed"

        # Download CSV artifact
        csv_resp = client.get(f"/api/v1/scenarios/support-router/artifacts/{run_id}")
        assert csv_resp.status_code == 200
        csv_text = csv_resp.text
        assert "ticket_id,category,priority,escalated,reason" in csv_text
        assert "T002,bug,critical,true" in csv_text
        assert "T006,billing,critical,true" in csv_text
        assert "T007,how-to,low,false" in csv_text
        assert "T010,how-to,low,false" in csv_text

        # Safe replay skips mutating write_file tool steps
        replay = client.post(f"/api/v1/traces/{run_id}/replay-plan").json()
        assert replay["skipped_write_operations"] >= 1

    def test_approval_rejection_blocks_execution(self, client):
        start = client.post("/api/v1/scenarios/support-router/run", json={}).json()
        approval_id = start["approval_id"]
        run_id = start["run_id"]

        rej = client.post(f"/api/v1/approvals/{approval_id}/reject")
        assert rej.status_code == 200
        assert rej.json()["executed"] is False

        art = client.get(f"/api/v1/scenarios/support-router/artifacts/{run_id}")
        assert art.status_code == 404

    def test_direct_write_file_xml_content_starting_with_angle_bracket_executes_after_approval(self, client):
        req = client.post(
            "/api/v1/tools/write_file/execute",
            json={"arguments": {"path": "report.xml", "content": "<report>verified</report>"}},
        )
        assert req.status_code == 409
        approval_id = req.json()["details"]["approval_id"]

        approved = client.post(f"/api/v1/approvals/{approval_id}/approve")
        assert approved.status_code == 200
        assert approved.json()["executed"] is True
