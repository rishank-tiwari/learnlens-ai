"""Core contracts and errors for the universal question generation engine."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
import hashlib
import random
import re
from typing import Any

from app.core.exceptions import AppError


class GenerationError(AppError):
    """Safe, teacher-friendly error raised by the local generation engine."""

    def __init__(self, message: str, status_code: int = 422) -> None:
        super().__init__(message=message, status_code=status_code)


class TemplateExhaustedError(GenerationError):
    """Raised when unique fresh questions cannot meet the requested count."""

    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=422)


class UnsupportedCurriculumError(GenerationError):
    """Raised when no engine or curriculum mapping matches the requested config."""

    def __init__(self, message: str) -> None:
        super().__init__(message=message, status_code=400)


def normalize_prompt_text(text: str) -> str:
    """Unicode-safe normalization preserving Devanagari letters and word tokens."""
    lowered = text.strip().lower()
    # Keep word chars across scripts (including Devanagari combining marks \u0900-\u097F) and spaces.
    cleaned = re.sub(r"[^\w\s\u0900-\u097F]", "", lowered)
    return re.sub(r"\s+", " ", cleaned).strip()


def hash_prompt(text: str) -> str:
    return hashlib.sha256(normalize_prompt_text(text).encode("utf-8")).hexdigest()


def parse_grade_number(grade_text: str | int | None) -> int:
    """Extract numeric class 1..12 from values like 'Grade 5', 'Class 10', or 5."""
    if isinstance(grade_text, int):
        return max(1, min(12, grade_text))
    if not grade_text:
        return 5
    match = re.search(r"\b(1[0-2]|[1-9])\b", str(grade_text))
    if not match:
        return 5
    return int(match.group(1))


def make_mcq_options(
    rng: random.Random,
    correct_value: str,
    distractors: list[tuple[str, str]],
    *,
    preserve_case_and_punct: bool = False,
) -> tuple[dict[str, str], str, dict[str, str]]:
    """Shuffle correct answer with 3 unique distractors and return (options, correct_key, misconceptions)."""
    def _key(s: str) -> str:
        return re.sub(r"\s+", " ", s.strip()) if preserve_case_and_punct else (normalize_prompt_text(s) or s.lower())

    clean_correct = str(correct_value).strip()
    seen = {_key(clean_correct)}
    unique_distractors: list[tuple[str, str]] = []
    for text, misc in distractors:
        c_text = str(text).strip()
        if not c_text:
            continue
        norm = _key(c_text)
        if norm in seen:
            continue
        seen.add(norm)
        unique_distractors.append((c_text, misc.strip() or "Common conceptual confusion or calculation slip."))
        if len(unique_distractors) == 3:
            break

    if len(unique_distractors) < 3:
        raise GenerationError("Could not build four distinct answer choices for this item.")

    entries: list[tuple[str, bool, str]] = [(clean_correct, True, "")]
    for text, misc in unique_distractors:
        entries.append((text, False, misc))

    rng.shuffle(entries)
    keys = ("A", "B", "C", "D")
    options: dict[str, str] = {}
    misconceptions: dict[str, str] = {}
    correct_key = "A"
    for key, (text, is_correct, misc) in zip(keys, entries):
        options[key] = text
        misconceptions[key] = "" if is_correct else misc
        if is_correct:
            correct_key = key
    return options, correct_key, misconceptions


@dataclass
class GenerationConfig:
    """Curriculum-aware generation parameters (strictly non-PII)."""

    subject: str
    subject_code: str
    engine_key: str
    grade_number: int
    board_code: str = "CBSE"
    academic_year: str = "2026-2027"
    stream_code: str | None = None
    chapter_name: str | None = None
    topic_name: str | None = None
    skills: list[str] = field(default_factory=list)
    skill_allocations: list[dict[str, Any]] = field(default_factory=list)
    difficulty: str = "medium"
    question_count: int = 10
    question_types: list[str] = field(default_factory=lambda: ["mcq_single"])
    bloom_distribution: dict[str, int] = field(default_factory=dict)
    seed: int = 42
    allow_reuse: bool = False
    avoid_hashes: set[str] = field(default_factory=set)
    verified_contents: list[dict[str, Any]] = field(default_factory=list)
    templates: list[dict[str, Any]] = field(default_factory=list)


@dataclass
class GeneratedItem:
    """Normalized question produced by any subject engine."""

    question_text: str
    question_type: str
    options: dict[str, str]
    correct_option: str
    explanation: str
    skill: str
    difficulty: str
    cognitive_level: str
    misconception_mappings: dict[str, str]
    engine_key: str
    generation_method: str  # algorithmic | template | verified_content
    answer_data: dict[str, Any] = field(default_factory=dict)
    provenance: dict[str, Any] = field(default_factory=dict)
    template_id: str | None = None
    verified_content_id: str | None = None
    source_reference: str | None = None


@dataclass
class GenerationStats:
    seed: int
    requested_count: int
    generated_count: int
    rejected_count: int
    duplicates_skipped: int
    methods_used: dict[str, int] = field(default_factory=dict)
    question_types_used: dict[str, int] = field(default_factory=dict)
    exhausted: bool = False
    exhaustion_note: str | None = None


class QuestionGenerator(ABC):
    """Unified contract implemented by every modular subject engine."""

    engine_key: str = "base"
    supported_question_types: tuple[str, ...] = ("mcq_single",)

    @abstractmethod
    def supports(self, config: GenerationConfig) -> bool:
        """Return True if this engine handles the supplied configuration."""

    @abstractmethod
    def generate(
        self,
        config: GenerationConfig,
        count: int,
        rng: random.Random,
        target_skill: str | None = None,
        target_type: str | None = None,
    ) -> list[GeneratedItem]:
        """Generate candidate questions using deterministic/template/content logic."""

    def validate(self, item: GeneratedItem) -> list[str]:
        """Return list of engine-specific error strings (empty if valid)."""
        errors: list[str] = []
        if not item.question_text or len(item.question_text.strip()) < 5:
            errors.append("Question text is too short.")
        if not item.explanation or len(item.explanation.strip()) < 5:
            errors.append("Explanation is missing or too short.")
        return errors

    def generate_answer(self, item: GeneratedItem) -> str:
        """Return the canonical answer representation."""
        if item.question_type in {"mcq_single", "true_false", "assertion_reason", "case_based", "passage_based", "application"}:
            return item.correct_option
        if item.answer_data:
            return str(item.answer_data.get("expected_answer", item.correct_option))
        return item.correct_option

    def generate_explanation(self, item: GeneratedItem) -> str:
        return item.explanation
