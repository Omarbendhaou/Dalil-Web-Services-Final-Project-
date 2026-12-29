"""The 6 core database tables for Dalil (Release 1)."""

import uuid
from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base

JSON_VARIANT = JSON().with_variant(JSONB(astext_type=Text()), "postgresql")


def utc_now() -> datetime:
    """Return timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class User(Base):
    """Registered or OAuth-authenticated user account."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('visitor', 'provider', 'admin')", name="ck_users_role"),
        CheckConstraint(
            "oauth_provider IN ('local', 'google', 'github')", name="ck_users_oauth_provider"
        ),
        CheckConstraint(
            "preferred_lang IN ('en', 'fr', 'ar', 'es', 'it')", name="ck_users_preferred_lang"
        ),
        Index(
            "uq_users_oauth_identity",
            "oauth_provider",
            "oauth_sub",
            unique=True,
            postgresql_where=text("oauth_sub IS NOT NULL"),
            sqlite_where=text("oauth_sub IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(320), unique=True, nullable=False, index=True)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    full_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    role: Mapped[str] = mapped_column(String(20), nullable=False, default="provider")
    oauth_provider: Mapped[str] = mapped_column(String(20), nullable=False, default="local")
    oauth_sub: Mapped[str | None] = mapped_column(String(255), nullable=True)
    preferred_lang: Mapped[str] = mapped_column(String(5), nullable=False, default="en")
    token_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    email_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="0"
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    apis: Mapped[list["ApiEntry"]] = relationship(back_populates="owner")
    ratings: Mapped[list["Rating"]] = relationship(back_populates="user")


class ApiEntry(Base):
    """Catalog entry for a Tunisian API."""

    __tablename__ = "apis"
    __table_args__ = (
        CheckConstraint("length(description) >= 150", name="ck_apis_description_min_length"),
        CheckConstraint(
            "definition_format IN ('openapi', 'blueprint', 'raml', 'wadl', 'discovery', 'other')",
            name="ck_apis_definition_format",
        ),
        CheckConstraint(
            "environment IN ('production', 'sandbox', 'both')", name="ck_apis_environment"
        ),
        CheckConstraint(
            "auth_method IN ('none', 'api_key', 'basic', 'hmac', 'oauth2')",
            name="ck_apis_auth_method",
        ),
        CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="ck_apis_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    slug: Mapped[str] = mapped_column(String(160), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    base_url: Mapped[str] = mapped_column(String(500), nullable=False)
    definition_url: Mapped[str] = mapped_column(String(500), nullable=False)
    definition_format: Mapped[str] = mapped_column(String(30), nullable=False, default="openapi")
    is_official: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    logo_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    platform: Mapped[str] = mapped_column(String(40), nullable=False, default="all", index=True)
    environment: Mapped[str] = mapped_column(
        String(20), nullable=False, default="production", index=True
    )
    tags: Mapped[list[str]] = mapped_column(JSON_VARIANT, nullable=False, default=list)
    auth_method: Mapped[str] = mapped_column(String(20), nullable=False, default="none")
    auth_passport: Mapped[dict] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    rest_doctor_report: Mapped[dict] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="pending", index=True)
    is_verified_source: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    source_reference: Mapped[str | None] = mapped_column(String(500), nullable=True)
    github_repo: Mapped[str | None] = mapped_column(String(255), nullable=True)
    github_activity: Mapped[dict] = mapped_column(JSON_VARIANT, nullable=False, default=dict)
    avg_rating: Mapped[float | None] = mapped_column(Float, nullable=True, default=None)
    uptime_pct: Mapped[float | None] = mapped_column(Float, nullable=True)
    avg_latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, onupdate=utc_now
    )

    owner: Mapped["User"] = relationship(back_populates="apis")
    checks: Mapped[list["Check"]] = relationship(
        back_populates="api", cascade="all, delete-orphan"
    )
    ratings: Mapped[list["Rating"]] = relationship(
        back_populates="api", cascade="all, delete-orphan"
    )


class Check(Base):
    """Proof check result recording live availability and what was tested."""

    __tablename__ = "checks"
    __table_args__ = (
        CheckConstraint("http_method IN ('GET', 'HEAD')", name="ck_checks_http_method"),
        CheckConstraint(
            "result_kind IN ('live_api_responded', 'documentation_reachable', "
            "'reachable_auth_required', 'error', 'timeout', 'blocked')",
            name="ck_checks_result_kind",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    api_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("apis.id", ondelete="CASCADE"), nullable=False, index=True
    )
    target_url: Mapped[str] = mapped_column(String(500), nullable=False)
    http_method: Mapped[str] = mapped_column(String(10), nullable=False, default="GET")
    is_up: Mapped[bool] = mapped_column(Boolean, nullable=False)
    result_kind: Mapped[str] = mapped_column(
        String(40), nullable=False, default="error", server_default="error"
    )
    status_code: Mapped[int | None] = mapped_column(Integer, nullable=True)
    latency_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    content_type: Mapped[str | None] = mapped_column(String(150), nullable=True)
    what_tested: Mapped[str] = mapped_column(String(300), nullable=False)
    error_message: Mapped[str | None] = mapped_column(String(300), nullable=True)
    checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now, index=True
    )

    api: Mapped["ApiEntry"] = relationship(back_populates="checks")


class Rating(Base):
    """User rating (1-5) and optional review for an API."""

    __tablename__ = "ratings"
    __table_args__ = (
        UniqueConstraint("api_id", "user_id", name="uq_ratings_api_user"),
        CheckConstraint("score >= 1 AND score <= 5", name="ck_ratings_score_range"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    api_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("apis.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    score: Mapped[int] = mapped_column(Integer, nullable=False)
    comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)

    api: Mapped["ApiEntry"] = relationship(back_populates="ratings")
    user: Mapped["User"] = relationship(back_populates="ratings")


class Recipe(Base):
    """Goal-to-Stack recipe with ordered steps, matched APIs, and starter code."""

    __tablename__ = "recipes"
    __table_args__ = (
        CheckConstraint(
            "generation_mode IN ('gemini', 'fallback')", name="ck_recipes_generation_mode"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    goal: Mapped[str] = mapped_column(Text, nullable=False)
    steps: Mapped[list[dict]] = mapped_column(JSON_VARIANT, nullable=False, default=list)
    generation_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="fallback")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)


class SearchRequest(Base):
    """Missing-API board item tracking zero-result search demand and votes."""

    __tablename__ = "search_requests"
    __table_args__ = (
        CheckConstraint("votes >= 1", name="ck_search_requests_votes_positive"),
        CheckConstraint("status IN ('open', 'fulfilled')", name="ck_search_requests_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    query_text: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    votes: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    voter_ids: Mapped[list[str]] = mapped_column(JSON_VARIANT, nullable=False, default=list)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="open")
    fulfilled_api_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("apis.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utc_now)
