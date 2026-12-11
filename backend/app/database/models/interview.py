"""Interview preparation (Step 6): curated question catalogue, practice sessions, attempts, bookmarks.

DDL: migrations/versions/sql/0004_interview_prep.up.sql. The CHECK constraints there are the source
of truth; the ones declared here mirror them so the models document the rules.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Table,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import DIFFICULTIES, MOCK_TYPES, QUESTION_TYPES, SELF_RATINGS, SESSION_KINDS, SESSION_STATUSES
from app.database.base import Base, Timestamps, UUIDPrimaryKey
from app.database.models.profile import Skill


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN (" + ", ".join(f"'{v}'" for v in values) + ")"


class InterviewQuestion(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "interview_questions"
    __table_args__ = (
        UniqueConstraint("catalog_key", name="uq_interview_questions_catalog_key"),
        CheckConstraint(_in("difficulty", DIFFICULTIES), name="difficulty"),
        CheckConstraint(_in("question_type", QUESTION_TYPES), name="type"),
        CheckConstraint("question_type <> 'multiple_choice' OR choices IS NOT NULL", name="mc_has_choices"),
        CheckConstraint("reference_url IS NULL OR reference_url ~* '^https?://'", name="reference_url_scheme"),
        CheckConstraint("reference_checked_on IS NULL OR reference_url IS NOT NULL", name="reference_checked"),
        Index("ix_interview_questions_category_topic", "category", "topic", postgresql_where=text("is_active")),
        Index("ix_interview_questions_difficulty", "difficulty", postgresql_where=text("is_active")),
        Index("ix_interview_questions_skill_id", "skill_id"),
    )

    catalog_key: Mapped[str] = mapped_column(String(80), nullable=False)
    catalog_version: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False)
    topic: Mapped[str] = mapped_column(String(120), nullable=False)
    skill_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("skills.id", ondelete="SET NULL"))
    difficulty: Mapped[str] = mapped_column(String(20), nullable=False)
    question_type: Mapped[str] = mapped_column(String(20), nullable=False)
    question: Mapped[str] = mapped_column(Text, nullable=False)
    expected_answer: Mapped[str] = mapped_column(Text, nullable=False)
    explanation: Mapped[str | None] = mapped_column(Text)
    example: Mapped[str | None] = mapped_column(Text)
    follow_ups: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default=text("'{}'"))
    tags: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default=text("'{}'"))
    # Never serialized to a client while a quiz/assessment is in progress (see services/interview.py).
    choices: Mapped[list[str] | None] = mapped_column(JSONB(none_as_null=True))
    choice_prompt: Mapped[str | None] = mapped_column(Text)
    correct_choice: Mapped[int | None] = mapped_column(SmallInteger)
    reference_url: Mapped[str | None] = mapped_column(String(500))
    reference_checked_on: Mapped[date | None] = mapped_column(Date)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("true"))

    skill: Mapped[Skill | None] = relationship(lazy="selectin")


class InterviewSession(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "interview_sessions"
    __table_args__ = (
        CheckConstraint(_in("kind", SESSION_KINDS), name="kind"),
        CheckConstraint("mock_type IS NULL OR " + _in("mock_type", MOCK_TYPES), name="mock_type"),
        CheckConstraint("(kind = 'mock_interview') = (mock_type IS NOT NULL)", name="mock_type_kind"),
        CheckConstraint(_in("status", SESSION_STATUSES), name="status"),
        CheckConstraint("question_count BETWEEN 1 AND 50", name="count"),
        CheckConstraint("(kind = 'assessment') = (time_limit_seconds IS NOT NULL)", name="timed_kind"),
        CheckConstraint("(status = 'in_progress') = (finished_at IS NULL)", name="finished"),
        Index("ix_interview_sessions_user_created", "user_id", text("created_at DESC")),
        Index("ix_interview_sessions_user_active", "user_id", "kind", postgresql_where=text("status = 'in_progress'")),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    kind: Mapped[str] = mapped_column(String(20), nullable=False)
    mock_type: Mapped[str | None] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default=text("'in_progress'"))
    difficulty: Mapped[str | None] = mapped_column(String(20))
    filters: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    question_count: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    time_limit_seconds: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    score_correct: Mapped[int | None] = mapped_column(SmallInteger)
    score_total: Mapped[int | None] = mapped_column(SmallInteger)

    attempts: Mapped[list[InterviewAttempt]] = relationship(
        back_populates="session", cascade="all, delete-orphan", order_by="InterviewAttempt.position", lazy="selectin"
    )


class InterviewAttempt(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "interview_attempts"
    __table_args__ = (
        UniqueConstraint("session_id", "question_id", name="uq_interview_attempts_session_question"),
        UniqueConstraint("session_id", "position", name="uq_interview_attempts_session_position"),
        CheckConstraint("selected_choice IS NULL OR selected_choice BETWEEN 0 AND 5", name="choice"),
        CheckConstraint("choice_order IS NULL OR cardinality(choice_order) BETWEEN 2 AND 6", name="choice_order"),
        CheckConstraint("self_rating IS NULL OR " + _in("self_rating", SELF_RATINGS), name="self_rating"),
        Index("ix_interview_attempts_question_id", "question_id"),
    )

    session_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("interview_sessions.id", ondelete="CASCADE"), nullable=False)
    question_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("interview_questions.id", ondelete="RESTRICT"), nullable=False)
    position: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    # Options are shown in a per-attempt shuffled order: choice_order[display_index] = original index.
    choice_order: Mapped[list[int] | None] = mapped_column(ARRAY(SmallInteger))
    # Stored as the ORIGINAL option index (the service maps the displayed position back).
    selected_choice: Mapped[int | None] = mapped_column(SmallInteger)
    answer_text: Mapped[str | None] = mapped_column(Text)
    is_correct: Mapped[bool | None] = mapped_column(Boolean)
    self_rating: Mapped[str | None] = mapped_column(String(20))
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revealed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    session: Mapped[InterviewSession] = relationship(back_populates="attempts")
    question: Mapped[InterviewQuestion] = relationship(lazy="selectin")


interview_bookmarks = Table(
    "interview_bookmarks",
    Base.metadata,
    Column("user_id", UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    Column("question_id", UUID(as_uuid=True), ForeignKey("interview_questions.id", ondelete="CASCADE"), primary_key=True),
    Column("created_at", DateTime(timezone=True), nullable=False, server_default=func.now()),
    Index("ix_interview_bookmarks_question_id", "question_id"),
)
