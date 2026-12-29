"""Password hashing (Argon2id) and short-lived JWT access/refresh tokens."""

from datetime import datetime, timedelta, timezone
from threading import Lock
from typing import Any
import uuid

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
import jwt
from jwt import ExpiredSignatureError, InvalidTokenError

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.redis_client import claim_single_use_jti

_password_hasher = PasswordHasher()
# Precomputed valid Argon2id hash used to keep login timing uniform on unknown emails.
_DUMMY_HASH = _password_hasher.hash("dalil-timing-normalization-dummy-secret")


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(plain_password: str, password_hash: str | None) -> bool:
    """Verify a plaintext password against a stored Argon2id hash."""
    if not password_hash:
        try:
            _password_hasher.verify(_DUMMY_HASH, plain_password)
        except (VerifyMismatchError, InvalidHashError):
            pass
        return False
    try:
        return _password_hasher.verify(password_hash, plain_password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def needs_password_rehash(password_hash: str) -> bool:
    """Return True if the stored Argon2id hash parameters are outdated."""
    return _password_hasher.check_needs_rehash(password_hash)


def create_access_token(
    user_id: uuid.UUID,
    role: str,
    expires_delta: timedelta | None = None,
) -> tuple[str, int]:
    """Create a short-lived signed JWT access token and return (token, expires_in_seconds)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    ttl = expires_delta if expires_delta is not None else timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    exp = now + ttl
    payload = {
        "sub": str(user_id),
        "role": role,
        "type": "access",
        "jti": str(uuid.uuid4()),
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm="HS256")
    return token, max(0, int(ttl.total_seconds()))


def create_refresh_token(
    user_id: uuid.UUID,
    token_version: int,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a signed JWT refresh token bound to the user's token_version."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    ttl = expires_delta if expires_delta is not None else timedelta(
        days=settings.REFRESH_TOKEN_EXPIRE_DAYS
    )
    exp = now + ttl
    payload = {
        "sub": str(user_id),
        "type": "refresh",
        "ver": token_version,
        "jti": str(uuid.uuid4()),
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int(exp.timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm="HS256")


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    """Decode and validate a JWT access or refresh token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=["HS256"],
            audience=settings.JWT_AUDIENCE,
            issuer=settings.JWT_ISSUER,
            options={"require": ["sub", "type", "exp", "iat", "iss", "aud"]},
        )
    except ExpiredSignatureError as exc:
        raise AppError(
            status_code=401,
            code="token_expired",
            message="Authentication token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except InvalidTokenError as exc:
        raise AppError(
            status_code=401,
            code="invalid_token",
            message="Authentication token is invalid.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if payload.get("type") != expected_type:
        raise AppError(
            status_code=401,
            code="invalid_token_type",
            message=f"Expected a {expected_type} token.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


def create_action_token(
    user_id: uuid.UUID,
    email: str,
    purpose: str,
    token_version: int,
    expires_delta: timedelta | None = None,
) -> str:
    """Create a short-lived signed single-use action token (email_verify or password_reset)."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    default_ttl = timedelta(hours=24) if purpose == "email_verify" else timedelta(minutes=15)
    ttl = expires_delta if expires_delta is not None else default_ttl
    payload = {
        "sub": str(user_id),
        "email": email,
        "type": purpose,
        "ver": token_version,
        "jti": str(uuid.uuid4()),
        "iss": settings.JWT_ISSUER,
        "aud": settings.JWT_AUDIENCE,
        "iat": int(now.timestamp()),
        "exp": int((now + ttl).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm="HS256")


class ActionTokenReplayStore:
    """Single-use JTI tracking for email verification and password reset tokens."""

    def __init__(self, max_jtis: int = 50_000) -> None:
        self._max_jtis = max_jtis
        self._consumed_jtis: dict[str, float] = {}
        self._lock = Lock()

    def claim(self, jti: str, exp_ts: float) -> bool:
        return claim_single_use_jti(
            redis_prefix="dalil:action:jti",
            jti=jti,
            exp_ts=exp_ts,
            local_store=self._consumed_jtis,
            lock=self._lock,
            max_entries=self._max_jtis,
        )

    def reset(self) -> None:
        with self._lock:
            self._consumed_jtis.clear()


action_token_store = ActionTokenReplayStore()


def decode_action_token(
    token: str, expected_purpose: str, *, consume: bool = False
) -> dict[str, Any]:
    """Decode (and optionally mark consumed) a single-use email_verify or password_reset token."""
    payload = decode_token(token, expected_type=expected_purpose)
    if consume:
        jti = str(payload.get("jti") or "")
        exp_ts = float(payload.get("exp") or 0)
        if not action_token_store.claim(jti, exp_ts):
            raise AppError(
                status_code=401,
                code="invalid_or_expired_token",
                message="Action token has already been used.",
            )
    return payload
