"""Runnable AI Agent MCP Demo Script for Dalil (read-only Streamable HTTP or stdio).

Demonstrates the Dalil exam scenario ("a delivery app with online payment") against
Dalil's read-only MCP endpoint at http://localhost:8000/mcp:
  1. initialize
  2. tools/list (confirms only read-only tools exist)
  3. tools/call -> search_apis(query="delivery payment")
  4. tools/call -> get_api_proof(slug="tunisian-municipality-api")
  5. tools/call -> goal_to_stack(goal="a delivery app with online payment")
"""

from __future__ import annotations

import argparse
import json
import sys

import httpx


def call_mcp_http(base_url: str, method: str, params: dict | None = None, req_id: int = 1) -> dict:
    payload = {"jsonrpc": "2.0", "id": req_id, "method": method}
    if params is not None:
        payload["params"] = params
    response = httpx.post(
        base_url,
        json=payload,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
        timeout=15.0,
    )
    response.raise_for_status()
    return response.json()


def run_demo(mcp_url: str) -> None:
    print(f"1. Initializing MCP session at {mcp_url}...")
    init_res = call_mcp_http(
        mcp_url,
        "initialize",
        {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "dalil-demo-agent", "version": "0.1.0"},
        },
        req_id=1,
    )
    print(json.dumps(init_res.get("result", {}), indent=2))

    print("\n2. Listing read-only MCP tools (tools/list)...")
    tools_res = call_mcp_http(mcp_url, "tools/list", {}, req_id=2)
    for tool in tools_res.get("result", {}).get("tools", []):
        print(f"   - {tool['name']}: {tool.get('description', '')}")

    print('\n3. Calling search_apis(query="delivery payment")...')
    search_res = call_mcp_http(
        mcp_url,
        "tools/call",
        {"name": "search_apis", "arguments": {"query": "delivery payment", "limit": 6}},
        req_id=3,
    )
    print(json.dumps(search_res.get("result", {}), indent=2))

    print('\n4. Calling get_api_proof(slug="tunisian-municipality-api")...')
    proof_res = call_mcp_http(
        mcp_url,
        "tools/call",
        {"name": "get_api_proof", "arguments": {"slug": "tunisian-municipality-api"}},
        req_id=4,
    )
    print(json.dumps(proof_res.get("result", {}), indent=2))

    print('\n5. Calling goal_to_stack(goal="a delivery app with online payment")...')
    stack_res = call_mcp_http(
        mcp_url,
        "tools/call",
        {
            "name": "goal_to_stack",
            "arguments": {"goal": "a delivery app with online payment"},
        },
        req_id=5,
    )
    print(json.dumps(stack_res.get("result", {}), indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the Dalil MCP agent demo.")
    parser.add_argument(
        "--url",
        default="http://localhost:8000/mcp",
        help="Dalil Streamable HTTP MCP URL (default: http://localhost:8000/mcp)",
    )
    args = parser.parse_args()
    try:
        run_demo(args.url)
    except httpx.HTTPError as exc:
        print(f"MCP demo request failed: {exc}", file=sys.stderr)
        sys.exit(1)
