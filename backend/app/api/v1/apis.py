"""API catalog listing, search/filter/sort/pagination, publishing, ratings, and moderation."""

from collections.abc import Sequence
import math
import re
from urllib.parse import urlencode, urlparse
import uuid

from fastapi import APIRouter, Depends, Query, Response, status
from fastapi.responses import JSONResponse
from sqlalchemy import Text, asc, cast, desc, func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_optional, require_roles
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import rate_limit
from app.core.ssrf import validate_public_https_url
from app.db.session import get_db
from app.models.tables import ApiEntry, Check, Rating, User
from app.schemas.apis import (
    ALLOWED_AUTH_METHODS,
    ALLOWED_CATEGORIES,
    ALLOWED_DEFINITION_FORMATS,
    ALLOWED_ENVIRONMENTS,
    ALLOWED_LANGUAGES,
    ALLOWED_PLATFORMS,
    ApiCreateRequest,
    ApiModerationRequest,
    ApiPublic,
    ApiUpdateRequest,
    CheckPublic,
    RatingCreateRequest,
    RatingPublic,
)
from app.services.auth_passport import build_auth_passport
from app.services.proof import (
    build_check_window,
    compute_check_window,
    fetch_github_activity,
    run_http_proof_check,
)
from app.services.rest_doctor import build_not_analyzed_report, run_rest_doctor_check

router = APIRouter(tags=["APIs"])


def _slugify(name: str, db: Session) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "api"
    candidate = base[:140]
    suffix = 2
    while db.scalar(select(ApiEntry.id).where(ApiEntry.slug == candidate)) is not None:
        candidate = f"{base[:135]}-{suffix}"
        suffix += 1
    return candidate


def _empty_api_stats() -> dict:
    return {
        "rating_count": 0,
        "avg_rating": None,
        "check_count": 0,
        "latest_result_kind": None,
        "time_window": None,
    }


def _load_api_stats(api_ids: Sequence[uuid.UUID], db: Session) -> dict[uuid.UUID, dict]:
    """Batch-load rating and check summary stats for APIs in constant O(1) SQL queries."""
    unique_ids = list(dict.fromkeys(api_ids))
    if not unique_ids:
        return {}

    stats: dict[uuid.UUID, dict] = {api_id: _empty_api_stats() for api_id in unique_ids}

    rating_rows = db.execute(
        select(
            Rating.api_id,
            func.count(Rating.id).label("rating_count"),
            func.avg(Rating.score).label("avg_rating"),
        )
        .where(Rating.api_id.in_(unique_ids))
        .group_by(Rating.api_id)
    ).all()
    for row in rating_rows:
        count = int(row.rating_count or 0)
        stats[row.api_id]["rating_count"] = count
        stats[row.api_id]["avg_rating"] = (
            round(float(row.avg_rating), 2) if count > 0 and row.avg_rating is not None else None
        )

    check_agg_rows = db.execute(
        select(
            Check.api_id,
            func.count(Check.id).label("check_count"),
            func.min(Check.checked_at).label("first_checked_at"),
            func.max(Check.checked_at).label("last_checked_at"),
        )
        .where(Check.api_id.in_(unique_ids))
        .group_by(Check.api_id)
    ).all()
    for row in check_agg_rows:
        count = int(row.check_count or 0)
        stats[row.api_id]["check_count"] = count
        if count > 0 and row.first_checked_at is not None and row.last_checked_at is not None:
            stats[row.api_id]["time_window"] = build_check_window(
                row.first_checked_at, row.last_checked_at
            )

    ranked_checks = (
        select(
            Check.api_id.label("api_id"),
            Check.result_kind.label("result_kind"),
            func.row_number()
            .over(
                partition_by=Check.api_id,
                order_by=(desc(Check.checked_at), desc(Check.id)),
            )
            .label("rn"),
        )
        .where(Check.api_id.in_(unique_ids))
        .subquery()
    )
    latest_rows = db.execute(
        select(ranked_checks.c.api_id, ranked_checks.c.result_kind).where(ranked_checks.c.rn == 1)
    ).all()
    for row in latest_rows:
        stats[row.api_id]["latest_result_kind"] = row.result_kind

    return stats


