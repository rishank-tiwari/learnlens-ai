"""Add omr_scans table for QR-linked OMR detection, corrections, and evaluations.

Additive and backward-compatible. Never stores raw student worksheet images.

Revision ID: 0006_omr_scans
Revises: 0005_auth_and_ownership
Create Date: 2026-12-28 20:15:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0006_omr_scans"
down_revision: str | None = "0005_auth_and_ownership"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "omr_scans",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("issuance_id", sa.String(length=64), nullable=False),
        sa.Column("assessment_id", sa.String(length=64), nullable=False),
        sa.Column("student_id", sa.String(length=64), nullable=False),
        sa.Column("scanned_by_user_id", sa.String(length=64), nullable=True),
        sa.Column("image_sha256", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="needs_review"),
        sa.Column("alignment_status", sa.String(length=32), nullable=False, server_default="aligned"),
        sa.Column("quality_metrics", sa.JSON(), nullable=False),
        sa.Column("detections", sa.JSON(), nullable=False),
        sa.Column("evaluation", sa.JSON(), nullable=False),
        sa.Column("review_required_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("confirmed_by_user_id", sa.String(length=64), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["issuance_id"], ["worksheet_issuances.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assessment_id"], ["assessments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["scanned_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["confirmed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("issuance_id", "image_sha256", name="uq_omr_scans_issuance_sha256"),
    )
    op.create_index("ix_omr_scans_issuance_id", "omr_scans", ["issuance_id"])
    op.create_index("ix_omr_scans_assessment_id", "omr_scans", ["assessment_id"])
    op.create_index("ix_omr_scans_student_id", "omr_scans", ["student_id"])
    op.create_index("ix_omr_scans_scanned_by_user_id", "omr_scans", ["scanned_by_user_id"])
    op.create_index("ix_omr_scans_image_sha256", "omr_scans", ["image_sha256"])
    op.create_index("ix_omr_scans_assessment_status", "omr_scans", ["assessment_id", "status"])


def downgrade() -> None:
    op.drop_index("ix_omr_scans_assessment_status", table_name="omr_scans")
    op.drop_index("ix_omr_scans_image_sha256", table_name="omr_scans")
    op.drop_index("ix_omr_scans_scanned_by_user_id", table_name="omr_scans")
    op.drop_index("ix_omr_scans_student_id", table_name="omr_scans")
    op.drop_index("ix_omr_scans_assessment_id", table_name="omr_scans")
    op.drop_index("ix_omr_scans_issuance_id", table_name="omr_scans")
    op.drop_table("omr_scans")
