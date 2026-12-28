"""Curriculum hierarchy, templates, verified content, and import audit ORM models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid4()}"


class Board(Base):
    """School education board registry (e.g., CBSE, GSEB, MSBSHSE, CISCE)."""

    __tablename__ = "boards"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("brd"))
    code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    board_type: Mapped[str] = mapped_column(String(32), nullable=False)  # national | state | private
    country: Mapped[str] = mapped_column(String(64), nullable=False, default="India")
    state: Mapped[str | None] = mapped_column(String(80), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)

    curriculum_versions: Mapped[list[CurriculumVersion]] = relationship(
        "CurriculumVersion", back_populates="board", cascade="all, delete-orphan"
    )
    board_subjects: Mapped[list[BoardSubject]] = relationship(
        "BoardSubject", back_populates="board", cascade="all, delete-orphan"
    )


class CurriculumVersion(Base):
    """Versioned curriculum/syllabus definition for a board and academic year."""

    __tablename__ = "curriculum_versions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("cvr"))
    board_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("boards.id", ondelete="CASCADE"), nullable=False, index=True
    )
    academic_year: Mapped[str] = mapped_column(String(32), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False, default="1.0")
    source_institution: Mapped[str | None] = mapped_column(String(180), nullable=True)
    source_reference: Mapped[str | None] = mapped_column(String(300), nullable=True)
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="IN_PROGRESS"
    )  # NOT_AVAILABLE | IN_PROGRESS | IMPORTED | VERIFIED | OUTDATED
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    board: Mapped[Board] = relationship("Board", back_populates="curriculum_versions")

    __table_args__ = (
        UniqueConstraint("board_id", "academic_year", "version", name="uq_board_year_version"),
    )


class Grade(Base):
    """Grade registry supporting Classes 1 through 12."""

    __tablename__ = "grades"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("grd"))
    grade_number: Mapped[int] = mapped_column(Integer, nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(48), nullable=False)


class Stream(Base):
    """Senior-secondary academic stream registry (Classes 11-12 only)."""

    __tablename__ = "streams"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("str"))
    code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(80), nullable=False)


class Subject(Base):
    """Master subject registry mapped to generation engine keys."""

    __tablename__ = "subjects"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("sbj"))
    code: Mapped[str] = mapped_column(String(48), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    name_local: Mapped[str | None] = mapped_column(String(160), nullable=True)
    subject_category: Mapped[str] = mapped_column(String(64), nullable=False, default="core")
    engine_key: Mapped[str] = mapped_column(String(48), nullable=False, default="general_knowledge")


class BoardSubject(Base):
    """Maps a subject to a board, curriculum version, grade, and optional stream."""

    __tablename__ = "board_subjects"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("bsb"))
    board_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("boards.id", ondelete="CASCADE"), nullable=False, index=True
    )
    curriculum_version_id: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("curriculum_versions.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    grade_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("grades.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stream_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("streams.id", ondelete="SET NULL"), nullable=True, index=True
    )
    subject_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    availability_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="available"
    )  # available | planned | unavailable
    coverage_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="NOT_AVAILABLE"
    )  # NOT_AVAILABLE | IN_PROGRESS | IMPORTED | VERIFIED | OUTDATED
    source_reference: Mapped[str | None] = mapped_column(String(300), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    board: Mapped[Board] = relationship("Board", back_populates="board_subjects")
    curriculum_version: Mapped[CurriculumVersion] = relationship("CurriculumVersion")
    grade: Mapped[Grade] = relationship("Grade")
    stream: Mapped[Stream | None] = relationship("Stream")
    subject: Mapped[Subject] = relationship("Subject")
    chapters: Mapped[list[Chapter]] = relationship(
        "Chapter", back_populates="board_subject", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_board_subjects_lookup", "board_id", "grade_id", "stream_id", "subject_id"),
    )


class Chapter(Base):
    """Curriculum chapter attached to a board/grade/subject mapping."""

    __tablename__ = "chapters"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("chp"))
    board_subject_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("board_subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    chapter_number: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(220), nullable=False)
    name_local: Mapped[str | None] = mapped_column(String(220), nullable=True)
    source_reference: Mapped[str | None] = mapped_column(String(300), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="IN_PROGRESS"
    )
    verified_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source_document: Mapped[str | None] = mapped_column(String(300), nullable=True)
    page_references: Mapped[str | None] = mapped_column(String(120), nullable=True)
    curriculum_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    official_source_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("official_sources.id", ondelete="SET NULL"), nullable=True
    )

    board_subject: Mapped[BoardSubject] = relationship("BoardSubject", back_populates="chapters")
    topics: Mapped[list[Topic]] = relationship(
        "Topic", back_populates="chapter", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("board_subject_id", "chapter_number", name="uq_board_subject_chapter_num"),
    )


class Topic(Base):
    """Topic under a curriculum chapter."""

    __tablename__ = "topics"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("top"))
    chapter_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("chapters.id", ondelete="CASCADE"), nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(220), nullable=False)
    name_local: Mapped[str | None] = mapped_column(String(220), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="IN_PROGRESS"
    )
    verified_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source_document: Mapped[str | None] = mapped_column(String(300), nullable=True)
    page_references: Mapped[str | None] = mapped_column(String(120), nullable=True)
    curriculum_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    official_source_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("official_sources.id", ondelete="SET NULL"), nullable=True
    )

    chapter: Mapped[Chapter] = relationship("Chapter", back_populates="topics")
    learning_outcomes: Mapped[list[LearningOutcome]] = relationship(
        "LearningOutcome", back_populates="topic", cascade="all, delete-orphan"
    )
    verified_contents: Mapped[list[VerifiedContent]] = relationship(
        "VerifiedContent", back_populates="topic"
    )


class Skill(Base):
    """Reusable pedagogical skill descriptor."""

    __tablename__ = "skills"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("skl"))
    code: Mapped[str] = mapped_column(String(80), nullable=False, unique=True, index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)


class LearningOutcome(Base):
    """Learning outcome tied to a topic and mapped to one or more skills."""

    __tablename__ = "learning_outcomes"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("lro"))
    topic_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("topics.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    cognitive_level: Mapped[str] = mapped_column(String(32), nullable=False, default="understanding")
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="IN_PROGRESS"
    )
    verified_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    source_document: Mapped[str | None] = mapped_column(String(300), nullable=True)
    page_references: Mapped[str | None] = mapped_column(String(120), nullable=True)
    curriculum_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    official_source_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("official_sources.id", ondelete="SET NULL"), nullable=True
    )

    topic: Mapped[Topic] = relationship("Topic", back_populates="learning_outcomes")
    skill_links: Mapped[list[LearningOutcomeSkill]] = relationship(
        "LearningOutcomeSkill", back_populates="learning_outcome", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("topic_id", "code", name="uq_topic_learning_outcome_code"),
    )


class LearningOutcomeSkill(Base):
    """Many-to-many link between learning outcomes and skills."""

    __tablename__ = "learning_outcome_skills"

    learning_outcome_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("learning_outcomes.id", ondelete="CASCADE"), primary_key=True
    )
    skill_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("skills.id", ondelete="CASCADE"), primary_key=True
    )

    learning_outcome: Mapped[LearningOutcome] = relationship(
        "LearningOutcome", back_populates="skill_links"
    )
    skill: Mapped[Skill] = relationship("Skill")


class QuestionTemplate(Base):
    """Safe, declarative JSON question template (no eval or executable code)."""

    __tablename__ = "question_templates"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("tpl"))
    subject_id: Mapped[str] = mapped_column(
        String(64), ForeignKey("subjects.id", ondelete="CASCADE"), nullable=False, index=True
    )
    question_type: Mapped[str] = mapped_column(String(32), nullable=False, default="mcq_single")
    generator_type: Mapped[str] = mapped_column(String(32), nullable=False, default="template")
    template_definition: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    validation_rules: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False, default=dict)
    difficulty: Mapped[str] = mapped_column(String(24), nullable=False, default="medium")
    cognitive_level: Mapped[str] = mapped_column(String(32), nullable=False, default="understanding")
    min_grade: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    max_grade: Mapped[int] = mapped_column(Integer, nullable=False, default=12)
    board_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    version: Mapped[str] = mapped_column(String(24), nullable=False, default="1.0")
    source_reference: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    subject: Mapped[Subject] = relationship("Subject")

    __table_args__ = (
        Index("ix_question_templates_lookup", "subject_id", "question_type", "difficulty"),
    )


class VerifiedContent(Base):
    """Structured, sourced educational fact/concept/passage for content-based generation."""

    __tablename__ = "verified_contents"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("vct"))
    topic_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("topics.id", ondelete="SET NULL"), nullable=True, index=True
    )
    subject_code: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    content_type: Mapped[str] = mapped_column(String(48), nullable=False)
    content: Mapped[dict[str, Any]] = mapped_column(JSON, nullable=False)
    min_grade: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    max_grade: Mapped[int] = mapped_column(Integer, nullable=False, default=12)
    difficulty: Mapped[str] = mapped_column(String(24), nullable=False, default="medium")
    source_reference: Mapped[str] = mapped_column(String(300), nullable=False)
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="IMPORTED"
    )
    academic_year: Mapped[str] = mapped_column(String(32), nullable=False, default="2026-2027")
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    topic: Mapped[Topic | None] = relationship("Topic", back_populates="verified_contents")


class CurriculumImportLog(Base):
    """Audit trail for curriculum pack JSON/CSV imports."""

    __tablename__ = "curriculum_import_logs"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("imp"))
    pack_name: Mapped[str] = mapped_column(String(180), nullable=False)
    pack_version: Mapped[str] = mapped_column(String(48), nullable=False, default="1.0")
    source_format: Mapped[str] = mapped_column(String(16), nullable=False, default="json")
    records_created: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_updated: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    records_skipped: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="completed")
    summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    imported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)


class OfficialSource(Base):
    """Authoritative official source document/portal registry (never fabricated)."""

    __tablename__ = "official_sources"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("src"))
    board_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("boards.id", ondelete="SET NULL"), nullable=True, index=True
    )
    institution: Mapped[str] = mapped_column(String(180), nullable=False)
    document_title: Mapped[str] = mapped_column(String(260), nullable=False)
    source_url: Mapped[str] = mapped_column(String(500), nullable=False)
    academic_year: Mapped[str] = mapped_column(String(64), nullable=False)
    grade_range: Mapped[str] = mapped_column(String(32), nullable=False, default="1-12")
    subject_code: Mapped[str | None] = mapped_column(String(48), nullable=True)
    document_type: Mapped[str] = mapped_column(
        String(48), nullable=False, default="portal"
    )  # syllabus | textbook | learning_outcomes | portal | curriculum_framework
    publication_year: Mapped[str | None] = mapped_column(String(16), nullable=True)
    curriculum_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    language: Mapped[str | None] = mapped_column(String(48), nullable=True)
    last_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    local_file_path: Mapped[str | None] = mapped_column(String(400), nullable=True)
    sha256_checksum: Mapped[str | None] = mapped_column(String(64), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="IN_PROGRESS"
    )
    verified_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)

    __table_args__ = (
        UniqueConstraint("institution", "document_title", "academic_year", name="uq_official_source_identity"),
    )


class CurriculumExtractionItem(Base):
    """Staging queue for PDF/JSON/CSV extracted curriculum items awaiting human review."""

    __tablename__ = "curriculum_extraction_items"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: _new_id("ext"))
    official_source_id: Mapped[str | None] = mapped_column(
        String(64), ForeignKey("official_sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    board_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    grade_number: Mapped[int] = mapped_column(Integer, nullable=False)
    subject_code: Mapped[str] = mapped_column(String(48), nullable=False)
    chapter_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    chapter_name: Mapped[str | None] = mapped_column(String(220), nullable=True)
    topic_name: Mapped[str | None] = mapped_column(String(220), nullable=True)
    learning_outcome_code: Mapped[str | None] = mapped_column(String(80), nullable=True)
    learning_outcome_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    skill_name: Mapped[str | None] = mapped_column(String(180), nullable=True)
    academic_year: Mapped[str] = mapped_column(String(32), nullable=False, default="2026-2027")
    source_document: Mapped[str] = mapped_column(String(300), nullable=False)
    page_references: Mapped[str | None] = mapped_column(String(120), nullable=True)
    raw_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    extraction_method: Mapped[str] = mapped_column(String(32), nullable=False, default="pdf_text")
    needs_human_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    review_status: Mapped[str] = mapped_column(
        String(24), nullable=False, default="pending_review"
    )  # pending_review | approved | rejected
    reviewed_by: Mapped[str | None] = mapped_column(String(120), nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=_utc_now)
