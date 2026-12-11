"""Data access for projects and certifications, scoped to the owner's profile.

Ownership is enforced in every query: a row id that belongs to another account is
indistinguishable from a missing row (the API answers 404).
"""

from __future__ import annotations

import uuid

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.database.models import Certification, Project, UserProfile


class PortfolioRepository:
    def __init__(self, db: Session, user_id: uuid.UUID):
        self.db = db
        self.user_id = user_id

    def profile_id(self) -> uuid.UUID | None:
        return self.db.scalar(select(UserProfile.id).where(UserProfile.user_id == self.user_id))

    def _owned(self, model) -> Select:
        return select(model).join(UserProfile, UserProfile.id == model.profile_id).where(UserProfile.user_id == self.user_id)

    def projects_query(self) -> Select:
        return self._owned(Project)

    def certifications_query(self) -> Select:
        return self._owned(Certification)

    def project(self, project_id: uuid.UUID) -> Project | None:
        return self.db.scalar(self._owned(Project).where(Project.id == project_id))

    def certification(self, cert_id: uuid.UUID) -> Certification | None:
        return self.db.scalar(self._owned(Certification).where(Certification.id == cert_id))
