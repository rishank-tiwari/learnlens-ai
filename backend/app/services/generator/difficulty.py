"""Standardized 5-level difficulty and Bloom's taxonomy helpers."""

from __future__ import annotations

DIFFICULTY_LEVELS = ("very_easy", "easy", "medium", "hard", "very_hard")
LEGACY_DIFFICULTY_MAP = {
    "foundational": "easy",
    "balanced": "medium",
    "challenging": "hard",
}
ALL_ACCEPTED_DIFFICULTIES = set(DIFFICULTY_LEVELS) | set(LEGACY_DIFFICULTY_MAP.keys())

DIFFICULTY_LABELS = {
    "very_easy": "Very Easy",
    "easy": "Easy",
    "medium": "Medium",
    "hard": "Hard",
    "very_hard": "Very Hard",
    "foundational": "Easy (Foundational)",
    "balanced": "Medium (Balanced)",
    "challenging": "Hard (Challenging)",
}

BLOOM_LEVELS = (
    "recall",
    "understanding",
    "application",
    "analysis",
    "reasoning",
    "higher_order_thinking",
)

DIFFICULTY_TO_DEFAULT_BLOOM = {
    "very_easy": "recall",
    "easy": "understanding",
    "medium": "application",
    "hard": "analysis",
    "very_hard": "higher_order_thinking",
}


def normalize_difficulty(value: str | None) -> str:
    """Normalize legacy or 5-tier difficulty into canonical very_easy..very_hard."""
    raw = (value or "medium").strip().lower()
    if raw in DIFFICULTY_LEVELS:
        return raw
    return LEGACY_DIFFICULTY_MAP.get(raw, "medium")


def difficulty_to_numeric_band(difficulty: str) -> tuple[int, int]:
    """Return a rough cognitive complexity band (1..5)."""
    norm = normalize_difficulty(difficulty)
    return {
        "very_easy": (1, 1),
        "easy": (1, 2),
        "medium": (2, 3),
        "hard": (3, 4),
        "very_hard": (4, 5),
    }[norm]


def default_bloom_for_difficulty(difficulty: str) -> str:
    return DIFFICULTY_TO_DEFAULT_BLOOM.get(normalize_difficulty(difficulty), "understanding")
