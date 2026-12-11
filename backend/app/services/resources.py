"""Learning Hub: the user's resource library plus the curated, link-verified catalogue."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.content.resources import CATALOG, CATALOG_BY_KEY, VERIFIED_ON
from app.core.errors import ConflictError, NotFoundError
from app.core.link_check import LinkResult, check_link
from app.database.models import CareerGoalSkill, LearningResource, User
from app.repositories.learning import LearningRepository
from app.repositories.profiles import SkillRepository
from app.schemas.learning import ResourceIn
from app.services import audit

_VERIFIED_AT = datetime.fromisoformat(f"{VERIFIED_ON}T00:00:00+00:00")
SORTS = {
    "recent": (LearningResource.created_at.desc(),),
    "title": (func.lower(LearningResource.title),),
    "rating": (LearningResource.rating.desc().nulls_last(), LearningResource.created_at.desc()),
    "status": (LearningResource.status, LearningResource.created_at.desc()),
}


def _like(q: str) -> str:
    return "%" + q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def serialize_resource(r: LearningResource, linked: int = 0) -> dict:
    data = {c.name: getattr(r, c.name) for c in LearningResource.__table__.columns}
    data["skill_name"] = r.skill.name if r.skill else None
    data["linked_task_count"] = linked
    return data


class ResourceService:
    def __init__(self, db: Session, user: User, link_checker=None):
        self.db = db
        self.user = user
        self.repo = LearningRepository(db, user.id)
        self.skills = SkillRepository(db)
        self._check = link_checker or check_link  # module-level lookup so tests can monkeypatch it

    def get(self, resource_id: uuid.UUID) -> LearningResource:
        r = self.repo.resource(resource_id)
        if r is None:
            raise NotFoundError("That resource doesn't exist.")
        return r

    def list(self, *, q: str | None = None, skill_id: uuid.UUID | None = None, goal_id: uuid.UUID | None = None,
             topic: str | None = None, difficulty: str | None = None, resource_type: str | None = None,
             free_only: bool = False, status: str | None = None, bookmarked: bool | None = None,
             sort: str = "recent", limit: int = 24, offset: int = 0) -> dict:
        stmt = select(LearningResource).where(LearningResource.user_id == self.user.id)
        if q:
            p = _like(q.strip())
            stmt = stmt.where(or_(LearningResource.title.ilike(p), LearningResource.provider.ilike(p),
                                  LearningResource.topic.ilike(p), LearningResource.description.ilike(p)))
        if skill_id:
            stmt = stmt.where(LearningResource.skill_id == skill_id)
        if goal_id:
            goal = self.repo.goal(goal_id)
            if goal is None:
                raise NotFoundError("That career goal doesn't exist.")
            stmt = stmt.where(LearningResource.skill_id.in_(select(CareerGoalSkill.skill_id).where(CareerGoalSkill.goal_id == goal_id)))
        if topic:
            stmt = stmt.where(LearningResource.topic.ilike(_like(topic.strip())))
        if difficulty:
            stmt = stmt.where(LearningResource.difficulty == difficulty)
        if resource_type:
            stmt = stmt.where(LearningResource.resource_type == resource_type)
        if free_only:
            # "Free" only counts when somebody actually checked it.
            stmt = stmt.where(LearningResource.cost == "free", LearningResource.cost_verified_at.is_not(None))
        if status:
            stmt = stmt.where(LearningResource.status == status)
        if bookmarked is not None:
            stmt = stmt.where(LearningResource.bookmarked.is_(bookmarked))
        total = self.db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        rows = list(self.db.scalars(stmt.order_by(*SORTS.get(sort, SORTS["recent"])).limit(limit).offset(offset)))
        linked = self.repo.linked_task_counts(r.id for r in rows)
        return {"items": [serialize_resource(r, linked.get(r.id, 0)) for r in rows], "total": total, "limit": limit, "offset": offset}

    # ------------------------------------------------------------ writes
    def _apply(self, r: LearningResource, data: ResourceIn) -> None:
        values = data.model_dump(exclude={"skill_name", "cost_verified", "check_link"})
        url_changed = r.url != values["url"]
        for k, v in values.items():
            setattr(r, k, v)
        r.skill_id = self.skills.get_or_create(data.skill_name).id if data.skill_name else None
        # A price only counts as verified when the user says they checked it (and it isn't "unknown").
        r.cost_verified_at = (r.cost_verified_at or datetime.now(UTC)) if data.cost_verified and data.cost != "unknown" else None
        if data.status == "completed" and r.completed_at is None:
            r.completed_at = datetime.now(UTC)
        elif data.status != "completed":
            r.completed_at = None
        if url_changed:
            r.link_status, r.link_http_status, r.link_checked_at = "unchecked", None, None

    def create(self, data: ResourceIn, ip: str | None) -> LearningResource:
        self.ensure_unique_url(data.url)
        r = LearningResource(user_id=self.user.id, url="")
        self._apply(r, data)
        self.db.add(r)
        self.db.flush()
        if data.check_link:
            self._record_check(r, self._check(r.url))
        audit.record(self.db, "resource.create", user_id=self.user.id, entity_type="learning_resource", entity_id=r.id, ip_address=ip)
        return r

    def update(self, resource_id: uuid.UUID, data: ResourceIn, ip: str | None) -> LearningResource:
        r = self.get(resource_id)
        self.ensure_unique_url(data.url, exclude=r.id)
        if r.catalog_key and data.url != r.url:
            r.catalog_key = None  # edited away from the curated entry
        self._apply(r, data)
        self.db.flush()
        if data.check_link:
            self._record_check(r, self._check(r.url))
        audit.record(self.db, "resource.update", user_id=self.user.id, entity_type="learning_resource", entity_id=r.id, ip_address=ip)
        return r

    def patch_state(self, resource_id: uuid.UUID, *, status: str | None, bookmarked: bool | None, rating: int | None,
                    clear_rating: bool, ip: str | None) -> LearningResource:
        r = self.get(resource_id)
        if status is not None:
            r.status = status
            r.completed_at = (r.completed_at or datetime.now(UTC)) if status == "completed" else None
        if bookmarked is not None:
            r.bookmarked = bookmarked
        if clear_rating:
            r.rating = None
        elif rating is not None:
            r.rating = rating
        self.db.flush()
        return r

    def delete(self, resource_id: uuid.UUID, ip: str | None) -> None:
        r = self.get(resource_id)
        self.db.delete(r)
        audit.record(self.db, "resource.delete", user_id=self.user.id, entity_type="learning_resource", entity_id=resource_id,
                     ip_address=ip, details={"title": r.title})

    # ------------------------------------------------------------ link checks
    def _record_check(self, r: LearningResource, result: LinkResult) -> LinkResult:
        r.link_status, r.link_http_status, r.link_checked_at = result.status, result.http_status, datetime.now(UTC)
        self.db.flush()
        return result

    def check(self, resource_id: uuid.UUID) -> dict:
        r = self.get(resource_id)
        result = self._record_check(r, self._check(r.url))
        return {"status": result.status, "http_status": result.http_status, "final_url": result.final_url,
                "detail": result.detail, "checked_at": r.link_checked_at}

    # ------------------------------------------------------------ curated catalogue
    def catalog(self) -> list[dict]:
        added = self.repo.resources_by_catalog_key()
        return [{**{k: c[k] for k in ("key", "title", "url", "provider", "resource_type", "difficulty", "cost", "cost_notes",
                                       "skill", "topic", "estimated_minutes")},
                 "verified_on": VERIFIED_ON, "resource_id": added[c["key"]].id if c["key"] in added else None} for c in CATALOG]

    def add_from_catalog(self, key: str, ip: str | None = None, *, audit_it: bool = True) -> LearningResource:
        existing = self.repo.resources_by_catalog_key().get(key)
        if existing:
            return existing
        c = CATALOG_BY_KEY.get(key)
        if c is None:
            raise NotFoundError("Unknown catalogue entry.")
        same_url = self.db.scalar(select(LearningResource).where(LearningResource.user_id == self.user.id, LearningResource.url == c["url"]))
        if same_url:
            if same_url.catalog_key is None:
                same_url.catalog_key = key
            return same_url
        r = LearningResource(
            user_id=self.user.id, title=c["title"], url=c["url"], provider=c["provider"], resource_type=c["resource_type"],
            difficulty=c["difficulty"], cost=c["cost"], cost_notes=c["cost_notes"], estimated_minutes=c["estimated_minutes"],
            topic=c["topic"], skill_id=self.skills.get_or_create(c["skill"]).id, catalog_key=key,
            # The catalogue records when it was checked; "free" is only marked verified for those entries.
            cost_verified_at=_VERIFIED_AT if c["cost"] in ("free", "free_tier") else None,
            link_status="ok", link_checked_at=_VERIFIED_AT,
        )
        self.db.add(r)
        self.db.flush()
        if audit_it:
            audit.record(self.db, "resource.create", user_id=self.user.id, entity_type="learning_resource", entity_id=r.id,
                         ip_address=ip, details={"catalog_key": key})
        return r

    def ensure_unique_url(self, url: str, exclude: uuid.UUID | None = None) -> None:
        stmt = select(LearningResource.id).where(LearningResource.user_id == self.user.id, LearningResource.url == url)
        if exclude:
            stmt = stmt.where(LearningResource.id != exclude)
        if self.db.scalar(stmt):
            raise ConflictError("You already saved a resource with this URL.")
