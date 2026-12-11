from __future__ import annotations

from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class LabelCount(BaseModel):
    label: str
    count: int


class LearningDay(BaseModel):
    date: date
    minutes: int
    tasks: int


class JobDay(BaseModel):
    date: date
    discovered: int
    applied: int


class LearningStats(BaseModel):
    study_minutes: int
    study_sessions: int
    tasks_completed: int
    active_days: int
    consistency_pct: float
    avg_hours_per_week: float
    interview_sessions: int
    interview_avg_score: float | None
    projects_completed: int
    daily: list[LearningDay]


class JobStats(BaseModel):
    discovered: int
    prepared: int
    applied: int
    interviews: int
    offers: int
    rejections: int
    interview_rate_pct: float | None
    avg_match_score: float | None
    by_source: list[LabelCount]
    match_bands: list[LabelCount]
    funnel: list[LabelCount]
    daily: list[JobDay]


class AnalyticsOut(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    from_: date = Field(alias="from")
    to: date
    days: int
    learning: LearningStats
    jobs: JobStats
    note: str
