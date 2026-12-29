# Dalil — Tunisian API Catalog & Developer Hub

> **"Tell us what you want to build in Tunisia. We give you the APIs, proof that they work, and a way for you to use them."**

University Web Services Project (**IT325**, Tunis Business School, University of Tunis) — Release 1.

---

## Quick Start (Fresh Clone → One Docker Command)

1. **Clone the repository:**
   ```bash
   git clone https://github.com/Omarbendhaou/Dalil-Web-Services-Final-Project-.git
   cd Dalil-Web-Services-Final-Project-
   ```

2. **Configure required environment secrets (never commit `.env`):**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` and set non-placeholder values for:
   - `POSTGRES_PASSWORD` (at least 8 characters; PostgreSQL is kept internal to Docker and is not published on host ports)
   - `JWT_SECRET_KEY` (at least 32 random characters; Dalil refuses to start with missing, default, or example secrets)
   - *(Optional)* `ADMIN_EMAIL` and `ADMIN_PASSWORD` (≥ 12 characters) to create an initial admin account.
   - *(Optional)* `GEMINI_API_KEY`, `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET`, and `GITHUB_CLIENT_ID` / `GITHUB_CLIENT_SECRET`. Without `GEMINI_API_KEY`, all AI features run cleanly on Dalil's deterministic fallback.

3. **Start PostgreSQL, apply Alembic migrations, seed Tunisian APIs, and launch Backend + Frontend:**
   ```bash
   docker compose up --build
   ```

4. **Verify it is running:**
   - Web Frontend (React + Vite + Nginx): http://localhost:5173
   - Backend API Health check: http://localhost:8000/api/v1/health
   - Interactive OpenAPI docs (Swagger UI): http://localhost:8000/docs
   - Read-only MCP Server (Streamable HTTP): http://localhost:8000/mcp (demo guide in `docs/MCP_DEMO.md`)

---

## Hosting on Render (`render.yaml`)

This repository includes a Render Blueprint in `render.yaml` defining three resources:
- `dalil-db`: Managed PostgreSQL database (`databaseName: dalil`)
- `dalil-api`: Docker Web Service (`./backend/Dockerfile`) with `DATABASE_URL` auto-normalized to `postgresql+psycopg://`, auto-generated `JWT_SECRET_KEY`, `TRUST_PROXY_HEADERS=true`, and `/api/v1/health` checks
- `dalil-web`: Static Site (`frontend/`) wired to `dalil-api` via `VITE_API_HOST` with SPA rewrites and strict security headers (`CSP`, `X-Frame-Options`, `Permissions-Policy`)

**Steps to deploy on Render:**
1. Push the repository to GitHub (private until after the exam per course policy).
2. In Render Dashboard, choose **New → Blueprint** and select the repository.
3. Fill optional env vars (`ADMIN_EMAIL`, `ADMIN_PASSWORD`, `GEMINI_API_KEY`, Google/GitHub OAuth credentials) and update `CORS_ORIGINS` / `OAUTH_ALLOWED_REDIRECT_URIS` if Render assigns a custom hostname or suffix to `dalil-web`.

---

## Demo Walkthrough (*"a delivery app with online payment"*)

1. **In the Web UI (`http://localhost:5173`):**
   - Click **Goal-to-Stack** (or **AI & Open Data** in the header) and run `"a delivery app with online payment"`.
   - Inspect the ordered catalog-only steps (municipality/postal lookup + Konnect/Flouci payment + delivery tracking), copyable starter code, REST Doctor scores with reasons, Auth Passport warnings, and live Proof checks.
   - Switch the header language selector to **العربية (`ar`)** to inspect automatic right-to-left (`dir="rtl"`) layout.
2. **Through MCP (`http://localhost:8000/mcp`):**
   ```bash
   python backend/scripts/mcp_demo.py --url http://localhost:8000/mcp
   ```
   Audit logs are written (with secrets redacted) to `backend/logs/llm_calls.jsonl` and `backend/logs/mcp_calls.jsonl`.

---

## Running Tests Locally (Without Docker)

From the `backend/` folder:

```bash
cd backend
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pytest -v
```

