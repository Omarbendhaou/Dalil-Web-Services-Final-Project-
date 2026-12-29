"""Make apis.avg_rating nullable so unrated APIs store NULL instead of 0.0.

Revision ID: 0005_nullable_avg_rating
Revises: 0004_check_result_kind
Create Date: 2026-12-27
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0005_nullable_avg_rating"
down_revision: Union[str, Sequence[str], None] = "0004_check_result_kind"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("apis") as batch_op:
        batch_op.alter_column("avg_rating", existing_type=sa.Float(), nullable=True)

    op.execute(
        "UPDATE apis SET avg_rating = NULL "
        "WHERE id NOT IN (SELECT DISTINCT api_id FROM ratings)"
    )


def downgrade() -> None:
    op.execute("UPDATE apis SET avg_rating = 0.0 WHERE avg_rating IS NULL")
    with op.batch_alter_table("apis") as batch_op:
        batch_op.alter_column("avg_rating", existing_type=sa.Float(), nullable=False)
