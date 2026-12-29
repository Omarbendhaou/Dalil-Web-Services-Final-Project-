# Dalil — REST API Specification (`docs/API.md`)

All endpoints follow REST principles from **IT325 Chapter 2** and security guidelines from **Chapter 3, RFC 6749, and RFC 9700**:
- **Base Prefix:** `/api/v1`
- **Resource Naming:** Plural nouns only (no action verbs in primary resource URLs where HTTP methods suffice).
- **Representations:** `application/json` with explicit `Content-Type` headers; OpenAPI 3.1 docs served at `/docs` and `/openapi.json`.
- **Hypermedia (HATEOAS):** Resource and collection responses include `_links` (`self`, `next`, `prev`, `checks`, `ratings`, `mcp`).
- **Pagination:** `page` (default `1`) and `page_size` (default `12`, max `50`), returning `{ items, total, page, page_size, _links }`.
- **Standard JSON Error Format:**
  ```json
  {
    "error": {
      "code": "validation_error",
      "message": "Description must be at least 150 characters.",
      "details": {}
    }
  }
  ```

---

## 1. Roles & Permissions

| Role | Description |
| :--- | :--- |
| **`visitor`** | Unauthenticated guest. Can browse approved APIs, view Proof/REST Doctor/Auth Passport/Quickstart snippets, run searches, use Goal-to-Stack/AI Debugger (rate-limited), and read the Missing-API Board. |
| **`provider`** | Default role for any registered or OAuth signed-in user. Everything `visitor` can do, plus submit/upvote Missing-API requests, rate APIs (`ratings`), submit new APIs (`pending`), and edit/delete **only their own** submitted APIs (object-level check). |
| **`admin`** | Platform moderator. Everything `provider` can do, plus view pending/rejected APIs, approve/reject submissions, trigger on-demand proof checks, and mark missing-API requests as fulfilled. |

---

## 2. Endpoints Overview

### Health & Metadata
| Method | Path | Auth / Role | Description | Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/health` | Public | Service & database readiness probe | `200`, `503` |
| `GET` | `/api/v1/meta/filters` | Public | Returns allowed categories, formats, platforms, environments, auth methods, approved `tags`, and languages (`en,fr,ar,es,it`) | `200` |

### Authentication (RFC 6749 & RFC 9700 Compliant)
| Method | Path | Auth / Role | Description | Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Public (Rate-limited) | Register with email & password (Argon2id hash) and dispatch email verification link | `201`, `400`, `409`, `429` |
| `POST` | `/api/v1/auth/login` | Public (Rate-limited) | Verify credentials; returns short-lived JWT access token + `HttpOnly` refresh cookie/token | `200`, `401`, `429` |
| `POST` | `/api/v1/auth/refresh` | Refresh Token / Cookie | Rotate refresh token and issue new access token (enforces CSRF `Origin`/`Referer` check on cookie-only calls) | `200`, `401`, `403` |
| `POST` | `/api/v1/auth/logout` | Authenticated | Invalidate active refresh token/session and clear refresh cookie | `204`, `401` |
| `POST` | `/api/v1/auth/verify-email/request` | Authenticated (Rate-limited) | Re-dispatch signed 24h email verification token (`email_verify`) | `202`, `401`, `429` |
| `POST` | `/api/v1/auth/verify-email/confirm` | Public (Rate-limited) | Verify email verification token (`ver == token_version`) and set `email_verified=true` | `200`, `401`, `429` |
| `POST` | `/api/v1/auth/password-reset/request` | Public (Rate-limited) | Always returns `202` (non-enumerating); emails single-use 15m reset link if local account exists | `202`, `422`, `429` |
| `POST` | `/api/v1/auth/password-reset/confirm` | Public (Rate-limited) | Validate single-use reset token, update password, and rotate `token_version` | `200`, `401`, `422`, `429` |
| `GET` | `/api/v1/auth/me` | Authenticated | Current user profile & `preferred_lang` | `200`, `401` |
| `PATCH` | `/api/v1/auth/me` | Authenticated | Update profile or `preferred_lang` (`en|fr|ar|es|it`) | `200`, `400`, `401` |
| `POST` | `/api/v1/auth/change-password` | Authenticated | Change local password & rotate active refresh sessions | `200`, `400`, `401`, `422` |
| `DELETE` | `/api/v1/auth/me` | Authenticated | Delete account, owned APIs, and ratings (verifies local password) | `204`, `401` |
| `GET` | `/api/v1/auth/oauth/{provider}/start` | Public (Rate-limited) | Start Google/GitHub Authorization Code + **PKCE** (`S256`), validates exact `redirect_uri`, generates `state` & `nonce` | `200`, `400`, `429`, `503` |
| `POST` | `/api/v1/auth/oauth/{provider}/callback` | Public (Rate-limited) | Verify single-use `state`, exchange `code` + `code_verifier`, verify Google ID token (`RS256`, `nonce`, `iss`, `aud`) or GitHub verified email, issue session | `200`, `400`, `401`, `403`, `429`, `503` |

### Admin User Management (`admin`)
| Method | Path | Auth / Role | Description | Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/admin/users` | `admin` only | List paginated registered accounts (`page`, `page_size`, `total`, `total_pages`, `_links`, without password hashes) | `200`, `401`, `403` |
| `PATCH` | `/api/v1/admin/users/{user_id}/role` | `admin` only | Update a user's role (`visitor`, `provider`, `admin`) | `200`, `400`, `401`, `403`, `404` |
| `PATCH` | `/api/v1/admin/users/{user_id}/status` | `admin` only | Suspend or reactivate a non-self account (`is_active`), revoking active refresh tokens on suspension | `200`, `400`, `401`, `403`, `404` |

