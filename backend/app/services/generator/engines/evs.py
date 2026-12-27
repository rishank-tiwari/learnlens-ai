"""Environmental Studies (EVS) engine for primary classes."""

from __future__ import annotations

import random

from app.services.generator.base import (
    GeneratedItem,
    GenerationConfig,
    QuestionGenerator,
    make_mcq_options,
)
from app.services.generator.difficulty import (
    default_bloom_for_difficulty,
    normalize_difficulty,
)

_EVS_BANK = [
    ("Which part of a plant anchors it in the soil and absorbs water?", "Roots", [("Leaves", "Leaves mainly make food through photosynthesis."), ("Flowers", "Flowers help in reproduction."), ("Seeds", "Seeds grow into new plants.")], "Roots hold the plant firmly and soak up water and minerals from the soil."),
    ("Which of these is a renewable natural resource?", "Sunlight", [("Coal", "Coal takes millions of years to form."), ("Petroleum", "Petroleum is a finite fossil fuel."), ("Natural gas", "Natural gas is non-renewable.")], "Sunlight is continuously available and does not get used up."),
    ("Which animals eat ONLY plants?", "Herbivores", [("Carnivores", "Carnivores eat other animals."), ("Omnivores", "Omnivores eat both plants and animals."), ("Scavengers", "Scavengers feed on dead animals.")], "Herbivores like cows, goats, and rabbits feed on plants."),
    ("Why should we wash our hands with soap before eating?", "To remove germs and stay healthy", [("To make food sweeter", "Handwashing does not change food taste."), ("To change water temperature", "Unrelated to hygiene."), ("To waste soap", "Clean hands prevent illness.")], "Soap removes dirt and harmful germs that can cause stomach infections."),
    ("Which process turns liquid water into water vapour when heated by the Sun?", "Evaporation", [("Condensation", "Condensation cools vapour back into liquid droplets."), ("Freezing", "Freezing turns liquid into solid ice."), ("Melting", "Melting turns solid ice into liquid water.")], "Evaporation changes liquid water from rivers and ponds into water vapour."),
    ("Which of the following helps reduce plastic waste in our neighbourhood?", "Using cloth bags for shopping", [("Throwing wrappers on roads", "Causes litter and pollution."), ("Burning plastic waste", "Releases harmful smoke."), ("Buying single-use cups daily", "Increases plastic waste.")], "Reusable cloth bags replace disposable plastic bags."),
    ("Which sense organ helps us hear sounds around us?", "Ears", [("Eyes", "Eyes help us see."), ("Nose", "Nose helps us smell."), ("Tongue", "Tongue helps us taste.")], "Ears receive sound waves so we can hear."),
    ("Which planet do all living beings known to us call home?", "Earth", [("Mars", "Mars has no known living ecosystem."), ("Jupiter", "Jupiter is a gas giant."), ("Mercury", "Mercury is closest to the Sun and extremely hot.")], "Earth has liquid water, breathable air, and a suitable temperature for life."),
    ("Which community helper repairs leaking water taps and pipes?", "Plumber", [("Carpenter", "A carpenter works with wood."), ("Electrician", "An electrician fixes wiring and lights."), ("Tailor", "A tailor stitches clothes.")], "Plumbers install and repair water pipes and taps."),
    ("Where do birds normally build safe homes to lay their eggs?", "Nests", [("Burrows", "Rabbits and moles dig burrows."), ("Hives", "Honeybees build hives."), ("Kennels", "Dogs live in kennels.")], "Birds gather twigs, grass, and leaves to weave nests."),
]


class EVSEngine(QuestionGenerator):
    """Generates age-appropriate Environmental Studies questions."""

    engine_key = "evs"
    supported_question_types = ("mcq_single", "true_false", "fill_blank", "short_answer")

    def supports(self, config: GenerationConfig) -> bool:
        s = config.subject.lower()
        return config.engine_key == "evs" or "evs" in s or "environment" in s

    def generate(
        self,
        config: GenerationConfig,
        count: int,
        rng: random.Random,
        target_skill: str | None = None,
        target_type: str | None = None,
    ) -> list[GeneratedItem]:
        diff = normalize_difficulty(config.difficulty)
        bloom = default_bloom_for_difficulty(diff)
        skill = target_skill or (config.skills[0] if config.skills else "Everyday science & environment")
        qtype = target_type or (config.question_types[0] if config.question_types else "mcq_single")
        src = "LearnLens Verified Primary EVS Concept Bank (NCERT-aligned)"
        items: list[GeneratedItem] = []

        for _ in range(count):
            prompt, ans, dists, expl = rng.choice(_EVS_BANK)
            prov = {"engine": self.engine_key, "method": "verified_content", "source_reference": src}
            if qtype in {"fill_blank", "short_answer"}:
                items.append(GeneratedItem(
                    question_text=prompt, question_type=qtype, options={}, correct_option=ans[:16],
                    explanation=expl, skill=skill, difficulty=diff, cognitive_level=bloom,
                    misconception_mappings={}, engine_key=self.engine_key, generation_method="verified_content",
                    answer_data={"expected_answer": ans}, provenance=prov, source_reference=src,
                ))
            elif qtype == "true_false":
                is_true = rng.choice([True, False])
                shown = ans if is_true else dists[0][0]
                items.append(GeneratedItem(
                    question_text=f"True or False: For '{prompt}' the answer is {shown}.",
                    question_type="true_false", options={"A": "True", "B": "False"},
                    correct_option="A" if is_true else "B", explanation=expl, skill=skill,
                    difficulty=diff, cognitive_level=bloom,
                    misconception_mappings={"A": "" if is_true else "Accepted an incorrect EVS fact.", "B": "Rejected a correct EVS fact." if is_true else ""},
                    engine_key=self.engine_key, generation_method="verified_content",
                    answer_data={"expected_answer": "True" if is_true else "False"}, provenance=prov, source_reference=src,
                ))
            else:
                options, correct_key, misc = make_mcq_options(rng, ans, dists)
                items.append(GeneratedItem(
                    question_text=prompt, question_type="mcq_single", options=options,
                    correct_option=correct_key, explanation=expl, skill=skill,
                    difficulty=diff, cognitive_level=bloom, misconception_mappings=misc,
                    engine_key=self.engine_key, generation_method="verified_content",
                    answer_data={"expected_answer": ans}, provenance=prov, source_reference=src,
                ))
        return items
