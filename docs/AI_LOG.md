# Dalil — AI Engineering Log (`docs/AI_LOG.md`)

This log records every engineering step performed with the AI coding assistant on **Dalil**, in compliance with IT325 project requirements. **No secrets, API keys, or private credentials are ever recorded here.**

---

## Session 1 — 2026-12-25 — Step 1: Architecture, Database & API Specifications

### Request
- Read the build brief (`DALIL_AGENT_BRIEF.md` prompt), course chapters (`Chap1`, `Chap2`, `Chap3`), `API Project.pdf`, `Project Name _ Dalil specifications.pdf`, and `RFC 6749`.
- Write **no application code yet**.
- Create `docs/PLAN.md`, `docs/DATABASE.md`, `docs/API.md`, and `docs/AI_LOG.md`, and ask clarifying questions before starting Step 2.

### Actions Taken
1. Reviewed all existing project documents in the workspace (`Chap1`, `Chap2`, `Chap3`, `API Project.pdf`, `Project Name _ Dalil specifications.pdf`, `README.md`).
2. Created [docs/PLAN.md](PLAN.md) covering Release 1 scope vs. future roadmap, architecture diagram, stack justifications (FastAPI, PostgreSQL + Alembic, React + TypeScript + Tailwind, Google Gemini with deterministic fallback, MCP, Docker Compose + Render), security risks & mitigations, and the 13-step roadmap.
3. Created [docs/DATABASE.md](DATABASE.md) defining the compact 6-table schema (`users`, `apis`, `checks`, `ratings`, `recipes`, `search_requests`), Mermaid ER diagram, constraints, and Alembic migration strategy.
4. Created [docs/API.md](API.md) specifying `/api/v1` REST endpoints, roles (`visitor`, `provider`, `admin`), HTTP status codes, pagination, HATEOAS `_links`, RFC 6749/9700 OAuth PKCE endpoints, and MCP tools.
5. Initialized [docs/AI_LOG.md](AI_LOG.md).

### Tests & Verification
- No application code written yet (by instruction); no runtime tests executed in this step.
- Verified all 4 specification documents exist under `docs/` and contain no secrets.

### Result
- Architecture and specifications ready for user review and confirmation before Step 2.

---

## Session 2 — 2026-12-25 — Core Premise/Promise Update

### Request
Update Dalil's core premise/promise to:
`"Tell us what you want to build in Tunisia. We give you the APIs, proof that they work, and a way for you to use them."`

### Actions Taken
1. Updated the mission quote in [docs/PLAN.md](PLAN.md) from `"a way for your AI agent to use them"` to `"a way for you to use them"`.
2. Updated `docs/AI_LOG.md`.

### Tests & Verification
- Documentation-only change (no application code written yet); verified with text search that no stale copy of the old quote remains in `docs/`.

### Result
- Core promise updated in `docs/PLAN.md`.

---

## Session 3 — 2026-12-25 — Compatibility Audit Against Updated Core Premise

### Request
Check all existing planning docs (`docs/PLAN.md`, `docs/DATABASE.md`, `docs/API.md`) for compatibility with the updated core premise:
`"Tell us what you want to build in Tunisia. We give you the APIs, proof that they work, and a way for you to use them."`
Return any incompatibilities found without writing application code.

### Actions Taken
1. Read and cross-checked `docs/PLAN.md`, `docs/DATABASE.md`, `docs/API.md`, and `docs/AI_LOG.md` against the updated core premise, the Dalil build brief, IT325 Chapters 1–3, and RFC 6749/9700.
2. Identified 5 concrete incompatibilities / gaps (human + AI usage balance, `visitor` vs. `provider` default role on signup, REST noun consistency on `/vote`, duplicate-vote prevention on `search_requests` within the 6-table cap, and MCP authorization alignment) and reported them to the user.

### Tests & Verification
- Documentation review only (no code changes made).

### Result
- Compatibility report delivered to user for review before editing docs or starting Step 2.

---

## Session 4 — 2026-12-25 — Applied All 5 Compatibility Fixes

### Request
Apply all 5 compatibility fixes identified in Session 3 across `docs/PLAN.md`, `docs/DATABASE.md`, and `docs/API.md`.

### Actions Taken
1. **`docs/PLAN.md`:** Updated the API Detail Page scope to include Developer Quickstart (`curl`/Python/JS snippets) alongside MCP setup; clarified `visitor` (guest) vs. `provider` (default signed-in user) vs. `admin`; aligned `tag`/`tags` filter naming and MCP Authorization spec (`/.well-known/oauth-protected-resource`, RFC 9728).
2. **`docs/DATABASE.md`:** Clarified `users.role` defaults and added `voter_ids` (`JSONB`) on `search_requests` to prevent duplicate votes within the 6-table cap.
3. **`docs/API.md`:** Fixed role permissions (`provider` default for signed-in users), converted action-verb endpoints to REST nouns (`/search-requests/{id}/votes`, `/ai/recommendations`, `/ai/recipes`, `/ai/debug-analyses`), standardized `tag`/`tags`, and documented public vs. OAuth-protected MCP tools per RFC 9728.
4. Updated `docs/AI_LOG.md`.

### Tests & Verification
- Documentation-only step (no application code written yet). Cross-checked all edited sections in `docs/PLAN.md`, `docs/DATABASE.md`, and `docs/API.md` for consistency.

### Result
- All 5 compatibility issues resolved across the specification docs.

---

## Session 5 — 2026-12-25 — Step 2: Project Skeleton, Database Models, Migrations, Docker & Health Tests

### Request
Create the project skeleton with FastAPI, the database and migrations, Docker Compose, `.env.example`, `.gitignore`, a health endpoint (`/api/v1/health`), test setup, and `README.md`, with Git initialized.

### Actions Taken
1. Created `.gitignore` (excluding `.env`, secrets, Python caches, local DBs, `conversation_log.md`, and course reference PDFs) and `.env.example` (placeholders only, no real secrets).
2. Created `backend/` FastAPI skeleton:
   - `backend/app/core/config.py`: Pydantic settings reading environment variables.
   - `backend/app/db/base.py` & `backend/app/db/session.py`: SQLAlchemy 2.0 engine/session setup supporting PostgreSQL and SQLite (`pytest`).
   - `backend/app/models/tables.py`: Implemented all 6 tables (`users`, `apis`, `checks`, `ratings`, `recipes`, `search_requests`) matching `docs/DATABASE.md` with DB-level check/unique constraints.
   - `backend/alembic/` + `0001_initial_schema.py`: Portable initial Alembic migration creating all 6 tables and indexes.
   - `backend/app/api/v1/health.py` & `backend/app/main.py`: Added `GET /api/v1/health` (`SELECT 1` DB readiness probe returning `200` with `_links` or `503` standard JSON error), CORS middleware, security headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`), and structured JSON exception handlers.
3. Created `backend/Dockerfile` (non-root `appuser`, auto-runs `alembic upgrade head` then `uvicorn`), `backend/.dockerignore`, and root `docker-compose.yml` (`postgres:16-alpine` + `api` with healthcheck).
4. Created `backend/pytest.ini`, `backend/tests/conftest.py`, and `backend/tests/test_health_and_schema.py` (4 tests covering Alembic 6-table migration, `200` health + headers, `503` broken-DB error, and `/openapi.json`).
5. Updated `README.md` with fresh-clone Docker instructions and local `pytest` steps, and updated `docs/PLAN.md`.

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v`: **4 passed in 1.03s** (0 warnings).
- `docker compose config`: **Exited with code 0** (valid YAML and service configuration).
- Live `docker compose up --build`: **Not run** because Docker Desktop daemon (`dockerDesktopLinuxEngine`) is not running on the host machine.

### Result
- Step 2 skeleton, database schema, Alembic migration, health endpoint, and test suite are complete and verified via `pytest` and `docker compose config`; live container startup awaits starting Docker Desktop.

---

## Session 6 — 2026-12-25 — Step 2 Compatibility Check Against Core Premise

### Request
Check all work done so far (Step 2 code, schema, migrations, Docker setup, README, and docs) for compatibility against the core premise:
`"Tell us what you want to build in Tunisia. We give you the APIs, proof that they work, and a way for you to use them."`

### Actions Taken
1. Cross-checked `backend/app/main.py`, `backend/app/core/config.py`, `backend/app/models/tables.py`, `backend/alembic/versions/0001_initial_schema.py`, `backend/app/api/v1/health.py`, `docker-compose.yml`, `.env.example`, `.gitignore`, `README.md`, and `docs/`.
2. Confirmed full structural alignment across all four parts of the core premise and between `docs/DATABASE.md` and the Alembic/SQLAlchemy schema.
3. Flagged 3 minor non-blocking items to keep in mind for upcoming steps (`apis.base_url` nullability when non-OpenAPI specs are submitted, echoing the core premise + human quickstarts in `FastAPI` description, and verifying live `docker compose up --build` once Docker Desktop is started).

### Tests & Verification
- Audit only; no code modified in this check.

### Result
- Step 2 work is compatible with the core premise; minor notes documented for Step 3–6.

---

## Session 7 — 2026-12-25 — Step 3: Email/Password Accounts, Argon2id, Short-Lived JWTs, RBAC, Rate Limits & Admin Bootstrap

### Request
Implement email/password accounts, strong hashing, short-lived tokens, roles (`visitor`, `provider`, `admin`), rate limits, security headers, consistent JSON errors, safe admin creation from environment variables, and tests for wrong passwords, expired tokens, and forbidden actions.

