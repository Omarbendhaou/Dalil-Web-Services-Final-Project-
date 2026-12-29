# Dalil MCP Server — AI Agent Demo Script & Client Setup

Dalil exposes a **strictly read-only** Model Context Protocol (**MCP**) server powered by the official Python `mcp` SDK (`mcp==2.4.1`) with three catalog tools:

1. `search_apis` — Search approved Tunisian APIs by keyword, category, platform, tag, or environment.
2. `get_api_proof` — Read live Proof metrics (`uptime_pct`, `avg_latency_ms`, `check_count`, `latest_result_kind`, `time_window`), recent check logs, GitHub signal, and Auth Passport details.
3. `goal_to_stack` — Build ordered integration steps, matched catalog APIs, reasons, and starter code without writing to the database.

Every tool invocation is logged (with secrets automatically scrubbed) to `MCP_LOG_PATH` (default: `backend/logs/mcp_calls.jsonl`).

---

## 1. Connect an AI Agent / IDE Client

### Option A: Streamable HTTP (Docker Compose / Running FastAPI Server)
```json
{
  "mcpServers": {
    "dalil": {
      "type": "streamable-http",
      "url": "http://localhost:8000/mcp"
    }
  }
}
```

### Option B: Stdio (Local CLI Process)
```json
{
  "mcpServers": {
    "dalil": {
      "command": "python",
      "args": ["-m", "app.mcp_server"],
      "cwd": "./backend"
    }
  }
}
```

---

## 2. Demo Prompt for an AI Agent

Paste this into Claude Desktop, Cursor, or any MCP-enabled AI agent connected to **Dalil**:

> **"Using the Dalil MCP tools only, help me build a delivery app with online payment in Tunisia. First search Dalil with `search_apis`, check live Proof status with `get_api_proof`, and generate an ordered stack + starter code with `goal_to_stack`. Do not invent any API outside Dalil."**

---

## 3. Automated Demo Script (`curl` & Python)

Run the standalone Python script while Dalil's backend (`uvicorn` or `docker compose up`) is running:

```bash
python backend/scripts/mcp_demo.py --url http://localhost:8000/mcp
```

Or test directly with `curl`:

```bash
# 1) Initialize MCP session
curl -sS -X POST http://localhost:8000/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"curl-demo","version":"0.1"}}}'

# 2) List read-only tools
curl -sS -X POST http://localhost:8000/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":2,"method":"tools/list","params":{}}'

# 3) Run Goal-to-Stack via MCP
curl -sS -X POST http://localhost:8000/mcp \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"goal_to_stack","arguments":{"goal":"a delivery app with online payment"}}}'
```
