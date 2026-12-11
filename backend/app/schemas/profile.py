from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AnyHttpUrl, BaseModel, EmailStr, Field, StringConstraints, TypeAdapter, field_validator, model_validator

from app.schemas.common import ListItem, LongText, OptStr, ORMModel, Str200, Str300, StrictInput

EmploymentType = Literal["full_time", "part_time", "internship", "contract", "freelance"]
Proficiency = Literal["verified", "practical_exposure", "learning"]
Currency = Annotated[str, StringConstraints(pattern=r"^[A-Z]{3}$")]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, max_length=40, pattern=r"^[0-9+()\-.\s]*$")]


_HTTP_URL = TypeAdapter(AnyHttpUrl)


def _check_dates(start: date | None, end: date | None, label: str = "End date") -> None:
    if start and end and end < start:
        raise ValueError(f"{label} must be on or after the start date.")


def _url_or_none(v: str | None) -> str | None:
    if v in (None, ""):
        return None
    _HTTP_URL.validate_python(v)  # raises if not a valid http(s) URL
    return v


# ---------------------------------------------------------------------------
# Core profile
# ---------------------------------------------------------------------------
class EmploymentPreferences(BaseModel):
    employment_types: list[EmploymentType] = Field(default_factory=list)
    work_modes: list[Literal["onsite", "hybrid", "remote"]] = Field(default_factory=list)
    notice_period_days: int | None = Field(default=None, ge=0, le=365)
    willing_to_relocate: bool | None = None
    open_to_work: bool = True


class ProfileUpdate(StrictInput):
    full_name: Str200
    email: EmailStr | None = None
    phone: Phone | None = None
    location: OptStr | None = None
    headline: OptStr | None = None
    summary: LongText | None = None
    preferred_job_titles: list[ListItem] = Field(default_factory=list, max_length=30)
    preferred_locations: list[ListItem] = Field(default_factory=list, max_length=30)
    preferred_industries: list[ListItem] = Field(default_factory=list, max_length=30)
    expected_salary_min: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    expected_salary_max: Decimal | None = Field(default=None, ge=0, max_digits=14, decimal_places=2)
    salary_currency: Currency = "INR"
    employment_preferences: EmploymentPreferences = Field(default_factory=EmploymentPreferences)

    @field_validator("preferred_job_titles", "preferred_locations", "preferred_industries")
    @classmethod
    def _dedupe(cls, v: list[str]) -> list[str]:
        seen: set[str] = set()
        out = []
        for item in v:
            if item.lower() not in seen:
                seen.add(item.lower())
                out.append(item)
        return out

    @model_validator(mode="after")
    def _salary(self):
        if self.expected_salary_min is not None and self.expected_salary_max is not None:
            if self.expected_salary_min > self.expected_salary_max:
                raise ValueError("Minimum expected salary cannot exceed the maximum.")
        return self


# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------
class EducationIn(StrictInput):
    institution: Str300
    degree: Str200
    field_of_study: OptStr | None = None
    start_date: date | None = None
    end_date: date | None = None
    grade: Annotated[str, StringConstraints(max_length=50)] | None = None
    description: LongText | None = None
    sort_order: int = 0

    @model_validator(mode="after")
    def _dates(self):
        _check_dates(self.start_date, self.end_date)
        return self


class EducationOut(ORMModel, EducationIn):
    id: uuid.UUID


class ExperienceIn(StrictInput):
    company: Str300
    title: Str200
    employment_type: EmploymentType = "full_time"
    location: OptStr | None = None
    start_date: date
    end_date: date | None = None
    is_current: bool = False
    description: LongText | None = None
    highlights: list[ListItem] = Field(default_factory=list, max_length=20)
    sort_order: int = 0

    @model_validator(mode="after")
    def _dates(self):
        if self.is_current and self.end_date:
            raise ValueError("A current role cannot have an end date.")
        _check_dates(self.start_date, self.end_date)
        return self


class ExperienceOut(ORMModel, ExperienceIn):
    id: uuid.UUID


class ProjectIn(StrictInput):
    name: Str200
    role: OptStr | None = None
    description: LongText | None = None
    url: Annotated[str, StringConstraints(max_length=500)] | None = None
    technologies: list[ListItem] = Field(default_factory=list, max_length=40)
    highlights: list[ListItem] = Field(default_factory=list, max_length=20)
    start_date: date | None = None
    end_date: date | None = None
    sort_order: int = 0

    @field_validator("url")
    @classmethod
    def _url(cls, v: str | None) -> str | None:
        return _url_or_none(v)

    @model_validator(mode="after")
    def _dates(self):
        _check_dates(self.start_date, self.end_date)
        return self


class ProjectOut(ORMModel, ProjectIn):
    id: uuid.UUID


class CertificationIn(StrictInput):
    name: Str300
    issuer: OptStr | None = None
    issue_date: date | None = None
    expiry_date: date | None = None
    credential_id: OptStr | None = None
    credential_url: Annotated[str, StringConstraints(max_length=500)] | None = None
    sort_order: int = 0

    @field_validator("credential_url")
    @classmethod
    def _url(cls, v: str | None) -> str | None:
        return _url_or_none(v)

    @model_validator(mode="after")
    def _dates(self):
        _check_dates(self.issue_date, self.expiry_date, "Expiry date")
        return self


class CertificationOut(ORMModel, CertificationIn):
    id: uuid.UUID


class AchievementIn(StrictInput):
    title: Str300
    description: LongText | None = None
    achieved_on: date | None = None
    sort_order: int = 0


class AchievementOut(ORMModel, AchievementIn):
    id: uuid.UUID


class ProfileSkillIn(StrictInput):
    skill_name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    category: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    proficiency: Proficiency
    years_experience: Decimal | None = Field(default=None, ge=0, le=60, max_digits=4, decimal_places=1)
    evidence: LongText | None = None


class ProfileSkillOut(ORMModel):
    id: uuid.UUID
    skill_id: uuid.UUID
    skill_name: str
    category: str | None
    proficiency: Proficiency
    years_experience: Decimal | None
    evidence: str | None


class ProfileOut(ORMModel):
    id: uuid.UUID
    full_name: str
    email: str | None
    phone: str | None
    location: str | None
    headline: str | None
    summary: str | None
    preferred_job_titles: list[str]
    preferred_locations: list[str]
    preferred_industries: list[str]
    expected_salary_min: Decimal | None
    expected_salary_max: Decimal | None
    salary_currency: str
    employment_preferences: EmploymentPreferences
    master_resume_path: str | None
    is_sample: bool
    updated_at: datetime
    education: list[EducationOut]
    experience: list[ExperienceOut]
    projects: list[ProjectOut]
    certifications: list[CertificationOut]
    achievements: list[AchievementOut]
    skills: list[ProfileSkillOut]
    completeness: int = Field(description="0-100: how much of the profile is filled in")


class SkillOut(ORMModel):
    id: uuid.UUID
    name: str
    category: str | None
