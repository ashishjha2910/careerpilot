from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Table,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import PROJECT_CATEGORIES, PROJECT_STATUSES
from app.database.base import Base, CreatedAt, Timestamps, UUIDPrimaryKey

if TYPE_CHECKING:
    from app.database.models.auth import User

EMPLOYMENT_TYPES = ("full_time", "part_time", "internship", "contract", "freelance")
PROFICIENCY_LEVELS = ("verified", "practical_exposure", "learning")

_profile_fk = lambda: mapped_column(  # noqa: E731
    UUID(as_uuid=True), ForeignKey("user_profiles.id", ondelete="CASCADE"), nullable=False
)
_text_array = lambda: mapped_column(ARRAY(Text), nullable=False, server_default=text("'{}'"))  # noqa: E731


class UserProfile(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "user_profiles"
    __table_args__ = (Index("uq_user_profiles_user_id", "user_id", unique=True),)

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False, server_default="")
    email: Mapped[str | None] = mapped_column(String(320))
    phone: Mapped[str | None] = mapped_column(String(40))
    location: Mapped[str | None] = mapped_column(String(200))
    headline: Mapped[str | None] = mapped_column(String(300))
    summary: Mapped[str | None] = mapped_column(Text)
    preferred_job_titles: Mapped[list[str]] = _text_array()
    preferred_locations: Mapped[list[str]] = _text_array()
    preferred_industries: Mapped[list[str]] = _text_array()
    expected_salary_min: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    expected_salary_max: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    salary_currency: Mapped[str] = mapped_column(String(3), nullable=False, server_default="INR")
    employment_preferences: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    master_resume_path: Mapped[str | None] = mapped_column(String(500))
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))

    user: Mapped[User] = relationship(back_populates="profile")
    education: Mapped[list[Education]] = relationship(cascade="all, delete-orphan", order_by="Education.sort_order")
    experience: Mapped[list[Experience]] = relationship(cascade="all, delete-orphan", order_by="Experience.sort_order")
    projects: Mapped[list[Project]] = relationship(cascade="all, delete-orphan", order_by="Project.sort_order")
    certifications: Mapped[list[Certification]] = relationship(cascade="all, delete-orphan", order_by="Certification.sort_order")
    achievements: Mapped[list[Achievement]] = relationship(cascade="all, delete-orphan", order_by="Achievement.sort_order")
    skills: Mapped[list[ProfileSkill]] = relationship(cascade="all, delete-orphan")


class Education(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "education"
    __table_args__ = (
        CheckConstraint("start_date IS NULL OR end_date IS NULL OR start_date <= end_date", name="dates"),
        Index("ix_education_profile_id", "profile_id"),
    )

    profile_id: Mapped[uuid.UUID] = _profile_fk()
    institution: Mapped[str] = mapped_column(String(300), nullable=False)
    degree: Mapped[str] = mapped_column(String(200), nullable=False)
    field_of_study: Mapped[str | None] = mapped_column(String(200))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    grade: Mapped[str | None] = mapped_column(String(50))
    description: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")


class Experience(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "experience"
    __table_args__ = (
        CheckConstraint(f"employment_type IN {EMPLOYMENT_TYPES}", name="employment_type"),
        CheckConstraint("end_date IS NULL OR start_date <= end_date", name="dates"),
        CheckConstraint("NOT is_current OR end_date IS NULL", name="current_has_no_end"),
        Index("ix_experience_profile_id", "profile_id"),
    )

    profile_id: Mapped[uuid.UUID] = _profile_fk()
    company: Mapped[str] = mapped_column(String(300), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    employment_type: Mapped[str] = mapped_column(String(20), nullable=False, server_default="full_time")
    location: Mapped[str | None] = mapped_column(String(200))
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date)
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    description: Mapped[str | None] = mapped_column(Text)
    highlights: Mapped[list[str]] = _text_array()
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")


def _skill_link(name: str, owner_table: str, owner_col: str) -> Table:
    return Table(
        name,
        Base.metadata,
        Column(owner_col, UUID(as_uuid=True), ForeignKey(f"{owner_table}.id", ondelete="CASCADE"), primary_key=True),
        Column("skill_id", UUID(as_uuid=True), ForeignKey("skills.id", ondelete="RESTRICT"), primary_key=True),
        Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
        Index(f"ix_{name}_skill_id", "skill_id"),
    )


project_skills = _skill_link("project_skills", "projects", "project_id")
certification_skills = _skill_link("certification_skills", "certifications", "certification_id")


class Project(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint("start_date IS NULL OR end_date IS NULL OR start_date <= end_date", name="dates"),
        CheckConstraint(f"status IN {PROJECT_STATUSES}", name="status"),
        CheckConstraint(f"category IN {PROJECT_CATEGORIES}", name="category"),
        CheckConstraint("status <> 'planning' OR end_date IS NULL", name="planning_not_completed"),
        CheckConstraint("url IS NULL OR url ~* '^https?://'", name="url_scheme"),
        CheckConstraint("demo_url IS NULL OR demo_url ~* '^https?://'", name="demo_url_scheme"),
        CheckConstraint("documentation_url IS NULL OR documentation_url ~* '^https?://'", name="documentation_url_scheme"),
        Index("ix_projects_profile_id", "profile_id"),
        Index("ix_projects_profile_status", "profile_id", "status"),
        Index("ix_projects_profile_featured", "profile_id", postgresql_where=text("is_featured")),
    )

    profile_id: Mapped[uuid.UUID] = _profile_fk()
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    role: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str | None] = mapped_column(String(500))  # repository URL
    technologies: Mapped[list[str]] = _text_array()
    highlights: Mapped[list[str]] = _text_array()  # key achievements
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)  # completion date
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    problem_statement: Mapped[str | None] = mapped_column(Text)
    solution: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str] = mapped_column(String(30), nullable=False, server_default="other")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="planning")
    is_featured: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    outcomes: Mapped[list[str]] = _text_array()  # measurable outcomes
    demo_url: Mapped[str | None] = mapped_column(String(500))
    documentation_url: Mapped[str | None] = mapped_column(String(500))

    skills: Mapped[list[Skill]] = relationship(secondary=project_skills, lazy="selectin", order_by="Skill.name")


