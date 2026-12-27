"""Idempotent JSON/CSV curriculum pack importer with batched operations and audit logging."""

from __future__ import annotations

import csv
from datetime import datetime, timezone
from io import StringIO
import json
from pathlib import Path
import re
from typing import Any
from uuid import uuid4

from sqlalchemy import insert, select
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
_BATCH_SIZE = 500


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid4().hex[:16]}"


def _slug_code(prefix: str, text: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9\u0900-\u097F]+", "_", text.strip().lower()).strip("_")
    return f"{prefix}_{cleaned[:56]}" if cleaned else f"{prefix}_item"


def _batch_insert(db: Session, model: Any, rows: list[dict[str, Any]], batch_size: int = _BATCH_SIZE) -> None:
    """Insert rows in bounded batches using dialect-neutral SQLAlchemy Core insert."""
    for i in range(0, len(rows), batch_size):
        db.execute(insert(model.__table__), rows[i : i + batch_size])


def import_curriculum_pack_dict(
    db: Session,
    payload: dict[str, Any],
    *,
    source_format: str = "json",
) -> CurriculumImportLog:
    """Import a structured curriculum pack dictionary idempotently using batched inserts."""
    pack_name = str(payload.get("pack_name") or "custom_pack").strip()[:180]
    pack_version = str(payload.get("pack_version") or "1.0").strip()[:48]
    academic_year = str(payload.get("academic_year") or "2026-2027").strip()[:32]
    now = datetime.now(timezone.utc)
    created = 0
    updated = 0
    skipped = 0

    # 1. Boards (prefetch once, batch insert new)
    boards_by_code: dict[str, Board] = {b.code: b for b in db.scalars(select(Board)).all()}
    board_id_by_code: dict[str, str] = {c: b.id for c, b in boards_by_code.items()}
    new_boards: list[dict[str, Any]] = []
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
        elif code not in board_id_by_code:
            bid = _new_id("brd")
            board_id_by_code[code] = bid
            new_boards.append(
                {
                    "id": bid,
                    "code": code,
                    "name": str(item["name"]).strip(),
                    "board_type": str(item.get("board_type", "state")),
                    "country": str(item.get("country", "India")),
                    "state": item.get("state"),
                    "notes": item.get("notes"),
                    "is_active": True,
                }
            )
            created += 1
    if new_boards:
        _batch_insert(db, Board, new_boards)

    # 1b. Curriculum versions (prefetch once, batch insert new)
    existing_cvs = {
        (cv.board_id, cv.academic_year, cv.version): cv.id
        for cv in db.scalars(
            select(CurriculumVersion).where(
                CurriculumVersion.academic_year == academic_year,
                CurriculumVersion.version == "1.0",
            )
        ).all()
    }
    cv_id_by_board_code: dict[str, str] = {}
    new_cvs: list[dict[str, Any]] = []
    for code, bid in board_id_by_code.items():
        key = (bid, academic_year, "1.0")
        cv_id = existing_cvs.get(key)
        if not cv_id:
            cv_id = _new_id("cvr")
            existing_cvs[key] = cv_id
            new_cvs.append(
                {
                    "id": cv_id,
                    "board_id": bid,
                    "academic_year": academic_year,
                    "version": "1.0",
                    "source_institution": f"{code} Official Reference (Pending Line-by-Line Verification)",
                    "source_reference": f"{pack_name} v{pack_version}",
                    "verification_status": "IN_PROGRESS",
                    "verified_at": None,
                    "created_at": now,
                }
            )
            created += 1
        cv_id_by_board_code[code] = cv_id
    if new_cvs:
        _batch_insert(db, CurriculumVersion, new_cvs)

    # 2. Grades 1-12
    grade_id_by_num: dict[int, str] = {
        g.grade_number: g.id for g in db.scalars(select(Grade)).all()
    }
    new_grades: list[dict[str, Any]] = []
    for item in payload.get("grades", []):
        num = int(item["grade_number"])
        if num in grade_id_by_num:
            skipped += 1
        else:
            gid = _new_id("grd")
            grade_id_by_num[num] = gid
            new_grades.append(
                {"id": gid, "grade_number": num, "name": str(item.get("name") or f"Class {num}")}
            )
            created += 1
    if new_grades:
        _batch_insert(db, Grade, new_grades)

    # 3. Streams
    stream_id_by_code: dict[str, str] = {
        s.code: s.id for s in db.scalars(select(Stream)).all()
    }
    new_streams: list[dict[str, Any]] = []
    for item in payload.get("streams", []):
        code = str(item["code"]).strip().lower()
        if code in stream_id_by_code:
            skipped += 1
        else:
            stid = _new_id("str")
            stream_id_by_code[code] = stid
            new_streams.append({"id": stid, "code": code, "name": str(item["name"]).strip()})
            created += 1
    if new_streams:
        _batch_insert(db, Stream, new_streams)

    # 4. Subjects
    subjects_by_code: dict[str, Subject] = {s.code: s for s in db.scalars(select(Subject)).all()}
    subject_id_by_code: dict[str, str] = {c: s.id for c, s in subjects_by_code.items()}
    new_subjects: list[dict[str, Any]] = []
    for item in payload.get("subjects", []):
        code = str(item["code"]).strip().upper()
        existing = subjects_by_code.get(code)
        if existing:
            existing.name = str(item["name"]).strip()
            existing.name_local = item.get("name_local")
            existing.subject_category = str(item.get("subject_category", existing.subject_category))
            existing.engine_key = str(item.get("engine_key", existing.engine_key))
            updated += 1
        elif code not in subject_id_by_code:
            sid = _new_id("sbj")
            subject_id_by_code[code] = sid
            new_subjects.append(
                {
                    "id": sid,
                    "code": code,
                    "name": str(item["name"]).strip(),
                    "name_local": item.get("name_local"),
                    "subject_category": str(item.get("subject_category", "core")),
                    "engine_key": str(item.get("engine_key", "general_knowledge")),
                }
            )
            created += 1
    if new_subjects:
        _batch_insert(db, Subject, new_subjects)

    # 5. BoardSubject availability rules across boards
    existing_bs_rows = list(db.scalars(select(BoardSubject)).all())
    bs_by_key: dict[tuple[str, str, str, str | None, str], tuple[str, BoardSubject | None]] = {
        (bs.board_id, bs.curriculum_version_id, bs.grade_id, bs.stream_id, bs.subject_id): (bs.id, bs)
        for bs in existing_bs_rows
    }
    bs_meta_by_id: dict[str, tuple[str, str, str]] = {
        bs.id: (bs.board_id, bs.grade_id, bs.subject_id) for bs in existing_bs_rows
    }
    new_bs_rows: list[dict[str, Any]] = []
    rules = payload.get("grade_subject_rules", {})

    def _queue_bs(board_code: str, grade_num: int, stream_code: str | None, subj_code: str) -> None:
        nonlocal created, skipped
        bid = board_id_by_code.get(board_code)
        cvid = cv_id_by_board_code.get(board_code)
        gid = grade_id_by_num.get(grade_num)
        sid = subject_id_by_code.get(subj_code)
        stid = stream_id_by_code.get(stream_code) if stream_code else None
        if not (bid and cvid and gid and sid):
            return
        key = (bid, cvid, gid, stid, sid)
        if key in bs_by_key:
            skipped += 1
            return
        bsid = _new_id("bsb")
        bs_by_key[key] = (bsid, None)
        bs_meta_by_id[bsid] = (bid, gid, sid)
        new_bs_rows.append(
            {
                "id": bsid,
                "board_id": bid,
                "curriculum_version_id": cvid,
                "grade_id": gid,
                "stream_id": stid,
                "subject_id": sid,
                "availability_status": "available",
                "coverage_status": "IN_PROGRESS",
                "source_reference": f"{pack_name} v{pack_version}",
                "verified_at": None,
            }
        )
        created += 1

    target_boards = list(board_id_by_code.keys())
    for band_label, spec in rules.items():
        lo, hi = (int(x) for x in band_label.split("-"))
        if isinstance(spec, dict) and "subjects" in spec:
            for bcode in target_boards:
                for gnum in range(lo, hi + 1):
                    for scode in spec["subjects"]:
                        _queue_bs(bcode, gnum, None, scode)
        elif isinstance(spec, dict):
            for bcode in target_boards:
                for gnum in range(lo, hi + 1):
                    for stcode, scodes in spec.items():
                        for scode in scodes:
                            _queue_bs(bcode, gnum, stcode, scode)
    # Defer BoardSubject batch insert until chapter coverage statuses are resolved.

    # Flush any ORM updates on existing boards/subjects before dependent bulk stages
    if updated:
        db.flush()

    # 6. Chapters, topics, skills, learning outcomes (fully prefetched + batch inserted)
    chapters_seed = payload.get("chapters_seed", [])
    if chapters_seed:
        board_id_to_code = {bid: code for code, bid in board_id_by_code.items()}
        grade_id_to_num = {gid: num for num, gid in grade_id_by_num.items()}
        subj_id_to_code = {sid: code for code, sid in subject_id_by_code.items()}

        bs_by_subj_grade: dict[tuple[str, int], list[tuple[str, str]]] = {}
        for bsid, (bid, gid, sid) in bs_meta_by_id.items():
            scode = subj_id_to_code.get(sid)
            gnum = grade_id_to_num.get(gid)
            bcode = board_id_to_code.get(bid)
            if scode and gnum and bcode:
                bs_by_subj_grade.setdefault((scode, gnum), []).append((bsid, bcode))

        # 6a. Prefetch & batch insert Skills
        skill_id_by_code: dict[str, str] = {
            row[0]: row[1] for row in db.execute(select(Skill.code, Skill.id)).all()
        }
        new_skills: list[dict[str, Any]] = []
        for entry in chapters_seed:
            for sk_name in entry.get("skills", []):
                clean_sk = str(sk_name).strip()
                if not clean_sk:
                    continue
                sk_code = _slug_code("skl", clean_sk)[:80]
                if sk_code not in skill_id_by_code:
                    sk_id = _new_id("skl")
                    skill_id_by_code[sk_code] = sk_id
                    new_skills.append({"id": sk_id, "code": sk_code, "name": clean_sk[:180]})
                    created += 1
        if new_skills:
            _batch_insert(db, Skill, new_skills)

        # 6b. Prefetch existing Chapters, Topics, LearningOutcomes, and LO-Skill links ONCE
        chapter_id_by_key: dict[tuple[str, int], str] = {
            (r[0], r[1]): r[2]
            for r in db.execute(
                select(Chapter.board_subject_id, Chapter.chapter_number, Chapter.id)
            ).all()
        }
        topic_id_by_key: dict[tuple[str, str], str] = {
            (r[0], r[1]): r[2]
            for r in db.execute(select(Topic.chapter_id, Topic.name, Topic.id)).all()
        }
        lo_id_by_key: dict[tuple[str, str], str] = {
            (r[0], r[1]): r[2]
            for r in db.execute(
                select(LearningOutcome.topic_id, LearningOutcome.code, LearningOutcome.id)
            ).all()
        }
        existing_lo_skill_links: set[tuple[str, str]] = {
            (r[0], r[1])
            for r in db.execute(
                select(
                    LearningOutcomeSkill.learning_outcome_id,
                    LearningOutcomeSkill.skill_id,
                )
            ).all()
        }

        new_chapters: list[dict[str, Any]] = []
        new_topics: list[dict[str, Any]] = []
        new_los: list[dict[str, Any]] = []
        new_lo_skills: list[dict[str, Any]] = []
        bs_coverage_updates: dict[str, tuple[str, str]] = {}

        for entry in chapters_seed:
            scode = str(entry["subject_code"]).strip().upper()
            ch_num = int(entry["chapter_number"])
            ch_name = str(entry["name"]).strip()
            topics_list = [str(t).strip() for t in entry.get("topics", []) if str(t).strip()]
            skill_ids = [
                skill_id_by_code[_slug_code("skl", str(s).strip())[:80]]
                for s in entry.get("skills", [])
                if str(s).strip()
            ]
            ver_status = str(entry.get("verification_status") or "IMPORTED").upper()
            # Strict rule: imports must NEVER mark records VERIFIED automatically.
            if ver_status not in {"NOT_AVAILABLE", "IN_PROGRESS", "IMPORTED", "OUTDATED"}:
                ver_status = "IMPORTED"
            src_ref = str(
                entry.get("source_reference")
                or "LearnLens NCERT-aligned Foundational Pack (unverified per board)"
            )
            allowed_boards = {str(b).upper() for b in entry.get("boards", [])}

            for gnum_raw in entry.get("grades", []):
                gnum = int(gnum_raw)
                for bsid, bcode in bs_by_subj_grade.get((scode, gnum), []):
                    if allowed_boards and bcode not in allowed_boards:
                        continue
                    bs_coverage_updates[bsid] = (ver_status, src_ref)

                    ch_key = (bsid, ch_num)
                    ch_id = chapter_id_by_key.get(ch_key)
                    if not ch_id:
                        ch_id = _new_id("chp")
                        chapter_id_by_key[ch_key] = ch_id
                        new_chapters.append(
                            {
                                "id": ch_id,
                                "board_subject_id": bsid,
                                "chapter_number": ch_num,
                                "name": ch_name,
                                "name_local": entry.get("name_local"),
                                "source_reference": src_ref,
                                "verification_status": ver_status,
                            }
                        )
                        created += 1
                    else:
                        skipped += 1

                    for t_name in topics_list:
                        tp_key = (ch_id, t_name)
                        tp_id = topic_id_by_key.get(tp_key)
                        if not tp_id:
                            tp_id = _new_id("top")
                            topic_id_by_key[tp_key] = tp_id
                            new_topics.append(
                                {
                                    "id": tp_id,
                                    "chapter_id": ch_id,
                                    "name": t_name,
                                    "verification_status": ver_status,
                                }
                            )
                            created += 1

                        lo_code = _slug_code("LO", f"{scode}_{gnum}_{t_name}")[:80]
                        lo_key = (tp_id, lo_code)
                        lo_id = lo_id_by_key.get(lo_key)
                        if not lo_id:
                            lo_id = _new_id("lro")
                            lo_id_by_key[lo_key] = lo_id
                            new_los.append(
                                {
                                    "id": lo_id,
                                    "topic_id": tp_id,
                                    "code": lo_code,
                                    "description": f"Demonstrate age-appropriate mastery of {t_name} (Class {gnum}).",
                                    "cognitive_level": "understanding",
                                    "verification_status": ver_status,
                                }
                            )
                            created += 1

                        for sk_id in skill_ids:
                            link_key = (lo_id, sk_id)
                            if link_key not in existing_lo_skill_links:
                                existing_lo_skill_links.add(link_key)
                                new_lo_skills.append(
                                    {
                                        "learning_outcome_id": lo_id,
                                        "skill_id": sk_id,
                                    }
                                )

        # Update BoardSubject coverage statuses cleanly (skipping already-VERIFIED records)
        for bsid, (ver_status, src_ref) in bs_coverage_updates.items():
            meta = bs_meta_by_id.get(bsid)
            if not meta:
                continue
            bid, gid, sid = meta
            bs_obj = None
            for existing_bs in existing_bs_rows:
                if existing_bs.id == bsid:
                    bs_obj = existing_bs
                    break
            if bs_obj is not None:
                if bs_obj.coverage_status != "VERIFIED":
                    bs_obj.coverage_status = ver_status
                    bs_obj.source_reference = src_ref
        # Apply coverage updates directly in-memory before inserting new BoardSubject rows
        if new_bs_rows:
            new_bs_map = {r["id"]: r for r in new_bs_rows}
            for bsid, (ver_status, src_ref) in bs_coverage_updates.items():
                row_dict = new_bs_map.get(bsid)
                if row_dict is not None:
                    row_dict["coverage_status"] = ver_status
                    row_dict["source_reference"] = src_ref
            _batch_insert(db, BoardSubject, new_bs_rows)

        # Insert strictly in parent -> child FK order using bounded batches
        if new_chapters:
            _batch_insert(db, Chapter, new_chapters)
        if new_topics:
            _batch_insert(db, Topic, new_topics)
        if new_los:
            _batch_insert(db, LearningOutcome, new_los)
        if new_lo_skills:
            _batch_insert(db, LearningOutcomeSkill, new_lo_skills)

    if not chapters_seed and new_bs_rows:
        _batch_insert(db, BoardSubject, new_bs_rows)

    # 7. Safe declarative question templates (strictly no eval/exec)
    new_templates: list[dict[str, Any]] = []
    for tpl in payload.get("question_templates", []):
        sid = subject_id_by_code.get(str(tpl.get("subject_code", "")).upper())
        if not sid:
            skipped += 1
            continue
        defn = tpl.get("template_definition", {})
        errs = validate_template_definition(defn)
        if errs:
            raise ValidationAppError(
                f"Rejected unsafe or invalid template in pack '{pack_name}': {errs[0]}"
            )
        new_templates.append(
            {
                "id": _new_id("tpl"),
                "subject_id": sid,
                "question_type": str(tpl.get("question_type", "mcq_single")),
                "generator_type": "template",
                "template_definition": defn,
                "validation_rules": tpl.get("validation_rules", {}),
                "difficulty": str(tpl.get("difficulty", "medium")),
                "cognitive_level": str(tpl.get("cognitive_level", "understanding")),
                "min_grade": int(tpl.get("min_grade", 1)),
                "max_grade": int(tpl.get("max_grade", 12)),
                "board_code": tpl.get("board_code"),
                "is_verified": bool(tpl.get("is_verified", False)),
                "version": str(tpl.get("version", "1.0")),
                "source_reference": tpl.get("source_reference"),
                "created_at": now,
            }
        )
        created += 1
    if new_templates:
        _batch_insert(db, QuestionTemplate, new_templates)

    # 8. Verified sourced content entries
    new_vcs: list[dict[str, Any]] = []
    for vc in payload.get("verified_contents", []):
        src = str(vc.get("source_reference", "")).strip()
        if not src:
            skipped += 1
            continue
        is_ver = str(vc.get("verification_status", "")).upper() == "VERIFIED"
        new_vcs.append(
            {
                "id": _new_id("vct"),
                "subject_code": str(vc.get("subject_code", "GK")).upper(),
                "content_type": str(vc.get("content_type", "fact_mcq")),
                "content": dict(vc.get("content", {})),
                "min_grade": int(vc.get("min_grade", 1)),
                "max_grade": int(vc.get("max_grade", 12)),
                "difficulty": str(vc.get("difficulty", "medium")),
                "source_reference": src,
                "verification_status": str(vc.get("verification_status", "IMPORTED")).upper(),
                "academic_year": academic_year,
                "verified_at": now if is_ver else None,
                "created_at": now,
            }
        )
        created += 1
    if new_vcs:
        _batch_insert(db, VerifiedContent, new_vcs)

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