> **Security Note:** Implicit grant (`response_type=token`) and OAuth Resource Owner Password Credentials grant (`grant_type=password`) are **strictly disabled** per RFC 9700.

### API Catalog (`apis`)
| Method | Path | Auth / Role | Description | Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/apis` | Public (`admin` can filter `status=pending`; signed-in owner can pass `mine=true`) | Browse approved APIs or signed-in owner's submissions (`avg_rating` nullable, `rating_count`, `check_count`, `latest_result_kind`, `time_window`). Query params: `q`, `category`, `platform`, `environment`, `definition_format`, `auth_method`, `is_official`, `verified_only`, `tag` / comma-separated `tags` (`AND` match), `mine`, `sort` (`name\|newest\|rating\|reliability\|rest_doctor`), `page`, `page_size` | `200`, `400`, `401` |
| `GET` | `/api/v1/apis/{slug}` | Public (owner/admin if `pending`) | Full API details + Proof summary (`check_count`, `latest_result_kind`, `time_window`, `uptime_pct`, `avg_latency_ms`) + `avg_rating`/`rating_count` + REST Doctor report + Auth Passport + `_links` | `200`, `403`, `404` |
| `POST` | `/api/v1/apis` | `provider`, `admin` (Rate-limited) | Publish new API (`pending`). Validates min 150-char description & SSRF-safe HTTPS URLs | `201`, `400`, `401`, `422`, `429` |
| `PATCH` | `/api/v1/apis/{slug}` | Owner or `admin` | Update API fields (owner edit returns `pending` if URLs change; object-level check enforced) | `200`, `401`, `403`, `404`, `422` |
| `DELETE` | `/api/v1/apis/{slug}` | Owner or `admin` | Remove an API entry | `204`, `401`, `403`, `404` |
| `PATCH` | `/api/v1/apis/{slug}/moderation` | `admin` only | Approve or reject a pending API submission (auto-runs REST Doctor when scheduled checks are enabled) | `200`, `401`, `403`, `404`, `422` |

### Proof Checks & REST Doctor (`checks`)
| Method | Path | Auth / Role | Description | Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/apis/{slug}/checks` | Public | Paginated Proof history (`check_count`, `latest_result_kind`, `time_window`, `what_tested`, `github_activity`) | `200`, `403`, `404` |
| `POST` | `/api/v1/apis/{slug}/checks` | Owner or `admin` (Rate-limited) | Trigger a live SSRF-safe bounded `GET` proof check + GitHub signal refresh | `201`, `401`, `403`, `404`, `422`, `429` |
| `POST` | `/api/v1/apis/{slug}/rest-doctor` | Owner or `admin` (Rate-limited) | Fetch OpenAPI JSON/YAML spec safely and run 5 static IT325 REST checks with per-check reasons | `200`, `401`, `403`, `404`, `429` |

