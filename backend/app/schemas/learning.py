from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import AnyHttpUrl, BaseModel, Field, StringConstraints, TypeAdapter, field_validator, model_validator

from app.schemas.common import LongText, ORMModel, Str200, Str300, StrictInput

PathStatus = Literal["draft", "active", "paused", "completed", "archived"]
TaskType = Literal["learn", "read", "watch", "practice", "exercise", "project", "assessment", "milestone"]
TaskStatus = Literal["todo", "in_progress", "completed", "skipped", "deferred"]
ResourceType = Literal["documentation", "course", "video", "article", "repository", "lab", "exercise", "certification_prep", "book", "other"]
Difficulty = Literal["beginner", "intermediate", "advanced"]
Cost = Literal["free", "free_tier", "paid", "unknown"]
ResourceStatus = Literal["not_started", "in_progress", "completed"]
Topic = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
SkillName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
_HTTP_URL = TypeAdapter(AnyHttpUrl)


# ---------------------------------------------------------------- roadmaps
class RoadmapSettings(StrictInput):
    title: Str200
    description: LongText | None = None
    hours_per_week: Decimal = Field(default=Decimal("7"), gt=0, le=80, max_digits=4, decimal_places=1)
    study_days: list[int] = Field(default_factory=lambda: [1, 2, 3, 4, 5], min_length=1, max_length=7)
    start_date: date | None = None
    target_end_date: date | None = None
    goal_id: uuid.UUID | None = None

    @field_validator("study_days")
    @classmethod
    def _days(cls, v: list[int]) -> list[int]:
        if any(d < 1 or d > 7 for d in v):
            raise ValueError("Study days are ISO weekdays 1 (Mon) to 7 (Sun).")
        return sorted(set(v))

    @model_validator(mode="after")
    def _dates(self):
        if self.start_date and self.target_end_date and self.target_end_date < self.start_date:
            raise ValueError("Target end date must be on or after the start date.")
        return self


class RoadmapCreate(StrictInput):
    """mode=template: copy a predefined template. mode=from_goal: build from the goal's current gaps.
    mode=blank: empty roadmap. All three start as a draft that the user must activate."""

    mode: Literal["template", "from_goal", "blank"]
    template_key: Annotated[str, StringConstraints(max_length=60)] | None = None
    goal_id: uuid.UUID | None = None
    title: Str200 | None = None
    hours_per_week: Decimal | None = Field(default=None, gt=0, le=80, max_digits=4, decimal_places=1)
    study_days: list[int] | None = None

    @model_validator(mode="after")
    def _mode(self):
        if self.mode == "template" and not self.template_key:
            raise ValueError("template_key is required for mode=template.")
        if self.mode == "from_goal" and not self.goal_id:
            raise ValueError("goal_id is required for mode=from_goal.")
        if self.mode == "blank" and not self.title:
            raise ValueError("title is required for a blank roadmap.")
        if self.study_days is not None and (not self.study_days or any(d < 1 or d > 7 for d in self.study_days)):
            raise ValueError("Study days are ISO weekdays 1 (Mon) to 7 (Sun).")
        return self


class PhaseIn(StrictInput):
    title: Str200
    description: LongText | None = None


class ModuleIn(StrictInput):
    title: Str200
    description: LongText | None = None
    topic: Topic | None = None
    skill_name: SkillName | None = None


class TaskIn(StrictInput):
    title: Str300
    description: LongText | None = None
    topic: Topic | None = None
    task_type: TaskType = "learn"
    skill_name: SkillName | None = None
    estimated_minutes: int = Field(default=60, ge=1, le=6000)
    is_milestone: bool = False
    notes: LongText | None = None
    resource_ids: list[uuid.UUID] = Field(default_factory=list, max_length=20)


class TaskStatusIn(StrictInput):
    status: TaskStatus
    deferred_until: date | None = None
    force: bool = Field(default=False, description="Complete even if prerequisites are unfinished")

    @model_validator(mode="after")
    def _defer(self):
        if self.status != "deferred" and self.deferred_until is not None:
            raise ValueError("deferred_until only applies when deferring a task.")
        return self


