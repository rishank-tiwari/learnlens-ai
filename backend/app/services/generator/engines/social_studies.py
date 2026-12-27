"""Social Studies engine covering verified History, Geography, Civics, Political Science, and Economics."""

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

# (domain, min_g, max_g, prompt, answer, distractors, explanation, source)
_SST_BANK = [
    ("history", 6, 12, "In which year did India adopt its Constitution, celebrated annually as Republic Day?", "1950", [("1947", "1947 was the year of Independence, not enactment of the Constitution."), ("1949", "The Constitution was adopted by the Constituent Assembly on 26 Nov 1949, but came into force on 26 Jan 1950."), ("1952", "1952 saw the first general elections.")], "The Constitution of India came into effect on 26 January 1950.", "Constitution of India / NCERT"),
    ("history", 6, 10, "Which ancient river-valley civilization in the Indian subcontinent is known for planned cities like Mohenjo-daro and Harappa?", "Indus Valley Civilization", [("Mesopotamian Civilization", "Located along the Tigris and Euphrates rivers."), ("Egyptian Civilization", "Developed along the Nile River."), ("Chinese Civilization", "Developed along the Yellow River.")], "The Indus Valley (Harappan) Civilization featured grid-planned cities and drainage systems.", "NCERT History"),
    ("history", 7, 12, "Who led the Dandi March (Salt Satyagraha) in 1930?", "Mahatma Gandhi", [("Jawaharlal Nehru", "Nehru led many Congress initiatives, but Gandhi led the Salt March."), ("Subhas Chandra Bose", "Bose led the Indian National Army (INA)."), ("Sardar Vallabhbhai Patel", "Patel led the Bardoli Satyagraha in 1928.")], "Mahatma Gandhi marched from Sabarmati Ashram to Dandi in March–April 1930.", "NCERT Modern History"),
    ("geography", 5, 12, "Which imaginary line passes through the middle of India, dividing it into roughly northern and southern halves?", "Tropic of Cancer (23°30'N)", [("Equator (0°)", "The Equator passes south of India."), ("Tropic of Capricorn (23°30'S)", "Located in the Southern Hemisphere."), ("Arctic Circle (66°30'N)", "Located far north near the polar region.")], "The Tropic of Cancer passes through eight Indian states.", "NCERT Geography"),
    ("geography", 5, 12, "Which is the longest river originating in India that flows into the Bay of Bengal?", "Ganga", [("Narmada", "The Narmada flows westward into the Arabian Sea."), ("Tapi", "The Tapi flows westward into the Arabian Sea."), ("Luni", "The Luni is an inland river in Rajasthan.")], "The Ganga flows eastward from Uttarakhand into the Bay of Bengal.", "NCERT Geography"),
    ("geography", 6, 12, "What is the outermost solid rocky layer of the Earth called?", "Crust", [("Mantle", "The mantle lies beneath the crust."), ("Outer core", "The outer core is molten iron-nickel."), ("Inner core", "The inner core is solid iron-nickel at the centre.")], "The Earth's crust is the thin, solid outermost layer.", "NCERT Geography"),
    ("civics", 6, 12, "Which branch of government in India is responsible for interpreting laws and safeguarding the Constitution?", "Judiciary", [("Legislature", "The Legislature (Parliament) makes laws."), ("Executive", "The Executive implements laws."), ("Election Commission", "Conducts free and fair elections.")], "The independent Judiciary interprets laws and protects fundamental rights.", "Constitution of India / NCERT Civics"),
    ("civics", 6, 12, "In a democratic system, who holds the ultimate power to elect representatives?", "The citizens (voters)", [("Only civil servants", "Civil servants implement policies, not elect leaders."), ("Only business owners", "Universal adult franchise grants equal voting rights."), ("Only judges", "Judges interpret laws rather than voting as rulers.")], "Universal adult franchise ensures every eligible adult citizen has one vote.", "NCERT Democratic Politics"),
    ("economics", 9, 12, "Which sector of the economy directly uses natural resources such as agriculture, fishing, and mining?", "Primary sector", [("Secondary sector", "Manufactures finished goods from raw materials."), ("Tertiary sector", "Provides services such as banking and transport."), ("Quaternary sector", "Covers knowledge-based research services.")], "Activities extracting or harvesting natural resources belong to the primary sector.", "NCERT Economics"),
    ("economics", 9, 12, "What does GDP stand for in economics?", "Gross Domestic Product", [("General Development Plan", "Not an economic output measure."), ("Gross Dollar Price", "Not a standard term."), ("Government Debt Percentage", "Measures debt, not total domestic output.")], "GDP is the total market value of all final goods and services produced within a country in a given period.", "NCERT Economics"),
]


class SocialStudiesEngine(QuestionGenerator):
    """Generates verified History, Geography, Civics, Political Science, and Economics questions."""

    engine_key = "social_studies"
    supported_question_types = ("mcq_single", "true_false", "fill_blank", "short_answer", "assertion_reason")

    def supports(self, config: GenerationConfig) -> bool:
        s = config.subject.lower()
        return config.engine_key == "social_studies" or any(
            k in s for k in ("social", "history", "geography", "civics", "political", "econom", "humanit")
        )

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
        skill = target_skill or (config.skills[0] if config.skills else "Historical & civic understanding")
        qtype = target_type or (config.question_types[0] if config.question_types else "mcq_single")
        sub_l = config.subject.lower()
        domain = (
            "history" if "hist" in sub_l else
            "geography" if "geo" in sub_l else
            "civics" if ("civ" in sub_l or "polit" in sub_l) else
            "economics" if "econ" in sub_l else "all"
        )
        pool = [f for f in _SST_BANK if (domain == "all" or f[0] == domain) and f[1] <= config.grade_number <= f[2]]
        if not pool:
            pool = [f for f in _SST_BANK if domain == "all" or f[0] == domain] or _SST_BANK

        items: list[GeneratedItem] = []
        for _ in range(count):
            _, _, _, prompt, ans, dists, expl, src = rng.choice(pool)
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
                    question_text=f"True or False: For '{prompt}' the correct answer is {shown}.",
                    question_type="true_false", options={"A": "True", "B": "False"},
                    correct_option="A" if is_true else "B", explanation=expl, skill=skill,
                    difficulty=diff, cognitive_level=bloom,
                    misconception_mappings={"A": "" if is_true else "Accepted an inaccurate historical/civic fact.", "B": "Rejected a verified fact." if is_true else ""},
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
