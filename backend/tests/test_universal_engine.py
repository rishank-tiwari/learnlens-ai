"""Comprehensive tests for multi-board curriculum registry and all 8 subject engines."""

from fastapi.testclient import TestClient
import pytest

from app.services.generator.base import GenerationConfig, TemplateExhaustedError
from app.services.generator.orchestrator import QuestionGenerationOrchestrator
from app.services.generator.template_engine import validate_template_definition


def _seed_via_default(client: TestClient) -> list[dict]:
    import json
    from pathlib import Path

    seed_path = (
        Path(__file__).resolve().parent.parent
        / "app"
        / "data"
        / "curriculum_packs"
        / "registry_seed.json"
    )
    pack = json.loads(seed_path.read_text(encoding="utf-8"))
    r1 = client.post("/api/v1/admin/curriculum/import", json={"source_format": "json", "pack": pack})
    assert r1.status_code == 200, r1.text
    # Re-importing must be safe and idempotent
    r2 = client.post("/api/v1/admin/curriculum/import", json={"source_format": "json", "pack": pack})
    assert r2.status_code == 200
    assert r2.json()["records_created"] == 0
    return client.get("/api/v1/curriculum/boards").json()


def test_all_seven_boards_grades_and_stream_restrictions(client: TestClient) -> None:
    boards = _seed_via_default(client)
    codes = {b["code"] for b in boards}
    assert codes == {"CBSE", "GSEB", "MSBSHSE", "UPMSP", "RBSE", "DBSE", "CISCE"}

    cbse = next(b for b in boards if b["code"] == "CBSE")
    dbse = next(b for b in boards if b["code"] == "DBSE")
    cisce = next(b for b in boards if b["code"] == "CISCE")
    assert "CBSE" in (cbse["notes"] or "")
    assert "Delhi" in (dbse["notes"] or "")
    assert "ICSE" in (cisce["notes"] or "") and "ISC" in (cisce["notes"] or "")

    grades = client.get(f"/api/v1/curriculum/boards/{cbse['id']}/grades").json()
    assert [g["grade_number"] for g in grades] == list(range(1, 13))

    g5 = next(g for g in grades if g["grade_number"] == 5)
    g11 = next(g for g in grades if g["grade_number"] == 11)
    assert g5["requires_stream"] is False
    assert g5["available_streams"] == []
    assert g11["requires_stream"] is True
    assert {s["code"] for s in g11["available_streams"]} == {"science", "commerce", "humanities"}

    # Class 5 should have EVS/MATH, NOT Physics
    g5_subjects = {
        s["code"]
        for s in client.get(f"/api/v1/curriculum/boards/{cbse['id']}/grades/{g5['id']}/subjects").json()
    }
    assert "MATH" in g5_subjects and "EVS" in g5_subjects
    assert "PHY" not in g5_subjects

    # Class 11 Science should have PHY, CHEM, BIO, MATH
    sci_stream = next(s for s in g11["available_streams"] if s["code"] == "science")
    g11_sci = {
        s["code"]
        for s in client.get(
            f"/api/v1/curriculum/boards/{cbse['id']}/grades/{g11['id']}/subjects",
            params={"stream_id": sci_stream["id"]},
        ).json()
    }
    assert {"PHY", "CHEM", "BIO", "MATH"}.issubset(g11_sci)

    # Coverage must NEVER falsely mark imported curriculum as VERIFIED
    cov = client.get("/api/v1/curriculum/coverage", params={"board_code": "CBSE", "grade_number": 5}).json()
    assert len(cov) > 0
    assert all(row["coverage_status"] != "VERIFIED" for row in cov)
    assert all(row["verified_learning_outcomes"] == 0 for row in cov)


