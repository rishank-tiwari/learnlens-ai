"""General Knowledge engine backed strictly by evergreen, sourced facts."""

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

# Evergreen verified facts only (no volatile/time-sensitive trivia).
_GK_BANK = [
    ("Which is the largest continent on Earth by land area?", "Asia", [("Africa", "Africa is the second-largest continent."), ("Europe", "Europe is much smaller in land area."), ("Australia", "Australia is the smallest continent.")], "Asia covers about 30% of Earth's total land area.", "World Geography Atlas", 1, 12),
    ("Which ocean is the largest and deepest on Earth?", "Pacific Ocean", [("Atlantic Ocean", "Second largest ocean."), ("Indian Ocean", "Third largest ocean."), ("Arctic Ocean", "Smallest and shallowest ocean.")], "The Pacific Ocean covers more than one-third of Earth's surface.", "NOAA / World Geography", 1, 12),
    ("What is the national tree of India?", "Banyan tree", [("Mango tree", "Mango is the national fruit, not tree."), ("Neem tree", "Valued medicinally, not the national tree."), ("Coconut tree", "Not the national tree.")], "The Indian banyan (Ficus benghalensis) is India's national tree.", "Government of India National Symbols", 1, 10),
    ("How many days are there in a leap year?", "366", [("365", "365 days is a common non-leap year."), ("364", "A year has 52 weeks plus 1 or 2 days."), ("360", "360 is an approximation, not the calendar length.")], "A leap year adds 29 February, giving 366 days.", "Gregorian Calendar", 1, 10),
    ("Which planet in our Solar System is known as the Red Planet?", "Mars", [("Venus", "Venus is bright due to thick clouds."), ("Jupiter", "Jupiter is a gas giant."), ("Saturn", "Saturn is known for its prominent rings.")], "Iron oxide dust on Mars gives it a reddish appearance.", "NASA Solar System Reference", 1, 12),
    ("Which instrument is used to measure atmospheric pressure?", "Barometer", [("Thermometer", "Measures temperature."), ("Hygrometer", "Measures humidity."), ("Anemometer", "Measures wind speed.")], "Barometers measure air pressure in pascals, millibars, or mmHg.", "Physics / Meteorology Reference", 5, 12),
    ("What is the boiling point of pure water at standard sea-level pressure?", "100°C", [("0°C", "0°C is the freezing point of water."), ("50°C", "Warm water, below boiling."), ("120°C", "Requires pressure higher than sea level.")], "At 1 atm pressure, pure water boils at 100°C (373.15 K).", "IUPAC / Physics Reference", 3, 12),
    ("Which is the smallest continent by land area?", "Australia", [("Europe", "Larger than Australia."), ("Antarctica", "Larger than Australia."), ("South America", "Much larger than Australia.")], "Australia is the smallest continent by land area.", "World Geography Atlas", 2, 12),
    ("Which gas is most essential for human beings to breathe in for cellular respiration?", "Oxygen", [("Nitrogen", "Makes up most of air but is inert in respiration."), ("Carbon dioxide", "Exhaled as a waste product."), ("Helium", "An inert noble gas.")], "Cells use oxygen to release energy from glucose.", "Human Biology Reference", 1, 10),
    ("Who wrote the Indian national anthem 'Jana Gana Mana'?", "Rabindranath Tagore", [("Bankim Chandra Chatterjee", "Wrote 'Vande Mataram', the national song."), ("Sarojini Naidu", "Known as the Nightingale of India."), ("Munshi Premchand", "Famous Hindi and Urdu novelist.")], "Nobel laureate Rabindranath Tagore composed 'Jana Gana Mana'.", "Government of India National Symbols", 2, 12),
]


class GeneralKnowledgeEngine(QuestionGenerator):
    """Generates evergreen general-knowledge questions from verified sourced facts."""

    engine_key = "general_knowledge"
    supported_question_types = ("mcq_single", "true_false", "fill_blank", "short_answer")

    def supports(self, config: GenerationConfig) -> bool:
        s = config.subject.lower()
        return config.engine_key == "general_knowledge" or "general" in s or "gk" in s or "awareness" in s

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
        skill = target_skill or (config.skills[0] if config.skills else "General awareness")
        qtype = target_type or (config.question_types[0] if config.question_types else "mcq_single")

        # Prioritize DB verified_contents if present for this subject/grade.
        items: list[GeneratedItem] = []
        pool = [f for f in _GK_BANK if f[5] <= config.grade_number <= f[6]] or _GK_BANK

        for _ in range(count):
            if config.verified_contents and rng.random() < 0.7:
                vc = rng.choice(config.verified_contents)
                c = vc.get("content", {})
                prompt = str(c.get("prompt", ""))
                ans = str(c.get("answer", ""))
                dists = [(str(d[0]), str(d[1])) for d in c.get("distractors", []) if isinstance(d, (list, tuple)) and len(d) >= 2]
                expl = str(c.get("explanation", ""))
                src = str(vc.get("source_reference", "LearnLens Verified Content Bank"))
                vc_id = vc.get("id")
            else:
                prompt, ans, dists, expl, src, _, _ = rng.choice(pool)
                vc_id = None

            prov = {"engine": self.engine_key, "method": "verified_content", "source_reference": src}
            if qtype in {"fill_blank", "short_answer"}:
                items.append(GeneratedItem(
                    question_text=prompt, question_type=qtype, options={}, correct_option=ans[:16],
                    explanation=expl, skill=skill, difficulty=diff, cognitive_level=bloom,
                    misconception_mappings={}, engine_key=self.engine_key, generation_method="verified_content",
                    answer_data={"expected_answer": ans}, provenance=prov, verified_content_id=vc_id, source_reference=src,
                ))
            elif qtype == "true_false":
                is_true = rng.choice([True, False])
                shown = ans if is_true else dists[0][0]
                items.append(GeneratedItem(
                    question_text=f"True or False: For '{prompt}' the answer is {shown}.",
                    question_type="true_false", options={"A": "True", "B": "False"},
                    correct_option="A" if is_true else "B", explanation=expl, skill=skill,
                    difficulty=diff, cognitive_level=bloom,
                    misconception_mappings={"A": "" if is_true else "Accepted an incorrect fact.", "B": "Rejected a verified fact." if is_true else ""},
                    engine_key=self.engine_key, generation_method="verified_content",
                    answer_data={"expected_answer": "True" if is_true else "False"}, provenance=prov, verified_content_id=vc_id, source_reference=src,
                ))
            else:
                options, correct_key, misc = make_mcq_options(rng, ans, dists)
                items.append(GeneratedItem(
                    question_text=prompt, question_type="mcq_single", options=options,
                    correct_option=correct_key, explanation=expl, skill=skill,
                    difficulty=diff, cognitive_level=bloom, misconception_mappings=misc,
                    engine_key=self.engine_key, generation_method="verified_content",
                    answer_data={"expected_answer": ans}, provenance=prov, verified_content_id=vc_id, source_reference=src,
                ))
        return items
