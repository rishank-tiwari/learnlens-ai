"""English engine covering grammar, tenses, vocabulary, punctuation, and reading comprehension."""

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

_SYNONYMS = [
    ("happy", "joyful", [("angry", "Antonym or unrelated emotion."), ("silent", "Describes quietness, not emotion."), ("heavy", "Describes weight.")]),
    ("brave", "courageous", [("timid", "Antonym meaning fearful."), ("slow", "Describes speed."), ("fragile", "Means easily broken.")]),
    ("rapid", "swift", [("sluggish", "Antonym meaning slow."), ("ancient", "Describes age."), ("tiny", "Describes size.")]),
    ("ancient", "old", [("modern", "Antonym meaning recent."), ("bright", "Describes light."), ("narrow", "Describes width.")]),
    ("generous", "kind-hearted", [("selfish", "Antonym meaning self-centred."), ("rough", "Describes texture."), ("hollow", "Means empty inside.")]),
    ("begin", "commence", [("conclude", "Antonym meaning finish."), ("whisper", "Means speak softly."), ("borrow", "Means take temporarily.")]),
    ("tiny", "minute", [("enormous", "Antonym meaning huge."), ("noisy", "Describes sound."), ("bitter", "Describes taste.")]),
    ("calm", "serene", [("chaotic", "Antonym meaning disorderly."), ("sharp", "Describes an edge."), ("damp", "Means slightly wet.")]),
]

_ANTONYMS = [
    ("increase", "decrease", [("expand", "Synonym of increase."), ("grow", "Synonym of increase."), ("multiply", "Makes larger, not smaller.")]),
    ("honest", "dishonest", [("truthful", "Synonym of honest."), ("loyal", "Describes faithfulness."), ("polite", "Describes good manners.")]),
    ("expand", "contract", [("enlarge", "Synonym of expand."), ("extend", "Similar to expand."), ("build", "Construct rather than shrink.")]),
    ("temporary", "permanent", [("brief", "Similar in meaning to temporary."), ("short", "Synonym of brief."), ("quick", "Describes speed.")]),
    ("opaque", "transparent", [("cloudy", "Similar to opaque."), ("solid", "Describes state of matter."), ("dense", "Describes compactness.")]),
    ("victory", "defeat", [("triumph", "Synonym of victory."), ("reward", "Prize for winning."), ("medal", "Physical award.")]),
]

_POS_SENTENCES = [
    ("The quick brown fox jumps over the lazy dog.", "quick", "Adjective", [("Noun", "Nouns name people, places, or things."), ("Verb", "Verbs show action or state."), ("Adverb", "Adverbs usually modify verbs or adjectives.")]),
    ("Meera writes neatly in her notebook every morning.", "neatly", "Adverb", [("Adjective", "Adjectives describe nouns, not verbs."), ("Preposition", "Prepositions show position or relation."), ("Conjunction", "Conjunctions join clauses or words.")]),
    ("They crossed the wooden bridge before sunset.", "bridge", "Noun", [("Verb", "Bridge here names a structure, not an action."), ("Adverb", "Does not modify a verb."), ("Pronoun", "Pronouns replace nouns (e.g., it, they).")]),
    ("Rohan and Anita planted saplings in the school garden.", "and", "Conjunction", [("Preposition", "Prepositions show spatial/time relations."), ("Pronoun", "Pronouns replace nouns."), ("Interjection", "Interjections express sudden emotion.")]),
    ("She kept the library books on the top shelf.", "on", "Preposition", [("Adverb", "Connects the noun phrase 'the top shelf'."), ("Verb", "Not an action word."), ("Adjective", "Does not qualify a noun.")]),
]

_TENSE_ITEMS = [
    ("By the time we arrived at the station, the train ___ already left.", "had", [("has", "Present perfect does not match past clause 'arrived'."), ("have", "Plural present auxiliary mismatches singular 'train' and past time."), ("is", "Present continuous mismatches past participle 'left'.")]),
    ("Every Sunday, my grandmother ___ stories from her childhood.", "tells", [("telling", "Missing helping verb for continuous tense."), ("told", "Simple past does not match habitual marker 'Every Sunday'."), ("tell", "Subject-verb agreement error with singular 'grandmother'.")]),
    ("Listen! The birds ___ in the mango tree right now.", "are singing", [("sang", "Past tense conflicts with 'Listen!' and 'right now'."), ("sings", "Singular verb disagrees with plural 'birds'."), ("sing", "Simple present does not express ongoing action right now.")]),
    ("Tomorrow morning, our class ___ the science museum.", "will visit", [("visited", "Past tense conflicts with 'Tomorrow morning'."), ("visits", "Simple present is less accurate without a fixed timetable cue."), ("visiting", "Missing auxiliary verb.")]),
]

