"""Admin-only endpoints for user and role management."""

import uuid

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import get_db
from app.models.tables import User
from app.schemas.auth import RoleUpdateRequest, UserPublic, UserStatusUpdateRequest

router = APIRouter(prefix="/admin", tags=["Admin"])


@router.get(
    "/users",
    summary="List registered users (admin only)",
)
def list_users(
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Return all registered accounts without password hashes."""
    prefix = get_settings().API_V1_PREFIX
    users = db.scalars(select(User).order_by(User.created_at.desc())).all()
    items = []
    for user in users:
        entry = UserPublic.model_validate(user).model_dump(mode="json")
        entry["_links"] = {
            "role": f"{prefix}/admin/users/{user.id}/role",
            "status": f"{prefix}/admin/users/{user.id}/status",
        }
        items.append(entry)
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "items": items,
            "total": len(items),
            "_links": {"self": f"{prefix}/admin/users"},
        },
    )


@router.patch(
    "/users/{user_id}/role",
    summary="Update a user's role (admin only)",
)
def update_user_role(
    user_id: uuid.UUID,
    payload: RoleUpdateRequest,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Change another user's role (visitor, provider, admin)."""
    target = db.get(User, user_id)
    if target is None:
        raise AppError(status_code=404, code="user_not_found", message="User not found.")
    if target.id == admin_user.id and payload.role != "admin":
        raise AppError(
            status_code=400,
            code="cannot_demote_self",
            message="Admins cannot demote their own active admin role.",
        )

    target.role = payload.role
    target.token_version += 1
    db.commit()
    db.refresh(target)
    prefix = get_settings().API_V1_PREFIX
    result = UserPublic.model_validate(target).model_dump(mode="json")
    result["_links"] = {
        "self": f"{prefix}/admin/users/{target.id}/role",
        "status": f"{prefix}/admin/users/{target.id}/status",
    }
    return JSONResponse(status_code=status.HTTP_200_OK, content=result)


@router.patch(
    "/users/{user_id}/status",
    summary="Activate or suspend a user account (admin only)",
)
def update_user_status(
    user_id: uuid.UUID,
    payload: UserStatusUpdateRequest,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Suspend or re-activate a non-self account and revoke tokens when suspended."""
    target = db.get(User, user_id)
    if target is None:
        raise AppError(status_code=404, code="user_not_found", message="User not found.")
    if target.id == admin_user.id and not payload.is_active:
        raise AppError(
            status_code=400,
            code="cannot_deactivate_self",
            message="Admins cannot suspend their own active account.",
        )

    target.is_active = payload.is_active
    if not payload.is_active:
        target.token_version += 1
    db.commit()
    db.refresh(target)
    prefix = get_settings().API_V1_PREFIX
    result = UserPublic.model_validate(target).model_dump(mode="json")
    result["_links"] = {
        "self": f"{prefix}/admin/users/{target.id}/status",
        "role": f"{prefix}/admin/users/{target.id}/role",
    }
    return JSONResponse(status_code=status.HTTP_200_OK, content=result)
