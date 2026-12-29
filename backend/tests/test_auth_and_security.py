"""Tests for Step 3: auth, Argon2id hashing, short-lived/expired JWTs, RBAC, rate limits, admin env bootstrap."""

from datetime import timedelta

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.bootstrap import ensure_admin_from_env
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.core.security import create_access_token, hash_password, verify_password
from app.models.tables import User


def _register(client: TestClient, email: str, password: str = "DalilPass123!", full_name: str = "Amira Ben Ali"):
    return client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "full_name": full_name, "preferred_lang": "fr"},
    )


def test_register_hashes_password_and_defaults_to_provider(client: TestClient, db_session: Session) -> None:
    """Register creates a provider with Argon2id hash, no plaintext leakage, and no-store headers."""
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": "Dev@Dalil.TN",
            "password": "StrongPassword123",
            "full_name": "Youssef",
            "role": "admin",  # Client must NOT be able to self-assign admin
        },
    )
    assert resp.status_code == 201
    assert resp.headers["cache-control"] == "no-store"
    assert resp.headers["pragma"] == "no-cache"
    assert "content-security-policy" in resp.headers

    data = resp.json()
    assert data["token_type"] == "bearer"
    assert data["expires_in"] == 900
    assert data["user"]["email"] == "dev@dalil.tn"
    assert data["user"]["role"] == "provider"
    assert "password_hash" not in data["user"]

    stored = db_session.scalar(select(User).where(User.email == "dev@dalil.tn"))
    assert stored is not None
    assert stored.password_hash is not None
    assert stored.password_hash.startswith("$argon2")
    assert stored.password_hash != "StrongPassword123"
    assert verify_password("StrongPassword123", stored.password_hash)

    # Duplicate email returns standard 409 JSON error
    dup = _register(client, "dev@dalil.tn")
    assert dup.status_code == 409
    assert dup.json()["error"]["code"] == "email_already_registered"


def test_weak_password_returns_consistent_validation_error(client: TestClient) -> None:
    """Pydantic 422 errors use Dalil's standard {error: {code, message, details}} structure."""
    resp = client.post(
        "/api/v1/auth/register",
        json={"email": "weak@dalil.tn", "password": "short"},
    )
    assert resp.status_code == 422
    payload = resp.json()
    assert payload["error"]["code"] == "validation_error"
    assert isinstance(payload["error"]["details"], list)


def test_wrong_password_and_unknown_email_return_401(client: TestClient) -> None:
    """Login rejects wrong passwords and unknown emails with uniform 401 JSON errors."""
    reg = _register(client, "sara@dalil.tn", "CorrectHorse99")
    assert reg.status_code == 201

    wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "sara@dalil.tn", "password": "WrongPassword99"},
    )
    assert wrong_pw.status_code == 401
    assert wrong_pw.headers["www-authenticate"] == "Bearer"
    assert wrong_pw.json()["error"]["code"] == "invalid_credentials"

    unknown = client.post(
        "/api/v1/auth/login",
        json={"email": "nobody@dalil.tn", "password": "WrongPassword99"},
    )
    assert unknown.status_code == 401
    assert unknown.json()["error"]["code"] == "invalid_credentials"


def test_expired_and_wrong_type_tokens_rejected(client: TestClient, db_session: Session) -> None:
    """Expired access tokens and refresh-as-access tokens are rejected with 401."""
    reg = _register(client, "tokenuser@dalil.tn")
    assert reg.status_code == 201
    tokens = reg.json()
    user_id = tokens["user"]["id"]

    expired_token, _ = create_access_token(
        user_id=user_id,
        role="provider",
        expires_delta=timedelta(seconds=-10),
    )
    expired_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert expired_resp.status_code == 401
    assert expired_resp.json()["error"]["code"] == "token_expired"

    # Refresh token must not be accepted as an access token
    wrong_type_resp = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['refresh_token']}"},
    )
    assert wrong_type_resp.status_code == 401
    assert wrong_type_resp.json()["error"]["code"] == "invalid_token_type"


