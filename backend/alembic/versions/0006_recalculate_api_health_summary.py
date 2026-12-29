"""Recalculate existing api uptime_pct/avg_latency_ms excluding documentation checks.

Revision ID: 0006_recalc_health_summary
Revises: 0005_nullable_avg_rating
Create Date: 2026-12-27
"""

from typing import Sequence, Union

from alembic import op
from sqlalchemy.orm import Session

from app.services.proof import recalculate_all_api_health_summaries

revision: str = "0006_recalc_health_summary"
down_revision: Union[str, Sequence[str], None] = "0005_nullable_avg_rating"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    session = Session(bind=bind)
    try:
        recalculate_all_api_health_summaries(session)
    finally:
        session.close()


def downgrade() -> None:
    # Summary caches are derived data; no schema change to revert.
    pass