_PASSAGES = [
    {
        "passage": "Every morning before school, Kabir waters the tulsi and marigold plants on the balcony. He noticed that plants placed near the sunny railing grew taller and produced brighter flowers than the pots kept in the shaded corner.",
        "question": "According to the passage, why did the plants near the railing grow better?",
        "answer": "They received more sunlight than the shaded pots.",
        "distractors": [
            ("Kabir used chemical fertilizer only on the railing.", "Not mentioned in the passage."),
            ("They were kept indoors away from air.", "Contradicts the passage."),
            ("They were never watered.", "The passage says he waters the plants every morning."),
        ],
        "explanation": "The passage contrasts sunny railing plants with shaded corner pots to show sunlight aided growth.",
    },
    {
        "passage": "Public libraries give everyone access to books, newspapers, and quiet study space. When borrowers return books on time and keep pages clean, the same book can help dozens of students learn each year.",
        "question": "What main idea does the passage highlight?",
        "answer": "Responsible care of shared library books benefits many learners.",
        "distractors": [
            ("Libraries should only store newspapers.", "Unsupported by the passage."),
            ("Books cannot be reused by more than one student.", "Directly contradicted by the passage."),
            ("Students must buy new books every week.", "Not stated in the passage."),
        ],
        "explanation": "Returning books on time and keeping them clean lets the same book serve dozens of students.",
    },
    {
        "passage": "During the monsoon season, rainwater harvesting pits collect runoff from school rooftops and guide it slowly underground. This simple system reduces waterlogging in the playground and helps refill local groundwater reserves for dry summer months.",
        "question": "How does rooftop rainwater harvesting help during summer?",
        "answer": "It refills groundwater reserves for drier months.",
        "distractors": [
            ("It prevents rooftops from getting wet.", "Rain still falls on rooftops."),
            ("It increases playground waterlogging.", "The passage says it reduces waterlogging."),
            ("It stops monsoon rain from falling.", "Harvesting collects rain; it does not stop rainfall."),
        ],
        "explanation": "The passage states that harvested rainwater slowly refills groundwater reserves for dry summer months.",
    },
]