def test_refresh_rotation_and_logout_revocation(client: TestClient) -> None:
    """Refresh rotates tokens and invalidates the previous refresh token; logout revokes all."""
    reg = _register(client, "rotate@dalil.tn")
    assert reg.status_code == 201
    first_refresh = reg.json()["refresh_token"]
    first_access = reg.json()["access_token"]

    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": first_refresh})
    assert refreshed.status_code == 200
    assert refreshed.headers["cache-control"] == "no-store"
    second_refresh = refreshed.json()["refresh_token"]
    assert second_refresh != first_refresh

    # Replaying old refresh token fails
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": first_refresh})
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "invalid_or_revoked_refresh_token"

    # Logout revokes second_refresh
    logout_resp = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {first_access}"},
    )
    assert logout_resp.status_code == 204

    after_logout = client.post("/api/v1/auth/refresh", json={"refresh_token": second_refresh})
    assert after_logout.status_code == 401


def test_admin_bootstrap_from_env_and_rbac_forbidden_actions(
    client: TestClient, db_session: Session
) -> None:
    """Admin is safely created from env vars; visitor and provider are forbidden from admin routes."""
    env_settings = Settings(
        DATABASE_URL="sqlite:///:memory:",
        ADMIN_EMAIL="admin@dalil.tn",
        ADMIN_PASSWORD="AdminSuperSecurePassword2027",
        ADMIN_FULL_NAME="Lead Admin",
    )
    created = ensure_admin_from_env(db_session, env_settings)
    assert created is True
    # Idempotent second call does not recreate
    assert ensure_admin_from_env(db_session, env_settings) is False

    # Weak admin password must raise ValueError
    with pytest.raises(ValueError):
        ensure_admin_from_env(
            db_session,
            Settings(ADMIN_EMAIL="weakadmin@dalil.tn", ADMIN_PASSWORD="short"),
        )

    # 1. Unauthenticated visitor -> 401
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/admin/users").status_code == 401

    # 2. Provider user -> 403 on admin endpoint
    prov_reg = _register(client, "prov@dalil.tn", "ProviderPass123")
    prov_token = prov_reg.json()["access_token"]
    prov_id = prov_reg.json()["user"]["id"]

    forbidden_prov = client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {prov_token}"},
    )
    assert forbidden_prov.status_code == 403
    assert forbidden_prov.json()["error"]["code"] == "insufficient_permissions"

    # 3. Admin signs in -> 200 on admin endpoint and can set role to visitor
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "admin@dalil.tn", "password": "AdminSuperSecurePassword2027"},
    )
    assert admin_login.status_code == 200
    admin_token = admin_login.json()["access_token"]

    list_resp = client.get(
        "/api/v1/admin/users",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert list_resp.status_code == 200
    assert list_resp.json()["total"] == 2

    demote_resp = client.patch(
        f"/api/v1/admin/users/{prov_id}/role",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"role": "visitor"},
    )
    assert demote_resp.status_code == 200
    assert demote_resp.json()["role"] == "visitor"

    # Re-login as visitor user -> forbidden on admin endpoint and provider-only dependency
    vis_login = client.post(
        "/api/v1/auth/login",
        json={"email": "prov@dalil.tn", "password": "ProviderPass123"},
    )
    vis_token = vis_login.json()["access_token"]
    assert (
        client.get(
            "/api/v1/admin/users",
            headers={"Authorization": f"Bearer {vis_token}"},
        ).status_code
        == 403
    )

    visitor_obj = db_session.scalar(select(User).where(User.email == "prov@dalil.tn"))
    provider_guard = require_roles("provider", "admin")
    with pytest.raises(AppError) as exc_info:
        provider_guard(current_user=visitor_obj)
    assert exc_info.value.status_code == 403

    # Admin cannot demote self
    admin_id = admin_login.json()["user"]["id"]
    self_demote = client.patch(
        f"/api/v1/admin/users/{admin_id}/role",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"role": "provider"},
    )
    assert self_demote.status_code == 400
    assert self_demote.json()["error"]["code"] == "cannot_demote_self"


