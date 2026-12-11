from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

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
    SmallInteger,
    String,
    Table,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import (  # noqa: E402
    COSTS,
    DIFFICULTIES,
    LINK_STATUSES,
    PATH_SOURCES,
    PATH_STATUSES,
    RESOURCE_STATUSES,
    RESOURCE_TYPES,
    TASK_STATUSES,
    TASK_TYPES,
)
from app.database.base import Base, CreatedAt, Timestamps, UUIDPrimaryKey
from app.database.models.profile import Skill

task_prerequisites = Table(
    "learning_task_prerequisites",
    Base.metadata,
    Column("task_id", UUID(as_uuid=True), ForeignKey("learning_tasks.id", ondelete="CASCADE"), primary_key=True),
    Column("prerequisite_id", UUID(as_uuid=True), ForeignKey("learning_tasks.id", ondelete="CASCADE"), primary_key=True),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    CheckConstraint("task_id <> prerequisite_id", name="not_self"),
    Index("ix_learning_task_prerequisites_prereq", "prerequisite_id"),
)

task_resources = Table(
    "learning_task_resources",
    Base.metadata,
    Column("task_id", UUID(as_uuid=True), ForeignKey("learning_tasks.id", ondelete="CASCADE"), primary_key=True),
    Column("resource_id", UUID(as_uuid=True), ForeignKey("learning_resources.id", ondelete="CASCADE"), primary_key=True),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Index("ix_learning_task_resources_resource", "resource_id"),
)


class LearningPath(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "learning_paths"
    __table_args__ = (
        CheckConstraint(f"status IN {PATH_STATUSES}", name="status"),
        CheckConstraint(f"source IN {PATH_SOURCES}", name="source"),
        CheckConstraint("hours_per_week > 0 AND hours_per_week <= 80", name="hours"),
        CheckConstraint(
            "cardinality(study_days) BETWEEN 1 AND 7 AND study_days <@ ARRAY[1, 2, 3, 4, 5, 6, 7]::SMALLINT[]", name="study_days"
        ),
        CheckConstraint("status = 'draft' OR activated_at IS NOT NULL", name="active_was_approved"),
        CheckConstraint("start_date IS NULL OR target_end_date IS NULL OR start_date <= target_end_date", name="dates"),
        Index("ix_learning_paths_user_status", "user_id", "status"),
        Index("ix_learning_paths_goal_id", "goal_id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    goal_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("career_goals.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="draft")
    source: Mapped[str] = mapped_column(String(20), nullable=False, server_default="custom")
    template_key: Mapped[str | None] = mapped_column(String(60))
    hours_per_week: Mapped[Decimal] = mapped_column(Numeric(4, 1), nullable=False, server_default="7")
    study_days: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), nullable=False, server_default=text("'{1,2,3,4,5}'"))
    start_date: Mapped[date | None] = mapped_column(Date)
    target_end_date: Mapped[date | None] = mapped_column(Date)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    paused_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))

    phases: Mapped[list[LearningPhase]] = relationship(cascade="all, delete-orphan", order_by="LearningPhase.sort_order")