class EnglishEngine(QuestionGenerator):
    """Generates English grammar, vocabulary, parts-of-speech, tense, and comprehension items."""

    engine_key = "english"
    supported_question_types = ("mcq_single", "true_false", "fill_blank", "passage_based", "short_answer")

    def supports(self, config: GenerationConfig) -> bool:
        return config.engine_key == "english" or "english" in config.subject.lower()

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
        skill = target_skill or (config.skills[0] if config.skills else "Grammar & vocabulary")
        qtype = target_type or (config.question_types[0] if config.question_types else "mcq_single")
        items: list[GeneratedItem] = []

        for _ in range(count):
            src = "LearnLens Curated English Grammar & Original Passages Bank"
            mode = ""
            if qtype == "passage_based":
                p = rng.choice(_PASSAGES)
                prompt = f"Read the passage and answer:\n\"{p['passage']}\"\n\n{p['question']}"
                ans, dists, expl = str(p["answer"]), p["distractors"], str(p["explanation"])
                method = "verified_content"
            else:
                mode = rng.choice(["synonym", "antonym", "pos", "tense", "punctuation"])
                method = "template"
                if mode == "synonym":
                    word, ans, dists = rng.choice(_SYNONYMS)
                    prompt = f"Which word is closest in meaning (synonym) to '{word}'?"
                    expl = f"'{ans}' means nearly the same as '{word}'."
                elif mode == "antonym":
                    word, ans, dists = rng.choice(_ANTONYMS)
                    prompt = f"Which word is opposite in meaning (antonym) to '{word}'?"
                    expl = f"'{ans}' has the opposite meaning of '{word}'."
                elif mode == "pos":
                    sent, word, ans, dists = rng.choice(_POS_SENTENCES)
                    prompt = f"Identify the part of speech of '{word}' in: \"{sent}\""
                    expl = f"In this sentence, '{word}' functions as a {ans.lower()}."
                elif mode == "tense":
                    sent, ans, dists = rng.choice(_TENSE_ITEMS)
                    prompt = f"Choose the correct verb form to complete the sentence: {sent}"
                    expl = f"'{ans}' matches both the subject agreement and time cue in the sentence."
                else:
                    punc_bank = [
                        ("Choose the correctly punctuated question.", "Where is Priya's notebook?", [
                            ("Where is Priyas notebook", "Missing possessive apostrophe and question mark."),
                            ("where is Priya's notebook.", "Missing starting capital letter and question mark."),
                            ("Where is Priya's, notebook?", "Incorrect comma separating possessive noun and object."),
                        ], "Questions start with a capital letter, mark possession with 's, and end with a question mark."),
                        ("Select the sentence with correct comma usage in a list.", "We packed apples, bananas, and oranges for the trip.", [
                            ("We packed apples bananas and oranges for the trip.", "Missing commas separating items in a series."),
                            ("We packed, apples, bananas and oranges for the trip.", "Unnecessary comma after the verb 'packed'."),
                            ("We packed apples; bananas; and oranges for the trip.", "Semicolons are not needed for a simple list."),
                        ], "Use commas to separate three or more items in a list."),
                        ("Which sentence uses quotation marks correctly?", 'Rohan said, "I finished my homework."', [
                            ('Rohan said I finished my homework.', "Missing quotation marks around direct speech."),
                            ('Rohan said, "I finished my homework.', "Missing closing quotation mark."),
                            ('Rohan "said, I finished my homework."', "Opening quotation mark placed before the reporting verb."),
                        ], "Direct speech begins after a comma and is enclosed in matching quotation marks."),
                        ("Choose the correctly punctuated exclamation.", "What a wonderful science fair!", [
                            ("what a wonderful science fair!", "Missing starting capital letter."),
                            ("What a wonderful science fair?", "Exclamatory statements take an exclamation mark, not a question mark."),
                            ("What, a wonderful science fair!", "Incorrect comma after 'What'."),
                        ], "Exclamatory sentences start with a capital letter and end with an exclamation mark."),
                        ("Select the sentence that uses a contraction apostrophe correctly.", "She doesn't want to miss the school bus.", [
                            ("She does'nt want to miss the school bus.", "Apostrophe is placed incorrectly before the 'n'."),
                            ("She doesnt want to miss the school bus.", "Missing apostrophe where 'o' is omitted in 'does not'."),
                            ("She doesn't, want to miss the school bus.", "Unnecessary comma separating verb phrase."),
                        ], "In the contraction 'doesn't', the apostrophe replaces the omitted 'o'."),
                        ("Choose the correctly capitalized and punctuated sentence.", "On Monday, Ananya visited Jaipur with her family.", [
                            ("on monday, ananya visited jaipur with her family.", "Missing capitals for sentence start, day, and proper nouns."),
                            ("On Monday Ananya visited Jaipur with her family", "Missing comma after introductory phrase and ending period."),
                            ("On Monday, Ananya visited jaipur with her family.", "Proper noun 'Jaipur' must be capitalized."),
                        ], "Capitalize the first word, days of the week, and proper nouns, and end with a full stop."),
                    ]
                    prompt, ans, dists, expl = rng.choice(punc_bank)

            prov = {"engine": self.engine_key, "method": method, "source_reference": src}
            if qtype in {"fill_blank", "short_answer"}:
                items.append(GeneratedItem(
                    question_text=prompt, question_type=qtype, options={}, correct_option=ans[:16],
                    explanation=expl, skill=skill, difficulty=diff, cognitive_level=bloom,
                    misconception_mappings={}, engine_key=self.engine_key, generation_method=method,
                    answer_data={"expected_answer": ans}, provenance=prov, source_reference=src,
                ))
            elif qtype == "true_false":
                is_true = rng.choice([True, False])
                shown = ans if is_true else dists[0][0]
                items.append(GeneratedItem(
                    question_text=f"True or False: For \"{prompt}\" the answer is \"{shown}\".",
                    question_type="true_false", options={"A": "True", "B": "False"},
                    correct_option="A" if is_true else "B", explanation=expl, skill=skill,
                    difficulty=diff, cognitive_level=bloom,
                    misconception_mappings={"A": "" if is_true else "Accepted an incorrect grammar or meaning match.", "B": "Rejected the correct usage." if is_true else ""},
                    engine_key=self.engine_key, generation_method=method,
                    answer_data={"expected_answer": "True" if is_true else "False"}, provenance=prov, source_reference=src,
                ))
            else:
                options, correct_key, misc = make_mcq_options(rng, ans, dists, preserve_case_and_punct=(mode == "punctuation"))
                items.append(GeneratedItem(
                    question_text=prompt, question_type="passage_based" if qtype == "passage_based" else "mcq_single",
                    options=options, correct_option=correct_key, explanation=expl, skill=skill,
                    difficulty=diff, cognitive_level=bloom, misconception_mappings=misc,
                    engine_key=self.engine_key, generation_method=method,
                    answer_data={"expected_answer": ans}, provenance=prov, source_reference=src,
                ))
        return items