def test_csv_import_and_unsafe_template_rejection(client: TestClient) -> None:
    _seed_via_default(client)
    csv_text = (
        "subject_code,grade,chapter_number,chapter_name,topics,skills,boards,source_reference,verification_status\n"
        "MATH,5,99,Data Handling Intro,Pictographs;Bar Graphs,Reading charts,CBSE,Test Pack,IMPORTED\n"
    )
    resp = client.post(
        "/api/v1/admin/curriculum/import",
        json={"source_format": "csv", "pack_name": "test_csv", "csv_text": csv_text},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["records_created"] >= 1

    hist = client.get("/api/v1/admin/curriculum/import-history").json()
    assert any(h["pack_name"] == "test_csv" for h in hist)

    # Reject unsafe executable tokens in JSON templates
    assert validate_template_definition({"prompt": "eval('1+1')", "answer": "2"}) != []
    bad_pack = {
        "pack_name": "bad_tpl",
        "question_templates": [
            {
                "subject_code": "MATH",
                "template_definition": {"prompt": "__import__('os').system('ls')", "answer": "1"},
            }
        ],
    }
    bad_resp = client.post("/api/v1/admin/curriculum/import", json={"source_format": "json", "pack": bad_pack})
    assert bad_resp.status_code == 422


@pytest.mark.parametrize(
    ("subject", "engine_key", "grade", "skill", "qtype"),
    [
        ("Mathematics", "mathematics", 5, "Fractions & decimals", "mcq_single"),
        ("Mathematics", "mathematics", 11, "Calculus", "numerical"),
        ("Science", "science", 9, "Force & motion", "mcq_single"),
        ("English", "english", 6, "Grammar & tenses", "passage_based"),
        ("Hindi", "hindi", 5, "व्याकरण", "mcq_single"),
        ("Social Studies", "social_studies", 8, "Modern Indian History", "mcq_single"),
        ("EVS", "evs", 3, "Plants & animals", "true_false"),
        ("Computer Science", "computer_science", 10, "Binary & number systems", "mcq_single"),
        ("General Knowledge", "general_knowledge", 6, "General awareness", "mcq_single"),
    ],
)
def test_all_eight_engines_generate_valid_items(
    subject: str, engine_key: str, grade: int, skill: str, qtype: str
) -> None:
    orch = QuestionGenerationOrchestrator()
    cfg = GenerationConfig(
        subject=subject,
        subject_code=engine_key.upper()[:6],
        engine_key=engine_key,
        grade_number=grade,
        skills=[skill],
        difficulty="medium",
        question_count=3,
        question_types=[qtype],
        seed=2026,
    )
    items, stats = orch.generate(cfg)
    assert len(items) == 3
    assert stats.generated_count == 3
    assert all(len(it.explanation.strip()) >= 5 for it in items)
    if engine_key == "hindi":
        # Must preserve Unicode Devanagari characters
        assert any("\u0900" <= ch <= "\u097F" for ch in items[0].question_text)


def test_seeded_reproducibility_freshness_and_exhaustion() -> None:
    orch = QuestionGenerationOrchestrator()
    base_cfg = GenerationConfig(
        subject="Mathematics",
        subject_code="MATH",
        engine_key="mathematics",
        grade_number=7,
        skills=["Linear equations"],
        difficulty="hard",
        question_count=5,
        question_types=["mcq_single"],
        seed=777,
    )
    run_a, _ = orch.generate(base_cfg)
    run_b, _ = orch.generate(base_cfg)
    assert [q.question_text for q in run_a] == [q.question_text for q in run_b]

    diff_cfg = GenerationConfig(**{**base_cfg.__dict__, "seed": 888})
    run_c, _ = orch.generate(diff_cfg)
    assert [q.question_text for q in run_a] != [q.question_text for q in run_c]

    # Small finite bank (GK) requesting 25 unique items reports exhaustion gracefully
    gk_cfg = GenerationConfig(
        subject="General Knowledge",
        subject_code="GK",
        engine_key="general_knowledge",
        grade_number=6,
        skills=["General awareness"],
        difficulty="easy",
        question_count=25,
        question_types=["mcq_single"],
        seed=101,
    )
    gk_items, gk_stats = orch.generate(gk_cfg)
    assert gk_stats.exhausted is True
    assert gk_stats.exhaustion_note is not None
    assert len(gk_items) < 25


def test_all_five_difficulty_tiers_supported_by_math_engine() -> None:
    orch = QuestionGenerationOrchestrator()
    for diff in ("very_easy", "easy", "medium", "hard", "very_hard"):
        cfg = GenerationConfig(
            subject="Mathematics",
            subject_code="MATH",
            engine_key="mathematics",
            grade_number=6,
            skills=["Arithmetic fluency"],
            difficulty=diff,
            question_count=2,
            question_types=["mcq_single"],
            seed=99,
        )
        items, _ = orch.generate(cfg)
        assert len(items) == 2
        assert all(i.difficulty == diff for i in items)


def test_cbse_c5_math_very_easy_10_questions_no_option_collision() -> None:
    """Regression: CBSE Class 5 Math very_easy 10-question MCQs must always build 4 distinct options."""
    import random
    from app.services.generator.base import GenerationConfig
    from app.services.generator.engines.mathematics import MathematicsEngine

    eng = MathematicsEngine()
    assert eng._pick_kind("Large Numbers & Operations", 5, random.Random(5)) != "ratio"

    cases = [
        ("Fractions", 1),
        ("Fractions", 7),
        ("Large Numbers & Operations", 5),
        ("Area & Perimeter Basics", 2),
        ("Factors & Multiples", 1),
        ("Decimals & Fractions", 1),
    ]
    for topic, seed in cases:
        cfg = GenerationConfig(
            board_code="CBSE",
            grade_number=5,
            subject="Mathematics",
            subject_code="MATH",
            engine_key="mathematics",
            difficulty="very_easy",
            question_count=10,
            question_types=["mcq_single"],
            topic_name=topic,
            skills=[topic],
            seed=seed,
        )
        items = eng.generate(cfg, 10, random.Random(seed))
        assert len(items) == 10, f"{topic} seed={seed} returned {len(items)}"
        for item in items:
            assert len(item.options) == 4
            assert len({v.strip().lower() for v in item.options.values()}) == 4, item.options
            assert item.correct_option in item.options
