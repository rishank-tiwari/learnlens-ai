"""Hindi engine supporting Unicode Devanagari grammar, vocabulary, idioms, and passages."""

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

_HINDI_BANK = [
    ("निम्नलिखित शब्दों में से 'संज्ञा' शब्द कौन-सा है?", "पुस्तक", [("सुंदर", "यह विशेषण है।"), ("दौड़ना", "यह क्रिया है।"), ("वह", "यह सर्वनाम है।")], "'पुस्तक' एक वस्तु का नाम है, इसलिए यह संज्ञा है।"),
    ("निम्न में से 'सर्वनाम' शब्द चुनिए।", "हम", [("विद्यालय", "यह स्थानवाचक संज्ञा है।"), ("मीठा", "यह विशेषण है।"), ("पढ़ना", "यह क्रिया है।")], "'हम' संज्ञा के स्थान पर प्रयुक्त होने वाला सर्वनाम शब्द है।"),
    ("वाक्य 'राम ने मीठा आम खाया।' में 'मीठा' क्या है?", "विशेषण", [("संज्ञा", "संज्ञा वस्तु या व्यक्ति का नाम है।"), ("क्रिया", "क्रिया कार्य का बोध कराती है।"), ("सर्वनाम", "सर्वनाम संज्ञा के स्थान पर आता है।")], "'मीठा' शब्द 'आम' की विशेषता बताता है, अतः यह विशेषण है।"),
    ("वाक्य 'बच्चे मैदान में खेल रहे हैं।' में 'खेल रहे हैं' किसका उदाहरण है?", "क्रिया", [("विशेषण", "यह गुण या विशेषता नहीं बता रहा।"), ("संज्ञा", "यह नामवाचक शब्द नहीं है।"), ("अव्यय", "यह क्रिया का रूप है, अव्यय नहीं।")], "'खेल रहे हैं' वाक्य में हो रहे कार्य को दर्शाता है, इसलिए यह क्रिया है।"),
    ("वाक्य 'सीता कल स्कूल जाएगी।' किस काल में है?", "भविष्य काल", [("वर्तमान काल", "यह अभी होने वाले कार्य के लिए होता है।"), ("भूतकाल", "यह बीते हुए समय के लिए होता है।"), ("आज्ञार्थक", "इसमें आदेश का भाव नहीं है।")], "'जाएगी' शब्द आने वाले समय का बोध कराता है, अतः यह भविष्य काल है।"),
    ("'लड़का' शब्द का सही बहुवचन क्या है?", "लड़के", [("लड़की", "यह लिंग परिवर्तन है, बहुवचन नहीं।"), ("लड़कों को", "यह विभक्ति सहित रूप है।"), ("लड़काएँ", "यह अशुद्ध वर्तनी है।")], "आकारांत पुल्लिंग शब्द 'लड़का' का सामान्य बहुवचन 'लड़के' होता है।"),
    ("'राजा' शब्द का सही स्त्रीलिंग रूप कौन-सा है?", "रानी", [("राजकुमार", "यह पुल्लिंग शब्द है।"), ("राजाएँ", "यह अशुद्ध रूप है।"), ("राजसी", "यह विशेषण है।")], "'राजा' का मानक स्त्रीलिंग रूप 'रानी' होता है।"),
    ("'सूर्य' शब्द का सही पर्यायवाची चुनिए।", "रवि", [("शशि", "'शशि' चंद्रमा का पर्यायवाची है।"), ("पवन", "'पवन' वायु का पर्यायवाची है।"), ("नीर", "'नीर' जल का पर्यायवाची है।")], "'रवि' सूर्य का प्रसिद्ध पर्यायवाची शब्द है।"),
    ("'जल' शब्द का सही पर्यायवाची कौन-सा है?", "नीर", [("अग्नि", "'अग्नि' आग का पर्यायवाची है।"), ("गगन", "'गगन' आकाश का पर्यायवाची है।"), ("धरा", "'धरा' पृथ्वी का पर्यायवाची है।")], "'नीर' जल का पर्यायवाची शब्द है।"),
    ("'प्रकाश' शब्द का सही विलोम (विपरीतार्थक) शब्द क्या है?", "अंधकार", [("उजाला", "यह समानार्थी शब्द है।"), ("किरण", "यह प्रकाश से जुड़ा शब्द है।"), ("सूरज", "यह प्रकाश का स्रोत है।")], "'प्रकाश' का विपरीत अर्थ 'अंधकार' होता है।"),
    ("'सत्य' शब्द का सही विलोम शब्द कौन-सा है?", "असत्य", [("ईमानदार", "यह मिलता-जुलता गुण है।"), ("सच्चा", "यह समानार्थी शब्द है।"), ("शुभ", "यह अलग अर्थ रखता है।")], "'सत्य' का विलोम शब्द 'असत्य' होता है।"),
    ("मुहावरे 'आँखों का तारा' का सही अर्थ क्या है?", "बहुत प्यारा", [("बहुत गुस्सा होना", "यह इस मुहावरे का अर्थ नहीं है।"), ("भाग जाना", "इसके लिए 'नौ दो ग्यारह होना' प्रयोग होता है।"), ("चुप हो जाना", "अर्थ से मेल नहीं खाता।")], "'आँखों का तारा' का अर्थ 'अत्यधिक प्रिय या बहुत प्यारा' होता है।"),
    ("मुहावरे 'नौ दो ग्यारह होना' का अर्थ बताइए।", "भाग जाना", [("गिनती सीखना", "यह शाब्दिक अर्थ है, मुहावरेदार नहीं।"), ("मदद करना", "यह गलत अर्थ है।"), ("खुश होना", "यह अलग भाव है।")], "'नौ दो ग्यारह होना' मुहावरे का अर्थ 'तेजी से भाग जाना' है।"),
]

