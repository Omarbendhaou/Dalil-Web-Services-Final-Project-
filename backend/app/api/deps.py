"""Shared FastAPI dependencies for authentication and role-based access control."""

from collections.abc import Callable
import uuid

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import AppError
from app.core.security import decode_token
from app.db.session import get_db
from app.models.tables import User

_bearer_scheme = HTTPBearer(auto_error=False)


def _resolve_user_from_credentials(
    credentials: HTTPAuthorizationCredentials | None,
    db: Session,
) -> User | None:
    """Validate Bearer JWT if provided; return None only when no header was sent."""
    if credentials is None:
        return None
    if credentials.scheme.lower() != "bearer" or not credentials.credentials:
        raise AppError(
            status_code=401,
            code="invalid_authorization_header",
            message="Authorization header must use Bearer scheme.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    payload = decode_token(credentials.credentials, expected_type="access")
    try:
        user_id = uuid.UUID(str(payload["sub"]))
    except (KeyError, ValueError) as exc:
        raise AppError(
            status_code=401,
            code="invalid_token_subject",
            message="Token subject is malformed.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AppError(
            status_code=401,
            code="inactive_or_unknown_user",
            message="User account does not exist or is inactive.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def get_current_user_optional(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User | None:
    """Return authenticated User or None for unauthenticated visitor requests."""
    return _resolve_user_from_credentials(credentials, db)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Require a valid authenticated user (returns 401 for unauthenticated visitors)."""
    user = _resolve_user_from_credentials(credentials, db)
    if user is None:
        raise AppError(
            status_code=401,
            code="authentication_required",
            message="Authentication credentials were not provided.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_roles(
    *allowed_roles: str, require_verified_email: bool = False
) -> Callable:
    """Dependency enforcing role membership and optional email verification on writes."""

    def dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise AppError(
                status_code=403,
                code="insufficient_permissions",
                message="You do not have permission to perform this action.",
                details={"required_roles": list(allowed_roles), "current_role": current_user.role},
            )
        if (
            require_verified_email
            and get_settings().REQUIRE_VERIFIED_EMAIL_FOR_WRITES
            and not current_user.email_verified
        ):
            raise AppError(
                status_code=403,
                code="email_verification_required",
                message="Please verify your email address before performing this action.",
            )
        return current_user

    return dependency
