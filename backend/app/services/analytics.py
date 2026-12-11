"""Analytics (Step 8): learning and job-search activity over a date range.

Everything here is counted from recorded rows (study sessions you logged, tasks you completed, jobs you imported,
status changes you made). Nothing is estimated or projected. Days are bucketed in APP_TIMEZONE.
"""

from __future__ import annotations

import uuid
from collections import Counter
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ValidationFailedError
from app.database.models import (
    Application,
    ApplicationEvent,
    InterviewSession,
    Job,
    JobMatch,
    JobSource,
    LearningModule,
    LearningPath,
    LearningPhase,
    LearningTask,
    Project,
    StudySession,
    User,
    UserProfile,
)

MAX_DAYS = 366
BANDS = (("strong_match", "Strong match (85+)"), ("worth_reviewing", "Worth reviewing (70–84)"),
         ("possible", "Possible (50–69)"), ("low_priority", "Low priority (<50)"))


class AnalyticsService:
    def __init__(self, db: Session, user: User, settings: Settings):
        self.db = db
        self.user = user
        self.tz = ZoneInfo(settings.app_timezone)

    def _bounds(self, start: date | None, end: date | None) -> tuple[date, date, datetime, datetime]:
        today = datetime.now(self.tz).date()
        end = end or today
        start = start or (end - timedelta(days=29))
        if start > end:
            raise ValidationFailedError("The start date must be on or before the end date.")
        if (end - start).days + 1 > MAX_DAYS:
            raise ValidationFailedError(f"Choose a range of at most {MAX_DAYS} days.")
        lo = datetime.combine(start, time.min, self.tz).astimezone(UTC)
        hi = datetime.combine(end + timedelta(days=1), time.min, self.tz).astimezone(UTC)
        return start, end, lo, hi

    def _day(self, dt: datetime) -> date:
        return dt.astimezone(self.tz).date()

    def summary(self, start: date | None = None, end: date | None = None) -> dict:
        start, end, lo, hi = self._bounds(start, end)
        days = [start + timedelta(days=i) for i in range((end - start).days + 1)]
        uid = self.user.id
        return {
            "from": start, "to": end, "days": len(days),
            "learning": self._learning(uid, days, lo, hi),
            "jobs": self._jobs(uid, days, lo, hi),
            "note": "All figures are counted from activity you recorded in CareerPilot. Nothing is estimated.",
        }

    # ------------------------------------------------------------------ learning
    def _learning(self, uid: uuid.UUID, days: list[date], lo: datetime, hi: datetime) -> dict:
        minutes: Counter[date] = Counter()
        sessions = 0
        for started, duration in self.db.execute(
            select(StudySession.started_at, StudySession.duration_minutes)
            .where(StudySession.user_id == uid, StudySession.started_at >= lo, StudySession.started_at < hi)
        ):
            minutes[self._day(started)] += duration
            sessions += 1

        tasks: Counter[date] = Counter()
        for (completed,) in self.db.execute(
            select(LearningTask.completed_at)
            .join(LearningModule, LearningModule.id == LearningTask.module_id)
            .join(LearningPhase, LearningPhase.id == LearningModule.phase_id)
            .join(LearningPath, LearningPath.id == LearningPhase.path_id)
            .where(LearningPath.user_id == uid, LearningTask.completed_at >= lo, LearningTask.completed_at < hi)
        ):
            tasks[self._day(completed)] += 1

        interview = list(self.db.execute(
            select(InterviewSession.score_correct, InterviewSession.score_total)
            .where(InterviewSession.user_id == uid, InterviewSession.status.in_(("submitted", "expired")),
                   InterviewSession.finished_at >= lo, InterviewSession.finished_at < hi)
        ))
        scored = [(c, t) for c, t in interview if t]
        avg_score = round(100.0 * sum(c or 0 for c, _ in scored) / sum(t for _, t in scored), 1) if scored else None

        projects_done = len(list(self.db.scalars(
            select(Project.id).join(UserProfile, UserProfile.id == Project.profile_id)
            .where(UserProfile.user_id == uid, Project.status == "completed",
                   Project.end_date >= days[0], Project.end_date <= days[-1])
        )))

        total = sum(minutes.values())
        active = sum(1 for d in days if minutes[d] or tasks[d])
        weeks = len(days) / 7
        return {
            "study_minutes": total, "study_sessions": sessions, "tasks_completed": sum(tasks.values()),
            "active_days": active, "consistency_pct": round(100.0 * active / len(days), 1),
            "avg_hours_per_week": round(total / 60 / weeks, 1) if weeks else 0.0,
            "interview_sessions": len(interview), "interview_avg_score": avg_score, "projects_completed": projects_done,
            "daily": [{"date": d, "minutes": minutes[d], "tasks": tasks[d]} for d in days],
        }

    # ------------------------------------------------------------------ jobs
    def _jobs(self, uid: uuid.UUID, days: list[date], lo: datetime, hi: datetime) -> dict:
        discovered: Counter[date] = Counter()
        sources: Counter[str] = Counter()
        bands: Counter[str] = Counter()
        scores: list[float] = []
        rows = self.db.execute(
            select(Job.discovered_at, JobSource.display_name, JobMatch.overall_score, JobMatch.recommendation)
            .join(JobSource, JobSource.id == Job.source_id)
            .outerjoin(JobMatch, JobMatch.job_id == Job.id)
            .where(Job.user_id == uid, Job.discovered_at >= lo, Job.discovered_at < hi)
        )
        for found, source, score, rec in rows:
            discovered[self._day(found)] += 1
            sources[source] += 1
            if score is not None:
                scores.append(float(score))
                bands[rec] += 1

        prepared = self.db.scalar(select(func.count(Application.id)).where(
            Application.user_id == uid, Application.created_at >= lo, Application.created_at < hi)) or 0
        applied_rows = list(self.db.scalars(select(Application.applied_at).where(
            Application.user_id == uid, Application.applied_at >= lo, Application.applied_at < hi)))
        applied: Counter[date] = Counter(self._day(a) for a in applied_rows if a)

        reached: Counter[str] = Counter()
        for to_status, _app_id in self.db.execute(
            select(ApplicationEvent.to_status, ApplicationEvent.application_id)
            .join(Application, Application.id == ApplicationEvent.application_id)
            .where(Application.user_id == uid, ApplicationEvent.event_type == "status_change",
                   ApplicationEvent.to_status.in_(("interview", "offer_received", "rejected")),
                   ApplicationEvent.occurred_at >= lo, ApplicationEvent.occurred_at < hi)
            .distinct()
        ):
            reached[to_status] += 1
        n_applied = sum(applied.values())
        return {
            "discovered": sum(discovered.values()), "prepared": prepared, "applied": n_applied,
            "interviews": reached["interview"], "offers": reached["offer_received"], "rejections": reached["rejected"],
            "interview_rate_pct": round(100.0 * reached["interview"] / n_applied, 1) if n_applied else None,
            "avg_match_score": round(sum(scores) / len(scores), 1) if scores else None,
            "by_source": [{"label": k, "count": v} for k, v in sources.most_common()],
            "match_bands": [{"label": label, "count": bands[key]} for key, label in BANDS],
            "funnel": [{"label": "Discovered", "count": sum(discovered.values())}, {"label": "Prepared for approval", "count": prepared},
                       {"label": "Applied", "count": n_applied}, {"label": "Interview", "count": reached["interview"]},
                       {"label": "Offer", "count": reached["offer_received"]}],
            "daily": [{"date": d, "discovered": discovered[d], "applied": applied[d]} for d in days],
        }

