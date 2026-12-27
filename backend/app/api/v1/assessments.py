"""REST endpoints for assessments, offline question generation, validation, and PDFs."""

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.session import get_db
from app.schemas.assessment import (
    AssessmentCreate,
    AssessmentResponse,
    AssessmentUpdate,
)
from app.schemas.common import PaginatedResponse
from app.schemas.question import (
    AIProviderStatusResponse,
    GenerateQuestionsRequest,
    GenerateQuestionsResponse,
    GenerationRunResponse,
    IssueWorksheetsResponse,
    QuestionResponse,
    QuestionUpdateRequest,
    ValidationReport,
    WorksheetIssuanceResponse,
)
from app.services import assessment_service, question_service, worksheet_service

router = APIRouter(prefix="/assessments", tags=["Assessments"])


def _local_generator_status(settings: Settings) -> AIProviderStatusResponse:
    return AIProviderStatusResponse(
        configured=True,
        provider="learnlens_local",
        model=settings.generator_version,
        required_env_vars=[],
        message="Question Generator — Ready",
    )


@router.get("/generator-status", response_model=AIProviderStatusResponse)
def get_generator_status(
    settings: Settings = Depends(get_settings),
) -> AIProviderStatusResponse:
    """Return local question-generation engine readiness (no external API keys)."""
    return _local_generator_status(settings)


@router.get("/ai-status", response_model=AIProviderStatusResponse)
def get_ai_status(
    settings: Settings = Depends(get_settings),
) -> AIProviderStatusResponse:
    """Backward-compatible alias reporting the local question generator as ready."""
    return _local_generator_status(settings)