class Certification(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "certifications"
    __table_args__ = (
        CheckConstraint("issue_date IS NULL OR expiry_date IS NULL OR issue_date <= expiry_date", name="dates"),
        CheckConstraint("is_verified = (verified_at IS NOT NULL)", name="verified_at"),
        CheckConstraint("credential_url IS NULL OR credential_url ~* '^https?://'", name="credential_url_scheme"),
        Index("ix_certifications_profile_id", "profile_id"),
        Index("ix_certifications_profile_expiry", "profile_id", "expiry_date"),
    )

    profile_id: Mapped[uuid.UUID] = _profile_fk()
    name: Mapped[str] = mapped_column(String(300), nullable=False)
    issuer: Mapped[str | None] = mapped_column(String(200))
    issue_date: Mapped[date | None] = mapped_column(Date)
    expiry_date: Mapped[date | None] = mapped_column(Date)
    credential_id: Mapped[str | None] = mapped_column(String(200))
    credential_url: Mapped[str | None] = mapped_column(String(500))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    # Only ever set by an explicit user action; a credential URL alone never verifies anything.
    is_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verification_note: Mapped[str | None] = mapped_column(String(300))

    skills: Mapped[list[Skill]] = relationship(secondary=certification_skills, lazy="selectin", order_by="Skill.name")


class Achievement(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "achievements"
    __table_args__ = (Index("ix_achievements_profile_id", "profile_id"),)

    profile_id: Mapped[uuid.UUID] = _profile_fk()
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    achieved_on: Mapped[date | None] = mapped_column(Date)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")


class Skill(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "skills"
    __table_args__ = (
        CheckConstraint("normalized_name = lower(normalized_name)", name="normalized_lowercase"),
        Index("uq_skills_normalized_name", "normalized_name", unique=True),
    )

    name: Mapped[str] = mapped_column(String(120), nullable=False)
    normalized_name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str | None] = mapped_column(String(60))
    aliases: Mapped[list[str]] = _text_array()


class ProfileSkill(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "profile_skills"
    __table_args__ = (
        CheckConstraint(f"proficiency IN {PROFICIENCY_LEVELS}", name="proficiency"),
        CheckConstraint("years_experience IS NULL OR (years_experience >= 0 AND years_experience <= 60)", name="years"),
        Index("uq_profile_skills_profile_skill", "profile_id", "skill_id", unique=True),
        Index("ix_profile_skills_skill_id", "skill_id"),
    )

    profile_id: Mapped[uuid.UUID] = _profile_fk()
    skill_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False)
    proficiency: Mapped[str] = mapped_column(String(20), nullable=False)
    years_experience: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    evidence: Mapped[str | None] = mapped_column(Text)

    skill: Mapped[Skill] = relationship(lazy="joined")
