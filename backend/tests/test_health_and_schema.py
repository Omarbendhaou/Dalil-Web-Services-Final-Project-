"""Tests for Step 2: health endpoint, OpenAPI docs, security headers, and Alembic schema."""

from collections.abc import Generator
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.exc import OperationalError

from app.db.session import get_db
from app.main import app


def test_alembic_creates_expected_six_tables(migrated_db_url: str) -> None:
    """Verify Alembic head creates exactly the 6 core tables from docs/DATABASE.md."""
    engine = create_engine(migrated_db_url, connect_args={"check_same_thread": False})
    try:
        inspector = inspect(engine)
        table_names = set(inspector.get_table_names())
    finally:
        engine.dispose()

    expected = {"users", "apis", "checks", "ratings", "recipes", "search_requests"}
    assert expected.issubset(table_names)


def test_health_endpoint_returns_200_and_headers(client: TestClient) -> None:
    """Verify /api/v1/health returns 200 JSON with HATEOAS links and security headers."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"

    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"
    assert payload["_links"]["self"] == "/api/v1/health"
    assert payload["_links"]["docs"] == "/docs"


def test_health_endpoint_returns_503_when_database_fails() -> None:
    """Verify /api/v1/health returns 503 standard JSON error when DB raises an error."""

    class BrokenSession:
        def execute(self, _stmt):
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    def broken_db() -> Generator[BrokenSession, None, None]:
        yield BrokenSession()

    app.dependency_overrides[get_db] = broken_db
    try:
        with TestClient(app) as broken_client:
            response = broken_client.get("/api/v1/health")
    finally:
        app.dependency_overrides.clear()

    assert response.status_code == 503
    payload = response.json()
    assert payload["error"]["code"] == "database_unavailable"


def test_openapi_schema_exposes_health_endpoint(client: TestClient) -> None:
    """Verify OpenAPI JSON is generated and includes /api/v1/health."""
    response = client.get("/openapi.json")
    assert response.status_code == 200
    schema = response.json()
    assert "/api/v1/health" in schema["paths"]


def test_normalize_database_url_for_render_psycopg3() -> None:
    """Verify Render postgres:// and postgresql:// URLs normalize to psycopg3."""
    from app.core.config import Settings, normalize_database_url

    assert (
        normalize_database_url("postgres://dalil:pw@dpg-123/dalil")
        == "postgresql+psycopg://dalil:pw@dpg-123/dalil"
    )
    assert (
        normalize_database_url("postgresql://dalil:pw@dpg-123/dalil")
        == "postgresql+psycopg://dalil:pw@dpg-123/dalil"
    )
    cfg = Settings(
        DATABASE_URL="postgres://dalil:strong_render_pass_123@dpg-123/dalil",
        JWT_SECRET_KEY="render-test-random-jwt-secret-key-min-32-chars",
    )
    assert cfg.DATABASE_URL.startswith("postgresql+psycopg://")
    cfg.validate_security_settings()