@router.get("", response_model=PaginatedResponse[AssessmentResponse])
def list_assessments(
    class_id: str | None = Query(default=None, max_length=64),
    status_filter: str | None = Query(default=None, alias="status", max_length=32),
    search: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PaginatedResponse[AssessmentResponse]:
    items, total = assessment_service.list_assessments(
        db,
        class_id=class_id,
        status=status_filter,
        search=search,
        limit=limit,
        offset=offset,
    )
    return PaginatedResponse(items=items, total=total, limit=limit, offset=offset)


@router.post(
    "", response_model=AssessmentResponse, status_code=status.HTTP_201_CREATED
)
def create_assessment(
    payload: AssessmentCreate,
    db: Session = Depends(get_db),
) -> AssessmentResponse:
    return assessment_service.create_assessment(db, payload)


@router.get("/{assessment_id}", response_model=AssessmentResponse)
def get_assessment(
    assessment_id: str,
    db: Session = Depends(get_db),
) -> AssessmentResponse:
    return assessment_service.get_assessment_response(db, assessment_id)


@router.patch("/{assessment_id}", response_model=AssessmentResponse)
def update_assessment(
    assessment_id: str,
    payload: AssessmentUpdate,
    db: Session = Depends(get_db),
) -> AssessmentResponse:
    return assessment_service.update_assessment(db, assessment_id, payload)


@router.delete("/{assessment_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_assessment(
    assessment_id: str,
    db: Session = Depends(get_db),
) -> Response:
    assessment_service.delete_assessment(db, assessment_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Local Question Generation & Teacher Review ---
@router.post(
    "/{assessment_id}/generate-questions",
    response_model=GenerateQuestionsResponse,
)
def generate_questions(
    assessment_id: str,
    payload: GenerateQuestionsRequest | None = None,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> GenerateQuestionsResponse:
    return question_service.generate_questions_for_assessment(
        db, assessment_id, settings, payload or GenerateQuestionsRequest()
    )


@router.get(
    "/{assessment_id}/generation-history",
    response_model=list[GenerationRunResponse],
)
def get_generation_history(
    assessment_id: str,
    db: Session = Depends(get_db),
) -> list[GenerationRunResponse]:
    return question_service.list_generation_history(db, assessment_id)


@router.get(
    "/{assessment_id}/questions",
    response_model=list[QuestionResponse],
)
def list_questions(
    assessment_id: str,
    db: Session = Depends(get_db),
) -> list[QuestionResponse]:
    rows = question_service.list_questions(db, assessment_id)
    return [QuestionResponse.model_validate(row) for row in rows]


@router.patch(
    "/{assessment_id}/questions/{question_id}",
    response_model=dict,
)
def update_question(
    assessment_id: str,
    question_id: str,
    payload: QuestionUpdateRequest,
    db: Session = Depends(get_db),
) -> dict:
    updated, report = question_service.update_question(
        db, assessment_id, question_id, payload
    )
    return {
        "question": QuestionResponse.model_validate(updated).model_dump(mode="json"),
        "validation": report.model_dump(mode="json"),
    }


@router.post(
    "/{assessment_id}/questions/{question_id}/regenerate",
    response_model=dict,
)
def regenerate_question(
    assessment_id: str,
    question_id: str,
    settings: Settings = Depends(get_settings),
    db: Session = Depends(get_db),
) -> dict:
    updated, report = question_service.regenerate_single_question(
        db, assessment_id, question_id, settings
    )
    return {
        "question": QuestionResponse.model_validate(updated).model_dump(mode="json"),
        "validation": report.model_dump(mode="json"),
    }


@router.delete(
    "/{assessment_id}/questions/{question_id}",
    response_model=ValidationReport,
)
def delete_question(
    assessment_id: str,
    question_id: str,
    db: Session = Depends(get_db),
) -> ValidationReport:
    return question_service.delete_question(db, assessment_id, question_id)


@router.post("/{assessment_id}/validate", response_model=ValidationReport)
def validate_assessment(
    assessment_id: str,
    db: Session = Depends(get_db),
) -> ValidationReport:
    return question_service.validate_assessment(db, assessment_id)


@router.post("/{assessment_id}/approve", response_model=AssessmentResponse)
def approve_assessment(
    assessment_id: str,
    db: Session = Depends(get_db),
) -> AssessmentResponse:
    question_service.approve_assessment(db, assessment_id)
    return assessment_service.get_assessment_response(db, assessment_id)


# --- Printable Worksheets, QR Issuance & Answer Key PDFs ---
@router.get(
    "/{assessment_id}/worksheets",
    response_model=list[WorksheetIssuanceResponse],
)
def list_worksheets(
    assessment_id: str,
    db: Session = Depends(get_db),
) -> list[WorksheetIssuanceResponse]:
    return worksheet_service.list_issuances(db, assessment_id)


@router.post(
    "/{assessment_id}/worksheets/issue",
    response_model=IssueWorksheetsResponse,
)
def issue_worksheets(
    assessment_id: str,
    db: Session = Depends(get_db),
) -> IssueWorksheetsResponse:
    assessment, issued_new, worksheets = worksheet_service.issue_worksheets_for_class(
        db, assessment_id
    )
    return IssueWorksheetsResponse(
        assessment_id=assessment.id,
        status=assessment.status,
        issued_new_count=issued_new,
        total_worksheets=len(worksheets),
        worksheets=worksheets,
    )


@router.get("/{assessment_id}/worksheets/pdf")
def download_class_worksheets_pdf(
    assessment_id: str,
    db: Session = Depends(get_db),
) -> Response:
    pdf_bytes, filename = worksheet_service.render_worksheets_pdf(db, assessment_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{assessment_id}/worksheets/{student_id}/pdf")
def download_student_worksheet_pdf(
    assessment_id: str,
    student_id: str,
    db: Session = Depends(get_db),
) -> Response:
    pdf_bytes, filename = worksheet_service.render_worksheets_pdf(
        db, assessment_id, student_id=student_id
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/{assessment_id}/answer-key/pdf")
def download_answer_key_pdf(
    assessment_id: str,
    db: Session = Depends(get_db),
) -> Response:
    pdf_bytes, filename = worksheet_service.render_answer_key_pdf(db, assessment_id)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
