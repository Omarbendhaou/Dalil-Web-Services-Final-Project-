"""Health check endpoint verifying service and database readiness."""

from fastapi import APIRouter, Depends, status
from fastapi.responses import JSONResponse
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import get_db

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Service and database readiness probe")
def health_check(db: Session = Depends(get_db)) -> JSONResponse:
    """Verify the API and database connection are operational."""
    settings = get_settings()
    try:
        db.execute(text("SELECT 1"))
    except SQLAlchemyError:
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={
                "error": {
                    "code": "database_unavailable",
                    "message": "Database health check failed.",
                    "details": {},
                }
            },
        )

    return JSONResponse(
        status_code=status.HTTP_200_OK,
        content={
            "status": "ok",
            "database": "connected",
            "service": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "_links": {
                "self": f"{settings.API_V1_PREFIX}/health",
                "docs": "/docs",
                "openapi": "/openapi.json",
            },
        },
    )
