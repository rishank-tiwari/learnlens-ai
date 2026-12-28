"""SQLAlchemy analytics engine deriving finalized classroom/student metrics from confirmed OMR scans.

Strictly separates confirmed evaluations from pending/draft scans, never counts skipped non-MCQ
questions as incorrect, avoids N+1 queries, and enforces teacher ownership isolation everywhere.
"""

from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationAppError
from app.models.analytics_indicator import AnalyticsIndicatorState
from app.models.assessment import Assessment
from app.models.assessment_question import AssessmentQuestion
from app.models.classroom import Classroom
from app.models.curriculum import Topic
from app.models.omr_scan import OmrScan
from app.models.student import Student
from app.models.user import User
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    AssessmentAnalyticsResponse,
    AssessmentSummaryCard,
    AttentionIndicator,
    ClassAnalyticsResponse,
    ClassPerformanceSummary,
    IndicatorStateRequest,
    IndicatorStateResponse,
    QuestionPerformanceItem,
    RecentEvaluationActivity,
    ResponseDistribution,
    ScoreBucket,
    StudentAssessmentHistoryItem,
    StudentProgressResponse,
    StudentSummaryRow,
    TopicPerformanceItem,
)
from app.services.assessment_service import get_assessment_or_raise
from app.services.classroom_service import get_classroom_or_raise
from app.services.student_service import get_student_or_raise

MIN_TOPIC_SAMPLE = 5
DECLINE_DELTA_THRESHOLD = 15.0
DEFAULT_LOW_SCORE_THRESHOLD = 50.0


def _validate_date_range(start_date: date | None, end_date: date | None) -> tuple[datetime | None, datetime | None]:
    if start_date and end_date and start_date > end_date:
        raise ValidationAppError("Start date cannot be after end date.")
    start_dt = datetime.combine(start_date, time.min, tzinfo=timezone.utc) if start_date else None
    end_dt = datetime.combine(end_date, time.max, tzinfo=timezone.utc) if end_date else None
    return start_dt, end_dt


def _ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    return dt.replace(tzinfo=timezone.utc) if dt.tzinfo is None else dt.astimezone(timezone.utc)


def _in_date_range(dt: datetime | None, start_dt: datetime | None, end_dt: datetime | None) -> bool:
    if start_dt is None and end_dt is None:
        return True
    norm = _ensure_utc(dt)
    if norm is None:
        return False
    if start_dt and norm < start_dt:
        return False
    if end_dt and norm > end_dt:
        return False
    return True


def _build_score_distribution(percentages: list[float]) -> list[ScoreBucket]:
    buckets = [
        ("0–39%", 0, 39, lambda p: p < 40),
        ("40–59%", 40, 59, lambda p: 40 <= p < 60),
        ("60–79%", 60, 79, lambda p: 60 <= p < 80),
        ("80–100%", 80, 100, lambda p: p >= 80),
    ]
    return [
        ScoreBucket(label=lbl, min_pct=lo, max_pct=hi, count=sum(1 for p in percentages if pred(p)))
        for lbl, lo, hi, pred in buckets
    ]


def _build_response_distribution(scans: list[OmrScan]) -> ResponseDistribution:
    corr = inc = blk = skipped = 0
    for s in scans:
        ev = s.evaluation or {}
        corr += int(ev.get("correct_count", 0))
        inc += int(ev.get("incorrect_count", 0))
        blk += int(ev.get("blank_count", 0))
        skipped += int(ev.get("skipped_non_mcq_count", 0))
    return ResponseDistribution(
        correct_count=corr,
        incorrect_count=inc,
        blank_count=blk,
        skipped_non_mcq_count=skipped,
        total_evaluated_mcqs=corr + inc + blk,
    )


def _load_indicator_states(db: Session, user_id: str) -> dict[str, str]:
    rows = db.scalars(
        select(AnalyticsIndicatorState).where(AnalyticsIndicatorState.user_id == user_id)
    ).all()
    return {r.indicator_key: r.status for r in rows}


