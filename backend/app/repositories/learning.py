"""Data access for career goals, roadmaps, resources and study sessions.

Every getter is scoped to the owning user, so a row id from another account behaves exactly like
a missing row (404). Roadmap children are owned through their parent path.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database.models import (
    CareerGoal,
    Job,
    JobSkill,
    LearningModule,
    LearningPath,
    LearningPhase,
    LearningResource,
    LearningTask,
    ProfileSkill,
    StudySession,
    UserProfile,
    task_resources,
)


class LearningRepository:
    def __init__(self, db: Session, user_id: uuid.UUID):
        self.db = db
        self.user_id = user_id

    # ------------------------------------------------------------ profile
    def profile_levels(self) -> dict[uuid.UUID, str]:
        rows = self.db.execute(
            select(ProfileSkill.skill_id, ProfileSkill.proficiency)
            .join(UserProfile, UserProfile.id == ProfileSkill.profile_id)
            .where(UserProfile.user_id == self.user_id)
        )
        return {skill_id: level for skill_id, level in rows}

    # ------------------------------------------------------------ goals
    def goals(self, include_archived: bool = True) -> list[CareerGoal]:
        stmt = select(CareerGoal).where(CareerGoal.user_id == self.user_id)
        if not include_archived:
            stmt = stmt.where(CareerGoal.status != "archived")
        return list(self.db.scalars(stmt.order_by(CareerGoal.is_primary.desc(), CareerGoal.priority, CareerGoal.sort_order, CareerGoal.created_at)))

    def goal(self, goal_id: uuid.UUID) -> CareerGoal | None:
        return self.db.scalar(select(CareerGoal).where(CareerGoal.id == goal_id, CareerGoal.user_id == self.user_id))

    def primary_goal(self) -> CareerGoal | None:
        return self.db.scalar(select(CareerGoal).where(CareerGoal.user_id == self.user_id, CareerGoal.is_primary.is_(True)))

    def roadmap_counts_by_goal(self) -> dict[uuid.UUID, int]:
        rows = self.db.execute(
            select(LearningPath.goal_id, func.count()).where(LearningPath.user_id == self.user_id, LearningPath.goal_id.is_not(None))
            .group_by(LearningPath.goal_id)
        )
        return dict(rows.all())

    # ------------------------------------------------------------ roadmaps
    def _path_tree(self):
        return selectinload(LearningPath.phases).selectinload(LearningPhase.modules).selectinload(LearningModule.tasks)

    def paths(self, statuses: Iterable[str] | None = None) -> list[LearningPath]:
        stmt = select(LearningPath).where(LearningPath.user_id == self.user_id).options(self._path_tree())
        if statuses:
            stmt = stmt.where(LearningPath.status.in_(list(statuses)))
        return list(self.db.scalars(stmt.order_by(LearningPath.updated_at.desc())))

    def path(self, path_id: uuid.UUID) -> LearningPath | None:
        return self.db.scalar(
            select(LearningPath).where(LearningPath.id == path_id, LearningPath.user_id == self.user_id).options(self._path_tree())
        )

    def phase(self, phase_id: uuid.UUID) -> LearningPhase | None:
        return self.db.scalar(
            select(LearningPhase).join(LearningPath, LearningPath.id == LearningPhase.path_id)
            .where(LearningPhase.id == phase_id, LearningPath.user_id == self.user_id)
        )

    def module(self, module_id: uuid.UUID) -> LearningModule | None:
        return self.db.scalar(
            select(LearningModule).join(LearningPhase, LearningPhase.id == LearningModule.phase_id)
            .join(LearningPath, LearningPath.id == LearningPhase.path_id)
            .where(LearningModule.id == module_id, LearningPath.user_id == self.user_id)
        )

    def task(self, task_id: uuid.UUID) -> LearningTask | None:
        return self.db.scalar(
            select(LearningTask).join(LearningModule, LearningModule.id == LearningTask.module_id)
            .join(LearningPhase, LearningPhase.id == LearningModule.phase_id)
            .join(LearningPath, LearningPath.id == LearningPhase.path_id)
            .where(LearningTask.id == task_id, LearningPath.user_id == self.user_id)
        )

    def path_id_for_task(self, task_id: uuid.UUID) -> uuid.UUID | None:
        return self.db.scalar(
            select(LearningPhase.path_id).join(LearningModule, LearningModule.phase_id == LearningPhase.id)
            .join(LearningTask, LearningTask.module_id == LearningModule.id).where(LearningTask.id == task_id)
        )

    def path_id_for_module(self, module_id: uuid.UUID) -> uuid.UUID | None:
        return self.db.scalar(
            select(LearningPhase.path_id).join(LearningModule, LearningModule.phase_id == LearningPhase.id)
            .where(LearningModule.id == module_id)
        )

    # ------------------------------------------------------------ study time
    def spent_by_task(self, task_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, int]:
        ids = list(task_ids)
        if not ids:
            return {}
        rows = self.db.execute(
            select(StudySession.task_id, func.sum(StudySession.duration_minutes))
            .where(StudySession.user_id == self.user_id, StudySession.task_id.in_(ids))
            .group_by(StudySession.task_id)
        )
        return {tid: int(total) for tid, total in rows}

    def task_minutes_between(self, task_ids: Iterable[uuid.UUID], start: datetime, end: datetime) -> int:
        """Study minutes logged against these tasks with started_at in [start, end)."""
        ids = list(task_ids)
        if not ids:
            return 0
        total = self.db.scalar(
            select(func.coalesce(func.sum(StudySession.duration_minutes), 0))
            .where(StudySession.user_id == self.user_id, StudySession.task_id.in_(ids),
                   StudySession.started_at >= start, StudySession.started_at < end)
        )
        return int(total or 0)

    def spent_by_path(self) -> dict[uuid.UUID, int]:
        rows = self.db.execute(
            select(StudySession.path_id, func.sum(StudySession.duration_minutes))
            .where(StudySession.user_id == self.user_id, StudySession.path_id.is_not(None))
            .group_by(StudySession.path_id)
        )
        return {pid: int(total) for pid, total in rows}

    def sessions(self, start: datetime | None, end: datetime | None, limit: int) -> list[StudySession]:
        stmt = select(StudySession).where(StudySession.user_id == self.user_id)
        if start:
            stmt = stmt.where(StudySession.started_at >= start)
        if end:
            stmt = stmt.where(StudySession.started_at < end)
        return list(self.db.scalars(stmt.order_by(StudySession.started_at.desc()).limit(limit)))

    def session(self, session_id: uuid.UUID) -> StudySession | None:
        return self.db.scalar(select(StudySession).where(StudySession.id == session_id, StudySession.user_id == self.user_id))

    def minutes_between(self, start: datetime, end: datetime) -> int:
        return int(self.db.scalar(
            select(func.coalesce(func.sum(StudySession.duration_minutes), 0))
            .where(StudySession.user_id == self.user_id, StudySession.started_at >= start, StudySession.started_at < end)
        ) or 0)

    def session_start_times(self, since: datetime) -> list[datetime]:
        return list(self.db.scalars(
            select(StudySession.started_at).where(StudySession.user_id == self.user_id, StudySession.started_at >= since)
        ))

    # ------------------------------------------------------------ resources
    def resource(self, resource_id: uuid.UUID) -> LearningResource | None:
        return self.db.scalar(select(LearningResource).where(LearningResource.id == resource_id, LearningResource.user_id == self.user_id))

    def resources_by_ids(self, ids: Iterable[uuid.UUID]) -> list[LearningResource]:
        ids = list(ids)
        if not ids:
            return []
        return list(self.db.scalars(select(LearningResource).where(LearningResource.user_id == self.user_id, LearningResource.id.in_(ids))))

    def resources_by_catalog_key(self) -> dict[str, LearningResource]:
        rows = self.db.scalars(
            select(LearningResource).where(LearningResource.user_id == self.user_id, LearningResource.catalog_key.is_not(None))
        )
        return {r.catalog_key: r for r in rows}

    def resources_for_skills(self, skill_ids: Iterable[uuid.UUID]) -> list[LearningResource]:
        ids = list(skill_ids)
        if not ids:
            return []
        return list(self.db.scalars(
            select(LearningResource).where(LearningResource.user_id == self.user_id, LearningResource.skill_id.in_(ids))
            .order_by(LearningResource.bookmarked.desc(), LearningResource.status != "in_progress", LearningResource.created_at)
        ))

    def linked_task_counts(self, resource_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, int]:
        ids = list(resource_ids)
        if not ids:
            return {}
        rows = self.db.execute(
            select(task_resources.c.resource_id, func.count()).where(task_resources.c.resource_id.in_(ids)).group_by(task_resources.c.resource_id)
        )
        return dict(rows.all())

    # ------------------------------------------------------------ jobs (market demand)
    def job_skill_demand(self) -> tuple[dict[uuid.UUID, int], int]:
        """How many of the user's collected jobs mention each catalogue skill (mandatory or preferred)."""
        rows = self.db.execute(
            select(JobSkill.skill_id, func.count(func.distinct(JobSkill.job_id)))
            .join(Job, Job.id == JobSkill.job_id)
            .where(Job.user_id == self.user_id, JobSkill.skill_id.is_not(None))
            .group_by(JobSkill.skill_id)
        )
        demand = {sid: int(n) for sid, n in rows}
        jobs = self.db.scalar(
            select(func.count(func.distinct(JobSkill.job_id))).join(Job, Job.id == JobSkill.job_id).where(Job.user_id == self.user_id)
        ) or 0
        return demand, int(jobs)