### Ratings (`ratings`)
| Method | Path | Auth / Role | Description | Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/apis/{slug}/ratings` | Public | List paginated ratings & comments (`rating_count`, nullable `avg_rating`, and `my_rating` when signed in) | `200`, `403`, `404` |
| `POST` | `/api/v1/apis/{slug}/ratings` | `provider`, `admin` | Submit user's single `1–5` rating for an approved API (`403` on own API, `409` if already rated) | `201`, `400`, `401`, `403`, `404`, `409`, `422` |
| `PATCH` | `/api/v1/apis/{slug}/ratings/me` | `provider`, `admin` | Update the signed-in user's own rating and recompute `avg_rating` | `200`, `401`, `404`, `422` |
| `DELETE` | `/api/v1/apis/{slug}/ratings/me` | `provider`, `admin` | Delete the signed-in user's own rating and recompute `avg_rating` (`null` if empty) | `204`, `401`, `404` |

### Missing-API Board (`search_requests`)
| Method | Path | Auth / Role | Description | Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/api/v1/search-requests` | Public | List missing-API demand requests sorted by `votes` (`status=open\|fulfilled\|all`) | `200` |
| `POST` | `/api/v1/search-requests` | `provider`, `admin` (Rate-limited) | Submit a missing-API request (sign-in required; deduplicates normalized queries & counts max 1 vote per user) | `200`, `201`, `401`, `422`, `429` |
| `POST` | `/api/v1/search-requests/{id}/votes` | `provider`, `admin` (Rate-limited) | Upvote an open missing-API request (1 vote per user via `voter_ids`) | `201`, `401`, `404`, `409`, `429` |
| `PATCH` | `/api/v1/search-requests/{id}` | `admin` only | Mark a missing-API request `open` or `fulfilled` (optionally linked to `fulfilled_api_slug`) | `200`, `401`, `403`, `404`, `422` |

### AI Assistant, Goal-to-Stack & Debugger (`recipes`) & `data.gov.tn` Search
| Method | Path | Auth / Role | Description | Status Codes |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/ai/recommendations` | Public (Strict anon rate limit) | Side-panel AI search: recommends **only** approved APIs from the catalog with reasons | `201`, `422`, `429` |
| `POST` | `/api/v1/ai/recipes` | Public (Strict anon rate limit) | Converts a goal into ordered steps, matched catalog APIs, and starter code; saves a `recipe` | `201`, `422`, `429` |
| `GET` | `/api/v1/recipes/{id}` | Public (for anonymous recipes); Owner/`admin` for user-owned recipes | Retrieve a saved Goal-to-Stack recipe (enforces owner check when `user_id` is set) | `200`, `401`, `403`, `404` |
| `POST` | `/api/v1/ai/apis/{slug}/ask` | Public (owner/admin if `pending`) | "Ask about this API" grounded strictly in that API's verified metadata, Proof & Auth Passport | `201`, `403`, `404`, `422`, `429` |
| `POST` | `/api/v1/ai/debug-analyses` | Public (Rate-limited) | User pastes request + error; redacts secrets/keys before LLM/logs, explains cause & fix | `201`, `422`, `429` |
| `GET` | `/api/v1/data-gov-tn/datasets` | Public (Rate-limited) | Live CKAN search (`package_search`) against `https://catalog.data.gov.tn` | `200`, `502`, `504`, `429` |

---

## 3. MCP Server Tools (Model Context Protocol — Read-Only at `/mcp`)

Mounted at `/mcp` (Streamable HTTP JSON-RPC) and runnable via `python -m app.mcp_server` (stdio), using the official Python `mcp` SDK (`mcp==2.4.1`). All tool invocations are logged (with secrets scrubbed) to `MCP_LOG_PATH`.

| Tool Name | Access | Behavior |
| :--- | :--- | :--- |
| `search_apis` | Public read-only | Queries approved catalog APIs by keyword/category/platform/tag/environment (`readOnlyHint=true`) |
| `get_api_proof` | Public read-only | Returns latest Proof metrics (`uptime_pct`, `avg_latency_ms`, `check_count`, `latest_result_kind`, `time_window`), recent check logs, GitHub signal & Auth Passport |
| `goal_to_stack` | Public read-only | Generates ordered stack steps, catalog-only matched APIs, reasons & starter code without mutating the database |

> **Security Note:** Dalil's MCP server is strictly **read-only** (`readOnlyHint=true`). Protected write tools (`submit_api_request`) remain omitted until an external OAuth 2.0 / RFC 9728 authorization server is configured for MCP clients.
