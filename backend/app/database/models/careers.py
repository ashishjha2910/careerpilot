from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, Index, Integer, Numeric, SmallInteger, String, Text, func, text
from sqlalchemy.dialects.postgresql import ARRAY, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import GOAL_IMPORTANCE, GOAL_STATUSES  # noqa: E402
from app.core.constants import LEVELS as REQUIRED_LEVELS  # noqa: E402
from app.database.base import Base, Timestamps, UUIDPrimaryKey
from app.database.models.profile import Skill


class CareerGoal(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "career_goals"
    __table_args__ = (
        CheckConstraint("priority BETWEEN 1 AND 5", name="priority"),
        CheckConstraint(f"status IN {GOAL_STATUSES}", name="status"),
        CheckConstraint("min_experience_years IS NULL OR min_experience_years BETWEEN 0 AND 50", name="experience"),
        Index("uq_career_goals_user_title", "user_id", func.lower(text("title")), unique=True),
        Index("uq_career_goals_one_primary", "user_id", unique=True, postgresql_where=text("is_primary")),
        Index("ix_career_goals_user_id", "user_id", "sort_order"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    priority: Mapped[int] = mapped_column(SmallInteger, nullable=False, server_default="3")
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="active")
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    target_date: Mapped[date | None] = mapped_column(Date)
    preferred_locations: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default=text("'{}'"))
    min_experience_years: Mapped[Decimal | None] = mapped_column(Numeric(4, 1))
    experience_notes: Mapped[str | None] = mapped_column(Text)
    certification_recommendations: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default=text("'{}'"))
    template_key: Mapped[str | None] = mapped_column(String(60))
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")

    skills: Mapped[list[CareerGoalSkill]] = relationship(cascade="all, delete-orphan", lazy="selectin")


class CareerGoalSkill(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "career_goal_skills"
    __table_args__ = (
        CheckConstraint(f"importance IN {GOAL_IMPORTANCE}", name="importance"),
        CheckConstraint(f"required_level IN {REQUIRED_LEVELS}", name="level"),
        Index("uq_career_goal_skills_goal_skill", "goal_id", "skill_id", unique=True),
        Index("ix_career_goal_skills_skill_id", "skill_id"),
    )

    goal_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("career_goals.id", ondelete="CASCADE"), nullable=False)
    skill_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("skills.id", ondelete="RESTRICT"), nullable=False)
    importance: Mapped[str] = mapped_column(String(10), nullable=False, server_default="required")
    required_level: Mapped[str] = mapped_column(String(20), nullable=False, server_default="practical_exposure")
    notes: Mapped[str | None] = mapped_column(Text)

    skill: Mapped[Skill] = relationship(lazy="joined")
