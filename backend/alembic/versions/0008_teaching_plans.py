"""Add teaching_plans, teaching_plan_items, and recommendation_states tables.

Additive and backward-compatible. Preserves all existing classroom, curriculum, OMR & analytics data.

Revision ID: 0008_teaching_plans
Revises: 0007_analytics_indicators
Create Date: 2026-12-28 20:35:00.000000
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0008_teaching_plans"
down_revision: str | None = "0007_analytics_indicators"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "teaching_plans",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("owner_user_id", sa.String(length=64), nullable=True),
        sa.Column("class_id", sa.String(length=64), nullable=False),
        sa.Column("assessment_id", sa.String(length=64), nullable=True),
        sa.Column("chapter_id", sa.String(length=64), nullable=True),
        sa.Column("topic_id", sa.String(length=64), nullable=True),
        sa.Column("recommendation_key", sa.String(length=220), nullable=True),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("subject", sa.String(length=120), nullable=False),
        sa.Column("grade", sa.String(length=64), nullable=False),
        sa.Column("chapter_name", sa.String(length=220), nullable=True),
        sa.Column("topic_name", sa.String(length=220), nullable=False),
        sa.Column("language", sa.String(length=8), nullable=False, server_default="en"),
        sa.Column("mode", sa.String(length=24), nullable=False, server_default="group"),
        sa.Column("difficulty", sa.String(length=32), nullable=False, server_default="easy"),
        sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="40"),
        sa.Column("practice_question_count", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("syllabus_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="draft"),
        sa.Column("sections", sa.JSON(), nullable=False),
        sa.Column("teacher_notes", sa.Text(), nullable=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["owner_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["class_id"], ["classes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["assessment_id"], ["assessments.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["chapter_id"], ["chapters.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_teaching_plans_owner_user_id", "teaching_plans", ["owner_user_id"])
    op.create_index("ix_teaching_plans_class_id", "teaching_plans", ["class_id"])
    op.create_index("ix_teaching_plans_assessment_id", "teaching_plans", ["assessment_id"])
    op.create_index("ix_teaching_plans_recommendation_key", "teaching_plans", ["recommendation_key"])
    op.create_index("ix_teaching_plans_class_status", "teaching_plans", ["class_id", "status"])

    op.create_table(
        "teaching_plan_items",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("plan_id", sa.String(length=64), nullable=False),
        sa.Column("step_order", sa.Integer(), nullable=False),
        sa.Column("phase", sa.String(length=40), nullable=False, server_default="explanation"),
        sa.Column("title", sa.String(length=220), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("minutes", sa.Integer(), nullable=False, server_default="5"),
        sa.Column("is_completed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.ForeignKeyConstraint(["plan_id"], ["teaching_plans.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_teaching_plan_items_plan_id", "teaching_plan_items", ["plan_id"])

    op.create_table(
        "recommendation_states",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.String(length=64), nullable=False),
        sa.Column("recommendation_key", sa.String(length=220), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="acknowledged"),
        sa.Column("linked_plan_id", sa.String(length=64), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "recommendation_key", name="uq_rec_state_user_key"),
    )
    op.create_index("ix_recommendation_states_user_id", "recommendation_states", ["user_id"])
    op.create_index("ix_recommendation_states_recommendation_key", "recommendation_states", ["recommendation_key"])


def downgrade() -> None:
    op.drop_index("ix_recommendation_states_recommendation_key", table_name="recommendation_states")
    op.drop_index("ix_recommendation_states_user_id", table_name="recommendation_states")
    op.drop_table("recommendation_states")
    op.drop_index("ix_teaching_plan_items_plan_id", table_name="teaching_plan_items")
    op.drop_table("teaching_plan_items")
    op.drop_index("ix_teaching_plans_class_status", table_name="teaching_plans")
    op.drop_index("ix_teaching_plans_recommendation_key", table_name="teaching_plans")
    op.drop_index("ix_teaching_plans_assessment_id", table_name="teaching_plans")
    op.drop_index("ix_teaching_plans_class_id", table_name="teaching_plans")
    op.drop_index("ix_teaching_plans_owner_user_id", table_name="teaching_plans")
    op.drop_table("teaching_plans")