def test_rate_limit_blocks_excessive_login_attempts(client: TestClient) -> None:
    """Exceeding RATE_LIMIT_AUTH_PER_MINUTE on /login returns 429 with Retry-After."""
    limit = get_settings().RATE_LIMIT_AUTH_PER_MINUTE
    for _ in range(limit):
        resp = client.post(
            "/api/v1/auth/login",
            json={"email": "ratelimit@dalil.tn", "password": "WrongPassword99"},
        )
        assert resp.status_code == 401

    blocked = client.post(
        "/api/v1/auth/login",
        json={"email": "ratelimit@dalil.tn", "password": "WrongPassword99"},
    )
    assert blocked.status_code == 429
    assert "retry-after" in blocked.headers
    assert blocked.json()["error"]["code"] == "rate_limit_exceeded"


def test_refuses_missing_default_or_example_jwt_secret_and_never_auto_promotes_admin(
    client: TestClient, db_session: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    """App refuses weak/missing/example secrets in any env and never auto-promotes existing users."""
    from app.main import app as fastapi_app

    for bad_secret in (
        "",
        "short",
        "dev_only_secret_change_before_production",
        "change_me_to_a_random_32_plus_char_secret",
        "example_key_that_looks_long_enough_but_is_placeholder",
    ):
        for env_name in ("development", "production", "test"):
            with pytest.raises(RuntimeError):
                Settings(
                    APP_ENV=env_name,
                    JWT_SECRET_KEY=bad_secret,
                    DATABASE_URL="sqlite:///:memory:",
                ).validate_security_settings()

    # PostgreSQL default/empty password is also refused
    with pytest.raises(RuntimeError):
        Settings(
            APP_ENV="development",
            JWT_SECRET_KEY="a_valid_non_default_random_secret_over_32_chars",
            DATABASE_URL="postgresql+psycopg://dalil:change_me_set_strong_db_password@db:5432/dalil",
        ).validate_security_settings()

    # Lifespan startup itself refuses missing/placeholder JWT_SECRET_KEY
    monkeypatch.setenv("JWT_SECRET_KEY", "change_me_to_a_random_32_plus_char_secret")
    get_settings.cache_clear()
    with pytest.raises(RuntimeError):
        with TestClient(fastapi_app):
            pass

    # Existing normal account must NEVER be automatically promoted to admin
    monkeypatch.setenv("JWT_SECRET_KEY", "pytest_only_non_production_random_key_9f8e7d6c5b4a3210")
    get_settings.cache_clear()
    _register(client, "existing-user@dalil.tn", "ExistingPass123")
    promoted = ensure_admin_from_env(
        db_session,
        Settings(
            DATABASE_URL="sqlite:///:memory:",
            JWT_SECRET_KEY="pytest_only_non_production_random_key_9f8e7d6c5b4a3210",
            ADMIN_EMAIL="existing-user@dalil.tn",
            ADMIN_PASSWORD="AdminSuperSecurePassword2027",
        ),
    )
    assert promoted is False
    existing_obj = db_session.scalar(select(User).where(User.email == "existing-user@dalil.tn"))
    assert existing_obj is not None
    assert existing_obj.role == "provider"


def test_null_bytes_rejected_in_url_and_json_body(client: TestClient) -> None:
    """Requests with null bytes in query strings or JSON payloads return 422 invalid_null_byte."""
    bad_query = client.get("/api/v1/apis?q=test%00drop")
    assert bad_query.status_code == 422
    assert bad_query.json()["error"]["code"] == "invalid_null_byte"

    bad_body = client.post(
        "/api/v1/auth/login",
        content=b'{"email":"user\\u0000@dalil.tn","password":"Password123"}',
        headers={"Content-Type": "application/json"},
    )
    assert bad_body.status_code == 422
    assert bad_body.json()["error"]["code"] == "invalid_null_byte"


def test_change_password_rotates_tokens_and_delete_account_cleans_up(
    client: TestClient,
) -> None:
    """Users can change password (rotating old refresh tokens) and delete their own account."""
    reg = _register(client, "selfservice@dalil.tn", "InitialPass123").json()
    access1 = reg["access_token"]
    refresh1 = reg["refresh_token"]

    # Wrong current password rejected
    bad_pw = client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {access1}"},
        json={"current_password": "WrongPassword99", "new_password": "UpdatedPass456"},
    )
    assert bad_pw.status_code == 401

    # Valid password change rotates tokens and revokes refresh1
    changed = client.post(
        "/api/v1/auth/change-password",
        headers={"Authorization": f"Bearer {access1}"},
        json={"current_password": "InitialPass123", "new_password": "UpdatedPass456"},
    )
    assert changed.status_code == 200
    access2 = changed.json()["access_token"]

    assert client.post("/api/v1/auth/refresh", json={"refresh_token": refresh1}).status_code == 401
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "selfservice@dalil.tn", "password": "UpdatedPass456"},
        ).status_code
        == 200
    )

    # Account deletion requires correct password for local user
    assert (
        client.request(
            "DELETE",
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {access2}"},
            json={"password": "WrongPassword99"},
        ).status_code
        == 401
    )
    assert (
        client.request(
            "DELETE",
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {access2}"},
            json={"password": "UpdatedPass456"},
        ).status_code
        == 204
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "selfservice@dalil.tn", "password": "UpdatedPass456"},
        ).status_code
        == 401
    )


