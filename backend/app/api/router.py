"""Root API router aggregating versioned route modules."""

from fastapi import APIRouter

from app.api.v1 import (
    admin_curriculum,
    admin_users,
    analytics,
    assessments,
    auth,
    classes,
    curriculum,
    health,
    students,
    teaching_plans,
    worksheets,
    workspace,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(admin_users.router)
api_router.include_router(analytics.router)
api_router.include_router(classes.router)
api_router.include_router(students.router)
api_router.include_router(teaching_plans.router)
api_router.include_router(assessments.router)
api_router.include_router(curriculum.router)
api_router.include_router(admin_curriculum.router)
api_router.include_router(worksheets.router)
api_router.include_router(workspace.router)
