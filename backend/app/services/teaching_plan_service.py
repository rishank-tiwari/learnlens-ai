"""Structured teaching plan generator, CRUD persistence, and local question-engine integration.

Supports English (en), Hindi (hi), and Gujarati (gu) plans without external LLMs.
Reuses question_service.generate_questions_for_assessment() and its validator directly.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import NotFoundError, ValidationAppError
from app.models.assessment import Assessment
from app.models.assessment_question import AssessmentQuestion
from app.models.classroom import Classroom
from app.models.curriculum import Chapter, Topic
from app.models.teaching_plan import RecommendationState, TeachingPlan, TeachingPlanItem
from app.models.user import User
from app.schemas.question import GenerateQuestionsRequest
from app.schemas.teaching_plan import (
    GeneratePlanWorksheetRequest,
    GeneratePlanWorksheetResponse,
    TeachingPlanCreate,
    TeachingPlanItemSchema,
    TeachingPlanResponse,
    TeachingPlanUpdate,
)
from app.services.classroom_service import assert_classroom_access, get_classroom_or_raise
from app.services.question_service import generate_questions_for_assessment


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


def _build_localized_plan_content(
    *,
    lang: str,
    grade: str,
    subject: str,
    topic_name: str,
    chapter_name: str | None,
    mode: str,
    difficulty: str,
    duration_minutes: int,
    question_count: int,
    learning_gap: str,
    syllabus_verified: bool,
) -> tuple[str, dict[str, Any], list[dict[str, Any]]]:
    """Build all 14 required teaching-plan sections and timed steps in EN / HI / GU."""
    ch_label = chapter_name or topic_name
    warmup_m = max(3, int(round(duration_minutes * 0.12)))
    explain_m = max(5, int(round(duration_minutes * 0.28)))
    activity_m = max(5, int(round(duration_minutes * 0.25)))
    guided_m = max(5, int(round(duration_minutes * 0.20)))
    close_m = max(2, duration_minutes - (warmup_m + explain_m + activity_m + guided_m))

    ver_note_en = (
        "Aligned to verified official curriculum records."
        if syllabus_verified
        else "Draft / unverified curriculum mapping — teacher should verify alignment with textbook."
    )
    ver_note_hi = (
        "सत्यापित आधिकारिक पाठ्यक्रम से संबद्ध।"
        if syllabus_verified
        else "प्रारूप / असत्यापित पाठ्यक्रम — कृपया पाठ्यपुस्तक से मिलान करें।"
    )
    ver_note_gu = (
        "ચકાસાયેલ સત્તાવાર અભ્યાસક્રમ સાથે જોડાયેલ છે."
        if syllabus_verified
        else "ડ્રાફ્ટ / અચકાસાયેલ અભ્યાસક્રમ — કૃપા કરીને પાઠ્યપુસ્તક સાથે ચકાસો."
    )

    if lang == "hi":
        title = f"{topic_name} — शिक्षण योजना ({grade})"
        sections = {
            "learning_objective": f"विद्यार्थी {topic_name} की मूल अवधारणा को समझेंगे और {question_count} अभ्यास प्रश्न हल करेंगे।",
            "identified_learning_gap": learning_gap or f"{topic_name} के मूल चरणों में अतिरिक्त मार्गदर्शन की आवश्यकता है।",
            "prior_knowledge": f"{grade} {subject} से संबंधित पिछले अध्याय ({ch_label}) की बुनियादी समझ।",
            "teaching_explanation": f"सरल उदाहरणों, चित्रों और चरण-दर-चरण हल की सहायता से {topic_name} समझाएं। सामान्य भ्रांतियों को बोर्ड पर स्पष्ट करें।",
            "classroom_activity": (
                "व्यक्तिगत अभ्यास: विद्यार्थी अपनी कॉपी में उदाहरण हल करें और शिक्षक प्रत्येक की जांच करें।"
                if mode == "individual"
                else "समूह गतिविधि: 3–4 विद्यार्थियों के समूह में कार्ड या उदाहरण हल करवाएं और कक्षा में साझा करें।"
            ),
            "guided_practice": f"शिक्षक के साथ मिलकर 2–3 सरल प्रश्न ({difficulty}) हल करें और हर चरण का कारण पूछें।",
            "independent_practice": f"विद्यार्थी बिना सहायता के {question_count} अभ्यास प्रश्न (मुद्रित वर्कशीट द्वारा) हल करेंगे।",
            "assessment_questions_note": f"{question_count} {difficulty} स्तर के सत्यापित प्रश्न जनरेटर से बनाए जा सकते हैं।",
            "expected_outcome": f"विद्यार्थी आत्मविश्वास के साथ {topic_name} के प्रश्नों का सही उत्तर दे सकेंगे।",
            "follow_up_activity": "अगली कक्षा में एक छोटा पुनः जांच प्रश्न-पत्र दें और कठिनाइयों की समीक्षा करें।",
            "curriculum_verification_note": ver_note_hi,
        }
        steps = [
            {"step_order": 1, "phase": "warmup", "title": "पूर्व ज्ञान जांच", "description": f"{topic_name} से जुड़े 2 सरल मौखिक प्रश्न पूछें।", "minutes": warmup_m},
            {"step_order": 2, "phase": "explanation", "title": "अवधारणा व्याख्या", "description": sections["teaching_explanation"], "minutes": explain_m},
            {"step_order": 3, "phase": "warmup", "title": "कक्षा गतिविधि", "description": sections["classroom_activity"], "minutes": activity_m},
            {"step_order": 4, "phase": "guided_practice", "title": "मार्गदर्शित अभ्यास", "description": sections["guided_practice"], "minutes": guided_m},
            {"step_order": 5, "phase": "follow_up", "title": "स्वतंत्र अभ्यास एवं निष्कर्ष", "description": sections["independent_practice"], "minutes": close_m},
        ]
        return title, sections, steps

    if lang == "gu":
        title = f"{topic_name} — શિક્ષણ યોજના ({grade})"
        sections = {
            "learning_objective": f"વિદ્યાર્થીઓ {topic_name} ના મૂળભૂત ખ્યાલો સમજશે અને {question_count} મહાવરા પ્રશ્નો ઉકેલશે.",
            "identified_learning_gap": learning_gap or f"{topic_name} ના પાયાના પગલાંમાં વધુ માર્ગદર્શનની જરૂર છે.",
            "prior_knowledge": f"{grade} {subject} ના અગાઉના પ્રકરણ ({ch_label}) ની પ્રાથમિક સમજ.",
            "teaching_explanation": f"સરળ ઉદાહરણો, આકૃતિઓ અને પગલાંવાર ઉકેલ દ્વારા {topic_name} સમજાવો. સામાન્ય ભૂલો બોર્ડ પર સ્પષ્ટ કરો.",
            "classroom_activity": (
                "વ્યક્તિગત પ્રવૃત્તિ: વિદ્યાર્થીઓ પોતાની નોટબુકમાં ઉદાહરણો ઉકેલે અને શિક્ષક માર્ગદર્શન આપે."
                if mode == "individual"
                else "જૂથ પ્રવૃત્તિ: 3–4 વિદ્યાર્થીઓના જૂથમાં પ્રશ્નો ઉકેલો અને વર્ગમાં રજૂ કરો."
            ),
            "guided_practice": f"શિક્ષક સાથે મળીને 2–3 સરળ પ્રશ્નો ({difficulty}) ઉકેલો અને દરેક પગલું સમજાવો.",
            "independent_practice": f"વિદ્યાર્થીઓ સ્વતંત્ર રીતે {question_count} મહાવરા પ્રશ્નો (પ્રિન્ટેડ વર્કશીટ પર) ઉકેલશે.",
            "assessment_questions_note": f"{question_count} {difficulty} સ્તરના પ્રશ્નો સ્થાનિક જનરેટરથી બનાવી શકાય છે.",
            "expected_outcome": f"વિદ્યાર્થીઓ આત્મવિશ્વાસપૂર્વક {topic_name} ના પ્રશ્નોના સાચા જવાબ આપી શકશે.",
            "follow_up_activity": "આવતા વર્ગમાં ટૂંકી ફરીથી ચકાસણી વર્કશીટ આપો અને પ્રગતિ જુઓ.",
            "curriculum_verification_note": ver_note_gu,
        }
        steps = [
            {"step_order": 1, "phase": "warmup", "title": "પૂર્વ જ્ઞાન ચકાસણી", "description": f"{topic_name} આધારિત 2 સરળ મૌખિક પ્રશ્નો પૂછો.", "minutes": warmup_m},
            {"step_order": 2, "phase": "explanation", "title": "ખ્યાલ સમજૂતી", "description": sections["teaching_explanation"], "minutes": explain_m},
            {"step_order": 3, "phase": "warmup", "title": "વર્ગ પ્રવૃત્તિ", "description": sections["classroom_activity"], "minutes": activity_m},
            {"step_order": 4, "phase": "guided_practice", "title": "માર્ગદર્શિત મહાવરો", "description": sections["guided_practice"], "minutes": guided_m},
            {"step_order": 5, "phase": "follow_up", "title": "સ્વતંત્ર મહાવરો અને સમાપન", "description": sections["independent_practice"], "minutes": close_m},
        ]
        return title, sections, steps

    title = f"{topic_name} — Revision Teaching Plan ({grade})"
    sections = {
        "learning_objective": f"Students will understand core concepts of {topic_name} and solve {question_count} practice questions accurately.",
        "identified_learning_gap": learning_gap or f"Additional structured practice requested for {topic_name}.",
        "prior_knowledge": f"Foundational skills from {grade} {subject} ({ch_label}) preceding {topic_name}.",
        "teaching_explanation": f"Break down {topic_name} step-by-step using visual representations and worked examples. Address the most common misconception explicitly.",
        "classroom_activity": (
            "Individual station: Student works through scaffolded examples step-by-step with quick teacher check-ins."
            if mode == "individual"
            else "Small-group activity: Groups of 3–4 students solve one example card each and explain their reasoning to peers."
        ),
        "guided_practice": f"Solve 2–3 {difficulty.replace('_', ' ')} examples together on the board, asking students why each step works.",
        "independent_practice": f"Students complete {question_count} printed practice questions independently without hints.",
        "assessment_questions_note": f"Generate {question_count} {difficulty.replace('_', ' ')} questions via the local Python question engine and validate before printing.",
        "expected_outcome": f"Students demonstrate clearer conceptual reasoning on {topic_name} and are ready for a follow-up check.",
        "follow_up_activity": "Assign a brief follow-up OMR check in the next lesson and review remaining errors with the group.",
        "curriculum_verification_note": ver_note_en,
    }
    steps = [
        {"step_order": 1, "phase": "warmup", "title": "Warm-up & Prior Knowledge Check", "description": f"Ask 2 quick oral questions linking prior work to {topic_name}.", "minutes": warmup_m},
        {"step_order": 2, "phase": "explanation", "title": "Concept Explanation", "description": sections["teaching_explanation"], "minutes": explain_m},
        {"step_order": 3, "phase": "warmup", "title": "Classroom Activity", "description": sections["classroom_activity"], "minutes": activity_m},
        {"step_order": 4, "phase": "guided_practice", "title": "Guided Practice", "description": sections["guided_practice"], "minutes": guided_m},
        {"step_order": 5, "phase": "independent_practice", "title": "Independent Practice & Wrap-up", "description": sections["independent_practice"], "minutes": close_m},
    ]
    return title, sections, steps


def _to_response(db: Session, plan: TeachingPlan, classroom: Classroom) -> TeachingPlanResponse:
    linked_q_count = 0
    if plan.assessment_id:
        linked_q_count = int(
            db.scalar(
                select(func.count(AssessmentQuestion.id)).where(
                    AssessmentQuestion.assessment_id == plan.assessment_id
                )
            )
            or 0
        )
    return TeachingPlanResponse(
        id=plan.id,
        class_id=plan.class_id,
        class_name=classroom.display_name,
        assessment_id=plan.assessment_id,
        chapter_id=plan.chapter_id,
        topic_id=plan.topic_id,
        recommendation_key=plan.recommendation_key,
        title=plan.title,
        subject=plan.subject,
        grade=plan.grade,
        chapter_name=plan.chapter_name,
        topic_name=plan.topic_name,
        language=plan.language,  # type: ignore[arg-type]
        mode=plan.mode,  # type: ignore[arg-type]
        difficulty=plan.difficulty,  # type: ignore[arg-type]
        duration_minutes=plan.duration_minutes,
        practice_question_count=plan.practice_question_count,
        syllabus_verified=plan.syllabus_verified,
        status=plan.status,  # type: ignore[arg-type]
        sections=plan.sections or {},
        items=[
            TeachingPlanItemSchema(
                id=it.id,
                step_order=it.step_order,
                phase=it.phase,
                title=it.title,
                description=it.description,
                minutes=it.minutes,
                is_completed=it.is_completed,
            )
            for it in plan.items
        ],
        teacher_notes=plan.teacher_notes,
        linked_question_count=linked_q_count,
        acknowledged_at=plan.acknowledged_at,
        completed_at=plan.completed_at,
        created_at=plan.created_at,
        updated_at=plan.updated_at,
    )


def get_owned_plan(
    db: Session,
    plan_id: str,
    *,
    current_user: User,
) -> tuple[TeachingPlan, Classroom]:
    row = db.execute(
        select(TeachingPlan, Classroom)
        .join(Classroom, TeachingPlan.class_id == Classroom.id)
        .where(TeachingPlan.id == plan_id)
    ).first()
    if not row:
        raise NotFoundError("We could not find that teaching plan.")
    plan, cls = row
    assert_classroom_access(cls, current_user)
    return plan, cls


def create_teaching_plan(
    db: Session,
    payload: TeachingPlanCreate,
    *,
    current_user: User,
) -> TeachingPlanResponse:
    cls = get_classroom_or_raise(db, payload.class_id, current_user=current_user)
    subject = (payload.subject or cls.subject).strip()
    chapter_name = (payload.chapter_name or "").strip() or None
    topic_name = payload.topic_name.strip()

    # Check genuine verification status when curriculum IDs are supplied
    syllabus_verified = False
    chapter_obj = db.get(Chapter, payload.chapter_id) if payload.chapter_id else None
    topic_obj = db.get(Topic, payload.topic_id) if payload.topic_id else None
    if chapter_obj and not chapter_name:
        chapter_name = chapter_obj.name
    if topic_obj:
        topic_name = topic_obj.name
        if chapter_obj and chapter_obj.verification_status == "VERIFIED" and topic_obj.verification_status == "VERIFIED":
            syllabus_verified = True

    default_title, sections, steps = _build_localized_plan_content(
        lang=payload.language,
        grade=cls.grade,
        subject=subject,
        topic_name=topic_name,
        chapter_name=chapter_name,
        mode=payload.mode,
        difficulty=payload.difficulty,
        duration_minutes=payload.duration_minutes,
        question_count=payload.practice_question_count,
        learning_gap=(payload.learning_gap_override or "").strip(),
        syllabus_verified=syllabus_verified,
    )

    plan = TeachingPlan(
        owner_user_id=current_user.id,
        class_id=cls.id,
        chapter_id=chapter_obj.id if chapter_obj else None,
        topic_id=topic_obj.id if topic_obj else None,
        recommendation_key=payload.recommendation_key,
        title=(payload.title or "").strip() or default_title,
        subject=subject,
        grade=cls.grade,
        chapter_name=chapter_name,
        topic_name=topic_name,
        language=payload.language,
        mode=payload.mode,
        difficulty=payload.difficulty,
        duration_minutes=payload.duration_minutes,
        practice_question_count=payload.practice_question_count,
        syllabus_verified=syllabus_verified,
        status="draft",
        sections=sections,
        teacher_notes=(payload.teacher_notes or "").strip() or None,
    )
    for st in steps:
        plan.items.append(TeachingPlanItem(**st))

    db.add(plan)
    db.flush()

    if payload.recommendation_key:
        rec_state = db.scalar(
            select(RecommendationState).where(
                RecommendationState.user_id == current_user.id,
                RecommendationState.recommendation_key == payload.recommendation_key,
            )
        )
        if rec_state:
            rec_state.status = "planned"
            rec_state.linked_plan_id = plan.id
        else:
            db.add(
                RecommendationState(
                    user_id=current_user.id,
                    recommendation_key=payload.recommendation_key,
                    status="planned",
                    linked_plan_id=plan.id,
                )
            )

    db.commit()
    db.refresh(plan)
    return _to_response(db, plan, cls)


def list_teaching_plans(
    db: Session,
    *,
    current_user: User,
    class_id: str | None = None,
    status: str | None = None,
) -> list[TeachingPlanResponse]:
    stmt = (
        select(TeachingPlan, Classroom)
        .join(Classroom, TeachingPlan.class_id == Classroom.id)
    )
    if current_user.role != "ADMIN":
        stmt = stmt.where(Classroom.owner_user_id == current_user.id)
    if class_id and class_id != "all":
        get_classroom_or_raise(db, class_id, current_user=current_user)
        stmt = stmt.where(TeachingPlan.class_id == class_id)
    if status and status != "all":
        stmt = stmt.where(TeachingPlan.status == status)
    stmt = stmt.order_by(TeachingPlan.updated_at.desc()).limit(100)
    rows = db.execute(stmt).all()
    return [_to_response(db, plan, cls) for plan, cls in rows]


def update_teaching_plan(
    db: Session,
    plan_id: str,
    payload: TeachingPlanUpdate,
    *,
    current_user: User,
) -> TeachingPlanResponse:
    plan, cls = get_owned_plan(db, plan_id, current_user=current_user)
    if payload.title is not None:
        plan.title = payload.title.strip()
    if payload.difficulty is not None:
        plan.difficulty = payload.difficulty
    if payload.duration_minutes is not None:
        plan.duration_minutes = payload.duration_minutes
    if payload.practice_question_count is not None:
        plan.practice_question_count = payload.practice_question_count
    if payload.sections is not None:
        merged = dict(plan.sections or {})
        merged.update(payload.sections)
        plan.sections = merged
    if payload.teacher_notes is not None:
        plan.teacher_notes = payload.teacher_notes.strip() or None
    if payload.status is not None:
        plan.status = payload.status
        if payload.status == "acknowledged" and plan.acknowledged_at is None:
            plan.acknowledged_at = _utc_now()
        elif payload.status == "completed" and plan.completed_at is None:
            plan.completed_at = _utc_now()
    if payload.items is not None:
        plan.items.clear()
        db.flush()
        for it in payload.items:
            plan.items.append(
                TeachingPlanItem(
                    step_order=it.step_order,
                    phase=it.phase,
                    title=it.title.strip(),
                    description=it.description.strip(),
                    minutes=it.minutes,
                    is_completed=it.is_completed,
                )
            )
    db.commit()
    db.refresh(plan)
    return _to_response(db, plan, cls)


def generate_practice_worksheet_for_plan(
    db: Session,
    plan_id: str,
    payload: GeneratePlanWorksheetRequest,
    settings: Settings,
    *,
    current_user: User,
) -> GeneratePlanWorksheetResponse:
    """Create/reuse a linked practice Assessment and run the real local Python question engine + validator."""
    plan, cls = get_owned_plan(db, plan_id, current_user=current_user)
    difficulty = payload.difficulty or plan.difficulty
    q_count = payload.question_count or plan.practice_question_count

    if plan.assessment_id:
        asm = db.get(Assessment, plan.assessment_id)
        if not asm:
            plan.assessment_id = None
    else:
        asm = None

    if asm is None:
        asm = Assessment(
            class_id=cls.id,
            title=f"Practice Worksheet — {plan.topic_name}",
            subject=plan.subject,
            topic=plan.topic_name,
            selected_skills=[plan.topic_name],
            difficulty=difficulty,
            question_count=q_count,
            format="multiple_choice",
            chapter_id=plan.chapter_id,
            topic_id=plan.topic_id,
            question_types=payload.question_types or ["mcq_single"],
            status="draft_blueprint",
        )
        db.add(asm)
        db.flush()
        plan.assessment_id = asm.id
        db.commit()
        db.refresh(asm)
    else:
        asm.difficulty = difficulty
        asm.question_count = q_count
        asm.question_types = payload.question_types or ["mcq_single"]
        db.commit()

    gen_res = generate_questions_for_assessment(
        db,
        asm.id,
        settings,
        GenerateQuestionsRequest(
            topic=plan.topic_name,
            replace_existing=True,
            seed=payload.seed,
            question_types=payload.question_types or ["mcq_single"],
        ),
        current_user=current_user,
    )
    if plan.status == "draft":
        plan.status = "in_progress"
    db.commit()
    db.refresh(plan)

    return GeneratePlanWorksheetResponse(
        plan=_to_response(db, plan, cls),
        assessment_id=asm.id,
        assessment_title=asm.title,
        generated_count=len(gen_res.questions),
        is_valid=gen_res.validation.is_valid,
        syllabus_verified=plan.syllabus_verified,
    )


def delete_teaching_plan(db: Session, plan_id: str, *, current_user: User) -> None:
    plan, _ = get_owned_plan(db, plan_id, current_user=current_user)
    db.delete(plan)
    db.commit()