def test_http_only_refresh_cookie_and_admin_user_status_suspension(
    client: TestClient, db_session: Session
) -> None:
    """Refresh sets/reads HttpOnly cookie and admin can suspend/reactivate accounts (never self)."""
    reg = _register(client, "cookie-user@dalil.tn", "CookiePass123")
    assert reg.status_code == 201
    assert "dalil_refresh_token" in reg.cookies

    # Cookie-based refresh works with empty JSON body
    refreshed = client.post("/api/v1/auth/refresh")
    assert refreshed.status_code == 200
    assert refreshed.json()["access_token"]

    ensure_admin_from_env(
        db_session,
        Settings(
            DATABASE_URL="sqlite:///:memory:",
            ADMIN_EMAIL="superadmin@dalil.tn",
            ADMIN_PASSWORD="AdminSuperSecurePassword2027",
        ),
    )
    admin_login = client.post(
        "/api/v1/auth/login",
        json={"email": "superadmin@dalil.tn", "password": "AdminSuperSecurePassword2027"},
    ).json()
    admin_tok = admin_login["access_token"]
    admin_id = admin_login["user"]["id"]
    target_id = reg.json()["user"]["id"]

    # Admin cannot suspend self
    assert (
        client.patch(
            f"/api/v1/admin/users/{admin_id}/status",
            headers={"Authorization": f"Bearer {admin_tok}"},
            json={"is_active": False},
        ).status_code
        == 400
    )

    # Suspending target blocks subsequent login
    suspended = client.patch(
        f"/api/v1/admin/users/{target_id}/status",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"is_active": False},
    )
    assert suspended.status_code == 200
    assert suspended.json()["is_active"] is False
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "cookie-user@dalil.tn", "password": "CookiePass123"},
        ).status_code
        == 403
    )

    # Re-activating restores login
    reactivated = client.patch(
        f"/api/v1/admin/users/{target_id}/status",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"is_active": True},
    )
    assert reactivated.status_code == 200
    assert reactivated.json()["is_active"] is True
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "cookie-user@dalil.tn", "password": "CookiePass123"},
        ).status_code
        == 200
    )


