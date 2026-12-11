"""Data access for interview practice.

The question catalogue is shared and read-only to users. Sessions, attempts and bookmarks are always
read through the owner's user_id: an id that belongs to another account is indistinguishable from a
missing one (the API answers 404).
"""

from __future__ import annotations

import uuid

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.database.models import InterviewAttempt, InterviewQuestion, InterviewSession


class InterviewRepository:
    def __init__(self, db: Session, user_id: uuid.UUID):
        self.db = db
        self.user_id = user_id

    # catalogue (shared)
    def active_question(self, question_id: uuid.UUID) -> InterviewQuestion | None:
        return self.db.scalar(select(InterviewQuestion).where(InterviewQuestion.id == question_id, InterviewQuestion.is_active.is_(True)))

    # owned
    def sessions_query(self) -> Select:
        return select(InterviewSession).where(InterviewSession.user_id == self.user_id)

    def session(self, session_id: uuid.UUID, *, for_update: bool = False) -> InterviewSession | None:
        stmt = self.sessions_query().where(InterviewSession.id == session_id)
        if for_update:
            # Serialises concurrent answer/submit calls on the same session (e.g. a double-clicked submit).
            stmt = stmt.with_for_update()
        return self.db.scalar(stmt)

    def owned_attempts_query(self) -> Select:
        return (select(InterviewAttempt, InterviewSession, InterviewQuestion)
                .join(InterviewSession, InterviewSession.id == InterviewAttempt.session_id)
                .join(InterviewQuestion, InterviewQuestion.id == InterviewAttempt.question_id)
                .where(InterviewSession.user_id == self.user_id))
