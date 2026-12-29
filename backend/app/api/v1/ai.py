"""Step 8 API endpoints: AI recommendations, Goal-to-Stack, Ask-API, Debugger & data.gov.tn."""

import uuid

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user_optional
from app.core.config import get_settings
from app.core.errors import AppError
from app.core.rate_limit import extract_client_ip, rate_limiter
from app.db.session import get_db
from app.models.tables import ApiEntry, Recipe, User
from app.schemas.ai import (
    AiRecommendRequest,
    AskApiRequest,
    DebugAnalysisRequest,
    GoalToStackRequest,
    RecipePublic,
)
from app.services.ai import (
    ask_about_api,
    debug_api_issue,
    generate_goal_to_stack,
    recommend_catalog_apis,
)
from app.services.ckan import search_data_gov_tn_datasets

router = APIRouter(tags=["AI & Discovery"])


def _ai_rate_limit(
    request: Request,
    current_user: User | None = Depends(get_current_user_optional),
) -> None:
    settings = get_settings()
    client_ip = extract_client_ip(request)
    if current_user is None:
        rate_limiter.check(
            "ai_assistant_anon",
            client_ip,
            max_requests=min(5, settings.RATE_LIMIT_AI_PER_MINUTE),
            window_seconds=60,
        )
        return
    rate_limiter.check(
        "ai_assistant_auth",
        f"{current_user.id}:{client_ip}",
        max_requests=settings.RATE_LIMIT_AI_PER_MINUTE,
        window_seconds=60,
    )


def _serialize_recipe(recipe: Recipe) -> dict:
    prefix = get_settings().API_V1_PREFIX
    payload = RecipePublic(
        id=recipe.id,
        goal=recipe.goal,
        summary=getattr(
            recipe,
            "_summary_text",
            f"Saved Goal-to-Stack recipe ({len(recipe.steps or [])} step(s))",
        ),
        steps=recipe.steps or [],
        generation_mode=recipe.generation_mode,  # type: ignore[arg-type]
        fallback_reason=getattr(recipe, "_fallback_reason", None),
        model=getattr(
            recipe,
            "_model_name",
            get_settings().GEMINI_MODEL if recipe.generation_mode == "gemini" else "deterministic-fallback",
        ),
        redacted_types=getattr(recipe, "_redacted_types", []),
        created_at=recipe.created_at,
        _links={
            "self": f"{prefix}/recipes/{recipe.id}",
            "collection": f"{prefix}/ai/recipes",
        },
    )
    return payload.model_dump(mode="json", by_alias=True)


