"""Add result_kind column to checks to separate docs vs live API vs auth-required.

Revision ID: 0004_check_result_kind
Revises: 0003_api_github_signal
Create Date: 2026-12-27
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0004_check_result_kind"
down_revision: Union[str, Sequence[str], None] = "0003_api_github_signal"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "checks",
        sa.Column("result_kind", sa.String(length=40), nullable=False, server_default="error"),
    )


def downgrade() -> None:
    op.drop_column("checks", "result_kind")
