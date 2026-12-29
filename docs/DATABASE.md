# Dalil — Database Design (`docs/DATABASE.md`)

## 1. Design Philosophy

Per the project requirements, the database model is **intentionally compact (6 core tables)** so every entity is easy to justify in an oral exam, avoids unnecessary joins/endpoints, and cleanly models all Release 1 features:

1. `users` — Accounts, OAuth identity binding, roles (`visitor`, `provider`, `admin`), and language preference.
2. `apis` — The Tunisian API directory entries, metadata, Auth Passport, REST Doctor report, and summary health metrics.
3. `checks` — Historical Proof records showing exactly what was tested and when.
4. `ratings` — Community scores (`1–5`) and short reviews per API.
5. `recipes` — Goal-to-Stack outputs (goal, ordered steps, matched APIs, starter code).
6. `search_requests` — Missing-API board tracking zero-result queries and demand votes.

---

## 2. Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--o{ apis : "owns / submits (owner_id)"
    users ||--o{ ratings : "writes (user_id)"
    users ||--o{ recipes : "generates (user_id)"
    users ||--o{ search_requests : "requests / votes (user_id)"
    apis ||--o{ checks : "verified by (api_id)"
    apis ||--o{ ratings : "scored by (api_id)"

    users {
        uuid id PK
        varchar email UK "Unique, case-insensitive"
        varchar password_hash "Nullable for OAuth-only users"
        varchar full_name
        varchar role "visitor | provider | admin"
        varchar oauth_provider "local | google | github"
        varchar oauth_sub "Provider subject ID"
        varchar preferred_lang "en | fr | ar | es | it"
        int token_version "Incremented on refresh/logout to revoke old refresh tokens"
        boolean is_active
        timestamp created_at
    }

    apis {
        uuid id PK
        uuid owner_id FK "-> users.id"
        varchar name
        varchar slug UK
        text description "Minimum 150 characters"
        varchar base_url "Public HTTPS base URL"
        varchar definition_url "Public HTTPS spec URL"
        varchar definition_format "openapi | blueprint | raml | wadl | discovery | other"
        boolean is_official "Official owner vs 3rd party"
        varchar logo_url "Optional HTTPS SVG/PNG"
        varchar category "Dropdown taxonomy"
        varchar platform "web | mobile | cloud | iot | government | all"
        varchar environment "production | sandbox | both"
        jsonb tags "Array of string tags"
        varchar auth_method "none | api_key | basic | hmac | oauth2"
        jsonb auth_passport "Headers, sample code, warnings"
        jsonb rest_doctor_report "Score + explainable rule checks"
        varchar status "pending | approved | rejected"
        boolean is_verified_source "True if verified against official docs"
        varchar source_reference "Official doc URL or unverified note"
        varchar github_repo "Optional owner/repo"
        jsonb github_activity "Stars, pushed_at, activity_status, proves"
        float avg_rating "Nullable denormalized cache (1-5, NULL if unrated)"
        float uptime_pct "Denormalized cache (0-100)"
        int avg_latency_ms "Denormalized cache"
        timestamp created_at
        timestamp updated_at
    }

    checks {
        uuid id PK
        uuid api_id FK "-> apis.id (CASCADE)"
        varchar target_url "Exact URL tested"
        varchar http_method "GET or HEAD only"
        boolean is_up
        varchar result_kind "live_api_responded | documentation_reachable | reachable_auth_required | error | timeout | blocked"
        int status_code "Nullable on timeout/DNS fail"
        int latency_ms "Nullable on failure"
        varchar content_type
        varchar what_tested "Plain-English check summary"
        varchar error_message "Sanitized failure reason"
        timestamp checked_at
    }

    ratings {
        uuid id PK
        uuid api_id FK "-> apis.id (CASCADE)"
        uuid user_id FK "-> users.id (CASCADE)"
        int score "1 to 5"
        text comment "Optional"
        timestamp created_at
    }

    recipes {
        uuid id PK
        uuid user_id FK "Nullable -> users.id"
        text goal "User goal prompt"
        jsonb steps "Ordered steps, matched api_ids, starter_code"
        varchar generation_mode "gemini | fallback"
        timestamp created_at
    }

    search_requests {
        uuid id PK
        uuid user_id FK "Nullable -> users.id"
        varchar query_text UK "Normalized missing search query"
        int votes "Demand counter (>= 1)"
        jsonb voter_ids "Array of user UUIDs to prevent duplicate votes"
        varchar status "open | fulfilled"
        uuid fulfilled_api_id FK "Nullable -> apis.id"
        timestamp created_at
    }
```

---

## 3. Table-by-Table Justification & Constraints

### `users`
- **Why needed:** Authentication, RBAC (`visitor` for unauthenticated guests, `provider` as default for signed-in users, `admin` for moderators), object-level ownership (`apis.owner_id`, `ratings.user_id`), and saved UI language (`en`, `fr`, `ar`, `es`, `it`).
- **Security constraints:** `password_hash` stores Argon2/bcrypt hashes (nullable only when created via Google/GitHub OIDC). Unique composite index on `(oauth_provider, oauth_sub)` where `oauth_sub IS NOT NULL`.

### `apis`
- **Why needed:** Central catalog record. Stores both metadata needed for the UI (category, platform, environment, tags, logo) and Dalil's originality metadata (`auth_passport`, `rest_doctor_report`, `is_verified_source`, `source_reference`).
- **Why denormalize `avg_rating`, `uptime_pct`, `avg_latency_ms`:** Enables fast sorting (`rating`, `reliability`) on `/api/v1/apis` without expensive aggregation joins across thousands of `checks` rows. Updated cleanly whenever a rating or check completes.
- **Validation constraints:** `LENGTH(description) >= 150`, `status IN ('pending', 'approved', 'rejected')`.

### `checks`
- **Why needed:** Powers the **Proof** feature—proves an API actually responds with visible history rather than trusting static marketing descriptions.
- **Safety:** Stores `http_method` (`GET`/`HEAD` only) and `what_tested` so visitors know exactly what was verified.

### `ratings`
- **Why needed:** Supports card scores, sorting by rating, and developer feedback.
- **Constraint:** `UNIQUE (api_id, user_id)` prevents one user from spamming multiple ratings on the same API; `CHECK (score BETWEEN 1 AND 5)`.

### `recipes`
- **Why needed:** Persists **Goal-to-Stack** outputs (`steps` JSONB containing step number, title, matched `api_id`, rationale, and starter code) for sharing, MCP retrieval, and auditing whether Gemini or the deterministic fallback produced it.

### `search_requests`
- **Why needed:** Powers the **Missing-API Board**. When a catalog search yields 0 results, it creates or increments a normalized `query_text` entry (or users upvote an existing request), demonstrating real market demand for missing Tunisian APIs.
- **Vote integrity (within 6-table limit):** Stores a `voter_ids` `JSONB` array of authenticated user UUIDs so each signed-in user can vote at most once per request without adding a 7th join table.

---

## 4. Migration Strategy
- Managed via **Alembic** (`backend/alembic/`).
- Every schema change produces a versioned, reversible migration script.
- In Docker Compose and Render, migrations run cleanly before/at application startup (`alembic upgrade head`).