def _serialize_api(api: ApiEntry, *, stats: dict | None = None) -> dict:
    prefix = get_settings().API_V1_PREFIX
    data = ApiPublic.model_validate(api).model_dump(mode="json", by_alias=True)
    if not data.get("auth_passport") or "sample_code" not in data["auth_passport"]:
        data["auth_passport"] = build_auth_passport(
            auth_method=api.auth_method,
            definition_url=api.definition_url,
            base_url=api.base_url,
            definition_format=api.definition_format,
            existing=api.auth_passport or {},
        )
    if not data.get("rest_doctor_report"):
        reason = (
            "OpenAPI specification ready for static REST Doctor check (click Run REST Doctor)."
            if api.definition_format == "openapi"
            else f"Not scored: definition format is '{api.definition_format}', not a machine-readable OpenAPI/Swagger document."
        )
        data["rest_doctor_report"] = build_not_analyzed_report(reason)
    effective_stats = stats if stats is not None else _empty_api_stats()
    data["rating_count"] = effective_stats["rating_count"]
    data["avg_rating"] = effective_stats["avg_rating"]
    data["check_count"] = effective_stats["check_count"]
    data["latest_result_kind"] = effective_stats["latest_result_kind"]
    data["time_window"] = effective_stats["time_window"]
    data["_links"] = {
        "self": f"{prefix}/apis/{api.slug}",
        "collection": f"{prefix}/apis",
        "checks": f"{prefix}/apis/{api.slug}/checks",
        "rest_doctor": f"{prefix}/apis/{api.slug}/rest-doctor",
        "ratings": f"{prefix}/apis/{api.slug}/ratings",
        "moderation": f"{prefix}/apis/{api.slug}/moderation",
    }
    return data


def _serialize_rating(rating: Rating, slug: str) -> dict:
    prefix = get_settings().API_V1_PREFIX
    data = RatingPublic.model_validate(rating).model_dump(mode="json", by_alias=True)
    data["_links"] = {
        "self": f"{prefix}/apis/{slug}/ratings",
        "api": f"{prefix}/apis/{slug}",
    }
    return data


def _serialize_check(check: Check, slug: str) -> dict:
    prefix = get_settings().API_V1_PREFIX
    data = CheckPublic.model_validate(check).model_dump(mode="json", by_alias=True)
    data["_links"] = {
        "self": f"{prefix}/apis/{slug}/checks",
        "api": f"{prefix}/apis/{slug}",
    }
    return data


def _derive_base_url(definition_url: str) -> str:
    parsed = urlparse(definition_url)
    return f"{parsed.scheme}://{parsed.netloc}"


def _require_api_by_slug(slug: str, db: Session) -> ApiEntry:
    api = db.scalar(select(ApiEntry).where(ApiEntry.slug == slug))
    if api is None:
        raise AppError(status_code=404, code="api_not_found", message="API not found.")
    return api


def _ensure_owner_or_admin(api: ApiEntry, user: User) -> None:
    if user.role == "admin":
        return
    if api.owner_id != user.id:
        raise AppError(
            status_code=403,
            code="not_api_owner",
            message="Only the API owner or an admin can modify this API.",
        )


def _page_url(base_path: str, params: dict[str, object], page: int) -> str:
    merged = {k: v for k, v in params.items() if v is not None and v != ""}
    merged["page"] = page
    return f"{base_path}?{urlencode(merged)}"