@router.post(
    "/ai/recommendations",
    status_code=status.HTTP_201_CREATED,
    summary="AI side-panel search recommending only Dalil catalog APIs",
    dependencies=[Depends(_ai_rate_limit)],
)
async def ai_recommend_apis(
    payload: AiRecommendRequest,
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Recommend approved catalog APIs matching a natural-language developer query."""
    result = await recommend_catalog_apis(payload.query, db)
    prefix = get_settings().API_V1_PREFIX
    result["_links"] = {
        "self": f"{prefix}/ai/recommendations",
        "recipes": f"{prefix}/ai/recipes",
        "apis": f"{prefix}/apis",
    }
    return JSONResponse(status_code=status.HTTP_201_CREATED, content=result)


@router.post(
    "/ai/recipes",
    status_code=status.HTTP_201_CREATED,
    summary="Goal-to-Stack: build ordered steps, catalog APIs, and starter code",
    dependencies=[Depends(_ai_rate_limit)],
)
async def create_goal_recipe(
    payload: GoalToStackRequest,
    current_user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Turn a goal into ordered steps using catalog APIs only and persist the recipe."""
    recipe = await generate_goal_to_stack(payload.goal, db, current_user=current_user)
    return JSONResponse(status_code=status.HTTP_201_CREATED, content=_serialize_recipe(recipe))


@router.get("/recipes/{recipe_id}", summary="Retrieve a saved Goal-to-Stack recipe")
def get_recipe(
    recipe_id: uuid.UUID,
    current_user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Fetch a previously generated Goal-to-Stack recipe with owner authorization."""
    recipe = db.get(Recipe, recipe_id)
    if recipe is None:
        raise AppError(status_code=404, code="recipe_not_found", message="Recipe not found.")
    if recipe.user_id is not None:
        if current_user is None:
            raise AppError(
                status_code=401,
                code="authentication_required",
                message="Sign in to access your saved Goal-to-Stack recipe.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if current_user.role != "admin" and recipe.user_id != current_user.id:
            raise AppError(
                status_code=403,
                code="insufficient_permissions",
                message="Only the recipe owner or an admin can access this saved recipe.",
            )
    return JSONResponse(status_code=status.HTTP_200_OK, content=_serialize_recipe(recipe))


@router.post(
    "/ai/apis/{slug}/ask",
    status_code=status.HTTP_201_CREATED,
    summary="Ask about a specific API grounded strictly in its catalog metadata & Proof",
    dependencies=[Depends(_ai_rate_limit)],
)
async def ask_single_api(
    slug: str,
    payload: AskApiRequest,
    current_user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Answer questions about a catalog API using verified metadata, Proof, and Auth Passport."""
    api = db.scalar(select(ApiEntry).where(ApiEntry.slug == slug))
    if api is None:
        raise AppError(status_code=404, code="api_not_found", message="API not found.")
    if api.status != "approved":
        if current_user is None or (current_user.role != "admin" and api.owner_id != current_user.id):
            raise AppError(
                status_code=403,
                code="api_not_approved",
                message="Only approved APIs can be queried publicly.",
            )
    result = await ask_about_api(api, payload.question, db)
    prefix = get_settings().API_V1_PREFIX
    result["_links"] = {
        "self": f"{prefix}/ai/apis/{slug}/ask",
        "api": f"{prefix}/apis/{slug}",
    }
    return JSONResponse(status_code=status.HTTP_201_CREATED, content=result)


@router.post(
    "/ai/debug-analyses",
    status_code=status.HTTP_201_CREATED,
    summary="Secret-redacting API Debugging Assistant",
    dependencies=[Depends(_ai_rate_limit)],
)
async def analyze_debug_request(
    payload: DebugAnalysisRequest,
    current_user: User | None = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
) -> JSONResponse:
    """Scrub secrets from request/error text, explain causes, and suggest fixes."""
    api: ApiEntry | None = None
    if payload.api_slug:
        api = db.scalar(select(ApiEntry).where(ApiEntry.slug == payload.api_slug))
        if api is not None and api.status != "approved":
            if current_user is None or (
                current_user.role != "admin" and api.owner_id != current_user.id
            ):
                api = None

    result = await debug_api_issue(payload.request_text, payload.error_text, db, api=api)
    prefix = get_settings().API_V1_PREFIX
    result["_links"] = {
        "self": f"{prefix}/ai/debug-analyses",
        "apis": f"{prefix}/apis",
    }
    return JSONResponse(status_code=status.HTTP_201_CREATED, content=result)


@router.get(
    "/data-gov-tn/datasets",
    summary="Search Tunisian National Open Data datasets on catalog.data.gov.tn (CKAN)",
    dependencies=[Depends(_ai_rate_limit)],
)
async def search_tunisian_open_data(
    q: str = Query(default="", max_length=200),
    rows: int = Query(default=8, ge=1, le=20),
) -> JSONResponse:
    """Query catalog.data.gov.tn CKAN package_search safely via SSRF-guarded GET."""
    result = await search_data_gov_tn_datasets(q, rows=rows)
    prefix = get_settings().API_V1_PREFIX
    result["_links"] = {
        "self": f"{prefix}/data-gov-tn/datasets",
        "portal": "https://catalog.data.gov.tn",
    }
    return JSONResponse(status_code=status.HTTP_200_OK, content=result)
