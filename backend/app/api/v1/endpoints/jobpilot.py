"""JobPilot endpoints (Step 7): jobs, import, Gmail, resumes, approvals, tracker.

Every route uses Current (session + CSRF on unsafe methods) except the Gmail OAuth callback, which Google
reaches by a top-level GET redirect: it resolves the session itself and redirects back to the frontend.
"""

from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, BackgroundTasks, Query, Request, status
from fastapi.responses import FileResponse, RedirectResponse
from pydantic import Field

from app.api.deps import DB, AppSettings, Auth, Client, Current
from app.core.errors import AppError, RateLimitedError
from app.core.rate_limit import Limiter, PersistentRateLimiter
from app.schemas.common import StrictInput
from app.schemas.jobpilot import (
    AiSummaryIn,
    AiSummaryOut,
    ApplicationOut,
    ApproveIn,
    BoardOut,
    EventIn,
    GmailConnectOut,
    GmailStatusOut,
    GmailSyncOut,
    ImportIn,
    ImportOut,
    JobDetail,
    JobPage,
    MarkAppliedIn,
    PrepareIn,
    Recommendation,
    ResumeCreate,
    ResumeEdit,
    ResumeListItem,
    ResumeOut,
    SendBackIn,
    StatusIn,
    TriageIn,
)
from app.services.applications import ApplicationService
from app.services.gmail import GmailService, run_sync_in_background
from app.services.jobs import JobService
from app.services.resumes import ResumeService

router = APIRouter(tags=["jobpilot"])

# Per-user limits on the operations that reach the network or an AI provider.
import_limiter = PersistentRateLimiter("import", 20, 600)
sync_limiter = PersistentRateLimiter("gmail_sync", 6, 3600)
ai_limiter = PersistentRateLimiter("ai", 10, 3600)


def _limit(limiter: Limiter, key: str, what: str) -> None:
    if not limiter.hit(key):
        raise RateLimitedError(f"Too many {what} requests. Please wait a bit and try again.",
                               headers={"Retry-After": str(limiter.retry_after(key))})


class ResumeSelectIn(StrictInput):
    resume_id: uuid.UUID


class SyncIn(StrictInput):
    days: int = Field(14, ge=1, le=60)


# ===================================================================== jobs
@router.get("/jobs", response_model=JobPage, summary="Your job inventory with match scores")
def list_jobs(
    current: Current, db: DB, settings: AppSettings,
    q: str | None = Query(None, max_length=100),
    status_: str | None = Query(None, alias="status", max_length=30),
    source: str | None = Query(None, max_length=40),
    recommendation: Recommendation | None = None,
    min_score: float | None = Query(None, ge=0, le=100),
    remote: bool | None = None,
    include_closed: bool = False,
    sort: Literal["score", "newest", "company"] = "score",
    limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
):
    return JobService(db, current.user, settings).list_jobs(
        q=q, status=status_, source=source, recommendation=recommendation, min_score=min_score, remote=remote,
        include_closed=include_closed, sort=sort, limit=limit, offset=offset)


@router.post("/jobs/import", response_model=ImportOut, summary="Import a job from pasted text or a public page URL")
def import_job(body: ImportIn, current: Current, db: DB, settings: AppSettings, client: Client):
    _limit(import_limiter, f"import:{current.user.id}", "import")
    result = JobService(db, current.user, settings).import_job(
        mode=body.mode, url=body.url, title=body.title, company=body.company_name, location=body.location,
        description=body.description, ip=client.ip)
    db.commit()
    return result


@router.post("/jobs/rescore", summary="Recalculate match scores after profile changes")
def rescore(current: Current, db: DB, settings: AppSettings, client: Client):
    count = JobService(db, current.user, settings).rescore_all(client.ip)
    db.commit()
    return {"rescored": count}


@router.get("/jobs/{job_id}", response_model=JobDetail)
def get_job(job_id: uuid.UUID, current: Current, db: DB, settings: AppSettings):
    svc = JobService(db, current.user, settings)
    return svc.detail(svc.get(job_id))


