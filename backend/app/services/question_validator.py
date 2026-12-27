"""Deterministic universal question validation engine (independent from generation)."""

from __future__ import annotations

import ast
from collections import Counter
from fractions import Fraction
import math
import operator
import re

from app.models.assessment import Assessment
from app.models.assessment_question import AssessmentQuestion
from app.schemas.question import ValidationIssue, ValidationReport
from app.services.generator.base import normalize_prompt_text
from app.services.generator.difficulty import ALL_ACCEPTED_DIFFICULTIES
from app.services.generator.question_types import is_valid_question_type

VALID_OPTIONS = ("A", "B", "C", "D")
TF_OPTIONS = ("A", "B")

_SAFE_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.Pow: operator.pow,
}
_SAFE_UNARY = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}


def _safe_eval_arithmetic(expr: str) -> Fraction | float | None:
    """Evaluate strictly numeric AST expressions (+, -, *, /, **) without eval()."""
    try:
        tree = ast.parse(expr.strip(), mode="eval")
    except SyntaxError:
        return None

    def _walk(node: ast.AST) -> Fraction | float:
        if isinstance(node, ast.Expression):
            return _walk(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return Fraction(str(node.value)) if isinstance(node.value, float) else Fraction(node.value)
        if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_BINOPS:
            left = _walk(node.left)
            right = _walk(node.right)
            if isinstance(node.op, ast.Pow) and abs(float(right)) > 12:
                raise ValueError("Exponent too large")
            if isinstance(node.op, ast.Div) and right == 0:
                raise ValueError("Division by zero")
            return _SAFE_BINOPS[type(node.op)](left, right)
        if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_UNARY:
            return _SAFE_UNARY[type(node.op)](_walk(node.operand))
        raise ValueError("Disallowed expression node")

    try:
        return _walk(tree)
    except Exception:
        return None


def _parse_expected_numeric(raw: str) -> Fraction | float | None:
    text = str(raw).strip()
    if not text:
        return None
    if re.fullmatch(r"-?\d+/\d+", text):
        num, den = text.split("/")
        if int(den) == 0:
            return None
        return Fraction(int(num), int(den))
    try:
        return Fraction(text)
    except Exception:
        try:
            return float(text)
        except Exception:
            return None


def validate_assessment_questions(
    assessment: Assessment,
    questions: list[AssessmentQuestion],
) -> ValidationReport:
    """Validate persisted assessment questions across MCQ and non-MCQ formats."""
    issues: list[ValidationIssue] = []
    allowed_skills_map = {
        s.strip().lower(): s.strip()
        for s in (assessment.selected_skills or [])
        if s and s.strip()
    }
    skill_counts: Counter[str] = Counter()
    seen_question_texts: dict[str, int] = {}

    if len(questions) != assessment.question_count:
        issues.append(
            ValidationIssue(
                code="question_count_mismatch",
                severity="error",
                message=(
                    f"Expected {assessment.question_count} questions, "
                    f"but found {len(questions)}."
                ),
            )
        )

    for q in questions:
        order = q.question_order
        qid = q.id
        qtype = (getattr(q, "question_type", None) or "mcq_single").strip().lower()

        if not is_valid_question_type(qtype):
            issues.append(
                ValidationIssue(
                    code="unsupported_question_type",
                    severity="error",
                    message=f'Question {order} uses unsupported question type "{qtype}".',
                    question_order=order,
                    question_id=qid,
                )
            )
            qtype = "mcq_single"

        # 1. Question text & duplicate check (Unicode-safe for Devanagari Hindi)
        q_text = (q.question_text or "").strip()
        if len(q_text) < 5:
            issues.append(
                ValidationIssue(
                    code="empty_question_text",
                    severity="error",
                    message=f"Question {order} needs a clear question statement.",
                    question_order=order,
                    question_id=qid,
                )
            )
        else:
            norm = normalize_prompt_text(q_text)
            if norm in seen_question_texts:
                issues.append(
                    ValidationIssue(
                        code="duplicate_question",
                        severity="error",
                        message=f"Question {order} duplicates Question {seen_question_texts[norm]}.",
                        question_order=order,
                        question_id=qid,
                    )
                )
            else:
                seen_question_texts[norm] = order

        opts = q.options if isinstance(q.options, dict) else {}
        correct = (q.correct_option or "").strip()

        # 2. Format-specific option & answer validation
        if qtype in {"mcq_single", "assertion_reason", "case_based", "passage_based", "diagram_based", "application"}:
            correct_up = correct.upper()
            if set(opts.keys()) != set(VALID_OPTIONS):
                issues.append(
                    ValidationIssue(
                        code="invalid_option_count",
                        severity="error",
                        message=f"Question {order} must include exactly four options: A, B, C, and D.",
                        question_order=order,
                        question_id=qid,
                    )
                )
            else:
                seen_opt_values: dict[str, str] = {}
                for key in VALID_OPTIONS:
                    val = str(opts.get(key, "")).strip()
                    if not val:
                        issues.append(
                            ValidationIssue(
                                code="empty_option",
                                severity="error",
                                message=f"Question {order} option {key} cannot be empty.",
                                question_order=order,
                                question_id=qid,
                            )
                        )
                    else:
                        is_punc_q = ("punctuat" in q_text.lower() or "comma" in q_text.lower() or "quotation" in q_text.lower() or "capitalized" in q_text.lower())
                        norm_opt = re.sub(r"\s+", " ", val.strip()) if is_punc_q else (normalize_prompt_text(val) or val.lower())
                        if norm_opt in seen_opt_values:
                            issues.append(
                                ValidationIssue(
                                    code="duplicate_option",
                                    severity="error",
                                    message=f"Question {order} has duplicate answer text in options {seen_opt_values[norm_opt]} and {key}.",
                                    question_order=order,
                                    question_id=qid,
                                )
                            )
                        else:
                            seen_opt_values[norm_opt] = key

            if correct_up not in VALID_OPTIONS:
                issues.append(
                    ValidationIssue(
                        code="invalid_correct_option",
                        severity="error",
                        message=f"Question {order} must mark exactly one correct option (A, B, C, or D).",
                        question_order=order,
                        question_id=qid,
                    )
                )
            else:
                misc = q.misconception_mappings if isinstance(q.misconception_mappings, dict) else {}
                for key in VALID_OPTIONS:
                    if key == correct_up:
                        if str(misc.get(key, "")).strip():
                            issues.append(
                                ValidationIssue(
                                    code="misconception_on_correct_option",
                                    severity="error",
                                    message=f"Question {order} option {key} is marked correct, so it should not have a misconception note.",
                                    question_order=order,
                                    question_id=qid,
                                )
                            )
                    elif not str(misc.get(key, "")).strip():
                        issues.append(
                            ValidationIssue(
                                code="missing_misconception",
                                severity="error",
                                message=f"Question {order} option {key} (incorrect) needs a possible misconception explanation.",
                                question_order=order,
                                question_id=qid,
                            )
                        )
        elif qtype == "true_false":
            if set(opts.keys()) != set(TF_OPTIONS):
                issues.append(
                    ValidationIssue(
                        code="invalid_option_count",
                        severity="error",
                        message=f"Question {order} (True/False) must include options A and B.",
                        question_order=order,
                        question_id=qid,
                    )
                )
            if correct.upper() not in TF_OPTIONS:
                issues.append(
                    ValidationIssue(
                        code="invalid_correct_option",
                        severity="error",
                        message=f"Question {order} (True/False) must mark A or B as correct.",
                        question_order=order,
                        question_id=qid,
                    )
                )
        else:
            ans_data = getattr(q, "answer_data", None) or {}
            expected = str(ans_data.get("expected_answer", correct)).strip()
            if not expected:
                issues.append(
                    ValidationIssue(
                        code="missing_answer",
                        severity="error",
                        message=f"Question {order} is missing its expected answer.",
                        question_order=order,
                        question_id=qid,
                    )
                )

        # 3. Explanation
        if not (q.explanation or "").strip():
            issues.append(
                ValidationIssue(
                    code="missing_explanation",
                    severity="error",
                    message=f"Question {order} is missing an explanation for the correct answer.",
                    question_order=order,
                    question_id=qid,
                )
            )

        # 4. Skill validity
        skill_clean = (q.skill or "").strip()
        if not skill_clean:
            issues.append(
                ValidationIssue(
                    code="missing_skill",
                    severity="error",
                    message=f"Question {order} must be mapped to a skill.",
                    question_order=order,
                    question_id=qid,
                )
            )
        else:
            skill_counts[skill_clean] += 1
            if allowed_skills_map and skill_clean.lower() not in allowed_skills_map:
                issues.append(
                    ValidationIssue(
                        code="invalid_skill",
                        severity="error",
                        message=f'Question {order} skill "{skill_clean}" is not in the assessment\'s selected skills.',
                        question_order=order,
                        question_id=qid,
                    )
                )

        # 5. Difficulty validity (legacy + 5-tier)
        diff = (q.difficulty or "").strip().lower()
        if diff not in ALL_ACCEPTED_DIFFICULTIES:
            issues.append(
                ValidationIssue(
                    code="invalid_difficulty",
                    severity="error",
                    message=f'Question {order} has invalid difficulty "{q.difficulty}".',
                    question_order=order,
                    question_id=qid,
                )
            )

        # 6. Independent mathematical recomputation when math_expr metadata exists
        ans_data = getattr(q, "answer_data", None) or {}
        if isinstance(ans_data, dict) and ans_data.get("math_expr") and ans_data.get("expected_numeric") is not None:
            computed = _safe_eval_arithmetic(str(ans_data["math_expr"]))
            expected_num = _parse_expected_numeric(str(ans_data["expected_numeric"]))
            if computed is not None and expected_num is not None:
                if not math.isclose(float(computed), float(expected_num), rel_tol=1e-6, abs_tol=1e-6):
                    issues.append(
                        ValidationIssue(
                            code="math_recomputation_mismatch",
                            severity="error",
                            message=(
                                f"Question {order} failed independent math check: "
                                f"computed {computed}, recorded {expected_num}."
                            ),
                            question_order=order,
                            question_id=qid,
                        )
                    )

        # 7. Provenance soft check
        prov = getattr(q, "provenance", None)
        if isinstance(prov, dict) and prov.get("method") == "verified_content" and not prov.get("source_reference"):
            issues.append(
                ValidationIssue(
                    code="missing_provenance",
                    severity="warning",
                    message=f"Question {order} lacks a recorded source reference.",
                    question_order=order,
                    question_id=qid,
                )
            )

    for skill in assessment.selected_skills or []:
        if skill.strip() and skill_counts.get(skill.strip(), 0) == 0:
            issues.append(
                ValidationIssue(
                    code="unused_skill",
                    severity="warning",
                    message=f'Skill "{skill}" has no questions mapped yet.',
                )
            )

    has_errors = any(issue.severity == "error" for issue in issues)
    return ValidationReport(
        is_valid=not has_errors,
        total_questions=len(questions),
        expected_count=assessment.question_count,
        skill_counts=dict(skill_counts),
        issues=issues,
    )
