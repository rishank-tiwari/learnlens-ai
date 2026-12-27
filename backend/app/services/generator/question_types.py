"""Question-type registry describing all supported assessment question formats."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class QuestionTypeSpec:
    code: str
    label: str
    description: str
    objective: bool
    supports_pdf_bubbles: bool
    default_options_count: int


QUESTION_TYPES: dict[str, QuestionTypeSpec] = {
    "mcq_single": QuestionTypeSpec(
        code="mcq_single",
        label="Single-Answer MCQ",
        description="Four choices (A–D) with one unambiguous correct answer.",
        objective=True,
        supports_pdf_bubbles=True,
        default_options_count=4,
    ),
    "mcq_multiple": QuestionTypeSpec(
        code="mcq_multiple",
        label="Multiple-Select MCQ",
        description="Four choices (A–D) where one or more choices may be correct.",
        objective=True,
        supports_pdf_bubbles=True,
        default_options_count=4,
    ),
    "true_false": QuestionTypeSpec(
        code="true_false",
        label="True / False",
        description="Binary statement evaluation (True or False).",
        objective=True,
        supports_pdf_bubbles=True,
        default_options_count=2,
    ),
    "fill_blank": QuestionTypeSpec(
        code="fill_blank",
        label="Fill in the Blanks",
        description="Complete the sentence or expression with the exact missing value/term.",
        objective=False,
        supports_pdf_bubbles=False,
        default_options_count=0,
    ),
    "short_answer": QuestionTypeSpec(
        code="short_answer",
        label="Short Answer",
        description="Concise 1–3 sentence written response with marking rubric notes.",
        objective=False,
        supports_pdf_bubbles=False,
        default_options_count=0,
    ),
    "numerical": QuestionTypeSpec(
        code="numerical",
        label="Numerical Answer",
        description="Exact computed numeric answer with optional unit.",
        objective=True,
        supports_pdf_bubbles=False,
        default_options_count=0,
    ),
    "match_following": QuestionTypeSpec(
        code="match_following",
        label="Match the Following",
        description="Pair items in Column A with corresponding definitions/values in Column B.",
        objective=True,
        supports_pdf_bubbles=False,
        default_options_count=0,
    ),
    "assertion_reason": QuestionTypeSpec(
        code="assertion_reason",
        label="Assertion & Reason",
        description="Evaluate an assertion (A) and reason (R) using standard board options A–D.",
        objective=True,
        supports_pdf_bubbles=True,
        default_options_count=4,
    ),
    "case_based": QuestionTypeSpec(
        code="case_based",
        label="Case-Based Question",
        description="Short real-world scenario followed by a targeted reasoning question.",
        objective=True,
        supports_pdf_bubbles=True,
        default_options_count=4,
    ),
    "passage_based": QuestionTypeSpec(
        code="passage_based",
        label="Passage Comprehension",
        description="Original reading passage followed by a comprehension question.",
        objective=True,
        supports_pdf_bubbles=True,
        default_options_count=4,
    ),
    "diagram_based": QuestionTypeSpec(
        code="diagram_based",
        label="Diagram-Based Question",
        description="Structured question referencing a verified visual asset.",
        objective=True,
        supports_pdf_bubbles=True,
        default_options_count=4,
    ),
    "application": QuestionTypeSpec(
        code="application",
        label="Application Problem",
        description="Real-life contextual problem requiring multi-step conceptual application.",
        objective=True,
        supports_pdf_bubbles=True,
        default_options_count=4,
    ),
}

ALL_QUESTION_TYPE_CODES = tuple(QUESTION_TYPES.keys())


def is_valid_question_type(code: str) -> bool:
    return code.strip().lower() in QUESTION_TYPES


def list_question_type_specs() -> list[dict[str, object]]:
    return [
        {
            "code": spec.code,
            "label": spec.label,
            "description": spec.description,
            "objective": spec.objective,
            "supports_pdf_bubbles": spec.supports_pdf_bubbles,
            "default_options_count": spec.default_options_count,
        }
        for spec in QUESTION_TYPES.values()
    ]