def _aggregate_topics(
    scans: list[OmrScan],
    assessments_by_id: dict[str, Assessment],
    topics_by_id: dict[str, Topic],
) -> list[TopicPerformanceItem]:
    buckets: dict[str, dict[str, Any]] = {}
    for scan in scans:
        asm = assessments_by_id.get(scan.assessment_id)
        if not asm:
            continue
        linked_topic = topics_by_id.get(asm.topic_id) if asm.topic_id else None
        for qr in (scan.evaluation or {}).get("question_results", []):
            outcome = str(qr.get("outcome", ""))
            if outcome not in ("correct", "incorrect", "blank"):
                continue
            skill = str(qr.get("skill") or "").strip()
            if linked_topic:
                tname = linked_topic.name
                verified = linked_topic.verification_status == "VERIFIED"
                src_type = "verified_topic" if verified else "imported_topic"
            elif asm.topic and asm.topic.strip():
                tname, src_type, verified = asm.topic.strip(), "imported_topic", False
            elif skill:
                tname, src_type, verified = skill, "skill_label", False
            else:
                continue

            entry = buckets.setdefault(
                tname,
                {"source_type": src_type, "verified": verified, "correct": 0, "incorrect": 0, "blank": 0},
            )
            if verified:
                entry["verified"] = True
                entry["source_type"] = "verified_topic"
            entry[outcome] += 1

    items: list[TopicPerformanceItem] = []
    for tname, st in buckets.items():
        total = st["correct"] + st["incorrect"] + st["blank"]
        sufficient = total >= MIN_TOPIC_SAMPLE
        acc = round((st["correct"] / total) * 100.0, 1) if total > 0 else None
        needs_practice = sufficient and acc is not None and acc < 60.0
        note = (
            f"Based on {total} evaluated MCQ response(s)."
            if sufficient
            else f"Small sample ({total} response(s)); collect at least {MIN_TOPIC_SAMPLE} before drawing conclusions."
        )
        items.append(
            TopicPerformanceItem(
                topic_name=tname,
                source_type=st["source_type"],
                syllabus_verified=bool(st["verified"]),
                evaluated_responses=total,
                correct_count=st["correct"],
                incorrect_count=st["incorrect"],
                blank_count=st["blank"],
                accuracy_pct=acc,
                sufficient_sample=sufficient,
                needs_practice=needs_practice,
                sample_note=note,
            )
        )
    items.sort(key=lambda x: (not x.sufficient_sample, x.accuracy_pct if x.accuracy_pct is not None else 101.0, x.topic_name))
    return items


