"""Projects & Certifications (Step 5).

Request models are strict (unknown fields rejected), so server-controlled columns such as
profile_id, verified_at or created_at can never be set by a client.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator, model_validator

from app.schemas.common import ListItem, LongText, OptStr, Str200, Str300, StrictInput
from app.schemas.profile import _url_or_none

ProjectStatus = Literal["planning", "in_progress", "completed", "archived"]
ProjectCategory = Literal["personal", "academic", "professional", "open_source", "freelance", "hackathon", "other"]
CertStatus = Literal["active", "expiring_soon", "expired", "no_expiry"]
Url = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
SkillName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


def _today() -> date:
    """'Today' in the configured app timezone, matching the rest of CareerPilot."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from app.core.config import get_settings

    return datetime.now(ZoneInfo(get_settings().app_timezone)).date()


def _dedupe(items: list[str]) -> list[str]:
    seen, out = set(), []
    for i in items:
        if i.lower() not in seen:
            seen.add(i.lower())
            out.append(i)
    return out


# ---------------------------------------------------------------- projects
class ProjectIn(StrictInput):
    name: Str200
    role: OptStr | None = None
    description: LongText | None = None
    problem_statement: LongText | None = None
    solution: LongText | None = None
    category: ProjectCategory = "personal"
    status: ProjectStatus = "planning"
    technologies: list[ListItem] = Field(default_factory=list, max_length=40)
    skills: list[SkillName] = Field(default_factory=list, max_length=30, description="Skills demonstrated (linked to the shared catalogue)")
    start_date: date | None = None
    completion_date: date | None = None
    repository_url: Url | None = None
    demo_url: Url | None = None
    documentation_url: Url | None = None
    is_featured: bool = False
    outcomes: list[ListItem] = Field(default_factory=list, max_length=20, description="Measurable outcomes")
    achievements: list[ListItem] = Field(default_factory=list, max_length=20, description="Key achievements")

    @field_validator("repository_url", "demo_url", "documentation_url")
    @classmethod
    def _urls(cls, v: str | None) -> str | None:
        return _url_or_none(v)

    @field_validator("technologies", "skills", "outcomes", "achievements")
    @classmethod
    def _lists(cls, v: list[str]) -> list[str]:
        return _dedupe(v)

    @model_validator(mode="after")
    def _dates(self):
        today = _today()
        if self.start_date and self.completion_date and self.completion_date < self.start_date:
            raise ValueError("Completion date must be on or after the start date.")
        if self.status == "planning" and self.completion_date:
            raise ValueError("A project still in planning can't have a completion date.")
        if self.status in ("in_progress", "completed") and self.start_date and self.start_date > today:
            raise ValueError("A project that has started can't have a start date in the future.")
        if self.completion_date and self.completion_date > today:
            raise ValueError("Completion date can't be in the future.")
        return self


class SkillRef(BaseModel):
    id: uuid.UUID
    name: str


class ProjectOut(BaseModel):
    id: uuid.UUID
    name: str
    role: str | None
    description: str | None
    problem_statement: str | None
    solution: str | None
    category: ProjectCategory
    status: ProjectStatus
    technologies: list[str]
    skills: list[SkillRef]
    start_date: date | None
    completion_date: date | None
    repository_url: str | None
    demo_url: str | None
    documentation_url: str | None
    is_featured: bool
    outcomes: list[str]
    achievements: list[str]
    created_at: datetime
    updated_at: datetime


class ProjectPage(BaseModel):
    items: list[ProjectOut]
    total: int
    limit: int
    offset: int


# ---------------------------------------------------------------- certifications
class CertificationIn(StrictInput):
    name: Str300
    issuer: OptStr | None = None
    credential_id: OptStr | None = None
    issue_date: date | None = None
    expiry_date: date | None = None
    credential_url: Url | None = None
    skills: list[SkillName] = Field(default_factory=list, max_length=30)
    is_verified: bool = Field(default=False, description="Tick only after checking the credential with the issuer yourself")
    verification_note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None

    @field_validator("credential_url")
    @classmethod
    def _url(cls, v: str | None) -> str | None:
        return _url_or_none(v)

    @field_validator("skills")
    @classmethod
    def _lists(cls, v: list[str]) -> list[str]:
        return _dedupe(v)

    @model_validator(mode="after")
    def _dates(self):
        if self.issue_date and self.issue_date > _today():
            raise ValueError("Issue date can't be in the future.")
        if self.issue_date and self.expiry_date and self.expiry_date < self.issue_date:
            raise ValueError("Expiry date must be on or after the issue date.")
        return self


class VerificationIn(StrictInput):
    is_verified: bool
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None


class CertificationOut(BaseModel):
    id: uuid.UUID
    name: str
    issuer: str | None
    credential_id: str | None
    issue_date: date | None
    expiry_date: date | None
    credential_url: str | None
    skills: list[SkillRef]
    is_verified: bool
    verified_at: datetime | None
    verification_note: str | None
    status: CertStatus
    days_until_expiry: int | None
    created_at: datetime
    updated_at: datetime


class CertificationPage(BaseModel):
    items: list[CertificationOut]
    total: int
    limit: int
    offset: int


class PortfolioSummary(BaseModel):
    projects: dict[str, int]
    certifications: dict[str, int]
    expiring_soon_days: int