class TaskNotesIn(StrictInput):
    notes: LongText | None = None


class ReorderIn(StrictInput):
    level: Literal["phases", "modules", "tasks"]
    parent_id: uuid.UUID
    ordered_ids: list[uuid.UUID] = Field(min_length=1, max_length=500)


class PrerequisitesIn(StrictInput):
    prerequisite_ids: list[uuid.UUID] = Field(max_length=30)


class ResourceRef(BaseModel):
    id: uuid.UUID
    title: str
    url: str
    resource_type: str
    status: str


class TaskOut(BaseModel):
    id: uuid.UUID
    module_id: uuid.UUID
    title: str
    description: str | None
    topic: str | None
    task_type: TaskType
    skill_id: uuid.UUID | None
    skill_name: str | None
    estimated_minutes: int
    spent_minutes: int
    status: TaskStatus
    deferred_until: date | None
    is_milestone: bool
    is_custom: bool
    notes: str | None
    sort_order: int
    started_at: datetime | None
    completed_at: datetime | None
    prerequisite_ids: list[uuid.UUID]
    blocked_by: list[uuid.UUID]
    resources: list[ResourceRef]
    planned_start: date | None = None


class ModuleOut(BaseModel):
    id: uuid.UUID
    phase_id: uuid.UUID
    title: str
    description: str | None
    topic: str | None
    skill_id: uuid.UUID | None
    skill_name: str | None
    sort_order: int
    tasks: list[TaskOut]
    progress: dict[str, int]


class PhaseOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    sort_order: int
    modules: list[ModuleOut]
    progress: dict[str, int]


class PlanSummary(BaseModel):
    daily_capacity_minutes: int
    remaining_minutes: int
    estimated_completion: date | None
    target_end_date: date | None
    on_track: bool | None
    unschedulable_task_ids: list[uuid.UUID]
    truncated: bool
    is_estimate: Literal[True] = True


class RoadmapListItem(BaseModel):
    id: uuid.UUID
    title: str
    status: PathStatus
    source: str
    goal_id: uuid.UUID | None
    goal_title: str | None
    hours_per_week: Decimal
    progress: dict[str, int]
    spent_minutes: int
    estimated_completion: date | None
    updated_at: datetime


class RoadmapOut(BaseModel):
    id: uuid.UUID
    title: str
    description: str | None
    status: PathStatus
    source: str
    template_key: str | None
    goal_id: uuid.UUID | None
    goal_title: str | None
    hours_per_week: Decimal
    study_days: list[int]
    start_date: date | None
    target_end_date: date | None
    activated_at: datetime | None
    paused_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime
    phases: list[PhaseOut]
    progress: dict[str, int]
    spent_minutes: int
    plan: PlanSummary


class PlannedItem(BaseModel):
    task_id: uuid.UUID
    title: str
    minutes: int
    task_type: str
    status: str
    phase: str
    module: str
    roadmap_id: uuid.UUID
    roadmap_title: str


class PlanDay(BaseModel):
    date: date
    minutes: int
    items: list[PlannedItem]


class PlanWeek(BaseModel):
    week_start: date
    minutes: int
    task_count: int


class Milestone(BaseModel):
    task_id: uuid.UUID
    title: str
    phase: str
    estimated_date: date | None
    status: str


class PlanOut(BaseModel):
    roadmap_id: uuid.UUID
    status: PathStatus
    summary: PlanSummary
    days: list[PlanDay]
    weeks: list[PlanWeek]
    months: list[dict]
    milestones: list[Milestone]


class TodayOut(BaseModel):
    date: date
    planned: list[PlannedItem]
    in_progress: list[PlannedItem]
    minutes_logged_today: int
    minutes_logged_this_week: int
    streak_days: int
    active_roadmaps: int


# ---------------------------------------------------------------- study sessions
class StudySessionIn(StrictInput):
    duration_minutes: int = Field(ge=1, le=1440)
    started_at: datetime | None = None
    task_id: uuid.UUID | None = None
    resource_id: uuid.UUID | None = None
    skill_name: SkillName | None = None
    notes: LongText | None = None
    source: Literal["manual", "timer"] = "manual"

    @field_validator("started_at")
    @classmethod
    def _past(cls, v: datetime | None) -> datetime | None:
        if v is not None and v.tzinfo is None:
            raise ValueError("started_at must include a timezone offset.")
        return v


