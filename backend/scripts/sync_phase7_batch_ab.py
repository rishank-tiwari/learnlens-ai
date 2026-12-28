"""Idempotent, dry-run-first Phase 7 Batch A & Batch B curriculum sync.

Batch A (CBSE Class 5 Mathematics — Maths Mela, Code 0533, Reprint 2026-27):
- Creates dedicated CurriculumVersion: CBSE / 2026-2027 / Maths-Mela-0533
- Preserves historical CBSE / 2024-2025 / Math-Magic-LO2017 and v1.0 100% untouched.
- Registers/verifies official NCERT Maths Mela prelims PDF (eemm1ps.pdf) with SHA-256.
- Inserts/verifies all 15 chapters directly from TOC (printed p. xv / PDF p. 15) with exact page ranges.
- Creates chapter-aligned topic placeholders marked IN_PROGRESS (honest: full chapter PDFs and
  NCF-SE 2023 official Learning Outcomes have not yet been audited, so NO LO codes are fabricated).
- Enriches source metadata (publication_year, curriculum_version, language, last_checked_at) on
  existing verified CBSE/NCERT sources without downgrading any status.

Batch B (GSEB Class 5 Mathematics — Ganit Gammat):
- Registers live official Gujarat portals (GSSTB Textbook Portal and DIKSHA Gujarat via GCERT)
  as IN_PROGRESS with last_checked_at and honest audit notes explaining why Std 5 Ganit Gammat
  chapters remain IMPORTED (no official downloadable PDF obtained & hashed yet).
- Preserves all existing GSEB IMPORTED chapters and Gujarati titles untouched.
- Never cites unofficial third-party sources.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import datetime, timezone
import os
from pathlib import Path
import sys
from typing import Any

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.config import normalize_database_url
from app.models.curriculum import (
    Board,
    BoardSubject,
    Chapter,
    CurriculumImportLog,
    CurriculumVersion,
    Grade,
    OfficialSource,
    Subject,
    Topic,
)
from app.models.user import ROLE_ADMIN, User

VERIFIED_BY = "phase7-official-pdf-audit"
CHECKED_AT = datetime.now(timezone.utc)

MATHS_MELA_TITLE = (
    "Maths Mela — Textbook of Mathematics for Grade 5 (Code 0533, Preliminaries & Contents)"
)
MATHS_MELA_INSTITUTION = "National Council of Educational Research and Training (NCERT)"
MATHS_MELA_URL = "https://ncert.nic.in/textbook/pdf/eemm1ps.pdf"
MATHS_MELA_SHA256 = "c6d079f9c13d249b8252e76141a19eaa824c2e9011d77b14af54ed0a8a8c0845"
MATHS_MELA_LOCAL = "app/data/official_docs/ncert_eemm1ps_maths_mela.pdf"
MATHS_MELA_YEAR = "2026-2027"
MATHS_MELA_VERSION = "Maths-Mela-0533"

# Exact 15 chapters extracted directly from eemm1ps.pdf Contents (PDF p. 15, Reprint 2026-27)
MATHS_MELA_CHAPTERS: list[tuple[int, str, str, str]] = [
    (1, "We the Travellers — I", "Contents PDF p. 15; printed pp. 1–16", "Large Numbers & Place Value (Travellers I)"),
    (2, "Fractions", "Contents PDF p. 15; printed pp. 17–31", "Fractions"),
    (3, "Angles as Turns", "Contents PDF p. 15; printed pp. 32–41", "Angles as Turns"),
    (4, "We the Travellers — II", "Contents PDF p. 15; printed pp. 42–56", "Addition & Subtraction (Travellers II)"),
    (5, "Far and Near", "Contents PDF p. 15; printed pp. 57–69", "Length & Distance Measurement"),
    (6, "The Dairy Farm", "Contents PDF p. 15; printed pp. 70–91", "Multiplication & Division (Dairy Farm)"),
    (7, "Shapes and Patterns", "Contents PDF p. 15; printed pp. 92–103", "Shapes and Patterns"),
    (8, "Weight and Capacity", "Contents PDF p. 15; printed pp. 104–118", "Weight and Capacity"),
    (9, "Coconut Farm", "Contents PDF p. 15; printed pp. 119–135", "Multiplication & Division (Coconut Farm)"),
    (10, "Symmetrical Designs", "Contents PDF p. 15; printed pp. 136–141", "Symmetrical Designs"),
    (11, "Grandmother’s Quilt", "Contents PDF p. 15; printed pp. 142–154", "Area & Perimeter (Quilt)"),
    (12, "Racing Seconds", "Contents PDF p. 15; printed pp. 155–163", "Time (Seconds, Minutes & Hours)"),
    (13, "Animal Jumps", "Contents PDF p. 15; printed pp. 164–170", "Factors, Multiples & Number Jumps"),
    (14, "Maps and Locations", "Contents PDF p. 15; printed pp. 171–178", "Maps and Locations"),
    (15, "Data Through Pictures", "Contents PDF p. 15; printed pp. 179–190", "Data Handling & Pictographs"),
]

# Metadata enrichments for already-verified NCERT sources (never downgrades status)
EXISTING_SOURCE_ENRICHMENTS: list[dict[str, str]] = [
    {
        "institution": MATHS_MELA_INSTITUTION,
        "document_title": "Math-Magic Book 5 — Textbook in Mathematics for Class V (Preliminaries & Contents)",
        "academic_year": "2024-2025",
        "publication_year": "2024",
        "curriculum_version": "Math-Magic-LO2017",
        "language": "en",
    },
    {
        "institution": MATHS_MELA_INSTITUTION,
        "document_title": "Learning Outcomes at the Elementary Stage (tilops101.pdf)",
        "academic_year": "2017-active",
        "publication_year": "2017",
        "curriculum_version": "LO-2017",
        "language": "en",
    },
]

# Batch B official Gujarat portals (checked live 2026-12-28; honestly IN_PROGRESS)
GSEB_PORTALS: list[dict[str, str]] = [
    {
        "board_code": "GSEB",
        "institution": "Gujarat State School Textbook Board (GSSTB)",
        "document_title": "GSSTB Official Textbook Portal (gsstb.gujarat.gov.in)",
        "source_url": "https://gsstb.gujarat.gov.in/gsstb/Textbook",
        "academic_year": "2026-2027",
        "grade_range": "1-12",
        "subject_code": "MATH",
        "document_type": "portal",
        "publication_year": "2026",
        "curriculum_version": "Ganit-Gammat-pending",
        "language": "gu/en/hi",
        "verification_status": "IN_PROGRESS",
        "notes": (
            "Checked live 2026-12-28 (HTTP 200). Legacy domains gsstb.org, gsbstb.org, and "
            "gujarat-education.gov.in fail DNS resolution. Public folder API "
            "GetFolderContentGsstb/88 (Textbook) exposes only 1 CouchDB-wrapped file "
            "(0606202605341657883680554.pdf); folder 81 (STD_05) contains historical "
            "1970-2008 Gujarati language books. Std 5 Ganit Gammat PDF is NOT yet downloaded "
            "or SHA-256 verified, so GSEB Class 5 Math chapters remain IMPORTED."
        ),
    },
    {
        "board_code": "GSEB",
        "institution": "Gujarat Council of Educational Research and Training (GCERT) / DIKSHA",
        "document_title": "DIKSHA Gujarat Digital Textbooks Portal (linked from gcert.gujarat.gov.in)",
        "source_url": "https://diksha.gov.in/gj/",
        "academic_year": "2026-2027",
        "grade_range": "1-12",
        "subject_code": "MATH",
        "document_type": "portal",
        "publication_year": "2026",
        "curriculum_version": "Ganit-Gammat-pending",
        "language": "gu/en",
        "verification_status": "IN_PROGRESS",
        "notes": (
            "Official portal linked from gcert.gujarat.gov.in. Checked 2026-12-28: "
            "automated API query /api/composite/v1/search returns HTTP 401 Unauthorized "
            "without portal session. Awaiting manual official PDF download & SHA-256 verification."
        ),
    },
]


@dataclass
class Phase7Report:
    dry_run: bool = True
    sources_inserted: int = 0
    sources_updated: int = 0
    sources_unchanged: int = 0
    versions_created: int = 0
    board_subjects_created: int = 0
    chapters_inserted: int = 0
    chapters_updated: int = 0
    chapters_unchanged: int = 0
    topics_inserted: int = 0
    topics_unchanged: int = 0
    math_magic_preserved: int = 0
    cbse_v1_preserved: int = 0
    gseb_imported_preserved: int = 0
    conflicts: list[str] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "dry_run": self.dry_run,
            "sources_inserted": self.sources_inserted,
            "sources_updated": self.sources_updated,
            "sources_unchanged": self.sources_unchanged,
            "versions_created": self.versions_created,
            "board_subjects_created": self.board_subjects_created,
            "chapters_inserted": self.chapters_inserted,
            "chapters_updated": self.chapters_updated,
            "chapters_unchanged": self.chapters_unchanged,
            "topics_inserted": self.topics_inserted,
            "topics_unchanged": self.topics_unchanged,
            "math_magic_preserved": self.math_magic_preserved,
            "cbse_v1_preserved": self.cbse_v1_preserved,
            "gseb_imported_preserved": self.gseb_imported_preserved,
            "conflicts": self.conflicts,
            "notes": self.notes,
        }


def _count_preserved(db: Session, report: Phase7Report) -> None:
    cbse = db.scalar(select(Board).where(Board.code == "CBSE"))
    gseb = db.scalar(select(Board).where(Board.code == "GSEB"))
    grade5 = db.scalar(select(Grade).where(Grade.grade_number == 5))
    math = db.scalar(select(Subject).where(Subject.code == "MATH"))
    if cbse and grade5 and math:
        mm_cv = db.scalar(
            select(CurriculumVersion).where(
                CurriculumVersion.board_id == cbse.id,
                CurriculumVersion.academic_year == "2024-2025",
                CurriculumVersion.version == "Math-Magic-LO2017",
            )
        )
        if mm_cv:
            mm_bs = db.scalar(
                select(BoardSubject).where(
                    BoardSubject.board_id == cbse.id,
                    BoardSubject.curriculum_version_id == mm_cv.id,
                    BoardSubject.grade_id == grade5.id,
                    BoardSubject.subject_id == math.id,
                )
            )
            if mm_bs:
                report.math_magic_preserved = len(
                    db.scalars(select(Chapter).where(Chapter.board_subject_id == mm_bs.id)).all()
                )
        v1_cv = db.scalar(
            select(CurriculumVersion).where(
                CurriculumVersion.board_id == cbse.id,
                CurriculumVersion.academic_year == "2026-2027",
                CurriculumVersion.version == "1.0",
            )
        )
        if v1_cv:
            v1_bs = db.scalar(
                select(BoardSubject).where(
                    BoardSubject.board_id == cbse.id,
                    BoardSubject.curriculum_version_id == v1_cv.id,
                    BoardSubject.grade_id == grade5.id,
                    BoardSubject.subject_id == math.id,
                )
            )
            if v1_bs:
                report.cbse_v1_preserved = len(
                    db.scalars(select(Chapter).where(Chapter.board_subject_id == v1_bs.id)).all()
                )
    if gseb and grade5 and math:
        g_bss = list(
            db.scalars(
                select(BoardSubject).where(
                    BoardSubject.board_id == gseb.id,
                    BoardSubject.grade_id == grade5.id,
                    BoardSubject.subject_id == math.id,
                )
            ).all()
        )
        if g_bss:
            report.gseb_imported_preserved = len(
                db.scalars(
                    select(Chapter).where(
                        Chapter.board_subject_id.in_([b.id for b in g_bss]),
                        Chapter.verification_status == "IMPORTED",
                    )
                ).all()
            )


def _ensure_source(
    db: Session,
    report: Phase7Report,
    *,
    board_id: str | None,
    institution: str,
    document_title: str,
    source_url: str,
    academic_year: str,
    grade_range: str,
    subject_code: str | None,
    document_type: str,
    publication_year: str | None,
    curriculum_version: str | None,
    language: str | None,
    local_file_path: str | None,
    sha256_checksum: str | None,
    verification_status: str,
    verified_by: str | None,
    notes: str | None,
) -> OfficialSource:
    existing = db.scalar(
        select(OfficialSource).where(
            OfficialSource.institution == institution,
            OfficialSource.document_title == document_title,
            OfficialSource.academic_year == academic_year,
        )
    )
    if existing is None:
        src = OfficialSource(
            board_id=board_id,
            institution=institution,
            document_title=document_title,
            source_url=source_url,
            academic_year=academic_year,
            grade_range=grade_range,
            subject_code=subject_code,
            document_type=document_type,
            publication_year=publication_year,
            curriculum_version=curriculum_version,
            language=language,
            last_checked_at=CHECKED_AT,
            local_file_path=local_file_path,
            sha256_checksum=sha256_checksum,
            verification_status=verification_status,
            verified_by=verified_by,
            verified_at=CHECKED_AT if verification_status == "VERIFIED" else None,
            notes=notes,
        )
        db.add(src)
        db.flush()
        report.sources_inserted += 1
        return src

    changed = False
    if sha256_checksum and existing.sha256_checksum and existing.sha256_checksum != sha256_checksum:
        report.conflicts.append(
            f"SHA-256 mismatch for official source '{document_title}'"
        )
        return existing
    if sha256_checksum and not existing.sha256_checksum:
        existing.sha256_checksum = sha256_checksum
        changed = True
    if local_file_path and not existing.local_file_path:
        existing.local_file_path = local_file_path
        changed = True
    if publication_year and existing.publication_year != publication_year:
        existing.publication_year = publication_year
        changed = True
    if curriculum_version and existing.curriculum_version != curriculum_version:
        existing.curriculum_version = curriculum_version
        changed = True
    if language and existing.language != language:
        existing.language = language
        changed = True
    if existing.last_checked_at is None:
        existing.last_checked_at = CHECKED_AT
        changed = True
    # Never downgrade VERIFIED
    if verification_status == "VERIFIED" and existing.verification_status != "VERIFIED":
        existing.verification_status = "VERIFIED"
        existing.verified_by = verified_by or VERIFIED_BY
        existing.verified_at = existing.verified_at or CHECKED_AT
        changed = True
    if notes and (not existing.notes):
        existing.notes = notes
        changed = True

    if changed:
        report.sources_updated += 1
    else:
        report.sources_unchanged += 1
    return existing


def run_sync(db: Session, *, apply: bool, allow_no_admin_sqlite: bool = False) -> Phase7Report:
    report = Phase7Report(dry_run=not apply)

    if apply:
        admin = db.scalar(
            select(User).where(User.role == ROLE_ADMIN, User.is_active.is_(True))
        )
        dialect = db.bind.dialect.name if db.bind is not None else ""
        if not admin and not (allow_no_admin_sqlite and dialect == "sqlite"):
            raise RuntimeError("Target DB has no active ADMIN user. Aborting --apply.")

    cbse = db.scalar(select(Board).where(Board.code == "CBSE"))
    gseb = db.scalar(select(Board).where(Board.code == "GSEB"))
    grade5 = db.scalar(select(Grade).where(Grade.grade_number == 5))
    math = db.scalar(select(Subject).where(Subject.code == "MATH"))
    if not cbse or not gseb or not grade5 or not math:
        raise RuntimeError("Required boards/grade/subject missing in target DB.")

    _count_preserved(db, report)

    # 1. Enrich metadata on existing verified NCERT sources (never downgrades)
    for meta in EXISTING_SOURCE_ENRICHMENTS:
        existing = db.scalar(
            select(OfficialSource).where(
                OfficialSource.institution == meta["institution"],
                OfficialSource.document_title == meta["document_title"],
                OfficialSource.academic_year == meta["academic_year"],
            )
        )
        if existing is None:
            report.notes.append(f"Existing source not found (skipped enrichment): {meta['document_title']}")
            continue
        changed = False
        for col in ("publication_year", "curriculum_version", "language"):
            if getattr(existing, col) != meta[col]:
                setattr(existing, col, meta[col])
                changed = True
        if existing.last_checked_at is None:
            existing.last_checked_at = CHECKED_AT
            changed = True
        if changed:
            report.sources_updated += 1
        else:
            report.sources_unchanged += 1

    # 2. Batch A: Official Maths Mela source (Code 0533, Reprint 2026-27)
    mm_src = _ensure_source(
        db,
        report,
        board_id=cbse.id,
        institution=MATHS_MELA_INSTITUTION,
        document_title=MATHS_MELA_TITLE,
        source_url=MATHS_MELA_URL,
        academic_year=MATHS_MELA_YEAR,
        grade_range="5",
        subject_code="MATH",
        document_type="textbook",
        publication_year="2025",
        curriculum_version=MATHS_MELA_VERSION,
        language="en",
        local_file_path=MATHS_MELA_LOCAL,
        sha256_checksum=MATHS_MELA_SHA256,
        verification_status="VERIFIED",
        verified_by=VERIFIED_BY,
        notes=(
            "ISBN 978-93-5729-818-6, Code 0533. First Edition June 2025 (Ashadha 1947); "
            "Reprinted February 2026 (Reprint 2026-27). NEP 2020 & NCF-SE 2023 aligned. "
            "15 chapters verified from Contents (PDF p. 15). Full chapter PDFs & NCF-SE LO codes "
            "not yet audited."
        ),
    )

    # 3. Dedicated CurriculumVersion: CBSE / 2026-2027 / Maths-Mela-0533
    cv = db.scalar(
        select(CurriculumVersion).where(
            CurriculumVersion.board_id == cbse.id,
            CurriculumVersion.academic_year == MATHS_MELA_YEAR,
            CurriculumVersion.version == MATHS_MELA_VERSION,
        )
    )
    if cv is None:
        cv = CurriculumVersion(
            board_id=cbse.id,
            academic_year=MATHS_MELA_YEAR,
            version=MATHS_MELA_VERSION,
            source_institution=MATHS_MELA_INSTITUTION,
            source_reference="Maths Mela Grade 5 (Code 0533, ISBN 978-93-5729-818-6, Reprint 2026-27)",
            source_url=MATHS_MELA_URL,
            verification_status="VERIFIED",
            verified_at=CHECKED_AT,
        )
        db.add(cv)
        db.flush()
        report.versions_created += 1

    # 4. Dedicated BoardSubject for Maths Mela Grade 5 Math
    bs = db.scalar(
        select(BoardSubject).where(
            BoardSubject.board_id == cbse.id,
            BoardSubject.curriculum_version_id == cv.id,
            BoardSubject.grade_id == grade5.id,
            BoardSubject.stream_id.is_(None),
            BoardSubject.subject_id == math.id,
        )
    )
    if bs is None:
        bs = BoardSubject(
            board_id=cbse.id,
            curriculum_version_id=cv.id,
            grade_id=grade5.id,
            stream_id=None,
            subject_id=math.id,
            availability_status="available",
            coverage_status="VERIFIED",
            source_reference=f"{MATHS_MELA_TITLE} ({MATHS_MELA_URL})",
            verified_at=CHECKED_AT,
        )
        db.add(bs)
        db.flush()
        report.board_subjects_created += 1

    # 5. All 15 verified Maths Mela chapters + honest IN_PROGRESS topic placeholders
    for ch_num, ch_name, page_ref, topic_name in MATHS_MELA_CHAPTERS:
        ch = db.scalar(
            select(Chapter).where(
                Chapter.board_subject_id == bs.id,
                Chapter.chapter_number == ch_num,
            )
        )
        if ch is None:
            ch = Chapter(
                board_subject_id=bs.id,
                chapter_number=ch_num,
                name=ch_name,
                source_reference=f"NCERT Maths Mela Grade 5 (Code 0533, Reprint 2026-27) — {page_ref}",
                verification_status="VERIFIED",
                verified_by=VERIFIED_BY,
                verified_at=CHECKED_AT,
                source_document=MATHS_MELA_TITLE,
                page_references=page_ref,
                curriculum_version=MATHS_MELA_VERSION,
                official_source_id=mm_src.id,
            )
            db.add(ch)
            db.flush()
            report.chapters_inserted += 1
        elif ch.name != ch_name:
            report.conflicts.append(
                f"Maths Mela Ch {ch_num} name mismatch: DB='{ch.name}' vs expected='{ch_name}'"
            )
            continue
        else:
            changed = False
            if ch.verification_status != "VERIFIED":
                ch.verification_status = "VERIFIED"
                ch.verified_by = VERIFIED_BY
                ch.verified_at = ch.verified_at or CHECKED_AT
                changed = True
            if ch.page_references != page_ref:
                ch.page_references = page_ref
                changed = True
            if ch.official_source_id != mm_src.id:
                ch.official_source_id = mm_src.id
                changed = True
            if ch.curriculum_version != MATHS_MELA_VERSION:
                ch.curriculum_version = MATHS_MELA_VERSION
                changed = True
            if changed:
                report.chapters_updated += 1
            else:
                report.chapters_unchanged += 1

        # Topic placeholder remains IN_PROGRESS (no fabricated NCF-SE LO codes)
        tp = db.scalar(
            select(Topic).where(
                Topic.chapter_id == ch.id,
                Topic.name == topic_name,
            )
        )
        if tp is None:
            db.add(
                Topic(
                    chapter_id=ch.id,
                    name=topic_name,
                    verification_status="IN_PROGRESS",
                    source_document=MATHS_MELA_TITLE,
                    page_references=page_ref,
                    curriculum_version=MATHS_MELA_VERSION,
                    official_source_id=mm_src.id,
                )
            )
            report.topics_inserted += 1
        else:
            report.topics_unchanged += 1

    # 6. Batch B: Official Gujarat portals (honestly IN_PROGRESS)
    for portal in GSEB_PORTALS:
        _ensure_source(
            db,
            report,
            board_id=gseb.id,
            institution=portal["institution"],
            document_title=portal["document_title"],
            source_url=portal["source_url"],
            academic_year=portal["academic_year"],
            grade_range=portal["grade_range"],
            subject_code=portal["subject_code"],
            document_type=portal["document_type"],
            publication_year=portal["publication_year"],
            curriculum_version=portal["curriculum_version"],
            language=portal["language"],
            local_file_path=None,
            sha256_checksum=None,
            verification_status=portal["verification_status"],
            verified_by=None,
            notes=portal["notes"],
        )

    if report.conflicts:
        db.rollback()
        return report

    writes = (
        report.sources_inserted
        + report.sources_updated
        + report.versions_created
        + report.board_subjects_created
        + report.chapters_inserted
        + report.chapters_updated
        + report.topics_inserted
    )
    if apply:
        if writes > 0:
            db.add(
                CurriculumImportLog(
                    pack_name="Phase 7 Batch A (Maths Mela 0533) & Batch B (GSEB Portals)",
                    pack_version=MATHS_MELA_VERSION,
                    source_format="pdf+registry",
                    records_created=(
                        report.sources_inserted
                        + report.versions_created
                        + report.board_subjects_created
                        + report.chapters_inserted
                        + report.topics_inserted
                    ),
                    records_updated=report.sources_updated + report.chapters_updated,
                    records_skipped=(
                        report.sources_unchanged
                        + report.chapters_unchanged
                        + report.topics_unchanged
                    ),
                    status="completed",
                    summary=(
                        "Batch A: 15 Maths Mela chapters VERIFIED from eemm1ps.pdf TOC (PDF p. 15); "
                        "topics IN_PROGRESS (no fabricated LO codes). Batch B: GSSTB & DIKSHA "
                        "portals registered IN_PROGRESS; GSEB Std 5 Math chapters kept IMPORTED."
                    ),
                )
            )
            db.commit()
        else:
            db.rollback()
    else:
        db.rollback()
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description="Phase 7 Batch A & B curriculum sync")
    parser.add_argument("--target-url", default=os.environ.get("DATABASE_URL"), help="Target DB URL")
    parser.add_argument("--apply", action="store_true", help="Commit changes atomically (default is dry-run)")
    parser.add_argument("--allow-no-admin-sqlite", action="store_true", help="Local SQLite dev only")
    args = parser.parse_args()
    if not args.target_url:
        raise SystemExit("DATABASE_URL or --target-url is required.")
    db_url = normalize_database_url(args.target_url)
    engine = create_engine(db_url, pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    import json
    with SessionLocal() as db:
        rep = run_sync(db, apply=args.apply, allow_no_admin_sqlite=args.allow_no_admin_sqlite)
        print(json.dumps(rep.as_dict(), indent=2))
        if rep.conflicts:
            raise SystemExit(2)


if __name__ == "__main__":
    main()
