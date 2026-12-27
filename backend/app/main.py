"""FastAPI application entry point for LearnLens AI."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.exceptions import AppError, ValidationAppError
from app.core.logging import configure_logging
from app.db.session import SessionLocal, engine
from app.models.assessment import Assessment
from app.models.assessment_question import AssessmentQuestion
from app.services.curriculum_import_service import ensure_default_curriculum_seeded
from app.services.curriculum_verification_service import seed_official_sources
from app.services.generator.base import GenerationError

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Manage application startup and shutdown lifecycle hooks."""
    logger.info("LearnLens AI backend starting up.")
    settings = get_settings()
    try:
        with SessionLocal() as db:
            stale_rows = list(
                db.scalars(
                    select(Assessment).where(Assessment.status == "generating_questions")
                ).all()
            )
            for row in stale_rows:
                q_count = int(
                    db.scalar(
                        select(func.count(AssessmentQuestion.id)).where(
                            AssessmentQuestion.assessment_id == row.id
                        )
                    )
                    or 0
                )
                row.status = "needs_review" if q_count > 0 else "draft_blueprint"
                logger.warning(
                    "Recovered stale generating_questions assessment_id=%s -> %s",
                    row.id,
                    row.status,
                )
            if stale_rows:
                db.commit()
            if settings.auto_seed_curriculum:
                seeded = ensure_default_curriculum_seeded(db)
                if seeded:
                    logger.info("Seeded default 7-board, 12-grade curriculum registry.")
                src_count = seed_official_sources(db)
                if src_count:
                    logger.info("Seeded %d official curriculum sources.", src_count)
    except Exception as exc:
        logger.warning("Startup initialization skipped: %s", type(exc).__name__)
    try:
        yield
    finally:
        engine.dispose()
        logger.info("LearnLens AI backend shut down cleanly.")


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build and configure the FastAPI application instance."""
    app_settings = settings or get_settings()
    configure_logging(app_settings.log_level)

    application = FastAPI(
        title=app_settings.app_name,
        version=app_settings.app_version,
        description=(
            "Database-backed API for LearnLens AI, featuring an offline multi-subject, "
            "multi-board question generation engine for Classes 1-12."
        ),
        debug=app_settings.debug,
        lifespan=lifespan,
    )

    if not app_settings.is_development and "*" in app_settings.cors_origins:
        logger.warning(
            "Wildcard '*' removed from CORS_ORIGINS in non-development environment (%s).",
            app_settings.environment,
        )

    if app_settings.cors_origins_list:
        application.add_middleware(
            CORSMiddleware,
            allow_origins=app_settings.cors_origins_list,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
            allow_headers=["*"],
        )

    @application.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    application.include_router(api_router, prefix=app_settings.api_v1_prefix)

    @application.exception_handler(ValidationAppError)
    async def validation_app_error_handler(
        _request: Request, exc: ValidationAppError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "errors": exc.errors},
        )

    @application.exception_handler(GenerationError)
    async def generation_error_handler(
        _request: Request, exc: GenerationError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message},
        )

    @application.exception_handler(AppError)
    async def app_error_handler(
        _request: Request, exc: AppError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message},
        )

    @application.exception_handler(RequestValidationError)
    async def request_validation_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        first_error = exc.errors()[0] if exc.errors() else None
        friendly = (
            f"Please check the information entered: {first_error.get('msg', 'invalid value')}."
            if first_error
            else "Some information could not be accepted. Please review the form."
        )
        return JSONResponse(
            status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
            content={"detail": friendly},
        )

    @application.exception_handler(IntegrityError)
    async def integrity_error_handler(
        _request: Request, _exc: IntegrityError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_409_CONFLICT,
            content={
                "detail": "This change conflicts with an existing record. Please check for duplicates."
            },
        )

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(
        request: Request, exc: Exception
    ) -> JSONResponse:
        logger.exception(
            "Unhandled error on %s %s: %s", request.method, request.url.path, type(exc).__name__
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "detail": "We couldn't complete that request right now. Please try again."
            },
        )

    return application


app = create_app()