def _build_student_rows_and_indicators(
    *,
    students: list[Student],
    classes_by_id: dict[str, Classroom],
    assessments_by_id: dict[str, Assessment],
    confirmed_scans: list[OmrScan],
    pending_scans: list[OmrScan],
    topic_items_by_class: dict[str, list[TopicPerformanceItem]],
    indicator_states: dict[str, str],
    low_score_threshold: float,
) -> tuple[list[StudentSummaryRow], list[AttentionIndicator]]:
    confirmed_by_student: dict[str, list[OmrScan]] = defaultdict(list)
    for s in confirmed_scans:
        confirmed_by_student[s.student_id].append(s)
    pending_by_student: dict[str, int] = defaultdict(int)
    for s in pending_scans:
        pending_by_student[s.student_id] += 1
    eval_asm_ids_by_class: dict[str, set[str]] = defaultdict(set)
    for s in confirmed_scans:
        asm = assessments_by_id.get(s.assessment_id)
        if asm:
            eval_asm_ids_by_class[asm.class_id].add(asm.id)

    rows: list[StudentSummaryRow] = []
    indicators: list[AttentionIndicator] = []
    min_dt = datetime.min.replace(tzinfo=timezone.utc)

    for stu in sorted(students, key=lambda x: (x.class_id, x.roll_number, x.name)):
        cls = classes_by_id.get(stu.class_id)
        if not cls:
            continue
        sc = sorted(
            confirmed_by_student.get(stu.id, []),
            key=lambda x: _ensure_utc(x.confirmed_at or x.created_at) or min_dt,
        )
        pcts = [float((s.evaluation or {}).get("percentage", 0.0)) for s in sc]
        avg_pct = round(sum(pcts) / len(pcts), 1) if pcts else None
        latest_pct = round(pcts[-1], 1) if pcts else None

        prev_pct = delta_pct = None
        comparable = False
        by_subj: dict[str, list[OmrScan]] = defaultdict(list)
        for s in sc:
            asm = assessments_by_id.get(s.assessment_id)
            if asm:
                by_subj[asm.subject].append(s)
        latest_asm = assessments_by_id.get(sc[-1].assessment_id) if sc else None
        if latest_asm and len(by_subj[latest_asm.subject]) >= 2:
            same_list = by_subj[latest_asm.subject]
            prev_pct = round(float((same_list[-2].evaluation or {}).get("percentage", 0.0)), 1)
            latest_pct = round(float((same_list[-1].evaluation or {}).get("percentage", 0.0)), 1)
            delta_pct = round(latest_pct - prev_pct, 1)
            comparable = True

        resp = _build_response_distribution(sc)
        if not sc:
            trend = "no_data"
        elif avg_pct is not None and avg_pct < low_score_threshold and len(sc) >= 2:
            trend = "needs_support"
        elif comparable and delta_pct is not None:
            trend = "improving" if delta_pct >= 5.0 else ("declining" if delta_pct <= -DECLINE_DELTA_THRESHOLD else "steady")
        else:
            trend = "steady"

        rows.append(
            StudentSummaryRow(
                student_id=stu.id,
                student_name=stu.name,
                roll_number=stu.roll_number,
                class_id=cls.id,
                class_name=cls.display_name,
                confirmed_assessments=len(sc),
                pending_scans=pending_by_student.get(stu.id, 0),
                average_pct=avg_pct,
                previous_pct=prev_pct,
                latest_pct=latest_pct,
                delta_pct=delta_pct,
                comparable_delta=comparable,
                correct_count=resp.correct_count,
                incorrect_count=resp.incorrect_count,
                blank_count=resp.blank_count,
                skipped_non_mcq_count=resp.skipped_non_mcq_count,
                trend_status=trend,
            )
        )

        below_scans = [s for s in sc if float((s.evaluation or {}).get("percentage", 0.0)) < low_score_threshold]
        if len(below_scans) >= 2:
            key = f"repeated_low:{stu.id}:{int(round(low_score_threshold))}"
            ev_list = ", ".join(f"{float((s.evaluation or {}).get('percentage', 0)):.0f}%" for s in below_scans[-4:])
            indicators.append(AttentionIndicator(
                indicator_key=key, rule_code="repeated_low_score", severity="high",
                entity_type="student", entity_id=stu.id, entity_label=f"{stu.name} (Roll {stu.roll_number})",
                class_id=cls.id, class_name=cls.display_name,
                observation=f"Scored below {low_score_threshold:.0f}% on {len(below_scans)} evaluated assessments.",
                evidence=f"Recent scores below threshold: {ev_list}.",
                status=indicator_states.get(key, "active"),  # type: ignore[arg-type]
            ))

        if comparable and delta_pct is not None and delta_pct <= -DECLINE_DELTA_THRESHOLD and latest_asm:
            key = f"decline:{stu.id}:{sc[-1].id}"
            indicators.append(AttentionIndicator(
                indicator_key=key, rule_code="significant_decline", severity="medium",
                entity_type="student", entity_id=stu.id, entity_label=f"{stu.name} (Roll {stu.roll_number})",
                class_id=cls.id, class_name=cls.display_name,
                observation=f"Score dropped by {abs(delta_pct):.1f} percentage points in {latest_asm.subject}.",
                evidence=f"Previous comparable score: {prev_pct:.1f}% → Latest score: {latest_pct:.1f}% ({latest_asm.title}).",
                status=indicator_states.get(key, "active"),  # type: ignore[arg-type]
            ))

        cls_eval_ids = eval_asm_ids_by_class.get(cls.id, set())
        stu_eval_ids = {s.assessment_id for s in sc}
        missed = len(cls_eval_ids - stu_eval_ids)
        if missed >= 2:
            key = f"missed:{stu.id}:{len(cls_eval_ids)}"
            indicators.append(AttentionIndicator(
                indicator_key=key, rule_code="missed_assessments", severity="info",
                entity_type="student", entity_id=stu.id, entity_label=f"{stu.name} (Roll {stu.roll_number})",
                class_id=cls.id, class_name=cls.display_name,
                observation=f"No confirmed evaluation recorded for {missed} class assessment(s).",
                evidence=f"Completed {len(stu_eval_ids & cls_eval_ids)} of {len(cls_eval_ids)} evaluated assessment(s) in {cls.display_name}.",
                status=indicator_states.get(key, "active"),  # type: ignore[arg-type]
            ))

    for cid, topic_items in topic_items_by_class.items():
        cls = classes_by_id.get(cid)
        if not cls:
            continue
        for t in topic_items:
            if t.sufficient_sample and t.accuracy_pct is not None and t.accuracy_pct < 50.0:
                key = f"low_topic:{cid}:{t.topic_name.lower().replace(' ', '_')[:60]}"
                indicators.append(AttentionIndicator(
                    indicator_key=key, rule_code="low_topic_accuracy", severity="medium",
                    entity_type="topic", entity_id=t.topic_name, entity_label=t.topic_name,
                    class_id=cid, class_name=cls.display_name,
                    observation=f"Class MCQ accuracy for '{t.topic_name}' is {t.accuracy_pct:.1f}%.",
                    evidence=f"{t.correct_count} correct, {t.incorrect_count} incorrect, {t.blank_count} blank across {t.evaluated_responses} evaluated responses.",
                    status=indicator_states.get(key, "active"),  # type: ignore[arg-type]
                ))

    return rows, indicators