@router.get("/meta/filters", summary="Available dropdown taxonomies, catalog tags, and supported languages")
def get_filter_metadata(db: Session = Depends(get_db)) -> JSONResponse:
    """Return allowed categories, formats, platforms, environments, auth methods, tags, and languages."""
    prefix = get_settings().API_V1_PREFIX
    approved_tag_lists = db.scalars(
        select(ApiEntry.tags).where(ApiEntry.status == "approved")
    ).all()
    unique_tags = sorted(
        {str(t).strip().lower() for tag_list in approved_tag_lists for t in (tag_list or []) if str(t).strip()}
    )
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "categories": list(ALLOWED_CATEGORIES),
            "definition_formats": list(ALLOWED_DEFINITION_FORMATS),
            "platforms": list(ALLOWED_PLATFORMS),
            "environments": list(ALLOWED_ENVIRONMENTS),
            "auth_methods": list(ALLOWED_AUTH_METHODS),
            "tags": unique_tags,
            "languages": list(ALLOWED_LANGUAGES),
            "_links": {"self": f"{prefix}/meta/filters", "apis": f"{prefix}/apis"},
        },
    )


@router.get("/apis", summary="List and search Tunisian APIs with filters, sorting, and pagination")
def list_apis(
    q: str | None = Query(default=None, max_length=200),
    category: str | None = Query(default=None, max_length=80),
    platform: str | None = Query(default=None, max_length=40),
    environment: str | None = Query(default=None, max_length=20),
    definition_format: str | None = Query(default=None, max_length=30),
    tag: str | None = Query(default=None, max_length=100),
    tags: str | None = Query(default=None, max_length=200),
    auth_method: str | None = Query(default=None, max_length=20),
    is_official: bool | None = Query(default=None),
    verified_only: bool = Query(default=False),
    mine: bool = Query(default=False),
    status_filter: str | None = Query(default=None, alias="status"),
    sort: str = Query(
        default="newest", pattern="^(name|newest|rating|reliability|rest_doctor)$"
    ),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    current_user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Browse approved catalog APIs (admins may inspect all; signed-in owners may pass mine=true)."""
    stmt = select(ApiEntry)

    if mine:
        if current_user is None:
            raise AppError(
                status_code=401,
                code="authentication_required",
                message="Sign in to view your submitted APIs.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        stmt = stmt.where(ApiEntry.owner_id == current_user.id)
        if status_filter is not None and status_filter != "all":
            if status_filter not in ("pending", "approved", "rejected"):
                raise AppError(
                    status_code=422,
                    code="invalid_status_filter",
                    message="status must be pending, approved, rejected, or all.",
                )
            stmt = stmt.where(ApiEntry.status == status_filter)
    elif status_filter is not None and status_filter != "approved":
        if current_user is None or current_user.role != "admin":
            raise AppError(
                status_code=403,
                code="insufficient_permissions",
                message="Only admins can filter non-approved APIs.",
            )
        if status_filter != "all":
            if status_filter not in ("pending", "approved", "rejected"):
                raise AppError(
                    status_code=422,
                    code="invalid_status_filter",
                    message="status must be pending, approved, rejected, or all.",
                )
            stmt = stmt.where(ApiEntry.status == status_filter)
    else:
        stmt = stmt.where(ApiEntry.status == "approved")

    if category:
        stmt = stmt.where(ApiEntry.category == category.strip())
    if platform:
        stmt = stmt.where(ApiEntry.platform == platform.strip())
    if environment:
        stmt = stmt.where(ApiEntry.environment == environment.strip())
    if definition_format:
        stmt = stmt.where(ApiEntry.definition_format == definition_format.strip())
    if auth_method:
        stmt = stmt.where(ApiEntry.auth_method == auth_method.strip())
    if is_official is not None:
        stmt = stmt.where(ApiEntry.is_official == is_official)
    if verified_only:
        stmt = stmt.where(ApiEntry.is_verified_source.is_(True))

    requested_tags: list[str] = []
    for raw_tag_group in (tag, tags):
        if raw_tag_group:
            for item in raw_tag_group.split(","):
                cleaned = item.strip().lower()
                if cleaned and cleaned not in requested_tags:
                    requested_tags.append(cleaned)

    query_text = q.strip().lower() if q else ""
    tags_text_col = func.lower(cast(ApiEntry.tags, Text))

    for req_tag in requested_tags:
        stmt = stmt.where(tags_text_col.contains(f'"{req_tag}"', autoescape=True))

    if query_text:
        stmt = stmt.where(
            or_(
                func.lower(ApiEntry.name).contains(query_text, autoescape=True),
                func.lower(ApiEntry.description).contains(query_text, autoescape=True),
                func.lower(ApiEntry.category).contains(query_text, autoescape=True),
                tags_text_col.contains(query_text, autoescape=True),
            )
        )

    count_base_stmt = stmt
    offset = (page - 1) * page_size

    if sort == "name":
        stmt = stmt.order_by(asc(func.lower(ApiEntry.name)))
    elif sort == "rating":
        stmt = stmt.order_by(
            desc(ApiEntry.avg_rating).nulls_last(),
            desc(ApiEntry.is_verified_source),
            desc(ApiEntry.created_at),
        )
    elif sort == "reliability":
        stmt = stmt.order_by(
            desc(ApiEntry.uptime_pct).nulls_last(),
            asc(ApiEntry.avg_latency_ms).nulls_last(),
            desc(ApiEntry.is_verified_source),
            desc(ApiEntry.created_at),
        )
    elif sort == "rest_doctor":
        stmt = stmt.order_by(
            desc(ApiEntry.rest_doctor_report["score"].as_integer()).nulls_last(),
            desc(ApiEntry.is_verified_source),
            desc(ApiEntry.created_at),
        )
    else:
        stmt = stmt.order_by(desc(ApiEntry.is_verified_source), desc(ApiEntry.created_at))

    paged_stmt = stmt.add_columns(func.count().over().label("total_count")).offset(offset).limit(page_size)
    rows = db.execute(paged_stmt).all()
    if rows:
        page_items = [row[0] for row in rows]
        total = int(rows[0].total_count or len(page_items))
    elif page > 1:
        page_items = []
        total = db.scalar(select(func.count()).select_from(count_base_stmt.subquery())) or 0
    else:
        page_items = []
        total = 0

    total_pages = max(1, math.ceil(total / page_size))
    stats_by_api = _load_api_stats([api.id for api in page_items], db)

    prefix = get_settings().API_V1_PREFIX
    base_path = f"{prefix}/apis"
    query_params: dict[str, object] = {
        "q": q,
        "category": category,
        "platform": platform,
        "environment": environment,
        "definition_format": definition_format,
        "tags": ",".join(requested_tags) if requested_tags else None,
        "auth_method": auth_method,
        "is_official": is_official,
        "verified_only": "true" if verified_only else None,
        "sort": sort,
        "page_size": page_size,
    }
    if mine:
        query_params["mine"] = "true"
    if status_filter:
        query_params["status"] = status_filter

    links: dict[str, str | None] = {
        "self": _page_url(base_path, query_params, page),
        "first": _page_url(base_path, query_params, 1),
        "last": _page_url(base_path, query_params, total_pages),
        "next": _page_url(base_path, query_params, page + 1) if page < total_pages else None,
        "prev": _page_url(base_path, query_params, page - 1) if page > 1 else None,
    }

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "items": [
                _serialize_api(api, stats=stats_by_api.get(api.id)) for api in page_items
            ],
            "total": total,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "_links": links,
        },
    )


@router.post(
    "/apis",
    status_code=status.HTTP_201_CREATED,
    summary="Publish a new API (pending admin approval)",
    dependencies=[Depends(rate_limit("api_publish", max_requests=10))],
)
def publish_api(
    payload: ApiCreateRequest,
    current_user: User = Depends(require_roles("provider", "admin", require_verified_email=True)),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Submit a Tunisian API to Dalil with SSRF-validated HTTPS URLs and pending status."""
    safe_def_url, _, _, _ = validate_public_https_url(
        payload.definition_url, field_name="definition_url"
    )
    safe_logo_url: str | None = None
    if payload.logo_url and payload.logo_url.strip():
        safe_logo_url, _, _, _ = validate_public_https_url(
            payload.logo_url, field_name="logo_url"
        )

    raw_base_url = payload.base_url.strip() if payload.base_url else _derive_base_url(safe_def_url)
    safe_base_url, _, _, _ = validate_public_https_url(raw_base_url, field_name="base_url")

    initial_rest_doctor = build_not_analyzed_report(
        "OpenAPI specification ready for static REST Doctor check (click Run REST Doctor)."
        if payload.definition_format == "openapi"
        else f"Not scored: definition format is '{payload.definition_format}', not a machine-readable OpenAPI/Swagger document."
    )

    entry = ApiEntry(
        owner_id=current_user.id,
        name=payload.name,
        slug=_slugify(payload.name, db),
        description=payload.description,
        base_url=safe_base_url,
        definition_url=safe_def_url,
        definition_format=payload.definition_format,
        is_official=payload.is_official,
        logo_url=safe_logo_url,
        category=payload.category,
        platform=payload.platform,
        environment=payload.environment,
        tags=payload.tags,
        auth_method=payload.auth_method,
        auth_passport=build_auth_passport(
            auth_method=payload.auth_method,
            definition_url=safe_def_url,
            base_url=safe_base_url,
            definition_format=payload.definition_format,
        ),
        rest_doctor_report=initial_rest_doctor,
        status="pending",
        is_verified_source=False,
        source_reference=safe_def_url,
        github_repo=payload.github_repo,
        github_activity={},
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return JSONResponse(status_code=status.HTTP_201_CREATED, content=_serialize_api(entry))


@router.get("/apis/{slug}", summary="Get details for a specific API")
def get_api_detail(
    slug: str,
    current_user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Return an approved API to anyone, or pending/rejected APIs only to owner or admin."""
    api = _require_api_by_slug(slug, db)
    if api.status != "approved":
        if current_user is None or (current_user.role != "admin" and api.owner_id != current_user.id):
            raise AppError(
                status_code=403,
                code="api_not_approved",
                message="This API submission is pending moderation and is not publicly visible.",
            )
    stats_by_api = _load_api_stats([api.id], db)
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=_serialize_api(api, stats=stats_by_api.get(api.id)),
    )


@router.patch("/apis/{slug}", summary="Edit an API (owner or admin only)")
def update_api(
    slug: str,
    payload: ApiUpdateRequest,
    current_user: User = Depends(require_roles("provider", "admin")),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Update API metadata; any non-admin owner edit returns the API to pending."""
    api = _require_api_by_slug(slug, db)
    _ensure_owner_or_admin(api, current_user)

    if payload.definition_url is not None:
        safe_def_url, _, _, _ = validate_public_https_url(
            payload.definition_url, field_name="definition_url"
        )
        api.definition_url = safe_def_url

    if payload.base_url is not None:
        safe_base_url, _, _, _ = validate_public_https_url(
            payload.base_url, field_name="base_url"
        )
        api.base_url = safe_base_url

    if payload.logo_url is not None:
        if payload.logo_url.strip():
            safe_logo_url, _, _, _ = validate_public_https_url(
                payload.logo_url, field_name="logo_url"
            )
            api.logo_url = safe_logo_url
        else:
            api.logo_url = None

    if payload.name is not None:
        api.name = payload.name
    if payload.definition_format is not None:
        api.definition_format = payload.definition_format
    if payload.is_official is not None:
        api.is_official = payload.is_official
    if payload.category is not None:
        api.category = payload.category
    if payload.tags is not None:
        api.tags = payload.tags
    if payload.description is not None:
        api.description = payload.description
    if payload.platform is not None:
        api.platform = payload.platform
    if payload.environment is not None:
        api.environment = payload.environment
    if payload.auth_method is not None:
        api.auth_method = payload.auth_method
    if payload.github_repo is not None:
        api.github_repo = payload.github_repo
        api.github_activity = {}

    if any(
        f in payload.model_fields_set
        for f in ("auth_method", "definition_url", "base_url", "definition_format")
    ):
        api.auth_passport = build_auth_passport(
            auth_method=api.auth_method,
            definition_url=api.definition_url,
            base_url=api.base_url,
            definition_format=api.definition_format,
            existing=api.auth_passport if "auth_method" not in payload.model_fields_set else None,
        )

    if any(
        f in payload.model_fields_set
        for f in ("definition_url", "base_url", "definition_format")
    ):
        api.rest_doctor_report = build_not_analyzed_report(
            "OpenAPI specification ready for static REST Doctor check (click Run REST Doctor)."
            if api.definition_format == "openapi"
            else f"Not scored: definition format is '{api.definition_format}', not a machine-readable OpenAPI/Swagger document."
        )

    if payload.model_fields_set and current_user.role != "admin":
        api.status = "pending"

    db.commit()
    db.refresh(api)
    stats_by_api = _load_api_stats([api.id], db)
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=_serialize_api(api, stats=stats_by_api.get(api.id)),
    )


@router.delete(
    "/apis/{slug}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete an API (owner or admin only)",
)
def delete_api(
    slug: str,
    current_user: User = Depends(require_roles("provider", "admin")),
    db: Session = Depends(get_db),
) -> Response:
    """Remove an API entry (enforces object-level ownership)."""
    api = _require_api_by_slug(slug, db)
    _ensure_owner_or_admin(api, current_user)
    db.delete(api)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch(
    "/apis/{slug}/moderation",
    summary="Approve or reject a submitted API (admin only)",
)
async def moderate_api(
    slug: str,
    payload: ApiModerationRequest,
    _admin: User = Depends(require_roles("admin")),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Set API moderation status to approved or rejected (auto-runs REST Doctor when enabled)."""
    api = _require_api_by_slug(slug, db)
    api.status = payload.status
    db.commit()
    db.refresh(api)

    if (
        payload.status == "approved"
        and api.definition_format == "openapi"
        and get_settings().ENABLE_SCHEDULED_CHECKS
        and (not api.rest_doctor_report or api.rest_doctor_report.get("status") != "analyzed")
    ):
        await run_rest_doctor_check(api, db)
        db.refresh(api)

    stats_by_api = _load_api_stats([api.id], db)
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content=_serialize_api(api, stats=stats_by_api.get(api.id)),
    )


@router.get("/apis/{slug}/ratings", summary="List ratings for an API")
def list_api_ratings(
    slug: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    current_user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Return paginated ratings for an approved API (or owner/admin if pending)."""
    api = _require_api_by_slug(slug, db)
    if api.status != "approved":
        if current_user is None or (current_user.role != "admin" and api.owner_id != current_user.id):
            raise AppError(
                status_code=403,
                code="api_not_approved",
                message="Ratings are only public for approved APIs.",
            )

    all_ratings = db.scalars(
        select(Rating).where(Rating.api_id == api.id).order_by(desc(Rating.created_at))
    ).all()
    total = len(all_ratings)
    total_pages = max(1, math.ceil(total / page_size))
    offset = (page - 1) * page_size
    page_items = all_ratings[offset : offset + page_size]

    my_rating = (
        db.scalar(
            select(Rating).where(Rating.api_id == api.id, Rating.user_id == current_user.id)
        )
        if current_user is not None
        else None
    )

    prefix = get_settings().API_V1_PREFIX
    base_path = f"{prefix}/apis/{slug}/ratings"
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "items": [_serialize_rating(r, slug) for r in page_items],
            "total": total,
            "rating_count": total,
            "avg_rating": api.avg_rating if total > 0 else None,
            "my_rating": _serialize_rating(my_rating, slug) if my_rating is not None else None,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "_links": {
                "self": f"{base_path}?page={page}&page_size={page_size}",
                "api": f"{prefix}/apis/{slug}",
                "next": f"{base_path}?page={page + 1}&page_size={page_size}"
                if page < total_pages
                else None,
                "prev": f"{base_path}?page={page - 1}&page_size={page_size}" if page > 1 else None,
            },
        },
    )


@router.post(
    "/apis/{slug}/ratings",
    status_code=status.HTTP_201_CREATED,
    summary="Submit one rating (1-5) per user per API",
)
def create_api_rating(
    slug: str,
    payload: RatingCreateRequest,
    current_user: User = Depends(require_roles("provider", "admin", require_verified_email=True)),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Create a user's single rating on an approved API and update avg_rating."""
    api = _require_api_by_slug(slug, db)
    if api.status != "approved":
        raise AppError(
            status_code=400,
            code="api_not_approved",
            message="Only approved APIs can be rated.",
        )
    if api.owner_id == current_user.id:
        raise AppError(
            status_code=403,
            code="cannot_rate_own_api",
            message="You cannot rate your own API.",
        )

    existing = db.scalar(
        select(Rating).where(Rating.api_id == api.id, Rating.user_id == current_user.id)
    )
    if existing is not None:
        raise AppError(
            status_code=409,
            code="rating_already_exists",
            message="You have already rated this API. Only one rating per user per API is allowed.",
        )

    rating = Rating(
        api_id=api.id,
        user_id=current_user.id,
        score=payload.score,
        comment=payload.comment,
    )
    db.add(rating)
    db.flush()

    avg_score = db.scalar(select(func.avg(Rating.score)).where(Rating.api_id == api.id))
    api.avg_rating = round(float(avg_score), 2) if avg_score is not None else None
    db.commit()
    db.refresh(rating)
    return JSONResponse(
        status_code=status.HTTP_201_CREATED, content=_serialize_rating(rating, slug)
    )


@router.patch(
    "/apis/{slug}/ratings/me",
    summary="Update the signed-in user's own rating for an API",
)
def update_my_api_rating(
    slug: str,
    payload: RatingCreateRequest,
    current_user: User = Depends(require_roles("provider", "admin")),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Update the authenticated user's rating score/comment and recalculate avg_rating."""
    api = _require_api_by_slug(slug, db)
    rating = db.scalar(
        select(Rating).where(Rating.api_id == api.id, Rating.user_id == current_user.id)
    )
    if rating is None:
        raise AppError(
            status_code=404,
            code="rating_not_found",
            message="You have not rated this API yet.",
        )

    rating.score = payload.score
    rating.comment = payload.comment
    db.flush()

    avg_score = db.scalar(select(func.avg(Rating.score)).where(Rating.api_id == api.id))
    api.avg_rating = round(float(avg_score), 2) if avg_score is not None else None
    db.commit()
    db.refresh(rating)
    return JSONResponse(
        status_code=status.HTTP_200_OK, content=_serialize_rating(rating, slug)
    )


@router.delete(
    "/apis/{slug}/ratings/me",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete the signed-in user's own rating for an API",
)
def delete_my_api_rating(
    slug: str,
    current_user: User = Depends(require_roles("provider", "admin")),
    db: Session = Depends(get_db),
) -> Response:
    """Remove the user's rating and recalculate avg_rating (nullable when count reaches 0)."""
    api = _require_api_by_slug(slug, db)
    rating = db.scalar(
        select(Rating).where(Rating.api_id == api.id, Rating.user_id == current_user.id)
    )
    if rating is None:
        raise AppError(
            status_code=404,
            code="rating_not_found",
            message="You have not rated this API yet.",
        )

    db.delete(rating)
    db.flush()

    avg_score = db.scalar(select(func.avg(Rating.score)).where(Rating.api_id == api.id))
    api.avg_rating = round(float(avg_score), 2) if avg_score is not None else None
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/apis/{slug}/checks", summary="Get Proof check history and GitHub activity signal")
def list_api_checks(
    slug: str,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    current_user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Return paginated Proof checks, uptime/latency summary, and GitHub activity."""
    api = _require_api_by_slug(slug, db)
    if api.status != "approved":
        if current_user is None or (current_user.role != "admin" and api.owner_id != current_user.id):
            raise AppError(
                status_code=403,
                code="api_not_approved",
                message="Proof checks are only public for approved APIs.",
            )

    all_checks = db.scalars(
        select(Check).where(Check.api_id == api.id).order_by(desc(Check.checked_at))
    ).all()
    total = len(all_checks)
    total_pages = max(1, math.ceil(total / page_size))
    offset = (page - 1) * page_size
    page_items = all_checks[offset : offset + page_size]

    prefix = get_settings().API_V1_PREFIX
    base_path = f"{prefix}/apis/{slug}/checks"
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "items": [_serialize_check(c, slug) for c in page_items],
            "total": total,
            "check_count": total,
            "latest_result_kind": all_checks[0].result_kind if all_checks else None,
            "time_window": compute_check_window(all_checks),
            "uptime_pct": api.uptime_pct,
            "avg_latency_ms": api.avg_latency_ms,
            "github_repo": api.github_repo,
            "github_activity": api.github_activity,
            "page": page,
            "page_size": page_size,
            "total_pages": total_pages,
            "_links": {
                "self": f"{base_path}?page={page}&page_size={page_size}",
                "api": f"{prefix}/apis/{slug}",
                "next": f"{base_path}?page={page + 1}&page_size={page_size}"
                if page < total_pages
                else None,
                "prev": f"{base_path}?page={page - 1}&page_size={page_size}" if page > 1 else None,
            },
        },
    )


@router.post(
    "/apis/{slug}/checks",
    status_code=status.HTTP_201_CREATED,
    summary="Run a live SSRF-safe Proof check and refresh GitHub signal",
    dependencies=[Depends(rate_limit("api_checks", max_requests=10))],
)
async def trigger_api_check(
    slug: str,
    current_user: User = Depends(require_roles("provider", "admin")),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Trigger an immediate safe GET Proof check (owner or admin only)."""
    api = _require_api_by_slug(slug, db)
    _ensure_owner_or_admin(api, current_user)

    check = await run_http_proof_check(api, db)
    if api.github_repo:
        api.github_activity = await fetch_github_activity(api.github_repo)
        db.commit()
        db.refresh(api)

    all_checks = db.scalars(
        select(Check).where(Check.api_id == api.id).order_by(desc(Check.checked_at))
    ).all()
    prefix = get_settings().API_V1_PREFIX
    return JSONResponse(
        status_code=status.HTTP_201_CREATED,
        content={
            "check": _serialize_check(check, slug),
            "check_count": len(all_checks),
            "latest_result_kind": check.result_kind,
            "time_window": compute_check_window(all_checks),
            "uptime_pct": api.uptime_pct,
            "avg_latency_ms": api.avg_latency_ms,
            "github_repo": api.github_repo,
            "github_activity": api.github_activity,
            "_links": {
                "self": f"{prefix}/apis/{slug}/checks",
                "api": f"{prefix}/apis/{slug}",
            },
        },
    )


@router.post(
    "/apis/{slug}/rest-doctor",
    status_code=status.HTTP_200_OK,
    summary="Run static OpenAPI REST Doctor analysis (owner or admin only)",
    dependencies=[Depends(rate_limit("api_rest_doctor", max_requests=10))],
)
async def trigger_rest_doctor(
    slug: str,
    current_user: User = Depends(require_roles("provider", "admin")),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Fetch OpenAPI spec safely and run 5 explainable IT325 REST checks without calling endpoints."""
    api = _require_api_by_slug(slug, db)
    _ensure_owner_or_admin(api, current_user)

    report = await run_rest_doctor_check(api, db)
    prefix = get_settings().API_V1_PREFIX
    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "slug": api.slug,
            "rest_doctor_report": report,
            "_links": {
                "self": f"{prefix}/apis/{slug}/rest-doctor",
                "api": f"{prefix}/apis/{slug}",
            },
        },
    )
