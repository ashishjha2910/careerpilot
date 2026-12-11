from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.database.models import ProfileSkill, User, UserProfile
from app.repositories.profiles import SECTION_MODELS, ProfileRepository, SkillRepository
from app.schemas.profile import (
    AchievementOut,
    CertificationOut,
    EducationOut,
    ExperienceOut,
    ProfileSkillIn,
    ProfileUpdate,
    ProjectOut,
)
from app.services import audit


def profile_completeness(p: UserProfile) -> int:
    """A simple, explainable completeness score used to nudge the user (not for matching)."""
    checks = [
        bool(p.full_name),
        bool(p.email),
        bool(p.phone),
        bool(p.location),
        bool(p.headline),
        bool(p.summary and len(p.summary) >= 80),
        bool(p.preferred_job_titles),
        bool(p.preferred_locations),
        bool(p.education),
        bool(p.experience),
        bool(p.projects),
        len(p.skills) >= 5,
    ]
    return round(100 * sum(checks) / len(checks))


def serialize_profile_skill(ps: ProfileSkill) -> dict[str, Any]:
    return {
        "id": ps.id,
        "skill_id": ps.skill_id,
        "skill_name": ps.skill.name,
        "category": ps.skill.category,
        "proficiency": ps.proficiency,
        "years_experience": ps.years_experience,
        "evidence": ps.evidence,
    }


def serialize_profile(p: UserProfile) -> dict[str, Any]:
    data = {c.name: getattr(p, c.name) for c in UserProfile.__table__.columns}
    data.update(
        education=[EducationOut.model_validate(x) for x in p.education],
        experience=[ExperienceOut.model_validate(x) for x in p.experience],
        projects=[ProjectOut.model_validate(x) for x in p.projects],
        certifications=[CertificationOut.model_validate(x) for x in p.certifications],
        achievements=[AchievementOut.model_validate(x) for x in p.achievements],
        skills=[serialize_profile_skill(s) for s in sorted(p.skills, key=lambda s: s.skill.name.lower())],
        completeness=profile_completeness(p),
    )
    return data


class ProfileService:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user
        self.repo = ProfileRepository(db)

    def get(self) -> UserProfile:
        profile = self.repo.get_for_user(self.user.id)
        if profile is None:
            # Accounts always get a profile at registration; this is a safety net.
            self.repo.create(self.user.id, full_name=self.user.full_name, email=self.user.email)
            profile = self.repo.get_for_user(self.user.id)
        return profile

    def update(self, data: ProfileUpdate, ip: str | None) -> UserProfile:
        profile = self.get()
        values = data.model_dump()
        values["employment_preferences"] = data.employment_preferences.model_dump()
        changed = [k for k, v in values.items() if getattr(profile, k) != v]
        for key, value in values.items():
            setattr(profile, key, value)
        audit.record(self.db, "profile.update", user_id=self.user.id, entity_type="user_profile",
                     entity_id=profile.id, ip_address=ip, details={"fields": changed})
        self.db.flush()
        self.db.refresh(profile)
        return self.get()

    # --- generic sections (education, experience, projects, certifications, achievements) ---
    def _section_or_404(self, section: str):
        if section not in SECTION_MODELS:
            raise NotFoundError(f"Unknown profile section '{section}'.")

    def add_item(self, section: str, values: dict, ip: str | None):
        self._section_or_404(section)
        profile = self.get()
        if section == "projects":
            # Same rule as migration 0003's backfill: an end date means it was finished.
            values = {**values, "status": "completed" if values.get("end_date") else "in_progress"}
        item = self.repo.add_section_item(section, profile.id, values)
        audit.record(self.db, "profile.section_create", user_id=self.user.id, entity_type=section,
                     entity_id=item.id, ip_address=ip)
        return item

    def update_item(self, section: str, item_id: uuid.UUID, values: dict, ip: str | None):
        self._section_or_404(section)
        profile = self.get()
        item = self.repo.get_section_item(section, profile.id, item_id)
        if item is None:
            raise NotFoundError("That entry no longer exists.")
        for key, value in values.items():
            setattr(item, key, value)
        if section == "projects" and item.status == "planning" and item.end_date:
            item.status = "completed"  # a completion date entered on the profile means it's done
        audit.record(self.db, "profile.section_update", user_id=self.user.id, entity_type=section,
                     entity_id=item.id, ip_address=ip)
        self.db.flush()
        self.db.refresh(item)
        return item

    def delete_item(self, section: str, item_id: uuid.UUID, ip: str | None) -> None:
        self._section_or_404(section)
        profile = self.get()
        item = self.repo.get_section_item(section, profile.id, item_id)
        if item is None:
            raise NotFoundError("That entry no longer exists.")
        self.db.delete(item)
        audit.record(self.db, "profile.section_delete", user_id=self.user.id, entity_type=section,
                     entity_id=item_id, ip_address=ip)

    # --- skills ---
    def add_skill(self, data: ProfileSkillIn, ip: str | None) -> ProfileSkill:
        profile = self.get()
        skill = SkillRepository(self.db).get_or_create(data.skill_name, data.category)
        if self.repo.find_profile_skill_by_skill(profile.id, skill.id):
            raise ConflictError(f"'{skill.name}' is already in your skills. Edit it instead.")
        ps = ProfileSkill(profile_id=profile.id, skill_id=skill.id, proficiency=data.proficiency,
                          years_experience=data.years_experience, evidence=data.evidence)
        self.db.add(ps)
        self.db.flush()
        self.db.refresh(ps)
        audit.record(self.db, "profile.skill_upsert", user_id=self.user.id, entity_type="profile_skill",
                     entity_id=ps.id, ip_address=ip, details={"skill": skill.name, "proficiency": data.proficiency})
        return ps

    def update_skill(self, profile_skill_id: uuid.UUID, data: ProfileSkillIn, ip: str | None) -> ProfileSkill:
        profile = self.get()
        ps = self.repo.get_profile_skill(profile.id, profile_skill_id)
        if ps is None:
            raise NotFoundError("That skill no longer exists.")
        skill = SkillRepository(self.db).get_or_create(data.skill_name, data.category)
        if skill.id != ps.skill_id and self.repo.find_profile_skill_by_skill(profile.id, skill.id):
            raise ConflictError(f"'{skill.name}' is already in your skills.")
        ps.skill_id = skill.id
        ps.proficiency = data.proficiency
        ps.years_experience = data.years_experience
        ps.evidence = data.evidence
        self.db.flush()
        self.db.refresh(ps)
        audit.record(self.db, "profile.skill_upsert", user_id=self.user.id, entity_type="profile_skill",
                     entity_id=ps.id, ip_address=ip, details={"skill": skill.name, "proficiency": data.proficiency})
        return ps

    def delete_skill(self, profile_skill_id: uuid.UUID, ip: str | None) -> None:
        profile = self.get()
        ps = self.repo.get_profile_skill(profile.id, profile_skill_id)
        if ps is None:
            raise NotFoundError("That skill no longer exists.")
        self.db.delete(ps)
        audit.record(self.db, "profile.skill_delete", user_id=self.user.id, entity_type="profile_skill",
                     entity_id=profile_skill_id, ip_address=ip)