def _build_recent_activity(
    confirmed_scans: list[OmrScan],
    students_by_id: dict[str, Student],
    assessments_by_id: dict[str, Assessment],
    classes_by_id: dict[str, Classroom],
    limit: int = 12,
) -> list[RecentEvaluationActivity]:
    min_dt = datetime.min.replace(tzinfo=timezone.utc)
    ordered = sorted(confirmed_scans, key=lambda s: _ensure_utc(s.confirmed_at or s.updated_at) or min_dt, reverse=True)[:limit]
    out: list[RecentEvaluationActivity] = []
    for s in ordered:
        stu = students_by_id.get(s.student_id)
        asm = assessments_by_id.get(s.assessment_id)
        cls = classes_by_id.get(asm.class_id) if asm else None
        if not (stu and asm and cls):
            continue
        ev = s.evaluation or {}
        out.append(RecentEvaluationActivity(
            scan_id=s.id, student_id=stu.id, student_name=stu.name, roll_number=stu.roll_number,
            assessment_id=asm.id, assessment_title=asm.title, subject=asm.subject, class_name=cls.display_name,
            total_marks=int(ev.get("total_marks", 0)), max_marks=int(ev.get("max_marks", 0)),
            percentage=float(ev.get("percentage", 0.0)), confirmed_at=s.confirmed_at or s.updated_at,
        ))
    return out


def _load_scoped_dataset(
    db: Session, *, current_user: User, class_id: str | None = None,
    subject: str | None = None, assessment_id: str | None = None,
    start_date: date | None = None, end_date: date | None = None,
) -> dict[str, Any]:
    start_dt, end_dt = _validate_date_range(start_date, end_date)
    if class_id:
        classes = [get_classroom_or_raise(db, class_id, current_user=current_user)]
    else:
        stmt = select(Classroom)
        if current_user.role != "ADMIN":
            stmt = stmt.where(Classroom.owner_user_id == current_user.id)
        classes = list(db.scalars(stmt.order_by(Classroom.grade, Classroom.section)).all())

    class_ids = [c.id for c in classes]
    classes_by_id = {c.id: c for c in classes}
    if not class_ids:
        return {"classes": [], "classes_by_id": {}, "students": [], "students_by_id": {}, "assessments": [], "assessments_by_id": {}, "subjects_available": [], "topics_by_id": {}, "confirmed_scans": [], "pending_scans": []}

    students = list(db.scalars(select(Student).where(Student.class_id.in_(class_ids))).all())
    all_asms = list(db.scalars(select(Assessment).where(Assessment.class_id.in_(class_ids))).all())
    subjects_available = sorted({a.subject for a in all_asms if a.subject})
    asms = [a for a in all_asms if (not subject or a.subject == subject) and (not assessment_id or a.id == assessment_id)]
    asms_by_id = {a.id: a for a in asms}
    topic_ids = {a.topic_id for a in asms if a.topic_id}
    topics_by_id = {t.id: t for t in db.scalars(select(Topic).where(Topic.id.in_(topic_ids))).all()} if topic_ids else {}
    scans = list(db.scalars(select(OmrScan).where(OmrScan.assessment_id.in_(list(asms_by_id.keys())))).all()) if asms_by_id else []

    confirmed = [s for s in scans if s.status == "confirmed" and _in_date_range(s.confirmed_at or s.updated_at, start_dt, end_dt)]
    pending = [s for s in scans if s.status in ("needs_review", "ready_to_confirm") and _in_date_range(s.created_at, start_dt, end_dt)]
    return {
        "classes": classes, "classes_by_id": classes_by_id,
        "students": students, "students_by_id": {s.id: s for s in students},
        "assessments": asms, "assessments_by_id": asms_by_id,
        "subjects_available": subjects_available, "topics_by_id": topics_by_id,
        "confirmed_scans": confirmed, "pending_scans": pending,
    }


