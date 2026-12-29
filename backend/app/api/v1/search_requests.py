"""Missing-API demand board endpoints (/api/v1/search-requests)."""

import math
import uuid

from fastapi import APIRouter, Depends, Query, status
from fastapi.responses import JSONResponse
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_optional, require_roles
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import rate_limit
from app.db.session import get_db
from app.models.tables import ApiEntry, SearchRequest, User
from app.schemas.search_requests import (
    SearchRequestAdminUpdate,
    SearchRequestCreate,
    SearchRequestPublic,
)

router = APIRouter(tags=["Missing-API Board"])


def _serialize_search_request(
    item: SearchRequest,
    *,
    current_user: User | None = None,
    fulfilled_apis: dict[uuid.UUID, ApiEntry] | None = None,
) -> dict:
    prefix = get_settings().API_V1_PREFIX
    voter_ids = [str(v) for v in (item.voter_ids or [])]
    fulfilled = (fulfilled_apis or {}).get(item.fulfilled_api_id) if item.fulfilled_api_id else None
    payload = SearchRequestPublic(
        id=item.id,
        query_text=item.query_text,
        votes=item.votes,
        status=item.status,  # type: ignore[arg-type]
        fulfilled_api_id=item.fulfilled_api_id,
        fulfilled_api_slug=fulfilled.slug if fulfilled else None,
        fulfilled_api_name=fulfilled.name if fulfilled else None,
        user_has_voted=bool(current_user and str(current_user.id) in voter_ids),
        created_at=item.created_at,
        _links={
            "self": f"{prefix}/search-requests",
            "vote": f"{prefix}/search-requests/{item.id}/votes",
            "collection": f"{prefix}/search-requests",
        },
    )
    return payload.model_dump(mode="json", by_alias=True)


@router.get("/search-requests", summary="List missing-API requests ranked by demand votes")
def list_search_requests(
    status_filter: str = Query(default="open", alias="status", pattern="^(open|fulfilled|all)$"),
    q: str | None = Query(default=None, max_length=120),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    current_user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """List community missing-API requests sorted by vote count descending."""
    stmt = select(SearchRequest).order_by(
        desc(SearchRequest.votes), desc(SearchRequest.created_at)
    )
    if status_filter != "all":
        stmt = stmt.where(SearchRequest.status == status_filter)

    rows = db.scalars(stmt).all()
    if q and q.strip():
        q_lower = q.strip().lower()
        rows = [r for r in rows if q_lower in r.query_text.lower()]

    total = len(rows)
    total_pages = max(1, math.ceil(total / page_size))
    offset = (page - 1) * page_size
    page_items = rows[offset : offset + page_size]

    fulfilled_ids = [r.fulfilled_api_id for r in page_items if r.fulfilled_api_id is not None]
    fulfilled_map: dict[uuid.UUID, ApiEntry] = {}
    if fulfilled_ids:
        for api in db.scalars(select(ApiEntry).where(ApiEntry.id.in_(fulfilled_ids))).all():
            fulfilled_map[api.id] = api

    prefix = get_settings().API_V1_PREFIX
    base_path = f"{prefix}/search-requests"
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "items": [
                _serialize_search_request(
                    r, current_user=current_user, fulfilled_apis=fulfilled_map
                )
                for r in page_items
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "_links": {
                "self": f"{base_path}?status={status_filter}&page={page}&page_size={page_size}",
                "next": (
                    f"{base_path}?status={status_filter}&page={page + 1}&page_size={page_size}"
                    if page < total_pages
                    else None
                ),
                "prev": (
                    f"{base_path}?status={status_filter}&page={page - 1}&page_size={page_size}"
                    if page > 1
                    else None
                ),
            },
        },
    )


@router.post(
    "/search-requests",
    status_code=status.HTTP_201_CREATED,
    summary="Log a zero-result search or submit a missing-API request",
    dependencies=[Depends(rate_limit("search_requests", max_requests=20))],
)
def create_or_bump_search_request(
    payload: SearchRequestCreate,
    current_user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Create a missing-API entry or increment demand if normalized query already exists."""
    normalized = payload.query_text
    existing = db.scalar(
        select(SearchRequest).where(func.lower(SearchRequest.query_text) == normalized.lower())
    )
    if existing is not None:
        voter_ids = [str(v) for v in (existing.voter_ids or [])]
        if current_user is not None:
            uid = str(current_user.id)
            if uid not in voter_ids:
                voter_ids.append(uid)
                existing.voter_ids = voter_ids
                existing.votes += 1
        else:
            existing.votes += 1
        db.commit()
        db.refresh(existing)
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=_serialize_search_request(existing, current_user=current_user),
        )

    voter_ids = [str(current_user.id)] if current_user is not None else []
    item = SearchRequest(
        user_id=current_user.id if current_user is not None else None,
        query_text=normalized,
        votes=1,
        voter_ids=voter_ids,
        status="open",
    )
    db.add(item)
    db.commit()
    db.refresh(item)
    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content=_serialize_search_request(item, current_user=current_user),
    )


@router.post(
    "/search-requests/{request_id}/votes",
    status_code=status.HTTP_201_CREATED,
    summary="Upvote an open missing-API request (1 vote per signed-in user)",
    dependencies=[Depends(rate_limit("search_request_votes", max_requests=20))],
)
def vote_search_request(
    request_id: uuid.UUID,
    current_user: User = Depends(require_roles("provider", "admin")),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Add one vote from the signed-in user to a missing-API request."""
    item = db.get(SearchRequest, request_id)
    if item is None:
        raise AppError(
            status_code=404,
            code="search_request_not_found",
            message="Missing-API request not found.",
        )

    uid = str(current_user.id)
    voter_ids = [str(v) for v in (item.voter_ids or [])]
    if uid in voter_ids:
        raise AppError(
            status_code=409,
            code="already_voted",
            message="You have already upvoted this missing-API request.",
        )

    voter_ids.append(uid)
    item.voter_ids = voter_ids
    item.votes += 1
    db.commit()
    db.refresh(item)
    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content=_serialize_search_request(item, current_user=current_user),
    )


@router.patch(
    "/search-requests/{request_id}",
    summary="Mark a missing-API request as open or fulfilled (admin only)",
)
def moderate_search_request(
    request_id: uuid.UUID,
    payload: SearchRequestAdminUpdate,
    admin_user: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Admin action marking a missing-API request fulfilled (optionally linked to an API)."""
    item = db.get(SearchRequest, request_id)
    if item is None:
        raise AppError(
            status_code=404,
            code="search_request_not_found",
            message="Missing-API request not found.",
        )

    fulfilled_map: dict[uuid.UUID, ApiEntry] = {}
    if payload.fulfilled_api_slug:
        api = db.scalar(select(ApiEntry).where(ApiEntry.slug == payload.fulfilled_api_slug.strip()))
        if api is None:
            raise AppError(
                status_code=404,
                code="api_not_found",
                message="Specified fulfilled API slug was not found.",
            )
        item.fulfilled_api_id = api.id
        fulfilled_map[api.id] = api
    elif payload.status == "open":
        item.fulfilled_api_id = None

    item.status = payload.status
    db.commit()
    db.refresh(item)
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=_serialize_search_request(
            item, current_user=admin_user, fulfilled_apis=fulfilled_map
        ),
    )
