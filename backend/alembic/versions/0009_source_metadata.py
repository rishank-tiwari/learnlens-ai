"""Add optional source registry metadata columns to official_sources.

Additive and backward-compatible: publication_year, curriculum_version, language, last_checked_at.

Revision ID: 0009_source_metadata
Revises: 0008_teaching_plans
Create Date: 2026-12-28 20:55:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0009_source_metadata"
down_revision: str | None = "0008_teaching_plans"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("official_sources") as batch_op:
        batch_op.add_column(sa.Column("publication_year", sa.String(length=16), nullable=True))
        batch_op.add_column(sa.Column("curriculum_version", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("language", sa.String(length=48), nullable=True))
        batch_op.add_column(sa.Column("last_checked_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("official_sources") as batch_op:
        batch_op.drop_column("last_checked_at")
        batch_op.drop_column("language")
        batch_op.drop_column("curriculum_version")
        batch_op.drop_column("publication_year")
