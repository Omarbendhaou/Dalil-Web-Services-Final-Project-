"""Add github_repo and github_activity columns to apis for repository signal.

Revision ID: 0003_api_github_signal
Revises: 0002_user_token_version
Create Date: 2026-12-25
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0003_api_github_signal"
down_revision: Union[str, Sequence[str], None] = "0002_user_token_version"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

JSON_VARIANT = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.add_column("apis", sa.Column("github_repo", sa.String(length=255), nullable=True))
    op.add_column(
        "apis",
        sa.Column("github_activity", JSON_VARIANT, nullable=False, server_default=sa.text("'{}'")),
    )


def downgrade() -> None:
    op.drop_column("apis", "github_activity")
    op.drop_column("apis", "github_repo")