def _build_assessment_cards(
    assessments: list[Assessment], classes_by_id: dict[str, Classroom],
    confirmed_scans: list[OmrScan], pending_scans: list[OmrScan],
) -> list[AssessmentSummaryCard]:
    conf_by_asm: dict[str, list[OmrScan]] = defaultdict(list)
    for s in confirmed_scans:
        conf_by_asm[s.assessment_id].append(s)
    pend_by_asm: dict[str, int] = defaultdict(int)
    for s in pending_scans:
        pend_by_asm[s.assessment_id] += 1
    cards: list[AssessmentSummaryCard] = []
    for a in sorted(assessments, key=lambda x: x.created_at, reverse=True):
        cls = classes_by_id.get(a.class_id)
        if not cls:
            continue
        cs = conf_by_asm.get(a.id, [])
        pcts = [float((s.evaluation or {}).get("percentage", 0.0)) for s in cs]
        cards.append(AssessmentSummaryCard(
            assessment_id=a.id, title=a.title, subject=a.subject, class_id=cls.id, class_name=cls.display_name,
            status=a.status, confirmed_count=len(cs), pending_scans=pend_by_asm.get(a.id, 0),
            average_pct=round(sum(pcts) / len(pcts), 1) if pcts else None,
            latest_evaluated_at=max((s.confirmed_at or s.updated_at for s in cs), default=None),
        ))
    return cards


def get_overview_analytics(
    db: Session, *, current_user: User, class_id: str | None = None, subject: str | None = None,
    assessment_id: str | None = None, start_date: date | None = None, end_date: date | None = None,
    low_score_threshold: float = DEFAULT_LOW_SCORE_THRESHOLD,
) -> AnalyticsOverviewResponse:
    data = _load_scoped_dataset(db, current_user=current_user, class_id=class_id, subject=subject, assessment_id=assessment_id, start_date=start_date, end_date=end_date)
    confirmed, pending, students, asms = data["confirmed_scans"], data["pending_scans"], data["students"], data["assessments"]
    classes_by_id, asms_by_id, topics_by_id = data["classes_by_id"], data["assessments_by_id"], data["topics_by_id"]

    pcts = [float((s.evaluation or {}).get("percentage", 0.0)) for s in confirmed]
    participating = len({s.student_id for s in confirmed})
    possible = sum(sum(1 for a in asms if a.class_id == s.class_id and a.status in ("approved", "ready_to_print", "scanning", "completed")) for s in students)
    completion_pct = round(min(100.0, (len(confirmed) / possible) * 100.0), 1) if possible > 0 else 0.0

    conf_by_class: dict[str, list[OmrScan]] = defaultdict(list)
    for s in confirmed:
        asm = asms_by_id.get(s.assessment_id)
        if asm:
            conf_by_class[asm.class_id].append(s)
    topic_by_class = {cid: _aggregate_topics(sc, asms_by_id, topics_by_id) for cid, sc in conf_by_class.items()}
    rows, indicators = _build_student_rows_and_indicators(
        students=students, classes_by_id=classes_by_id, assessments_by_id=asms_by_id,
        confirmed_scans=confirmed, pending_scans=pending, topic_items_by_class=topic_by_class,
        indicator_states=_load_indicator_states(db, current_user.id), low_score_threshold=low_score_threshold,
    )
    return AnalyticsOverviewResponse(
        total_classes=len(data["classes"]), total_students=len(students), participating_students=participating,
        confirmed_evaluations=len(confirmed), pending_scans=len(pending),
        average_pct=round(sum(pcts) / len(pcts), 1) if pcts else None,
        highest_pct=round(max(pcts), 1) if pcts else None,
        lowest_pct=round(min(pcts), 1) if pcts else None,
        completion_pct=completion_pct, low_score_threshold=low_score_threshold,
        subjects_available=data["subjects_available"],
        response_distribution=_build_response_distribution(confirmed),
        score_distribution=_build_score_distribution(pcts),
        topic_performance=_aggregate_topics(confirmed, asms_by_id, topics_by_id),
        student_summaries=rows,
        assessments=_build_assessment_cards(asms, classes_by_id, confirmed, pending),
        indicators=indicators,
        recent_activity=_build_recent_activity(confirmed, data["students_by_id"], asms_by_id, classes_by_id),
    )


