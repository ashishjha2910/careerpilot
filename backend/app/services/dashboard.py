"""Every number on the Overview page comes from these queries — nothing is hardcoded."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import Date, and_, case, cast, func, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.database.models import (
    Application,
    ApplicationEvent,
    EmailAccount,
    EmailSyncHistory,
    Job,
    JobMatch,
    JobSource,
    Resume,
    UserProfile,
)

TREND_DAYS = 30
WEEKS = 8
REVIEW_STATUSES = ("recommended", "resume_ready", "awaiting_approval")
CLOSED_STATUSES = ("applied", "interview", "rejected", "offer_received", "withdrawn")


class DashboardService:
    def __init__(self, db: Session, settings: Settings, user_id: uuid.UUID):
        self.db = db
        self.s = settings
        self.user_id = user_id
        self.tz = ZoneInfo(settings.app_timezone)

    # ---------------------------------------------------------------- helpers
    def _profile_id(self) -> uuid.UUID | None:
        return self.db.scalar(select(UserProfile.id).where(UserProfile.user_id == self.user_id))

    def _local_date(self, column):
        return cast(func.timezone(self.s.app_timezone, column), Date)

    def _today_start_utc(self) -> datetime:
        local_midnight = datetime.combine(datetime.now(self.tz).date(), time.min, tzinfo=self.tz)
        return local_midnight.astimezone(UTC)

    def _job_rows(self, profile_id, *, where=(), order_by=(), limit: int = 5) -> list[dict]:
        score = JobMatch.overall_score
        stmt = (
            select(Job.id, Job.title, Job.company_name, Job.location, JobSource.display_name.label("source"),
                   Job.discovered_at, Job.status, score, JobMatch.recommendation, Job.is_sample)
            .join(JobSource, JobSource.id == Job.source_id)
            .outerjoin(JobMatch, and_(JobMatch.job_id == Job.id, JobMatch.profile_id == profile_id))
            .where(Job.user_id == self.user_id, *where)
            .order_by(*order_by)
            .limit(limit)
        )
        return [
            {**row._mapping, "overall_score": float(row.overall_score) if row.overall_score is not None else None}
            for row in self.db.execute(stmt)
        ]

    # ---------------------------------------------------------------- sections
    def stats(self, profile_id) -> dict:
        jobs = select(func.count()).select_from(Job).where(Job.user_id == self.user_id)
        strong = (
            select(func.count()).select_from(JobMatch).join(Job, Job.id == JobMatch.job_id)
            .where(Job.user_id == self.user_id, JobMatch.profile_id == profile_id,
                   JobMatch.overall_score >= self.s.match_strong_threshold)
        )
        interviews = (
            select(func.count()).select_from(ApplicationEvent)
            .join(Application, Application.id == ApplicationEvent.application_id)
            .where(Application.user_id == self.user_id, ApplicationEvent.event_type == "interview_scheduled",
                   ApplicationEvent.scheduled_for >= func.now())
        )
        return {
            "total_jobs": self.db.scalar(jobs) or 0,
            "new_jobs_today": self.db.scalar(jobs.where(Job.discovered_at >= self._today_start_utc())) or 0,
            "strong_matches": self.db.scalar(strong) or 0,
            "awaiting_review": self.db.scalar(jobs.where(Job.status.in_(REVIEW_STATUSES))) or 0,
            "resumes_generated": self.db.scalar(
                select(func.count()).select_from(Resume)
                .where(Resume.user_id == self.user_id, Resume.kind == "resume", Resume.is_master.is_(False))
            ) or 0,
            "applications_submitted": self.db.scalar(
                select(func.count()).select_from(Application)
                .where(Application.user_id == self.user_id, Application.applied_at.is_not(None))
            ) or 0,
            "interviews_scheduled": self.db.scalar(interviews) or 0,
        }

    def discovery_trend(self) -> list[dict]:
        today = datetime.now(self.tz).date()
        start = today - timedelta(days=TREND_DAYS - 1)
        day = self._local_date(Job.discovered_at)
        rows = self.db.execute(
            # GROUP BY the output alias: psycopg binds parameters server-side, so repeating the
            # expression would give it different placeholders and PostgreSQL would reject it.
            select(day.label("d"), func.count()).where(Job.user_id == self.user_id, day >= start).group_by(text("d"))
        ).all()
        counts = {r[0]: r[1] for r in rows}
        return [{"date": start + timedelta(days=i), "count": counts.get(start + timedelta(days=i), 0)}
                for i in range(TREND_DAYS)]

    def match_distribution(self, profile_id) -> list[dict]:
        s = self.s
        bucket = case(
            (JobMatch.overall_score >= s.match_strong_threshold, "strong"),
            (JobMatch.overall_score >= s.match_review_threshold, "review"),
            (JobMatch.overall_score >= s.match_possible_threshold, "possible"),
            else_="low",
        )
        rows = dict(self.db.execute(
            select(bucket.label("band"), func.count()).select_from(JobMatch).join(Job, Job.id == JobMatch.job_id)
            .where(Job.user_id == self.user_id, JobMatch.profile_id == profile_id).group_by(text("band"))
        ).all())
        return [
            {"label": f"Strong ({s.match_strong_threshold}–100)", "count": rows.get("strong", 0)},
            {"label": f"Review ({s.match_review_threshold}–{s.match_strong_threshold - 1})", "count": rows.get("review", 0)},
            {"label": f"Possible ({s.match_possible_threshold}–{s.match_review_threshold - 1})", "count": rows.get("possible", 0)},
            {"label": f"Low (<{s.match_possible_threshold})", "count": rows.get("low", 0)},
        ]

    def status_distribution(self) -> list[dict]:
        rows = self.db.execute(
            select(Application.status, func.count()).where(Application.user_id == self.user_id)
            .group_by(Application.status).order_by(func.count().desc())
        ).all()
        return [{"label": status, "count": count} for status, count in rows]

    def weekly_applications(self) -> list[dict]:
        today = datetime.now(self.tz).date()
        this_monday = today - timedelta(days=today.weekday())
        first_week = this_monday - timedelta(weeks=WEEKS - 1)
        week = cast(func.date_trunc("week", func.timezone(self.s.app_timezone, Application.applied_at)), Date)
        rows = self.db.execute(
            select(week.label("w"), func.count()).where(
                Application.user_id == self.user_id, Application.applied_at.is_not(None), week >= first_week
            ).group_by(text("w"))
        ).all()
        counts: dict[date, int] = {r[0]: r[1] for r in rows}
        return [{"week_start": first_week + timedelta(weeks=i), "count": counts.get(first_week + timedelta(weeks=i), 0)}
                for i in range(WEEKS)]

    def pending_approvals(self, profile_id) -> list[dict]:
        rows = self.db.execute(
            select(Application.id.label("application_id"), Job.id.label("job_id"), Job.title, Job.company_name,
                   JobMatch.overall_score, Application.created_at)
            .join(Job, Job.id == Application.job_id)
            .outerjoin(JobMatch, and_(JobMatch.job_id == Job.id, JobMatch.profile_id == profile_id))
            .where(Application.user_id == self.user_id, Application.status == "awaiting_approval")
            .order_by(Application.created_at.desc()).limit(5)
        )
        return [{**r._mapping, "overall_score": float(r.overall_score) if r.overall_score is not None else None} for r in rows]

    def recent_resumes(self) -> list[dict]:
        rows = self.db.execute(
            select(Resume.id, Resume.title, Resume.kind, Resume.version, Job.title.label("job_title"),
                   Job.company_name, Resume.created_at)
            .outerjoin(Job, Job.id == Resume.job_id)
            .where(Resume.user_id == self.user_id, Resume.is_master.is_(False))
            .order_by(Resume.created_at.desc()).limit(5)
        )
        return [dict(r._mapping) for r in rows]

    def gmail_status(self) -> dict:
        account = self.db.scalar(
            select(EmailAccount).where(EmailAccount.user_id == self.user_id).order_by(EmailAccount.updated_at.desc())
        )
        if account is None or account.status == "disconnected":
            if not self.s.google_oauth_configured:
                return {"state": "not_configured",
                        "message": "Google OAuth credentials are not set. Add them to .env to sync job alerts; manual import works without them."}
            return {"state": "not_connected", "message": "Gmail is not connected. Connect it on the Integrations page (read-only)."}
        last = self.db.scalar(
            select(EmailSyncHistory).where(EmailSyncHistory.email_account_id == account.id)
            .order_by(EmailSyncHistory.started_at.desc())
        )
        return {
            "state": "error" if account.status == "error" else "connected",
            "email_address": account.email_address,
            "last_synced_at": account.last_synced_at,
            "last_sync_status": last.status if last else None,
            "last_sync_jobs_created": last.jobs_created if last else None,
            "message": account.last_error or ("Never synced yet." if last is None else "Connected."),
        }

    def has_sample_data(self) -> bool:
        return bool(self.db.scalar(select(func.count()).select_from(Job).where(Job.user_id == self.user_id, Job.is_sample.is_(True))))

    # ---------------------------------------------------------------- summary
    def summary(self) -> dict:
        profile_id = self._profile_id()
        return {
            "stats": self.stats(profile_id),
            "discovery_trend": self.discovery_trend(),
            "match_distribution": self.match_distribution(profile_id),
            "status_distribution": self.status_distribution(),
            "weekly_applications": self.weekly_applications(),
            "recent_jobs": self._job_rows(profile_id, order_by=(Job.discovered_at.desc(),)),
            "recommended_jobs": self._job_rows(
                profile_id,
                where=(JobMatch.overall_score >= self.s.match_review_threshold, Job.status.not_in(CLOSED_STATUSES)),
                order_by=(JobMatch.overall_score.desc(), Job.discovered_at.desc()),
            ),
            "pending_approvals": self.pending_approvals(profile_id),
            "recent_resumes": self.recent_resumes(),
            "gmail": self.gmail_status(),
            "has_sample_data": self.has_sample_data(),
            "generated_at": datetime.now(UTC),
        }
