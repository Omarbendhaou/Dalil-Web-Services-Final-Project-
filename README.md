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

3. **Start PostgreSQL, apply Alembic migrations, and launch the FastAPI server:**
   ```bash
   docker compose up --build
   ```

4. **Verify it is running:**
   - Web Frontend (React + Vite + Nginx): http://localhost:5173
   - Backend API Health check: http://localhost:8000/api/v1/health
   - Interactive OpenAPI docs (Swagger UI): http://localhost:8000/docs
   - Read-only MCP Server (Streamable HTTP): http://localhost:8000/mcp (demo guide in `docs/MCP_DEMO.md`)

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
npm install
npm test
npm run build
```

---

## Project Structure

```text
.
├── backend/
│   ├── alembic/                # Database migrations (0001_initial_schema)
│   ├── app/
│   │   ├── api/v1/             # Versioned REST endpoints (/api/v1/health, ...)
│   │   ├── core/               # Settings & security configuration
│   │   ├── db/                 # SQLAlchemy base & session management
│   │   ├── models/             # 6 core tables (users, apis, checks, ratings, recipes, search_requests)
│   │   └── main.py             # FastAPI app, CORS, security headers, JSON error handlers
│   ├── tests/                  # Pytest suite
│   ├── alembic.ini
│   ├── Dockerfile
│   ├── pytest.ini
│   └── requirements.txt
├── docs/
│   ├── PLAN.md                 # Scope, architecture, stack justification, 13-step roadmap
│   ├── DATABASE.md             # 6-table ER diagram & justifications
│   ├── API.md                  # REST endpoints, roles, status codes, MCP tools
│   ├── MCP_DEMO.md             # Read-only MCP agent setup & demo walkthrough
│   └── AI_LOG.md               # Engineering log (no secrets)
├── frontend/
│   ├── src/
│   │   ├── components/         # Header, ApiCard, ProofBadge, RatingBadge, SnippetBox, StateBlocks
│   │   ├── context/            # AuthContext (JWT + refresh token session)
│   │   ├── i18n/               # Translation-ready message catalog (English first)
│   │   ├── lib/                # Typed API client, Proof formatters, cURL/Python/JS snippets
│   │   ├── pages/              # Catalog, ApiDetail, Auth, Publish, Admin moderation
│   │   └── __tests__/          # Vitest + Testing Library UI suite
│   ├── Dockerfile              # Multi-stage Vite build -> Nginx reverse proxy
│   ├── nginx.conf
│   └── package.json
├── .env.example
├── .gitignore
├── docker-compose.yml
└── README.md
```
