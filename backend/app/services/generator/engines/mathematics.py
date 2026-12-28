"""Algorithmic Mathematics engine using exact Fraction arithmetic and SymPy."""

from __future__ import annotations

from fractions import Fraction
import math
import random
import re
from typing import Any

import sympy as sp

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


def _fmt_frac(value: Fraction) -> str:
    return str(value.numerator) if value.denominator == 1 else f"{value.numerator}/{value.denominator}"


def _fmt_num(val: float | int | Fraction) -> str:
    if isinstance(val, Fraction):
        return _fmt_frac(val)
    if isinstance(val, int):
        return str(val)
    if math.isclose(val, round(val), abs_tol=1e-9):
        return str(int(round(val)))
    return f"{val:.2f}".rstrip("0").rstrip(".")


def _numeric_distractors(correct: Fraction | int, offsets: list[tuple[Fraction | int, str]]) -> list[tuple[str, str]]:
    c_val = _fmt_num(correct)
    out: list[tuple[str, str]] = []
    seen = {c_val}
    for cand, misc in offsets:
        label = _fmt_num(cand)
        if label not in seen:
            seen.add(label)
            out.append((label, misc))
    return out


class MathematicsEngine(QuestionGenerator):
    """Generates fresh, independently recomputed Mathematics questions for Classes 1-12."""

    engine_key = "mathematics"
    supported_question_types = (
        "mcq_single",
        "numerical",
        "fill_blank",
        "true_false",
        "application",
        "short_answer",
        "assertion_reason",
    )

    def supports(self, config: GenerationConfig) -> bool:
        return config.engine_key == "mathematics" or "math" in config.subject.lower()

    def _pick_kind(self, hint: str, grade: int, rng: random.Random) -> str:
        s = hint.lower()
        if any(k in s for k in ("fraction", "mixed")):
            return "fractions"
        if "decimal" in s:
            return "decimals"
        if any(k in s for k in ("percent", "profit", "loss", "interest")):
            return "percentages"
        if re.search(r"\bratio\b|\bproportion\b", s):
            return "ratio"
        if any(k in s for k in ("calcul", "deriv", "differentiat")):
            return "calculus" if grade >= 11 else "linear_eq"
        if any(k in s for k in ("trig", "sin", "cos", "tan")):
            return "trigonometry" if grade >= 10 else "geometry"
        if any(k in s for k in ("quad",)):
            return "quadratic" if grade >= 9 else "linear_eq"
        if any(k in s for k in ("algebra", "equation", "linear", "polynomial")):
            return "linear_eq" if grade >= 6 else "arithmetic"
        if "probab" in s:
            return "probability" if grade >= 7 else "statistics"
        if any(k in s for k in ("stat", "mean", "average", "data")):
            return "statistics"
        if any(k in s for k in ("area", "perim", "volume", "mensur")):
            return "mensuration"
        if any(k in s for k in ("unit", "convert", "length", "weight", "mass", "capac", "volume", "measure")):
            return "measurement"
        if any(k in s for k in ("angle", "triang", "geom", "shape")):
            return "angle_classify" if grade <= 5 else "geometry"
        if any(k in s for k in ("multi", "divis", "factor", "lcm", "hcf")):
            return "number_ops"
        if any(k in s for k in ("arith", "mental", "add", "sub", "place", "number")):
            return "arithmetic"
        if grade <= 3:
            return rng.choice(["arithmetic", "number_ops"])
        if grade <= 5:
            return rng.choice(["arithmetic", "fractions", "decimals", "mensuration", "number_ops"])
        if grade <= 8:
            return rng.choice(["fractions", "decimals", "percentages", "ratio", "linear_eq", "mensuration", "statistics", "geometry"])
        if grade <= 10:
            return rng.choice(["linear_eq", "quadratic", "trigonometry", "mensuration", "probability", "statistics"])
        return rng.choice(["calculus", "quadratic", "trigonometry", "probability", "statistics"])

    def _build_problem(self, kind: str, grade: int, diff: str, rng: random.Random) -> dict[str, Any]:
        scale = {"very_easy": 1, "easy": 1, "medium": 2, "hard": 3, "very_hard": 4}.get(diff, 2)

        if kind == "fractions":
            d1 = rng.choice([2, 3, 4, 5, 6, 8, 10, 12] if scale >= 2 else [2, 3, 4, 5, 6])
            d2 = d1 if (grade <= 4 and scale == 1) else rng.choice([2, 3, 4, 5, 6, 8, 10])
            n1, n2 = rng.randint(1, d1 - 1), rng.randint(1, d2 - 1)
            op = rng.choice(["+", "-"]) if scale >= 2 else "+"
            f1, f2 = Fraction(n1, d1), Fraction(n2, d2)
            if op == "-":
                if f1 == f2:
                    d1 = max(3, d1)
                    n1 = 1 if f2 != Fraction(1, d1) else d1 - 1
                    f1 = Fraction(n1, d1)
                if f1 < f2:
                    f1, f2 = f2, f1
                n1, d1, n2, d2 = f1.numerator, f1.denominator, f2.numerator, f2.denominator
            ans = f1 + f2 if op == "+" else f1 - f2
            wrong_sum = Fraction(n1 + n2, d1 + d2) if op == "+" else Fraction(max(1, abs(n1 - n2)), max(1, abs(d1 - d2) or 1))
            wrong_op = (f1 - f2) if (op == "+" and f1 > f2) else (f1 + f2)
            distractors = _numeric_distractors(ans, [
                (wrong_sum, "Added or subtracted numerators and denominators directly instead of using a common denominator."),
                (wrong_op, "Applied the opposite arithmetic operation."),
                (ans + Fraction(1, max(d1, d2)), "Made a counting slip after finding the common denominator."),
                (max(Fraction(1, 12), ans - Fraction(1, max(d1, d2))), "Off by one unit part in the numerator."),
                (ans + Fraction(1, min(d1, d2)), "Added one extra unit fraction during simplification."),
                (Fraction(max(1, n1 + n2), max(d1, d2)), "Used only the larger denominator instead of the LCM."),
                (ans + Fraction(1, lcm_d) if (lcm_d := math.lcm(d1, d2)) > 0 else ans + Fraction(1, 2), "Off by one equivalent fraction step."),
                (ans + Fraction(1, 4), "Rounding or simplification slip."),
                (ans + Fraction(1, 2), "Added an extra half while combining fractions."),
                (ans + Fraction(1, 3), "Estimated the fraction sum incorrectly."),
                (Fraction(max(1, n1 + n2), d1 + d2 + 1), "Miscomputed the denominator when combining."),
            ])
            lcm_d = math.lcm(d1, d2)
            return {
                "prompt": f"What is {n1}/{d1} {op} {n2}/{d2} in simplest form?",
                "answer": _fmt_frac(ans),
                "distractors": distractors,
                "explanation": f"Use common denominator {lcm_d}: {n1*(lcm_d//d1)}/{lcm_d} {op} {n2*(lcm_d//d2)}/{lcm_d} = {_fmt_frac(ans)}.",
                "math_expr": f"{n1}/{d1} {op} {n2}/{d2}",
                "expected_numeric": _fmt_frac(ans),
                "false_claim": _fmt_frac(wrong_sum if wrong_sum != ans else ans + Fraction(1, d1)),
                "true_false_stmt": f"{n1}/{d1} {op} {n2}/{d2} = ",
            }

        if kind == "decimals":
            places = 1 if scale <= 2 else 2
            div = 10**places
            a, b = Fraction(rng.randint(12, 95 * scale), div), Fraction(rng.randint(11, 89 * scale), div)
            op = rng.choice(["+", "-"])
            if op == "-" and a < b:
                a, b = b, a
            ans = a + b if op == "+" else a - b
            ans_s = f"{float(ans):.{places}f}"
            d_list = [
                (f"{float(ans + Fraction(1, div)):.{places}f}", "Small place-value carrying or borrowing slip."),
                (f"{float(ans * 10):.{places}f}", "Misaligned the decimal point by one place."),
                (f"{float(abs(ans - Fraction(1, div))):.{places}f}", "Subtracted or carried incorrectly in the last decimal place."),
                (f"{float(ans + Fraction(10, div)):.{places}f}", "Missed regrouping across the decimal point."),
                (f"{float(ans + Fraction(2, div)):.{places}f}", "Small calculation slip in the final decimal place."),
            ]
            return {
                "prompt": f"Calculate: {float(a):.{places}f} {op} {float(b):.{places}f}",
                "answer": ans_s,
                "distractors": [(v, m) for v, m in d_list if v != ans_s],
                "explanation": f"Align decimal points and compute {float(a):.{places}f} {op} {float(b):.{places}f} = {ans_s}.",
                "math_expr": f"{float(a):.{places}f} {op} {float(b):.{places}f}",
                "expected_numeric": ans_s,
                "false_claim": f"{float(ans + Fraction(1, div)):.{places}f}",
                "true_false_stmt": f"{float(a):.{places}f} {op} {float(b):.{places}f} = ",
            }

        if kind == "percentages":
            pct = rng.choice([5, 10, 15, 20, 25, 30, 40, 50, 75] if scale <= 2 else [12, 15, 18, 25, 35, 45, 60])
            base = rng.choice([40, 60, 80, 100, 120, 150, 200, 240, 300, 400, 500])
            ans = Fraction(pct * base, 100)
            return {
                "prompt": f"What is {pct}% of {base}?",
                "answer": _fmt_num(ans),
                "distractors": _numeric_distractors(ans, [
                    (Fraction(pct + base, 1), "Added the percentage and whole instead of multiplying."),
                    (ans * 10, "Divided by 10 instead of 100."),
                    (ans + 5, "Multiplication or rounding error."),
                    (max(Fraction(1), ans - 5), "Subtracted incorrectly from a mental benchmark."),
                ]),
                "explanation": f"({pct}/100) × {base} = {_fmt_num(ans)}.",
                "math_expr": f"({pct}/100)*{base}",
                "expected_numeric": _fmt_num(ans),
                "false_claim": _fmt_num(ans + 10),
                "true_false_stmt": f"{pct}% of {base} is ",
            }

        if kind == "ratio":
            r1, r2 = rng.randint(1, 5), rng.randint(2, 7)
            while math.gcd(r1, r2) != 1:
                r2 += 1
            mult = rng.randint(2, 6 * scale)
            total = (r1 + r2) * mult
            ask_first = rng.choice([True, False])
            ans = (r1 if ask_first else r2) * mult
            other = (r2 if ask_first else r1) * mult
            label = "first" if ask_first else "second"
            return {
                "prompt": f"Divide {total} in the ratio {r1}:{r2}. What is the {label} share?",
                "answer": str(ans),
                "distractors": _numeric_distractors(ans, [
                    (other, "Reported the other share of the ratio."),
                    (mult, "Found one ratio unit but forgot to multiply."),
                    (total // 2, "Split equally instead of using the ratio."),
                    (ans + mult, "Added an extra ratio unit."),
                    (total, "Reported the whole amount instead of one share."),
                    (ans + 1, "Arithmetic slip while multiplying the ratio unit."),
                    (max(1, ans - 1), "Off-by-one slip in the final share."),
                ]),
                "explanation": f"Total parts = {r1 + r2}, each part = {mult}. The {label} share is {ans}.",
                "math_expr": f"({r1 if ask_first else r2})*({total}/({r1}+{r2}))",
                "expected_numeric": str(ans),
                "false_claim": str(other if other != ans else ans + mult),
                "true_false_stmt": f"When {total} is divided in {r1}:{r2}, the {label} share is ",
            }

        if kind == "linear_eq":
            x = sp.Symbol("x")
            sol, a, b = rng.randint(2, 12 + scale * 3), rng.randint(2, 5 + scale), rng.randint(1, 15 * scale)
            op = rng.choice(["+", "-"])
            rhs = a * sol + b if op == "+" else a * sol - b
            ans = int(sp.solve(sp.Eq(a * x + (b if op == "+" else -b), rhs), x)[0])
            return {
                "prompt": f"Solve for x: {a}x {op} {b} = {rhs}",
                "answer": str(ans),
                "distractors": _numeric_distractors(ans, [
                    (ans + 1, "Arithmetic slip in the final division step."),
                    (max(0, (rhs + (b if op == "+" else -b)) // a), "Transposed the constant with the wrong sign."),
                    (abs(rhs - (b if op == "+" else -b)), "Forgot to divide by the coefficient of x."),
                    (ans + 2, "Sign or division error while isolating x."),
                ]),
                "explanation": f"{a}x = {a * sol}, so x = {a * sol} ÷ {a} = {ans}.",
                "math_expr": f"({rhs} {'-' if op == '+' else '+'} {b})/{a}",
                "expected_numeric": str(ans),
                "false_claim": str(ans + 2),
                "true_false_stmt": f"If {a}x {op} {b} = {rhs}, then x = ",
            }

        if kind == "quadratic":
            r1 = rng.randint(1, 6)
            r2 = rng.randint(r1 + 1, 9)
            x = sp.Symbol("x")
            roots = sorted(int(v) for v in sp.solve(x**2 - (r1 + r2) * x + r1 * r2, x))
            ans = f"{roots[0]} and {roots[1]}"
            return {
                "prompt": f"Find the roots of x^2 - {r1 + r2}x + {r1 * r2} = 0.",
                "answer": ans,
                "distractors": [
                    (f"-{roots[0]} and -{roots[1]}", "Reversed the signs of the roots."),
                    (f"{roots[0]} and {roots[1] + 1}", "Factored the constant term inaccurately."),
                    (f"{roots[0] + 1} and {roots[1] + 1}", "Confused sum of roots with individual roots."),
                ],
                "explanation": f"Factor as (x - {r1})(x - {r2}) = 0, giving x = {roots[0]} and {roots[1]}.",
                "false_claim": f"-{roots[0]} and -{roots[1]}",
                "true_false_stmt": f"Roots of x^2 - {r1 + r2}x + {r1 * r2} = 0 are ",
            }

        if kind == "trigonometry":
            table = [
                ("sin(30°)", "1/2", [("√3/2", "Confused sin(30°) with cos(30°)."), ("1", "Confused sin(30°) with tan(45°)."), ("1/√2", "Confused 30° with 45°.")]),
                ("cos(60°)", "1/2", [("√3/2", "Confused cos(60°) with sin(60°)."), ("0", "Confused cos(60°) with cos(90°)."), ("1", "Confused cos(60°) with cos(0°).")]),
                ("tan(45°)", "1", [("0", "Confused tan(45°) with tan(0°)."), ("√3", "Confused tan(45°) with tan(60°)."), ("1/2", "Mixed up tangent and sine.")]),
                ("sin(90°)", "1", [("0", "Confused sin(90°) with cos(90°)."), ("1/2", "Confused 90° with 30°."), ("√3/2", "Confused 90° with 60°.")]),
                ("cos(0°)", "1", [("0", "Confused cos(0°) with sin(0°)."), ("1/2", "Confused 0° with 60°."), ("1/√2", "Confused 0° with 45°.")]),
                ("tan(60°)", "√3", [("1/√3", "Confused tan(60°) with tan(30°)."), ("1", "Confused tan(60°) with tan(45°)."), ("√3/2", "Reported sin(60°).")]),
            ]
            ratio_expr, ans, dists = rng.choice(table)
            return {
                "prompt": f"What is the exact value of {ratio_expr}?",
                "answer": ans,
                "distractors": dists,
                "explanation": f"By standard special-angle ratios, {ratio_expr} = {ans}.",
                "false_claim": dists[0][0],
                "true_false_stmt": f"The exact value of {ratio_expr} is ",
            }

        if kind == "calculus":
            x = sp.Symbol("x")
            coeff, power, val = rng.randint(2, 7), rng.randint(2, 4 + (1 if scale >= 3 else 0)), rng.randint(1, 3)
            expr = coeff * x**power
            ans = int(sp.diff(expr, x).subs(x, val))
            return {
                "prompt": f"If f(x) = {coeff}x^{power}, find f'({val}).",
                "answer": str(ans),
                "distractors": _numeric_distractors(ans, [
                    (int(expr.subs(x, val)), "Evaluated f(x) instead of its derivative f'(x)."),
                    (coeff * val**(power - 1), "Forgot to multiply by the exponent."),
                    (coeff * power * val**power, "Forgot to decrement the exponent by 1."),
                    (ans + coeff, "Arithmetic slip during substitution."),
                ]),
                "explanation": f"f'(x) = {coeff * power}x^{power - 1}, so f'({val}) = {ans}.",
                "math_expr": f"{coeff}*{power}*({val}**{power - 1})",
                "expected_numeric": str(ans),
                "false_claim": str(int(expr.subs(x, val))),
                "true_false_stmt": f"For f(x) = {coeff}x^{power}, f'({val}) = ",
            }

        if kind == "mensuration":
            length, width = rng.randint(4, 12 + scale * 4), rng.randint(3, 10 + scale * 3)
            if rng.choice([True, False]):
                ans, perim = length * width, 2 * (length + width)
                return {
                    "prompt": f"A rectangular garden is {length} m long and {width} m wide. What is its area (in m²)?",
                    "answer": str(ans),
                    "distractors": _numeric_distractors(ans, [
                        (perim, "Calculated perimeter instead of area."),
                        (length + width, "Added length and width instead of multiplying."),
                        (ans + width, "Multiplication slip."),
                        (ans + length, "Added one extra row while computing area."),
                        (max(1, ans - width), "Missed one row while computing area."),
                        (ans + 2, "Small calculation slip."),
                    ]),
                    "explanation": f"Area = {length} × {width} = {ans} m².",
                    "math_expr": f"{length}*{width}",
                    "expected_numeric": str(ans),
                    "false_claim": str(perim),
                    "true_false_stmt": f"Area of a {length} m by {width} m rectangle (m²) is ",
                }
            ans = 2 * (length + width)
            return {
                "prompt": f"Find the perimeter (in cm) of a rectangle with length {length} cm and breadth {width} cm.",
                "answer": str(ans),
                "distractors": _numeric_distractors(ans, [
                    (length + width, "Added only two sides instead of four."),
                    (length * width, "Calculated area instead of perimeter."),
                    (2 * length + width, "Missed one breadth side."),
                    (length + 2 * width, "Missed one length side."),
                    (ans + 2, "Addition slip while summing sides."),
                    (max(1, ans - 2), "Counting slip around the boundary."),
                ]),
                "explanation": f"Perimeter = 2 × ({length} + {width}) = {ans} cm.",
                "math_expr": f"2*({length}+{width})",
                "expected_numeric": str(ans),
                "false_claim": str(length + width),
                "true_false_stmt": f"Perimeter of a {length} cm by {width} cm rectangle (cm) is ",
            }

        if kind == "angle_classify":
            choice = rng.choice(["acute", "right", "obtuse"])
            if choice == "acute":
                deg = rng.randint(15, 85)
                ans = "Acute angle"
                expl = f"An angle measuring {deg}° is less than 90°, so it is an acute angle."
                dists = [
                    ("Right angle", "A right angle measures exactly 90°."),
                    ("Obtuse angle", "An obtuse angle is greater than 90° and less than 180°."),
                    ("Straight angle", "A straight angle measures exactly 180°."),
                ]
            elif choice == "right":
                deg = 90
                ans = "Right angle"
                expl = "An angle measuring exactly 90° (like the corner of a book) is a right angle."
                dists = [
                    ("Acute angle", "Acute angles are strictly less than 90°."),
                    ("Obtuse angle", "Obtuse angles are strictly greater than 90°."),
                    ("Straight angle", "A straight angle measures 180°."),
                ]
            else:
                deg = rng.randint(95, 170)
                ans = "Obtuse angle"
                expl = f"An angle measuring {deg}° is greater than 90° and less than 180°, so it is an obtuse angle."
                dists = [
                    ("Acute angle", "Acute angles are less than 90°."),
                    ("Right angle", "A right angle measures exactly 90°."),
                    ("Straight angle", "A straight angle measures exactly 180°."),
                ]
            return {
                "prompt": f"An angle measures {deg}°. What type of angle is it?",
                "answer": ans,
                "distractors": dists,
                "explanation": expl,
                "false_claim": dists[0][0],
                "true_false_stmt": f"An angle of {deg}° is classified as a(n) ",
            }

        if kind == "measurement":
            conv = rng.choice([
                ("km", "m", 1000, rng.randint(2, 9)),
                ("m", "cm", 100, rng.randint(2, 12)),
                ("kg", "g", 1000, rng.randint(2, 8)),
                ("L", "mL", 1000, rng.randint(2, 7)),
            ])
            src_u, dst_u, factor, qty = conv
            ans = qty * factor
            return {
                "prompt": f"Convert {qty} {src_u} into {dst_u}.",
                "answer": str(ans),
                "distractors": _numeric_distractors(ans, [
                    (qty * (factor // 10), "Used a conversion factor off by one power of 10."),
                    (qty * (factor * 10), "Added an extra zero during unit conversion."),
                    (qty + factor, "Added the conversion factor instead of multiplying."),
                    (ans + factor, "Multiplied by one extra unit."),
                    (max(1, ans - factor), "Multiplied by one fewer unit."),
                ]),
                "explanation": f"1 {src_u} = {factor} {dst_u}, so {qty} {src_u} = {qty} × {factor} = {ans} {dst_u}.",
                "math_expr": f"{qty}*{factor}",
                "expected_numeric": str(ans),
                "false_claim": str(qty * (factor // 10)),
                "true_false_stmt": f"{qty} {src_u} equals {dst_u}: ",
            }

        if kind == "geometry":
            a1 = rng.randint(30, 85)
            a2 = rng.randint(25, 130 - a1)
            ans = 180 - a1 - a2
            return {
                "prompt": f"Two angles of a triangle measure {a1}° and {a2}°. What is the third angle (in degrees)?",
                "answer": str(ans),
                "distractors": _numeric_distractors(ans, [
                    (360 - a1 - a2, "Used 360° instead of triangle angle sum 180°."),
                    (a1 + a2, "Added the angles without subtracting from 180°."),
                    (abs(a1 - a2) or 10, "Subtracted the given angles directly."),
                    (ans + 10, "Subtraction error."),
                ]),
                "explanation": f"Triangle angles sum to 180°: 180° - ({a1}° + {a2}°) = {ans}°.",
                "math_expr": f"180-({a1}+{a2})",
                "expected_numeric": str(ans),
                "false_claim": str(360 - a1 - a2),
                "true_false_stmt": f"Third angle of a triangle with {a1}° and {a2}° is ",
            }

        if kind == "probability":
            r, b, g = rng.randint(2, 6), rng.randint(2, 6), rng.randint(1, 5)
            total = r + b + g
            col, fav = rng.choice([("red", r), ("blue", b), ("green", g)])
            ans = Fraction(fav, total)
            return {
                "prompt": f"A bag has {r} red, {b} blue, and {g} green marbles. What is the probability of picking a {col} marble?",
                "answer": _fmt_frac(ans),
                "distractors": _numeric_distractors(ans, [
                    (Fraction(total - fav, total), "Calculated the complement probability."),
                    (Fraction(1, total), "Used 1 instead of favourable outcomes."),
                    (Fraction(fav, total + 1), "Miscounted total outcomes."),
                    (Fraction(fav + 1, total), "Added one extra favourable outcome."),
                    (Fraction(max(1, fav - 1), total), "Missed one favourable outcome."),
                ]),
                "explanation": f"Total = {total}. P({col}) = {fav}/{total} = {_fmt_frac(ans)}.",
                "math_expr": f"{fav}/{total}",
                "expected_numeric": _fmt_frac(ans),
                "false_claim": _fmt_frac(Fraction(total - fav, total)),
                "true_false_stmt": f"In a bag of {r} red, {b} blue, {g} green marbles, P({col}) = ",
            }

        if kind == "statistics":
            count = 4 if scale <= 2 else 5
            mean = rng.randint(6, 20)
            vals = [mean + rng.randint(-5, 5) for _ in range(count - 1)]
            last = mean * count - sum(vals)
            while last <= 0:
                mean += 2
                vals = [mean + rng.randint(-4, 4) for _ in range(count - 1)]
                last = mean * count - sum(vals)
            vals.append(last)
            rng.shuffle(vals)
            lstr = ", ".join(str(v) for v in vals)
            return {
                "prompt": f"Find the arithmetic mean (average) of: {lstr}.",
                "answer": str(mean),
                "distractors": _numeric_distractors(mean, [
                    (sum(vals), "Computed the sum without dividing by the count."),
                    (max(vals) - min(vals), "Computed the range instead of the mean."),
                    (mean + 1, "Division or rounding slip."),
                    (max(1, mean - 1), "Miscounted the items."),
                ]),
                "explanation": f"Sum = {sum(vals)} ÷ {count} = {mean}.",
                "math_expr": f"({'+'.join(str(v) for v in vals)})/{count}",
                "expected_numeric": str(mean),
                "false_claim": str(mean + 2),
                "true_false_stmt": f"The mean of {lstr} is ",
            }

        if kind == "number_ops":
            if grade <= 4:
                a, b = rng.randint(3, 9 + scale * 3), rng.randint(2, 9 + scale)
                ans = a * b
                return {
                    "prompt": f"What is {a} × {b}?",
                    "answer": str(ans),
                    "distractors": _numeric_distractors(ans, [
                        (a + b, "Added instead of multiplying."),
                        (ans + a, "Counted one extra group."),
                        (max(1, ans - b), "Missed one group."),
                        (ans + 1, "Counting slip in the final product."),
                        (max(1, ans - 1), "Off-by-one multiplication slip."),
                    ]),
                    "explanation": f"{a} × {b} = {ans}.",
                    "math_expr": f"{a}*{b}",
                    "expected_numeric": str(ans),
                    "false_claim": str(ans + a),
                    "true_false_stmt": f"{a} × {b} = ",
                }
            a = rng.randint(2, 8) * rng.choice([2, 3])
            b = rng.randint(2, 9) * rng.choice([2, 3])
            while a == b:
                b += 3
            ask_lcm = rng.choice([True, False])
            ans = math.lcm(a, b) if ask_lcm else math.gcd(a, b)
            other = math.gcd(a, b) if ask_lcm else math.lcm(a, b)
            label = "LCM" if ask_lcm else "HCF"
            return {
                "prompt": f"Find the {label} of {a} and {b}.",
                "answer": str(ans),
                "distractors": _numeric_distractors(ans, [
                    (other, "Confused LCM with HCF."),
                    (a * b if ask_lcm else max(1, a - b), "Ignored common prime factors." if ask_lcm else "Subtracted instead of factoring."),
                    (ans + 2, "Missed a prime factor."),
                    (a + b, "Added the numbers instead of finding common factors/multiples."),
                    (ans * 2, "Included an extra factor of 2."),
                    (ans + 4, "Calculation slip during factorization."),
                ]),
                "explanation": f"By prime factorization, the {label} of {a} and {b} is {ans}.",
                "false_claim": str(other if other != ans else ans + 1),
                "true_false_stmt": f"The {label} of {a} and {b} is ",
            }

        hi = {1: 20, 2: 50, 3: 100, 4: 250, 5: 600}.get(grade, 500)
        a, b = rng.randint(max(2, hi // 10), hi), rng.randint(max(2, hi // 12), hi // 2)
        op = rng.choice(["+", "-"])
        if op == "-" and a < b:
            a, b = b, a
        ans = a + b if op == "+" else a - b
        return {
            "prompt": f"Compute: {a} {op} {b}",
            "answer": str(ans),
            "distractors": _numeric_distractors(ans, [
                (ans + 10, "Place-value carry/borrow error."),
                (max(0, ans - 10), "Missed a regrouped ten."),
                (ans + 1, "Counting slip in the ones place."),
                (a - b if op == "+" else a + b, "Applied the opposite operation."),
            ]),
            "explanation": f"{a} {op} {b} = {ans}.",
            "math_expr": f"{a} {op} {b}",
            "expected_numeric": str(ans),
            "false_claim": str(ans + 10),
            "true_false_stmt": f"{a} {op} {b} = ",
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
        skill = target_skill or (config.skills[0] if config.skills else "Numerical fluency")
        qtype = target_type or (config.question_types[0] if config.question_types else "mcq_single")
        items: list[GeneratedItem] = []

        for _ in range(count):
            kind = self._pick_kind(f"{skill} {config.topic_name or ''} {config.chapter_name or ''}", config.grade_number, rng)
            prob = self._build_problem(kind, config.grade_number, diff, rng)
            answer_str = prob["answer"]
            expl = prob["explanation"]
            src = f"LearnLens Deterministic Math Solver (SymPy/Fraction) • Class {config.grade_number}"
            answer_data: dict[str, Any] = {"expected_answer": answer_str}
            if "math_expr" in prob:
                answer_data["math_expr"] = prob["math_expr"]
                answer_data["expected_numeric"] = prob["expected_numeric"]
            prov = {"engine": self.engine_key, "method": "algorithmic", "problem_kind": kind, "source_reference": src}

            if qtype == "true_false":
                is_true = rng.choice([True, False])
                shown = answer_str if is_true else prob.get("false_claim", answer_str)
                items.append(GeneratedItem(
                    question_text=f"True or False: {prob.get('true_false_stmt', prob['prompt'] + ' ')}{shown}.",
                    question_type="true_false",
                    options={"A": "True", "B": "False"},
                    correct_option="A" if is_true else "B",
                    explanation=expl, skill=skill, difficulty=diff, cognitive_level=bloom,
                    misconception_mappings={"A": "" if is_true else "Accepted an incorrect value.", "B": "Rejected a valid equation." if is_true else ""},
                    engine_key=self.engine_key, generation_method="algorithmic",
                    answer_data=answer_data, provenance=prov, source_reference=src,
                ))
            elif qtype in {"numerical", "fill_blank", "short_answer"}:
                prompt = prob["prompt"].replace("?", " ____.") if qtype == "fill_blank" and "?" in prob["prompt"] else prob["prompt"]
                items.append(GeneratedItem(
                    question_text=prompt, question_type=qtype, options={}, correct_option=answer_str[:16],
                    explanation=expl, skill=skill, difficulty=diff, cognitive_level=bloom,
                    misconception_mappings={}, engine_key=self.engine_key, generation_method="algorithmic",
                    answer_data=answer_data, provenance=prov, source_reference=src,
                ))
            elif qtype == "assertion_reason":
                options = {
                    "A": "Both Assertion (A) and Reason (R) are true and R correctly explains A.",
                    "B": "Both A and R are true, but R does not correctly explain A.",
                    "C": "A is true, but R is false.",
                    "D": "A is false, but R is true.",
                }
                items.append(GeneratedItem(
                    question_text=f"Assertion (A): {prob.get('true_false_stmt', 'The result is ')}{answer_str}. Reason (R): Step-by-step recomputation confirms this exact value.",
                    question_type="assertion_reason", options=options, correct_option="A",
                    explanation=expl, skill=skill, difficulty=diff, cognitive_level="reasoning",
                    misconception_mappings={"A": "", "B": "Missed link between verification and result.", "C": "Doubted valid math step.", "D": "Miscomputed Assertion (A)."},
                    engine_key=self.engine_key, generation_method="algorithmic",
                    answer_data=answer_data, provenance=prov, source_reference=src,
                ))
            else:
                options, correct_key, misc = make_mcq_options(rng, answer_str, prob["distractors"])
                items.append(GeneratedItem(
                    question_text=f"Real-world application: {prob['prompt']}" if qtype == "application" else prob["prompt"],
                    question_type="application" if qtype == "application" else "mcq_single",
                    options=options, correct_option=correct_key, explanation=expl, skill=skill,
                    difficulty=diff, cognitive_level="application" if qtype == "application" else bloom,
                    misconception_mappings=misc, engine_key=self.engine_key, generation_method="algorithmic",
                    answer_data=answer_data, provenance=prov, source_reference=src,
                ))
        return items
