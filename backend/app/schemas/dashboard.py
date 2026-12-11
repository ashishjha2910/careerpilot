from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel


class DashboardStats(BaseModel):
    total_jobs: int
    new_jobs_today: int
    strong_matches: int
    awaiting_review: int
    resumes_generated: int
    applications_submitted: int
    interviews_scheduled: int


class DailyCount(BaseModel):
    date: date
    count: int


class BucketCount(BaseModel):
    label: str
    count: int


class WeeklyCount(BaseModel):
    week_start: date
    count: int


class RecentJob(BaseModel):
    id: uuid.UUID
    title: str
    company_name: str
    location: str | None
    source: str
    discovered_at: datetime
    status: str
    overall_score: float | None
    recommendation: str | None
    is_sample: bool


class PendingApproval(BaseModel):
    application_id: uuid.UUID
    job_id: uuid.UUID
    title: str
    company_name: str
    overall_score: float | None
    created_at: datetime


class RecentResume(BaseModel):
    id: uuid.UUID
    title: str
    kind: str
    version: int
    job_title: str | None
    company_name: str | None
    created_at: datetime


class GmailSyncStatus(BaseModel):
    state: Literal["not_configured", "not_connected", "connected", "error"]
    email_address: str | None = None
    last_synced_at: datetime | None = None
    last_sync_status: str | None = None
    last_sync_jobs_created: int | None = None
    message: str


class DashboardSummary(BaseModel):
    stats: DashboardStats
    discovery_trend: list[DailyCount]
    match_distribution: list[BucketCount]
    status_distribution: list[BucketCount]
    weekly_applications: list[WeeklyCount]
    recent_jobs: list[RecentJob]
    recommended_jobs: list[RecentJob]
    pending_approvals: list[PendingApproval]
    recent_resumes: list[RecentResume]
    gmail: GmailSyncStatus
    has_sample_data: bool
    generated_at: datetime
