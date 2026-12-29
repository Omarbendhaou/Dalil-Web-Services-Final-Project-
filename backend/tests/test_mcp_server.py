"""Tests for Step 9: Read-only MCP server (HTTP /mcp & MCPServer), 3 tools, and redacted logs."""

import asyncio
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.seed import seed_tunisian_apis
from app.mcp_server import mcp_server
from app.models.tables import ApiEntry, Check, Recipe, User
from app.services.ai import llm_budget


def _mcp_post(client: TestClient, method: str, params: dict | None = None, req_id: int = 1) -> dict:
    payload: dict = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params is not None:
        payload["params"] = params
    resp = client.post(
        "/mcp",
        json=payload,
        headers={
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        },
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def test_mcp_lists_only_read_only_tools_and_blocks_pending_apis(
    client: TestClient,
    db_session: Session,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """MCP server exposes only the 3 read-only tools and never leaks pending APIs or writes DB rows."""
    seed_tunisian_apis(db_session)
    llm_budget.reset()
    mcp_log = tmp_path / "mcp_audit.jsonl"
    monkeypatch.setenv("MCP_LOG_PATH", str(mcp_log))
    monkeypatch.setenv("LLM_LOG_PATH", str(tmp_path / "llm_audit.jsonl"))
    monkeypatch.setenv("GEMINI_API_KEY", "")
    get_settings.cache_clear()

    # Add a pending API (must never appear in MCP search or proof)
    owner = User(email="mcp-pending@dalil.tn", role="provider")
    db_session.add(owner)
    db_session.flush()
    pending = ApiEntry(
        owner_id=owner.id,
        name="Secret Pending API",
        slug="secret-pending-api",
        description="A" * 160,
        base_url="https://secret.example.tn",
        definition_url="https://secret.example.tn/spec",
        definition_format="openapi",
        is_official=True,
        category="Payments & FinTech",
        platform="all",
        environment="sandbox",
        tags=["payments", "secret-draft"],
        auth_method="api_key",
        status="pending",
    )
    db_session.add(pending)

    # Add a Proof check on tunisian-municipality-api
    muni = db_session.scalar(select(ApiEntry).where(ApiEntry.slug == "tunisian-municipality-api"))
    assert muni is not None
    db_session.add(
        Check(
            api_id=muni.id,
            target_url=muni.definition_url,
            http_method="GET",
            is_up=True,
            result_kind="live_api_responded",
            status_code=200,
            latency_ms=112,
            content_type="application/json",
            what_tested="GET /api/municipalities returned HTTP 200 JSON.",
        )
    )
    muni.uptime_pct = 100.0
    muni.avg_latency_ms = 112
    db_session.commit()

    # 1. MCP HTTP initialize + tools/list
    init_body = _mcp_post(
        client,
        "initialize",
        {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "pytest-agent", "version": "1.0"},
        },
        req_id=1,
    )
    assert init_body["result"]["serverInfo"]["name"] == "Dalil"

    tools_body = _mcp_post(client, "tools/list", {}, req_id=2)
    tools = tools_body["result"]["tools"]
    tool_names = {t["name"] for t in tools}
    assert tool_names == {"search_apis", "get_api_proof", "goal_to_stack"}
    for tool in tools:
        assert tool["annotations"]["readOnlyHint"] is True
        assert tool["annotations"]["destructiveHint"] is False

    # Also verify MCPServer.list_tools() directly
    sdk_tools = asyncio.run(mcp_server.list_tools())
    assert {t.name for t in sdk_tools} == {"search_apis", "get_api_proof", "goal_to_stack"}

    # 2. search_apis over HTTP MCP
    search_body = _mcp_post(
        client,
        "tools/call",
        {"name": "search_apis", "arguments": {"query": "payment", "limit": 10}},
        req_id=3,
    )
    search_data = json.loads(search_body["result"]["content"][0]["text"])
    assert search_data["read_only"] is True
    returned_slugs = {item["slug"] for item in search_data["items"]}
    assert "flouci-payment-api" in returned_slugs
    assert "secret-pending-api" not in returned_slugs

    # 3. get_api_proof for approved API vs pending API
    proof_body = _mcp_post(
        client,
        "tools/call",
        {"name": "get_api_proof", "arguments": {"slug": "tunisian-municipality-api"}},
        req_id=4,
    )
    proof_data = json.loads(proof_body["result"]["content"][0]["text"])
    assert proof_data["check_count"] == 1
    assert proof_data["latest_result_kind"] == "live_api_responded"
    assert proof_data["uptime_pct"] == 100.0
    assert len(proof_data["recent_checks"]) == 1

    pending_proof_body = _mcp_post(
        client,
        "tools/call",
        {"name": "get_api_proof", "arguments": {"slug": "secret-pending-api"}},
        req_id=5,
    )
    pending_proof = json.loads(pending_proof_body["result"]["content"][0]["text"])
    assert pending_proof["error"] == "api_not_found"

    # 4. goal_to_stack returns ordered catalog steps WITHOUT writing to recipes table (strict read-only)
    recipes_before = db_session.scalar(select(func.count(Recipe.id)))
    stack_body = _mcp_post(
        client,
        "tools/call",
        {
            "name": "goal_to_stack",
            "arguments": {"goal": "a delivery app with online payment Authorization: Bearer super_secret_token_99"},
        },
        req_id=6,
    )
    stack_data = json.loads(stack_body["result"]["content"][0]["text"])
    assert stack_data["read_only"] is True
    assert len(stack_data["steps"]) >= 2
    assert "super_secret_token_99" not in json.dumps(stack_data)
    recipes_after = db_session.scalar(select(func.count(Recipe.id)))
    assert recipes_after == recipes_before

    # 5. Tool call log written cleanly without raw secrets
    log_text = mcp_log.read_text(encoding="utf-8")
    assert "super_secret_token_99" not in log_text
    log_entries = [json.loads(line) for line in log_text.strip().splitlines()]
    logged_tools = [entry["tool_name"] for entry in log_entries]
    assert logged_tools == [
        "search_apis",
        "get_api_proof",
        "get_api_proof",
        "goal_to_stack",
    ]
    assert log_entries[-1]["status"] == "ok"
    assert "authorization_header" in log_entries[-1]["redacted_types"]
    get_settings.cache_clear()
