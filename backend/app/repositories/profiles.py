from __future__ import annotations

import re
import uuid

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.text import normalize_skill_name
from app.database.models import (
    Achievement,
    Certification,
    Education,
    Experience,
    ProfileSkill,
    Project,
    Skill,
    UserProfile,
)

# Section name (as used in the URL) -> model class.
SECTION_MODELS: dict[str, type] = {
    "education": Education,
    "experience": Experience,
    "projects": Project,
    "certifications": Certification,
    "achievements": Achievement,
}


class ProfileRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_for_user(self, user_id: uuid.UUID) -> UserProfile | None:
        return self.db.scalar(
            select(UserProfile)
            .where(UserProfile.user_id == user_id)
            .options(
                selectinload(UserProfile.education),
                selectinload(UserProfile.experience),
                selectinload(UserProfile.projects),
                selectinload(UserProfile.certifications),
                selectinload(UserProfile.achievements),
                selectinload(UserProfile.skills),
            )
        )

    def create(self, user_id: uuid.UUID, **values) -> UserProfile:
        profile = UserProfile(user_id=user_id, **values)
        self.db.add(profile)
        self.db.flush()
        return profile

    def get_section_item(self, section: str, profile_id: uuid.UUID, item_id: uuid.UUID):
        model = SECTION_MODELS[section]
        return self.db.scalar(select(model).where(model.id == item_id, model.profile_id == profile_id))

    def add_section_item(self, section: str, profile_id: uuid.UUID, values: dict):
        item = SECTION_MODELS[section](profile_id=profile_id, **values)
        self.db.add(item)
        self.db.flush()
        self.db.refresh(item)
        return item

    def get_profile_skill(self, profile_id: uuid.UUID, profile_skill_id: uuid.UUID) -> ProfileSkill | None:
        return self.db.scalar(
            select(ProfileSkill).where(ProfileSkill.id == profile_skill_id, ProfileSkill.profile_id == profile_id)
        )

    def find_profile_skill_by_skill(self, profile_id: uuid.UUID, skill_id: uuid.UUID) -> ProfileSkill | None:
        return self.db.scalar(
            select(ProfileSkill).where(ProfileSkill.profile_id == profile_id, ProfileSkill.skill_id == skill_id)
        )


class SkillRepository:
    def __init__(self, db: Session):
        self.db = db

    def get_or_create(self, name: str, category: str | None = None) -> Skill:
        normalized = normalize_skill_name(name)
        skill = self.db.scalar(select(Skill).where(Skill.normalized_name == normalized))
        if skill is None:
            # Also match a known alias, e.g. "k8s" -> Kubernetes.
            skill = self.db.scalar(select(Skill).where(Skill.aliases.any(normalized)))
        if skill is None:
            skill = Skill(name=re.sub(r"\s+", " ", name.strip()), normalized_name=normalized, category=category)
            self.db.add(skill)
            self.db.flush()
        elif category and not skill.category:
            skill.category = category
        return skill

    def search(self, query: str, limit: int = 20) -> list[Skill]:
        q = normalize_skill_name(query)
        escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
        return list(
            self.db.scalars(
                select(Skill)
                .where(or_(Skill.normalized_name.like(pattern), Skill.aliases.any(q)))
                .order_by(Skill.normalized_name != q, Skill.name)
                .limit(limit)
            )
        )
