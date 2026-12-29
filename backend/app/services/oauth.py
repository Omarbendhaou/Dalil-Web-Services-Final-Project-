"""OAuth 2.0 & OIDC (Google & GitHub) using Authorization Code + PKCE (RFC 6749, RFC 7636, RFC 9700)."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import hashlib
import json
import logging
import secrets
from threading import Lock
import time
from typing import Literal
from urllib.parse import urlencode
import uuid

import httpx
import jwt
from jwt.algorithms import RSAAlgorithm
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.ssrf import ResolverFn, _build_pinned_transport, default_resolve_host_ips, is_public_ip
from app.models.tables import User

OAuthProvider = Literal["google", "github"]

GOOGLE_AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
GOOGLE_TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
GOOGLE_JWKS_ENDPOINT = "https://www.googleapis.com/oauth2/v3/certs"
GOOGLE_ISSUERS = ("https://accounts.google.com", "accounts.google.com")

GITHUB_AUTH_ENDPOINT = "https://github.com/login/oauth/authorize"
GITHUB_TOKEN_ENDPOINT = "https://github.com/login/oauth/access_token"
GITHUB_USER_ENDPOINT = "https://api.github.com/user"
GITHUB_EMAILS_ENDPOINT = "https://api.github.com/user/emails"


@dataclass
class PendingOAuthState:
    provider: OAuthProvider
    code_verifier: str
    nonce: str
    redirect_uri: str
    expires_at: float


class OAuthStateStore:
    """HMAC-signed stateless OAuth state with single-use replay protection.

    Signing state with JWT_SECRET_KEY allows multi-worker/restarted backends to
    validate PKCE state/verifier/nonce without shared memory, while _consumed_jtis
    stops same-worker replays within the state TTL.
    """

    def __init__(self, ttl_seconds: float = 600.0, max_jtis: int = 50_000) -> None:
        self._ttl = ttl_seconds
        self._max_jtis = max_jtis
        self._consumed_jtis: dict[str, float] = {}
        self._lock = Lock()
        self._redis_url: str | None = None
        self._redis_client = None

    def _get_redis(self):
        url = get_settings().REDIS_URL.strip()
        if not url:
            return None
        if self._redis_client is not None and self._redis_url == url:
            return self._redis_client
        try:
            import redis

            self._redis_client = redis.Redis.from_url(
                url, decode_responses=True, socket_timeout=1.5
            )
            self._redis_url = url
            return self._redis_client
        except Exception as exc:
            logging.getLogger(__name__).warning("Redis JTI store unavailable: %s", exc)
            return None

    def _purge_expired_locked(self, now_ts: float) -> None:
        expired = [k for k, exp_ts in self._consumed_jtis.items() if exp_ts <= now_ts]
        for k in expired:
            del self._consumed_jtis[k]
        while len(self._consumed_jtis) >= self._max_jtis:
            oldest_key = next(iter(self._consumed_jtis))
            del self._consumed_jtis[oldest_key]

    def create(
        self,
        *,
        provider: OAuthProvider,
        code_verifier: str,
        nonce: str,
        redirect_uri: str,
    ) -> str:
        settings = get_settings()
        now_dt = datetime.now(timezone.utc)
        exp_dt = now_dt + timedelta(seconds=self._ttl)
        jti = str(uuid.uuid4())
        payload = {
            "type": "oauth_state",
            "jti": jti,
            "iss": settings.JWT_ISSUER,
            "aud": settings.JWT_AUDIENCE,
            "iat": int(now_dt.timestamp()),
            "exp": int(exp_dt.timestamp()),
            "provider": provider,
            "code_verifier": code_verifier,
            "nonce": nonce,
            "redirect_uri": redirect_uri,
        }
        return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm="HS256")

    def consume(self, state: str, provider: OAuthProvider) -> PendingOAuthState:
        settings = get_settings()
        try:
            payload = jwt.decode(
                state,
                settings.JWT_SECRET_KEY,
                algorithms=["HS256"],
                audience=settings.JWT_AUDIENCE,
                issuer=settings.JWT_ISSUER,
                options={"require": ["type", "jti", "exp", "iat", "iss", "aud"]},
            )
        except jwt.InvalidTokenError as exc:
            raise AppError(
                status_code=400,
                code="invalid_or_expired_oauth_state",
                message="OAuth state parameter is invalid, expired, or already used.",
            ) from exc

        if payload.get("type") != "oauth_state":
            raise AppError(
                status_code=400,
                code="invalid_or_expired_oauth_state",
                message="OAuth state parameter is invalid, expired, or already used.",
            )

        state_provider = str(payload.get("provider") or "")
        if state_provider != provider:
            raise AppError(
                status_code=400,
                code="oauth_provider_mismatch",
                message="OAuth state does not match the requested provider.",
            )

        jti = str(payload.get("jti") or "")
        exp_ts = float(payload.get("exp") or 0)
        now_ts = time.time()
        ttl_remaining = max(1, int(exp_ts - now_ts))
        redis_client = self._get_redis()
        if redis_client is not None and jti:
            try:
                inserted = redis_client.set(
                    f"dalil:oauth:jti:{jti}", "1", nx=True, ex=ttl_remaining
                )
                if not inserted:
                    raise AppError(
                        status_code=400,
                        code="invalid_or_expired_oauth_state",
                        message="OAuth state parameter is invalid, expired, or already used.",
                    )
                return PendingOAuthState(
                    provider=provider,
                    code_verifier=str(payload.get("code_verifier") or ""),
                    nonce=str(payload.get("nonce") or ""),
                    redirect_uri=str(payload.get("redirect_uri") or ""),
                    expires_at=exp_ts,
                )
            except AppError:
                raise
            except Exception as exc:
                logging.getLogger(__name__).warning(
                    "Redis OAuth replay check failed; falling back to local memory: %s", exc
                )

        with self._lock:
            self._purge_expired_locked(now_ts)
            if not jti or jti in self._consumed_jtis:
                raise AppError(
                    status_code=400,
                    code="invalid_or_expired_oauth_state",
                    message="OAuth state parameter is invalid, expired, or already used.",
                )
            self._consumed_jtis[jti] = exp_ts

        return PendingOAuthState(
            provider=provider,
            code_verifier=str(payload.get("code_verifier") or ""),
            nonce=str(payload.get("nonce") or ""),
            redirect_uri=str(payload.get("redirect_uri") or ""),
            expires_at=exp_ts,
        )

    def reset(self) -> None:
        with self._lock:
            self._consumed_jtis.clear()


oauth_state_store = OAuthStateStore()


def generate_pkce_pair() -> tuple[str, str]:
    """Generate RFC 7636 code_verifier and S256 code_challenge."""
    code_verifier = secrets.token_urlsafe(64)
    digest = hashlib.sha256(code_verifier.encode("ascii")).digest()
    code_challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return code_verifier, code_challenge


def _provider_credentials(provider: OAuthProvider) -> tuple[str, str]:
    settings = get_settings()
    if provider == "google":
        cid = settings.GOOGLE_CLIENT_ID.strip()
        csec = settings.GOOGLE_CLIENT_SECRET.strip()
    else:
        cid = settings.GITHUB_CLIENT_ID.strip()
        csec = settings.GITHUB_CLIENT_SECRET.strip()

    if not cid or not csec:
        raise AppError(
            status_code=503,
            code="oauth_provider_not_configured",
            message=f"{provider.title()} OAuth sign-in is not configured on this server.",
        )
    return cid, csec


def validate_exact_redirect_uri(redirect_uri: str) -> str:
    """Enforce exact redirect URI match against allowlist (prevent open redirects)."""
    settings = get_settings()
    cleaned = redirect_uri.strip()
    if cleaned not in settings.oauth_allowed_redirect_uris_list:
        raise AppError(
            status_code=400,
            code="invalid_redirect_uri",
            message="Redirect URI is not in the configured OAuth allowlist.",
        )
    return cleaned


def start_oauth_flow(provider: OAuthProvider, redirect_uri: str) -> dict:
    """Create PKCE challenge, single-use state, nonce, and authorization URL."""
    client_id, _ = _provider_credentials(provider)
    exact_redirect = validate_exact_redirect_uri(redirect_uri)
    code_verifier, code_challenge = generate_pkce_pair()
    nonce = secrets.token_urlsafe(32)
    state = oauth_state_store.create(
        provider=provider,
        code_verifier=code_verifier,
        nonce=nonce,
        redirect_uri=exact_redirect,
    )

    if provider == "google":
        params = {
            "client_id": client_id,
            "redirect_uri": exact_redirect,
            "response_type": "code",
            "scope": "openid email profile",
            "state": state,
            "nonce": nonce,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        auth_url = f"{GOOGLE_AUTH_ENDPOINT}?{urlencode(params)}"
    else:
        params = {
            "client_id": client_id,
            "redirect_uri": exact_redirect,
            "scope": "read:user user:email",
            "state": state,
            "code_challenge": code_challenge,
            "code_challenge_method": "S256",
        }
        auth_url = f"{GITHUB_AUTH_ENDPOINT}?{urlencode(params)}"

    return {
        "provider": provider,
        "authorization_url": auth_url,
        "state": state,
        "code_challenge_method": "S256",
    }


async def _pinned_oauth_request(
    method: str,
    url: str,
    *,
    headers: dict[str, str] | None = None,
    data: dict[str, str] | None = None,
    resolver: ResolverFn | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> httpx.Response:
    from urllib.parse import urlparse

    hostname = (urlparse(url).hostname or "").lower()
    resolve_fn = resolver or default_resolve_host_ips
    ips = resolve_fn(hostname, 443)
    if not ips or any(not is_public_ip(ip) for ip in ips):
        raise AppError(
            status_code=502,
            code="oauth_upstream_blocked",
            message="OAuth provider endpoint resolved to a non-public IP address.",
        )
    active_transport = transport or _build_pinned_transport(hostname, ips[0])
    async with httpx.AsyncClient(
        timeout=10.0,
        follow_redirects=False,
        transport=active_transport,
    ) as client:
        return await client.request(method.upper(), url, headers=headers, data=data)


async def _verify_google_id_token(
    *,
    id_token: str,
    client_id: str,
    expected_nonce: str,
    resolver: ResolverFn | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    jwks_override: dict | None = None,
) -> tuple[str, str, str | None]:
    if jwks_override is not None:
        jwks = jwks_override
    else:
        jwks_resp = await _pinned_oauth_request(
            "GET",
            GOOGLE_JWKS_ENDPOINT,
            resolver=resolver,
            transport=transport,
        )
        if jwks_resp.status_code != 200:
            raise AppError(
                status_code=502,
                code="oauth_jwks_unavailable",
                message="Could not fetch Google OIDC public signing keys.",
            )
        jwks = jwks_resp.json()

    try:
        unverified_header = jwt.get_unverified_header(id_token)
        kid = unverified_header.get("kid")
        matching_key = next(
            (k for k in (jwks.get("keys") or []) if not kid or k.get("kid") == kid),
            None,
        )
        if matching_key is None:
            raise ValueError("No matching JWK key found for ID token.")
        public_key = RSAAlgorithm.from_jwk(json.dumps(matching_key))
        claims = jwt.decode(
            id_token,
            key=public_key,  # type: ignore[arg-type]
            algorithms=["RS256"],
            audience=client_id,
            options={"require": ["exp", "sub", "iss", "aud"]},
        )
    except (jwt.PyJWTError, ValueError, KeyError, TypeError) as exc:
        raise AppError(
            status_code=401,
            code="invalid_id_token",
            message="Google ID token signature or claims failed verification.",
        ) from exc

    if claims.get("iss") not in GOOGLE_ISSUERS:
        raise AppError(
            status_code=401,
            code="invalid_id_token",
            message="Google ID token issuer is invalid.",
        )
    if claims.get("nonce") != expected_nonce:
        raise AppError(
            status_code=401,
            code="invalid_oauth_nonce",
            message="Google ID token nonce mismatch.",
        )
    email = str(claims.get("email") or "").strip().lower()
    if not email or not claims.get("email_verified"):
        raise AppError(
            status_code=401,
            code="unverified_oauth_email",
            message="Google account must have a verified email address.",
        )
    sub = str(claims["sub"])
    name = str(claims.get("name") or "").strip() or None
    return sub, email, name


async def _exchange_github_code(
    *,
    code: str,
    client_id: str,
    client_secret: str,
    redirect_uri: str,
    code_verifier: str,
    resolver: ResolverFn | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
) -> tuple[str, str, str | None]:
    token_resp = await _pinned_oauth_request(
        "POST",
        GITHUB_TOKEN_ENDPOINT,
        headers={"Accept": "application/json"},
        data={
            "client_id": client_id,
            "client_secret": client_secret,
            "code": code,
            "redirect_uri": redirect_uri,
            "code_verifier": code_verifier,
        },
        resolver=resolver,
        transport=transport,
    )
    if token_resp.status_code != 200:
        raise AppError(
            status_code=401,
            code="oauth_token_exchange_failed",
            message="Failed to exchange GitHub authorization code.",
        )
    access_token = str((token_resp.json() or {}).get("access_token") or "").strip()
    if not access_token:
        raise AppError(
            status_code=401,
            code="oauth_token_exchange_failed",
            message="GitHub did not return an access token.",
        )

    gh_headers = {
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/vnd.github+json",
        "User-Agent": "Dalil-OAuth/0.1",
    }
    user_resp = await _pinned_oauth_request(
        "GET",
        GITHUB_USER_ENDPOINT,
        headers=gh_headers,
        resolver=resolver,
        transport=transport,
    )
    emails_resp = await _pinned_oauth_request(
        "GET",
        GITHUB_EMAILS_ENDPOINT,
        headers=gh_headers,
        resolver=resolver,
        transport=transport,
    )
    if user_resp.status_code != 200 or emails_resp.status_code != 200:
        raise AppError(
            status_code=401,
            code="oauth_userinfo_failed",
            message="Could not retrieve verified profile from GitHub.",
        )

    gh_user = user_resp.json()
    gh_emails = emails_resp.json()
    primary_verified = next(
        (
            e
            for e in (gh_emails if isinstance(gh_emails, list) else [])
            if isinstance(e, dict) and e.get("verified") and e.get("primary")
        ),
        None,
    )
    if primary_verified is None:
        primary_verified = next(
            (
                e
                for e in (gh_emails if isinstance(gh_emails, list) else [])
                if isinstance(e, dict) and e.get("verified")
            ),
            None,
        )
    if not primary_verified or not primary_verified.get("email"):
        raise AppError(
            status_code=401,
            code="unverified_oauth_email",
            message="GitHub account must have a verified email address.",
        )

    sub = str(gh_user["id"])
    email = str(primary_verified["email"]).strip().lower()
    name = str(gh_user.get("name") or gh_user.get("login") or "").strip() or None
    return sub, email, name


def _upsert_oauth_user(
    db: Session,
    *,
    provider: OAuthProvider,
    oauth_sub: str,
    email: str,
    full_name: str | None,
) -> User:
    user = db.scalar(
        select(User).where(User.oauth_provider == provider, User.oauth_sub == oauth_sub)
    )
    if user is None:
        user = db.scalar(select(User).where(User.email == email))
        if user is not None:
            if not user.is_active:
                raise AppError(
                    status_code=403,
                    code="account_disabled",
                    message="This user account is disabled.",
                )
            # Never auto-promote an existing account to admin; preserve its role cleanly
            if user.oauth_provider == "local" and user.oauth_sub is None:
                user.oauth_provider = provider
                user.oauth_sub = oauth_sub
            user.email_verified = True
            if not user.full_name and full_name:
                user.full_name = full_name
            db.commit()
            db.refresh(user)
            return user

        user = User(
            email=email,
            password_hash=None,
            full_name=full_name,
            role="provider",
            oauth_provider=provider,
            oauth_sub=oauth_sub,
            preferred_lang="en",
            email_verified=True,
            is_active=True,
        )
        db.add(user)
        db.commit()
        db.refresh(user)
        return user

    if not user.is_active:
        raise AppError(
            status_code=403,
            code="account_disabled",
            message="This user account is disabled.",
        )
    return user


async def complete_oauth_callback(
    *,
    provider: OAuthProvider,
    code: str,
    state: str,
    redirect_uri: str,
    db: Session,
    resolver: ResolverFn | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    jwks_override: dict | None = None,
) -> User:
    """Verify state, exchange PKCE code, validate identity/ID token, and return User."""
    client_id, client_secret = _provider_credentials(provider)
    pending = oauth_state_store.consume(state, provider)
    exact_redirect = validate_exact_redirect_uri(redirect_uri)
    if exact_redirect != pending.redirect_uri:
        raise AppError(
            status_code=400,
            code="redirect_uri_mismatch",
            message="Callback redirect URI does not match initial authorization request.",
        )

    if provider == "google":
        token_resp = await _pinned_oauth_request(
            "POST",
            GOOGLE_TOKEN_ENDPOINT,
            headers={"Accept": "application/json"},
            data={
                "grant_type": "authorization_code",
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "redirect_uri": exact_redirect,
                "code_verifier": pending.code_verifier,
            },
            resolver=resolver,
            transport=transport,
        )
        if token_resp.status_code != 200:
            raise AppError(
                status_code=401,
                code="oauth_token_exchange_failed",
                message="Failed to exchange Google authorization code.",
            )
        id_token = str((token_resp.json() or {}).get("id_token") or "").strip()
        if not id_token:
            raise AppError(
                status_code=401,
                code="missing_id_token",
                message="Google token response did not include an OIDC ID token.",
            )
        sub, email, name = await _verify_google_id_token(
            id_token=id_token,
            client_id=client_id,
            expected_nonce=pending.nonce,
            resolver=resolver,
            transport=transport,
            jwks_override=jwks_override,
        )
    else:
        sub, email, name = await _exchange_github_code(
            code=code,
            client_id=client_id,
            client_secret=client_secret,
            redirect_uri=exact_redirect,
            code_verifier=pending.code_verifier,
            resolver=resolver,
            transport=transport,
        )

    return _upsert_oauth_user(
        db,
        provider=provider,
        oauth_sub=sub,
        email=email,
        full_name=name,
    )
