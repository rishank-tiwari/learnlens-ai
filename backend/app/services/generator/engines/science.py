"""Science engine covering Integrated Science, Physics, Chemistry, and Biology."""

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
_SCIENCE_BANK = [
    ("biology", 3, 8, "Which process do green plants use to make food using sunlight, carbon dioxide, and water?", "Photosynthesis", [("Respiration", "Respiration breaks down food to release energy."), ("Evaporation", "Evaporation turns liquid water into vapour."), ("Digestion", "Digestion breaks down ingested food in animals.")], "Plants synthesize glucose and oxygen from CO2 and H2O using sunlight during photosynthesis.", "NCERT Science foundational concept"),
    ("biology", 6, 12, "Which cell organelle is known as the powerhouse of the cell because it generates ATP?", "Mitochondria", [("Ribosome", "Ribosomes synthesize proteins."), ("Nucleus", "The nucleus houses genetic material (DNA)."), ("Vacuole", "Vacuoles mainly store water and nutrients.")], "Mitochondria carry out cellular respiration to produce ATP energy.", "NCERT Biology foundational concept"),
    ("biology", 6, 12, "Which gas do plants primarily absorb from the atmosphere during photosynthesis?", "Carbon dioxide", [("Nitrogen", "Atmospheric nitrogen is fixed by soil bacteria, not directly absorbed in photosynthesis."), ("Argon", "Argon is an inert noble gas."), ("Methane", "Methane is not used in photosynthesis.")], "Plants take in CO2 through stomata to synthesize carbohydrates.", "NCERT Science foundational concept"),
    ("biology", 5, 10, "Which part of the human body pumps oxygenated and deoxygenated blood through blood vessels?", "Heart", [("Lungs", "Lungs exchange oxygen and carbon dioxide."), ("Liver", "The liver filters blood and produces bile."), ("Stomach", "The stomach digests food.")], "The heart is a muscular organ that circulates blood continuously.", "NCERT Science foundational concept"),
    ("chemistry", 6, 12, "What is the chemical symbol for Sodium?", "Na", [("So", "Not a valid IUPAC element symbol."), ("S", "S is the symbol for Sulfur."), ("N", "N is the symbol for Nitrogen.")], "Sodium's symbol Na comes from its Latin name Natrium.", "IUPAC Periodic Table"),
    ("chemistry", 6, 12, "What is the pH value of pure neutral water at 25°C?", "7", [("0", "pH 0 is strongly acidic."), ("14", "pH 14 is strongly basic/alkaline."), ("5", "pH 5 is mildly acidic.")], "Neutral solutions have pH = 7 on the 0–14 pH scale at 25°C.", "NCERT Chemistry foundational concept"),
    ("chemistry", 5, 10, "Which gas makes up approximately 78% of Earth's dry atmosphere?", "Nitrogen", [("Oxygen", "Oxygen makes up about 21% of the atmosphere."), ("Carbon dioxide", "CO2 is roughly 0.04% of the atmosphere."), ("Hydrogen", "Hydrogen is only a trace gas in Earth's atmosphere.")], "Dry air consists of ~78% nitrogen, ~21% oxygen, and ~1% other gases.", "NCERT Science foundational concept"),
    ("chemistry", 7, 12, "What is the chemical formula of water?", "H₂O", [("CO₂", "CO₂ is carbon dioxide."), ("H₂O₂", "H₂O₂ is hydrogen peroxide."), ("NaCl", "NaCl is common salt (sodium chloride).")], "Each water molecule contains 2 hydrogen atoms bonded to 1 oxygen atom.", "IUPAC / NCERT Chemistry"),
    ("chemistry", 9, 12, "Which subatomic particle carries a negative electrical charge?", "Electron", [("Proton", "Protons carry a positive (+1) charge."), ("Neutron", "Neutrons carry no net electric charge."), ("Nucleus", "The nucleus is positively charged overall.")], "Electrons carry unit negative charge (-1) outside the nucleus.", "NCERT Chemistry foundational concept"),
    ("physics", 6, 12, "What is the SI unit of electrical resistance?", "Ohm (Ω)", [("Volt (V)", "Volt measures electric potential difference."), ("Ampere (A)", "Ampere measures electric current."), ("Watt (W)", "Watt measures electric power.")], "Resistance R = V/I has the SI unit ohm (Ω).", "SI Units / NCERT Physics"),
    ("physics", 6, 12, "What is the SI unit of force?", "Newton (N)", [("Joule (J)", "Joule is the SI unit of energy/work."), ("Pascal (Pa)", "Pascal is the SI unit of pressure."), ("Watt (W)", "Watt is the SI unit of power.")], "By F = m·a, 1 N = 1 kg·m/s².", "SI Units / NCERT Physics"),
    ("physics", 6, 10, "Which type of energy is stored in a stretched rubber band or compressed spring?", "Elastic potential energy", [("Sound energy", "Sound comes from vibrating air particles."), ("Light energy", "Light is electromagnetic radiation."), ("Chemical energy", "Chemical energy is stored in molecular bonds.")], "Deforming an elastic object stores mechanical elastic potential energy.", "NCERT Physics foundational concept"),
    ("physics", 8, 12, "In a vacuum, what is the approximate speed of light?", "3 × 10⁸ m/s", [("3 × 10⁶ m/s", "Off by two orders of magnitude."), ("343 m/s", "343 m/s is roughly the speed of sound in air."), ("3 × 10⁵ m/s", "This is the value in km/s, not m/s.")], "The speed of light in vacuum is c ≈ 3.0 × 10⁸ m/s.", "CODATA / NCERT Physics"),
    ("physics", 9, 12, "Which law states that an object remains at rest or in uniform motion unless acted upon by an external unbalanced force?", "Newton's First Law of Motion", [("Newton's Second Law", "F = ma relates net force to acceleration."), ("Newton's Third Law", "Every action has an equal and opposite reaction."), ("Ohm's Law", "Ohm's Law relates voltage, current, and resistance.")], "Newton's First Law defines inertia.", "NCERT Physics foundational concept"),
]


