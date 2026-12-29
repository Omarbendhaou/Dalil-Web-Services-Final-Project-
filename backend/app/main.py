"""FastAPI application entrypoint for Dalil."""

import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import inspect
from starlette.routing import Route

from app.api.v1.admin import router as admin_router
from app.api.v1.ai import router as ai_router
from app.api.v1.apis import router as apis_router
from app.api.v1.auth import router as auth_router
from app.api.v1.health import router as health_router
from app.api.v1.oauth import router as oauth_router
from app.api.v1.search_requests import router as search_requests_router
from app.core.bootstrap import ensure_admin_from_env
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import SessionLocal, engine
from app.mcp_server import mcp_http_asgi
from app.services.proof import proof_scheduler_loop

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Validate security secrets, optionally bootstrap admin, and run Proof scheduler."""
    active_settings = get_settings()
    active_settings.validate_security_settings()
    if (
        active_settings.ADMIN_EMAIL.strip() or active_settings.ADMIN_PASSWORD
    ) and inspect(engine).has_table("users"):
        with SessionLocal() as db:
            ensure_admin_from_env(db, active_settings)
    scheduler_task: asyncio.Task | None = None
    if active_settings.ENABLE_SCHEDULED_CHECKS and inspect(engine).has_table("apis"):
        scheduler_task = asyncio.create_task(
            proof_scheduler_loop(active_settings.HEALTH_CHECK_INTERVAL_SECONDS)
        )
    session_manager = mcp_http_asgi.refresh_session_manager()
    try:
        async with session_manager.run():
            yield
    finally:
        if scheduler_task is not None:
            scheduler_task.cancel()
            with suppress(asyncio.CancelledError):
                await scheduler_task


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Tell us what you want to build in Tunisia. We give you the APIs, proof that they work, "
        "and a way for you to use them. Includes Proof checks, REST Doctor, Auth Passport, "
        "Developer Quickstarts, Goal-to-Stack, and MCP integration."
    ),
    docs_url="/docs",
    openapi_url="/openapi.json",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "Accept-Language", "X-Requested-With"],
)


@app.middleware("http")
async def reject_null_bytes_and_add_security_headers(request: Request, call_next):
    """Reject null bytes in URL/query/body and attach defensive security headers."""
    raw_query = request.url.query or ""
    if "\x00" in request.url.path or "\x00" in raw_query or "%00" in raw_query.lower():
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "error": {
                    "code": "invalid_null_byte",
                    "message": "Null characters are not allowed in request URLs.",
                    "details": {},
                }
            },
        )
    if request.method in ("POST", "PUT", "PATCH"):
        body = await request.body()
        if b"\x00" in body or b"\\u0000" in body.lower():
            return JSONResponse(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                content={
                    "error": {
                        "code": "invalid_null_byte",
                        "message": "Null characters are not allowed in request payloads.",
                        "details": {},
                    }
                },
            )
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "geolocation=(), microphone=(), camera=()")
    if not request.url.path.startswith(("/docs", "/openapi.json", "/redoc")):
        response.headers.setdefault(
            "Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'"
        )
    return response


@app.exception_handler(AppError)
async def app_error_handler(_request: Request, exc: AppError) -> JSONResponse:
    """Render domain/security errors into Dalil's standard JSON error envelope."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": exc.code,
                "message": exc.message,
                "details": exc.details,
            }
        },
        headers=exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(_request: Request, exc: RequestValidationError) -> JSONResponse:
    """Normalize Pydantic/FastAPI 422 validation errors into Dalil's JSON error format."""
    sanitized_errors = [
        {
            "loc": list(err.get("loc", ())),
            "msg": err.get("msg", "Invalid value"),
            "type": err.get("type", "value_error"),
        }
        for err in exc.errors()
    ]
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content={
            "error": {
                "code": "validation_error",
                "message": "Request validation failed.",
                "details": sanitized_errors,
            }
        },
    )


@app.exception_handler(HTTPException)
async def http_exception_handler(_request: Request, exc: HTTPException) -> JSONResponse:
    """Return consistent structured JSON errors for HTTP exceptions."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "error": {
                "code": "http_error",
                "message": str(exc.detail),
                "details": {},
            }
        },
        headers=exc.headers or {},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(_request: Request, _exc: Exception) -> JSONResponse:
    """Avoid leaking stack traces on unexpected internal failures."""
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": {
                "code": "internal_server_error",
                "message": "An unexpected error occurred.",
                "details": {},
            }
        },
    )


app.include_router(health_router, prefix=settings.API_V1_PREFIX)
app.include_router(auth_router, prefix=settings.API_V1_PREFIX)
app.include_router(oauth_router, prefix=settings.API_V1_PREFIX)
app.include_router(admin_router, prefix=settings.API_V1_PREFIX)
app.include_router(apis_router, prefix=settings.API_V1_PREFIX)
app.include_router(ai_router, prefix=settings.API_V1_PREFIX)
app.include_router(search_requests_router, prefix=settings.API_V1_PREFIX)
app.router.routes.append(
    Route("/mcp", endpoint=mcp_http_asgi, methods=["GET", "POST", "DELETE"])
)
