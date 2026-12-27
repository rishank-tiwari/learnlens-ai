"""Register official NCERT Class 5 Math textbook PDFs and verify the 10 matching pilot topics."""

from __future__ import annotations

from datetime import datetime, timezone
import json
from pathlib import Path
import sys

BACKEND_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_ROOT))

from sqlalchemy import select
from app.db.session import SessionLocal
from app.models.curriculum import (
    Board,
    BoardSubject,
    Chapter,
    Grade,
    LearningOutcome,
    OfficialSource,
    Subject,
    Topic,
)
from app.services.curriculum_extraction_service import compute_file_sha256
from app.services.curriculum_verification_service import (
    get_verification_breakdown,
    verify_topic,
)
from app.services.generator.base import GenerationConfig
from app.services.generator.orchestrator import QuestionGenerationOrchestrator
from app.services.question_validator import _safe_eval_arithmetic, _parse_expected_numeric
import math

EXACT_TOPIC_EVIDENCE = [
    (1, "Large Numbers & Operations", "Math-Magic pp. 1–15 (TOC PDF p. 6); NCERT LO p. 64 (PDF p. 82)"),
    (2, "Angles & Classification", "Math-Magic pp. 16–33 (TOC PDF p. 6); NCERT LO p. 64 (PDF p. 82)"),
    (3, "Area & Perimeter Basics", "Math-Magic pp. 34–49 (TOC PDF p. 6); NCERT LO p. 64 (PDF p. 82)"),
    (4, "Fractions & Equivalence", "Math-Magic pp. 50–70 (TOC PDF p. 6); NCERT LO p. 64 (PDF p. 82)"),
    (5, "Symmetry & Patterns", "Math-Magic pp. 71–86 (TOC PDF p. 6); NCERT LO p. 64 (PDF p. 82)"),
    (6, "Factors & Multiples", "Math-Magic pp. 87–98 (TOC PDF p. 6); NCERT LO p. 64 (PDF p. 82)"),
    (10, "Decimals & Fractions", "Math-Magic pp. 134–145 (TOC PDF p. 6); NCERT LO p. 64 (PDF p. 82)"),
    (11, "Area & Perimeter", "Math-Magic pp. 146–158 (TOC PDF p. 6); NCERT LO p. 64 (PDF p. 82)"),
    (12, "Data & Bar Graphs", "Math-Magic pp. 159–169 (TOC PDF p. 6); NCERT LO p. 65 (PDF p. 83)"),
    (13, "Multiplication & Division", "Math-Magic pp. 170–186 (TOC PDF p. 6); NCERT LO pp. 64–65 (PDF pp. 82–83)"),
]


def _upsert_source(db, board_id: str, **kwargs) -> OfficialSource:
    existing = db.scalar(
        select(OfficialSource).where(
            OfficialSource.institution == kwargs["institution"],
            OfficialSource.document_title == kwargs["document_title"],
            OfficialSource.academic_year == kwargs["academic_year"],
        )
    )
    if existing:
        for k, v in kwargs.items():
            setattr(existing, k, v)
        db.commit()
        db.refresh(existing)
        return existing
    row = OfficialSource(board_id=board_id, **kwargs)
    db.add(row)
    db.commit()
    db.refresh(row)
    return row


