"""Algorithmic & verified-concept Computer Science engine."""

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

_CS_FACTS = [
    ("Which memory is volatile and loses its data when power is turned off?", "RAM", [("ROM", "ROM retains firmware without power."), ("SSD", "SSDs store data persistently."), ("Hard Disk", "Hard disks are non-volatile.")], "RAM (Random Access Memory) requires power to retain active data.", 1, 12),
    ("Which data structure follows the LIFO (Last In, First Out) principle?", "Stack", [("Queue", "Queues follow FIFO."), ("Array", "Arrays provide indexed access."), ("Linked List", "Linked lists do not enforce LIFO by default.")], "In a stack, the last item pushed is the first item popped.", 9, 12),
    ("Which data structure follows the FIFO (First In, First Out) principle?", "Queue", [("Stack", "Stacks follow LIFO."), ("Binary Tree", "Trees are hierarchical."), ("Graph", "Graphs model networks.")], "In a queue, items exit in arrival order (FIFO).", 9, 12),
    ("What is the time complexity of binary search on a sorted array of n elements?", "O(log n)", [("O(n)", "O(n) is linear search."), ("O(n²)", "Typical of nested loops."), ("O(1)", "Direct indexing, not search.")], "Each step halves the search range, yielding O(log n).", 11, 12),
    ("Which device forwards network frames inside a LAN using MAC addresses?", "Switch", [("Monitor", "Output device."), ("Microphone", "Audio input device."), ("Plotter", "Printing device.")], "Switches forward Ethernet frames within a LAN via MAC addresses.", 6, 12),
    ("Which language is directly executed by a CPU without translation?", "Machine language (binary)", [("Python", "Requires an interpreter."), ("HTML", "Markup language."), ("SQL", "Database query language.")], "CPUs directly execute binary machine instructions.", 3, 12),
    ("What does CPU stand for?", "Central Processing Unit", [("Computer Power Unit", "Power comes from PSU."), ("Central Printing Unit", "Printers are peripherals."), ("Core Program Utility", "Not a hardware term.")], "CPU stands for Central Processing Unit.", 1, 8),
    ("In HTML, which tag defines the largest top-level heading?", "<h1>", [("<h6>", "Smallest heading."), ("<p>", "Defines a paragraph."), ("<head>", "Metadata section.")], "HTML headings run from <h1> (largest) to <h6> (smallest).", 6, 12),
    ("What is a finite step-by-step set of instructions to solve a problem called?", "Algorithm", [("Hardware", "Physical parts."), ("Wallpaper", "Screen background."), ("Compiler", "Translates code.")], "An algorithm is a well-defined finite procedure.", 4, 12),
    ("Which protocol encrypts web traffic between a browser and server?", "HTTPS", [("HTTP", "Unencrypted."), ("BMP", "Image format."), ("CSV", "Tabular text file.")], "HTTPS uses TLS encryption over HTTP.", 7, 12),
]


