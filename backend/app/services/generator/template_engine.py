"""Safe declarative JSON template renderer (zero eval / exec)."""

from __future__ import annotations

import re
from typing import Any

from app.services.generator.base import GenerationError

_PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")
_FORBIDDEN_PATTERNS = re.compile(r"(__import__|eval\s*\(|exec\s*\(|open\s*\(|os\.|subprocess)")


def validate_template_definition(defn: dict[str, Any]) -> list[str]:
    """Validate that a template JSON contains only safe declarative fields."""
    errors: list[str] = []
    if not isinstance(defn, dict):
        return ["Template definition must be a JSON object."]
    raw_str = str(defn)
    if _FORBIDDEN_PATTERNS.search(raw_str):
        errors.append("Template contains disallowed executable-like tokens.")
    prompt = defn.get("prompt")
    if not isinstance(prompt, str) or len(prompt.strip()) < 5:
        errors.append("Template requires a non-empty 'prompt' string.")
    answer = defn.get("answer")
    if answer is None:
        errors.append("Template requires an 'answer' value.")
    return errors


def render_safe_template(template_text: str, values: dict[str, Any]) -> str:
    """Replace simple {variable} placeholders strictly using dictionary lookups."""
    if _FORBIDDEN_PATTERNS.search(template_text):
        raise GenerationError("Unsafe pattern rejected in question template.")

    def _replace(match: re.Match[str]) -> str:
        key = match.group(1)
        if key not in values:
            raise GenerationError(f"Template placeholder '{{{key}}}' has no supplied value.")
        return str(values[key])

    return _PLACEHOLDER_RE.sub(_replace, template_text)