def test_email_verification_and_single_use_password_reset(
    client: TestClient,
) -> None:
    """Registration dispatches verification email; password reset is non-enumerating and single-use."""
    from app.services.mailer import set_test_mail_sink

    sent_emails: list[dict] = []
    set_test_mail_sink(sent_emails.append)
    try:
        reg = _register(client, "verify-me@dalil.tn", "TestPass1122")
        assert reg.status_code == 201
        body = reg.json()
        assert body["user"]["email_verified"] is False
        assert len(sent_emails) == 1
        assert sent_emails[0]["action_type"] == "email_verify"
        verify_token = sent_emails[0]["token"]

        confirmed = client.post(
            "/api/v1/auth/verify-email/confirm",
            json={"token": verify_token},
        )
        assert confirmed.status_code == 200
        assert confirmed.json()["email_verified"] is True

        # Replaying an already-used email verification token must be rejected
        replay_verify = client.post(
            "/api/v1/auth/verify-email/confirm",
            json={"token": verify_token},
        )
        assert replay_verify.status_code == 401

        # Resend endpoint stays 202 and doesn't leak token in response
        resend = client.post(
            "/api/v1/auth/verify-email/request",
            headers={"Authorization": f"Bearer {body['access_token']}"},
        )
        assert resend.status_code == 202

        # Unknown email reset request also returns 202 (non-enumerating)
        unknown_reset = client.post(
            "/api/v1/auth/password-reset/request",
            json={"email": "nobody@dalil.tn"},
        )
        assert unknown_reset.status_code == 202
        assert len(sent_emails) == 1

        # Real email triggers single-use reset token
        real_reset = client.post(
            "/api/v1/auth/password-reset/request",
            json={"email": "verify-me@dalil.tn"},
        )
        assert real_reset.status_code == 202
        assert len(sent_emails) == 2
        assert sent_emails[1]["action_type"] == "password_reset"
        reset_token = sent_emails[1]["token"]

        # Confirm reset updates password and rotates token_version
        done_reset = client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": reset_token, "new_password": "NewPass1122"},
        )
        assert done_reset.status_code == 200

        # Replay of same reset token must be rejected
        replay = client.post(
            "/api/v1/auth/password-reset/confirm",
            json={"token": reset_token, "new_password": "OtherPass1122"},
        )
        assert replay.status_code == 401

        # Old password fails; new password logs in
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "verify-me@dalil.tn", "password": "TestPass1122"},
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "verify-me@dalil.tn", "password": "NewPass1122"},
            ).status_code
            == 200
        )
    finally:
        set_test_mail_sink(None)


def test_cookie_refresh_csrf_origin_and_paginated_admin_users(
    client: TestClient, db_session: Session
) -> None:
    """Cookie-based refresh enforces allowed Origin, and admin users list supports pagination."""
    assert _register(client, "user-page-1@dalil.tn", "PagePass1122").status_code == 201
    assert _register(client, "user-page-2@dalil.tn", "PagePass1122").status_code == 201

    bad_origin = client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "https://evil-attacker.example"},
    )
    assert bad_origin.status_code == 403
    assert bad_origin.json()["error"]["code"] == "csrf_origin_mismatch"

    good_origin = client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:5173"},
    )
    assert good_origin.status_code == 200

    ensure_admin_from_env(
        db_session,
        Settings(
            DATABASE_URL="sqlite:///:memory:",
            ADMIN_EMAIL="pageradmin@dalil.tn",
            ADMIN_PASSWORD="AdminSuperSecurePassword2027",
        ),
    )
    admin_tok = client.post(
        "/api/v1/auth/login",
        json={"email": "pageradmin@dalil.tn", "password": "AdminSuperSecurePassword2027"},
    ).json()["access_token"]

    page2 = client.get(
        "/api/v1/admin/users?page=2&page_size=1",
        headers={"Authorization": f"Bearer {admin_tok}"},
    )
    assert page2.status_code == 200
    payload = page2.json()
    assert len(payload["items"]) == 1
    assert payload["total"] >= 3
    assert payload["page"] == 2
    assert payload["page_size"] == 1
    assert payload["total_pages"] >= 3
    assert "prev" in payload["_links"]


def test_sliding_window_rate_limiter_uses_redis_when_configured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """SlidingWindowRateLimiter enforces sliding window counts via Redis pipeline when active."""
    from app.core.errors import AppError
    from app.core.rate_limit import SlidingWindowRateLimiter

    class FakePipe:
        def __init__(self, store: dict[str, dict[str, int]]) -> None:
            self._store = store
            self._key = ""
            self._cutoff = 0
            self._member = ""
            self._score = 0

        def zremrangebyscore(self, key: str, _min: int, cutoff: int) -> None:
            self._key = key
            self._cutoff = cutoff

        def zcard(self, key: str) -> None:
            self._key = key

        def zadd(self, key: str, mapping: dict[str, int]) -> None:
            self._key = key
            self._member, self._score = next(iter(mapping.items()))

        def expire(self, _key: str, _ttl: int) -> None:
            pass

        def execute(self) -> list[int]:
            bucket = self._store.setdefault(self._key, {})
            stale = [m for m, s in bucket.items() if s <= self._cutoff]
            for m in stale:
                del bucket[m]
            count_before = len(bucket)
            bucket[self._member] = self._score
            return [len(stale), count_before, 1, 1]

    class FakeRedis:
        def __init__(self) -> None:
            self.store: dict[str, dict[str, int]] = {}

        def pipeline(self, transaction: bool = True) -> FakePipe:
            return FakePipe(self.store)

        def zrem(self, key: str, member: str) -> None:
            self.store.get(key, {}).pop(member, None)

    limiter = SlidingWindowRateLimiter()
    fake_redis = FakeRedis()
    monkeypatch.setattr(limiter, "_get_redis", lambda: fake_redis)

    assert limiter.check("login", "10.20.30.40", max_requests=2, window_seconds=60) == 1
    assert limiter.check("login", "10.20.30.40", max_requests=2, window_seconds=60) == 0
    with pytest.raises(AppError) as exc_info:
        limiter.check("login", "10.20.30.40", max_requests=2, window_seconds=60)
    assert exc_info.value.status_code == 429
    assert exc_info.value.code == "rate_limit_exceeded"


