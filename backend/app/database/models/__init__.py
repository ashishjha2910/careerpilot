"""Import every model so Base.metadata is complete (Alembic and tests rely on this)."""

from app.database.models.applications import Application, ApplicationEvent, Resume
from app.database.models.auth import User, UserSession
from app.database.models.careers import CareerGoal, CareerGoalSkill
from app.database.models.integrations import AuditLog, EmailAccount, EmailSyncHistory, OAuthState
from app.database.models.interview import InterviewAttempt, InterviewQuestion, InterviewSession, interview_bookmarks
from app.database.models.jobs import Job, JobMatch, JobSkill, JobSource
from app.database.models.learning import (
    LearningModule,
    LearningPath,
    LearningPhase,
    LearningResource,
    LearningTask,
    StudySession,
    task_prerequisites,
    task_resources,
)
from app.database.models.profile import (
    Achievement,
    Certification,
    Education,
    Experience,
    ProfileSkill,
    Project,
    Skill,
    UserProfile,
    certification_skills,
    project_skills,
)

__all__ = [
    "InterviewAttempt",
    "OAuthState",
    "InterviewQuestion",
    "InterviewSession",
    "interview_bookmarks",
    "Achievement",
    "CareerGoal",
    "CareerGoalSkill",
    "LearningModule",
    "LearningPath",
    "LearningPhase",
    "LearningResource",
    "LearningTask",
    "StudySession",
    "task_prerequisites",
    "certification_skills",
    "project_skills",
    "task_resources",
    "Application",
    "ApplicationEvent",
    "AuditLog",
    "Certification",
    "Education",
    "EmailAccount",
    "EmailSyncHistory",
    "Experience",
    "Job",
    "JobMatch",
    "JobSkill",
    "JobSource",
    "ProfileSkill",
    "Project",
    "Resume",
    "Skill",
    "User",
    "UserProfile",
    "UserSession",
]
