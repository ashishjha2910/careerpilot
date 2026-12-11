"""Projects & Certifications (Step 5).

Rules:
- Every read and write is scoped to the signed-in user's profile (PortfolioRepository).
- Fields are mapped explicitly from validated input; nothing is mass-assigned.
- Skills are linked to the shared catalogue (get_or_create dedupes names and aliases).
- Linking a skill to a project or certification never changes profile_skills or any
  match/gap calculation. Proficiency stays a deliberate manual choice.
- A certification is only "verified" when the user explicitly records it.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.constants import CERT_EXPIRING_DAYS
from app.core.errors import NotFoundError
from app.database.models import Certification, Project, Skill, User, certification_skills, project_skills
from app.repositories.portfolio import PortfolioRepository
from app.repositories.profiles import SkillRepository
from app.schemas.portfolio import CertificationIn, ProjectIn
from app.services import audit
from app.services.profile import ProfileService

PROJECT_SORTS = {
    "featured": (Project.is_featured.desc(), Project.end_date.desc().nulls_first(), Project.updated_at.desc()),
    "recent": (Project.updated_at.desc(),),
    "name": (func.lower(Project.name),),
    "start_date": (Project.start_date.desc().nulls_last(), Project.updated_at.desc()),
    "completion_date": (Project.end_date.desc().nulls_last(), Project.updated_at.desc()),
}
CERT_SORTS = {
    "recent": (Certification.updated_at.desc(),),
    "name": (func.lower(Certification.name),),
    "issue_date": (Certification.issue_date.desc().nulls_last(), Certification.updated_at.desc()),
    "expiry_date": (Certification.expiry_date.asc().nulls_last(), Certification.updated_at.desc()),
}


def _like(q: str) -> str:
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


class PortfolioService:
    def __init__(self, db: Session, user: User, settings: Settings):
        self.db = db
        self.user = user
        self.repo = PortfolioRepository(db, user.id)
        self.skills = SkillRepository(db)
        self.tz = ZoneInfo(settings.app_timezone)

    def today(self) -> date:
        return datetime.now(self.tz).date()

    def _profile_id(self) -> uuid.UUID:
        return self.repo.profile_id() or ProfileService(self.db, self.user).get().id

    def _resolve_skills(self, names: list[str]) -> list[Skill]:
        found: dict[uuid.UUID, Skill] = {}
        for name in names:
            skill = self.skills.get_or_create(name)
            found.setdefault(skill.id, skill)  # "K8s" and "Kubernetes" collapse to one catalogue skill
        return list(found.values())

    def _audit(self, action: str, entity_type: str, entity_id: uuid.UUID, ip: str | None, **details) -> None:
        audit.record(self.db, action, user_id=self.user.id, entity_type=entity_type, entity_id=entity_id, ip_address=ip,
                     details=details or None)

    # ================================================================== projects
    @staticmethod
    def serialize_project(p: Project) -> dict:
        return {
            "id": p.id, "name": p.name, "role": p.role, "description": p.description, "problem_statement": p.problem_statement,
            "solution": p.solution, "category": p.category, "status": p.status, "technologies": p.technologies,
            "skills": [{"id": s.id, "name": s.name} for s in p.skills], "start_date": p.start_date, "completion_date": p.end_date,
            "repository_url": p.url, "demo_url": p.demo_url, "documentation_url": p.documentation_url, "is_featured": p.is_featured,
            "outcomes": p.outcomes, "achievements": p.highlights, "created_at": p.created_at, "updated_at": p.updated_at,
        }

    def _apply_project(self, p: Project, data: ProjectIn) -> None:
        p.name, p.role, p.description = data.name, data.role, data.description
        p.problem_statement, p.solution = data.problem_statement, data.solution
        p.category, p.status, p.is_featured = data.category, data.status, data.is_featured
        p.technologies, p.outcomes, p.highlights = data.technologies, data.outcomes, data.achievements
        p.start_date, p.end_date = data.start_date, data.completion_date
        p.url, p.demo_url, p.documentation_url = data.repository_url, data.demo_url, data.documentation_url
        p.skills = self._resolve_skills(data.skills)

    def get_project(self, project_id: uuid.UUID) -> Project:
        p = self.repo.project(project_id)
        if p is None:
            raise NotFoundError("That project doesn't exist.")
        return p

    def list_projects(self, *, q: str | None = None, status: str | None = None, category: str | None = None,
                      featured: bool | None = None, skill_id: uuid.UUID | None = None, sort: str = "featured",
                      limit: int = 20, offset: int = 0) -> dict:
        stmt = self.repo.projects_query()
        if q and q.strip():
            p = _like(q.strip())
            stmt = stmt.where(or_(Project.name.ilike(p), Project.description.ilike(p), Project.role.ilike(p),
                                  func.array_to_string(Project.technologies, " ").ilike(p)))
        if status:
            stmt = stmt.where(Project.status == status)
        if category:
            stmt = stmt.where(Project.category == category)
        if featured is not None:
            stmt = stmt.where(Project.is_featured.is_(featured))
        if skill_id:
            stmt = stmt.where(Project.id.in_(select(project_skills.c.project_id).where(project_skills.c.skill_id == skill_id)))
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        rows = self.db.scalars(stmt.order_by(*PROJECT_SORTS.get(sort, PROJECT_SORTS["featured"])).limit(limit).offset(offset))
        return {"items": [self.serialize_project(p) for p in rows], "total": total, "limit": limit, "offset": offset}

    def create_project(self, data: ProjectIn, ip: str | None) -> Project:
        p = Project(profile_id=self._profile_id())
        self._apply_project(p, data)
        self.db.add(p)
        self.db.flush()
        self._audit("project.create", "project", p.id, ip, name=p.name)
        return p

    def update_project(self, project_id: uuid.UUID, data: ProjectIn, ip: str | None) -> Project:
        p = self.get_project(project_id)
        self._apply_project(p, data)
        self.db.flush()
        self._audit("project.update", "project", p.id, ip)
        return p

    def delete_project(self, project_id: uuid.UUID, ip: str | None) -> None:
        p = self.get_project(project_id)
        name = p.name
        self.db.delete(p)
        self._audit("project.delete", "project", project_id, ip, name=name)

    # ================================================================== certifications
    def _cert_status(self, c: Certification) -> tuple[str, int | None]:
        if c.expiry_date is None:
            return "no_expiry", None
        days = (c.expiry_date - self.today()).days
        if days < 0:
            return "expired", days
        if days <= CERT_EXPIRING_DAYS:
            return "expiring_soon", days
        return "active", days

    def serialize_certification(self, c: Certification) -> dict:
        status, days = self._cert_status(c)
        return {
            "id": c.id, "name": c.name, "issuer": c.issuer, "credential_id": c.credential_id, "issue_date": c.issue_date,
            "expiry_date": c.expiry_date, "credential_url": c.credential_url, "skills": [{"id": s.id, "name": s.name} for s in c.skills],
            "is_verified": c.is_verified, "verified_at": c.verified_at, "verification_note": c.verification_note,
            "status": status, "days_until_expiry": days, "created_at": c.created_at, "updated_at": c.updated_at,
        }

    def _set_verified(self, c: Certification, verified: bool, note: str | None) -> bool:
        changed = c.is_verified != verified
        c.is_verified = verified
        if verified:
            c.verified_at = c.verified_at or datetime.now(UTC)
        else:
            c.verified_at = None
        c.verification_note = note
        return changed

    def _apply_certification(self, c: Certification, data: CertificationIn) -> bool:
        c.name, c.issuer, c.credential_id = data.name, data.issuer, data.credential_id
        c.issue_date, c.expiry_date, c.credential_url = data.issue_date, data.expiry_date, data.credential_url
        c.skills = self._resolve_skills(data.skills)
        return self._set_verified(c, data.is_verified, data.verification_note)

    def get_certification(self, cert_id: uuid.UUID) -> Certification:
        c = self.repo.certification(cert_id)
        if c is None:
            raise NotFoundError("That certification doesn't exist.")
        return c

    def list_certifications(self, *, q: str | None = None, status: str | None = None, verified: bool | None = None,
                            skill_id: uuid.UUID | None = None, sort: str = "recent", limit: int = 20, offset: int = 0) -> dict:
        today = self.today()
        soon = today + timedelta(days=CERT_EXPIRING_DAYS)
        stmt = self.repo.certifications_query()
        if q and q.strip():
            p = _like(q.strip())
            stmt = stmt.where(or_(Certification.name.ilike(p), Certification.issuer.ilike(p), Certification.credential_id.ilike(p)))
        if status == "expired":
            stmt = stmt.where(Certification.expiry_date < today)
        elif status == "expiring_soon":
            stmt = stmt.where(Certification.expiry_date >= today, Certification.expiry_date <= soon)
        elif status == "active":
            stmt = stmt.where(Certification.expiry_date > soon)
        elif status == "no_expiry":
            stmt = stmt.where(Certification.expiry_date.is_(None))
        if verified is not None:
            stmt = stmt.where(Certification.is_verified.is_(verified))
        if skill_id:
            stmt = stmt.where(Certification.id.in_(
                select(certification_skills.c.certification_id).where(certification_skills.c.skill_id == skill_id)))
        total = self.db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
        rows = self.db.scalars(stmt.order_by(*CERT_SORTS.get(sort, CERT_SORTS["recent"])).limit(limit).offset(offset))
        return {"items": [self.serialize_certification(c) for c in rows], "total": total, "limit": limit, "offset": offset}

    def create_certification(self, data: CertificationIn, ip: str | None) -> Certification:
        c = Certification(profile_id=self._profile_id())
        self._apply_certification(c, data)
        self.db.add(c)
        self.db.flush()
        self._audit("certification.create", "certification", c.id, ip, name=c.name, verified=c.is_verified)
        return c

    def update_certification(self, cert_id: uuid.UUID, data: CertificationIn, ip: str | None) -> Certification:
        c = self.get_certification(cert_id)
        changed = self._apply_certification(c, data)
        self.db.flush()
        self._audit("certification.update", "certification", c.id, ip)
        if changed:
            self._audit("certification.verify" if c.is_verified else "certification.unverify", "certification", c.id, ip)
        return c

    def set_verification(self, cert_id: uuid.UUID, verified: bool, note: str | None, ip: str | None) -> Certification:
        c = self.get_certification(cert_id)
        changed = self._set_verified(c, verified, note)
        self.db.flush()
        if changed:
            self._audit("certification.verify" if verified else "certification.unverify", "certification", c.id, ip)
        return c

    def delete_certification(self, cert_id: uuid.UUID, ip: str | None) -> None:
        c = self.get_certification(cert_id)
        name = c.name
        self.db.delete(c)
        self._audit("certification.delete", "certification", cert_id, ip, name=name)

    # ================================================================== summary
    def summary(self) -> dict:
        projects = self.repo.projects_query().subquery()
        prow = self.db.execute(select(
            func.count(),
            func.count().filter(projects.c.status == "planning"),
            func.count().filter(projects.c.status == "in_progress"),
            func.count().filter(projects.c.status == "completed"),
            func.count().filter(projects.c.status == "archived"),
            func.count().filter(projects.c.is_featured.is_(True)),
        ).select_from(projects)).one()
        today = self.today()
        soon = today + timedelta(days=CERT_EXPIRING_DAYS)
        certs = self.repo.certifications_query().subquery()
        expiry = certs.c.expiry_date
        crow = self.db.execute(select(
            func.count(),
            func.count().filter(or_(expiry.is_(None), expiry >= today)),
            func.count().filter(expiry >= today, expiry <= soon),
            func.count().filter(expiry < today),
            func.count().filter(certs.c.is_verified.is_(True)),
        ).select_from(certs)).one()
        return {
            "projects": dict(zip(("total", "planning", "in_progress", "completed", "archived", "featured"), map(int, prow), strict=True)),
            "certifications": {**dict(zip(("total", "valid", "expiring_soon", "expired", "verified"), map(int, crow), strict=True)),
                               "unverified": int(crow[0]) - int(crow[4])},
            "expiring_soon_days": CERT_EXPIRING_DAYS,
        }
