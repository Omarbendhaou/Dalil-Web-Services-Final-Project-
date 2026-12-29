"""Authentication endpoints: register, login, refresh, logout, and profile."""

from urllib.parse import urlparse
import uuid

from fastapi import APIRouter, Depends, Request, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import rate_limit
from app.core.security import (
    create_access_token,
    create_action_token,
    create_refresh_token,
    decode_action_token,
    decode_token,
    hash_password,
    needs_password_rehash,
    verify_password,
)
from app.db.session import get_db
from app.models.tables import ApiEntry, Rating, Recipe, SearchRequest, User
from app.schemas.auth import (
    ChangePasswordRequest,
    DeleteAccountRequest,
    EmailTokenRequest,
    LoginRequest,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    ProfileUpdateRequest,
    RefreshRequest,
    RegisterRequest,
    UserPublic,
)
from app.services.mailer import send_auth_email

router = APIRouter(prefix="/auth", tags=["Authentication"])
_NO_STORE_HEADERS = {"Cache-Control": "no-store", "Pragma": "no-cache"}
_REFRESH_COOKIE_NAME = "dalil_refresh_token"


def _serialize_user(user: User) -> dict:
    prefix = get_settings().API_V1_PREFIX
    data = UserPublic.model_validate(user).model_dump(mode="json")
    data["_links"] = {
        "self": f"{prefix}/auth/me",
        "logout": f"{prefix}/auth/logout",
    }
    return data


def _cookie_security_flags(settings) -> tuple[bool, str]:
    samesite = settings.COOKIE_SAMESITE.lower()
    if samesite not in ("lax", "strict", "none"):
        samesite = "lax"
    secure = settings.APP_ENV.lower() == "production" or samesite == "none"
    return secure, samesite


def _build_token_json(user: User, status_code: int = status.HTTP_200_OK) -> JSONResponse:
    settings = get_settings()
    access_token, expires_in = create_access_token(user.id, user.role)
    refresh_token = create_refresh_token(user.id, user.token_version)
    prefix = settings.API_V1_PREFIX
    cookie_secure, cookie_samesite = _cookie_security_flags(settings)
    body = {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": expires_in,
        "user": _serialize_user(user),
        "_links": {
            "self": f"{prefix}/auth/me",
            "refresh": f"{prefix}/auth/refresh",
            "logout": f"{prefix}/auth/logout",
        },
    }
    resp = JSONResponse(status_code=status_code, content=body, headers=_NO_STORE_HEADERS)
    resp.set_cookie(
        key=_REFRESH_COOKIE_NAME,
        value=refresh_token,
        max_age=settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400,
        httponly=True,
        secure=cookie_secure,
        samesite=cookie_samesite,
        path=f"{prefix}/auth",
    )
    return resp


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    summary="Register a new developer/provider account",
    dependencies=[Depends(rate_limit("auth_register"))],
)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> JSONResponse:
    """Create a new email/password account with Argon2id hashing and role=provider."""
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise AppError(
            status_code=409,
            code="email_already_registered",
            message="An account with this email already exists.",
        )

    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name.strip() if payload.full_name else None,
        role="provider",
        oauth_provider="local",
        preferred_lang=payload.preferred_lang,
        email_verified=False,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    verify_token = create_action_token(
        user.id, user.email, "email_verify", user.token_version
    )
    send_auth_email(to_email=user.email, action_type="email_verify", token=verify_token)
    return _build_token_json(user, status_code=status.HTTP_201_CREATED)


@router.post(
    "/login",
    summary="Authenticate with email and password",
    dependencies=[Depends(rate_limit("auth_login"))],
)
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> JSONResponse:
    """Verify credentials and issue short-lived JWT access and refresh tokens."""
    user = db.scalar(select(User).where(User.email == payload.email))
    password_hash = user.password_hash if user is not None else None

    if not verify_password(payload.password, password_hash) or user is None:
        raise AppError(
            status_code=401,
            code="invalid_credentials",
            message="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        raise AppError(
            status_code=403,
            code="account_disabled",
            message="This user account is disabled.",
        )

    if user.password_hash and needs_password_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
        db.commit()
        db.refresh(user)

    return _build_token_json(user, status_code=status.HTTP_200_OK)


def _verify_cookie_csrf_origin(request: Request) -> None:
    """Block cross-site cookie refresh requests when Origin or Referer mismatches allowlist/host."""
    settings = get_settings()
    raw_origin = request.headers.get("origin") or ""
    if not raw_origin:
        raw_ref = request.headers.get("referer") or ""
        if raw_ref:
            parsed_ref = urlparse(raw_ref)
            if parsed_ref.scheme and parsed_ref.netloc:
                raw_origin = f"{parsed_ref.scheme}://{parsed_ref.netloc}"
    if not raw_origin:
        if (
            settings.APP_ENV.lower() == "production"
            and not (request.headers.get("x-requested-with") or "").strip()
        ):
            raise AppError(
                status_code=403,
                code="csrf_origin_mismatch",
                message="Cross-site refresh requires an allowed Origin or X-Requested-With header.",
            )
        return

    allowed = set(settings.cors_origins_list)
    host_hdr = (request.headers.get("host") or "").strip()
    if host_hdr:
        allowed.add(f"{request.url.scheme}://{host_hdr}")
        allowed.add(f"https://{host_hdr}")
        allowed.add(f"http://{host_hdr}")
    if raw_origin.rstrip("/") not in {o.rstrip("/") for o in allowed}:
        raise AppError(
            status_code=403,
            code="csrf_origin_mismatch",
            message="Cross-site refresh origin is not allowed.",
        )


