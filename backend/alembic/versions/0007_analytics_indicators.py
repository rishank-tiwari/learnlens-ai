"""Add analytics_indicator_states table for teacher indicator acknowledgement/dismissal.

Does NOT duplicate any score/analytics data — all metrics are derived dynamically from source tables.

Revision ID: 0007_analytics_indicators
Revises: 0006_omr_scans
Create Date: 2026-12-28 20:25:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0007_analytics_indicators"
down_revision: str | None = "0006_omr_scans"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "analytics_indicator_states",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("indicator_key", sa.String(length=200), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="acknowledged"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "indicator_key", name="uq_indicator_state_user_key"),
    )
    op.create_index("ix_analytics_indicator_states_user_id", "analytics_indicator_states", ["user_id"])
    op.create_index("ix_analytics_indicator_states_indicator_key", "analytics_indicator_states", ["indicator_key"])


def downgrade() -> None:
    op.drop_index("ix_analytics_indicator_states_indicator_key", table_name="analytics_indicator_states")
    op.drop_index("ix_analytics_indicator_states_user_id", table_name="analytics_indicator_states")
    op.drop_table("analytics_indicator_states")
