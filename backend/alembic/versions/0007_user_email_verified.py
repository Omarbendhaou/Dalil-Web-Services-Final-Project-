"""Add email_verified boolean column to users table.

Revision ID: 0007_user_email_verified
Revises: 0006_recalc_health_summary
Create Date: 2026-12-29
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0007_user_email_verified"
down_revision: Union[str, Sequence[str], None] = "0006_recalc_health_summary"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column(
            "email_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
    )
    op.execute(
        "UPDATE users SET email_verified = true WHERE oauth_provider != 'local' OR role = 'admin'"
    )


def downgrade() -> None:
    op.drop_column("users", "email_verified")
