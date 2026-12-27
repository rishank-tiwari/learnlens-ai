"""Add curriculum hierarchy, templates, verified content, generation runs, and extend assessments/questions.

Revision ID: 0003_curriculum_and_engine
Revises: 0002_questions_and_worksheets
Create Date: 2026-12-27
"""

from collections.abc import Sequence

from alembic import op
import sqlalchemy as sa

revision: str = "0003_curriculum_and_engine"
down_revision: str | Sequence[str] | None = "0002_questions_and_worksheets"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "boards",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("board_type", sa.String(length=32), nullable=False),
        sa.Column("country", sa.String(length=64), nullable=False),
        sa.Column("state", sa.String(length=80), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_boards_code", "boards", ["code"], unique=True)

    op.create_table(
        "grades",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("grade_number", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=48), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("grade_number"),
    )
    op.create_index("ix_grades_grade_number", "grades", ["grade_number"], unique=True)

    op.create_table(
        "streams",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=80), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_streams_code", "streams", ["code"], unique=True)

    op.create_table(
        "subjects",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("code", sa.String(length=48), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("name_local", sa.String(length=160), nullable=True),
        sa.Column("subject_category", sa.String(length=64), nullable=False),
        sa.Column("engine_key", sa.String(length=48), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_subjects_code", "subjects", ["code"], unique=True)

    op.create_table(
        "skills",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("code"),
    )
    op.create_index("ix_skills_code", "skills", ["code"], unique=True)

    op.create_table(
        "curriculum_versions",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("board_id", sa.String(length=64), nullable=False),
        sa.Column("academic_year", sa.String(length=32), nullable=False),
        sa.Column("version", sa.String(length=32), nullable=False),
        sa.Column("source_institution", sa.String(length=180), nullable=True),
        sa.Column("source_reference", sa.String(length=300), nullable=True),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["board_id"], ["boards.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("board_id", "academic_year", "version", name="uq_board_year_version"),
    )
    op.create_index("ix_curriculum_versions_board_id", "curriculum_versions", ["board_id"])

    op.create_table(
        "board_subjects",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("board_id", sa.String(length=64), nullable=False),
        sa.Column("curriculum_version_id", sa.String(length=64), nullable=False),
        sa.Column("grade_id", sa.String(length=64), nullable=False),
        sa.Column("stream_id", sa.String(length=64), nullable=True),
        sa.Column("subject_id", sa.String(length=64), nullable=False),
        sa.Column("availability_status", sa.String(length=24), nullable=False),
        sa.Column("coverage_status", sa.String(length=24), nullable=False),
        sa.Column("source_reference", sa.String(length=300), nullable=True),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["board_id"], ["boards.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["curriculum_version_id"], ["curriculum_versions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["grade_id"], ["grades.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["stream_id"], ["streams.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_board_subjects_board_id", "board_subjects", ["board_id"])
    op.create_index("ix_board_subjects_curriculum_version_id", "board_subjects", ["curriculum_version_id"])
    op.create_index("ix_board_subjects_grade_id", "board_subjects", ["grade_id"])
    op.create_index("ix_board_subjects_stream_id", "board_subjects", ["stream_id"])
    op.create_index("ix_board_subjects_subject_id", "board_subjects", ["subject_id"])
    op.create_index(
        "ix_board_subjects_lookup",
        "board_subjects",
        ["board_id", "grade_id", "stream_id", "subject_id"],
    )

    op.create_table(
        "chapters",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("board_subject_id", sa.String(length=64), nullable=False),
        sa.Column("chapter_number", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=220), nullable=False),
        sa.Column("name_local", sa.String(length=220), nullable=True),
        sa.Column("source_reference", sa.String(length=300), nullable=True),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.ForeignKeyConstraint(["board_subject_id"], ["board_subjects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("board_subject_id", "chapter_number", name="uq_board_subject_chapter_num"),
    )
    op.create_index("ix_chapters_board_subject_id", "chapters", ["board_subject_id"])

    op.create_table(
        "topics",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("chapter_id", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=220), nullable=False),
        sa.Column("name_local", sa.String(length=220), nullable=True),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.ForeignKeyConstraint(["chapter_id"], ["chapters.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_topics_chapter_id", "topics", ["chapter_id"])

    op.create_table(
        "learning_outcomes",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("topic_id", sa.String(length=64), nullable=False),
        sa.Column("code", sa.String(length=80), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("cognitive_level", sa.String(length=32), nullable=False),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("topic_id", "code", name="uq_topic_learning_outcome_code"),
    )
    op.create_index("ix_learning_outcomes_topic_id", "learning_outcomes", ["topic_id"])
    op.create_index("ix_learning_outcomes_code", "learning_outcomes", ["code"])

    op.create_table(
        "learning_outcome_skills",
        sa.Column("learning_outcome_id", sa.String(length=64), nullable=False),
        sa.Column("skill_id", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(["learning_outcome_id"], ["learning_outcomes.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["skill_id"], ["skills.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("learning_outcome_id", "skill_id"),
    )

    op.create_table(
        "question_templates",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("subject_id", sa.String(length=64), nullable=False),
        sa.Column("question_type", sa.String(length=32), nullable=False),
        sa.Column("generator_type", sa.String(length=32), nullable=False),
        sa.Column("template_definition", sa.JSON(), nullable=False),
        sa.Column("validation_rules", sa.JSON(), nullable=False),
        sa.Column("difficulty", sa.String(length=24), nullable=False),
        sa.Column("cognitive_level", sa.String(length=32), nullable=False),
        sa.Column("min_grade", sa.Integer(), nullable=False),
        sa.Column("max_grade", sa.Integer(), nullable=False),
        sa.Column("board_code", sa.String(length=32), nullable=True),
        sa.Column("is_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("version", sa.String(length=24), nullable=False),
        sa.Column("source_reference", sa.String(length=300), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_question_templates_subject_id", "question_templates", ["subject_id"])
    op.create_index(
        "ix_question_templates_lookup",
        "question_templates",
        ["subject_id", "question_type", "difficulty"],
    )

    op.create_table(
        "verified_contents",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("topic_id", sa.String(length=64), nullable=True),
        sa.Column("subject_code", sa.String(length=48), nullable=False),
        sa.Column("content_type", sa.String(length=48), nullable=False),
        sa.Column("content", sa.JSON(), nullable=False),
        sa.Column("min_grade", sa.Integer(), nullable=False),
        sa.Column("max_grade", sa.Integer(), nullable=False),
        sa.Column("difficulty", sa.String(length=24), nullable=False),
        sa.Column("source_reference", sa.String(length=300), nullable=False),
        sa.Column("verification_status", sa.String(length=24), nullable=False),
        sa.Column("academic_year", sa.String(length=32), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_verified_contents_topic_id", "verified_contents", ["topic_id"])
    op.create_index("ix_verified_contents_subject_code", "verified_contents", ["subject_code"])

    op.create_table(
        "curriculum_import_logs",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("pack_name", sa.String(length=180), nullable=False),
        sa.Column("pack_version", sa.String(length=48), nullable=False),
        sa.Column("source_format", sa.String(length=16), nullable=False),
        sa.Column("records_created", sa.Integer(), nullable=False),
        sa.Column("records_updated", sa.Integer(), nullable=False),
        sa.Column("records_skipped", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    with op.batch_alter_table("assessments") as batch_op:
        batch_op.add_column(sa.Column("board_id", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("curriculum_version_id", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("grade_id", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("stream_id", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("subject_id", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("chapter_id", sa.String(length=64), nullable=True))
        batch_op.add_column(sa.Column("topic_id", sa.String(length=64), nullable=True))
        batch_op.add_column(
            sa.Column(
                "question_types",
                sa.JSON(),
                nullable=False,
                server_default='["mcq_single"]',
            )
        )
        batch_op.add_column(
            sa.Column(
                "bloom_distribution",
                sa.JSON(),
                nullable=False,
                server_default="{}",
            )
        )
        batch_op.add_column(sa.Column("generation_seed", sa.Integer(), nullable=True))
        batch_op.create_foreign_key("fk_assessments_board", "boards", ["board_id"], ["id"], ondelete="SET NULL")
        batch_op.create_foreign_key(
            "fk_assessments_cv", "curriculum_versions", ["curriculum_version_id"], ["id"], ondelete="SET NULL"
        )
        batch_op.create_foreign_key("fk_assessments_grade", "grades", ["grade_id"], ["id"], ondelete="SET NULL")
        batch_op.create_foreign_key("fk_assessments_stream", "streams", ["stream_id"], ["id"], ondelete="SET NULL")
        batch_op.create_foreign_key("fk_assessments_subject", "subjects", ["subject_id"], ["id"], ondelete="SET NULL")
        batch_op.create_foreign_key("fk_assessments_chapter", "chapters", ["chapter_id"], ["id"], ondelete="SET NULL")
        batch_op.create_foreign_key("fk_assessments_topic", "topics", ["topic_id"], ["id"], ondelete="SET NULL")

    with op.batch_alter_table("assessment_questions") as batch_op:
        batch_op.add_column(
            sa.Column(
                "question_type",
                sa.String(length=32),
                nullable=False,
                server_default="mcq_single",
            )
        )
        batch_op.alter_column(
            "correct_option",
            existing_type=sa.String(length=1),
            type_=sa.String(length=16),
            existing_nullable=False,
        )
        batch_op.add_column(
            sa.Column(
                "cognitive_level",
                sa.String(length=32),
                nullable=False,
                server_default="understanding",
            )
        )
        batch_op.add_column(sa.Column("answer_data", sa.JSON(), nullable=True))
        batch_op.add_column(sa.Column("provenance", sa.JSON(), nullable=True))

    op.create_table(
        "generation_runs",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("assessment_id", sa.String(length=64), nullable=False),
        sa.Column("curriculum_version_id", sa.String(length=64), nullable=True),
        sa.Column("generator_version", sa.String(length=64), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("requested_count", sa.Integer(), nullable=False),
        sa.Column("generated_count", sa.Integer(), nullable=False),
        sa.Column("rejected_count", sa.Integer(), nullable=False),
        sa.Column("stats", sa.JSON(), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["assessment_id"], ["assessments.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["curriculum_version_id"], ["curriculum_versions.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_generation_runs_assessment_id", "generation_runs", ["assessment_id"])

    op.create_table(
        "question_sources",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("question_id", sa.String(length=64), nullable=False),
        sa.Column("template_id", sa.String(length=64), nullable=True),
        sa.Column("verified_content_id", sa.String(length=64), nullable=True),
        sa.Column("engine_key", sa.String(length=48), nullable=False),
        sa.Column("generation_method", sa.String(length=32), nullable=False),
        sa.Column("source_reference", sa.String(length=300), nullable=True),
        sa.ForeignKeyConstraint(["question_id"], ["assessment_questions.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["template_id"], ["question_templates.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["verified_content_id"], ["verified_contents.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_question_sources_question_id", "question_sources", ["question_id"])

    op.create_table(
        "question_history",
        sa.Column("id", sa.String(length=64), nullable=False),
        sa.Column("board_code", sa.String(length=32), nullable=True),
        sa.Column("curriculum_version", sa.String(length=32), nullable=True),
        sa.Column("grade_number", sa.Integer(), nullable=True),
        sa.Column("subject_code", sa.String(length=48), nullable=False),
        sa.Column("chapter_name", sa.String(length=220), nullable=True),
        sa.Column("topic_name", sa.String(length=220), nullable=True),
        sa.Column("skill", sa.String(length=160), nullable=True),
        sa.Column("question_hash", sa.String(length=64), nullable=False),
        sa.Column("normalized_prompt", sa.Text(), nullable=False),
        sa.Column("assessment_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["assessment_id"], ["assessments.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_question_history_subject_code", "question_history", ["subject_code"])
    op.create_index("ix_question_history_question_hash", "question_history", ["question_hash"])
    op.create_index(
        "ix_question_history_scope",
        "question_history",
        ["board_code", "grade_number", "subject_code", "question_hash"],
    )


def downgrade() -> None:
    op.drop_index("ix_question_history_scope", table_name="question_history")
    op.drop_index("ix_question_history_question_hash", table_name="question_history")
    op.drop_index("ix_question_history_subject_code", table_name="question_history")
    op.drop_table("question_history")

    op.drop_index("ix_question_sources_question_id", table_name="question_sources")
    op.drop_table("question_sources")

    op.drop_index("ix_generation_runs_assessment_id", table_name="generation_runs")
    op.drop_table("generation_runs")

    with op.batch_alter_table("assessment_questions") as batch_op:
        batch_op.drop_column("provenance")
        batch_op.drop_column("answer_data")
        batch_op.drop_column("cognitive_level")
        batch_op.alter_column(
            "correct_option",
            existing_type=sa.String(length=16),
            type_=sa.String(length=1),
            existing_nullable=False,
        )
        batch_op.drop_column("question_type")

    with op.batch_alter_table("assessments") as batch_op:
        batch_op.drop_constraint("fk_assessments_topic", type_="foreignkey")
        batch_op.drop_constraint("fk_assessments_chapter", type_="foreignkey")
        batch_op.drop_constraint("fk_assessments_subject", type_="foreignkey")
        batch_op.drop_constraint("fk_assessments_stream", type_="foreignkey")
        batch_op.drop_constraint("fk_assessments_grade", type_="foreignkey")
        batch_op.drop_constraint("fk_assessments_cv", type_="foreignkey")
        batch_op.drop_constraint("fk_assessments_board", type_="foreignkey")
        batch_op.drop_column("generation_seed")
        batch_op.drop_column("bloom_distribution")
        batch_op.drop_column("question_types")
        batch_op.drop_column("topic_id")
        batch_op.drop_column("chapter_id")
        batch_op.drop_column("subject_id")
        batch_op.drop_column("stream_id")
        batch_op.drop_column("grade_id")
        batch_op.drop_column("curriculum_version_id")
        batch_op.drop_column("board_id")

    op.drop_table("curriculum_import_logs")
    op.drop_index("ix_verified_contents_subject_code", table_name="verified_contents")
    op.drop_index("ix_verified_contents_topic_id", table_name="verified_contents")
    op.drop_table("verified_contents")
    op.drop_index("ix_question_templates_lookup", table_name="question_templates")
    op.drop_index("ix_question_templates_subject_id", table_name="question_templates")
    op.drop_table("question_templates")
    op.drop_table("learning_outcome_skills")
    op.drop_index("ix_learning_outcomes_code", table_name="learning_outcomes")
    op.drop_index("ix_learning_outcomes_topic_id", table_name="learning_outcomes")
    op.drop_table("learning_outcomes")
    op.drop_index("ix_topics_chapter_id", table_name="topics")
    op.drop_table("topics")
    op.drop_index("ix_chapters_board_subject_id", table_name="chapters")
    op.drop_table("chapters")
    op.drop_index("ix_board_subjects_lookup", table_name="board_subjects")
    op.drop_index("ix_board_subjects_subject_id", table_name="board_subjects")
    op.drop_index("ix_board_subjects_stream_id", table_name="board_subjects")
    op.drop_index("ix_board_subjects_grade_id", table_name="board_subjects")
    op.drop_index("ix_board_subjects_curriculum_version_id", table_name="board_subjects")
    op.drop_index("ix_board_subjects_board_id", table_name="board_subjects")
    op.drop_table("board_subjects")
    op.drop_index("ix_curriculum_versions_board_id", table_name="curriculum_versions")
    op.drop_table("curriculum_versions")
    op.drop_index("ix_skills_code", table_name="skills")
    op.drop_table("skills")
    op.drop_index("ix_subjects_code", table_name="subjects")
    op.drop_table("subjects")
    op.drop_index("ix_streams_code", table_name="streams")
    op.drop_table("streams")
    op.drop_index("ix_grades_grade_number", table_name="grades")
    op.drop_table("grades")
    op.drop_index("ix_boards_code", table_name="boards")
    op.drop_table("boards")
