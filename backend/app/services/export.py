"""Personal data export (backup). Excludes secrets: password hashes, sessions, OAuth tokens."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import inspect, select
from sqlalchemy.orm import Session

from app import __version__
from app.database.models import (
    Achievement,
    Application,
    ApplicationEvent,
    AuditLog,
    CareerGoal,
    CareerGoalSkill,
    Certification,
    Education,
    EmailAccount,
    EmailSyncHistory,
    Experience,
    InterviewAttempt,
    InterviewQuestion,
    InterviewSession,
    Job,
    JobMatch,
    JobSkill,
    LearningModule,
    LearningPath,
    LearningPhase,
    LearningResource,
    LearningTask,
    ProfileSkill,
    Project,
    Resume,
    Skill,
    StudySession,
    User,
    UserProfile,
    certification_skills,
    interview_bookmarks,
    project_skills,
    task_prerequisites,
    task_resources,
)

EXCLUDED_COLUMNS = {"password_hash", "encrypted_refresh_token", "encrypted_access_token", "master_resume_path", "docx_path", "pdf_path"}


def _rows(db: Session, model, where) -> list[dict]:
    # Map column name -> mapped attribute (e.g. application_events.metadata -> event_metadata).
    attrs = {attr.columns[0].name: attr.key for attr in inspect(model).column_attrs}
    cols = [name for name in attrs if name not in EXCLUDED_COLUMNS]
    return [{name: getattr(obj, attrs[name]) for name in cols} for obj in db.scalars(select(model).where(where))]


def _assoc(db: Session, table, ids, column: str = "task_id") -> list[dict]:
    if not ids:
        return []
    return [dict(r._mapping) for r in db.execute(select(table).where(table.c[column].in_(ids)))]


def export_user_data(db: Session, user: User) -> dict:
    uid: uuid.UUID = user.id
    profile = db.scalar(select(UserProfile).where(UserProfile.user_id == uid))
    pid = profile.id if profile else None
    goal_ids = select(CareerGoal.id).where(CareerGoal.user_id == uid)
    path_ids = select(LearningPath.id).where(LearningPath.user_id == uid)
    phase_ids = select(LearningPhase.id).where(LearningPhase.path_id.in_(path_ids))
    module_ids = select(LearningModule.id).where(LearningModule.phase_id.in_(phase_ids))
    job_ids = select(Job.id).where(Job.user_id == uid)
    app_ids = select(Application.id).where(Application.user_id == uid)
    task_id_list = list(db.scalars(select(LearningTask.id).where(LearningTask.module_id.in_(module_ids))))

    data = {
        "user": {"id": user.id, "email": user.email, "full_name": user.full_name, "created_at": user.created_at},
        "profile": _rows(db, UserProfile, UserProfile.user_id == uid),
        "education": _rows(db, Education, Education.profile_id == pid),
        "experience": _rows(db, Experience, Experience.profile_id == pid),
        "projects": _rows(db, Project, Project.profile_id == pid),
        "certifications": _rows(db, Certification, Certification.profile_id == pid),
        "project_skills": _assoc(db, project_skills, list(db.scalars(select(Project.id).where(Project.profile_id == pid))), "project_id"),
        "certification_skills": _assoc(db, certification_skills,
                                       list(db.scalars(select(Certification.id).where(Certification.profile_id == pid))), "certification_id"),
        "achievements": _rows(db, Achievement, Achievement.profile_id == pid),
        "profile_skills": _rows(db, ProfileSkill, ProfileSkill.profile_id == pid),
        "career_goals": _rows(db, CareerGoal, CareerGoal.user_id == uid),
        "career_goal_skills": _rows(db, CareerGoalSkill, CareerGoalSkill.goal_id.in_(goal_ids)),
        "learning_paths": _rows(db, LearningPath, LearningPath.user_id == uid),
        "learning_phases": _rows(db, LearningPhase, LearningPhase.path_id.in_(path_ids)),
        "learning_modules": _rows(db, LearningModule, LearningModule.phase_id.in_(phase_ids)),
        "learning_tasks": _rows(db, LearningTask, LearningTask.module_id.in_(module_ids)),
        "learning_task_prerequisites": _assoc(db, task_prerequisites, task_id_list),
        "learning_task_resources": _assoc(db, task_resources, task_id_list),
        "learning_resources": _rows(db, LearningResource, LearningResource.user_id == uid),
        "study_sessions": _rows(db, StudySession, StudySession.user_id == uid),
        "jobs": _rows(db, Job, Job.user_id == uid),
        "job_skills": _rows(db, JobSkill, JobSkill.job_id.in_(job_ids)),
        "job_matches": _rows(db, JobMatch, JobMatch.job_id.in_(job_ids)),
        "resumes": _rows(db, Resume, Resume.user_id == uid),
        "applications": _rows(db, Application, Application.user_id == uid),
        "application_events": _rows(db, ApplicationEvent, ApplicationEvent.application_id.in_(app_ids)),
        "interview_sessions": _rows(db, InterviewSession, InterviewSession.user_id == uid),
        "interview_attempts": _rows(db, InterviewAttempt, InterviewAttempt.session_id.in_(
            list(db.scalars(select(InterviewSession.id).where(InterviewSession.user_id == uid))))),
        "interview_bookmarks": _assoc(db, interview_bookmarks, [uid], "user_id"),
        "email_accounts": _rows(db, EmailAccount, EmailAccount.user_id == uid),
        "email_sync_history": _rows(db, EmailSyncHistory, EmailSyncHistory.email_account_id.in_(
            select(EmailAccount.id).where(EmailAccount.user_id == uid))),
        "audit_logs": _rows(db, AuditLog, AuditLog.user_id == uid),
    }
    skill_ids = {r["skill_id"] for key in ("profile_skills", "career_goal_skills", "project_skills", "certification_skills") for r in data[key]}
    skill_ids |= {r["skill_id"] for key in ("learning_tasks", "learning_resources", "learning_modules", "job_skills")
                  for r in data[key] if r.get("skill_id")}
    data["skills"] = _rows(db, Skill, Skill.id.in_(skill_ids)) if skill_ids else []
    # Identify the shared catalogue questions referenced above. The answer key is deliberately not exported:
    # an export taken during a running quiz must not reveal its answers.
    question_ids = {r["question_id"] for key in ("interview_attempts", "interview_bookmarks") for r in data[key]}
    data["interview_questions"] = [
        {"id": r.id, "catalog_key": r.catalog_key, "category": r.category, "topic": r.topic, "question": r.question}
        for r in db.execute(select(InterviewQuestion.id, InterviewQuestion.catalog_key, InterviewQuestion.category,
                                   InterviewQuestion.topic, InterviewQuestion.question).where(InterviewQuestion.id.in_(question_ids)))
    ] if question_ids else []
    return {"format": "careerpilot-export", "format_version": 1, "app_version": __version__,
            "exported_at": datetime.now(UTC), "counts": {k: len(v) for k, v in data.items() if isinstance(v, list)}, "data": data}