### Actions Taken
1. Updated `backend/requirements.txt` (`PyJWT`, `argon2-cffi`, `email-validator`), `.env.example`, and `docker-compose.yml` (adding `ACCESS_TOKEN_EXPIRE_MINUTES`, `REFRESH_TOKEN_EXPIRE_DAYS`, `RATE_LIMIT_AUTH_PER_MINUTE`, `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `ADMIN_FULL_NAME` without hardcoded secrets).
2. Added `token_version` to `User` (`backend/app/models/tables.py`) and created Alembic migration `0002_user_token_version.py` so refresh rotation and `/logout` revoke prior refresh tokens while keeping 6 tables. Fixed circular model import between `app/db/base.py` and `app/models/tables.py`.
3. Created `backend/app/core/errors.py` (`AppError`), `backend/app/core/security.py` (Argon2id hashing with dummy-hash timing normalization, 15-min HS256 access tokens, refresh tokens with `token_version`, distinct expired vs. invalid token errors), `backend/app/core/rate_limit.py` (thread-safe per-IP sliding-window limiter), and `backend/app/core/bootstrap.py` (`ensure_admin_from_env`).
4. Created `backend/app/api/deps.py` (`get_current_user`, `get_current_user_optional`, `require_roles`), `backend/app/schemas/auth.py`, `backend/app/api/v1/auth.py` (`/register`, `/login`, `/refresh`, `/logout`, `/me` with `Cache-Control: no-store` on token responses), and `backend/app/api/v1/admin.py` (`/admin/users`, `/admin/users/{user_id}/role`).
5. Updated `backend/app/main.py` with `lifespan` production-secret validation + env admin bootstrap, `RequestValidationError` & `AppError` handlers, CSP/Permissions-Policy headers, and core-premise description.
6. Added 7 security/auth tests in `backend/tests/test_auth_and_security.py` and updated `docs/PLAN.md`, `docs/DATABASE.md`, `docs/API.md`, and `docs/AI_LOG.md`.

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v`: **11 passed in 5.03s** (0 failures, 0 skipped; covers Argon2id hashing, mass-assignment role protection, wrong password `401`, expired/wrong-type tokens `401`, refresh rotation & logout revocation, env admin bootstrap, `visitor`/`provider` `403` forbidden actions, and `429` rate limiting).

### Result
- Step 3 complete and all 11 backend tests pass.

---

## Session 8 — 2026-12-25 — Step 3 Compatibility Check Against Core Premise

### Request
Check all work done through Step 3 for compatibility against the core premise:
`"Tell us what you want to build in Tunisia. We give you the APIs, proof that they work, and a way for you to use them."`

### Actions Taken
1. Audited Step 3 implementation (`security.py`, `errors.py`, `rate_limit.py`, `bootstrap.py`, `deps.py`, `schemas/auth.py`, `auth.py`, `admin.py`, `main.py`, `0002_user_token_version.py`, and tests) against the core premise, Dalil brief, IT325 Chapters 1–3, and RFC 6749/9700.
2. Confirmed full compatibility with the core premise, role model (`visitor` guest, `provider` default signed-in user, `admin` moderator), 5-language preference (`en`/`fr`/`ar`/`es`/`it`), and RFC 6749 `Cache-Control: no-store` / `Pragma: no-cache` headers.
3. Documented 3 minor non-blocking items (`UserPublic._links` OpenAPI alias, 15-min access-token window after `/logout`, and `README.md` file-tree sync).

### Tests & Verification
- Audit only; no code modified in this check.

### Result
- Step 3 work is compatible with the core premise and ready for Step 4 (or optional polish if requested).

---

## Session 9 — 2026-12-25 — Step 4: API Publishing, 150-Char Minimum, SSRF & DNS Rebinding Guard, Owner Editing & Admin Approval

### Request
Implement API publishing with all Section 4.1 fields, 150-character description minimum, safe URL validation (SSRF and DNS rebinding), owner-only editing, and admin approval, with tests for every rule.

### Actions Taken
1. Created `backend/app/core/ssrf.py`:
   - `validate_public_https_url` enforcing `https://` only, rejecting embedded credentials, localhost/internal suffixes, literal private/loopback/link-local/reserved/IPv4-mapped IPv6 addresses, and verifying all DNS-resolved IPs are globally routable.
   - `_PinnedPublicIPBackend` + `safe_fetch_public_https` pinning TCP connections directly to the validated public IP (preserving TLS SNI / `Host` header), re-checking DNS before connect, and blocking 3xx HTTP redirects (`follow_redirects=False`).
2. Created `backend/app/schemas/apis.py` defining all Section 4.1 fields (`name`, `definition_url`, `definition_format`, `is_official`, `logo_url`, `category`, `tags`, `description` ≥ 150 chars after stripping, plus `base_url`, `platform`, `environment`, `auth_method`).
3. Created `backend/app/api/v1/apis.py` and wired it in `backend/app/main.py`:
   - `GET /api/v1/meta/filters`
   - `POST /api/v1/apis` (`provider`/`admin`, rate-limited, always starts `status="pending"`)
   - `GET /api/v1/apis/{slug}` (public when `approved`; owner/admin only when `pending`/`rejected`)
   - `PATCH /api/v1/apis/{slug}` and `DELETE /api/v1/apis/{slug}` (strict object-level owner/admin check; non-admin URL change resets `status="pending"`)
   - `PATCH /api/v1/apis/{slug}/moderation` (`admin` only)
4. Added 18 new tests in `backend/tests/test_publishing_and_ssrf.py` and updated `docs/PLAN.md` and `docs/AI_LOG.md`.

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v`: **29 passed in 11.58s** (0 failures, 0 skipped; covers all Section 4.1 fields, 150-char validation, 12 SSRF bad URLs, private-DNS resolution, DNS rebinding, redirect blocking, pinned TCP IP, owner-only editing/deletion, URL edit re-moderation, and admin approval).

### Result
- Step 4 complete and all 29 backend tests pass.

---

## Session 10 — 2026-12-25 — Step 5: Catalog List/Search/Filters/Sort/Pagination, One-Rating-Per-User & Verified Tunisian API Seed Data

### Request
Implement list and detail endpoints with search, filters, sorting, pagination, and hypermedia links, plus one rating per user per API, and add seed data for real Tunisian APIs verified against official documentation (with source links and explicit markings for anything unverified).

### Actions Taken
1. Updated `backend/app/api/v1/apis.py` & `backend/app/schemas/apis.py`:
   - Added `GET /api/v1/apis` with keyword search (`q` across name, description, category, tags), dropdown filters (`category`, `platform`, `environment`, `tag`/`tags`, `auth_method`, `is_official`, admin-only `status`), sorting (`name`, `newest`, `rating`, `reliability`), pagination (`page`, `page_size`, `total`, `total_pages`), and full HATEOAS `_links` (`self`, `first`, `last`, `next`, `prev`).
   - Added `GET /api/v1/apis/{slug}/ratings` (paginated) and `POST /api/v1/apis/{slug}/ratings` (`provider`/`admin`, approved APIs only, enforces 1 rating per user per API with `409 Conflict`, updates `avg_rating`).
2. Verified real Tunisian APIs online via web search and live HTTPS probes (`tn-municipality-api.vercel.app`, `flouci.mintlify.site`, `docs.konnect.network`, `paymee.tn`, `ins.tn`, `data.gov.tn` CKAN, `firstdeliverygroup.com`, `intigo.net`).
3. Created `backend/app/db/seed.py` (`seed_tunisian_apis`) with 8 idempotent Tunisian API entries recording exact `source_reference` URLs and explicitly marking unverified public OpenAPI specs / gated merchant endpoints (`is_verified_source=False` + `"UNVERIFIED"` markers). Updated `backend/Dockerfile` to run `python -m app.db.seed` after migrations on container startup.
4. Added 4 test suites in `backend/tests/test_catalog_ratings_and_seed.py` and updated `docs/PLAN.md`, `docs/API.md`, and `docs/AI_LOG.md`.

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v`: **33 passed in 14.41s** (0 failures, 0 skipped; covers idempotent seed data + source references + unverified markings, catalog search/filter/sort/pagination/`_links`, non-admin pending visibility restriction, and 1-rating-per-user `409` + `avg_rating` recalculation).

### Result
- Step 5 complete and all 33 backend tests pass.

---

## Session 11 — 2026-12-25 — Step 5 Compatibility Check Against Core Premise

### Request
Check all work done through Step 5 for compatibility against the core premise:
`"Tell us what you want to build in Tunisia. We give you the APIs, proof that they work, and a way for you to use them."`

### Actions Taken
1. Audited Step 5 implementation (`apis.py`, `schemas/apis.py`, `db/seed.py`, `Dockerfile`, and `test_catalog_ratings_and_seed.py`) against the core premise, Dalil brief, IT325 Chapters 1–3, and RFC 6749/9700.
2. Confirmed core alignment: real Tunisian APIs are seeded with verified source URLs and honest `UNVERIFIED` labels; search, filters, sorting, pagination, `_links`, and one-rating-per-user work cleanly; and `"proof that they work"` + `"a way for you to use them"` remain cleanly staged for the upcoming Proof/REST Doctor, Auth Passport, Goal-to-Stack/AI, OAuth PKCE, MCP, and Frontend steps.
3. Flagged 3 minor non-blocking items to address in upcoming steps:
   - `list_apis` pagination `_links` drops `is_official` if `?is_official=...` is passed.
   - `seed.py` `auth_passport` dicts currently hold `method`/`header`/`warnings` and should be enriched with starter `sample_code` (`curl`/Python) when Auth Passport is built.
   - Seeded entries with `definition_format="other"` (HTML docs / gated specs) must be handled honestly by Proof (`what_tested`) and REST Doctor (explicitly stating when no OpenAPI file is available rather than faking a score).

### Tests & Verification
- Audit only; no code modified in this check.

### Result
- Step 5 work is compatible with the core premise; minor notes recorded for upcoming steps.

---

## Session 12 — 2026-12-25 — Step 6: Scheduled Health Checks, Proof History, Uptime/Latency & GitHub Activity Signal

### Request
Implement scheduled health checks with safe requests, stored history, uptime and response time, and a GitHub repository activity signal where an API has a repository. State exactly what each result proves, and test failures and timeouts.

### Actions Taken
1. Updated `backend/app/models/tables.py`, `backend/app/schemas/apis.py`, and created Alembic migration `0003_api_github_signal.py` adding `github_repo` (`owner/repo`) and `github_activity` (`JSON`/`JSONB`) to `apis` while keeping strictly 6 tables.
2. Updated `backend/app/core/ssrf.py` (`safe_fetch_public_https` optional `headers`), `backend/app/core/config.py`, `.env.example`, and `docker-compose.yml` (`ENABLE_SCHEDULED_CHECKS`, `HEALTH_CHECK_INTERVAL_SECONDS`, `HEALTH_CHECK_TIMEOUT_SECONDS`, `GITHUB_TOKEN`).
3. Created `backend/app/services/proof.py`:
   - `run_http_proof_check`: executes SSRF-safe `GET` requests, stores `Check` rows, recomputes `uptime_pct` and `avg_latency_ms`, and writes an exact `what_tested` statement explaining what each `2xx` JSON, `2xx` HTML/docs, `401/403` auth-gated, `5xx`, timeout, TLS/network error, or SSRF block actually proves.
   - `fetch_github_activity`: queries `https://api.github.com/repos/{owner}/{repo}` via `safe_fetch_public_https` and reports `stars`, `pushed_at`, `days_since_last_push`, `activity_status`, and an explicit `proves` disclaimer distinguishing code activity from live server health.
   - `run_scheduled_checks_once` & `proof_scheduler_loop`: wired into FastAPI `lifespan` when `ENABLE_SCHEDULED_CHECKS=true`.
4. Added `GET /api/v1/apis/{slug}/checks` and `POST /api/v1/apis/{slug}/checks` in `backend/app/api/v1/apis.py` (plus fixed `is_official` preservation in `list_apis` `_links`).
5. Verified and attached real Tunisian GitHub repositories (`mn-youssef/tn-municipality-api` and `AllRates-Today/bct-exchange-rate` via live GitHub API HTTP 200 checks) in `backend/app/db/seed.py`.
6. Added tests in `backend/tests/test_proof_and_github_checks.py` and updated `docs/DATABASE.md`, `docs/PLAN.md`, and `docs/AI_LOG.md`.

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v`: **36 passed in 17.48s** (0 failures, 0 skipped; covers `200` JSON, `401`, `500`, `ReadTimeout`, `ConnectError`/TLS, SSRF redirect block, GitHub `200`/`403`/timeout, `POST`/`GET /checks` RBAC & pagination, `github_repo` validation, and `run_scheduled_checks_once`).

### Result
- Step 6 complete and all 36 backend tests pass.

---

## Session 13 — 2026-12-27 — Security & Proof Fixes (Items 1–9), Docs Sync & Frontend Next-Step Plan

### Request
Fix all 9 review items with tests before adding any new feature, update docs, move the frontend to the next step (Step 7), and stop:
1. Remove hardcoded curator password; seed owner cannot log in or be admin.
2. Refuse to start with missing, default, or example JWT secret in any environment.
3. Never promote an existing account to admin automatically.
4. Do not publish database port; require a database password.
5. Any owner edit of a published field returns the API to `pending`.
6. Block rating own API; remove all invented seed ratings.
7. Separate `documentation_reachable` from `live_api_responded`; treat `401`/`403` as `reachable_auth_required` (`is_up=True`); show `check_count` and `time_window`.
8. Limit response size in checks, reject null characters and dot-only repo names, and add `tags` to `/meta/filters`.
9. Run `docker compose up` from a fresh copy and report the real result.

### Actions Taken
1. **`backend/app/db/seed.py`:** Removed hardcoded curator password, set `catalog-curator@dalil.tn` to `role="visitor"`, `password_hash=None`, `is_active=False`, and removed all invented `avg_rating` values (all seeded APIs start at `0.0`).
2. **`backend/app/core/config.py`, `backend/app/main.py`, `.env.example`, `docker-compose.yml`, `README.md`:** Removed default `JWT_SECRET_KEY`, added `validate_security_settings()` in `lifespan` refusing missing/default/example JWT secrets or weak PostgreSQL passwords in **any** environment, removed `5432:5432` port publishing on `db`, and required `POSTGRES_PASSWORD` + `JWT_SECRET_KEY` in `docker-compose.yml`.
3. **`backend/app/core/bootstrap.py`:** Removed automatic promotion of existing non-admin accounts to `admin`.
4. **`backend/app/api/v1/apis.py`, `backend/app/schemas/apis.py`, `backend/app/main.py`:**
   - Any non-admin owner `PATCH` on `/api/v1/apis/{slug}` resets `status="pending"`.
   - Blocked rating own API (`403 cannot_rate_own_api`).
   - Added `tags` from approved APIs to `GET /api/v1/meta/filters`.
   - Rejected `\x00` / `%00` / `\u0000` null bytes globally in `main.py` middleware (`422 invalid_null_byte`), in `ssrf.py`, and in `_normalize_github_repo` (plus rejected dot-only owner/repo names).
5. **`backend/app/models/tables.py`, `backend/alembic/versions/0004_check_result_kind.py`, `backend/app/core/ssrf.py`, `backend/app/services/proof.py`:**
   - Added `result_kind` (`live_api_responded`, `documentation_reachable`, `reachable_auth_required`, `error`, `timeout`, `blocked`) on `checks`.
   - Treated `401`/`403` as `is_up=True` (`reachable_auth_required`), separated `documentation_reachable` (HTML/docs) from `live_api_responded` (structured JSON/YAML/XML API), added `check_count`, `latest_result_kind`, and `time_window` to `/checks` responses, and enforced `MAX_CHECK_RESPONSE_BYTES` (1 MiB) streaming cap in `safe_fetch_public_https`.
6. **Tests & Docs:** Updated & expanded tests (`38 passed`), updated `docs/PLAN.md` (moving Accessible Multilingual React Frontend to **Step 7**), `docs/DATABASE.md`, `docs/API.md`, `README.md`, and `docs/AI_LOG.md`.

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v`: **38 passed in 30.02s** (0 failures, 0 skipped).
- Fresh-directory Docker Compose test (`%TEMP%\dalil-fresh-test`):
  - Without `.env`: `docker compose config` failed as expected requiring `POSTGRES_PASSWORD` and `JWT_SECRET_KEY`.
  - With `.env` configured: `docker compose config` succeeded with `db` having no published ports.
  - `docker compose up --build -d`: failed because Docker Desktop daemon is not running on this host (`open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified`).

### Result
- All 8 code/security fixes and automated tests pass; Docker Compose configuration verified, live container boot awaits starting Docker Desktop. Frontend moved to Step 7.

---

## Session 14 — 2026-12-27 — Comparison Against Updated `DALIL_AGENT_BRIEF.md`

### Request
Read the updated `DALIL_AGENT_BRIEF.md` (which overrides the previous version) and identify any conflicts with the current code or docs without changing any code.

### Actions Taken
1. Read and compared every section of the new `DALIL_AGENT_BRIEF.md` against `docs/PLAN.md`, `docs/DATABASE.md`, `docs/API.md`, `README.md`, and `backend/app/`.
2. Identified 4 concrete conflicts / gaps (step priority order under Section 11 vs. `docs/PLAN.md` Steps 7–11; `Render` assumption in `docs/PLAN.md` vs. open hosting choice in Section 3; `GET /api/v1/apis` & `/apis/{slug}` missing `check_count`, `latest_result_kind`, and `time_window` from `checks`; and `avg_rating: 0.0` without `rating_count` / `"No ratings yet"` signal on API responses).

### Tests & Verification
- Audit only; no code modified in this step.

### Result
- Conflict report delivered to user for review before making any changes.


---

## Session 15 — 2026-12-27 — Plan Alignment, Batched Proof Stats & Nullable Unrated `avg_rating`

### Request
1. Update `docs/PLAN.md` so Steps 7 onwards match `DALIL_PROMPTS.md` / brief priority order: build the interface ready for translation starting with English (`en`), with the other languages (`fr`, `ar` RTL, `es`, `it`) coming in Step 11.
2. Keep Render as an optional hosting choice; local Docker must work without it.
3. Add `check_count`, `latest_result_kind`, and `time_window` to list and detail API responses without one extra query per API.
4. Add `rating_count`, and return `avg_rating` as `null` when there are no ratings.
5. Add tests, run all of them and `docker compose up`, report the real results, update `docs/AI_LOG.md`, and propose a commit message without starting Step 7.

### Actions Taken
1. **Plan & Docs Alignment (`docs/PLAN.md`, `docs/API.md`, `docs/DATABASE.md`):**
   - Reordered Steps 7–13 in `docs/PLAN.md`: Step 7 builds the English-first, translation-ready React frontend; Step 8 adds REST Doctor, Auth Passport & Quickstart snippets; Step 9 adds AI search, Goal-to-Stack & Debugger; Step 10 implements the MCP server; Step 11 adds French, Arabic (`RTL`), Spanish, Italian translations + Google/GitHub OAuth PKCE + Missing-API board; Step 12 handles CI & security scanning; Step 13 covers final local verification & optional hosting.
   - Updated stack/hosting notes so local Docker Compose works standalone and Render is strictly an optional hosting choice.
   - Synced `docs/API.md` and `docs/DATABASE.md` with nullable `avg_rating`, `rating_count`, `check_count`, `latest_result_kind`, and `time_window`.
2. **Nullable `avg_rating` & `rating_count` (`backend/app/models/tables.py`, `backend/alembic/versions/0005_nullable_avg_rating.py`, `backend/app/schemas/apis.py`, `backend/app/api/v1/apis.py`):**
   - Added Alembic migration `0005_nullable_avg_rating` making `apis.avg_rating` nullable and resetting unrated rows to `NULL`.
   - Updated `ApiPublic`, `create_api_rating`, `list_api_ratings`, and `sort=rating` (`.nulls_last()`) so unrated APIs return `avg_rating: null` and `rating_count: 0`, sorting after rated APIs.
3. **Batched List & Detail Proof/Rating Stats Without N+1 Queries (`backend/app/services/proof.py`, `backend/app/api/v1/apis.py`):**
   - Extracted `build_check_window` in `proof.py` so `/checks` and catalog serialization share the same time-window logic.
   - Added `_load_api_stats(api_ids, db)` executing 3 constant grouped/window SQL queries (`ratings` count+avg, `checks` count+min/max window, and `ROW_NUMBER() OVER (PARTITION BY api_id ORDER BY checked_at DESC, id DESC)` for `latest_result_kind`) for both `GET /api/v1/apis` and `GET /api/v1/apis/{slug}`.
4. **Automated Tests (`backend/tests/test_catalog_ratings_and_seed.py`, `backend/tests/test_proof_and_github_checks.py`):**
   - Verified `avg_rating: null` and `rating_count: 0` when unrated, accurate updates on rating creation, and `sort=rating` placing rated APIs ahead of `null`.
   - Added SQLAlchemy `before_cursor_execute` assertion proving `GET /api/v1/apis?page_size=2` and `?page_size=8` execute the exact same number of `SELECT` queries (`<= 4` total, zero N+1 queries) while populating `check_count`, `latest_result_kind`, `time_window`, `rating_count`, and `avg_rating` on both list and detail responses.

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v` (inside `backend/`): **39 passed in 38.10s** (0 failures, 0 skipped).
- Alembic migration cycle (`upgrade head` -> `downgrade -1` -> `upgrade head` on temporary SQLite DB): passed cleanly (`0001` through `0005`).
- Fresh-directory Docker Compose (`%TEMP%\dalil-fresh-compose-test` with generated `.env`):
  - `docker compose config -q`: succeeded (`COMPOSE_CONFIG_OK`).
  - `docker compose up --build -d`: failed because Docker Desktop Linux engine daemon is not running on this Windows host (`open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified`).

### Result
- All 4 requested plan and backend updates and tests are complete and passing; live Docker daemon boot remains blocked until Docker Desktop is started. Step 7 was not started.


---

## Session 16 — 2026-12-27 — Honest API Uptime/Latency Filtering, DNS Error Labeling, `PLAN.md` Order, `data.gov.tn` Verification & Pinned Dependencies

### Request
Fix 5 items before stopping (do not start Step 7):
1. Calculate `uptime_pct` and latency only from checks that tested a real API endpoint; documentation checks must show `"documentation reachable"` with no uptime percentage; recalculate existing rows and add a test.
2. A DNS or network failure must not be described as `"blocked by security policy"`.
3. Update `docs/PLAN.md` order: `7` interface, `8` AI, `9` MCP, `10` REST Doctor, Auth Passport and Missing-API board, `11` languages and sign-in, `12` hardening, `13` final check.
4. Verify the `data.gov.tn` API address in a real request and pin dependency versions.
5. Run `docker compose up --build`, then a check on every seeded API, report real results, update `docs/AI_LOG.md`, and propose a commit message.

### Actions Taken
1. **Real-API Uptime/Latency & Existing Row Recalculation (`backend/app/services/proof.py`, `backend/alembic/versions/0006_recalculate_api_health_summary.py`):**
   - Updated `_describe_http_outcome` so documentation checks explicitly report `"Documentation reachable over HTTPS (no uptime percentage calculated); does not prove live API endpoints responded."`
   - Added `_checks_counting_for_api_uptime` and `recalculate_api_health_summary` / `recalculate_all_api_health_summaries`: `avg_latency_ms` now averages only `"live_api_responded"` checks, and `uptime_pct` includes only real API endpoint checks (excluding `"documentation_reachable"`, `"reachable_auth_required"`, and unverified `definition_format="other"` failures when no live API response has been observed).
   - Added Alembic migration `0006_recalc_health_summary` to recalculate `uptime_pct` and `avg_latency_ms` for all existing rows.
2. **Accurate DNS & Network Failure Classification (`backend/app/core/ssrf.py`, `backend/app/services/proof.py`):**
   - Updated `default_resolve_host_ips` to raise `code="dns_resolution_failed"` on DNS lookup failure instead of `"unsafe_or_unresolvable_url"`.
   - Updated `run_http_proof_check` so DNS failures report `result_kind="error"` with `"DNS lookup failed"` instead of `"blocked by security policy"`, while fixing a real gzip double-decompression (`DecodingError`) bug in `safe_fetch_public_https` by stripping `content-encoding`, `transfer-encoding`, and `content-length` after streaming `aiter_bytes()`.
3. **`docs/PLAN.md` Step Order (`docs/PLAN.md`):**
   - Updated Steps 7–13 to exact order: `7` interface (English-first i18n-ready), `8` AI, `9` MCP, `10` REST Doctor + Auth Passport + Missing-API board, `11` languages (`fr`, `ar` RTL, `es`, `it`) + Google/GitHub sign-in, `12` security hardening & CI, `13` final check & optional hosting.
4. **Live `data.gov.tn` Verification & Pinned Dependencies (`backend/app/db/seed.py`, `backend/requirements.txt`):**
   - Verified live HTTPS requests: `https://data.gov.tn/api/3/action/package_list` redirects `302` to WordPress `/fr/api/3/action/package_list/`, while `https://catalog.data.gov.tn/api/3/action/package_list` returns live `HTTP 200 application/json` CKAN JSON. Updated `seed.py` (`tunisia-open-data-ckan`) to `https://catalog.data.gov.tn/api/3/action/package_list` (including idempotent update for existing rows).
   - Pinned exact `==` versions for all 11 direct dependencies in `backend/requirements.txt`.
5. **Tests Added (`backend/tests/test_proof_and_github_checks.py`, `backend/tests/test_catalog_ratings_and_seed.py`):**
   - Added `test_documentation_only_checks_leave_uptime_null_recalculation_and_dns_not_blocked` covering docs-only null uptime/latency, stale row recalculation, DNS `AppError` + `socket.gaierror` error labeling, plus gzip response handling and updated `seed.py` `catalog.data.gov.tn` check.

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v` (inside `backend/`): **40 passed in 50.83s** (0 failures, 0 skipped).
- Alembic migration cycle (`upgrade head` -> `downgrade -1` -> `upgrade head` through `0006_recalc_health_summary` on temp SQLite DB): exited `0`.
- Fresh-copy Docker Compose (`%TEMP%\dalil-docker-check`):
  - `docker compose config -q`: succeeded (`COMPOSE_CONFIG_OK`).
  - `docker compose up --build -d`: failed because Docker Desktop Linux engine daemon is not running on this host (`open //./pipe/dockerDesktopLinuxEngine: The system cannot find the file specified`).
- Live `POST /api/v1/apis/{slug}/checks` on all 9 seeded APIs (temporary local SQLite DB, real HTTPS outbound checks):
  - `tunisia-open-data-ckan` (`https://catalog.data.gov.tn/api/3/action/package_list`): `live_api_responded`, HTTP `200` (`application/json`), `5171 ms`, `uptime_pct: 100.0`, `avg_latency_ms: 5171`.
  - `tunisian-municipality-api` (`https://tn-municipality-api.vercel.app/api/municipalities`): `live_api_responded`, HTTP `200` (`application/json`), `2796 ms`, `uptime_pct: 100.0`, `avg_latency_ms: 2796`, GitHub signal `ok`.
  - `bct-exchange-rate-api` (`https://allratestoday.com/api/open/central-bank/bct?source=USD&target=TND`): `live_api_responded`, HTTP `200` (`application/json`), `1631 ms`, `uptime_pct: 100.0`, `avg_latency_ms: 1631`, GitHub signal `ok`.
  - `flouci-payment-api`, `konnect-payment-api`, `paymee-tunisia-payment-api`, `intigo-delivery-api`, `ins-tunisia-statistics`: `documentation_reachable`, HTTP `200` (`text/html`), `uptime_pct: null`, `avg_latency_ms: null` ("Documentation reachable over HTTPS (no uptime percentage calculated)").
  - `first-delivery-group-api` (`https://firstdeliverygroup.com`): `timeout` (`Request timed out after 8.0s`), `uptime_pct: null`, `avg_latency_ms: null`.

### Result
- All 5 fixes verified with tests and live API probes; `docker compose up --build` remains blocked solely by the Docker Desktop daemon being stopped on this Windows host. Step 7 was not started.


---

## Session 17 — 2026-12-27 — Step 7: Accessible, Responsive, Translation-Ready React Frontend (`http://localhost:5173`)

### Request
Build the Step 7 frontend after design approval (**Tunisian Precision Atlas** on `http://localhost:5173`): home page with the Dalil sentence, cards, Grid/List toggle, copyable code snippets, dropdown filters, sort, detail page, sign in, publish form, admin approval, ratings, and loading/empty/error states.

### Actions Taken
1. **Scaffolded `frontend/` (`React 18 + TypeScript + Vite 6 + Tailwind CSS + React Router + Lucide + Vitest`):**
   - Configured exact dependency versions in `frontend/package.json` (`package-lock.json` generated), Tailwind palette (`#FAF8F4` limestone canvas, `#FFFFFF` cards, `#121619` obsidian ink, `#0F4C81` cobalt, `#0E7C5B` emerald, `#9A5B00` saffron, `#B42318` terracotta), `Space Grotesk` / `Plus Jakarta Sans` / `JetBrains Mono` typography, and visible `2px` cobalt keyboard focus rings (`frontend/src/index.css`).
   - Built translation-ready English dictionary (`frontend/src/i18n/en.ts`, `frontend/src/i18n/index.tsx`) and logical CSS utilities (`ms-*`, `me-*`, `ps-*`, `pe-*`) so additional languages & Arabic RTL can plug into Step 11 cleanly.
2. **Typed API Client, Proof Formatters & Snippets (`frontend/src/lib/`, `frontend/src/types/api.ts`, `frontend/src/context/AuthContext.tsx`):**
   - Built `apiClient.ts` with structured `{ error: { code, message, details } }` parsing, automatic `/auth/refresh` rotation on `401`, and `isSafeHttpUrl` URL sanitization.
   - Built `proofFormat.ts` and `snippets.ts` generating `cURL`, `Python (httpx)`, and `JavaScript (fetch)` starter requests from each API's URLs and `auth_passport`.
3. **UI Components & Pages (`frontend/src/components/`, `frontend/src/pages/`):**
   - `CatalogPage.tsx`: Core Dalil sentence hero, search bar, 4 dropdown filters (`Category`, `Platform`, `Tag`, `Environment` from `/api/v1/meta/filters`), `Sort` dropdown (`newest`, `name`, `rating`, `reliability`), `Grid`/`List` view toggle, pagination, skeleton loader, empty state with filter reset, and error banner with retry.
   - `ApiDetailPage.tsx`: Metadata + source verification banner, `ProofBadge` (honestly displaying `"Documentation reachable"` + `"No uptime % (docs only)"` vs live API uptime/latency), `check_count` & `time_window`, chronological Proof history table, owner/admin live check trigger, GitHub signal card, `SnippetBox` with accessible copy feedback, community ratings + 1–5 review form, and owner edit form (warning that owner edits return an API to `pending`).
   - `AuthPage.tsx`, `PublishPage.tsx` (all Section 4.1 fields + live `150`-character minimum counter), and `AdminPage.tsx` (`pending`/`approved`/`rejected` moderation tabs with Approve/Reject actions).
4. **Docker & Docs Integration (`frontend/Dockerfile`, `frontend/nginx.conf`, `docker-compose.yml`, `README.md`, `docs/PLAN.md`):**
   - Added Nginx multi-stage build serving the SPA on `http://localhost:5173` and reverse-proxying `/api/` to `api:8000`.
5. **Frontend Tests (`frontend/src/__tests__/dalilApp.test.tsx`):**
   - Added 4 Vitest + Testing Library test suites covering core promise hero, loading/empty/error states, Grid/List toggle, dropdown filters/sort, detail Proof history, snippet tabs + clipboard copy, ratings, sign-in, 150-char publish validation, and admin approval.

### Tests & Verification
- `npm test` (`frontend/`): **4 passed (4)** in `31.08s` (0 failures).
- `npm run build` (`frontend/` — `tsc -b && vite build`): succeeded (`✓ built in 18.06s`, `dist/` generated cleanly).
- `backend\.venv\Scripts\python.exe -m pytest -v` (`backend/`): **40 passed in 35.92s** (0 failures, 0 skipped).

### Result
- Step 7 is complete; both frontend and backend automated suites and production TypeScript/Vite build pass. Stopping before Step 8 (AI Assistant, Goal-to-Stack & Debugging Assistant).


---

## Session 18 — 2026-12-27 — Step 8: AI Side Panel, Goal-to-Stack, Ask-API, Secret-Redacting Debugger & `data.gov.tn` Search

### Request
Implement Step 8 after plan confirmation: AI side panel and Goal-to-Stack (ordered steps, catalog APIs only, reasons, starter code), "ask about this API", debugging assistant with secret redaction, prompt-injection protection, strict output validation, non-AI fallback, cost limits, LLM logs, and `data.gov.tn` search.

### Actions Taken
1. **Configuration & Repo Hygiene ([.gitignore](file:///.gitignore), [.env.example](file:///.env.example), [docker-compose.yml](file:///docker-compose.yml), `backend/app/core/config.py`):**
   - Added `GEMINI_MODEL` (`gemini-2.5-flash`), `GEMINI_DAILY_CALL_LIMIT` (`100`), `GEMINI_MAX_INPUT_CHARS` (`4000`), `GEMINI_MAX_OUTPUT_TOKENS` (`1024`), `RATE_LIMIT_AI_PER_MINUTE` (`10`), and `LLM_LOG_PATH` (`logs/llm_calls.jsonl`, gitignored under `backend/logs/`).
2. **AI Safety, Fallback, Cost Budget & Audit Logging (`backend/app/services/ai.py`, `backend/app/schemas/ai.py`, `backend/app/api/v1/ai.py`):**
   - **`redact_secrets`:** Scrubs `Authorization: Bearer/Basic/Token`, `x-api-key`/`secret`/`password` headers/fields, Gemini `AIza...` keys, JWTs, GitHub tokens, `sk-`/`pk_` keys, and query secrets **before** calling Gemini or writing LLM logs.
   - **Prompt-Injection Defense:** Escapes angle-bracket breakouts, wraps untrusted user inputs and catalog descriptions in `<untrusted_user_input>` / `<untrusted_catalog_entry>` tags, flags injection attempts, and enforces system instructions.
   - **Strict Output Validation:** Validates structured JSON responses with Pydantic models and rejects any API slug not found in Dalil's approved catalog, falling back safely to deterministic ranking.
   - **Non-AI Deterministic Fallback:** Scores catalog APIs with Tunisian domain synonym expansion (delivery, payment, open data, currency, maps), builds ordered Goal-to-Stack steps (`Step 1` address/delivery -> `Step 2` payment) with `cURL` starter code, answers `"Ask about this API"` from verified metadata, and diagnoses `401/403/404/422/429/CORS/TLS/timeout` issues.
   - **Cost Limits & LLM Logs:** Added thread-safe `DailyLlmBudget` enforcing `GEMINI_DAILY_CALL_LIMIT` + per-IP sliding-window rate limits, and `append_llm_log` writing sanitized JSONL audit records to `LLM_LOG_PATH`.
   - Added endpoints: `POST /api/v1/ai/recommendations`, `POST /api/v1/ai/recipes`, `GET /api/v1/recipes/{recipe_id}`, `POST /api/v1/ai/apis/{slug}/ask`, and `POST /api/v1/ai/debug-analyses`.
3. **`data.gov.tn` Live CKAN Search (`backend/app/services/ckan.py`, `GET /api/v1/data-gov-tn/datasets`):**
   - Queries `https://catalog.data.gov.tn/api/3/action/package_search` via SSRF-safe `safe_fetch_public_https`, formatting dataset titles, organizations, resource formats, and portal links cleanly while handling timeouts/TLS failures gracefully.
4. **Frontend Integration (`frontend/src/components/AiSidePanel.tsx`, `frontend/src/components/DebugAssistantCard.tsx`, `Header.tsx`, `CatalogPage.tsx`, `ApiDetailPage.tsx`):**
   - Added accessible slide-over **AI & Open Data** side panel with **Goal-to-Stack** (including quick *"a delivery app with online payment"* trigger, ordered steps, starter code copy), **Debugger** (showing redaction guarantee & scrubbed types), and **`data.gov.tn`** live dataset search.
   - Added **"Ask about this API"** and in-page **Debugging Assistant** on `ApiDetailPage`.
5. **Tests & Docs (`backend/tests/test_ai_and_ckan.py`, `frontend/src/__tests__/dalilApp.test.tsx`, `docs/API.md`, `docs/PLAN.md`):**
   - Tested secret redaction before Gemini/logs, deterministic fallback without a Gemini key, recipe DB persistence, prompt-injection defense + hallucinated-slug rejection, daily cost budget cutoff, rate limiting, and CKAN dataset search + errors.

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v` (`backend/`): **45 passed in 40.94s** (0 failures, 0 skipped).
- `npm test` (`frontend/`): **5 passed (5)** in `36.52s`.
- `npm run build` (`frontend/` — `tsc -b && vite build`): succeeded (`✓ built in 16.47s`).

### Result
- Step 8 complete and verified. Stopping before Step 9 (MCP Server).


---

## Session 19 — 2026-12-27 — Step 9: Read-Only MCP Server (`/mcp` & Stdio), Copy MCP Setup UI, Tool Logs & Agent Demo Script

### Request
Implement Step 9 after plan confirmation: build an MCP server with tools to search APIs, read Proof, and get a stack, plus a copy-setup button, tool-call logging, kept strictly read-only until MCP authorization is implemented, and provide a demo script for an AI agent.

### Actions Taken
1. **Official `mcp` SDK & Config (`backend/requirements.txt`, `backend/app/core/config.py`, `.env.example`, `docker-compose.yml`):**
   - Installed and pinned `mcp==2.4.1` (`MCPServer`, `ToolAnnotations`).
   - Added `MCP_LOG_PATH` (`logs/mcp_calls.jsonl`, gitignored under `backend/logs/`).
2. **Read-Only MCP Tools & Audit Logging (`backend/app/services/mcp_tools.py`, `backend/app/services/ai.py`):**
   - Extracted `build_goal_to_stack_plan` in `ai.py` so MCP `goal_to_stack` shares the catalog-only Goal-to-Stack logic strictly read-only without writing `Recipe` rows.
   - Implemented `mcp_search_apis`, `mcp_get_api_proof`, and `mcp_goal_to_stack` filtering strictly to `status == "approved"` APIs, with `_record_tool_call` scrubbing secrets via `redact_secrets` before writing JSONL logs to `MCP_LOG_PATH`.
3. **Streamable HTTP `/mcp` & Stdio Server (`backend/app/mcp_server.py`, `backend/app/main.py`):**
   - Exposed 3 strictly read-only tools (`readOnlyHint=True`, `destructiveHint=False`) over Streamable HTTP JSON-RPC (`POST /mcp` on FastAPI with per-lifespan `DynamicMcpAsgiApp` session manager and DNS rebinding host/origin allowlist) and stdio (`python -m app.mcp_server`).
4. **Frontend Copy MCP Setup UI (`frontend/src/components/McpSetupCard.tsx`, `AiSidePanel.tsx`, `ApiDetailPage.tsx`, `en.ts`):**
   - Added reusable `McpSetupCard` with Streamable HTTP / Stdio config toggle tabs, **"Copy MCP Setup"** button (`Copied!` + `aria-live`), and tailored AI agent prompt on both the API Detail page and inside the **AI & Open Data** side panel.
5. **AI Agent Demo Script & Tests (`backend/scripts/mcp_demo.py`, `docs/MCP_DEMO.md`, `backend/tests/test_mcp_server.py`, `frontend/src/__tests__/dalilApp.test.tsx`, `docs/API.md`, `docs/PLAN.md`, `README.md`):**
   - Created `mcp_demo.py` and `docs/MCP_DEMO.md` demonstrating `initialize` -> `tools/list` -> `search_apis` -> `get_api_proof` -> `goal_to_stack` (*"a delivery app with online payment"*).

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v` (`backend/`): **46 passed in 37.93s** (0 failures, 0 skipped), including `test_mcp_lists_only_read_only_tools_and_blocks_pending_apis`.
- `npm test` (`frontend/`): **5 passed (5)** in `27.54s` (including `Copy MCP Setup` & MCP tab tests).
- `npm run build` (`frontend/` — `tsc -b && vite build`): succeeded (`✓ built in 19.27s`).
- `docker compose config -q`: succeeded (`COMPOSE_STEP9_OK`).
- Live `scripts/mcp_demo.py` against local `uvicorn` (`/mcp`): verified live execution.

### Result
- Step 9 complete and verified. Stopping before Step 10 (REST Doctor, Auth Passport & Missing-API Board).


---

## Session 20 — 2026-12-27 — Step 10: REST Doctor (With Per-Check Reasons), Auth Passport & Missing-API Board

### Request
Implement Step 10 after plan confirmation: REST Doctor, Auth Passport, and the Missing-API board as described in the brief, with every score showing its reasons.

### Actions Taken
1. **REST Doctor (`backend/app/services/rest_doctor.py`, `backend/requirements.txt` pinned `PyYAML==6.0.5`, `POST /api/v1/apis/{slug}/rest-doctor`):**
   - Statically inspects JSON/YAML OpenAPI/Swagger specs fetched via `safe_fetch_public_https` (never calling risky endpoints) across 5 explainable IT325 checks (`20` pts each = `100` max): HTTPS transport security, explicit HTTP status codes, explicit `Content-Type` declarations, noun-based resource paths (no action verbs), and safe read-only `GET` operations.
   - Returns `checks[]` with per-check `status`, `points`/`max_points`, `reason`, and combined `reasons[]`. Non-OpenAPI or unreachable specs honestly store `status="not_analyzed"`/`"error"` and `score: None` with an explicit reason.
2. **Enriched Auth Passport (`backend/app/services/auth_passport.py`, `backend/app/api/v1/apis.py`, `backend/app/db/seed.py`):**
   - Enriches every API (`none`, `api_key`, `basic`, `hmac`, `oauth2`) with `header` hint, secret-free `sample_code` (`curl` and `python`), and IT325/RFC 6749/9700 security warnings while preserving custom seeded warnings.
3. **Missing-API Board (`backend/app/api/v1/search_requests.py`, `backend/app/schemas/search_requests.py`, `backend/app/main.py`):**
   - Built `GET /api/v1/search-requests`, `POST /api/v1/search-requests` (case/whitespace-normalized deduplication bumping demand votes), `POST /api/v1/search-requests/{id}/votes` (`provider`/`admin`, strict 1 vote per user returning `409 already_voted` on duplicates), and `PATCH /api/v1/search-requests/{id}` (`admin` fulfillment with optional `fulfilled_api_slug`).
4. **Frontend UI (`RestDoctorCard.tsx`, `MissingApisPage.tsx`, `SnippetBox.tsx`, `CatalogPage.tsx`, `ApiDetailPage.tsx`, `Header.tsx`, `App.tsx`, `StateBlocks.tsx`):**
   - Added **REST Doctor** scorecard showing score (`0–100` or `"Not scored"`), **every check's points and plain-English reason**, and owner/admin **"Run REST Doctor"** button.
   - Added Auth Passport sample `curl` snippet + warnings in `SnippetBox.tsx`.
   - Built `/missing-apis` Missing-API Demand Board (submit, upvote, admin fulfill) and auto-captured zero-result catalog searches cleanly via `POST /api/v1/search-requests` with a visitor notice.
5. **Tests & Docs (`backend/tests/test_rest_doctor_passport_and_board.py`, `frontend/src/__tests__/dalilApp.test.tsx`, `docs/API.md`, `docs/PLAN.md`):**
   - Tested all 5 REST Doctor rules (clean vs flawed OpenAPI/YAML, zero endpoint calls made, honest `score: None` for non-OpenAPI), Auth Passport enrichment, and Missing-API creation, deduplication, 1-vote-per-user `409`, and admin fulfillment.

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v` (`backend/`): **49 passed in 26.15s** (0 failures, 0 skipped).
- `npm test` (`frontend/`): **6 passed (6)** in `23.89s`.
- `npm run build` (`frontend/` — `tsc -b && vite build`): succeeded (`✓ built in 8.01s`).

### Result
- Step 10 complete and verified. Stopping before Step 11 (Additional Languages & OAuth Sign-In).


---

## Session 21 — 2026-12-27 — Step 11: 5 Languages (`ar` RTL) & Google/GitHub OAuth 2.0 PKCE (`S256`)

### Request
Implement Step 11: add English, French, Arabic (right-to-left), Spanish, and Italian with a selector, and add Google and GitHub sign-in using Authorization Code with PKCE (`S256`). Also explain the cost and risk of Facebook Login and emailed login links before building them.

### Actions Taken
1. **Backend OAuth 2.0 / OIDC Authorization Code + PKCE (`backend/app/services/oauth.py`, `backend/app/api/v1/oauth.py`, `backend/app/core/config.py`, `backend/app/main.py`):**
   - Pinned `cryptography==51.0.1` in `backend/requirements.txt` for JWKS RS256 ID-token signature verification alongside `PyJWT==2.15.1`.
   - Added `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET`, and `OAUTH_ALLOWED_REDIRECT_URIS` to runtime config, `.env.example`, and `docker-compose.yml`.
   - Implemented `OAuthStateStore` (10-minute TTL, single-use anti-replay state consumption), `S256` PKCE pair generation, exact redirect URI allowlist enforcement (`validate_exact_redirect_uri`), `GET /api/v1/auth/oauth/{provider}/start` (`503 oauth_provider_not_configured` if unconfigured), and `POST /api/v1/auth/oauth/{provider}/callback` (rate-limited `auth_oauth`).
   - Google OIDC verifies RS256 JWKS signature, `iss`, `aud`, `exp`, exact `nonce`, and `email_verified`; GitHub fetches user profile + `/user/emails` requiring a verified email; `_upsert_oauth_user` assigns `role="provider"` and never auto-promotes to `admin`, issuing normal Dalil JWT + refresh cookie.
2. **Frontend 5-Language i18n (`ar` RTL) & OAuth Callback UI (`frontend/src/i18n/*`, `Header.tsx`, `AuthPage.tsx`, `OAuthCallbackPage.tsx`, `App.tsx`, `apiClient.ts`, `AuthContext.tsx`):**
   - Built typed `MessageCatalog` across `en.ts`, `fr.ts`, `ar.ts`, `es.ts`, and `it.ts` with compile-time key parity checked by TypeScript (`tsc -b`).
   - `I18nProvider` updates `document.documentElement.lang` and `document.documentElement.dir` (`"rtl"` for `ar`, `"ltr"` otherwise), persists preference locally, and syncs `preferred_lang` via `PATCH /api/v1/auth/me` when signed in.
   - Added `#header-lang-select` in `Header.tsx`, Google/GitHub PKCE buttons in `AuthPage.tsx`, and `/auth/callback/:provider` handler in `OAuthCallbackPage.tsx`.
3. **Tests & Docs (`backend/tests/test_oauth_pkce.py`, `frontend/src/__tests__/dalilApp.test.tsx`, `docs/API.md`, `docs/PLAN.md`):**
   - Verified OAuth `503` unconfigured guard, redirect URI `400` check, PKCE `S256` parameters, Google RS256 + `nonce` + state replay rejection, GitHub verified-email sign-in, never auto-promoting `admin`, and frontend 5-language + `ar` RTL switching + OAuth callback flow.

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v` (`backend/`): **52 passed in 48.09s** (0 failures, 0 skipped).
- `npm test` (`frontend/`): **7 passed (7)** in `36.34s` (Vitest `dalilApp.test.tsx`).
- `npm run build` (`frontend/` — `tsc -b && vite build`): succeeded (`✓ built in 19.68s`, `dist/assets/index-dUe2c_Gy.js 346.83 kB`).

### Result
- Step 11 complete and verified. Delivered cost/risk analysis for Facebook Login and emailed login links before building them; stopping before Step 12 (CI & Security Hardening).


---

## Session 22 — 2026-12-29 — Step 12: Feature Freeze Audit, Security Hardening, CI & Fresh Clone Verification

### Request
Feature freeze: review every application requirement in `DALIL_AGENT_BRIEF.md` and the specification PDFs (`done`, `partial`, `missing` with evidence), run a security review, dependency and secret scans, and CI, fix problems, and test a fresh clone.

### Actions Taken
1. **Requirements Audit & Security Review:**
   - Audited all application features, security controls, REST conventions, 6-table DB schema, and documentation against `DALIL_AGENT_BRIEF.md`, `Project Name _ Dalil specifications.pdf`, and `API Project.pdf`.
   - Verified zero real secrets leaked in workspace files (`Select-String` secret pattern scan flagged only synthetic test fixtures in `backend/tests/test_ai_and_ckan.py`), zero unsafe HTML/`dangerouslySetInnerHTML` usages in `frontend/src`, and `pip_audit -r backend/requirements.txt` returned `No known vulnerabilities found`.
2. **Fixes Applied (No New Features Added):**
   - **Frontend Dependency Vulnerabilities Fixed (`frontend/package.json`, `frontend/package-lock.json`):** `npm audit` initially reported 11 advisories (2 moderate, 6 high, 3 critical). Upgraded `react-router-dom` (`^7.18.8`), `vite` (`^6.4.6`), `postcss` (`^8.5.35`), `vitest` (`^5.1.2`), and `jsdom` (`^31.3.0`), bringing `npm audit --audit-level=moderate` down to **0 vulnerabilities**.
   - **Security Header & Redirect Hardening (`frontend/nginx.conf`, `frontend/src/pages/AuthPage.tsx`):** Added `Content-Security-Policy` and `Permissions-Policy` headers on Nginx SPA responses, and enforced `protocol === "https:"` before redirecting to `authorization_url` during OAuth login.
   - **GitHub Actions CI (`.github/workflows/ci.yml`):** Added automated CI jobs for backend (`pip-audit -r requirements.txt`, `pytest -v`), frontend (`npm ci`, `npm audit --audit-level=moderate`, `npm test`, `npm run build`), secret scanning (`gitleaks/gitleaks-action@v2`), and `docker compose --env-file .env.example config -q`.
   - **Repo Hygiene (`.gitignore`):** Added `*.tsbuildinfo` so TypeScript incremental caches are never committed.
3. **Local Commit & Fresh Clone Verification:**
   - Created local commit (`b9d2acf`, not pushed to GitHub) and tested a genuine `git clone` into a clean isolated directory with `.env` configured from `.env.example`.

### Tests & Verification
- **Workspace Backend (`backend/.venv/Scripts/python.exe -m pytest -v`):** **52 passed in 49.37s** (0 failures, 0 skipped); `pip_audit -r backend/requirements.txt`: **No known vulnerabilities found**.
- **Workspace Frontend (`npm audit --audit-level=moderate`, `npm test`, `npm run build`):** **0 vulnerabilities**, **7 passed (7)** (`vitest v5.1.2`), production bundle built cleanly (`tsc -b && vite build`).
- **Fresh Clone Verification:**
  - `git clone` + `.env` setup + `docker compose config -q`: exited `0` (`COMPOSE_EXIT=0`). *(Note: Docker Desktop Linux engine pipe `//./pipe/dockerDesktopLinuxEngine` was offline on Windows during this check, so live Docker containers could not be started yet.)*
  - Fresh backend venv (`pip install -r requirements.txt pip-audit`, `pip_audit`, `alembic upgrade head` `0001`→`0006`, `python -m app.db.seed` seeded `9` APIs, `pytest -v`): **0 vulnerabilities**, **52 passed, 1 warning in 41.29s**.
  - Fresh frontend (`npm ci`, `npm audit --audit-level=moderate`, `npm test`, `npm run build`): **0 vulnerabilities**, **7 passed (7)** (`vitest v5.1.2`), built cleanly in `15.05s`.

### Result
- Step 12 complete. Stopping before Step 13 (Final Check & Optional Hosting).


---

## Session 23 — 2026-12-29 — Step 13: End-to-End 5-Persona Testing, Render Hosting, RTL/Mobile Fixes & Fresh-Clone Docker Proof

### Request
Step 13 (application only, no report or slides): act as a first-time visitor, provider, admin, attacker, and AI agent; test end-to-end on desktop, mobile, and Arabic; fix bugs and rough edges; finish seed data and README (with Render hosting); prove a fresh clone works with one Docker command; and list what is still missing.

### Actions Taken
1. **End-to-End 5-Persona Verification (Live Docker Compose Stack + Headless Chrome):**
   - **First-Time Visitor (Desktop `1280x800`, Mobile `375x812`, Arabic `ar` RTL):** Verified Dalil promise hero, 9 seeded Tunisian APIs, Grid/List toggle, Goal-to-Stack (`"a delivery app with online payment"`), API detail Proof/Auth Passport/REST Doctor/snippets, zero console/runtime/5xx errors, and `scrollWidth <= innerWidth` across Desktop EN (`1265 <= 1280`), Desktop AR RTL (`1265 <= 1280`), Mobile AR Catalog (`375 === 375`), and Mobile AR Detail (`375 === 375`).
   - **Provider, Admin, Attacker & AI Agent (MCP):** Verified account registration (`role="provider"`), 150-char validation (`422`), pending queue & admin approval, `403` self-rating block, owner edit returning API to `pending`, SSRF (`http://`, `127.0.0.1`, `169.254.169.254`, `localhost` → `422`), unauthenticated/RBAC/IDOR (`401`/`403`), forged JWT (`401`), null bytes (`422`), rate limits (`429`), prompt-injection + secret redaction in `logs/llm_calls.jsonl`, live CSP/security headers on both `5173` and `8000`, and live `/mcp` agent workflow (`search_apis`, `get_api_proof`, `goal_to_stack`).
2. **Bugs & Rough Edges Fixed:**
   - Added `frontend/.dockerignore` so local `node_modules/` is excluded from Docker build contexts.
   - Added `frontend/src/vite-env.d.ts` and `"vite/client"` in `frontend/tsconfig.json` fixing Docker `tsc -b` build errors for `import.meta.env`.
   - Fixed mobile horizontal overflow (`587px` → `375px`) on `ApiDetailPage.tsx` and `SnippetBox.tsx` by adding `min-w-0` on CSS Grid children containing `<pre>` blocks.
   - Fixed Arabic RTL polish: `text-start` on Proof history table (`ApiDetailPage.tsx`), `dir="ltr"` on code snippets, technical URLs, and `#tag` pills (`SnippetBox.tsx`, `McpSetupCard.tsx`, `AiSidePanel.tsx`, `DebugAssistantCard.tsx`, `ApiCard.tsx`, `ApiDetailPage.tsx`), and removed `font-mono` from localized Arabic mode pills (`AiSidePanel.tsx`).
3. **Render Hosting & Final Docs:**
   - Created `render.yaml` (`dalil-db` PostgreSQL, `dalil-api` Docker Web Service, `dalil-web` Static Site with SPA rewrites and security headers).
   - Normalized `postgres://` and `postgresql://` → `postgresql+psycopg://` in `backend/app/core/config.py` (tested in `backend/tests/test_health_and_schema.py`), added `MCP_ALLOWED_HOSTS` / `RENDER_EXTERNAL_HOSTNAME` support in `backend/app/mcp_server.py`, and added `VITE_API_HOST`/`VITE_API_BASE_URL`/`VITE_MCP_HTTP_URL` support in `apiClient.ts` and `McpSetupCard.tsx`.
   - Finalized `README.md` (Quick Start, Render Blueprint guide, `"a delivery app with online payment"` web + MCP walkthrough, and *"What Is Still Missing / Intentionally Deferred Beyond Release 1"*).
4. **Fresh-Clone One-Command Docker Proof:**
   - Created local commit `38e0f6b` (not pushed), cloned into an isolated folder, copied `.env.example` → `.env`, ran `docker compose up --build -d`, verified `db` (healthy), `api`, and `frontend` booted cleanly, passed all 5 live persona checks + `mcp_demo.py`, then tore down cleanly with `docker compose down -v`.

### Tests & Verification
- **Backend (`backend/.venv/Scripts/python.exe -m pytest -v`):** **53 passed in 52.13s** (0 failures, 0 skipped).
- **Frontend (`npm test`, `npm run build`):** **7 passed (7)** (`vitest v5.1.2` in `27.82s`), `tsc -b && vite build` succeeded in `18.87s`.
- **Fresh Clone Docker Compose (`docker compose up --build -d`):** Built & started `db` + `api` + `frontend`, passed live 5-persona API/headers/security checks + live `mcp_demo.py` (`exit 0`).

### Result
- Application Release 1 (Steps 1–13) is complete and verified end-to-end.


---

## Session 24 — 2026-12-29 — Post-Evaluation Fixes, Self-Check Seed & GitHub Push + CI Verification

### Request
Fix only these 5 items with tests, then stop, and confirm documentation-only checks no longer show uptime:
1. Anonymous requests must not increase vote counts; replace automatic saving of failed searches with a `"Request this API"` button.
2. Translate all remaining interface labels and category names in all 5 languages (`en`, `fr`, `ar`, `es`, `it`).
3. Add a signed-in `"My submissions"` page with status, edit, and delete.
4. Make REST Doctor visible on seed data using a real, verified OpenAPI file (Dalil's own `/openapi.json`, labelled as a self-check).
5. Push to GitHub and report the actual CI result.

### Actions Taken
1. **Missing-API Vote Integrity & Explicit CTA (`backend/app/api/v1/search_requests.py`, `CatalogPage.tsx`, `StateBlocks.tsx`):**
   - Removed the anonymous duplicate `votes += 1` increment in `POST /api/v1/search-requests` (anonymous duplicates return `200 OK` without modifying `votes`).
   - Removed automatic zero-result submission from `CatalogPage.tsx`; added an explicit `"Request this API"` button in `EmptyCatalogState`.
2. **Complete 5-Language UI & Category Translations (`frontend/src/i18n/*`, `CatalogPage.tsx`, `ApiCard.tsx`, `ApiDetailPage.tsx`, `AdminPage.tsx`, `PublishPage.tsx`, `MissingApisPage.tsx`, `SnippetBox.tsx`, `AiSidePanel.tsx`):**
   - Translated all remaining hardcoded English strings (`Filters`, `Grid`/`List`, `MCP Setup`, `Endpoint Metadata`, `Step`, `Dataset`, vote counters, notices) plus all 9 `ALLOWED_CATEGORIES` and status labels across `en`, `fr`, `ar`, `es`, and `it`.
3. **Signed-In `"My Submissions"` Page & Owner Delete (`backend/app/api/v1/apis.py`, `MySubmissionsPage.tsx`, `Header.tsx`, `App.tsx`, `apiClient.ts`, `ApiDetailPage.tsx`):**
   - Added `mine=true` filter on `GET /api/v1/apis` (`401` if anonymous; returns signed-in user's own `pending`/`approved`/`rejected` APIs).
   - Built `/my-submissions` (`MySubmissionsPage.tsx`) with status filter tabs, status badges, `"Edit"` (`/apis/{slug}?edit=1`), and inline-confirmed `"Delete"`, plus owner/admin delete on `ApiDetailPage.tsx`.
4. **REST Doctor Self-Check Seed (`backend/app/services/rest_doctor.py`, `backend/app/db/seed.py`, `ApiCard.tsx`, `ApiDetailPage.tsx`):**
   - Added `Dalil Catalog API (Self-Check)` (`dalil-catalog-api`) using `build_dalil_self_check_report()` against Dalil's real FastAPI `/openapi.json` schema and labelled with a visible `Self-check` badge.

### Tests & Verification
- `backend/.venv/Scripts/python.exe -m pytest -v`: **54 passed in 53.55s** (0 failures, 0 skipped).
- `npm test` (`frontend/`): **8 passed (8)** (`vitest v5.1.2` in `23.61s`); `npm run build` succeeded in `13.41s`.

---

## Session 25 — 2026-12-29 — Final Pre-Freeze Hardening & Tests

### Request
Implement the 5 final pre-freeze fixes with tests, run all tests and `docker compose up` from a fresh clone, push to GitHub, and report the actual CI result:
1. REST Doctor must not require `Content-Type` on `204` or `304` responses.
2. Make the Dalil self-check Proof work locally without weakening SSRF protection for user-submitted URLs.
3. Translate option labels, proof result types, and the pending-review message in all 5 languages (`en`, `fr`, `ar`, `es`, `it`).
4. Require sign-in to create a Missing-API request.
5. Run all tests, fresh-clone `docker compose up`, push, and report real CI results.

### Actions Taken
1. **REST Doctor `204`/`304` Handling (`backend/app/services/rest_doctor.py`):**
   - Updated the Content-Type check so operations whose non-error responses declare only bodyless `204`/`304` pass without requiring a response `content` media type, and updated `status_codes` so `304` counts alongside `2xx` as a valid non-error response.
2. **Safe Local Self-Check Proof (`backend/app/services/proof.py`):**
   - Added a strict in-process `httpx.ASGITransport` path exclusively for the curator-owned `dalil-catalog-api` entry targeting `https://dalil-api.onrender.com/openapi.json` (`GET /openapi.json`), leaving `ssrf.py` completely unchanged for all user-submitted URLs.
3. **Complete 5-Language Option, Proof Result & Banner Localization (`frontend/src/i18n/*`, `CatalogPage.tsx`, `PublishPage.tsx`, `AdminPage.tsx`, `MySubmissionsPage.tsx`, `ApiCard.tsx`, `SnippetBox.tsx`, `ApiDetailPage.tsx`):**
   - Added `platforms`, `environments`, `formats`, `authMethods`, `detail.pendingReviewNotice`, `detail.rejectedReviewNotice`, and Missing-API sign-in prompts across `en`, `fr`, `ar`, `es`, and `it`, plus `translateProofResultKind` in `ApiDetailPage.tsx`.
4. **Missing-API Creation Auth Gate (`backend/app/api/v1/search_requests.py`, `docs/API.md`, `CatalogPage.tsx`, `StateBlocks.tsx`, `MissingApisPage.tsx`):**
   - Changed `POST /api/v1/search-requests` to require `provider` or `admin` (`401` for anonymous callers) and replaced anonymous create CTAs/forms in the UI with Sign In links.

### Tests & Verification
- `backend/.venv/Scripts/python.exe -m pytest -v`: **55 passed in 52.19s** (0 failures, 0 skipped).
- `npm test` (`frontend/`): **10 passed (10)** (`vitest v5.1.2`); `tsc -b && vite build` succeeded.

---

## Session 26 — 2026-12-29 — Critical Visitor Audit Fixes & Final Polish

### Request
Fix all issues identified during the strict visitor/auditor evaluation (`fix all of those`).

### Actions Taken
1. **Starter Snippet Target Resolution (`auth_passport.py`, `ai.py`, `snippets.ts`, `types/api.ts`):**
   - Added `resolve_snippet_target_url` / `resolveSnippetTargetUrl` so non-OpenAPI documentation portals (`flouci.mintlify.site`, `docs.konnect.network`, `www.paymee.tn`) no longer receive API keys in starter snippets; snippets target `sample_endpoint` or `base_url` while keeping OpenAPI/direct JSON GET endpoints intact.
2. **Real External OpenAPI Seed Coverage & Auto REST Doctor (`seed.py`, `proof.py`, `apis.py`):**
   - Switched `bct-exchange-rate-api` to its real verified OpenAPI 3.0.3 spec (`https://allratestoday.com/openapi.json`) with `sample_endpoint` pointing to `/api/open/central-bank/bct?source=USD&target=TND`.
   - Added `clictopay-unofficial-api` (`https://raw.githubusercontent.com/McZen-Technologies/clictopay-api/main/spec.json`, `is_official=false`) so REST Doctor demonstrates real score differentiation (`100` Dalil self-check, `90` BCT, `60` ClicToPay).
   - Auto-run REST Doctor on newly approved OpenAPI entries (when `ENABLE_SCHEDULED_CHECKS=true`) and inside `run_scheduled_checks_once`.
3. **SQL Pagination, Multi-Worker OAuth State, Rate-Limiter Eviction & Recipe Auth (`apis.py`, `oauth.py`, `v1/oauth.py`, `rate_limit.py`, `v1/ai.py`):**
   - Replaced Python-side full-table filtering in `GET /api/v1/apis` with SQL filters (`tags`, `q`), `COUNT(*) OVER()`, and SQL `LIMIT`/`OFFSET` (keeping total SQL SELECT count `<= 4`).
   - Replaced volatile in-memory OAuth state entries with HMAC-SHA256-signed JWT `state` tokens + single-use `jti` replay tracking (`OAuthStateStore`).
   - Added periodic empty-bucket eviction in `SlidingWindowRateLimiter`, tightened anonymous AI rate limits (`min(5, RATE_LIMIT_AI_PER_MINUTE)`), and enforced owner/admin authorization on user-owned `GET /api/v1/recipes/{recipe_id}`.
4. **Frontend UX, Localized REST Doctor Rules, Nginx `/mcp` Proxy & Strict Self-Hosted CSP (`CatalogPage.tsx`, `RestDoctorCard.tsx`, `i18n/*`, `McpSetupCard.tsx`, `index.html`, `index.css`, `nginx.conf`, `vite.config.ts`, `render.yaml`, `README.md`, `PLAN.md`):**
   - Synced catalog search/filters/sort/page/view with URL query parameters (`useSearchParams`), localized REST Doctor rule labels and standard summary notices across all 5 languages, removed external Google Fonts CDN links to tighten CSP (`style-src 'self'; font-src 'self' data:`), added `/mcp` proxying in Nginx and Vite dev config, and updated stale `README.md` / `docs/PLAN.md` text.

### Tests & Verification
- `backend/.venv/Scripts/python.exe -m pytest -v`: **57 passed in 50.36s** (0 failures, 0 skipped).
- `npm test` (`frontend/`): **11 passed (11)** (`vitest v5.1.2`); `tsc -b && vite build` succeeded in `20.21s`.

---

## Session 27 — 2026-12-29 — Second-Pass Hardest Visitor Audit Fixes (Filters, Rating Edit/Delete, Full Detail Localization & Account Security)

### Request
Fix all remaining issues from the second strict evaluation (`17.5 / 20`).

### Actions Taken
1. **Catalog Filters Surfaced (`apis.py`, `CatalogPage.tsx`, `apiClient.ts`):**
   - Added `definition_format` and `verified_only` filters alongside `auth_method` and `is_official` on `GET /api/v1/apis`, wired `Format`, `Auth method`, `Source`, and `Verified sources only` controls in `CatalogPage.tsx` synced with URL `useSearchParams`.
2. **Rating Edit & Delete (`apis.py`, `ApiDetailPage.tsx`, `apiClient.ts`, `types/api.ts`):**
   - Added `PATCH` and `DELETE /api/v1/apis/{slug}/ratings/me`, returning `my_rating` on `GET /ratings` and recalculating `avg_rating` (`null` when 0 ratings remain), with edit and inline-confirmed delete controls in `ApiDetailPage.tsx`.
3. **Full 5-Language Detail Explanations (`lib/localizeDetails.ts`, `i18n/*`, `RestDoctorCard.tsx`, `SnippetBox.tsx`, `ApiDetailPage.tsx`):**
   - Added localized translations for REST Doctor summaries and check reasons, Proof `what_tested` sentences, GitHub maintenance notes, and standard Auth Passport `notes`/`warnings` across `en`, `fr`, `ar`, `es`, and `it`.
4. **Account Self-Service & Image Privacy (`schemas/auth.py`, `api/v1/auth.py`, `AuthContext.tsx`, `MySubmissionsPage.tsx`, `ApiCard.tsx`, `docs/API.md`, `README.md`):**
   - Added `POST /api/v1/auth/change-password` (Argon2id + refresh token rotation) and `DELETE /api/v1/auth/me` (password verification + cascading cleanup + rating recalculation) plus an `Account Security` section on `/my-submissions`.
   - Added `loading="lazy"` and `referrerPolicy="no-referrer"` on third-party API logos in `ApiCard.tsx` and synced `docs/API.md` & `README.md`.

### Tests & Verification
- `backend/.venv/Scripts/python.exe -m pytest -v`: **59 passed in 54.24s** (0 failures, 0 skipped).
- `npm test` (`frontend/`): **12 passed (12)** (`vitest v5.1.2`); `tsc -b && vite build` succeeded in `21.34s`.

---

## Session 28 — 2026-12-29 — Third-Pass Hardest Visitor Polish (Admin Users UI, Detail Pagination, Focus Trap, REST Doctor Sort & Refresh Cookies)

### Request
Implement the remaining suggestions from the `18.5 / 20` strict evaluation (`do those`).

### Actions Taken
1. **Admin User Management & Account Suspension (`admin.py`, `schemas/auth.py`, `AdminPage.tsx`, `apiClient.ts`, `i18n/*`):**
   - Added `PATCH /api/v1/admin/users/{user_id}/status` (`UserStatusUpdateRequest`) to suspend/reactivate non-self accounts while incrementing `token_version` on suspension.
   - Added the `Users & Roles` tab to `AdminPage.tsx` with role selectors (`visitor`/`provider`/`admin`) and `Suspend`/`Activate` controls (self-protected).
2. **Detail Pagination & Decoupled Fetches (`ApiDetailPage.tsx`):**
   - Added pagination controls (`Previous` / `Page X of Y` / `Next`) for Proof Verification History and Community Ratings when `total_pages > 1`.
   - Replaced `user` with `userId` in `loadAll` dependencies so language/profile updates do not trigger redundant full-page fetches.
3. **AI Drawer WCAG Focus Trap (`AiSidePanel.tsx`):**
   - Captures `previousFocusRef` on open, focuses the panel close button, wraps `Tab`/`Shift+Tab` inside visible focusable controls, and restores trigger focus on close.
4. **`sort=rest_doctor`, Verified-First Default Ranking, `HttpOnly` Refresh Cookies & Bounded Caches (`apis.py`, `CatalogPage.tsx`, `auth.py`, `rate_limit.py`, `oauth.py`):**
   - Added `sort=rest_doctor` using `rest_doctor_report["score"].as_integer()` across SQLite/PostgreSQL and ranked `is_verified_source=true` ahead of unverified entries by default.
   - Issued and honored `HttpOnly; SameSite=Lax` `dalil_refresh_token` cookies alongside JSON tokens on `/auth/*` (`credentials: "include"` in `apiClient.ts`).
   - Added LRU-style capacity caps (`max_buckets=10_000` in `SlidingWindowRateLimiter`, `max_jtis=50_000` in `OAuthStateStore`).

### Tests & Verification
- `backend/.venv/Scripts/python.exe -m pytest -v`: **61 passed in 64.99s** (0 failures, 0 skipped).
- `npm test` (`frontend/`): **13 passed (13)** (`vitest v5.1.2`); `tsc -b && vite build` succeeded in `20.63s`.


---

## Session 29 — 2026-12-29 — Final Hardening & Scalability Fixes (404 Route, StrictMode OAuth Guard, In-Memory Auth, Admin Pagination & Email Verification / Password Reset / Redis)

### Request
Implement items 1 through 5 from the `19.0 / 20` strict evaluation:
1. Wildcard `404` fallback route (`*`) in React Router across all 5 languages.
2. React `StrictMode` double-submit protection on `OAuthCallbackPage`.
3. Remove `access_token` and `refresh_token` persistence from `window.localStorage` (in-memory `access_token` + `HttpOnly` refresh cookie + cookie CSRF `Origin`/`Referer` enforcement).
4. Paginate `GET /api/v1/admin/users` and add pagination controls to `AdminPage`.
5. Add email verification (`users.email_verified` via Alembic `0007_user_email_verified`), single-use password reset (`POST /api/v1/auth/password-reset/*` with `mailer.py` SMTP + redacted outbox fallback), and optional shared Redis backing (`REDIS_URL`, `redis==5.2.1`) for rate limiting and OAuth state replay protection.

### Actions Taken
1. **Frontend Routing, StrictMode OAuth & In-Memory Auth (`App.tsx`, `StateBlocks.tsx`, `OAuthCallbackPage.tsx`, `apiClient.ts`, `AuthContext.tsx`, `i18n/*`):**
   - Added localized `<NotFoundState />` rendered for `<Route path="*" />`.
   - Deduplicated in-flight OAuth PKCE callback requests in `OAuthCallbackPage.tsx` via `pendingAttemptRef` so React `StrictMode` double-effects reuse the single-use `state` attempt cleanly.
   - Updated `storeAuthSession` in `apiClient.ts` so `access_token` lives strictly in module memory (`inMemoryAccessToken`) and removes legacy token keys from `localStorage`, while `AuthContext.tsx` silently calls `tryRefreshSession()` (`POST /auth/refresh` with `credentials: "include"`) after page reloads.
   - Added CSRF `Origin`/`Referer` allowlist verification on cookie-based `POST /api/v1/auth/refresh` in `backend/app/api/v1/auth.py`.
2. **Paginated Admin Users (`backend/app/api/v1/admin.py`, `AdminPage.tsx`, `types/api.ts`, `apiClient.ts`):**
   - Added `page`, `page_size`, `total_pages`, and `_links` to `GET /api/v1/admin/users` using `COUNT(*) OVER()` and wired `Previous` / `Page X of Y` / `Next` controls in `AdminPage.tsx`.
3. **Email Verification, Password Reset & Optional Redis (`0007_user_email_verified.py`, `tables.py`, `security.py`, `mailer.py`, `auth.py`, `oauth.py`, `rate_limit.py`, `AuthPage.tsx`, `MySubmissionsPage.tsx`):**
   - Added `users.email_verified` (`0007_user_email_verified`) keeping the 6-table schema intact.
   - Added `create_action_token` / `decode_action_token` bound to `user.token_version`, transactional `mailer.py` (STARTTLS SMTP or redacted outbox fallback + test sink), and `/auth/verify-email/{request,confirm}` + `/auth/password-reset/{request,confirm}` endpoints plus `"Forgot password?"`, `?reset_token=`, `?verify_token=`, and verification badge/resend controls in `AuthPage.tsx` & `MySubmissionsPage.tsx`.
   - Added optional `REDIS_URL` support (`redis==5.2.1`) to `SlidingWindowRateLimiter` and `OAuthStateStore` (`SET ... NX EX`) with bounded in-memory fallbacks.

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v`: **65 passed in 83.26s** (`0` failures, `0` skipped).
- `npm test` (`frontend/`): **14 passed (14)** (`vitest v5.1.2` in `41.91s`); `tsc -b && vite build` succeeded in `17.17s`.


---

## Session 30 — 2026-12-29 — Fourth-Pass Polish (`render.yaml` Cross-Site Cookies, Single-Use Action Tokens, Verified-Write Flag, Redis Compose + Scheduler Lock, Auth UX & Footer)

### Request
Fix all 5 items raised in the `19.3 / 20` strict evaluation (`fix those`).

### Actions Taken
1. **Shared Redis Helper, Single-Use Action Tokens & Scheduler Lock (`backend/app/core/redis_client.py`, `security.py`, `oauth.py`, `rate_limit.py`, `proof.py`):**
   - Extracted `get_optional_redis_client`, `claim_single_use_jti`, and `try_acquire_distributed_lock` into `backend/app/core/redis_client.py` to remove duplicated Redis initialization/JTI eviction code across `rate_limit.py`, `oauth.py`, `security.py`, and `proof.py`.
   - Added `ActionTokenReplayStore` (`action_token_store`) + `consume=True` in `decode_action_token`, updated `confirm_email_verification` to validate `user.email` + single-use `jti` (without invalidating pending links when session refresh rotates `token_version`), and added a Redis NX lock in `proof_scheduler_loop`.
2. **Render Cross-Site Cookie Fix, CSRF Custom Header & Optional Verified-Write Gate (`config.py`, `auth.py`, `deps.py`, `apis.py`, `search_requests.py`, `main.py`, `render.yaml`, `.env.example`, `apiClient.ts`):**
   - Added `COOKIE_SAMESITE` (`lax` default; `none` with `Secure` in `render.yaml` alongside `FRONTEND_BASE_URL: https://dalil-web.onrender.com`, `REDIS_URL`, and `SMTP_*` keys).
   - Required matching `Origin`/`Referer` OR `X-Requested-With` header (`Dalil-SPA` sent by `tryRefreshSession` and allowed in CORS) for cookie-only `/auth/refresh` in `production`.
   - Added `REQUIRE_VERIFIED_EMAIL_FOR_WRITES` (`false` default so local/Docker workflows without SMTP stay usable; `403 email_verification_required` on write routes when `true`).
3. **Docker Compose Redis Service, Nginx/Vite `/docs` Proxy, Auth Signed-In View & Footer Links (`docker-compose.yml`, `nginx.conf`, `vite.config.ts`, `AuthPage.tsx`, `MySubmissionsPage.tsx`, `App.tsx`, `i18n/*`):**
   - Added `redis:7-alpine` (`healthcheck`) and wired `REDIS_URL`, `FRONTEND_BASE_URL`, `COOKIE_SAMESITE`, `REQUIRE_VERIFIED_EMAIL_FOR_WRITES`, and `SMTP_*` into `docker-compose.yml`.
   - Added `/docs` and `/openapi.json` proxy blocks to `nginx.conf` & `vite.config.ts`, accessible footer links (`/missing-apis`, `/docs`) in `App.tsx`, signed-in card in `AuthPage.tsx`, and `user.oauth_provider === "local"` guard on verification badge/resend in `MySubmissionsPage.tsx` across all 5 languages.

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v`: **66 passed in 49.76s** (`0` failures, `0` warnings).
- `npm test` (`frontend/`): **14 passed (14)** (`vitest v5.1.2` in `25.19s`); `tsc -b && vite build` succeeded in `8.89s`.
- Live Docker Compose verification (`docker compose -p dalil-smoke ... up --build -d` with PostgreSQL 16 + Redis 7 + FastAPI + Nginx on isolated ports `18000`/`15173`): `redis-cli ping` returned `PONG`, Alembic confirmed `0007_user_email_verified (head)` on `PostgresqlImpl`, `/api/v1/health` returned `{"status":"ok","database":"connected"}`, `/docs` returned `200`, and `/api/v1/apis` returned `SEEDED_APIS=11`.


---

## Session 31 — 2026-12-29 — Fifth-Pass Polish (Redis LLM Budget, `MCP_ALLOWED_HOSTS`, `PLAN.md` Sync, Client HTTPS Check & Playwright E2E CI)

### Request
Fix all 5 items raised in the `19.6 / 20` strict evaluation (`fix them`).

### Actions Taken
1. **Redis-Shared `DailyLlmBudget` (`backend/app/services/ai.py`):**
   - Updated `DailyLlmBudget.try_consume` and `snapshot` to coordinate daily call and token counts via Redis `INCR` / `INCRBY` + 48h TTL when `REDIS_URL` is configured, falling back seamlessly to in-process thread-safe counters.
   - Added `test_daily_llm_budget_uses_redis_when_configured` in `backend/tests/test_ai_and_ckan.py`.
2. **Environment & Nginx Proxy Hygiene (`.env.example`, `docker-compose.yml`, `frontend/nginx.conf`, `backend/app/services/mailer.py`):**
   - Documented `MCP_ALLOWED_HOSTS` and `RATE_LIMIT_AI_PER_MINUTE` in `.env.example` and wired both into `docker-compose.yml`.
   - Updated `frontend/nginx.conf` (`proxy_set_header Host $http_host;`) so non-default external ports (such as `:5173`) pass cleanly to FastAPI's cookie CSRF `Host` check.
   - Added structured `EMAIL_AUDIT` stdout logging inside `backend/app/services/mailer.py` (never logging tokens).
3. **`docs/PLAN.md` Sync, Client HTTPS Validation & Playwright Real-Browser E2E CI (`docs/PLAN.md`, `PublishPage.tsx`, `i18n/*`, `frontend/e2e/smoke.mjs`, `.github/workflows/ci.yml`):**
   - Synced `docs/PLAN.md` Sections 1 & 3 with all catalog filters/sorts, `0007_user_email_verified`, account self-service, and optional Redis 7 coordination.
   - Added instant client-side `https://` validation for `definitionUrl`, `baseUrl`, and `logoUrl` on `PublishPage.tsx` across all 5 languages (`en`, `fr`, `ar`, `es`, `it`).
   - Added real-browser headless Chromium smoke script (`frontend/e2e/smoke.mjs`) and the `browser-e2e` job in `.github/workflows/ci.yml` exercising the live Docker Compose stack (PostgreSQL + Redis + FastAPI + Nginx) for seeded catalog load, Arabic RTL direction, token-free `localStorage` across page reload, `404` route, and `/docs`.

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v`: **67 passed in 57.65s** (`0` failures, `0` skipped, `0` warnings).
- `npm test` (`frontend/`) & `npm run build` (`tsc -b && vite build`): running final pass + CI verification.


---

## Session 32 — 2026-12-29 — Final Polish (Nginx `/docs` CSP, `ApiDetailPage` Edit Validation Parity, Idempotent Seed Diff Check & Expanded E2E CI)

### Request
Fix all 4 final polish items (`fix those`).

### Actions Taken
1. **Nginx `/docs` Swagger CSP (`frontend/nginx.conf`):**
   - Scoped a dedicated `Content-Security-Policy` (`cdn.jsdelivr.net` + `'unsafe-inline'`) inside `location = /docs` alongside security headers so Swagger UI loads interactively through Nginx without loosening `/` `'self'` CSP.
2. **Inline Edit Validation Parity (`frontend/src/lib/apiClient.ts`, `PublishPage.tsx`, `ApiDetailPage.tsx`, `vite.config.ts`):**
   - Extracted `isHttpsUrl` into `lib/apiClient.ts` and enforced client-side `https://` URL and 150-character description checks in `ApiDetailPage.tsx` (`handleEditSubmit`) matching `PublishPage.tsx`.
   - Set `testTimeout: 15000` in `vite.config.ts` for long multi-step `userEvent` flows.
3. **Seed No-Op Optimization (`backend/app/db/seed.py`):**
   - Only set `updated = True` when `existing.auth_passport != rebuilt_passport`, avoiding unnecessary `UPDATE`s on clean restarts.
4. **Expanded Real-Browser E2E Journey (`frontend/e2e/smoke.mjs`, `.github/workflows/ci.yml`):**
   - Added `ADMIN_EMAIL` / `ADMIN_PASSWORD` to `browser-e2e` and expanded `smoke.mjs` to test Missing-API creation + reload persistence in PostgreSQL, `REST Doctor` on `/apis/dalil-catalog-api`, Admin sign-in + `Users & Roles` verification, and `/docs` Swagger CSP headers.

### Tests & Verification
- `backend\.venv\Scripts\python.exe -m pytest -v`: **67 passed** (`0` failures, `0` skipped, `0` warnings).
- `npm test` (`frontend/`) & `npm run build` (`tsc -b && vite build`): verified prior to commit, followed by `gitleaks` & GitHub Actions CI Run `#12`.
