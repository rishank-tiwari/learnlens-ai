"""Add topic to assessments and create assessment_questions and worksheet_issuances.

Revision ID: 0002_questions_and_worksheets
Revises: 0001_initial_schema
Create Date: 2026-12-27
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0002_questions_and_worksheets"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("assessments") as batch_op:
        batch_op.add_column(sa.Column("topic", sa.String(length=200), nullable=True))

    op.create_table(
        "assessment_questions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("assessment_id", sa.String(length=64), nullable=False),
        sa.Column("question_order", sa.Integer(), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("options", sa.JSON(), nullable=False),
        sa.Column("correct_option", sa.String(length=1), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("skill", sa.String(length=160), nullable=False),
        sa.Column("difficulty", sa.String(length=32), nullable=False),
        sa.Column("misconception_mappings", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["assessment_id"], ["assessments.id"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "assessment_id", "question_order", name="uq_assessment_question_order"
        ),
    )
    op.create_index(
        "ix_assessment_questions_assessment_id",
        "assessment_questions",
        ["assessment_id"],
    )
    op.create_index(
        "ix_assessment_questions_skill",
        "assessment_questions",
        ["assessment_id", "skill"],
    )

    op.create_table(
        "worksheet_issuances",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("assessment_id", sa.String(length=64), nullable=False),
        sa.Column("student_id", sa.String(length=64), nullable=False),
        sa.Column("qr_token", sa.String(length=96), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("issued_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["assessment_id"], ["assessments.id"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "assessment_id", "student_id", name="uq_worksheet_assessment_student"
        ),
        sa.UniqueConstraint("qr_token"),
    )
    op.create_index(
        "ix_worksheet_issuances_assessment_id",
        "worksheet_issuances",
        ["assessment_id"],
    )
    op.create_index(
        "ix_worksheet_issuances_student_id",
        "worksheet_issuances",
        ["student_id"],
    )
    op.create_index(
        "ix_worksheet_issuances_qr_token",
        "worksheet_issuances",
        ["qr_token"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_worksheet_issuances_qr_token", table_name="worksheet_issuances")
    op.drop_index("ix_worksheet_issuances_student_id", table_name="worksheet_issuances")
    op.drop_index("ix_worksheet_issuances_assessment_id", table_name="worksheet_issuances")
    op.drop_table("worksheet_issuances")

    op.drop_index("ix_assessment_questions_skill", table_name="assessment_questions")
    op.drop_index(
        "ix_assessment_questions_assessment_id", table_name="assessment_questions"
    )
    op.drop_table("assessment_questions")

    with op.batch_alter_table("assessments") as batch_op:
        batch_op.drop_column("topic")