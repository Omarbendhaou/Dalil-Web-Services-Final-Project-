"""Admin-only endpoints for user and role management."""

import math
import uuid

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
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
    summary="List registered users with pagination (admin only)",
)
def list_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=50),
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Return paginated accounts without password hashes."""
    prefix = get_settings().API_V1_PREFIX
    base_stmt = select(User).order_by(User.created_at.desc())
    offset = (page - 1) * page_size
    rows = db.execute(
        base_stmt.add_columns(func.count().over().label("total_count"))
        .offset(offset)
        .limit(page_size)
    ).all()

    if rows:
        users = [row[0] for row in rows]
        total = int(rows[0].total_count or len(users))
    elif page > 1:
        users = []
        total = db.scalar(select(func.count()).select_from(User)) or 0
    else:
        users = []
        total = 0

    total_pages = max(1, math.ceil(total / page_size))
    items = []
    for user in users:
        entry = UserPublic.model_validate(user).model_dump(mode="json")
        entry["_links"] = {
            "role": f"{prefix}/admin/users/{user.id}/role",
            "status": f"{prefix}/admin/users/{user.id}/status",
        }
        items.append(entry)

    base_path = f"{prefix}/admin/users"
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "items": items,
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "_links": {
                "self": f"{base_path}?page={page}&page_size={page_size}",
                "first": f"{base_path}?page=1&page_size={page_size}",
                "last": f"{base_path}?page={total_pages}&page_size={page_size}",
                "next": f"{base_path}?page={page + 1}&page_size={page_size}"
                if page < total_pages
                else None,
                "prev": f"{base_path}?page={page - 1}&page_size={page_size}"
                if page > 1
                else None,
            },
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
