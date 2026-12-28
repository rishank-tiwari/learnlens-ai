"""Deterministic, explainable recommendation engine built directly on confirmed analytics.

Reuses analytics_service.get_overview_analytics() so zero score calculations are duplicated.
Never uses external LLMs, never fabricates evidence, and never labels students negatively.
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ValidationAppError
from app.models.teaching_plan import RecommendationState
from app.models.user import User
from app.schemas.teaching_plan import (
    RecommendationItem,
    RecommendationsResponse,
    RecommendationStateRequest,
)
from app.services.analytics_service import (
    DEFAULT_LOW_SCORE_THRESHOLD,
    MIN_TOPIC_SAMPLE,
    get_overview_analytics,
)


def _load_rec_states(db: Session, user_id: str) -> dict[str, RecommendationState]:
    rows = db.scalars(
        select(RecommendationState).where(RecommendationState.user_id == user_id)
    ).all()
    return {r.recommendation_key: r for r in rows}


def generate_recommendations(
    db: Session,
    *,
    current_user: User,
    class_id: str | None = None,
    subject: str | None = None,
    low_score_threshold: float = DEFAULT_LOW_SCORE_THRESHOLD,
) -> RecommendationsResponse:
    """Derive prioritized, evidence-backed teaching recommendations from confirmed OMR data."""
    ov = get_overview_analytics(
        db,
        current_user=current_user,
        class_id=class_id,
        subject=subject,
        low_score_threshold=low_score_threshold,
    )
    states = _load_rec_states(db, current_user.id)
    recs: list[RecommendationItem] = []

    if ov.confirmed_evaluations == 0:
        note = (
            "No confirmed OMR evaluations are available yet. Scan and confirm completed worksheets before expecting data-backed recommendations."
            if ov.pending_scans == 0
            else f"{ov.pending_scans} unconfirmed scan(s) are excluded. Confirm pending reviews on Scan Answers to generate recommendations."
        )
        return RecommendationsResponse(
            recommendations=[],
            confirmed_evaluations_used=0,
            pending_scans_excluded=ov.pending_scans,
            insufficient_data_note=note,
        )

    # Determine primary class/subject context for class-wide topic recommendations
    default_class_id = class_id or (ov.assessments[0].class_id if ov.assessments else "")
    default_class_name = (
        next((a.class_name for a in ov.assessments if a.class_id == default_class_id), None)
        or (ov.student_summaries[0].class_name if ov.student_summaries else "Classroom")
    )
    default_subject = subject or (ov.assessments[0].subject if ov.assessments else "General")

    def _add(item: RecommendationItem) -> None:
        st = states.get(item.recommendation_key)
        if st:
            item.status = st.status  # type: ignore[assignment]
            item.linked_plan_id = st.linked_plan_id
        recs.append(item)

    # 1. Topic-level rules (using exact analytics_service topic aggregation!)
    for t in ov.topic_performance:
        safe_topic = t.topic_name.lower().replace(" ", "_")[:60]
        acc = t.accuracy_pct if t.accuracy_pct is not None else 0.0
        if not t.sufficient_sample:
            _add(
                RecommendationItem(
                    recommendation_key=f"further_assessment:{default_class_id}:{safe_topic}",
                    category="further_assessment",
                    title=f"Collect more responses on {t.topic_name}",
                    reason=f"Only {t.evaluated_responses} evaluated MCQ response(s) are available (minimum {MIN_TOPIC_SAMPLE} needed for a reliable topic recommendation).",
                    evidence=f"{t.correct_count} correct, {t.incorrect_count} incorrect, {t.blank_count} blank across {t.evaluated_responses} response(s).",
                    relevant_students=[],
                    class_id=default_class_id,
                    class_name=default_class_name,
                    subject=default_subject,
                    chapter_name=None,
                    topic_name=t.topic_name,
                    syllabus_verified=t.syllabus_verified,
                    suggested_action="Give one short follow-up practice check before changing your lesson plan.",
                    priority="info",
                    confidence="insufficient_data",
                    sample_count=t.evaluated_responses,
                )
            )
        elif acc < 50.0:
            _add(
                RecommendationItem(
                    recommendation_key=f"topic_revision:{default_class_id}:{safe_topic}",
                    category="topic_revision",
                    title=f"Revise core concepts in {t.topic_name}",
                    reason=f"Class MCQ accuracy is {acc:.1f}% across {t.evaluated_responses} evaluated responses (below 50% threshold).",
                    evidence=f"{t.correct_count} correct, {t.incorrect_count} incorrect, {t.blank_count} blank across {t.evaluated_responses} confirmed responses.",
                    relevant_students=[
                        f"{s.student_name} (Roll {s.roll_number})"
                        for s in ov.student_summaries
                        if s.average_pct is not None and s.average_pct < 60.0
                    ][:12],
                    class_id=default_class_id,
                    class_name=default_class_name,
                    subject=default_subject,
                    chapter_name=None,
                    topic_name=t.topic_name,
                    syllabus_verified=t.syllabus_verified,
                    suggested_action="Schedule a 30–40 minute structured re-teaching lesson with visual examples and guided checks.",
                    priority="high",
                    confidence="high" if t.evaluated_responses >= 10 else "medium",
                    sample_count=t.evaluated_responses,
                )
            )
        elif acc < 70.0:
            _add(
                RecommendationItem(
                    recommendation_key=f"guided_practice:{default_class_id}:{safe_topic}",
                    category="guided_practice",
                    title=f"Add guided practice for {t.topic_name}",
                    reason=f"Class MCQ accuracy is {acc:.1f}% across {t.evaluated_responses} evaluated responses (50%–70% developing band).",
                    evidence=f"{t.correct_count} correct, {t.incorrect_count} incorrect, {t.blank_count} blank across {t.evaluated_responses} confirmed responses.",
                    relevant_students=[
                        f"{s.student_name} (Roll {s.roll_number})"
                        for s in ov.student_summaries
                        if s.average_pct is not None and s.average_pct < 75.0
                    ][:12],
                    class_id=default_class_id,
                    class_name=default_class_name,
                    subject=default_subject,
                    chapter_name=None,
                    topic_name=t.topic_name,
                    syllabus_verified=t.syllabus_verified,
                    suggested_action="Run a 20–30 minute guided practice session with worked examples and a short exit check.",
                    priority="medium",
                    confidence="high" if t.evaluated_responses >= 10 else "medium",
                    sample_count=t.evaluated_responses,
                )
            )

    # 2. Small-group revision activity when >=2 students score below 60% in a class
    low_by_class: dict[str, list[str]] = {}
    class_names: dict[str, str] = {}
    for s in ov.student_summaries:
        if s.confirmed_assessments >= 1 and s.average_pct is not None and s.average_pct < 60.0:
            low_by_class.setdefault(s.class_id, []).append(f"{s.student_name} (Roll {s.roll_number})")
            class_names[s.class_id] = s.class_name
    for cid, stu_labels in low_by_class.items():
        if len(stu_labels) >= 2:
            top_gap_topic = (
                ov.topic_performance[0].topic_name if ov.topic_performance else default_subject
            )
            _add(
                RecommendationItem(
                    recommendation_key=f"small_group:{cid}:{top_gap_topic.lower().replace(' ', '_')[:40]}",
                    category="small_group_activity",
                    title=f"Small-group revision session ({len(stu_labels)} students)",
                    reason=f"{len(stu_labels)} students in {class_names[cid]} currently average below 60% across confirmed evaluations.",
                    evidence=f"Students in group: {', '.join(stu_labels[:6])}{'...' if len(stu_labels) > 6 else ''}.",
                    relevant_students=stu_labels[:12],
                    class_id=cid,
                    class_name=class_names[cid],
                    subject=default_subject,
                    chapter_name=None,
                    topic_name=top_gap_topic,
                    syllabus_verified=bool(ov.topic_performance and ov.topic_performance[0].syllabus_verified),
                    suggested_action="Pair a short collaborative station activity with targeted step-by-step practice questions.",
                    priority="medium",
                    confidence="medium",
                    sample_count=len(stu_labels),
                )
            )

    # 3. Student-level rules (individual support, foundational revision, difficulty adjustment)
    for s in ov.student_summaries:
        if s.confirmed_assessments >= 2 and s.average_pct is not None and s.average_pct < low_score_threshold:
            _add(
                RecommendationItem(
                    recommendation_key=f"individual_support:{s.student_id}",
                    category="individual_support",
                    title=f"Individual check-in for {s.student_name}",
                    reason=f"Average score across {s.confirmed_assessments} confirmed evaluations is {s.average_pct:.1f}% (below {low_score_threshold:.0f}% rule).",
                    evidence=f"{s.correct_count} correct, {s.incorrect_count} incorrect, {s.blank_count} blank across {s.confirmed_assessments} assessment(s).",
                    relevant_students=[f"{s.student_name} (Roll {s.roll_number})"],
                    class_id=s.class_id,
                    class_name=s.class_name,
                    subject=default_subject,
                    chapter_name=None,
                    topic_name=(ov.topic_performance[0].topic_name if ov.topic_performance else default_subject),
                    syllabus_verified=bool(ov.topic_performance and ov.topic_performance[0].syllabus_verified),
                    suggested_action="Plan a supportive 1-on-1 review using concrete, step-by-step examples at an approachable difficulty.",
                    priority="high",
                    confidence="high" if s.confirmed_assessments >= 3 else "medium",
                    sample_count=s.confirmed_assessments,
                )
            )
        if s.comparable_delta and s.delta_pct is not None and s.delta_pct <= -15.0:
            _add(
                RecommendationItem(
                    recommendation_key=f"foundational_revision:{s.student_id}",
                    category="foundational_revision",
                    title=f"Revisit foundational steps with {s.student_name}",
                    reason=f"Latest comparable score declined by {abs(s.delta_pct):.1f} percentage points ({s.previous_pct:.1f}% → {s.latest_pct:.1f}%).",
                    evidence=f"Compared consecutive confirmed assessments in the same class and subject ({s.confirmed_assessments} total).",
                    relevant_students=[f"{s.student_name} (Roll {s.roll_number})"],
                    class_id=s.class_id,
                    class_name=s.class_name,
                    subject=default_subject,
                    chapter_name=None,
                    topic_name=(ov.topic_performance[0].topic_name if ov.topic_performance else default_subject),
                    syllabus_verified=bool(ov.topic_performance and ov.topic_performance[0].syllabus_verified),
                    suggested_action="Check prerequisite concepts from the prior lesson before moving forward.",
                    priority="medium",
                    confidence="medium",
                    sample_count=s.confirmed_assessments,
                )
            )
        if (
            s.comparable_delta
            and s.delta_pct is not None
            and s.delta_pct >= 10.0
            and s.latest_pct is not None
            and s.latest_pct >= 80.0
        ):
            _add(
                RecommendationItem(
                    recommendation_key=f"difficulty_adjustment:{s.student_id}",
                    category="difficulty_adjustment",
                    title=f"Offer stretch practice to {s.student_name}",
                    reason=f"Score improved by +{s.delta_pct:.1f} percentage points to {s.latest_pct:.1f}% on comparable assessments.",
                    evidence=f"Previous comparable score: {s.previous_pct:.1f}% → Latest score: {s.latest_pct:.1f}%.",
                    relevant_students=[f"{s.student_name} (Roll {s.roll_number})"],
                    class_id=s.class_id,
                    class_name=s.class_name,
                    subject=default_subject,
                    chapter_name=None,
                    topic_name=(ov.topic_performance[-1].topic_name if ov.topic_performance else default_subject),
                    syllabus_verified=bool(ov.topic_performance and ov.topic_performance[-1].syllabus_verified),
                    suggested_action="Gradually introduce balanced or challenging application problems to keep engagement high.",
                    priority="low",
                    confidence="medium",
                    sample_count=s.confirmed_assessments,
                )
            )

    priority_rank = {"high": 0, "medium": 1, "low": 2, "info": 3}
    recs.sort(key=lambda r: (priority_rank.get(r.priority, 4), -r.sample_count, r.title))

    insufficient_note = (
        "Some topics have fewer than 5 evaluated responses and are marked as insufficient data."
        if any(r.confidence == "insufficient_data" for r in recs)
        else None
    )
    return RecommendationsResponse(
        recommendations=recs,
        confirmed_evaluations_used=ov.confirmed_evaluations,
        pending_scans_excluded=ov.pending_scans,
        insufficient_data_note=insufficient_note,
    )


def update_recommendation_state(
    db: Session,
    recommendation_key: str,
    payload: RecommendationStateRequest,
    *,
    current_user: User,
    linked_plan_id: str | None = None,
) -> RecommendationState:
    cleaned = recommendation_key.strip()
    if not cleaned or len(cleaned) > 220:
        raise ValidationAppError("Invalid recommendation key.")
    existing = db.scalar(
        select(RecommendationState).where(
            RecommendationState.user_id == current_user.id,
            RecommendationState.recommendation_key == cleaned,
        )
    )
    if existing:
        existing.status = payload.status
        if linked_plan_id is not None:
            existing.linked_plan_id = linked_plan_id
        record = existing
    else:
        record = RecommendationState(
            user_id=current_user.id,
            recommendation_key=cleaned,
            status=payload.status,
            linked_plan_id=linked_plan_id,
        )
        db.add(record)
    db.commit()
    db.refresh(record)
    return record
