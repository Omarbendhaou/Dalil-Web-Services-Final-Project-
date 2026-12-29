# Dalil — Architecture & Implementation Plan (Release 1)

> **"Tell us what you want to build in Tunisia. We give you the APIs, proof that they work, and a way for you to use them."**

**Course:** IT325 — Web Services (Tunis Business School, University of Tunis)  
**Target Deadline:** 15 January 2027  
**Repository:** `Omarbendhaou/Dalil-Web-Services-Final-Project-`  
**Scope Notice:** Release 1 application implementation is complete and verified; technical report, slides, and recorded video deliverables remain separate until requested.

---

## 1. Scope (Release 1 vs. Future Roadmap)

### Included in Release 1
1. **API Catalog & Publish Workflow:** Submit an API (definition URL, format: OpenAPI/Swagger, API Blueprint, RAML, WADL, Google Discovery, Other; official vs. 3rd-party; name; optional logo URL; category; tags; min 150-char description) with admin approval (`pending` → `approved` / `rejected`).
2. **Browse, Filter, Sort & View Toggle:** Filter by `category`, `platform`, `tags`, `environment`, `definition_format`, `auth_method`, `is_official`, and `verified_only`; sort by `name`, `newest`, `rating`, `reliability`, or `rest_doctor` (with verified sources prioritized by default); switch between **Grid** and **List** views synced with URL query parameters.
3. **API Detail Page:** Live proof metrics (uptime %, average latency), **REST Doctor** score, **Auth Passport**, two equal ways to use the API—**Developer Quickstart** (copyable `curl` / Python / JavaScript snippets + sign-in guidance) and **AI Agent Setup** (copyable **MCP setup** snippet)—plus "Ask about this API".
4. **Proof Engine (Scheduled Checks):** Periodic HTTP verification with visible historical logs showing exactly what was tested.
5. **REST Doctor:** Static, explainable analysis of OpenAPI documents based on IT325 REST principles (HTTPS, status codes, `Content-Type`, no action verbs in paths, no state-changing `GET`s) without ever invoking unsafe endpoints.
6. **Auth Passport:** Clear breakdown of each API's auth mechanism (`none`, `api_key`, `basic`, `hmac`, `oauth2`), starter code sample, and security warnings.
7. **Goal-to-Stack & AI Side-Panel + Debugger:**
   - Normal keyword search + AI side-panel recommending **only** catalog APIs with reasoning.
   - Goal-to-Stack turning a goal (e.g., *"a delivery app with online payment"*) into ordered steps, matched APIs, and starter code.
   - AI Debugging Assistant that redacts secrets/tokens before calling Gemini and explains request/error fixes.
   - Full **deterministic fallback** so all features work even without a `GEMINI_API_KEY`.
8. **Missing-API Board:** Zero-result searches become votable community requests to reveal market demand.
9. **MCP Server:** Exposes catalog search, proof retrieval, and Goal-to-Stack tools to AI agents.
10. **Accounts, Self-Service & Security:** Email/password + OAuth 2.0 / OIDC (**Google** and **GitHub** via Authorization Code + PKCE), in-memory `access_token` + `HttpOnly` refresh cookies with `Origin`/`X-Requested-With` CSRF protection, email verification (`0007_user_email_verified`), single-use password reset, password change, account deletion, and paginated admin account role/status management. Roles: `visitor` (unauthenticated guest), `provider` (default role for signed-in users), `admin` (moderator).
11. **Multilingual UI (5 Languages):** Translation-ready React interface starting with English (`en`) in Step 7, followed by French (`fr`), Arabic (`ar`, right-to-left `dir="rtl"`), Spanish (`es`), and Italian (`it`) in Step 11.

### Explicitly Deferred Beyond Release 1 (Business Plan / Release 2+)
- Paid subscription billing and API monetization checkout (shown in business model/roadmap only).
- Facebook OAuth & passwordless email magic-link login (lowest priority per brief; only added if all core milestones finish early).
- Automatic code generation SDKs and multi-region synthetic monitoring probes.

