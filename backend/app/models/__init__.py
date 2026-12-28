"""SQLAlchemy ORM models registered on Base.metadata."""

from app.models.analytics_indicator import AnalyticsIndicatorState
from app.models.assessment import Assessment
from app.models.assessment_question import AssessmentQuestion
from app.models.classroom import Classroom
from app.models.curriculum import (
    Board,
    BoardSubject,
    Chapter,
    CurriculumImportLog,
    CurriculumExtractionItem,
    CurriculumVersion,
    Grade,
    LearningOutcome,
    LearningOutcomeSkill,
    OfficialSource,
    QuestionTemplate,
    Skill,
    Stream,
    Subject,
    Topic,
    VerifiedContent,
)
from app.models.generation import GenerationRun, QuestionHistory, QuestionSource
from app.models.omr_scan import OmrScan
from app.models.student import Student
from app.models.teaching_plan import RecommendationState, TeachingPlan, TeachingPlanItem
from app.models.user import LoginAttempt, User, UserSession
from app.models.worksheet_issuance import WorksheetIssuance

__all__ = [
    "AnalyticsIndicatorState",
    "Assessment",
    "AssessmentQuestion",
    "Board",
    "BoardSubject",
    "Chapter",
    "Classroom",
    "CurriculumImportLog",
    "CurriculumExtractionItem",
    "CurriculumVersion",
    "GenerationRun",
    "Grade",
    "LearningOutcome",
    "LearningOutcomeSkill",
    "OfficialSource",
    "QuestionHistory",
    "QuestionSource",
    "QuestionTemplate",
    "Skill",
    "Stream",
    "LoginAttempt",
    "OmrScan",
    "RecommendationState",
    "Student",
    "TeachingPlan",
    "TeachingPlanItem",
    "User",
    "UserSession",
    "Subject",
    "Topic",
    "VerifiedContent",
    "WorksheetIssuance",
]
