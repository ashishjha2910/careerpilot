"""Study sessions: recorded learning time (actual activity, never estimates)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationFailedError
from app.database.models import StudySession, User
from app.repositories.learning import LearningRepository
from app.repositories.profiles import SkillRepository
from app.schemas.learning import StudySessionIn
from app.services import audit

FUTURE_TOLERANCE = timedelta(minutes=5)


class StudyService:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user
        self.repo = LearningRepository(db, user.id)

    def log(self, data: StudySessionIn, ip: str | None) -> StudySession:
        now = datetime.now(UTC)
        started = data.started_at or (now - timedelta(minutes=data.duration_minutes))
        if started > now + FUTURE_TOLERANCE:
            raise ValidationFailedError("Study time can't be logged in the future.")
        session = StudySession(user_id=self.user.id, started_at=started, duration_minutes=data.duration_minutes,
                               notes=data.notes, source=data.source)
        if data.task_id:
            task = self.repo.task(data.task_id)
            if task is None:
                raise NotFoundError("That task doesn't exist.")
            session.task_id, session.skill_id = task.id, task.skill_id
            session.path_id = self.repo.path_id_for_task(task.id)
            path = self.repo.path(session.path_id)
            # Logging time on a task means you started it. This is activity, not skill verification.
            if path and path.status != "draft" and task.status in ("todo", "deferred"):
                task.status, task.deferred_until = "in_progress", None
                task.started_at = task.started_at or started
        if data.resource_id:
            resource = self.repo.resource(data.resource_id)
            if resource is None:
                raise NotFoundError("That resource doesn't exist.")
            session.resource_id = resource.id
            session.skill_id = session.skill_id or resource.skill_id
            if resource.status == "not_started":
                resource.status = "in_progress"
        if data.skill_name and not session.skill_id:
            session.skill_id = SkillRepository(self.db).get_or_create(data.skill_name).id
        self.db.add(session)
        self.db.flush()
        audit.record(self.db, "study.log", user_id=self.user.id, entity_type="study_session", entity_id=session.id,
                     ip_address=ip, details={"minutes": data.duration_minutes})
        return session

    def list(self, start: datetime | None, end: datetime | None, limit: int = 100) -> list[dict]:
        sessions = self.repo.sessions(start, end, limit)
        titles = {}
        for s in sessions:
            if s.task_id and s.task_id not in titles:
                t = self.repo.task(s.task_id)
                titles[s.task_id] = t.title if t else None
        return [{**{c.name: getattr(s, c.name) for c in StudySession.__table__.columns}, "task_title": titles.get(s.task_id)} for s in sessions]

    def delete(self, session_id: uuid.UUID, ip: str | None) -> None:
        s = self.repo.session(session_id)
        if s is None:
            raise NotFoundError("That study session doesn't exist.")
        self.db.delete(s)
        audit.record(self.db, "study.delete", user_id=self.user.id, entity_type="study_session", entity_id=session_id, ip_address=ip)
