"""Tests for Step 11: Google & GitHub OAuth 2.0 / OIDC with Authorization Code + PKCE."""

import asyncio
import base64
from datetime import datetime, timedelta, timezone
import hashlib
import ipaddress
import json
from urllib.parse import parse_qs, urlparse

from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
import httpx
import jwt
from jwt.algorithms import RSAAlgorithm
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.tables import User
from app.services.oauth import complete_oauth_callback, oauth_state_store


def _public_resolver(_hostname: str, _port: int = 443):
    return [ipaddress.ip_address("93.184.216.34")]


def _generate_rsa_jwk() -> tuple[rsa.RSAPrivateKey, dict]:
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_jwk = json.loads(RSAAlgorithm.to_jwk(private_key.public_key()))
    public_jwk["kid"] = "test-google-kid-1"
    public_jwk["alg"] = "RS256"
    public_jwk["use"] = "sig"
    return private_key, {"keys": [public_jwk]}


def test_oauth_start_enforces_pkce_s256_redirect_allowlist_and_unconfigured_503(
    client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """OAuth /start refuses unconfigured providers, blocks bad redirects, and emits PKCE S256."""
    oauth_state_store.reset()
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "")
    get_settings.cache_clear()

    unconf = client.get(
        "/api/v1/auth/oauth/google/start",
        params={"redirect_uri": "http://localhost:5173/auth/callback/google"},
    )
    assert unconf.status_code == 503
    assert unconf.json()["error"]["code"] == "oauth_provider_not_configured"

    monkeypatch.setenv("GOOGLE_CLIENT_ID", "google-client-123")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "google-secret-xyz")
    get_settings.cache_clear()

    bad_redirect = client.get(
        "/api/v1/auth/oauth/google/start",
        params={"redirect_uri": "https://evil.example.com/steal"},
    )
    assert bad_redirect.status_code == 400
    assert bad_redirect.json()["error"]["code"] == "invalid_redirect_uri"

    ok = client.get(
        "/api/v1/auth/oauth/google/start",
        params={"redirect_uri": "http://localhost:5173/auth/callback/google"},
    )
    assert ok.status_code == 200
    data = ok.json()
    assert data["code_challenge_method"] == "S256"
    parsed_query = parse_qs(urlparse(data["authorization_url"]).query)
    assert parsed_query["response_type"] == ["code"]  # No implicit token grant
    assert parsed_query["code_challenge_method"] == ["S256"]
    assert parsed_query["state"] == [data["state"]]
    assert len(parsed_query["nonce"][0]) >= 16
    get_settings.cache_clear()