class LearningPhase(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "learning_phases"
    __table_args__ = (Index("ix_learning_phases_path_id", "path_id", "sort_order"),)

    path_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("learning_paths.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    modules: Mapped[list[LearningModule]] = relationship(cascade="all, delete-orphan", order_by="LearningModule.sort_order")


class LearningModule(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "learning_modules"
    __table_args__ = (
        Index("ix_learning_modules_phase_id", "phase_id", "sort_order"),
        Index("ix_learning_modules_skill_id", "skill_id"),
    )

    phase_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("learning_phases.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    topic: Mapped[str | None] = mapped_column(String(120))
    skill_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("skills.id", ondelete="SET NULL"))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    skill: Mapped[Skill | None] = relationship(lazy="joined")
    tasks: Mapped[list[LearningTask]] = relationship(cascade="all, delete-orphan", order_by="LearningTask.sort_order")


class LearningTask(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "learning_tasks"
    __table_args__ = (
        CheckConstraint(f"task_type IN {TASK_TYPES}", name="type"),
        CheckConstraint(f"status IN {TASK_STATUSES}", name="status"),
        CheckConstraint("estimated_minutes BETWEEN 1 AND 6000", name="estimate"),
        CheckConstraint("(status = 'completed') = (completed_at IS NOT NULL)", name="completed_at"),
        Index("ix_learning_tasks_module_id", "module_id", "sort_order"),
        Index("ix_learning_tasks_skill_id", "skill_id"),
        Index("ix_learning_tasks_completed_at", "completed_at", postgresql_where=text("completed_at IS NOT NULL")),
    )

    module_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("learning_modules.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    topic: Mapped[str | None] = mapped_column(String(120))
    task_type: Mapped[str] = mapped_column(String(20), nullable=False, server_default="learn")
    skill_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("skills.id", ondelete="SET NULL"))
    estimated_minutes: Mapped[int] = mapped_column(Integer, nullable=False, server_default="60")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="todo")
    deferred_until: Mapped[date | None] = mapped_column(Date)
    is_milestone: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    is_custom: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    notes: Mapped[str | None] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    skill: Mapped[Skill | None] = relationship(lazy="joined")
    prerequisites: Mapped[list[LearningTask]] = relationship(
        secondary=task_prerequisites,
        primaryjoin=lambda: LearningTask.id == task_prerequisites.c.task_id,
        secondaryjoin=lambda: LearningTask.id == task_prerequisites.c.prerequisite_id,
        lazy="selectin",
    )
    resources: Mapped[list[LearningResource]] = relationship(secondary=task_resources, lazy="selectin")


class LearningResource(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "learning_resources"
    __table_args__ = (
        CheckConstraint(f"resource_type IN {RESOURCE_TYPES}", name="type"),
        CheckConstraint(f"difficulty IS NULL OR difficulty IN {DIFFICULTIES}", name="difficulty"),
        CheckConstraint(f"cost IN {COSTS}", name="cost"),
        CheckConstraint(f"status IN {RESOURCE_STATUSES}", name="status"),
        CheckConstraint("rating IS NULL OR rating BETWEEN 1 AND 5", name="rating"),
        CheckConstraint("estimated_minutes IS NULL OR estimated_minutes BETWEEN 1 AND 60000", name="minutes"),
        CheckConstraint(f"link_status IN {LINK_STATUSES}", name="link_status"),
        CheckConstraint("url ~* '^https?://'", name="url_scheme"),
        Index("uq_learning_resources_user_url", "user_id", "url", unique=True),
        Index("uq_learning_resources_user_catalog", "user_id", "catalog_key", unique=True, postgresql_where=text("catalog_key IS NOT NULL")),
        Index("ix_learning_resources_user_skill", "user_id", "skill_id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    url: Mapped[str] = mapped_column(String(2000), nullable=False)
    provider: Mapped[str | None] = mapped_column(String(120))
    resource_type: Mapped[str] = mapped_column(String(30), nullable=False, server_default="documentation")
    difficulty: Mapped[str | None] = mapped_column(String(20))
    cost: Mapped[str] = mapped_column(String(20), nullable=False, server_default="unknown")
    cost_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cost_notes: Mapped[str | None] = mapped_column(String(300))
    estimated_minutes: Mapped[int | None] = mapped_column(Integer)
    topic: Mapped[str | None] = mapped_column(String(120))
    skill_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("skills.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="not_started")
    bookmarked: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    rating: Mapped[int | None] = mapped_column(SmallInteger)
    notes: Mapped[str | None] = mapped_column(Text)
    catalog_key: Mapped[str | None] = mapped_column(String(80))
    link_status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="unchecked")
    link_http_status: Mapped[int | None] = mapped_column(SmallInteger)
    link_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))

    skill: Mapped[Skill | None] = relationship(lazy="joined")


class StudySession(UUIDPrimaryKey, CreatedAt, Base):
    __tablename__ = "study_sessions"
    __table_args__ = (
        CheckConstraint("duration_minutes BETWEEN 1 AND 1440", name="duration"),
        CheckConstraint("source IN ('manual', 'timer')", name="source"),
        Index("ix_study_sessions_user_started", "user_id", text("started_at DESC")),
        Index("ix_study_sessions_task_id", "task_id"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    task_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("learning_tasks.id", ondelete="SET NULL"))
    path_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("learning_paths.id", ondelete="SET NULL"))
    resource_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("learning_resources.id", ondelete="SET NULL"))
    skill_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("skills.id", ondelete="SET NULL"))
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    notes: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(20), nullable=False, server_default="manual")
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
