"""Dependency-injected registry mapping subject configurations to modular engines."""

from __future__ import annotations

from app.services.generator.base import (
    GenerationConfig,
    QuestionGenerator,
    UnsupportedCurriculumError,
)
from app.services.generator.engines.computer_science import ComputerScienceEngine
from app.services.generator.engines.english import EnglishEngine
from app.services.generator.engines.evs import EVSEngine
from app.services.generator.engines.general_knowledge import GeneralKnowledgeEngine
from app.services.generator.engines.hindi import HindiEngine
from app.services.generator.engines.mathematics import MathematicsEngine
from app.services.generator.engines.science import ScienceEngine
from app.services.generator.engines.social_studies import SocialStudiesEngine


class GeneratorRegistry:
    """Resolves a matching QuestionGenerator without monolithic conditionals."""

    def __init__(self, engines: list[QuestionGenerator] | None = None) -> None:
        self._engines: dict[str, QuestionGenerator] = {}
        self._ordered_keys: list[str] = []
        for engine in engines or []:
            self.register(engine)

    def register(self, engine: QuestionGenerator) -> None:
        self._engines[engine.engine_key] = engine
        if engine.engine_key not in self._ordered_keys:
            self._ordered_keys.append(engine.engine_key)

    def list_engines(self) -> list[dict[str, object]]:
        return [
            {
                "engine_key": self._engines[key].engine_key,
                "supported_question_types": list(self._engines[key].supported_question_types),
            }
            for key in self._ordered_keys
        ]

    def get_by_key(self, engine_key: str) -> QuestionGenerator | None:
        return self._engines.get(engine_key)

    def resolve(self, config: GenerationConfig) -> QuestionGenerator:
        # 1. Exact key match first
        exact = self._engines.get(config.engine_key)
        if exact is not None:
            return exact
        # 2. First non-fallback engine claiming support
        for key in self._ordered_keys:
            if key == "general_knowledge":
                continue
            engine = self._engines[key]
            if engine.supports(config):
                return engine
        # 3. Safe fallback only for GK/unmatched general awareness subjects
        if "general" in config.subject.lower() or "gk" in config.subject.lower():
            gk = self._engines.get("general_knowledge")
            if gk is not None:
                return gk
        raise UnsupportedCurriculumError(
            f"No question generator is registered yet for '{config.subject}'. "
            "Try Mathematics, Science, English, Hindi, Social Studies, EVS, Computer Science, or General Knowledge."
        )


def build_default_registry() -> GeneratorRegistry:
    return GeneratorRegistry(
        [
            MathematicsEngine(),
            ScienceEngine(),
            EnglishEngine(),
            HindiEngine(),
            SocialStudiesEngine(),
            EVSEngine(),
            ComputerScienceEngine(),
            GeneralKnowledgeEngine(),
        ]
    )