---

## 2. High-Level Architecture

```mermaid
flowchart LR
    User["Web Browser (React + Vite + TS)"] -->|HTTPS / REST + OAuth PKCE| API["FastAPI Backend (/api/v1)"]
    Agent["AI Agent / IDE (Claude, Cursor, etc.)"] -->|MCP Protocol + OAuth Bearer for Protected Actions| MCP["Dalil MCP Server"]
    MCP -->|REST / Service Calls| API
    API --> DB[(PostgreSQL)]
    API -->|Static Spec Inspection & Proof Checks via SSRF Guard| ExtAPIs["Tunisian APIs & data.gov.tn CKAN"]
    API -->|Secret-Redacted Prompts| Gemini["Google Gemini API (Optional)"]
    User -->|OAuth 2.0 + PKCE| IdP["Google / GitHub OAuth"]
    API -->|Token Exchange & ID Verification| IdP
```

### Key Course & Specification Alignment
- **Chapter 1:** Clear separation of API vs. Web Service, HTTP structure, JSON primary representation (with XML/WSDL/WADL awareness in catalog formats).
- **Chapter 2:** REST constraints—URI addressability (`/api/v1/apis/{slug}`), uniform interface (`GET`/`POST`/`PATCH`/`DELETE`), content negotiation, statelessness, and HATEOAS `_links`.
- **Chapter 3 & RFC 6749 / RFC 9700:** Proper Identification/Authentication/Authorization, Auth Passport covering API Keys/Basic/HMAC/OAuth 2.0, and strict Authorization Code + **PKCE** (`state`, `nonce`, exact redirect URI, ID token verification; no Implicit or Password grants).

---

## 3. Technology Stack & Justifications

| Layer | Choice | Justification |
| :--- | :--- | :--- |
| **Backend** | **Python 3.12 + FastAPI** | Native OpenAPI/Swagger generation (ties directly to the course), strict Pydantic validation, async `httpx` for scheduled checks, and first-class Python MCP SDK support. |
| **Database & Cache** | **PostgreSQL 16 + Alembic (migrations `0001`–`0007`) + Optional Redis 7** | PostgreSQL persists across container restarts and cloud redeploys (`JSONB` support for tags, reports, and recipes); SQLite is used only for isolated `pytest` runs. Optional Redis 7 (`REDIS_URL`) shares rate limits, single-use OAuth/action JTIs, daily LLM cost budgets, and Proof scheduler locks across workers with bounded-memory fallback. |
| **Frontend** | **React + TypeScript + Vite + Tailwind CSS** | Clean component model for Grid/List toggle, dropdown filters, AI side-panel drawer, accessible focus/keyboard states, and 5-language i18n with Arabic `RTL` layout. |
| **LLM** | **Google Gemini API + Deterministic Fallback** | Free-tier friendly for student projects; paired with keyword/tag scoring and static templates so the app never breaks if no API key is configured. |
| **MCP** | **Official Python MCP SDK** | Exposes `search_apis`, `get_api_proof`, and `goal_to_stack` cleanly; follows MCP OAuth/Bearer authorization for protected actions. |
| **Containers & Optional Hosting** | **Docker + Docker Compose (optional hosting, e.g. Render)** | Guarantees one-command local replication (`docker compose up --build`) without relying on any cloud provider; Render remains an optional hosting choice if cloud deployment is needed later. |

---