*(Note: `backend/tests/conftest.py` sets a test-only `JWT_SECRET_KEY` for `pytest`; when running `uvicorn` directly, set `JWT_SECRET_KEY` in your shell or `.env`.)*

Inside Docker:

```bash
docker compose run --rm api pytest -v
```

### Frontend Tests & Build (`frontend/`)

```bash
cd frontend
npm ci
npm audit --audit-level=moderate
npm test
npm run build
```

---

## What Is Still Missing / Intentionally Deferred Beyond Release 1

- **Paid Plans & Subscription Billing:** Deferred to Release 2 / startup business plan only (per brief Section 4).
- **Facebook Login & Emailed Login Links (Magic Links):** Lowest-priority auth methods in brief Section 4.7; deferred after Step 11 cost/risk review (no SMTP/SES mailer configured yet).
- **Optional Email / Discord Proof Alerts:** Mentioned as *"if time allows"* in brief Section 6; deferred beyond Release 1.
- **Read/Write Protected MCP Actions:** MCP server is strictly read-only (`search_apis`, `get_api_proof`, `goal_to_stack`) until full MCP OAuth 2.0 / RFC 9728 authorization-server integration is needed.
- **Exam Deliverables Outside Application Scope:** 10-page LaTeX technical report, 5–7 minute presentation slides, and 5-minute recorded video (held per brief Section 3 until requested).

---

## Project Structure

```text
.
├── .github/workflows/ci.yml    # GitHub Actions CI: pytest, pip-audit, npm audit/test/build, Gitleaks, Compose check
├── backend/
│   ├── alembic/                # Database migrations (0001 through 0007)
│   ├── app/
│   │   ├── api/v1/             # REST endpoints (/api/v1/*)
│   │   ├── core/               # Settings, Argon2id/JWT security, SSRF/DNS-rebinding guard, rate limits
│   │   ├── db/                 # SQLAlchemy engine/session & idempotent Tunisian API seed data
│   │   ├── models/             # 6 core tables (users, apis, checks, ratings, recipes, search_requests)
│   │   ├── services/           # Proof checks, GitHub signal, AI + fallback, CKAN, REST Doctor, Auth Passport, OAuth PKCE, MCP
│   │   ├── main.py             # FastAPI app, CORS, CSP/security headers, JSON errors, /mcp mount
│   │   └── mcp_server.py       # Read-only MCP server (HTTP Streamable + stdio)
│   ├── scripts/mcp_demo.py     # Runnable MCP AI agent demo script
│   ├── tests/                  # Pytest suite (67 tests)
│   ├── Dockerfile
│   └── requirements.txt        # Pinned Python dependencies
├── docs/
│   ├── PLAN.md                 # Scope, architecture, stack justification, 13-step roadmap
│   ├── DATABASE.md             # 6-table ER diagram & justifications
│   ├── API.md                  # REST endpoints, roles, status codes, MCP tools
│   ├── MCP_DEMO.md             # Read-only MCP agent setup & demo walkthrough
│   └── AI_LOG.md               # Engineering log (no secrets)
├── frontend/
│   ├── src/
│   │   ├── components/         # Header, ApiCard, ProofBadge, RatingBadge, SnippetBox, RestDoctorCard, AiSidePanel, McpSetupCard
│   │   ├── context/            # AuthContext (JWT + refresh token rotation)
│   │   ├── i18n/               # 5 languages: en, fr, ar (RTL), es, it
│   │   ├── lib/                # Typed API client, Proof formatters, cURL/Python/JS snippets
│   │   ├── pages/              # Catalog, ApiDetail, Auth/OAuthCallback, Publish, Admin, MissingApis
│   │   └── __tests__/          # Vitest + Testing Library UI suite
│   ├── Dockerfile              # Multi-stage Vite build -> Nginx reverse proxy
│   ├── nginx.conf              # Reverse proxy + CSP / Permissions-Policy headers
│   └── package.json
├── .env.example
├── .gitignore
├── docker-compose.yml
├── render.yaml                 # Render Blueprint (PostgreSQL + Docker API + Static Web)
└── README.md
```
