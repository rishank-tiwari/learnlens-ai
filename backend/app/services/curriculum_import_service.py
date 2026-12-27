"""Idempotent JSON/CSV curriculum pack importer with audit logging."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from io import StringIO
import json
from pathlib import Path
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationAppError
from app.models.curriculum import (
    Board,
    BoardSubject,
    Chapter,
    CurriculumImportLog,
    CurriculumVersion,
    Grade,
    LearningOutcome,
    LearningOutcomeSkill,
    QuestionTemplate,
    Skill,
    Stream,
    Subject,
    Topic,
    VerifiedContent,
)
from app.services.generator.template_engine import validate_template_definition

DEFAULT_SEED_PATH = (
    Path(__file__).resolve().parent.parent
    / "data"
    / "curriculum_packs"
    / "registry_seed.json"
)


def _slug_code(prefix: str, text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9\u0900-\u097F]+", "_", text.strip().lower()).strip("_")
    return f"{prefix}_{cleaned[:56]}" if cleaned else f"{prefix}_item"


def _ensure_skill(db: Session, name: str, code: str | None = None) -> tuple[Skill, bool]:
    sk_code = (code or _slug_code("skl", name))[:80]
    existing = db.scalar(select(Skill).where(Skill.code == sk_code))
    if existing:
        return existing, False
    row = Skill(code=sk_code, name=name.strip()[:180])
    db.add(row)
    db.flush()
    return row, True


def import_curriculum_pack_dict(
    db: Session,
    payload: dict[str, Any],
    *,
    source_format: str = "json",
) -> CurriculumImportLog:
    """Import a structured curriculum pack dictionary idempotently inside a transaction."""
    pack_name = str(payload.get("pack_name") or "custom_pack").strip()[:180]
    pack_version = str(payload.get("pack_version") or "1.0").strip()[:48]
    academic_year = str(payload.get("academic_year") or "2026-2027").strip()[:32]
    created = 0
    updated = 0
    skipped = 0

    # 1. Boards & CurriculumVersion
    boards_by_code: dict[str, Board] = {b.code: b for b in db.scalars(select(Board)).all()}
    for item in payload.get("boards", []):
        code = str(item["code"]).strip().upper()
        existing = boards_by_code.get(code)
        if existing:
            existing.name = str(item["name"]).strip()
            existing.board_type = str(item.get("board_type", existing.board_type))
            existing.country = str(item.get("country", existing.country))
            existing.state = item.get("state")
            existing.notes = item.get("notes")
            updated += 1
        else:
            row = Board(
                code=code,
                name=str(item["name"]).strip(),
                board_type=str(item.get("board_type", "state")),
                country=str(item.get("country", "India")),
                state=item.get("state"),
                notes=item.get("notes"),
                is_active=True,
            )
            db.add(row)
            db.flush()
            boards_by_code[code] = row
            created += 1

    cv_by_board_code: dict[str, CurriculumVersion] = {}
    for code, board in boards_by_code.items():
        cv = db.scalar(
            select(CurriculumVersion).where(
                CurriculumVersion.board_id == board.id,
                CurriculumVersion.academic_year == academic_year,
                CurriculumVersion.version == "1.0",
            )
        )
        if not cv:
            cv = CurriculumVersion(
                board_id=board.id,
                academic_year=academic_year,
                version="1.0",
                source_institution=f"{board.code} Official Reference (Pending Line-by-Line Verification)",
                source_reference=f"{pack_name} v{pack_version}",
                verification_status="IN_PROGRESS",
            )
            db.add(cv)
            db.flush()
            created += 1
        cv_by_board_code[code] = cv

    # 2. Grades 1-12
    grades_by_num: dict[int, Grade] = {g.grade_number: g for g in db.scalars(select(Grade)).all()}
    for item in payload.get("grades", []):
        num = int(item["grade_number"])
        if num in grades_by_num:
            skipped += 1
        else:
            row = Grade(grade_number=num, name=str(item.get("name") or f"Class {num}"))
            db.add(row)
            db.flush()
            grades_by_num[num] = row
            created += 1

    # 3. Streams
    streams_by_code: dict[str, Stream] = {s.code: s for s in db.scalars(select(Stream)).all()}
    for item in payload.get("streams", []):
        code = str(item["code"]).strip().lower()
        if code in streams_by_code:
            skipped += 1
        else:
            row = Stream(code=code, name=str(item["name"]).strip())
            db.add(row)
            db.flush()
            streams_by_code[code] = row
            created += 1

    # 4. Subjects
    subjects_by_code: dict[str, Subject] = {s.code: s for s in db.scalars(select(Subject)).all()}
    for item in payload.get("subjects", []):
        code = str(item["code"]).strip().upper()
        existing = subjects_by_code.get(code)
        if existing:
            existing.name = str(item["name"]).strip()
            existing.name_local = item.get("name_local")
            existing.subject_category = str(item.get("subject_category", existing.subject_category))
            existing.engine_key = str(item.get("engine_key", existing.engine_key))
            updated += 1
        else:
            row = Subject(
                code=code,
                name=str(item["name"]).strip(),
                name_local=item.get("name_local"),
                subject_category=str(item.get("subject_category", "core")),
                engine_key=str(item.get("engine_key", "general_knowledge")),
            )
            db.add(row)
            db.flush()
            subjects_by_code[code] = row
            created += 1

    # 5. BoardSubject availability rules across boards
    existing_bs_keys = {
        (bs.board_id, bs.curriculum_version_id, bs.grade_id, bs.stream_id, bs.subject_id): bs
        for bs in db.scalars(select(BoardSubject)).all()
    }
    rules = payload.get("grade_subject_rules", {})

    def _link_bs(board_code: str, grade_num: int, stream_code: str | None, subj_code: str) -> BoardSubject | None:
        nonlocal created, skipped
        board = boards_by_code.get(board_code)
        cv = cv_by_board_code.get(board_code)
        grade = grades_by_num.get(grade_num)
        subject = subjects_by_code.get(subj_code)
        stream = streams_by_code.get(stream_code) if stream_code else None
        if not (board and cv and grade and subject):
            return None
        key = (board.id, cv.id, grade.id, stream.id if stream else None, subject.id)
        if key in existing_bs_keys:
            skipped += 1
            return existing_bs_keys[key]
        row = BoardSubject(
            board_id=board.id,
            curriculum_version_id=cv.id,
            grade_id=grade.id,
            stream_id=stream.id if stream else None,
            subject_id=subject.id,
            availability_status="available",
            coverage_status="IN_PROGRESS",
            source_reference=f"{pack_name} v{pack_version}",
        )
        db.add(row)
        db.flush()
        existing_bs_keys[key] = row
        created += 1
        return row

    target_boards = list(boards_by_code.keys())
    for band_label, spec in rules.items():
        lo, hi = (int(x) for x in band_label.split("-"))
        if isinstance(spec, dict) and "subjects" in spec:
            for bcode in target_boards:
                for gnum in range(lo, hi + 1):
                    for scode in spec["subjects"]:
                        _link_bs(bcode, gnum, None, scode)
        elif isinstance(spec, dict):
            for bcode in target_boards:
                for gnum in range(lo, hi + 1):
                    for stcode, scodes in spec.items():
                        for scode in scodes:
                            _link_bs(bcode, gnum, stcode, scode)

    # 6. Chapters, topics, skills, learning outcomes (honestly tagged IMPORTED unless verified explicitly)
    chapters_seed = payload.get("chapters_seed", [])
    if chapters_seed:
        all_bs = list(db.scalars(select(BoardSubject)).all())
        grade_id_to_num = {g.id: g.grade_number for g in grades_by_num.values()}
        subj_id_to_code = {s.id: s.code for s in subjects_by_code.values()}
        bs_by_subj_grade: dict[tuple[str, int], list[BoardSubject]] = {}
        for bs in all_bs:
            scode = subj_id_to_code.get(bs.subject_id)
            gnum = grade_id_to_num.get(bs.grade_id)
            if scode and gnum:
                bs_by_subj_grade.setdefault((scode, gnum), []).append(bs)

        for entry in chapters_seed:
            scode = str(entry["subject_code"]).strip().upper()
            ch_num = int(entry["chapter_number"])
            ch_name = str(entry["name"]).strip()
            topics_list = [str(t).strip() for t in entry.get("topics", []) if str(t).strip()]
            skills_list = [str(s).strip() for s in entry.get("skills", []) if str(s).strip()]
            ver_status = str(entry.get("verification_status") or "IMPORTED").upper()
            # Strict rule: imports must NEVER mark records VERIFIED automatically.
            if ver_status not in {"NOT_AVAILABLE", "IN_PROGRESS", "IMPORTED", "OUTDATED"}:
                ver_status = "IMPORTED"
            src_ref = str(entry.get("source_reference") or "LearnLens NCERT-aligned Foundational Pack (unverified per board)")
            skill_objs = []
            for sk_name in skills_list:
                sk_obj, sk_created = _ensure_skill(db, sk_name)
                if sk_created:
                    created += 1
                skill_objs.append(sk_obj)

            allowed_boards = {str(b).upper() for b in entry.get("boards", [])}
            board_id_to_code = {b.id: b.code for b in boards_by_code.values()}
            for gnum in entry.get("grades", []):
                for bs in bs_by_subj_grade.get((scode, int(gnum)), []):
                    if allowed_boards and board_id_to_code.get(bs.board_id) not in allowed_boards:
                        continue
                    bs.coverage_status = ver_status
                    bs.source_reference = src_ref
                    ch = db.scalar(
                        select(Chapter).where(
                            Chapter.board_subject_id == bs.id,
                            Chapter.chapter_number == ch_num,
                        )
                    )
                    if not ch:
                        ch = Chapter(
                            board_subject_id=bs.id,
                            chapter_number=ch_num,
                            name=ch_name,
                            name_local=entry.get("name_local"),
                            source_reference=src_ref,
                            verification_status=ver_status,
                        )
                        db.add(ch)
                        db.flush()
                        created += 1
                    else:
                        skipped += 1

                    for t_name in topics_list:
                        tp = db.scalar(
                            select(Topic).where(Topic.chapter_id == ch.id, Topic.name == t_name)
                        )
                        if not tp:
                            tp = Topic(
                                chapter_id=ch.id,
                                name=t_name,
                                verification_status=ver_status,
                            )
                            db.add(tp)
                            db.flush()
                            created += 1
                        lo_code = _slug_code("LO", f"{scode}_{gnum}_{t_name}")[:80]
                        lo = db.scalar(
                            select(LearningOutcome).where(
                                LearningOutcome.topic_id == tp.id,
                                LearningOutcome.code == lo_code,
                            )
                        )
                        if not lo:
                            lo = LearningOutcome(
                                topic_id=tp.id,
                                code=lo_code,
                                description=f"Demonstrate age-appropriate mastery of {t_name} (Class {gnum}).",
                                cognitive_level="understanding",
                                verification_status=ver_status,
                            )
                            db.add(lo)
                            db.flush()
                            created += 1
                        for sk_obj in skill_objs:
                            link = db.get(LearningOutcomeSkill, (lo.id, sk_obj.id))
                            if not link:
                                db.add(
                                    LearningOutcomeSkill(
                                        learning_outcome_id=lo.id,
                                        skill_id=sk_obj.id,
                                    )
                                )

    # 7. Safe declarative question templates (strictly no eval/exec)
    for tpl in payload.get("question_templates", []):
        subj = subjects_by_code.get(str(tpl.get("subject_code", "")).upper())
        if not subj:
            skipped += 1
            continue
        defn = tpl.get("template_definition", {})
        errs = validate_template_definition(defn)
        if errs:
            raise ValidationAppError(
                f"Rejected unsafe or invalid template in pack '{pack_name}': {errs[0]}"
            )
        db.add(
            QuestionTemplate(
                subject_id=subj.id,
                question_type=str(tpl.get("question_type", "mcq_single")),
                generator_type="template",
                template_definition=defn,
                validation_rules=tpl.get("validation_rules", {}),
                difficulty=str(tpl.get("difficulty", "medium")),
                cognitive_level=str(tpl.get("cognitive_level", "understanding")),
                min_grade=int(tpl.get("min_grade", 1)),
                max_grade=int(tpl.get("max_grade", 12)),
                board_code=tpl.get("board_code"),
                is_verified=bool(tpl.get("is_verified", False)),
                version=str(tpl.get("version", "1.0")),
                source_reference=tpl.get("source_reference"),
            )
        )
        created += 1

    # 8. Verified sourced content entries
    for vc in payload.get("verified_contents", []):
        src = str(vc.get("source_reference", "")).strip()
        if not src:
            skipped += 1
            continue
        db.add(
            VerifiedContent(
                subject_code=str(vc.get("subject_code", "GK")).upper(),
                content_type=str(vc.get("content_type", "fact_mcq")),
                content=dict(vc.get("content", {})),
                min_grade=int(vc.get("min_grade", 1)),
                max_grade=int(vc.get("max_grade", 12)),
                difficulty=str(vc.get("difficulty", "medium")),
                source_reference=src,
                verification_status=str(vc.get("verification_status", "IMPORTED")).upper(),
                academic_year=academic_year,
                verified_at=datetime.now(timezone.utc)
                if str(vc.get("verification_status", "")).upper() == "VERIFIED"
                else None,
            )
        )
        created += 1

    log = CurriculumImportLog(
        pack_name=pack_name,
        pack_version=pack_version,
        source_format=source_format,
        records_created=created,
        records_updated=updated,
        records_skipped=skipped,
        status="completed",
        summary=f"Imported {pack_name} v{pack_version}: {created} created, {updated} updated, {skipped} skipped.",
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def import_curriculum_csv_text(
    db: Session,
    csv_text: str,
    *,
    pack_name: str = "csv_import",
) -> CurriculumImportLog:
    """Import simple curriculum chapter/topic rows from CSV text."""
    reader = csv.DictReader(StringIO(csv_text.strip()))
    chapters_seed: list[dict[str, Any]] = []
    for row in reader:
        scode = (row.get("subject_code") or "").strip().upper()
        grade_raw = (row.get("grade") or "").strip()
        ch_num_raw = (row.get("chapter_number") or "1").strip()
        ch_name = (row.get("chapter_name") or "").strip()
        if not (scode and grade_raw.isdigit() and ch_name):
            continue
        topics = [t.strip() for t in (row.get("topics") or "").split(";") if t.strip()]
        skills = [s.strip() for s in (row.get("skills") or "").split(";") if s.strip()]
        boards = [b.strip().upper() for b in (row.get("boards") or "").split(";") if b.strip()]
        chapters_seed.append(
            {
                "subject_code": scode,
                "grades": [int(grade_raw)],
                "chapter_number": int(ch_num_raw) if ch_num_raw.isdigit() else 1,
                "name": ch_name,
                "topics": topics or [ch_name],
                "skills": skills or [ch_name],
                "boards": boards,
                "source_reference": (row.get("source_reference") or f"CSV Import ({pack_name})").strip(),
                "verification_status": (row.get("verification_status") or "IMPORTED").strip().upper(),
            }
        )
    if not chapters_seed:
        raise ValidationAppError("No valid curriculum rows found in CSV file.")
    return import_curriculum_pack_dict(
        db,
        {"pack_name": pack_name, "pack_version": "1.0", "chapters_seed": chapters_seed},
        source_format="csv",
    )


def ensure_default_curriculum_seeded(db: Session) -> bool:
    """Seed the default 7-board, 12-grade registry idempotently if empty."""
    has_board = db.scalar(select(Board.id).limit(1))
    if has_board:
        return False
    if not DEFAULT_SEED_PATH.exists():
        return False
    data = json.loads(DEFAULT_SEED_PATH.read_text(encoding="utf-8"))
    import_curriculum_pack_dict(db, data, source_format="json")
    return True
