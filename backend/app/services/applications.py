"""Approval Center and application tracker (Step 7).

Nothing is ever submitted for the user. The flow is:
  prepare (awaiting_approval) → approve (checklist confirmed; approved_at set) → the user applies on the
  employer's site themselves → mark applied → interview / offer_received / rejected / on_hold / withdrawn.
"Send back" returns a prepared application to saved. Applications made before CareerPilot can be recorded with
applied_outside=true, which is noted in the timeline instead of pretending an approval happened.

The job's status mirrors its application's status so the inventory, dashboard and tracker agree.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.database.models import Application, ApplicationEvent, Job, JobMatch, Resume, User
from app.services import audit

POST_APPLY = {"applied", "interview", "offer_received", "rejected", "on_hold", "withdrawn"}
NEEDS_APPLIED_AT = {"interview", "offer_received"}
CLOSED = {"rejected", "withdrawn", "on_hold"}


class ApplicationService:
    def __init__(self, db: Session, user: User, settings: Settings):
        self.db = db
        self.user = user
        self.settings = settings

    def _audit(self, action: str, app_id: uuid.UUID, ip: str | None, **details) -> None:
        audit.record(self.db, action, user_id=self.user.id, entity_type="application", entity_id=app_id, ip_address=ip,
                     details=details or None)

    # ------------------------------------------------------------------ lookups
    def get(self, app_id: uuid.UUID) -> Application:
        a = self.db.scalar(select(Application).where(Application.id == app_id, Application.user_id == self.user.id))
        if a is None:
            raise NotFoundError("Application not found.")
        return a

    def _job(self, job_id: uuid.UUID) -> Job:
        job = self.db.scalar(select(Job).where(Job.id == job_id, Job.user_id == self.user.id))
        if job is None:
            raise NotFoundError("Job not found.")
        return job

    def _resume(self, resume_id: uuid.UUID) -> Resume:
        r = self.db.scalar(select(Resume).where(Resume.id == resume_id, Resume.user_id == self.user.id))
        if r is None:
            raise NotFoundError("Resume not found.")
        return r

    def _event(self, a: Application, event_type: str, *, from_status: str | None = None, to_status: str | None = None,
               note: str | None = None, scheduled_for: datetime | None = None, meta: dict | None = None) -> None:
        self.db.add(ApplicationEvent(application_id=a.id, event_type=event_type, from_status=from_status, to_status=to_status,
                                     note=note, scheduled_for=scheduled_for, event_metadata=meta or {},
                                     occurred_at=datetime.now(UTC)))

    def _move(self, a: Application, to: str, note: str | None = None, meta: dict | None = None) -> None:
        if a.status == to:
            return
        self._event(a, "status_change", from_status=a.status, to_status=to, note=note, meta=meta)
        a.status = to
        a.job.status = to

    # ------------------------------------------------------------------ serialization
    def _score(self, job_id: uuid.UUID) -> float | None:
        v = self.db.scalar(select(JobMatch.overall_score).where(JobMatch.job_id == job_id).order_by(JobMatch.computed_at.desc()).limit(1))
        return float(v) if v is not None else None

    def serialize(self, a: Application, with_events: bool = True) -> dict:
        resume = self.db.get(Resume, a.resume_id) if a.resume_id else None
        out = {
            "id": a.id, "job_id": a.job_id, "job_title": a.job.title, "company_name": a.job.company_name,
            "location": a.job.location, "application_url": a.job.application_url, "status": a.status,
            "score": self._score(a.job_id), "resume_id": a.resume_id, "resume_title": resume.title if resume else None,
            "approved_at": a.approved_at, "applied_at": a.applied_at, "next_follow_up_at": a.next_follow_up_at,
            "notes": a.notes, "created_at": a.created_at, "updated_at": a.updated_at, "events": [],
        }
        if with_events:
            out["events"] = [{"id": e.id, "event_type": e.event_type, "from_status": e.from_status, "to_status": e.to_status,
                              "note": e.note, "scheduled_for": e.scheduled_for, "occurred_at": e.occurred_at}
                             for e in sorted(a.events, key=lambda e: e.occurred_at, reverse=True)]
        return out

    # ------------------------------------------------------------------ approval flow
    def prepare(self, job_id: uuid.UUID, resume_id: uuid.UUID | None, notes: str | None, ip: str | None) -> Application:
        job = self._job(job_id)
        resume = self._resume(resume_id) if resume_id else None
        if resume is not None and resume.job_id not in (None, job.id):
            raise ValidationFailedError("That resume was tailored for a different job.")
        if resume is None:  # default to the newest resume tailored for this job, if any
            resume = self.db.scalar(select(Resume).where(Resume.user_id == self.user.id, Resume.job_id == job.id,
                                                         Resume.kind == "resume").order_by(Resume.version.desc()).limit(1))
        a = self.db.scalar(select(Application).where(Application.job_id == job.id))
        if a is not None:
            if a.status != "saved":
                raise ConflictError("This job already has an application in progress.", details={"application_id": str(a.id)})
            a.resume_id = resume.id if resume else a.resume_id
            a.notes = notes if notes is not None else a.notes
            a.approved_at = None
            self._move(a, "awaiting_approval", note="Prepared again for approval")
        else:
            a = Application(user_id=self.user.id, job_id=job.id, resume_id=resume.id if resume else None, status="awaiting_approval",
                            notes=notes)
            a.job = job
            self.db.add(a)
            self.db.flush()
            self._event(a, "status_change", from_status=None, to_status="awaiting_approval", note="Prepared for approval")
            job.status = "awaiting_approval"
        if resume is not None:
            self._event(a, "document_attached", note=f"Resume: {resume.title} (v{resume.version})", meta={"resume_id": str(resume.id)})
        self.db.flush()
        self._audit("application.prepare", a.id, ip, job_id=str(job.id))
        return a

    def set_resume(self, app_id: uuid.UUID, resume_id: uuid.UUID, ip: str | None) -> Application:
        a = self.get(app_id)
        if a.status not in ("awaiting_approval", "saved"):
            raise ValidationFailedError("The resume can only be changed before the application is sent.")
        resume = self._resume(resume_id)
        if resume.job_id not in (None, a.job_id):
            raise ValidationFailedError("That resume was tailored for a different job.")
        a.resume_id = resume.id
        a.approved_at = None  # a different document needs a fresh approval
        self._event(a, "document_attached", note=f"Resume: {resume.title} (v{resume.version})", meta={"resume_id": str(resume.id)})
        self._audit("application.resume", a.id, ip)
        return a

    def approve(self, app_id: uuid.UUID, ip: str | None) -> Application:
        a = self.get(app_id)
        if a.status != "awaiting_approval":
            raise ValidationFailedError("Only applications awaiting approval can be approved.")
        if a.resume_id is None:
            raise ValidationFailedError("Attach a resume before approving.")
        if a.approved_at is not None:
            return a
        a.approved_at = datetime.now(UTC)
        self._event(a, "note", note="Approved by you. Apply on the employer's site, then mark it as applied.")
        self._audit("application.approve", a.id, ip)
        return a

    def send_back(self, app_id: uuid.UUID, note: str | None, ip: str | None) -> Application:
        a = self.get(app_id)
        if a.status != "awaiting_approval":
            raise ValidationFailedError("Only applications awaiting approval can be sent back.")
        a.approved_at = None
        self._move(a, "saved", note=note or "Sent back for changes")
        self._audit("application.send_back", a.id, ip)
        return a

    def mark_applied(self, app_id: uuid.UUID, applied_at: datetime | None, applied_outside: bool, note: str | None,
                     ip: str | None) -> Application:
        a = self.get(app_id)
        if a.status not in ("awaiting_approval", "saved"):
            raise ValidationFailedError("This application is already marked as applied.")
        if a.approved_at is None and not applied_outside:
            raise ValidationFailedError("Approve the application first (or record it as applied outside CareerPilot).")
        now = datetime.now(UTC)
        when = applied_at or now
        if when.tzinfo is None:
            when = when.replace(tzinfo=UTC)
        if when > now + timedelta(minutes=5):
            raise ValidationFailedError("The application date can't be in the future.")
        a.applied_at = when
        meta = {"applied_outside": True} if applied_outside and a.approved_at is None else {}
        self._move(a, "applied", note=note or ("Recorded as applied outside CareerPilot" if meta else "Marked as applied by you"), meta=meta)
        self._audit("application.applied", a.id, ip, outside=bool(meta))
        return a

    def set_status(self, app_id: uuid.UUID, status: str, note: str | None, ip: str | None) -> Application:
        a = self.get(app_id)
        if status in NEEDS_APPLIED_AT and a.applied_at is None:
            raise ValidationFailedError("Mark the application as applied first.")
        if status in ("rejected",) and a.status not in POST_APPLY:
            raise ValidationFailedError("An application can only be rejected after it was sent.")
        if a.status == status:
            return a
        if a.status == "awaiting_approval":
            a.approved_at = None
        self._move(a, status, note=note)
        self._audit("application.status", a.id, ip, status=status)
        return a

    def add_event(self, app_id: uuid.UUID, event_type: str, note: str | None, scheduled_for: datetime | None,
                  ip: str | None) -> Application:
        a = self.get(app_id)
        if scheduled_for is not None and scheduled_for.tzinfo is None:
            scheduled_for = scheduled_for.replace(tzinfo=UTC)
        if event_type == "follow_up_set":
            a.next_follow_up_at = scheduled_for
        self._event(a, event_type, note=(note or "").strip() or None, scheduled_for=scheduled_for)
        self._audit("application.event", a.id, ip, event_type=event_type)
        return a

    # ------------------------------------------------------------------ views
    def approvals(self) -> list[dict]:
        apps = self.db.scalars(select(Application).where(Application.user_id == self.user.id, Application.status == "awaiting_approval")
                               .order_by(Application.approved_at.is_not(None), Application.created_at))
        return [self.serialize(a, with_events=False) for a in apps]

    def board(self) -> dict:
        apps = list(self.db.scalars(select(Application).where(Application.user_id == self.user.id).order_by(Application.updated_at.desc())))
        app_job_ids = {a.job_id for a in apps}
        saved_jobs = [j for j in self.db.scalars(
            select(Job).where(Job.user_id == self.user.id, Job.status.in_(("saved", "resume_ready"))).order_by(Job.updated_at.desc()))
            if j.id not in app_job_ids]

        def card(a: Application) -> dict:
            return {"kind": "application", **self.serialize(a, with_events=False)}

        columns = [
            ("saved", "Saved", [{"kind": "job", "id": j.id, "job_id": j.id, "job_title": j.title, "company_name": j.company_name,
                                 "location": j.location, "status": j.status, "score": self._score(j.id)} for j in saved_jobs]
             + [card(a) for a in apps if a.status == "saved"]),
            ("awaiting_approval", "Awaiting approval", [card(a) for a in apps if a.status == "awaiting_approval" and a.approved_at is None]),
            ("ready", "Approved — apply yourself", [card(a) for a in apps if a.status == "awaiting_approval" and a.approved_at is not None]),
            ("applied", "Applied", [card(a) for a in apps if a.status == "applied"]),
            ("interview", "Interview", [card(a) for a in apps if a.status == "interview"]),
            ("offer_received", "Offer", [card(a) for a in apps if a.status == "offer_received"]),
            ("closed", "Closed", [card(a) for a in apps if a.status in CLOSED]),
        ]
        return {"columns": [{"key": k, "title": t, "items": items} for k, t, items in columns]}