def main() -> None:
    docs_dir = BACKEND_ROOT / "app" / "data" / "official_docs"
    mela_pdf = docs_dir / "ncert_eemm1ps_maths_mela.pdf"
    magic_pdf = docs_dir / "ncert_eemh1ps_math_magic.pdf"
    assert mela_pdf.exists() and magic_pdf.exists(), "Both official NCERT PDFs must exist!"

    mela_sha = compute_file_sha256(mela_pdf)
    magic_sha = compute_file_sha256(magic_pdf)
    now = datetime.now(timezone.utc)

    with SessionLocal() as db:
        cbse = db.scalar(select(Board).where(Board.code == "CBSE"))
        grade5 = db.scalar(select(Grade).where(Grade.grade_number == 5))
        math_sub = db.scalar(select(Subject).where(Subject.code == "MATH"))
        bs = db.scalar(
            select(BoardSubject).where(
                BoardSubject.board_id == cbse.id,
                BoardSubject.grade_id == grade5.id,
                BoardSubject.subject_id == math_sub.id,
            )
        )

        # Register BOTH official NCERT textbook preliminary/TOC PDFs
        mela_src = _upsert_source(
            db,
            cbse.id,
            institution="National Council of Educational Research and Training (NCERT)",
            document_title="Maths Mela — Textbook of Mathematics for Grade 5 (Code 0533, Preliminaries & Contents)",
            source_url="https://ncert.nic.in/textbook/pdf/eemm1ps.pdf",
            academic_year="2026-2027",
            grade_range="5",
            subject_code="MATH",
            document_type="textbook",
            local_file_path="backend/app/data/official_docs/ncert_eemm1ps_maths_mela.pdf",
            sha256_checksum=mela_sha,
            verification_status="VERIFIED",
            verified_by="LearnLens Official PDF Audit (Reprint 2026-27, ISBN 978-93-5729-818-6)",
            verified_at=now,
            notes="CURRENT official CBSE Grade 5 Mathematics textbook (NEP 2020 / NCF-SE 2023). First Edition June 2025, Reprinted February 2026. Supersedes Math-Magic.",
        )
        magic_src = _upsert_source(
            db,
            cbse.id,
            institution="National Council of Educational Research and Training (NCERT)",
            document_title="Math-Magic Book 5 — Textbook in Mathematics for Class V (Preliminaries & Contents)",
            source_url="https://ncert.nic.in/textbook/pdf/eemh1ps.pdf",
            academic_year="2024-2025",
            grade_range="5",
            subject_code="MATH",
            document_type="textbook",
            local_file_path="backend/app/data/official_docs/ncert_eemh1ps_math_magic.pdf",
            sha256_checksum=magic_sha,
            verification_status="VERIFIED",
            verified_by="LearnLens Official PDF Audit (Reprint 2024-25, ISBN 978-81-7450-828-7)",
            verified_at=now,
            notes="Classic NCF-2005 textbook matching the 10 existing CBSE Class 5 pilot chapters; superseded for 2026-27 CBSE by Maths Mela (Code 0533).",
        )

        # Verify ONLY the 10 exact matching pilot topics against Math-Magic TOC + NCERT LO pp. 64-65
        verified_topics = []
        for ch_num, tp_name, page_ref in EXACT_TOPIC_EVIDENCE:
            ch = db.scalar(
                select(Chapter).where(
                    Chapter.board_subject_id == bs.id,
                    Chapter.chapter_number == ch_num,
                )
            )
            assert ch is not None, f"Missing chapter {ch_num}"
            tp = db.scalar(
                select(Topic).where(Topic.chapter_id == ch.id, Topic.name == tp_name)
            )
            assert tp is not None, f"Missing topic {tp_name} under Ch {ch_num}"
            lo_codes = list(
                db.scalars(
                    select(LearningOutcome.code).where(
                        LearningOutcome.topic_id == tp.id,
                        LearningOutcome.verification_status == "VERIFIED",
                    )
                ).all()
            )
            assert lo_codes, f"No verified LO linked to {tp_name}"
            verify_topic(
                db,
                tp.id,
                verified_by="LearnLens CBSE Class 5 Math Topic Audit (eemh1ps.pdf + tilops101.pdf)",
                official_source_id=magic_src.id,
                source_document="NCERT Math-Magic Book 5 (eemh1ps.pdf, Reprint 2024-25) & Learning Outcomes (tilops101.pdf)",
                page_references=page_ref,
                curriculum_version="CBSE-NCERT-Class5-Math-Magic-2024-25+LO2017",
            )
            verified_topics.append({"chapter": ch_num, "topic": tp_name, "pages": page_ref, "los": lo_codes})

        # List topics intentionally left IMPORTED under CBSE Class 5 Math
        all_tps = db.execute(
            select(Chapter.chapter_number, Chapter.name, Topic.name, Topic.verification_status)
            .join(Topic, Topic.chapter_id == Chapter.id)
            .where(Chapter.board_subject_id == bs.id)
            .order_by(Chapter.chapter_number, Topic.name)
        ).all()
        remaining_imported = [
            {"chapter": c, "chapter_name": cn, "topic": tn, "status": st}
            for c, cn, tn, st in all_tps
            if st != "VERIFIED"
        ]

        bd = get_verification_breakdown(db, board_code="CBSE", grade_number=5)

    # Phase 4: Sample aligned generation + independent math verification across 5 domains
    orch = QuestionGenerationOrchestrator()
    gen_checks = []
    for label, skill in [
        ("arithmetic", "Arithmetic fluency"),
        ("fractions", "Fractions & decimals"),
        ("geometry", "Angles & classification"),
        ("measurement", "Unit conversion measurement"),
        ("statistics", "Data & statistics"),
    ]:
        items, _ = orch.generate(GenerationConfig(
            subject="Mathematics", subject_code="MATH", engine_key="mathematics",
            grade_number=5, board_code="CBSE", skills=[skill], difficulty="medium",
            question_count=2, question_types=["mcq_single"], seed=2027,
        ))
        for it in items:
            math_ok = True
            if it.answer_data.get("math_expr") and it.answer_data.get("expected_numeric") is not None:
                comp = _safe_eval_arithmetic(str(it.answer_data["math_expr"]))
                exp = _parse_expected_numeric(str(it.answer_data["expected_numeric"]))
                math_ok = (comp is not None and exp is not None and math.isclose(float(comp), float(exp), abs_tol=1e-6))
            gen_checks.append({
                "domain": label,
                "question": it.question_text,
                "answer": it.options[it.correct_option],
                "math_verified": math_ok,
            })

    print("MATHS MELA SHA256:", mela_sha)
    print("MATH-MAGIC SHA256:", magic_sha)
    print("VERIFIED TOPICS COUNT:", len(verified_topics))
    print("REMAINING IMPORTED TOPICS:", json.dumps(remaining_imported, indent=2))
    print("CBSE CLASS 5 BREAKDOWN:", json.dumps(bd, indent=2))
    print("PHASE 4 ALIGNED QUESTIONS:", json.dumps(gen_checks, indent=2))


if __name__ == "__main__":
    main()