class StudySessionOut(ORMModel):
    id: uuid.UUID
    task_id: uuid.UUID | None
    task_title: str | None = None
    path_id: uuid.UUID | None
    resource_id: uuid.UUID | None
    skill_id: uuid.UUID | None
    started_at: datetime
    duration_minutes: int
    notes: str | None
    source: str
    is_sample: bool


# ---------------------------------------------------------------- resources
class ResourceIn(StrictInput):
    title: Str300
    url: Annotated[str, StringConstraints(strip_whitespace=True, min_length=8, max_length=2000)]
    description: LongText | None = None
    provider: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    resource_type: ResourceType = "documentation"
    difficulty: Difficulty | None = None
    cost: Cost = "unknown"
    cost_verified: bool = Field(default=False, description="Tick only after checking the price yourself")
    cost_notes: Annotated[str, StringConstraints(max_length=300)] | None = None
    estimated_minutes: int | None = Field(default=None, ge=1, le=60000)
    topic: Topic | None = None
    skill_name: SkillName | None = None
    status: ResourceStatus = "not_started"
    bookmarked: bool = False
    rating: int | None = Field(default=None, ge=1, le=5)
    notes: LongText | None = None
    check_link: bool = Field(default=False, description="Check the URL is reachable before saving")

    @field_validator("url")
    @classmethod
    def _url(cls, v: str) -> str:
        parsed = _HTTP_URL.validate_python(v)
        if parsed.username or parsed.password:
            raise ValueError("URLs with embedded credentials are not allowed.")
        return v


class ResourceOut(ORMModel):
    id: uuid.UUID
    title: str
    url: str
    description: str | None
    provider: str | None
    resource_type: str
    difficulty: str | None
    cost: str
    cost_verified_at: datetime | None
    cost_notes: str | None
    estimated_minutes: int | None
    topic: str | None
    skill_id: uuid.UUID | None
    skill_name: str | None
    status: str
    bookmarked: bool
    rating: int | None
    notes: str | None
    catalog_key: str | None
    link_status: str
    link_http_status: int | None
    link_checked_at: datetime | None
    completed_at: datetime | None
    is_sample: bool
    created_at: datetime
    linked_task_count: int = 0


class ResourcePage(BaseModel):
    items: list[ResourceOut]
    total: int
    limit: int
    offset: int


class CatalogItemOut(BaseModel):
    key: str
    title: str
    url: str
    provider: str
    resource_type: str
    difficulty: str
    cost: str
    cost_notes: str
    skill: str
    topic: str
    estimated_minutes: int | None
    verified_on: str
    resource_id: uuid.UUID | None


class LinkCheckOut(BaseModel):
    status: str
    http_status: int | None
    final_url: str
    detail: str
    checked_at: datetime


# ---------------------------------------------------------------- gap analysis
class GapResource(BaseModel):
    id: uuid.UUID
    title: str
    url: str
    status: str


class GapTask(BaseModel):
    id: uuid.UUID
    title: str
    status: str
    roadmap_id: uuid.UUID


class GapRowOut(BaseModel):
    skill_id: uuid.UUID
    skill_name: str
    current_level: str
    required_level: str
    importance: str
    gap: int
    severity: Literal["met", "low", "medium", "high"]
    priority_score: int
    demand_jobs: int
    goals: list[str]
    reasons: list[str]
    resources: list[GapResource]
    open_tasks: list[GapTask]
    completed_tasks: int


class MarketSignal(BaseModel):
    skill_id: uuid.UUID
    skill_name: str
    jobs: int
    current_level: str


class GapReport(BaseModel):
    goal_ids: list[uuid.UUID]
    rows: list[GapRowOut]
    coverage: dict[str, int]
    market_signals: list[MarketSignal]
    jobs_analyzed: int
    notes: list[str]