@router.put("/jobs/{job_id}/status", response_model=JobDetail, summary="Save, hold or un-save a job")
def triage_job(job_id: uuid.UUID, body: TriageIn, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = JobService(db, current.user, settings)
    job = svc.triage(job_id, body.status, client.ip)
    db.commit()
    return svc.detail(job)


@router.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(job_id: uuid.UUID, current: Current, db: DB, settings: AppSettings, client: Client):
    JobService(db, current.user, settings).delete(job_id, client.ip)
    db.commit()


# ===================================================================== Gmail
@router.get("/integrations/gmail", response_model=GmailStatusOut, summary="Gmail connection and sync history")
def gmail_status(current: Current, db: DB, settings: AppSettings):
    return GmailService(db, current.user, settings).status()


@router.post("/integrations/gmail/connect", response_model=GmailConnectOut, summary="Start the read-only Google sign-in")
def gmail_connect(current: Current, db: DB, settings: AppSettings, client: Client):
    url = GmailService(db, current.user, settings).start_connect(client.ip)
    db.commit()
    return {"authorization_url": url}


@router.get("/integrations/gmail/callback", include_in_schema=False)
def gmail_callback(request: Request, db: DB, settings: AppSettings, auth: Auth, client: Client,
                   state: str | None = Query(None, max_length=200), code: str | None = Query(None, max_length=2000),
                   error: str | None = Query(None, max_length=200)):
    frontend = (settings.cors_origin_list or ["http://localhost:5173"])[0].rstrip("/")
    try:
        session = auth.resolve(request.cookies.get(settings.session_cookie_name))
    except AppError:
        return RedirectResponse(f"{frontend}/integrations?gmail=signin", status_code=status.HTTP_303_SEE_OTHER)
    try:
        result = GmailService(db, session.user, settings).finish_connect(state, code, error, client.ip)
    except AppError:
        result = "failed"
    db.commit()
    return RedirectResponse(f"{frontend}/integrations?gmail={result}", status_code=status.HTTP_303_SEE_OTHER)


@router.post("/integrations/gmail/disconnect", status_code=status.HTTP_204_NO_CONTENT)
def gmail_disconnect(current: Current, db: DB, settings: AppSettings, client: Client):
    GmailService(db, current.user, settings).disconnect(client.ip)
    db.commit()


@router.post("/integrations/gmail/sync", response_model=GmailSyncOut, status_code=status.HTTP_202_ACCEPTED,
             summary="Start scanning recent job-alert emails (runs in the background; poll the returned sync)")
def gmail_sync(current: Current, db: DB, settings: AppSettings, client: Client, background: BackgroundTasks,
               body: SyncIn | None = None):
    _limit(sync_limiter, f"sync:{current.user.id}", "sync")
    svc = GmailService(db, current.user, settings)
    hist = svc.start_sync((body or SyncIn()).days)
    background.add_task(run_sync_in_background, current.user.id, hist.id, settings, client.ip)
    return svc.get_sync(hist.id)


@router.get("/integrations/gmail/syncs/{sync_id}", response_model=GmailSyncOut, summary="Progress of one Gmail sync")
def gmail_sync_status(sync_id: uuid.UUID, current: Current, db: DB, settings: AppSettings):
    return GmailService(db, current.user, settings).get_sync(sync_id)


# ===================================================================== resumes
@router.get("/resumes", response_model=list[ResumeListItem])
def list_resumes(current: Current, db: DB, settings: AppSettings, job_id: uuid.UUID | None = None):
    return ResumeService(db, current.user, settings).list_resumes(job_id)


@router.post("/resumes", response_model=ResumeOut, status_code=status.HTTP_201_CREATED,
             summary="Generate a resume from your profile (optionally tailored to a job)")
def create_resume(body: ResumeCreate, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = ResumeService(db, current.user, settings)
    r = svc.generate(body.job_id, body.title, client.ip)
    db.commit()
    db.refresh(r)
    return svc.serialize(r)


@router.get("/resumes/{resume_id}", response_model=ResumeOut)
def get_resume(resume_id: uuid.UUID, current: Current, db: DB, settings: AppSettings):
    svc = ResumeService(db, current.user, settings)
    return svc.serialize(svc.get(resume_id))


@router.put("/resumes/{resume_id}", response_model=ResumeOut)
def update_resume(resume_id: uuid.UUID, body: ResumeEdit, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = ResumeService(db, current.user, settings)
    r = svc.update(resume_id, body, client.ip)
    db.commit()
    db.refresh(r)
    return svc.serialize(r)


@router.delete("/resumes/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(resume_id: uuid.UUID, current: Current, db: DB, settings: AppSettings, client: Client):
    ResumeService(db, current.user, settings).delete(resume_id, client.ip)
    db.commit()


@router.get("/resumes/{resume_id}/download", summary="Download as DOCX or PDF")
def download_resume(resume_id: uuid.UUID, current: Current, db: DB, settings: AppSettings, client: Client,
                    fmt: Literal["docx", "pdf"] = Query("pdf", alias="format")):
    path, filename, media = ResumeService(db, current.user, settings).export(resume_id, fmt, client.ip)
    db.commit()
    return FileResponse(path, media_type=media, filename=filename, headers={"Cache-Control": "no-store"})


@router.post("/resumes/{resume_id}/ai-summary", response_model=AiSummaryOut,
             summary="Optional: ask the configured AI for a summary suggestion (nothing is saved)")
def ai_summary(resume_id: uuid.UUID, body: AiSummaryIn, current: Current, db: DB, settings: AppSettings, client: Client):
    _limit(ai_limiter, f"ai:{current.user.id}", "AI")
    out = ResumeService(db, current.user, settings).ai_summary(resume_id, client.ip)
    db.commit()
    return out


# ===================================================================== approvals + tracker
def _app_out(svc: ApplicationService, db, a) -> dict:
    db.commit()
    db.refresh(a)
    return svc.serialize(a)


@router.get("/applications/approvals", response_model=list[ApplicationOut], summary="Applications waiting for your approval")
def approvals(current: Current, db: DB, settings: AppSettings):
    return ApplicationService(db, current.user, settings).approvals()


@router.get("/applications/board", response_model=BoardOut, summary="Tracker columns")
def board(current: Current, db: DB, settings: AppSettings):
    return ApplicationService(db, current.user, settings).board()


@router.post("/applications", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED,
             summary="Prepare an application for your approval (nothing is sent)")
def prepare(body: PrepareIn, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = ApplicationService(db, current.user, settings)
    return _app_out(svc, db, svc.prepare(body.job_id, body.resume_id, body.notes, client.ip))


@router.get("/applications/{app_id}", response_model=ApplicationOut)
def get_application(app_id: uuid.UUID, current: Current, db: DB, settings: AppSettings):
    svc = ApplicationService(db, current.user, settings)
    return svc.serialize(svc.get(app_id))


@router.put("/applications/{app_id}/resume", response_model=ApplicationOut)
def set_resume(app_id: uuid.UUID, body: ResumeSelectIn, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = ApplicationService(db, current.user, settings)
    return _app_out(svc, db, svc.set_resume(app_id, body.resume_id, client.ip))


@router.post("/applications/{app_id}/approve", response_model=ApplicationOut,
             summary="Approve after reviewing (you still apply on the employer's site yourself)")
def approve(app_id: uuid.UUID, body: ApproveIn, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = ApplicationService(db, current.user, settings)
    return _app_out(svc, db, svc.approve(app_id, client.ip))


@router.post("/applications/{app_id}/send-back", response_model=ApplicationOut)
def send_back(app_id: uuid.UUID, body: SendBackIn, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = ApplicationService(db, current.user, settings)
    return _app_out(svc, db, svc.send_back(app_id, body.note, client.ip))


@router.post("/applications/{app_id}/applied", response_model=ApplicationOut, summary="Record that you applied")
def mark_applied(app_id: uuid.UUID, body: MarkAppliedIn, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = ApplicationService(db, current.user, settings)
    return _app_out(svc, db, svc.mark_applied(app_id, body.applied_at, body.applied_outside, body.note, client.ip))


@router.put("/applications/{app_id}/status", response_model=ApplicationOut)
def set_status(app_id: uuid.UUID, body: StatusIn, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = ApplicationService(db, current.user, settings)
    return _app_out(svc, db, svc.set_status(app_id, body.status, body.note, client.ip))


@router.post("/applications/{app_id}/events", response_model=ApplicationOut, status_code=status.HTTP_201_CREATED)
def add_event(app_id: uuid.UUID, body: EventIn, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = ApplicationService(db, current.user, settings)
    return _app_out(svc, db, svc.add_event(app_id, body.event_type, body.note, body.scheduled_for, client.ip))
