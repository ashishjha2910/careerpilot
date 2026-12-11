from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator

from app.schemas.common import ListItem, LongText, ORMModel, Str200, StrictInput

Importance = Literal["required", "optional"]
Level = Literal["learning", "practical_exposure", "verified"]
GoalStatus = Literal["exploring", "active", "paused", "achieved", "archived"]
SkillName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]


def _dedupe(items: list[str]) -> list[str]:
    seen, out = set(), []
    for i in items:
        if i.lower() not in seen:
            seen.add(i.lower())
            out.append(i)
    return out


class GoalSkillIn(StrictInput):
    skill_name: SkillName
    category: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    importance: Importance = "required"
    required_level: Level = "practical_exposure"
    notes: LongText | None = None


class GoalIn(StrictInput):
    title: Str200
    description: LongText | None = None
    priority: int = Field(default=3, ge=1, le=5, description="1 = highest")
    status: GoalStatus = "active"
    target_date: date | None = None
    preferred_locations: list[ListItem] = Field(default_factory=list, max_length=30)
    min_experience_years: Decimal | None = Field(default=None, ge=0, le=50, max_digits=4, decimal_places=1)
    experience_notes: LongText | None = None
    certification_recommendations: list[ListItem] = Field(default_factory=list, max_length=30)

    @field_validator("preferred_locations", "certification_recommendations")
    @classmethod
    def _dedupe_lists(cls, v: list[str]) -> list[str]:
        return _dedupe(v)


class GoalCreate(GoalIn):
    skills: list[GoalSkillIn] = Field(default_factory=list, max_length=80)
    make_primary: bool = False


class GoalFromTemplate(StrictInput):
    template_key: Annotated[str, StringConstraints(max_length=60)]
    make_primary: bool = False


class GoalSkillsReplace(StrictInput):
    skills: list[GoalSkillIn] = Field(max_length=80)

    @field_validator("skills")
    @classmethod
    def _unique(cls, v: list[GoalSkillIn]) -> list[GoalSkillIn]:
        names = [s.skill_name.lower() for s in v]
        if len(names) != len(set(names)):
            raise ValueError("Each skill can only be listed once per goal.")
        return v


class GoalSkillOut(BaseModel):
    id: uuid.UUID
    skill_id: uuid.UUID
    skill_name: str
    category: str | None
    importance: Importance
    required_level: Level
    current_level: Literal["none", "learning", "practical_exposure", "verified"]
    gap: int
    notes: str | None


class Coverage(BaseModel):
    required_total: int
    required_met: int
    percent: int
    high_gaps: int


class GoalOut(ORMModel):
    id: uuid.UUID
    title: str
    description: str | None
    priority: int
    status: GoalStatus
    is_primary: bool
    target_date: date | None
    preferred_locations: list[str]
    min_experience_years: Decimal | None
    experience_notes: str | None
    certification_recommendations: list[str]
    template_key: str | None
    created_at: datetime
    updated_at: datetime
    skills: list[GoalSkillOut]
    coverage: Coverage
    roadmap_count: int


class GoalTemplateOut(BaseModel):
    key: str
    title: str
    description: str
    min_experience_years: float
    required: list[dict]
    optional: list[dict]
    certifications: list[str]
    roadmap_template: str | None
    already_added: bool


class GoalComparison(BaseModel):
    goal_id: uuid.UUID
    title: str
    priority: int
    is_primary: bool
    coverage: Coverage
    gaps_by_severity: dict[str, int]
    remaining_roadmap_hours: float | None
    estimated_completion: date | None
    skills: dict[str, str]  # skill name -> severity
