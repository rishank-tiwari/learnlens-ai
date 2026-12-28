"""Idempotent, dry-run-first synchronization of verified CBSE Class 5 Mathematics pilot.

Reads strictly verified CBSE Class 5 Mathematics (Math-Magic pilot) records from a source
SQLite database (read-only) and synchronizes them into a target database (PostgreSQL or SQLite)
using stable natural keys — NEVER assuming matching primary key IDs.

Safety guarantees:
- Defaults to --dry-run (zero writes to target).
- Preserves existing foundational IMPORTED chapters (2026-2027 v1.0) untouched by placing the
  verified Math-Magic pilot inside its own dedicated CurriculumVersion (2024-2025 Math-Magic-LO2017).
- Never modifies users, classes, students, assessments, or unrelated boards/subjects.
- Never downgrades any existing VERIFIED record.
- Never prints DATABASE_URL, passwords, or secrets.
- Uses a single atomic transaction on --apply with automatic rollback on any error.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass, field
from datetime import datetime, timezone
import os
from pathlib import Path
import sqlite3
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
    LearningOutcome,
    LearningOutcomeSkill,
    OfficialSource,
    Skill,
    Subject,
    Topic,
)
from app.models.user import ROLE_ADMIN, User

PILOT_BOARD_CODE = "CBSE"
PILOT_GRADE_NUMBER = 5
PILOT_SUBJECT_CODE = "MATH"
PILOT_ACADEMIC_YEAR = "2024-2025"
PILOT_VERSION = "Math-Magic-LO2017"
PILOT_INSTITUTION = "NCERT / CBSE (Math-Magic Pilot)"


@dataclass
class SyncReport:
    dry_run: bool = True
    official_sources_inserted: int = 0
    official_sources_upgraded: int = 0
    official_sources_unchanged: int = 0
    curriculum_version_created: int = 0
    board_subject_created: int = 0
    skills_inserted: int = 0
    chapters_inserted: int = 0
    chapters_updated: int = 0
    chapters_unchanged: int = 0
    topics_inserted: int = 0
    topics_updated: int = 0
    topics_unchanged: int = 0
    los_inserted: int = 0
    los_updated: int = 0
    los_unchanged: int = 0
    lo_skill_links_inserted: int = 0
    conflicts: list[str] = field(default_factory=list)
    unique_lo_codes: list[str] = field(default_factory=list)
    existing_cbse_c5_math_preserved: int = 0
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return {
            "dry_run": self.dry_run,
            "official_sources_inserted": self.official_sources_inserted,
            "official_sources_upgraded": self.official_sources_upgraded,
            "official_sources_unchanged": self.official_sources_unchanged,
            "curriculum_version_created": self.curriculum_version_created,
            "board_subject_created": self.board_subject_created,
            "skills_inserted": self.skills_inserted,
            "chapters_inserted": self.chapters_inserted,
            "chapters_updated": self.chapters_updated,
            "chapters_unchanged": self.chapters_unchanged,
            "topics_inserted": self.topics_inserted,
            "topics_updated": self.topics_updated,
            "topics_unchanged": self.topics_unchanged,
            "los_inserted": self.los_inserted,
            "los_updated": self.los_updated,
            "los_unchanged": self.los_unchanged,
            "lo_skill_links_inserted": self.lo_skill_links_inserted,
            "existing_cbse_c5_math_preserved": self.existing_cbse_c5_math_preserved,
            "unique_lo_codes_count": len(self.unique_lo_codes),
            "unique_lo_codes": self.unique_lo_codes,
            "conflicts": self.conflicts,
            "notes": self.notes,
        }


def _parse_dt(val: str | None) -> datetime | None:
    if not val:
        return None
    s = val.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(s)
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def extract_verified_pilot_from_sqlite(sqlite_path: Path) -> dict[str, Any]:
    """Read strictly verified CBSE Class 5 Mathematics records from SQLite (read-only)."""
    uri = f"file:{sqlite_path.resolve().as_posix()}?mode=ro"
    con = sqlite3.connect(uri, uri=True)
    con.row_factory = sqlite3.Row
    try:
        chapters = [
            dict(r)
            for r in con.execute("""
                SELECT c.*
                FROM chapters c
                JOIN board_subjects bs ON c.board_subject_id = bs.id
                JOIN boards b ON bs.board_id = b.id
                JOIN grades g ON bs.grade_id = g.id
                JOIN subjects s ON bs.subject_id = s.id
                JOIN curriculum_versions cv ON bs.curriculum_version_id = cv.id
                WHERE b.code = ? AND g.grade_number = ? AND s.code = ?
                  AND c.verification_status = 'VERIFIED'
                  AND cv.version != 'Maths-Mela-0533'
                  AND COALESCE(c.curriculum_version, '') != 'Maths-Mela-0533'
                ORDER BY c.chapter_number
            """, (PILOT_BOARD_CODE, PILOT_GRADE_NUMBER, PILOT_SUBJECT_CODE)).fetchall()
        ]
        if not chapters:
            raise ValueError("No VERIFIED CBSE Class 5 Mathematics chapters found in source SQLite DB.")

        ch_ids = [c["id"] for c in chapters]
        ph_ch = ",".join("?" * len(ch_ids))

        topics = [
            dict(r)
            for r in con.execute(f"""
                SELECT * FROM topics
                WHERE chapter_id IN ({ph_ch}) AND verification_status = 'VERIFIED'
                ORDER BY chapter_id, name
            """, ch_ids).fetchall()
        ]
        tp_ids = [t["id"] for t in topics]
        ph_tp = ",".join("?" * len(tp_ids)) if tp_ids else "NULL"

        los = [
            dict(r)
            for r in con.execute(f"""
                SELECT * FROM learning_outcomes
                WHERE topic_id IN ({ph_tp}) AND verification_status = 'VERIFIED'
                ORDER BY topic_id, code
            """, tp_ids).fetchall()
        ] if tp_ids else []
        lo_ids = [lo["id"] for lo in los]
        ph_lo = ",".join("?" * len(lo_ids)) if lo_ids else "NULL"

        lo_skill_rows = [
            dict(r)
            for r in con.execute(f"""
                SELECT los.learning_outcome_id, sk.code AS skill_code, sk.name AS skill_name
                FROM learning_outcome_skills los
                JOIN skills sk ON los.skill_id = sk.id
                WHERE los.learning_outcome_id IN ({ph_lo})
            """, lo_ids).fetchall()
        ] if lo_ids else []

        src_ids = sorted({
            r["official_source_id"]
            for r in chapters + topics + los
            if r.get("official_source_id")
        })
        if not src_ids:
            raise ValueError("Verified records lack official_source_id references; refusing sync.")
        ph_sr = ",".join("?" * len(src_ids))
        sources = [
            dict(r)
            for r in con.execute(
                f"SELECT * FROM official_sources WHERE id IN ({ph_sr})", src_ids
            ).fetchall()
        ]
        if len(sources) != len(src_ids):
            raise ValueError("One or more referenced official sources are missing in source DB.")

        # Validate every verified record carries genuine evidence metadata.
        for label, rows in (("chapter", chapters), ("topic", topics), ("learning_outcome", los)):
            for r in rows:
                if not r.get("official_source_id") or not (r.get("page_references") or "").strip():
                    raise ValueError(
                        f"Verified {label} missing official_source_id or page_references: {r.get('name') or r.get('code')}"
                    )

        return {
            "sources": sources,
            "chapters": chapters,
            "topics": topics,
            "learning_outcomes": los,
            "lo_skill_links": lo_skill_rows,
        }
    finally:
        con.close()


def sync_verified_cbse_c5_math(
    target_db: Session,
    pilot: dict[str, Any],
    *,
    dry_run: bool = True,
    verifier_label_override: str | None = None,
) -> SyncReport:
    """Synchronize extracted verified pilot into target_db inside a single safe transaction."""
    report = SyncReport(dry_run=dry_run)
    report.unique_lo_codes = sorted({lo["code"] for lo in pilot["learning_outcomes"]})

    # 1. Resolve target natural keys (board, grade, subject)
    board = target_db.scalar(select(Board).where(Board.code == PILOT_BOARD_CODE))
    grade = target_db.scalar(select(Grade).where(Grade.grade_number == PILOT_GRADE_NUMBER))
    subject = target_db.scalar(select(Subject).where(Subject.code == PILOT_SUBJECT_CODE))
    if not (board and grade and subject):
        raise ValueError("Target DB is missing required CBSE / Class 5 / MATH registry records.")

    # Count pre-existing foundational chapters under OTHER versions (must stay untouched!)
    existing_bs_all = list(
        target_db.scalars(
            select(BoardSubject).where(
                BoardSubject.board_id == board.id,
                BoardSubject.grade_id == grade.id,
                BoardSubject.subject_id == subject.id,
                BoardSubject.stream_id.is_(None),
            )
        ).all()
    )
    pilot_cv = target_db.scalar(
        select(CurriculumVersion).where(
            CurriculumVersion.board_id == board.id,
            CurriculumVersion.academic_year == PILOT_ACADEMIC_YEAR,
            CurriculumVersion.version == PILOT_VERSION,
        )
    )
    for bs in existing_bs_all:
        if pilot_cv and bs.curriculum_version_id == pilot_cv.id:
            continue
        other_cnt = len(
            list(target_db.scalars(select(Chapter.id).where(Chapter.board_subject_id == bs.id)).all())
        )
        report.existing_cbse_c5_math_preserved += other_cnt

    # 2. Match & sync official sources by stable natural key (source_url, then institution+title+year)
    local_src_to_target_id: dict[str, str] = {}
    target_sources = list(target_db.scalars(select(OfficialSource)).all())
    by_url = {s.source_url.strip().lower(): s for s in target_sources if s.source_url}
    by_nat = {
        (s.institution.strip().lower(), s.document_title.strip().lower(), s.academic_year.strip().lower()): s
        for s in target_sources
    }

    for src in pilot["sources"]:
        s_url = (src.get("source_url") or "").strip().lower()
        nat = (
            src["institution"].strip().lower(),
            src["document_title"].strip().lower(),
            src["academic_year"].strip().lower(),
        )
        existing_src = by_url.get(s_url) if s_url else None
        if not existing_src:
            existing_src = by_nat.get(nat)

        if existing_src:
            local_src_to_target_id[src["id"]] = existing_src.id
            if existing_src.verification_status != "VERIFIED" and src.get("verification_status") == "VERIFIED":
                report.official_sources_upgraded += 1
                if not dry_run:
                    existing_src.verification_status = "VERIFIED"
                    existing_src.verified_by = verifier_label_override or src.get("verified_by")
                    existing_src.verified_at = _parse_dt(src.get("verified_at")) or datetime.now(timezone.utc)
                    if src.get("sha256_checksum") and not existing_src.sha256_checksum:
                        existing_src.sha256_checksum = src["sha256_checksum"]
                    if src.get("notes") and not existing_src.notes:
                        existing_src.notes = src["notes"]
            else:
                report.official_sources_unchanged += 1
        else:
            report.official_sources_inserted += 1
            if not dry_run:
                new_src = OfficialSource(
                    board_id=board.id if src.get("board_id") else None,
                    institution=src["institution"],
                    document_title=src["document_title"],
                    source_url=src.get("source_url"),
                    academic_year=src["academic_year"],
                    grade_range=src.get("grade_range") or "5",
                    subject_code=src.get("subject_code") or "MATH",
                    sha256_checksum=src.get("sha256_checksum"),
                    document_type=src.get("document_type") or "textbook",
                    verification_status=src.get("verification_status") or "VERIFIED",
                    verified_by=verifier_label_override or src.get("verified_by"),
                    verified_at=_parse_dt(src.get("verified_at")) or datetime.now(timezone.utc),
                    notes=src.get("notes"),
                )
                target_db.add(new_src)
                target_db.flush()
                local_src_to_target_id[src["id"]] = new_src.id
                if s_url:
                    by_url[s_url] = new_src
                by_nat[nat] = new_src
            else:
                local_src_to_target_id[src["id"]] = f"<dry-run-new-src:{src['document_title'][:24]}>"

    # 3. Ensure dedicated pilot CurriculumVersion & BoardSubject (leaves v1.0 IMPORTED untouched!)
    if not pilot_cv:
        report.curriculum_version_created += 1
        if not dry_run:
            pilot_cv = CurriculumVersion(
                board_id=board.id,
                academic_year=PILOT_ACADEMIC_YEAR,
                version=PILOT_VERSION,
                source_institution=PILOT_INSTITUTION,
                source_reference="NCERT Math-Magic Book 5 (eemh1ps.pdf) & Elementary LOs (tilops101.pdf)",
                verification_status="VERIFIED",
                verified_at=datetime.now(timezone.utc),
            )
            target_db.add(pilot_cv)
            target_db.flush()

    pilot_bs: BoardSubject | None = None
    if pilot_cv:
        pilot_bs = target_db.scalar(
            select(BoardSubject).where(
                BoardSubject.board_id == board.id,
                BoardSubject.curriculum_version_id == pilot_cv.id,
                BoardSubject.grade_id == grade.id,
                BoardSubject.stream_id.is_(None),
                BoardSubject.subject_id == subject.id,
            )
        )
    if not pilot_bs:
        report.board_subject_created += 1
        if not dry_run and pilot_cv:
            pilot_bs = BoardSubject(
                board_id=board.id,
                curriculum_version_id=pilot_cv.id,
                grade_id=grade.id,
                stream_id=None,
                subject_id=subject.id,
                availability_status="available",
                coverage_status="VERIFIED",
                source_reference="NCERT Math-Magic Book 5 (eemh1ps.pdf) + Elementary LOs (tilops101.pdf)",
                verified_at=datetime.now(timezone.utc),
            )
            target_db.add(pilot_bs)
            target_db.flush()

    # 4. Skills (matched by code)
    existing_skills = {s.code: s for s in target_db.scalars(select(Skill)).all()}
    for link in pilot["lo_skill_links"]:
        sk_code = link["skill_code"]
        if sk_code not in existing_skills:
            report.skills_inserted += 1
            if not dry_run:
                sk = Skill(code=sk_code, name=link["skill_name"])
                target_db.add(sk)
                target_db.flush()
                existing_skills[sk_code] = sk
            else:
                existing_skills[sk_code] = None  # type: ignore[assignment]

    # 5. Chapters inside pilot_bs (matched by chapter_number + normalized name)
    local_ch_to_target_id: dict[str, str] = {}
    existing_pilot_chapters: dict[int, Chapter] = {}
    if pilot_bs:
        for ch in target_db.scalars(select(Chapter).where(Chapter.board_subject_id == pilot_bs.id)).all():
            existing_pilot_chapters[ch.chapter_number] = ch

    for ch in pilot["chapters"]:
        cnum = int(ch["chapter_number"])
        tgt_src_id = local_src_to_target_id.get(ch["official_source_id"])
        existing_ch = existing_pilot_chapters.get(cnum)
        if existing_ch:
            local_ch_to_target_id[ch["id"]] = existing_ch.id
            if existing_ch.name.strip().lower() != ch["name"].strip().lower():
                report.conflicts.append(
                    f"Chapter {cnum} name mismatch: target='{existing_ch.name}' vs local='{ch['name']}'"
                )
            elif existing_ch.verification_status == "VERIFIED" and existing_ch.page_references == ch.get("page_references"):
                report.chapters_unchanged += 1
            else:
                report.chapters_updated += 1
                if not dry_run:
                    if existing_ch.verification_status != "VERIFIED":
                        existing_ch.verification_status = "VERIFIED"
                    existing_ch.official_source_id = tgt_src_id
                    existing_ch.source_document = ch.get("source_document")
                    existing_ch.page_references = ch.get("page_references")
                    existing_ch.curriculum_version = ch.get("curriculum_version")
                    existing_ch.verified_by = verifier_label_override or ch.get("verified_by")
                    existing_ch.verified_at = _parse_dt(ch.get("verified_at")) or datetime.now(timezone.utc)
        else:
            report.chapters_inserted += 1
            if not dry_run and pilot_bs:
                new_ch = Chapter(
                    board_subject_id=pilot_bs.id,
                    chapter_number=cnum,
                    name=ch["name"],
                    name_local=ch.get("name_local"),
                    source_reference=ch.get("source_reference"),
                    verification_status="VERIFIED",
                    official_source_id=tgt_src_id,
                    source_document=ch.get("source_document"),
                    page_references=ch.get("page_references"),
                    curriculum_version=ch.get("curriculum_version"),
                    verified_by=verifier_label_override or ch.get("verified_by"),
                    verified_at=_parse_dt(ch.get("verified_at")) or datetime.now(timezone.utc),
                )
                target_db.add(new_ch)
                target_db.flush()
                local_ch_to_target_id[ch["id"]] = new_ch.id
                existing_pilot_chapters[cnum] = new_ch
            else:
                local_ch_to_target_id[ch["id"]] = f"<dry-run-ch:{cnum}>"

    # 6. Topics (matched by target chapter_id + normalized topic name)
    local_tp_to_target_id: dict[str, str] = {}
    existing_topics_by_key: dict[tuple[str, str], Topic] = {}
    real_ch_ids = [v for v in local_ch_to_target_id.values() if not v.startswith("<dry-run")]
    if real_ch_ids:
        for tp in target_db.scalars(select(Topic).where(Topic.chapter_id.in_(real_ch_ids))).all():
            existing_topics_by_key[(tp.chapter_id, tp.name.strip().lower())] = tp

    for tp in pilot["topics"]:
        tgt_ch_id = local_ch_to_target_id[tp["chapter_id"]]
        tgt_src_id = local_src_to_target_id.get(tp["official_source_id"])
        key = (tgt_ch_id, tp["name"].strip().lower())
        existing_tp = existing_topics_by_key.get(key)
        if existing_tp:
            local_tp_to_target_id[tp["id"]] = existing_tp.id
            if existing_tp.verification_status == "VERIFIED" and existing_tp.page_references == tp.get("page_references"):
                report.topics_unchanged += 1
            else:
                report.topics_updated += 1
                if not dry_run:
                    if existing_tp.verification_status != "VERIFIED":
                        existing_tp.verification_status = "VERIFIED"
                    existing_tp.official_source_id = tgt_src_id
                    existing_tp.source_document = tp.get("source_document")
                    existing_tp.page_references = tp.get("page_references")
                    existing_tp.curriculum_version = tp.get("curriculum_version")
                    existing_tp.verified_by = verifier_label_override or tp.get("verified_by")
                    existing_tp.verified_at = _parse_dt(tp.get("verified_at")) or datetime.now(timezone.utc)
        else:
            report.topics_inserted += 1
            if not dry_run:
                new_tp = Topic(
                    chapter_id=tgt_ch_id,
                    name=tp["name"],
                    name_local=tp.get("name_local"),
                    verification_status="VERIFIED",
                    official_source_id=tgt_src_id,
                    source_document=tp.get("source_document"),
                    page_references=tp.get("page_references"),
                    curriculum_version=tp.get("curriculum_version"),
                    verified_by=verifier_label_override or tp.get("verified_by"),
                    verified_at=_parse_dt(tp.get("verified_at")) or datetime.now(timezone.utc),
                )
                target_db.add(new_tp)
                target_db.flush()
                local_tp_to_target_id[tp["id"]] = new_tp.id
                existing_topics_by_key[key] = new_tp
            else:
                local_tp_to_target_id[tp["id"]] = f"<dry-run-tp:{tp['name'][:18]}>"

    # 7. Learning outcomes (matched by target topic_id + LO code)
    local_lo_to_target_id: dict[str, str] = {}
    existing_los_by_key: dict[tuple[str, str], LearningOutcome] = {}
    real_tp_ids = [v for v in local_tp_to_target_id.values() if not v.startswith("<dry-run")]
    if real_tp_ids:
        for lo in target_db.scalars(select(LearningOutcome).where(LearningOutcome.topic_id.in_(real_tp_ids))).all():
            existing_los_by_key[(lo.topic_id, lo.code)] = lo

    for lo in pilot["learning_outcomes"]:
        tgt_tp_id = local_tp_to_target_id[lo["topic_id"]]
        tgt_src_id = local_src_to_target_id.get(lo["official_source_id"])
        key = (tgt_tp_id, lo["code"])
        existing_lo = existing_los_by_key.get(key)
        if existing_lo:
            local_lo_to_target_id[lo["id"]] = existing_lo.id
            if existing_lo.verification_status == "VERIFIED" and existing_lo.page_references == lo.get("page_references"):
                report.los_unchanged += 1
            else:
                report.los_updated += 1
                if not dry_run:
                    if existing_lo.verification_status != "VERIFIED":
                        existing_lo.verification_status = "VERIFIED"
                    existing_lo.description = lo["description"]
                    existing_lo.cognitive_level = lo.get("cognitive_level") or "understanding"
                    existing_lo.official_source_id = tgt_src_id
                    existing_lo.source_document = lo.get("source_document")
                    existing_lo.page_references = lo.get("page_references")
                    existing_lo.curriculum_version = lo.get("curriculum_version")
                    existing_lo.verified_by = verifier_label_override or lo.get("verified_by")
                    existing_lo.verified_at = _parse_dt(lo.get("verified_at")) or datetime.now(timezone.utc)
        else:
            report.los_inserted += 1
            if not dry_run:
                new_lo = LearningOutcome(
                    topic_id=tgt_tp_id,
                    code=lo["code"],
                    description=lo["description"],
                    cognitive_level=lo.get("cognitive_level") or "understanding",
                    verification_status="VERIFIED",
                    official_source_id=tgt_src_id,
                    source_document=lo.get("source_document"),
                    page_references=lo.get("page_references"),
                    curriculum_version=lo.get("curriculum_version"),
                    verified_by=verifier_label_override or lo.get("verified_by"),
                    verified_at=_parse_dt(lo.get("verified_at")) or datetime.now(timezone.utc),
                )
                target_db.add(new_lo)
                target_db.flush()
                local_lo_to_target_id[lo["id"]] = new_lo.id
                existing_los_by_key[key] = new_lo
            else:
                local_lo_to_target_id[lo["id"]] = f"<dry-run-lo:{lo['code']}>"

    # 8. LO -> Skill links
    existing_links: set[tuple[str, str]] = set()
    real_lo_ids = [v for v in local_lo_to_target_id.values() if not v.startswith("<dry-run")]
    if real_lo_ids:
        for row in target_db.execute(
            select(LearningOutcomeSkill.learning_outcome_id, LearningOutcomeSkill.skill_id).where(
                LearningOutcomeSkill.learning_outcome_id.in_(real_lo_ids)
            )
        ).all():
            existing_links.add((row[0], row[1]))

    for lk in pilot["lo_skill_links"]:
        tgt_lo_id = local_lo_to_target_id.get(lk["learning_outcome_id"])
        sk_obj = existing_skills.get(lk["skill_code"])
        if not tgt_lo_id:
            continue
        if dry_run or sk_obj is None:
            pair = (tgt_lo_id, lk["skill_code"])
            if sk_obj is None or (tgt_lo_id, sk_obj.id) not in existing_links:
                report.lo_skill_links_inserted += 1
        else:
            pair = (tgt_lo_id, sk_obj.id)
            if pair not in existing_links:
                target_db.add(LearningOutcomeSkill(learning_outcome_id=tgt_lo_id, skill_id=sk_obj.id))
                existing_links.add(pair)
                report.lo_skill_links_inserted += 1

    if report.conflicts:
        raise ValueError(f"Conflicts detected; aborting sync: {report.conflicts}")

    if not dry_run:
        total_changes = (
            report.official_sources_inserted
            + report.official_sources_upgraded
            + report.chapters_inserted
            + report.chapters_updated
            + report.topics_inserted
            + report.topics_updated
            + report.los_inserted
            + report.los_updated
        )
        log = CurriculumImportLog(
            pack_name="sync_cbse_class5_math_magic_pilot",
            pack_version=PILOT_VERSION,
            source_format="sqlite_sync",
            records_created=(
                report.official_sources_inserted
                + report.curriculum_version_created
                + report.board_subject_created
                + report.skills_inserted
                + report.chapters_inserted
                + report.topics_inserted
                + report.los_inserted
                + report.lo_skill_links_inserted
            ),
            records_updated=(
                report.official_sources_upgraded
                + report.chapters_updated
                + report.topics_updated
                + report.los_updated
            ),
            records_skipped=(
                report.official_sources_unchanged
                + report.chapters_unchanged
                + report.topics_unchanged
                + report.los_unchanged
            ),
            status="completed",
            summary=(
                f"Verified CBSE Class 5 Math (Math-Magic) sync: "
                f"{report.chapters_inserted} ch ins / {report.chapters_updated} upd, "
                f"{report.topics_inserted} tp ins / {report.topics_updated} upd, "
                f"{report.los_inserted} lo ins / {report.los_updated} upd; "
                f"{report.existing_cbse_c5_math_preserved} existing v1.0 chapters preserved untouched. "
                f"Total mutations={total_changes}."
            ),
        )
        target_db.add(log)
        target_db.commit()
    else:
        target_db.rollback()

    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Safely sync verified CBSE Class 5 Math pilot to target DB.")
    parser.add_argument("--source-sqlite", default=str(BACKEND_ROOT / "learnlens.db"))
    parser.add_argument("--apply", action="store_true", help="Commit changes (default is --dry-run).")
    parser.add_argument("--admin-email", default=None, help="Verify active ADMIN account on target before --apply.")
    args = parser.parse_args()

    target_url_raw = os.environ.get("TARGET_DATABASE_URL") or os.environ.get("DATABASE_URL") or ""
    if not target_url_raw:
        print("ERROR: Set TARGET_DATABASE_URL or DATABASE_URL in environment.", file=sys.stderr)
        return 1

    sqlite_path = Path(args.source_sqlite)
    pilot = extract_verified_pilot_from_sqlite(sqlite_path)
    target_url = normalize_database_url(target_url_raw)
    eng = create_engine(target_url, pool_pre_ping=True, connect_args={"connect_timeout": 15} if target_url.startswith("postgres") else {})
    Session = sessionmaker(bind=eng, autocommit=False, autoflush=False)

    dry_run = not args.apply
    try:
        with Session() as db:
            verifier_override = None
            if not dry_run:
                admins = list(
                    db.scalars(
                        select(User).where(User.role == ROLE_ADMIN, User.is_active.is_(True))
                    ).all()
                )
                if not admins:
                    print("ERROR: No active ADMIN account found on target database. Refusing --apply.", file=sys.stderr)
                    return 2
                chosen = admins[0]
                if args.admin_email:
                    chosen = next((a for a in admins if a.email == args.admin_email.strip().lower()), None)  # type: ignore[assignment]
                    if not chosen:
                        print(f"ERROR: Active ADMIN account '{args.admin_email}' not found on target.", file=sys.stderr)
                        return 2
                verifier_override = f"NCERT tilops101.pdf + eemh1ps.pdf (synced & approved by {chosen.email})"

            report = sync_verified_cbse_c5_math(
                db,
                pilot,
                dry_run=dry_run,
                verifier_label_override=verifier_override,
            )
        import json
        print(json.dumps(report.as_dict(), indent=2))
        return 0
    finally:
        eng.dispose()


if __name__ == "__main__":
    raise SystemExit(main())