def test_google_oidc_pkce_callback_verifies_id_token_nonce_state_and_never_promotes_admin(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Google callback checks state, PKCE code_verifier, RS256 ID token, nonce, and role safety."""
    oauth_state_store.reset()
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "google-client-123")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "google-secret-xyz")
    get_settings.cache_clear()

    private_key, jwks = _generate_rsa_jwk()
    redirect_uri = "http://localhost:5173/auth/callback/google"

    # Start flow #1 to test bad nonce rejection
    start1 = client.get(
        "/api/v1/auth/oauth/google/start",
        params={"redirect_uri": redirect_uri},
    ).json()
    state1 = start1["state"]
    expected_challenge1 = parse_qs(urlparse(start1["authorization_url"]).query)["code_challenge"][0]

    now = datetime.now(timezone.utc)
    bad_nonce_id_token = jwt.encode(
        {
            "iss": "https://accounts.google.com",
            "aud": "google-client-123",
            "sub": "google-sub-1",
            "email": "developer@dalil.tn",
            "email_verified": True,
            "nonce": "wrong-nonce",
            "exp": int((now + timedelta(minutes=5)).timestamp()),
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "test-google-kid-1"},
    )

    def bad_nonce_transport(request: httpx.Request) -> httpx.Response:
        form = parse_qs(request.content.decode("utf-8"))
        verifier = form["code_verifier"][0]
        computed = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        assert computed == expected_challenge1
        return httpx.Response(200, json={"id_token": bad_nonce_id_token})

    with pytest.raises(Exception) as exc_info:
        asyncio.run(
            complete_oauth_callback(
                provider="google",
                code="auth-code-1",
                state=state1,
                redirect_uri=redirect_uri,
                db=db_session,
                resolver=_public_resolver,
                transport=httpx.MockTransport(bad_nonce_transport),
                jwks_override=jwks,
            )
        )
    assert getattr(exc_info.value, "code", None) == "invalid_oauth_nonce"

    # Replaying consumed state1 must be rejected
    with pytest.raises(Exception) as replay_exc:
        asyncio.run(
            complete_oauth_callback(
                provider="google",
                code="auth-code-1",
                state=state1,
                redirect_uri=redirect_uri,
                db=db_session,
                resolver=_public_resolver,
                transport=httpx.MockTransport(bad_nonce_transport),
                jwks_override=jwks,
            )
        )
    assert getattr(replay_exc.value, "code", None) == "invalid_or_expired_oauth_state"

    # Start flow #2 -> complete end-to-end via HTTP /callback
    start2 = client.get(
        "/api/v1/auth/oauth/google/start",
        params={"redirect_uri": redirect_uri},
    ).json()
    nonce2 = parse_qs(urlparse(start2["authorization_url"]).query)["nonce"][0]
    valid_id_token = jwt.encode(
        {
            "iss": "https://accounts.google.com",
            "aud": "google-client-123",
            "sub": "google-sub-42",
            "email": "amine@dalil.tn",
            "email_verified": True,
            "name": "Amine Dev",
            "nonce": nonce2,
            "exp": int((now + timedelta(minutes=5)).timestamp()),
        },
        private_key,
        algorithm="RS256",
        headers={"kid": "test-google-kid-1"},
    )

    async def fake_complete_google(**kwargs):
        return await complete_oauth_callback(
            **kwargs,
            resolver=_public_resolver,
            transport=httpx.MockTransport(lambda _r: httpx.Response(200, json={"id_token": valid_id_token})),
            jwks_override=jwks,
        )

    monkeypatch.setattr("app.api.v1.oauth.complete_oauth_callback", fake_complete_google)
    cb_resp = client.post(
        "/api/v1/auth/oauth/google/callback",
        json={"code": "valid-code-2", "state": start2["state"], "redirect_uri": redirect_uri},
    )
    assert cb_resp.status_code == 200
    body = cb_resp.json()
    assert body["access_token"]
    assert body["user"]["email"] == "amine@dalil.tn"
    assert body["user"]["role"] == "provider"
    assert body["user"]["oauth_provider"] == "google"
    get_settings.cache_clear()


def test_github_oauth_pkce_callback_verifies_email_and_creates_provider(
    client: TestClient,
    db_session: Session,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """GitHub PKCE callback verifies primary verified email and creates a provider account."""
    oauth_state_store.reset()
    monkeypatch.setenv("GITHUB_CLIENT_ID", "gh-client-123")
    monkeypatch.setenv("GITHUB_CLIENT_SECRET", "gh-secret-xyz")
    get_settings.cache_clear()

    redirect_uri = "http://localhost:5173/auth/callback/github"
    start = client.get(
        "/api/v1/auth/oauth/github/start",
        params={"redirect_uri": redirect_uri},
    ).json()

    def github_handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://github.com/login/oauth/access_token":
            form = parse_qs(request.content.decode("utf-8"))
            assert form["code_verifier"][0]
            return httpx.Response(200, json={"access_token": "gho_test_token"})
        if url == "https://api.github.com/user":
            return httpx.Response(200, json={"id": 98765, "login": "sarah-tn", "name": "Sarah TN"})
        if url == "https://api.github.com/user/emails":
            return httpx.Response(
                200,
                json=[
                    {"email": "unverified@dalil.tn", "primary": False, "verified": False},
                    {"email": "sarah@dalil.tn", "primary": True, "verified": True},
                ],
            )
        raise AssertionError(f"Unexpected URL: {url}")

    async def fake_complete_gh(**kwargs):
        return await complete_oauth_callback(
            **kwargs,
            resolver=_public_resolver,
            transport=httpx.MockTransport(github_handler),
        )

    monkeypatch.setattr("app.api.v1.oauth.complete_oauth_callback", fake_complete_gh)
    cb = client.post(
        "/api/v1/auth/oauth/github/callback",
        json={"code": "gh-code-1", "state": start["state"], "redirect_uri": redirect_uri},
    )
    assert cb.status_code == 200
    assert cb.json()["user"]["email"] == "sarah@dalil.tn"
    assert cb.json()["user"]["role"] == "provider"
    assert cb.json()["user"]["oauth_provider"] == "github"

    saved = db_session.scalar(select(User).where(User.email == "sarah@dalil.tn"))
    assert saved is not None
    assert saved.oauth_sub == "98765"
    assert saved.role == "provider"
    get_settings.cache_clear()


def test_signed_oauth_state_validates_across_worker_stores() -> None:
    """HMAC-signed OAuth state can be verified by a fresh worker instance store."""
    from app.services.oauth import OAuthStateStore

    worker_a = OAuthStateStore()
    worker_b = OAuthStateStore()
    state = worker_a.create(
        provider="google",
        code_verifier="verifier-abc-123",
        nonce="nonce-xyz-999",
        redirect_uri="http://localhost:5173/auth/callback/google",
    )
    parsed = worker_b.consume(state, "google")
    assert parsed.code_verifier == "verifier-abc-123"
    assert parsed.nonce == "nonce-xyz-999"
    assert parsed.redirect_uri == "http://localhost:5173/auth/callback/google"


def test_oauth_state_store_redis_nx_prevents_cross_worker_replay(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When Redis is configured, OAuthStateStore SET NX blocks replay across separate worker stores."""
    from app.core.errors import AppError
    from app.services.oauth import OAuthStateStore

    class FakeRedisNx:
        def __init__(self) -> None:
            self.seen: dict[str, str] = {}

        def set(self, key: str, value: str, nx: bool = False, ex: int = 0) -> bool:
            if nx and key in self.seen:
                return False
            self.seen[key] = value
            return True

    shared_redis = FakeRedisNx()
    worker_a = OAuthStateStore()
    worker_b = OAuthStateStore()
    monkeypatch.setattr(worker_a, "_get_redis", lambda: shared_redis)
    monkeypatch.setattr(worker_b, "_get_redis", lambda: shared_redis)

    state = worker_a.create(
        provider="github",
        code_verifier="verifier-redis-1",
        nonce="nonce-redis-1",
        redirect_uri="http://localhost:5173/auth/callback/github",
    )
    consumed = worker_b.consume(state, "github")
    assert consumed.code_verifier == "verifier-redis-1"

    with pytest.raises(AppError) as replay_exc:
        worker_a.consume(state, "github")
    assert replay_exc.value.code == "invalid_or_expired_oauth_state"