def get_class_analytics(
    db: Session, class_id: str, *, current_user: User, subject: str | None = None,
    assessment_id: str | None = None, start_date: date | None = None, end_date: date | None = None,
    low_score_threshold: float = DEFAULT_LOW_SCORE_THRESHOLD,
) -> ClassAnalyticsResponse:
    cls = get_classroom_or_raise(db, class_id, current_user=current_user)
    ov = get_overview_analytics(db, current_user=current_user, class_id=class_id, subject=subject, assessment_id=assessment_id, start_date=start_date, end_date=end_date, low_score_threshold=low_score_threshold)
    summary = ClassPerformanceSummary(
        class_id=cls.id, class_name=cls.display_name, grade=cls.grade, subject=cls.subject,
        total_students=ov.total_students, participating_students=ov.participating_students,
        confirmed_evaluations=ov.confirmed_evaluations, pending_scans=ov.pending_scans,
        total_assessments=len(ov.assessments), average_pct=ov.average_pct,
        highest_pct=ov.highest_pct, lowest_pct=ov.lowest_pct, completion_pct=ov.completion_pct,
        response_distribution=ov.response_distribution, score_distribution=ov.score_distribution,
    )
    return ClassAnalyticsResponse(
        summary=summary, low_score_threshold=low_score_threshold, assessments=ov.assessments,
        student_summaries=ov.student_summaries, topic_performance=ov.topic_performance,
        indicators=ov.indicators, recent_activity=ov.recent_activity,
    )


def get_topic_analytics(
    db: Session, class_id: str, *, current_user: User, subject: str | None = None,
    start_date: date | None = None, end_date: date | None = None,
) -> list[TopicPerformanceItem]:
    data = _load_scoped_dataset(db, current_user=current_user, class_id=class_id, subject=subject, start_date=start_date, end_date=end_date)
    return _aggregate_topics(data["confirmed_scans"], data["assessments_by_id"], data["topics_by_id"])


