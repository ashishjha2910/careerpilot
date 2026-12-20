"""Request/response models for JobPilot (Step 7): jobs, import, matching, resumes, approvals, tracker, Gmail.

Requests extend StrictInput (unknown fields rejected), so clients can't set scores, approval timestamps,
file paths or ownership.
"""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

from app.schemas.common import StrictInput
from app.schemas.profile import _url_or_none

Recommendation = Literal["strong_match", "worth_reviewing", "possible", "low_priority"]
TriageStatus = Literal["discovered", "saved", "on_hold"]
TrackerStatus = Literal["interview", "offer_received", "rejected", "on_hold", "withdrawn"]
EventType = Literal["note", "interview_scheduled", "follow_up_set"]
Short = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


# ------------------------------------------------------------------ jobs
class MatchOut(BaseModel):
    overall: float
    skills: float
    experience: float
    location: float
    eligibility: float
    recommendation: Recommendation
    hard_eligibility_passed: bool
    matched: list[dict]
    missing: list[dict]
    reasons: list[str]
    weights: dict
    computed_at: datetime


class JobListItem(BaseModel):
    id: uuid.UUID
    title: str
    company_name: str
    location: str | None
    is_remote: bool
    source: str
    source_name: str
    status: str
    score: float | None
    recommendation: Recommendation | None
    salary_text: str | None
    has_description: bool
    discovered_at: datetime
    posted_at: datetime | None
    application_id: uuid.UUID | None
    is_sample: bool


class JobPage(BaseModel):
    items: list[JobListItem]
    total: int
    limit: int
    offset: int


class JobSkillOut(BaseModel):
    name: str
    requirement: str
    profile_level: str | None


class JobDetail(JobListItem):
    canonical_url: str | None
    application_url: str | None
    description_text: str | None
    description_status: str
    experience_text: str | None
    experience_min_years: float | None
    experience_max_years: float | None
    work_mode: str | None
    degree_required: bool | None
    skills: list[JobSkillOut]
    match: MatchOut | None
    resumes: list[dict]


class ImportIn(StrictInput):
    mode: Literal["text", "url"]
    url: str | None = Field(None, max_length=2000)
    title: Short | None = None
    company_name: Short | None = None
    location: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None
    description: Annotated[str, StringConstraints(max_length=50_000)] | None = None

    _u = field_validator("url")(_url_or_none)

    @model_validator(mode="after")
    def _rules(self) -> ImportIn:
        if self.mode == "url" and not self.url:
            raise ValueError("Enter the job page URL.")
        if self.mode == "text":
            if not (self.title and self.company_name):
                raise ValueError("Title and company are required when pasting a description.")
            if not self.description or len(self.description.strip()) < 50:
                raise ValueError("Paste the job description (at least 50 characters).")
        return self


class ImportOut(BaseModel):
    job_id: uuid.UUID
    created: bool
    duplicate_of: uuid.UUID | None = None
    message: str


class TriageIn(StrictInput):
    status: TriageStatus


# ------------------------------------------------------------------ resumes
class ResumeCreate(StrictInput):
    job_id: uuid.UUID | None = None
    title: Short | None = None


class ResumeSkillIn(StrictInput):
    name: Short


class ResumeEdit(StrictInput):
    """User edits: title, summary, which profile skills to show (and their order), and bullet wording.
    Skills must already be on the profile at practical level or better."""

    title: Short | None = None
    summary: Annotated[str, StringConstraints(max_length=2000)] | None = None
    skills: list[Short] | None = Field(None, max_length=60)
    experience_bullets: dict[int, list[Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]]] | None = None
    project_order: list[Short] | None = Field(None, max_length=10)


class ResumeListItem(BaseModel):
    id: uuid.UUID
    title: str
    version: int
    job_id: uuid.UUID | None
    job_title: str | None
    company_name: str | None
    ats_coverage: float | None
    has_docx: bool
    has_pdf: bool
    created_at: datetime
    updated_at: datetime


class ResumeOut(ResumeListItem):
    content: dict
    ats: dict | None


class AiSummaryIn(StrictInput):
    # The user must confirm they're sending their profile facts (and the job text) to the configured provider.
    consent_to_send: bool

    @field_validator("consent_to_send")
    @classmethod
    def _must_consent(cls, v: bool) -> bool:
        if not v:
            raise ValueError("Confirm that your profile summary, skills and the job text may be sent to the AI provider.")
        return v


class AiSummaryOut(BaseModel):
    suggestion: str
    provider: str
    note: str


# ------------------------------------------------------------------ applications
class PrepareIn(StrictInput):
    job_id: uuid.UUID
    resume_id: uuid.UUID | None = None
    notes: Annotated[str, StringConstraints(max_length=5000)] | None = None


class ApproveIn(StrictInput):
    resume_reviewed: bool
    details_checked: bool

    @model_validator(mode="after")
    def _both(self) -> ApproveIn:
        if not (self.resume_reviewed and self.details_checked):
            raise ValueError("Confirm you've reviewed the resume and checked the job details before approving.")
        return self


class SendBackIn(StrictInput):
    note: Annotated[str, StringConstraints(max_length=2000)] | None = None


class MarkAppliedIn(StrictInput):
    applied_at: datetime | None = None
    # For applications sent before using CareerPilot: records them without the approval step (noted in the timeline).
    applied_outside: bool = False
    note: Annotated[str, StringConstraints(max_length=2000)] | None = None


class StatusIn(StrictInput):
    status: TrackerStatus
    note: Annotated[str, StringConstraints(max_length=2000)] | None = None


class EventIn(StrictInput):
    event_type: EventType
    note: Annotated[str, StringConstraints(max_length=5000)] | None = None
    scheduled_for: datetime | None = None

    @model_validator(mode="after")
    def _rules(self) -> EventIn:
        if self.event_type in ("interview_scheduled", "follow_up_set") and self.scheduled_for is None:
            raise ValueError("Choose a date and time.")
        if self.event_type == "note" and not (self.note or "").strip():
            raise ValueError("Write a note.")
        return self


class ApplicationEventOut(BaseModel):
    id: uuid.UUID
    event_type: str
    from_status: str | None
    to_status: str | None
    note: str | None
    scheduled_for: datetime | None
    occurred_at: datetime


class ApplicationOut(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    job_title: str
    company_name: str
    location: str | None
    application_url: str | None
    status: str
    score: float | None
    resume_id: uuid.UUID | None
    resume_title: str | None
    approved_at: datetime | None
    applied_at: datetime | None
    next_follow_up_at: datetime | None
    notes: str | None
    created_at: datetime
    updated_at: datetime
    events: list[ApplicationEventOut] = []


class BoardColumn(BaseModel):
    key: str
    title: str
    items: list[dict]


class BoardOut(BaseModel):
    columns: list[BoardColumn]


# ------------------------------------------------------------------ Gmail
class GmailConnectOut(BaseModel):
    authorization_url: str


class GmailSyncOut(BaseModel):
    id: uuid.UUID
    status: str
    messages_scanned: int
    jobs_found: int
    jobs_created: int
    duplicates_skipped: int
    error_message: str | None
    started_at: datetime
    finished_at: datetime | None


class GmailStatusOut(BaseModel):
    configured: bool
    connected: bool
    email_address: str | None
    status: str | None
    last_synced_at: datetime | None
    last_error: str | None
    history: list[GmailSyncOut]
    ai_configured: bool