class ComputerScienceEngine(QuestionGenerator):
    """Generates algorithmic binary/logic/code-trace and verified CS questions."""

    engine_key = "computer_science"
    supported_question_types = ("mcq_single", "true_false", "fill_blank", "numerical", "short_answer")

    def supports(self, config: GenerationConfig) -> bool:
        return config.engine_key == "computer_science" or any(
            k in config.subject.lower() for k in ("computer", "informatics", "coding")
        )

    def _build_algorithmic(self, grade: int, rng: random.Random) -> dict[str, object] | None:
        choices = ["bin_to_dec", "dec_to_bin"] if grade >= 5 else []
        if grade >= 8:
            choices.extend(["code_trace_loop", "boolean_eval"])
        if grade >= 11:
            choices.append("dec_to_hex")
        if not choices:
            return None

        mode = rng.choice(choices)
        if mode == "bin_to_dec":
            val = rng.randint(5, 63 if grade <= 9 else 127)
            b = bin(val)[2:]
            return {
                "prompt": f"Convert the binary number {b}₂ to decimal (base 10).",
                "answer": str(val),
                "distractors": [
                    (str(val + 1), "Off by one in the 2^0 bit."),
                    (str(max(1, val - 1)), "Dropped a low-order bit."),
                    (str(val + 2), "Weighted a bit position incorrectly."),
                ],
                "explanation": f"Summing powers of 2 for each 1-bit in {b}₂ gives {val}.",
                "source_reference": "LearnLens Deterministic Base Conversion Engine",
                "method": "algorithmic",
            }
        if mode == "dec_to_bin":
            val = rng.randint(4, 31 if grade <= 8 else 63)
            b = bin(val)[2:]
            return {
                "prompt": f"What is the binary (base 2) representation of decimal {val}?",
                "answer": b,
                "distractors": [
                    (bin(val + 1)[2:], "Added 1 to the least significant bit."),
                    (bin(max(1, val - 1))[2:], "Subtracted 1 during repeated division."),
                    (b[::-1] if b[::-1] != b else b + "0", "Read remainders in forward instead of reverse order."),
                ],
                "explanation": f"Repeatedly dividing {val} by 2 and reversing remainders yields {b}₂.",
                "source_reference": "LearnLens Deterministic Base Conversion Engine",
                "method": "algorithmic",
            }
        if mode == "dec_to_hex":
            val = rng.randint(16, 127)
            h = format(val, "X")
            return {
                "prompt": f"Convert decimal {val} to hexadecimal (base 16).",
                "answer": h,
                "distractors": [
                    (format(val + 1, "X"), "Miscounted remainder mod 16."),
                    (format(val - 1, "X"), "Off by one in units digit."),
                    (format(val + 16, "X"), "Off by one in 16s digit."),
                ],
                "explanation": f"{val} = {val // 16}×16 + {val % 16} -> {h}₁₆.",
                "source_reference": "LearnLens Deterministic Base Conversion Engine",
                "method": "algorithmic",
            }
        if mode == "boolean_eval":
            a, b, c = rng.choice([True, False]), rng.choice([True, False]), rng.choice([True, False])
            ans = (a and b) or c
            return {
                "prompt": f"Evaluate the Python Boolean expression: ({a} and {b}) or {c}",
                "answer": str(ans),
                "distractors": [
                    (str(not ans), "Applied operator precedence or truth table incorrectly."),
                    ("None", "Boolean operators evaluate to a truth value here."),
                    ("Error", "The expression is valid Python syntax."),
                ],
                "explanation": f"({a} and {b}) is {a and b}; ({a and b} or {c}) is {ans}.",
                "source_reference": "LearnLens Deterministic Logic Evaluator",
                "method": "algorithmic",
            }
        start, end, step = rng.randint(1, 3), rng.randint(5, 8), rng.choice([1, 2])
        total = sum(range(start, end, step))
        return {
            "prompt": f"What does this Python snippet print?\ns = 0\nfor i in range({start}, {end}, {step}):\n    s += i\nprint(s)",
            "answer": str(total),
            "distractors": [
                (str(total + end), "Included exclusive stop value of range()."),
                (str(max(0, total - start)), "Missed the first loop iteration."),
                (str(len(range(start, end, step))), "Counted iterations instead of summing i."),
            ],
            "explanation": f"range({start}, {end}, {step}) produces {list(range(start, end, step))}, whose sum is {total}.",
            "source_reference": "LearnLens Deterministic Loop Tracer",
            "method": "algorithmic",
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
        skill = target_skill or (config.skills[0] if config.skills else "Computing concepts")
        qtype = target_type or (config.question_types[0] if config.question_types else "mcq_single")
        fact_pool = [f for f in _CS_FACTS if f[4] <= config.grade_number <= f[5]] or _CS_FACTS
        items: list[GeneratedItem] = []

        for _ in range(count):
            alg = self._build_algorithmic(config.grade_number, rng) if rng.random() < 0.65 else None
            if alg:
                prompt, ans, dists, expl, src, method = str(alg["prompt"]), str(alg["answer"]), alg["distractors"], str(alg["explanation"]), str(alg["source_reference"]), str(alg["method"])
            else:
                prompt, ans, dists, expl, _, _ = rng.choice(fact_pool)
                src, method = "LearnLens Verified CS Concept Bank (NCERT-aligned)", "verified_content"

            if qtype in {"numerical", "fill_blank", "short_answer"}:
                items.append(GeneratedItem(
                    question_text=prompt, question_type=qtype, options={}, correct_option=ans[:16],
                    explanation=expl, skill=skill, difficulty=diff, cognitive_level=bloom,
                    misconception_mappings={}, engine_key=self.engine_key, generation_method=method,
                    answer_data={"expected_answer": ans}, provenance={"engine": self.engine_key, "method": method, "source_reference": src}, source_reference=src,
                ))
            elif qtype == "true_false":
                is_true = rng.choice([True, False])
                shown = ans if is_true else dists[0][0]
                items.append(GeneratedItem(
                    question_text=f"True or False: For '{prompt}' the answer is {shown}.",
                    question_type="true_false", options={"A": "True", "B": "False"},
                    correct_option="A" if is_true else "B", explanation=expl, skill=skill,
                    difficulty=diff, cognitive_level=bloom,
                    misconception_mappings={"A": "" if is_true else "Accepted an incorrect statement.", "B": "Rejected a verified fact." if is_true else ""},
                    engine_key=self.engine_key, generation_method=method,
                    answer_data={"expected_answer": "True" if is_true else "False"},
                    provenance={"engine": self.engine_key, "method": method, "source_reference": src}, source_reference=src,
                ))
            else:
                options, correct_key, misc = make_mcq_options(rng, ans, dists)
                items.append(GeneratedItem(
                    question_text=prompt, question_type="mcq_single", options=options,
                    correct_option=correct_key, explanation=expl, skill=skill,
                    difficulty=diff, cognitive_level=bloom, misconception_mappings=misc,
                    engine_key=self.engine_key, generation_method=method,
                    answer_data={"expected_answer": ans},
                    provenance={"engine": self.engine_key, "method": method, "source_reference": src}, source_reference=src,
                ))
        return items
