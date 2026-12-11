from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, Timestamps, UUIDPrimaryKey
from app.database.models.jobs import PIPELINE_STATUSES, Job

EVENT_TYPES = ("status_change", "note", "interview_scheduled", "follow_up_set", "document_attached")


class Resume(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "resumes"
    __table_args__ = (
        CheckConstraint("kind IN ('resume', 'cover_letter')", name="kind"),
        CheckConstraint("version >= 1", name="version_positive"),
        Index("uq_resumes_job_kind_version", "job_id", "kind", "version", unique=True, postgresql_where=text("job_id IS NOT NULL")),
        Index("ix_resumes_user_created_at", "user_id", text("created_at DESC")),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    job_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="SET NULL"))
    parent_resume_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("resumes.id", ondelete="SET NULL"))
    kind: Mapped[str] = mapped_column(String(20), nullable=False, server_default="resume")
    version: Mapped[int] = mapped_column(Integer, nullable=False, server_default="1")
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    content: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    docx_path: Mapped[str | None] = mapped_column(String(500))
    pdf_path: Mapped[str | None] = mapped_column(String(500))
    is_master: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))

    job: Mapped[Job | None] = relationship()


class Application(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "applications"
    __table_args__ = (
        CheckConstraint(f"status IN {PIPELINE_STATUSES}", name="status"),
        CheckConstraint(
            "status NOT IN ('applied', 'interview', 'offer_received') OR applied_at IS NOT NULL",
            name="applied_has_timestamp",
        ),
        Index("uq_applications_job_id", "job_id", unique=True),
        Index("ix_applications_user_status", "user_id", "status"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    job_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("jobs.id", ondelete="CASCADE"), nullable=False)
    resume_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("resumes.id", ondelete="SET NULL"))
    cover_letter_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("resumes.id", ondelete="SET NULL"))
    status: Mapped[str] = mapped_column(String(30), nullable=False, server_default="awaiting_approval")
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    applied_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notes: Mapped[str | None] = mapped_column(Text)
    is_sample: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default=text("false"))

    job: Mapped[Job] = relationship()
    events: Mapped[list[ApplicationEvent]] = relationship(
        cascade="all, delete-orphan", order_by="ApplicationEvent.occurred_at.desc()"
    )


class ApplicationEvent(UUIDPrimaryKey, Base):
    __tablename__ = "application_events"
    __table_args__ = (
        CheckConstraint(f"event_type IN {EVENT_TYPES}", name="type"),
        Index("ix_application_events_application_id", "application_id", text("occurred_at DESC")),
        Index("ix_application_events_scheduled_for", "scheduled_for", postgresql_where=text("scheduled_for IS NOT NULL")),
    )

    application_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("applications.id", ondelete="CASCADE"), nullable=False
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    from_status: Mapped[str | None] = mapped_column(String(30))
    to_status: Mapped[str | None] = mapped_column(String(30))
    note: Mapped[str | None] = mapped_column(Text)
    scheduled_for: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # "metadata" is reserved on declarative classes, so the attribute is event_metadata.
    event_metadata: Mapped[dict] = mapped_column("metadata", JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