class ScienceEngine(QuestionGenerator):
    """Generates algorithmic Physics numericals and verified Science/PCB questions."""

    engine_key = "science"
    supported_question_types = ("mcq_single", "true_false", "fill_blank", "numerical", "short_answer", "assertion_reason")

    def supports(self, config: GenerationConfig) -> bool:
        return config.engine_key == "science" or any(
            k in config.subject.lower() for k in ("science", "physics", "chemistry", "biology")
        )

    def _build_numerical(self, domain: str, grade: int, rng: random.Random) -> dict[str, object] | None:
        if grade < 6:
            return None
        opts = ["speed", "density"]
        if grade >= 8:
            opts.append("force")
        if grade >= 9:
            opts.extend(["ohms_law", "kinetic_energy"])
        if domain == "chemistry" and grade >= 9:
            opts = ["density"]
        if domain == "biology":
            return None
        mode = rng.choice(opts)
        if mode == "speed":
            t = rng.randint(2, 12)
            v = rng.randint(5, 25)
            d = v * t
            return {
                "prompt": f"A cyclist travels {d} km in {t} hours at a steady pace. What is the average speed (in km/h)?",
                "answer": f"{v}",
                "distractors": [(str(d * t), "Multiplied distance and time instead of dividing."), (str(d + t), "Added distance and time."), (str(v + 2), "Division slip.")],
                "explanation": f"Speed = Distance ÷ Time = {d} ÷ {t} = {v} km/h.",
                "math_expr": f"{d}/{t}",
                "expected_numeric": str(v),
            }
        if mode == "density":
            vol = rng.randint(2, 10)
            rho = rng.randint(2, 12)
            mass = vol * rho
            return {
                "prompt": f"A block has a mass of {mass} g and a volume of {vol} cm³. Calculate its density (in g/cm³).",
                "answer": str(rho),
                "distractors": [(str(mass * vol), "Multiplied mass and volume instead of dividing."), (str(mass - vol), "Subtracted volume from mass."), (str(rho + 1), "Arithmetic error.")],
                "explanation": f"Density = Mass ÷ Volume = {mass} ÷ {vol} = {rho} g/cm³.",
                "math_expr": f"{mass}/{vol}",
                "expected_numeric": str(rho),
            }
        if mode == "force":
            m, a = rng.randint(2, 15), rng.randint(2, 10)
            f = m * a
            return {
                "prompt": f"Find the net force (in N) required to accelerate a {m} kg object at {a} m/s².",
                "answer": str(f),
                "distractors": [(str(m + a), "Added mass and acceleration instead of multiplying."), (str(f + m), "Multiplication slip."), (str(max(1, m // a if a else 1)), "Divided mass by acceleration.")],
                "explanation": f"Using Newton's Second Law, F = m × a = {m} × {a} = {f} N.",
                "math_expr": f"{m}*{a}",
                "expected_numeric": str(f),
            }
        if mode == "ohms_law":
            i_val, r_val = rng.randint(2, 10), rng.randint(2, 15)
            v_val = i_val * r_val
            return {
                "prompt": f"A current of {i_val} A flows through a resistor of {r_val} Ω. What is the potential difference (in V)?",
                "answer": str(v_val),
                "distractors": [(str(i_val + r_val), "Added I and R instead of multiplying."), (str(max(1, r_val // i_val)), "Divided resistance by current."), (str(v_val + r_val), "Multiplication slip.")],
                "explanation": f"By Ohm's Law, V = I × R = {i_val} × {r_val} = {v_val} V.",
                "math_expr": f"{i_val}*{r_val}",
                "expected_numeric": str(v_val),
            }
        m = rng.choice([2, 4, 6, 8, 10])
        v = rng.randint(2, 10)
        ke = (m * v * v) // 2
        return {
            "prompt": f"Calculate the kinetic energy (in J) of a {m} kg ball moving at {v} m/s.",
            "answer": str(ke),
            "distractors": [(str(m * v * v), "Forgot the 1/2 factor in KE = ½mv²."), (str(m * v), "Computed momentum (mv) instead of kinetic energy."), (str((m * v) // 2), "Forgot to square velocity v.")],
            "explanation": f"KE = ½ × {m} × {v}² = {ke} J.",
            "math_expr": f"({m}*{v}*{v})/2",
            "expected_numeric": str(ke),
        }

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
        skill = target_skill or (config.skills[0] if config.skills else "Scientific understanding")
        qtype = target_type or (config.question_types[0] if config.question_types else "mcq_single")
        sub_l = config.subject.lower()
        domain = "physics" if "phys" in sub_l else ("chemistry" if "chem" in sub_l else ("biology" if "bio" in sub_l else "all"))

        pool = [f for f in _SCIENCE_BANK if (domain == "all" or f[0] == domain) and f[1] <= config.grade_number <= f[2]]
        if not pool:
            pool = [f for f in _SCIENCE_BANK if domain == "all" or f[0] == domain] or _SCIENCE_BANK

        items: list[GeneratedItem] = []
        for _ in range(count):
            num = self._build_numerical(domain, config.grade_number, rng) if (qtype == "numerical" or rng.random() < 0.45) else None
            if num:
                prompt, ans, dists, expl = str(num["prompt"]), str(num["answer"]), num["distractors"], str(num["explanation"])
                src, method = "LearnLens Physics Formula Solver", "algorithmic"
                ans_data = {"expected_answer": ans, "math_expr": num["math_expr"], "expected_numeric": num["expected_numeric"]}
            else:
                _, _, _, prompt, ans, dists, expl, src = rng.choice(pool)
                method = "verified_content"
                ans_data = {"expected_answer": ans}

            prov = {"engine": self.engine_key, "method": method, "source_reference": src}
            if qtype in {"numerical", "fill_blank", "short_answer"}:
                items.append(GeneratedItem(
                    question_text=prompt, question_type=qtype, options={}, correct_option=ans[:16],
                    explanation=expl, skill=skill, difficulty=diff, cognitive_level=bloom,
                    misconception_mappings={}, engine_key=self.engine_key, generation_method=method,
                    answer_data=ans_data, provenance=prov, source_reference=src,
                ))
            elif qtype == "true_false":
                is_true = rng.choice([True, False])
                shown = ans if is_true else dists[0][0]
                items.append(GeneratedItem(
                    question_text=f"True or False: For '{prompt}' the answer is {shown}.",
                    question_type="true_false", options={"A": "True", "B": "False"},
                    correct_option="A" if is_true else "B", explanation=expl, skill=skill,
                    difficulty=diff, cognitive_level=bloom,
                    misconception_mappings={"A": "" if is_true else "Confused scientific terms or formula.", "B": "Rejected a verified scientific fact." if is_true else ""},
                    engine_key=self.engine_key, generation_method=method,
                    answer_data={"expected_answer": "True" if is_true else "False"}, provenance=prov, source_reference=src,
                ))
            else:
                options, correct_key, misc = make_mcq_options(rng, ans, dists)
                items.append(GeneratedItem(
                    question_text=prompt, question_type="mcq_single", options=options,
                    correct_option=correct_key, explanation=expl, skill=skill,
                    difficulty=diff, cognitive_level=bloom, misconception_mappings=misc,
                    engine_key=self.engine_key, generation_method=method,
                    answer_data=ans_data, provenance=prov, source_reference=src,
                ))
        return items
