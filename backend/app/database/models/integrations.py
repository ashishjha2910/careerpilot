from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, LargeBinary, String, Text, func, text
from sqlalchemy.dialects.postgresql import ARRAY, INET, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base, Timestamps, UUIDPrimaryKey


class EmailAccount(UUIDPrimaryKey, Timestamps, Base):
    __tablename__ = "email_accounts"
    __table_args__ = (
        CheckConstraint("provider IN ('google')", name="provider"),
        CheckConstraint("status IN ('connected', 'disconnected', 'error')", name="status"),
        Index("uq_email_accounts_user_address", "user_id", "provider", "email_address", unique=True),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    provider: Mapped[str] = mapped_column(String(20), nullable=False, server_default="google")
    email_address: Mapped[str] = mapped_column(String(320), nullable=False)
    # Ciphertext only — see app.core.security.TokenCipher.
    encrypted_refresh_token: Mapped[bytes | None] = mapped_column(LargeBinary)
    encrypted_access_token: Mapped[bytes | None] = mapped_column(LargeBinary)
    token_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    scopes: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default=text("'{}'"))
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="connected")
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)


class EmailSyncHistory(UUIDPrimaryKey, Base):
    __tablename__ = "email_sync_history"
    __table_args__ = (
        CheckConstraint("status IN ('running', 'success', 'partial', 'failed')", name="status"),
        CheckConstraint(
            "messages_scanned >= 0 AND jobs_found >= 0 AND jobs_created >= 0 AND duplicates_skipped >= 0", name="counts"
        ),
        Index("ix_email_sync_history_account_started", "email_account_id", text("started_at DESC")),
    )

    email_account_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("email_accounts.id", ondelete="CASCADE"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(20), nullable=False, server_default="running")
    query: Mapped[str | None] = mapped_column(String(1000))
    messages_scanned: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    jobs_found: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    jobs_created: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    duplicates_skipped: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    error_message: Mapped[str | None] = mapped_column(Text)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OAuthState(UUIDPrimaryKey, Base):
    """A pending Google sign-in (migration 0005). Only the state's hash is stored; the PKCE verifier is encrypted."""

    __tablename__ = "oauth_states"
    __table_args__ = (
        Index("uq_oauth_states_state_hash", "state_hash", unique=True),
        Index("ix_oauth_states_user", "user_id"),
        CheckConstraint("provider IN ('google')", name="provider"),
    )

    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    provider: Mapped[str] = mapped_column(String(20), nullable=False, server_default="google")
    state_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    encrypted_code_verifier: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())


class AuditLog(UUIDPrimaryKey, Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_logs_user_created_at", "user_id", text("created_at DESC")),)

    user_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_type: Mapped[str | None] = mapped_column(String(60))
    entity_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    ip_address: Mapped[str | None] = mapped_column(INET)
    user_agent: Mapped[str | None] = mapped_column(String(500))
    details: Mapped[dict] = mapped_column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