## 4. Risks & Mitigations

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| **SSRF via submitted API URLs** | Attackers could probe internal cloud metadata or private LAN hosts. | Enforce public `https://` only, resolve DNS and block private/loopback/link-local IPs before connecting, disable HTTP redirects, and re-validate IPs to stop DNS rebinding. |
| **Prompt injection from untrusted API descriptions** | Malicious descriptions could hijack AI recommendations or leak instructions. | Wrap untrusted text in clear delimiters, strip/redact API keys & Bearer tokens before calling Gemini, validate structured JSON output, and restrict recommendations strictly to catalog IDs. |
| **OAuth/OIDC misconfiguration** | CSRF, code interception, or token impersonation. | Use Authorization Code + PKCE (`S256`), random `state` and `nonce`, exact redirect URI allowlist, and cryptographic ID token verification; forbid Implicit & Password grants. |
| **Lack of official machine-readable Tunisian API specs** | Inventing APIs violates academic integrity. | Seed only verified official portals (starting with `data.gov.tn` CKAN) and explicitly mark any unverified/documentation-only entries. |
| **LLM API quota / missing key during grading** | Grader cannot test AI features if key is absent. | Implement deterministic rule-based Goal-to-Stack, search ranking, and error-pattern debugger fallback when `GEMINI_API_KEY` is unset or fails. |

---

## 5. The 13 Build Steps