_HINDI_PASSAGE = (
    "अपठित गद्यांश: प्रतिदिन सुबह टहलने से शरीर स्वस्थ और मन प्रसन्न रहता है। ताजी हवा में सांस लेने से दिन भर कार्य करने की ऊर्जा मिलती है। "
    "प्रश्न: सुबह टहलने से क्या लाभ होता है?",
    "शरीर स्वस्थ और मन प्रसन्न रहता है।",
    [
        ("नींद बहुत अधिक आती है।", "गद्यांश में ऐसा नहीं कहा गया है।"),
        ("दिन भर थकान बनी रहती है।", "यह गद्यांश के विपरीत है।"),
        ("केवल समय की हानि होती है।", "गद्यांश लाभ बताता है, हानि नहीं।"),
    ],
    "गद्यांश की पहली पंक्ति स्पष्ट कहती है कि सुबह टहलने से शरीर स्वस्थ और मन प्रसन्न रहता है।",
)


class HindiEngine(QuestionGenerator):
    """Generates Unicode Devanagari Hindi grammar, vocabulary, idioms, and comprehension questions."""

    engine_key = "hindi"
    supported_question_types = ("mcq_single", "true_false", "fill_blank", "passage_based", "short_answer")

    def supports(self, config: GenerationConfig) -> bool:
        s = config.subject.lower()
        return config.engine_key == "hindi" or "hindi" in s or "हिंदी" in config.subject or "हिन्दी" in config.subject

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
        skill = target_skill or (config.skills[0] if config.skills else "व्याकरण")
        qtype = target_type or (config.question_types[0] if config.question_types else "mcq_single")
        src = "LearnLens Hindi Vyakaran Bank (Unicode Devanagari)"
        items: list[GeneratedItem] = []

        for _ in range(count):
            if qtype == "passage_based":
                prompt, ans, dists, expl = _HINDI_PASSAGE
                method = "verified_content"
            else:
                prompt, ans, dists, expl = rng.choice(_HINDI_BANK)
                method = "template"

            prov = {"engine": self.engine_key, "method": method, "source_reference": src, "script": "Devanagari"}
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
                    question_text=f"सही या गलत: \"{prompt}\" — उत्तर: {shown}",
                    question_type="true_false", options={"A": "सही (True)", "B": "गलत (False)"},
                    correct_option="A" if is_true else "B", explanation=expl, skill=skill,
                    difficulty=diff, cognitive_level=bloom,
                    misconception_mappings={"A": "" if is_true else "गलत उत्तर को सही मान लिया।", "B": "सही व्याकरण तथ्य को अस्वीकार किया।" if is_true else ""},
                    engine_key=self.engine_key, generation_method=method,
                    answer_data={"expected_answer": "सही" if is_true else "गलत"}, provenance=prov, source_reference=src,
                ))
            else:
                options, correct_key, misc = make_mcq_options(rng, ans, dists)
                items.append(GeneratedItem(
                    question_text=prompt, question_type="passage_based" if qtype == "passage_based" else "mcq_single",
                    options=options, correct_option=correct_key, explanation=expl, skill=skill,
                    difficulty=diff, cognitive_level=bloom, misconception_mappings=misc,
                    engine_key=self.engine_key, generation_method=method,
                    answer_data={"expected_answer": ans}, provenance=prov, source_reference=src,
                ))
        return items
