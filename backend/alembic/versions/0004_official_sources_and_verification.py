"""Add official_sources, curriculum_extraction_items, and verification metadata columns.

Revision ID: 0004_official_sources_verif
Revises: 0003_curriculum_and_engine
Create Date: 2026-12-27
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0004_official_sources_verif"
down_revision: str | Sequence[str] | None = "0003_curriculum_and_engine"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "official_sources",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("board_id", sa.String(length=64), nullable=True),
        sa.Column("institution", sa.String(length=180), nullable=False),
        sa.Column("document_title", sa.String(length=260), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("academic_year", sa.String(length=64), nullable=False),
        sa.Column("grade_range", sa.String(length=32), nullable=False),
        sa.Column("subject_code", sa.String(length=48), nullable=True),
        sa.Column("document_type", sa.String(length=48), nullable=False),
        sa.Column("local_file_path", sa.String(length=400), nullable=True),
        sa.Column("sha256_checksum", sa.String(length=64), nullable=True),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.Column("verified_by", sa.String(length=120), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["board_id"], ["boards.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "institution",
            "document_title",
            "academic_year",
            name="uq_official_source_identity",
        ),
    )
    op.create_index("ix_official_sources_board_id", "official_sources", ["board_id"])

    op.create_table(
        "curriculum_extraction_items",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("official_source_id", sa.String(length=64), nullable=True),
        sa.Column("board_code", sa.String(length=32), nullable=False),
        sa.Column("grade_number", sa.Integer(), nullable=False),
        sa.Column("subject_code", sa.String(length=48), nullable=False),
        sa.Column("chapter_number", sa.Integer(), nullable=True),
        sa.Column("chapter_name", sa.String(length=220), nullable=True),
        sa.Column("topic_name", sa.String(length=220), nullable=True),
        sa.Column("learning_outcome_code", sa.String(length=80), nullable=True),
        sa.Column("learning_outcome_text", sa.Text(), nullable=True),
        sa.Column("skill_name", sa.String(length=180), nullable=True),
        sa.Column("academic_year", sa.String(length=32), nullable=False),
        sa.Column("source_document", sa.String(length=300), nullable=False),
        sa.Column("page_references", sa.String(length=120), nullable=True),
        sa.Column("raw_excerpt", sa.Text(), nullable=True),
        sa.Column("extraction_method", sa.String(length=32), nullable=False),
        sa.Column("needs_human_review", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("review_status", sa.String(length=24), nullable=False),
        sa.Column("reviewed_by", sa.String(length=120), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["official_source_id"], ["official_sources.id"], ondelete="SET NULL"
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_curriculum_extraction_items_official_source_id",
        "curriculum_extraction_items",
        ["official_source_id"],
    )
    op.create_index(
        "ix_curriculum_extraction_items_board_code",
        "curriculum_extraction_items",
        ["board_code"],
    )

    for tbl in ("chapters", "topics", "learning_outcomes"):
        with op.batch_alter_table(tbl) as batch_op:
            batch_op.add_column(sa.Column("verified_by", sa.String(length=120), nullable=True))
            batch_op.add_column(sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True))
            batch_op.add_column(sa.Column("source_document", sa.String(length=300), nullable=True))
            batch_op.add_column(sa.Column("page_references", sa.String(length=120), nullable=True))
            batch_op.add_column(sa.Column("curriculum_version", sa.String(length=64), nullable=True))
            batch_op.add_column(sa.Column("official_source_id", sa.String(length=64), nullable=True))
            batch_op.create_foreign_key(
                f"fk_{tbl}_official_source",
                "official_sources",
                ["official_source_id"],
                ["id"],
                ondelete="SET NULL",
            )


def downgrade() -> None:
    for tbl in ("learning_outcomes", "topics", "chapters"):
        with op.batch_alter_table(tbl) as batch_op:
            batch_op.drop_constraint(f"fk_{tbl}_official_source", type_="foreignkey")
            batch_op.drop_column("official_source_id")
            batch_op.drop_column("curriculum_version")
            batch_op.drop_column("page_references")
            batch_op.drop_column("source_document")
            batch_op.drop_column("verified_at")
            batch_op.drop_column("verified_by")

    op.drop_index("ix_curriculum_extraction_items_board_code", table_name="curriculum_extraction_items")
    op.drop_index(
        "ix_curriculum_extraction_items_official_source_id",
        table_name="curriculum_extraction_items",
    )
    op.drop_table("curriculum_extraction_items")

    op.drop_index("ix_official_sources_board_id", table_name="official_sources")
    op.drop_table("official_sources")