1. **Step 1 — Architecture & Specifications:** Write `docs/PLAN.md`, `docs/DATABASE.md`, `docs/API.md`, and `docs/AI_LOG.md`. *(Done)*
2. **Step 2 — Repo Hygiene, Docker, FastAPI & Database Migrations:** Add `.gitignore`, `.env.example`, `backend/` skeleton, 6 SQLAlchemy models + initial Alembic migration (`0001_initial_schema`), `Dockerfile`, `docker-compose.yml`, `/api/v1/health`, `pytest` setup, and `README.md`. *(Done)*
3. **Step 3 — Local Auth, RBAC, Admin Bootstrap & Rate Limiting:** Implement registration/login with Argon2id hashing, short-lived JWT access tokens + `token_version` refresh rotation, roles (`visitor`, `provider`, `admin`), safe env-driven admin bootstrap, rate limits, security headers, and consistent JSON errors. *(Done)*
4. **Step 4 — API Publishing, SSRF & DNS-Rebinding Guard, Owner Editing & Admin Approval:** Implemented `POST /api/v1/apis` (all Section 4.1 fields, 150-char minimum), `GET /api/v1/meta/filters`, `GET /api/v1/apis/{slug}`, owner-only `PATCH`/`DELETE`, `PATCH /api/v1/apis/{slug}/moderation`, and `ssrf.py` (public HTTPS, private/metadata IP blocking, redirect blocking, and pinned-IP DNS-rebinding defense). *(Done)*
5. **Step 5 — Catalog Browse, Ratings & Verified Tunisian Seed Data:** Implemented `GET /api/v1/apis` (search, dropdown filters, sorting, pagination, `_links`), `GET`/`POST /api/v1/apis/{slug}/ratings` (strict one rating per user per API), and idempotent verified Tunisian API seed data (`backend/app/db/seed.py`) with official source links and explicit unverified markings. *(Done)*
6. **Step 6 — Scheduled Proof Checks & GitHub Activity Signal:** Implemented SSRF-safe `GET` health checks, `checks` history, uptime/latency calculation, `github_repo` + `github_activity` signal (`0003_api_github_signal.py`), background scheduler, and exact `what_tested`/`proves` reporting. *(Done)*
7. **Step 7 — Translation-Ready React Interface (English First):** Built the React + TypeScript + Vite + Tailwind CSS UI (`frontend/`) wired to backend endpoints on `http://localhost:5173`, structured with an i18n translation layer starting in **English (`en`)** (additional languages come in Step 11): Dalil core promise hero, Grid/List toggle, dropdown filters & sort, API cards (`avg_rating: null` shown honestly as `"No ratings yet"`, `rating_count`), detail page with Proof history (`check_count`, `latest_result_kind`, `time_window`, documentation checks shown as `"Documentation reachable"` with no uptime %), copyable `cURL`/`Python`/`JavaScript` code snippets, Sign In/Register, Publish form (Section 4.1 fields + 150-char live counter), Admin moderation queue, ratings, loading/empty/error states, WCAG focus/contrast, and `frontend/Dockerfile` + Nginx reverse proxy in `docker-compose.yml`. *(Done)*
8. **Step 8 — AI Assistant, Goal-to-Stack, Ask-API, Debugger & `data.gov.tn` Search:** Built AI side panel, Goal-to-Stack (`POST /api/v1/ai/recipes` + `recipes` persistence), catalog recommendations (`POST /api/v1/ai/recommendations`), `"Ask about this API"` (`POST /api/v1/ai/apis/{slug}/ask`), Debugging Assistant (`POST /api/v1/ai/debug-analyses`), and live `catalog.data.gov.tn` CKAN search (`GET /api/v1/data-gov-tn/datasets`), backed by secret redaction, prompt-injection delimiters, strict catalog-only Pydantic output validation, daily call/token cost limits (`GEMINI_DAILY_CALL_LIMIT`), JSONL LLM audit logs (`LLM_LOG_PATH`), and deterministic no-key fallback. *(Done)*
9. **Step 9 — MCP Server (Read-Only HTTP `/mcp` & Stdio):** Built read-only MCP server with the official Python `mcp` SDK (`mcp==2.4.1`) exposing `search_apis`, `get_api_proof`, and `goal_to_stack` over Streamable HTTP (`/mcp`) and stdio (`python -m app.mcp_server`), added secret-redacted tool-call logging (`MCP_LOG_PATH`), Copy MCP Setup UI (`McpSetupCard.tsx`), and AI agent demo script (`backend/scripts/mcp_demo.py`, `docs/MCP_DEMO.md`). Kept strictly read-only until OAuth 2.0 / RFC 9728 authorization is added. *(Done)*
10. **Step 10 — REST Doctor, Auth Passport & Missing-API Board:** Built static OpenAPI **REST Doctor** analyzer (`POST /api/v1/apis/{slug}/rest-doctor`, scoring 5 IT325 checks with explicit per-check reasons and honest `score: null` for non-OpenAPI entries, never invoking endpoints), enriched **Auth Passport** (`auth_passport.py`: headers, code samples, and security warnings for `none`/`api_key`/`basic`/`hmac`/`oauth2`), and **Missing-API Board** (`/api/v1/search-requests`, auto-capturing zero-result searches, deduplicating queries, 1-vote-per-user upvoting, admin fulfillment, and `/missing-apis` UI). *(Done)*
11. **Step 11 — Additional Languages (`fr`, `ar` RTL, `es`, `it`) & OAuth Sign-In:** Added complete French, Arabic (automatic `dir="rtl"`), Spanish, and Italian UI translations + Header language selector synced with `PATCH /api/v1/auth/me`, and implemented Google & GitHub OAuth 2.0 / OIDC sign-in (`GET /api/v1/auth/oauth/{provider}/start`, `POST /api/v1/auth/oauth/{provider}/callback`) using Authorization Code + `S256` PKCE, single-use `state`, `nonce`, exact redirect URI allowlist, and RS256 Google ID token JWKS verification (without automatic admin promotion). *(Done)*
12. **Step 12 — Feature Freeze, Security Hardening, CI, Dependency & Secret Scanning:** Completed full requirement audit against `DALIL_AGENT_BRIEF.md` and specification PDFs, patched frontend `npm audit` advisories to 0 vulnerabilities, hardened Nginx CSP & `Permissions-Policy` plus HTTPS OAuth redirect validation, added `.github/workflows/ci.yml` (`pytest`, `pip-audit`, `npm test`, `npm audit --audit-level=moderate`, Gitleaks secret scan, Docker Compose validation), and verified a fresh local `git clone` with `docker compose up --build`. *(Done)*
13. **Step 13 — Final Check & Render Hosting:** End-to-end verification across all 5 personas (Visitor on desktop/mobile/Arabic RTL, Provider, Admin, Attacker, AI Agent MCP), RTL/mobile CSS & Docker build fixes, Render Blueprint (`render.yaml` + DB URL normalization + MCP host support), finalized `README.md` (with deferred items list), and fresh-clone one-command Docker Compose proof. *(Done)*