def get_assessment_analytics(db: Session, assessment_id: str, *, current_user: User) -> AssessmentAnalyticsResponse:
    asm = get_assessment_or_raise(db, assessment_id, current_user=current_user)
    cls = get_classroom_or_raise(db, asm.class_id, current_user=current_user)
    total_students = len(list(db.scalars(select(Student.id).where(Student.class_id == cls.id)).all()))
    questions = list(db.scalars(select(AssessmentQuestion).where(AssessmentQuestion.assessment_id == asm.id).order_by(AssessmentQuestion.question_order.asc())).all())
    scans = list(db.scalars(select(OmrScan).where(OmrScan.assessment_id == asm.id)).all())
    confirmed = [s for s in scans if s.status == "confirmed"]
    pending = [s for s in scans if s.status in ("needs_review", "ready_to_confirm")]
    topics_by_id = {asm.topic_id: t} if (asm.topic_id and (t := db.get(Topic, asm.topic_id))) else {}

    pcts = [float((s.evaluation or {}).get("percentage", 0.0)) for s in confirmed]
    participating = len({s.student_id for s in confirmed})
    completion_pct = round((participating / total_students) * 100.0, 1) if total_students > 0 else 0.0

    q_stats: dict[str, dict[str, int]] = defaultdict(lambda: {"correct": 0, "incorrect": 0, "blank": 0})
    eligible_count = int((confirmed[0].evaluation or {}).get("eligible_mcq_count", 0)) if confirmed else 0
    skipped_count = int((confirmed[0].evaluation or {}).get("skipped_non_mcq_count", 0)) if confirmed else 0
    for s in confirmed:
        for qr in (s.evaluation or {}).get("question_results", []):
            oc = str(qr.get("outcome", ""))
            if oc in ("correct", "incorrect", "blank"):
                q_stats[str(qr["question_id"])][oc] += 1

    q_perf: list[QuestionPerformanceItem] = []
    for q in questions:
        st = q_stats.get(q.id)
        if not st:
            continue
        tot = st["correct"] + st["incorrect"] + st["blank"]
        if tot == 0:
            continue
        c_pct = round((st["correct"] / tot) * 100.0, 1)
        q_perf.append(QuestionPerformanceItem(
            question_id=q.id, question_order=q.question_order, skill=q.skill,
            question_text_preview=(q.question_text[:110] + "…") if len(q.question_text) > 110 else q.question_text,
            correct_option=q.correct_option, evaluated_responses=tot,
            correct_count=st["correct"], incorrect_count=st["incorrect"], blank_count=st["blank"],
            correct_pct=c_pct, incorrect_pct=round((st["incorrect"] / tot) * 100.0, 1),
            blank_pct=round((st["blank"] / tot) * 100.0, 1), frequently_missed=(tot >= 2 and c_pct < 50.0),
        ))

    return AssessmentAnalyticsResponse(
        assessment_id=asm.id, title=asm.title, subject=asm.subject, class_id=cls.id, class_name=cls.display_name,
        total_students=total_students, participating_students=participating,
        confirmed_evaluations=len(confirmed), pending_scans=len(pending),
        eligible_mcq_count=eligible_count, skipped_non_mcq_count=skipped_count,
        average_pct=round(sum(pcts) / len(pcts), 1) if pcts else None,
        highest_pct=round(max(pcts), 1) if pcts else None,
        lowest_pct=round(min(pcts), 1) if pcts else None,
        completion_pct=completion_pct,
        response_distribution=_build_response_distribution(confirmed),
        score_distribution=_build_score_distribution(pcts),
        question_performance=q_perf,
        topic_performance=_aggregate_topics(confirmed, {asm.id: asm}, topics_by_id),
    )


