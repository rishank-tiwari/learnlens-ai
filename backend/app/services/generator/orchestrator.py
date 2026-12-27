"""Central QuestionGenerationOrchestrator coordinating engines, history, and validation."""

from __future__ import annotations

from collections import Counter
import random

from app.services.generator.base import (
    GeneratedItem,
    GenerationConfig,
    GenerationStats,
    TemplateExhaustedError,
    hash_prompt,
)
from app.services.generator.registry import GeneratorRegistry, build_default_registry


class QuestionGenerationOrchestrator:
    """Runs bounded, seeded, duplicate-aware generation across modular subject engines."""

    def __init__(
        self,
        registry: GeneratorRegistry | None = None,
        max_attempts_multiplier: int = 12,
    ) -> None:
        self.registry = registry or build_default_registry()
        self.max_attempts_multiplier = max(3, max_attempts_multiplier)

    def _build_skill_plan(self, config: GenerationConfig, count: int) -> list[str]:
        if config.skill_allocations:
            plan: list[str] = []
            for entry in config.skill_allocations:
                sk = str(entry.get("skill", "")).strip()
                qty = int(entry.get("question_count", entry.get("questionCount", 0)))
                if sk and qty > 0:
                    plan.extend([sk] * qty)
            if len(plan) >= count:
                return plan[:count]
            skills = [s.strip() for s in config.skills if s.strip()] or [config.subject]
            while len(plan) < count:
                plan.append(skills[len(plan) % len(skills)])
            return plan

        skills = [s.strip() for s in config.skills if s.strip()] or [config.subject]
        return [skills[idx % len(skills)] for idx in range(count)]

    def _build_type_plan(self, config: GenerationConfig, count: int, supported: tuple[str, ...]) -> list[str]:
        requested = [t.strip().lower() for t in (config.question_types or ["mcq_single"]) if t.strip()]
        valid = [t for t in requested if t in supported]
        if not valid:
            valid = ["mcq_single"] if "mcq_single" in supported else [supported[0]]
        return [valid[idx % len(valid)] for idx in range(count)]

    def generate(
        self,
        config: GenerationConfig,
        *,
        target_skill: str | None = None,
        target_type: str | None = None,
        count_override: int | None = None,
        strict_count: bool = False,
    ) -> tuple[list[GeneratedItem], GenerationStats]:
        engine = self.registry.resolve(config)
        rng = random.Random(config.seed)
        requested_count = count_override if count_override is not None else config.question_count
        skill_plan = (
            [target_skill] * requested_count
            if target_skill
            else self._build_skill_plan(config, requested_count)
        )
        type_plan = (
            [target_type] * requested_count
            if (target_type and target_type in engine.supported_question_types)
            else self._build_type_plan(config, requested_count, engine.supported_question_types)
        )

        seen_hashes: set[str] = set() if config.allow_reuse else set(config.avoid_hashes)
        batch_hashes: set[str] = set()
        accepted: list[GeneratedItem] = []
        rejected_count = 0
        duplicates_skipped = 0
        methods: Counter[str] = Counter()
        types_used: Counter[str] = Counter()
        max_attempts = requested_count * self.max_attempts_multiplier
        attempts = 0
        exhausted = False
        exhaustion_note: str | None = None

        while len(accepted) < requested_count and attempts < max_attempts:
            attempts += 1
            slot = len(accepted)
            sk = skill_plan[slot]
            qt = type_plan[slot]
            candidates = engine.generate(config, count=1, rng=rng, target_skill=sk, target_type=qt)
            if not candidates:
                rejected_count += 1
                continue
            item = candidates[0]
            errs = engine.validate(item)
            if errs:
                rejected_count += 1
                continue
            h = hash_prompt(item.question_text)
            if h in batch_hashes or (not config.allow_reuse and h in seen_hashes):
                duplicates_skipped += 1
                continue
            batch_hashes.add(h)
            seen_hashes.add(h)
            accepted.append(item)
            methods[item.generation_method] += 1
            types_used[item.question_type] += 1

        if len(accepted) < requested_count:
            exhausted = True
            exhaustion_note = (
                f"Generated {len(accepted)} unique question(s) out of {requested_count} requested "
                f"for {config.subject} before exhausting unique templates/content. "
                "Add more approved templates or enable reuse for practice sets."
            )
            if strict_count and len(accepted) == 0:
                raise TemplateExhaustedError(exhaustion_note)

        stats = GenerationStats(
            seed=config.seed,
            requested_count=requested_count,
            generated_count=len(accepted),
            rejected_count=rejected_count,
            duplicates_skipped=duplicates_skipped,
            methods_used=dict(methods),
            question_types_used=dict(types_used),
            exhausted=exhausted,
            exhaustion_note=exhaustion_note,
        )
        return accepted, stats
