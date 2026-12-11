from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Numeric, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, CreatedAt, Timestamps, UUIDPrimaryKey

# Shared by jobs.status and applications.status (the user-facing pipeline).
PIPELINE_STATUSES = (
    "discovered",
    "analyzing",
    "recommended",
    "saved",
    "resume_ready",
    "awaiting_approval",
    "applied",
    "interview",
    "rejected",
    "on_hold",
    "offer_received",
    "withdrawn",
)
DESCRIPTION_STATUSES = ("pending", "available", "missing", "fetch_failed")
RECOMMENDATIONS = ("strong_match", "worth_reviewing", "possible", "low_priority")


class JobSource(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "job_sources"
    __table_args__ = (
        CheckConstraint("integration_type IN ('email_alert', 'official_api', 'public_page', 'manual')", name="integration_type"),
        Index("uq_job_sources_key", "key", unique=True),
    )

    key: Mapped[str] = mapped_column(String(40), nullable=False)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    integration_type: Mapped[str] = mapped_column(String(20), nullable=False)
    website_url: Mapped[str | None] = mapped_column(String(300))
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))


class Job(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint(f"description_status IN {DESCRIPTION_STATUSES}", name="description_status"),
        CheckConstraint(f"status IN {PIPELINE_STATUSES}", name="status"),
        CheckConstraint("salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max", name="salary_range"),
        CheckConstraint(
            "experience_min_years IS NULL OR experience_max_years IS NULL OR experience_min_years <= experience_max_years",
            name="experience_range",
        ),
        Index(
            "uq_jobs_user_source_external_id", "user_id", "source_id", "external_id",
            unique=True, postgresql_where=text("external_id IS NOT NULL"),
        ),
        Index("uq_jobs_user_canonical_url", "user_id", "canonical_url", unique=True, postgresql_where=text("canonical_url IS NOT NULL")),
        Index("ix_jobs_user_fingerprint", "user_id", "description_fingerprint", postgresql_where=text("description_fingerprint IS NOT NULL")),
        Index("ix_jobs_user_discovered_at", "user_id", text("discovered_at DESC")),
        Index("ix_jobs_user_status", "user_id", "status"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    source_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("job_sources.id", ondelete="RESTRICT"), nullable=False)
    external_id: Mapped[str | None] = mapped_column(String(200))
    canonical_url: Mapped[str | None] = mapped_column(String(1000))
    application_url: Mapped[str | None] = mapped_column(String(2000))
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    company_name: Mapped[str] = mapped_column(String(300), nullable=False)
    company_logo_url: Mapped[str | None] = mapped_column(String(1000))
    location: Mapped[str | None] = mapped_column(String(300))
    is_remote: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    salary_min: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    salary_max: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    salary_currency: Mapped[str | None] = mapped_column(String(3))
    salary_text: Mapped[str | None] = mapped_column(String(200))
    experience_min_years: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    experience_max_years: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    experience_text: Mapped[str | None] = mapped_column(String(200))
    description_text: Mapped[str | None] = mapped_column(Text)
    description_fingerprint: Mapped[str | None] = mapped_column(String(64))
    description_status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="pending")
    status: Mapped[str] = mapped_column(String(30), nullable=False, server_default="discovered")
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    discovered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    raw_metadata: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))

    source: Mapped[JobSource] = relationship(lazy="joined")
    skills: Mapped[list[JobSkill]] = relationship(cascade="all, delete-orphan")


class JobSkill(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "job_skills"
    __table_args__ = (
        CheckConstraint("requirement_type IN ('mandatory', 'preferred')", name="requirement_type"),
        Index("uq_job_skills_job_name_type", "job_id", func.lower(text("raw_name")), "requirement_type", unique=True),
        Index("ix_job_skills_skill_id", "skill_id"),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    skill_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("skills.id", ondelete="SET NULL"))
    raw_name: Mapped[str] = mapped_column(String(120), nullable=False)
    requirement_type: Mapped[str] = mapped_column(String(20), nullable=False)


class JobMatch(UUIDPrimaryKey, Base):
    __tablename__ = "job_matches"
    __table_args__ = (
        CheckConstraint(
            "overall_score BETWEEN 0 AND 100 AND skill_score BETWEEN 0 AND 100 AND experience_score BETWEEN 0 AND 100 "
            "AND location_score BETWEEN 0 AND 100 AND eligibility_score BETWEEN 0 AND 100",
            name="scores",
        ),
        CheckConstraint(f"recommendation IN {RECOMMENDATIONS}", name="recommendation"),
        Index("uq_job_matches_job_profile", "job_id", "profile_id", unique=True),
        Index("ix_job_matches_overall_score", text("overall_score DESC")),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    profile_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False)
    overall_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    skill_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    experience_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    location_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    eligibility_score: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    weights: Mapped[dict] = mapped_column(JSONB, nullable=False)
    recommendation: Mapped[str] = mapped_column(String(20), nullable=False)
    hard_eligibility_passed: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))
    matched_skills: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    missing_skills: Mapped[list] = mapped_column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    explanation: Mapped[str | None] = mapped_column(Text)
    model_name: Mapped[str | None] = mapped_column(String(100))
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())

    job: Mapped[Job] = relationship()