def get_student_progress(
    db: Session, student_id: str, *, current_user: User, subject: str | None = None,
    start_date: date | None = None, end_date: date | None = None,
    low_score_threshold: float = DEFAULT_LOW_SCORE_THRESHOLD,
) -> StudentProgressResponse:
    stu = get_student_or_raise(db, student_id, current_user=current_user)
    cls = get_classroom_or_raise(db, stu.class_id, current_user=current_user)
    start_dt, end_dt = _validate_date_range(start_date, end_date)
    scans = list(db.scalars(select(OmrScan).where(OmrScan.student_id == stu.id)).all())
    asm_ids = list({s.assessment_id for s in scans})
    asms = list(db.scalars(select(Assessment).where(Assessment.id.in_(asm_ids))).all()) if asm_ids else []
    asms_by_id = {a.id: a for a in asms}
    topic_ids = {a.topic_id for a in asms if a.topic_id}
    topics_by_id = {t.id: t for t in db.scalars(select(Topic).where(Topic.id.in_(topic_ids))).all()} if topic_ids else {}
    min_dt = datetime.min.replace(tzinfo=timezone.utc)

    confirmed = sorted(
        [s for s in scans if s.status == "confirmed" and (not subject or (asms_by_id.get(s.assessment_id) and asms_by_id[s.assessment_id].subject == subject)) and _in_date_range(s.confirmed_at or s.updated_at, start_dt, end_dt)],
        key=lambda s: _ensure_utc(s.confirmed_at or s.updated_at) or min_dt,
    )
    pending = [s for s in scans if s.status in ("needs_review", "ready_to_confirm") and (not subject or (asms_by_id.get(s.assessment_id) and asms_by_id[s.assessment_id].subject == subject)) and _in_date_range(s.created_at, start_dt, end_dt)]

    pcts = [float((s.evaluation or {}).get("percentage", 0.0)) for s in confirmed]
    history: list[StudentAssessmentHistoryItem] = []
    for s in confirmed:
        asm = asms_by_id.get(s.assessment_id)
        if not asm:
            continue
        ev = s.evaluation or {}
        t_obj = topics_by_id.get(asm.topic_id) if asm.topic_id else None
        history.append(StudentAssessmentHistoryItem(
            scan_id=s.id, assessment_id=asm.id, assessment_title=asm.title, subject=asm.subject,
            topic_label=t_obj.name if t_obj else asm.topic,
            total_marks=int(ev.get("total_marks", 0)), max_marks=int(ev.get("max_marks", 0)),
            percentage=float(ev.get("percentage", 0.0)),
            correct_count=int(ev.get("correct_count", 0)), incorrect_count=int(ev.get("incorrect_count", 0)),
            blank_count=int(ev.get("blank_count", 0)), skipped_non_mcq_count=int(ev.get("skipped_non_mcq_count", 0)),
            confirmed_at=s.confirmed_at or s.updated_at, comparable_group=f"{cls.grade} • {asm.subject}",
        ))

    topics = _aggregate_topics(confirmed, asms_by_id, topics_by_id)
    strengths = [t for t in topics if t.sufficient_sample and (t.accuracy_pct or 0) >= 75.0]
    needs_practice = [t for t in topics if t.sufficient_sample and (t.accuracy_pct or 0) < 60.0]
    _, indicators = _build_student_rows_and_indicators(
        students=[stu], classes_by_id={cls.id: cls}, assessments_by_id=asms_by_id,
        confirmed_scans=confirmed, pending_scans=pending, topic_items_by_class={},
        indicator_states=_load_indicator_states(db, current_user.id), low_score_threshold=low_score_threshold,
    )
    sample_note = (
        "Progress observations use confirmed MCQ evaluations only. Multiple assessments are recommended before drawing firm conclusions."
        if len(confirmed) >= 2
        else ("Only 1 confirmed evaluation is available so far. Treat this as an initial snapshot rather than a trend." if len(confirmed) == 1 else "No confirmed OMR evaluations are available for this student yet.")
    )
    return StudentProgressResponse(
        student_id=stu.id, student_name=stu.name, roll_number=stu.roll_number,
        class_id=cls.id, class_name=cls.display_name, grade=cls.grade,
        confirmed_assessments=len(confirmed), pending_scans=len(pending),
        average_pct=round(sum(pcts) / len(pcts), 1) if pcts else None,
        highest_pct=round(max(pcts), 1) if pcts else None,
        lowest_pct=round(min(pcts), 1) if pcts else None,
        response_distribution=_build_response_distribution(confirmed),
        history=history, topic_performance=topics, strengths=strengths,
        needs_practice=needs_practice, indicators=indicators, sample_note=sample_note,
    )


def set_indicator_state(
    db: Session, indicator_key: str, payload: IndicatorStateRequest, *, current_user: User,
) -> IndicatorStateResponse:
    cleaned = indicator_key.strip()
    if not cleaned or len(cleaned) > 200:
        raise ValidationAppError("Invalid indicator key.")
    existing = db.scalar(select(AnalyticsIndicatorState).where(AnalyticsIndicatorState.user_id == current_user.id, AnalyticsIndicatorState.indicator_key == cleaned))
    if existing:
        existing.status = payload.status
        existing.notes = (payload.notes or "").strip() or None
        record = existing
    else:
        record = AnalyticsIndicatorState(user_id=current_user.id, indicator_key=cleaned, status=payload.status, notes=(payload.notes or "").strip() or None)
        db.add(record)
    db.commit()
    db.refresh(record)
    return IndicatorStateResponse(indicator_key=record.indicator_key, status=record.status, notes=record.notes, updated_at=record.updated_at)  # type: ignore[arg-type]
