"""Create initial 6 Dalil core tables.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial_schema"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_VARIANT = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("password_hash", sa.String(length=255), nullable=True),
        sa.Column("full_name", sa.String(length=150), nullable=True),
        sa.Column("role", sa.String(length=20), nullable=False),
        sa.Column("oauth_provider", sa.String(length=20), nullable=False),
        sa.Column("oauth_sub", sa.String(length=255), nullable=True),
        sa.Column("preferred_lang", sa.String(length=5), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("role IN ('visitor', 'provider', 'admin')", name="ck_users_role"),
        sa.CheckConstraint(
            "oauth_provider IN ('local', 'google', 'github')", name="ck_users_oauth_provider"
        ),
        sa.CheckConstraint(
            "preferred_lang IN ('en', 'fr', 'ar', 'es', 'it')", name="ck_users_preferred_lang"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index(
        "uq_users_oauth_identity",
        "users",
        ["oauth_provider", "oauth_sub"],
        unique=True,
        postgresql_where=sa.text("oauth_sub IS NOT NULL"),
        sqlite_where=sa.text("oauth_sub IS NOT NULL"),
    )

    op.create_table(
        "apis",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("owner_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(length=150), nullable=False),
        sa.Column("slug", sa.String(length=160), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("base_url", sa.String(length=500), nullable=False),
        sa.Column("definition_url", sa.String(length=500), nullable=False),
        sa.Column("definition_format", sa.String(length=30), nullable=False),
        sa.Column("is_official", sa.Boolean(), nullable=False),
        sa.Column("logo_url", sa.String(length=500), nullable=True),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("platform", sa.String(length=40), nullable=False),
        sa.Column("environment", sa.String(length=20), nullable=False),
        sa.Column("tags", JSON_VARIANT, nullable=False),
        sa.Column("auth_method", sa.String(length=20), nullable=False),
        sa.Column("auth_passport", JSON_VARIANT, nullable=False),
        sa.Column("rest_doctor_report", JSON_VARIANT, nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("is_verified_source", sa.Boolean(), nullable=False),
        sa.Column("source_reference", sa.String(length=500), nullable=True),
        sa.Column("avg_rating", sa.Float(), nullable=False),
        sa.Column("uptime_pct", sa.Float(), nullable=True),
        sa.Column("avg_latency_ms", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("length(description) >= 150", name="ck_apis_description_min_length"),
        sa.CheckConstraint(
            "definition_format IN ('openapi', 'blueprint', 'raml', 'wadl', 'discovery', 'other')",
            name="ck_apis_definition_format",
        ),
        sa.CheckConstraint(
            "environment IN ('production', 'sandbox', 'both')", name="ck_apis_environment"
        ),
        sa.CheckConstraint(
            "auth_method IN ('none', 'api_key', 'basic', 'hmac', 'oauth2')",
            name="ck_apis_auth_method",
        ),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="ck_apis_status"),
        sa.ForeignKeyConstraint(["owner_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_apis_owner_id", "apis", ["owner_id"], unique=False)
    op.create_index("ix_apis_slug", "apis", ["slug"], unique=True)
    op.create_index("ix_apis_category", "apis", ["category"], unique=False)
    op.create_index("ix_apis_platform", "apis", ["platform"], unique=False)
    op.create_index("ix_apis_environment", "apis", ["environment"], unique=False)
    op.create_index("ix_apis_status", "apis", ["status"], unique=False)

    op.create_table(
        "checks",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("api_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("target_url", sa.String(length=500), nullable=False),
        sa.Column("http_method", sa.String(length=10), nullable=False),
        sa.Column("is_up", sa.Boolean(), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("content_type", sa.String(length=150), nullable=True),
        sa.Column("what_tested", sa.String(length=300), nullable=False),
        sa.Column("error_message", sa.String(length=300), nullable=True),
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("http_method IN ('GET', 'HEAD')", name="ck_checks_http_method"),
        sa.ForeignKeyConstraint(["api_id"], ["apis.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_checks_api_id", "checks", ["api_id"], unique=False)
    op.create_index("ix_checks_checked_at", "checks", ["checked_at"], unique=False)

    op.create_table(
        "ratings",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("api_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("score", sa.Integer(), nullable=False),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("score >= 1 AND score <= 5", name="ck_ratings_score_range"),
        sa.ForeignKeyConstraint(["api_id"], ["apis.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("api_id", "user_id", name="uq_ratings_api_user"),
    )
    op.create_index("ix_ratings_api_id", "ratings", ["api_id"], unique=False)
    op.create_index("ix_ratings_user_id", "ratings", ["user_id"], unique=False)

    op.create_table(
        "recipes",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("goal", sa.Text(), nullable=False),
        sa.Column("steps", JSON_VARIANT, nullable=False),
        sa.Column("generation_mode", sa.String(length=20), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "generation_mode IN ('gemini', 'fallback')", name="ck_recipes_generation_mode"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "search_requests",
        sa.Column("id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("query_text", sa.String(length=200), nullable=False),
        sa.Column("votes", sa.Integer(), nullable=False),
        sa.Column("voter_ids", JSON_VARIANT, nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("fulfilled_api_id", sa.Uuid(as_uuid=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("votes >= 1", name="ck_search_requests_votes_positive"),
        sa.CheckConstraint("status IN ('open', 'fulfilled')", name="ck_search_requests_status"),
        sa.ForeignKeyConstraint(["fulfilled_api_id"], ["apis.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_search_requests_query_text", "search_requests", ["query_text"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_search_requests_query_text", table_name="search_requests")
    op.drop_table("search_requests")
    op.drop_table("recipes")
    op.drop_index("ix_ratings_user_id", table_name="ratings")
    op.drop_index("ix_ratings_api_id", table_name="ratings")
    op.drop_table("ratings")
    op.drop_index("ix_checks_checked_at", table_name="checks")
    op.drop_index("ix_checks_api_id", table_name="checks")
    op.drop_table("checks")
    op.drop_index("ix_apis_status", table_name="apis")
    op.drop_index("ix_apis_environment", table_name="apis")
    op.drop_index("ix_apis_platform", table_name="apis")
    op.drop_index("ix_apis_category", table_name="apis")
    op.drop_index("ix_apis_slug", table_name="apis")
    op.drop_index("ix_apis_owner_id", table_name="apis")
    op.drop_table("apis")
    op.drop_index("uq_users_oauth_identity", table_name="users")
    op.drop_index("ix_users_email", table_name="users")
    op.drop_table("users")