def test_cookie_samesite_none_production_csrf_and_verified_email_gate(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verify SameSite=None+Secure cookies, production CSRF header gate, verified-write gate, and scheduler lock."""
    from app.core.redis_client import try_acquire_distributed_lock
    from app.services.mailer import set_test_mail_sink

    sent: list[dict] = []
    set_test_mail_sink(sent.append)
    try:
        monkeypatch.setenv("APP_ENV", "production")
        monkeypatch.setenv("COOKIE_SAMESITE", "none")
        monkeypatch.setenv("REQUIRE_VERIFIED_EMAIL_FOR_WRITES", "true")
        get_settings.cache_clear()

        reg = _register(client, "prod-user@dalil.tn", "ProdPass1122")
        assert reg.status_code == 201
        set_cookie_hdr = reg.headers.get("set-cookie", "").lower()
        assert "samesite=none" in set_cookie_hdr
        assert "secure" in set_cookie_hdr

        access_tok = reg.json()["access_token"]
        # Unverified user blocked from write endpoints when REQUIRE_VERIFIED_EMAIL_FOR_WRITES=true
        blocked_write = client.post(
            "/api/v1/search-requests",
            headers={"Authorization": f"Bearer {access_tok}"},
            json={"query_text": "tunisia electricity api"},
        )
        assert blocked_write.status_code == 403
        assert blocked_write.json()["error"]["code"] == "email_verification_required"

        # Cookie-only refresh in production without Origin or X-Requested-With is blocked
        refresh_tok = reg.json()["refresh_token"]
        client.cookies.set("dalil_refresh_token", refresh_tok)
        csrf_blocked = client.post("/api/v1/auth/refresh")
        assert csrf_blocked.status_code == 403

        # With X-Requested-With custom header (CORS-preflighted), cookie refresh succeeds
        csrf_ok = client.post(
            "/api/v1/auth/refresh",
            headers={"X-Requested-With": "Dalil-SPA"},
        )
        assert csrf_ok.status_code == 200
        client.cookies.clear()

        # Confirming email verification unlocks writes
        assert len(sent) == 1
        assert (
            client.post(
                "/api/v1/auth/verify-email/confirm",
                json={"token": sent[0]["token"]},
            ).status_code
            == 200
        )
        allowed_write = client.post(
            "/api/v1/search-requests",
            headers={"Authorization": f"Bearer {access_tok}"},
            json={"query_text": "tunisia electricity api"},
        )
        assert allowed_write.status_code == 201

        # Distributed lock helper respects Redis NX return value
        class FakeLockRedis:
            def __init__(self) -> None:
                self.held: set[str] = set()

            def set(self, key: str, _val: str, nx: bool = False, ex: int = 0) -> bool:
                if nx and key in self.held:
                    return False
                self.held.add(key)
                return True

        fake_lock = FakeLockRedis()
        monkeypatch.setattr("app.core.redis_client.get_optional_redis_client", lambda: fake_lock)
        assert try_acquire_distributed_lock("dalil:scheduler:test", 30, "w1") is True
        assert try_acquire_distributed_lock("dalil:scheduler:test", 30, "w2") is False
    finally:
        set_test_mail_sink(None)
        get_settings.cache_clear()