@router.post(
    "/refresh",
    summary="Rotate refresh token and issue a fresh access token",
    dependencies=[Depends(rate_limit("auth_refresh"))],
)
def refresh_tokens(
    request: Request,
    payload: RefreshRequest | None = None,
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Validate and rotate the user's refresh token (body or HttpOnly cookie)."""
    using_cookie = not (payload is not None and payload.refresh_token)
    if using_cookie:
        _verify_cookie_csrf_origin(request)
    raw_token = (
        payload.refresh_token
        if payload is not None and payload.refresh_token
        else request.cookies.get(_REFRESH_COOKIE_NAME)
    )
    if not raw_token:
        raise AppError(
            status_code=401,
            code="invalid_token",
            message="Refresh token is missing.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    claims = decode_token(raw_token, expected_type="refresh")
    try:
        user_id = uuid.UUID(str(claims["sub"]))
        token_ver = int(claims.get("ver", -1))
    except (KeyError, TypeError, ValueError) as exc:
        raise AppError(
            status_code=401,
            code="invalid_token",
            message="Refresh token payload is malformed.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active or user.token_version != token_ver:
        raise AppError(
            status_code=401,
            code="invalid_or_revoked_refresh_token",
            message="Refresh token is invalid or has been revoked.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user.token_version += 1
    db.commit()
    db.refresh(user)
    return _build_token_json(user, status_code=status.HTTP_200_OK)


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Revoke active refresh tokens for the signed-in user",
)
def logout(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Increment token_version so any existing refresh tokens are rejected."""
    current_user.token_version += 1
    db.commit()
    settings = get_settings()
    cookie_secure, cookie_samesite = _cookie_security_flags(settings)
    resp = Response(status_code=status.HTTP_204_NO_CONTENT, headers=_NO_STORE_HEADERS)
    resp.delete_cookie(
        key=_REFRESH_COOKIE_NAME,
        path=f"{settings.API_V1_PREFIX}/auth",
        secure=cookie_secure,
        samesite=cookie_samesite,
    )
    return resp


@router.get("/me", summary="Get the authenticated user's profile")
def get_me(current_user: User = Depends(get_current_user)) -> JSONResponse:
    """Return the signed-in user's profile without sensitive fields."""
    return JSONResponse(status_code=status.HTTP_200_OK, content=_serialize_user(current_user))


@router.patch("/me", summary="Update the authenticated user's profile or language")
def update_me(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Update full_name and/or preferred_lang for the signed-in user."""
    if payload.full_name is not None:
        cleaned = payload.full_name.strip()
        current_user.full_name = cleaned or None
    if payload.preferred_lang is not None:
        current_user.preferred_lang = payload.preferred_lang

    db.commit()
    db.refresh(current_user)
    return JSONResponse(status_code=status.HTTP_200_OK, content=_serialize_user(current_user))


@router.post(
    "/change-password",
    summary="Change password for a local email/password account and rotate tokens",
)
def change_password(
    payload: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Verify current password, store new Argon2id hash, and rotate token_version."""
    if current_user.oauth_provider != "local" or not current_user.password_hash:
        raise AppError(
            status_code=400,
            code="oauth_account_password_unsupported",
            message="Password changes apply only to local email/password accounts.",
        )

    if not verify_password(payload.current_password, current_user.password_hash):
        raise AppError(
            status_code=401,
            code="invalid_credentials",
            message="Current password is incorrect.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    current_user.password_hash = hash_password(payload.new_password)
    current_user.token_version += 1
    db.commit()
    db.refresh(current_user)
    return _build_token_json(current_user, status_code=status.HTTP_200_OK)


@router.delete(
    "/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete the authenticated user's account and personal submissions",
)
def delete_me(
    payload: DeleteAccountRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> Response:
    """Remove the signed-in account (verifying password for local accounts) and recalculate ratings."""
    if current_user.oauth_provider == "local" and current_user.password_hash:
        supplied = payload.password if payload is not None else None
        if not supplied or not verify_password(supplied, current_user.password_hash):
            raise AppError(
                status_code=401,
                code="invalid_credentials",
                message="Please provide your current password to confirm account deletion.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    affected_api_ids = [
        row[0]
        for row in db.execute(
            select(Rating.api_id).where(Rating.user_id == current_user.id)
        ).all()
    ]
    db.query(Recipe).filter(Recipe.user_id == current_user.id).update(
        {Recipe.user_id: None}, synchronize_session=False
    )
    db.query(SearchRequest).filter(SearchRequest.user_id == current_user.id).update(
        {SearchRequest.user_id: None}, synchronize_session=False
    )
    for owned_api in db.scalars(select(ApiEntry).where(ApiEntry.owner_id == current_user.id)).all():
        db.delete(owned_api)
    for user_rating in db.scalars(select(Rating).where(Rating.user_id == current_user.id)).all():
        db.delete(user_rating)
    db.flush()

    for api_id in affected_api_ids:
        target_api = db.get(ApiEntry, api_id)
        if target_api is not None:
            avg_score = db.scalar(select(func.avg(Rating.score)).where(Rating.api_id == api_id))
            target_api.avg_rating = round(float(avg_score), 2) if avg_score is not None else None

    db.delete(current_user)
    db.commit()
    settings = get_settings()
    cookie_secure, cookie_samesite = _cookie_security_flags(settings)
    resp = Response(status_code=status.HTTP_204_NO_CONTENT, headers=_NO_STORE_HEADERS)
    resp.delete_cookie(
        key=_REFRESH_COOKIE_NAME,
        path=f"{settings.API_V1_PREFIX}/auth",
        secure=cookie_secure,
        samesite=cookie_samesite,
    )
    return resp


@router.post(
    "/verify-email/request",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Send or resend email verification link for signed-in account",
    dependencies=[Depends(rate_limit("auth_email", max_requests=5))],
)
def request_email_verification(
    current_user: User = Depends(get_current_user),
) -> JSONResponse:
    """Queue a fresh 24h email verification token if not yet verified."""
    if not current_user.email_verified:
        token = create_action_token(
            current_user.id,
            current_user.email,
            "email_verify",
            current_user.token_version,
        )
        send_auth_email(
            to_email=current_user.email,
            action_type="email_verify",
            token=token,
        )
    return JSONResponse(
        status_code=status.HTTP_202_ACCEPTED,
        content={"message": "Verification instructions sent if email was unverified."},
    )


@router.post(
    "/verify-email/confirm",
    summary="Confirm email verification using a signed action token",
)
def confirm_email_verification(
    payload: EmailTokenRequest,
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Mark a user's email_verified=True after validating the signed email_verify token."""
    claims = decode_action_token(
        payload.token, expected_purpose="email_verify", consume=True
    )
    try:
        user_id = uuid.UUID(str(claims["sub"]))
        token_email = str(claims.get("email") or "")
    except (KeyError, TypeError, ValueError) as exc:
        raise AppError(status_code=401, code="invalid_token", message="Malformed token.") from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active or user.email != token_email:
        raise AppError(
            status_code=401,
            code="invalid_or_expired_token",
            message="Verification token is invalid or expired.",
        )

    user.email_verified = True
    db.commit()
    db.refresh(user)
    return JSONResponse(status_code=status.HTTP_200_OK, content=_serialize_user(user))


@router.post(
    "/password-reset/request",
    status_code=status.HTTP_202_ACCEPTED,
    summary="Request a single-use password reset link (non-enumerating)",
    dependencies=[Depends(rate_limit("auth_password_reset", max_requests=5))],
)
def request_password_reset(
    payload: PasswordResetRequest,
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Always return 202 Accepted; send reset token only if active local account exists."""
    user = db.scalar(select(User).where(User.email == payload.email))
    if user is not None and user.is_active and user.oauth_provider == "local":
        token = create_action_token(
            user.id, user.email, "password_reset", user.token_version
        )
        send_auth_email(
            to_email=user.email,
            action_type="password_reset",
            token=token,
        )
    return JSONResponse(
        status_code=status.HTTP_202_ACCEPTED,
        content={"message": "If an account exists for that email, a reset link has been queued."},
    )


@router.post(
    "/password-reset/confirm",
    summary="Complete password reset using a single-use reset token",
)
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Verify reset token, set Argon2id password, and increment token_version to prevent replay."""
    claims = decode_action_token(
        payload.token, expected_purpose="password_reset", consume=True
    )
    try:
        user_id = uuid.UUID(str(claims["sub"]))
        token_ver = int(claims.get("ver", -1))
    except (KeyError, TypeError, ValueError) as exc:
        raise AppError(status_code=401, code="invalid_token", message="Malformed token.") from exc

    user = db.get(User, user_id)
    if (
        user is None
        or not user.is_active
        or user.oauth_provider != "local"
        or user.token_version != token_ver
    ):
        raise AppError(
            status_code=401,
            code="invalid_or_expired_token",
            message="Password reset token is invalid, expired, or already used.",
        )

    user.password_hash = hash_password(payload.new_password)
    user.token_version += 1
    db.commit()
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={"message": "Password has been reset. You may now sign in."},
        headers=_NO_STORE_HEADERS,
    )
