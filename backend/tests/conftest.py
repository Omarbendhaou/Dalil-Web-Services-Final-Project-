"""Shared pytest fixtures using an isolated SQLite database."""

from collections.abc import Generator
import os
from pathlib import Path

os.environ.setdefault("JWT_SECRET_KEY", "pytest_only_non_production_random_key_9f8e7d6c5b4a3210")

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.core.security import action_token_store
from app.db.session import get_db
from app.main import app


@pytest.fixture(autouse=True)
def reset_rate_limiter() -> Generator[None, None, None]:
    """Ensure rate-limiter buckets and settings cache start clean for every test."""
    get_settings.cache_clear()
    rate_limiter.reset()
    action_token_store.reset()
    yield
    rate_limiter.reset()
    action_token_store.reset()
    get_settings.cache_clear()


@pytest.fixture()
def migrated_db_url(tmp_path: Path) -> str:
    """Create a temporary SQLite database and apply Alembic migrations."""
    db_file = tmp_path / "test_dalil.db"
    db_url = f"sqlite:///{db_file.as_posix()}"

    alembic_cfg = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(alembic_cfg, "head")
    return db_url


@pytest.fixture()
def db_session(migrated_db_url: str) -> Generator[Session, None, None]:
    """Yield a SQLAlchemy session connected to the freshly migrated test DB."""
    engine = create_engine(migrated_db_url, connect_args={"check_same_thread": False})
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired to the migrated test DB session."""

    def override_get_db() -> Generator[Session, None, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
