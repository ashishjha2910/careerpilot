"""Career goals: CRUD, one primary goal, templates, required skills and comparison."""

from __future__ import annotations

import uuid
from collections import Counter
from datetime import date
from decimal import Decimal

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.content.goals import GOAL_TEMPLATES, GOAL_TEMPLATES_BY_KEY
from app.core.errors import ConflictError, NotFoundError
from app.core.gaps import Requirement, analyze, coverage
from app.database.models import CareerGoal, CareerGoalSkill, User
from app.repositories.learning import LearningRepository
from app.repositories.profiles import SkillRepository
from app.schemas.careers import GoalCreate, GoalFromTemplate, GoalIn, GoalSkillIn
from app.services import audit


def requirements_for(goals: list[CareerGoal]) -> list[Requirement]:
    return [
        Requirement(skill_id=gs.skill_id, skill_name=gs.skill.name, required_level=gs.required_level, importance=gs.importance,
                    goal_id=g.id, goal_title=g.title, goal_priority=g.priority)
        for g in goals for gs in g.skills
    ]


class CareerGoalService:
    def __init__(self, db: Session, user: User):
        self.db = db
        self.user = user
        self.repo = LearningRepository(db, user.id)
        self.skills = SkillRepository(db)

    # ------------------------------------------------------------ serialisation
    def serialize(self, goal: CareerGoal, levels: dict | None = None, roadmap_counts: dict | None = None) -> dict:
        levels = self.repo.profile_levels() if levels is None else levels
        rows = {r.skill_id: r for r in analyze(requirements_for([goal]), levels)}
        skills = []
        for gs in sorted(goal.skills, key=lambda s: (s.importance != "required", s.skill.name.lower())):
            r = rows[gs.skill_id]
            skills.append({
                "id": gs.id, "skill_id": gs.skill_id, "skill_name": gs.skill.name, "category": gs.skill.category,
                "importance": gs.importance, "required_level": gs.required_level, "current_level": r.current_level,
                "gap": r.gap, "notes": gs.notes,
            })
        counts = self.repo.roadmap_counts_by_goal() if roadmap_counts is None else roadmap_counts
        data = {c.name: getattr(goal, c.name) for c in CareerGoal.__table__.columns}
        data.update(skills=skills, coverage=coverage(rows.values()), roadmap_count=counts.get(goal.id, 0))
        return data

    def list(self) -> list[dict]:
        levels, counts = self.repo.profile_levels(), self.repo.roadmap_counts_by_goal()
        return [self.serialize(g, levels, counts) for g in self.repo.goals()]

    def get(self, goal_id: uuid.UUID) -> CareerGoal:
        goal = self.repo.goal(goal_id)
        if goal is None:
            raise NotFoundError("That career goal doesn't exist.")
        return goal

    # ------------------------------------------------------------ writes
    def _set_skills(self, goal: CareerGoal, skills: list[GoalSkillIn]) -> None:
        wanted: dict[uuid.UUID, GoalSkillIn] = {}
        for s in skills:
            skill = self.skills.get_or_create(s.skill_name, s.category)
            if skill.id in wanted:
                raise ConflictError(f"'{skill.name}' is listed twice (names and aliases count as the same skill).")
            wanted[skill.id] = s
        existing = {gs.skill_id: gs for gs in goal.skills}
        for skill_id, gs in existing.items():
            if skill_id not in wanted:
                goal.skills.remove(gs)
        for skill_id, s in wanted.items():
            gs = existing.get(skill_id)
            if gs is None:
                goal.skills.append(CareerGoalSkill(skill_id=skill_id, importance=s.importance, required_level=s.required_level, notes=s.notes))
            else:
                gs.importance, gs.required_level, gs.notes = s.importance, s.required_level, s.notes
        self.db.flush()

    def _make_primary(self, goal: CareerGoal) -> None:
        # Clear first: the partial unique index allows only one primary goal per user.
        self.db.execute(update(CareerGoal).where(CareerGoal.user_id == self.user.id, CareerGoal.id != goal.id).values(is_primary=False))
        self.db.flush()
        goal.is_primary = True
        if goal.status in ("exploring", "paused", "archived"):
            goal.status = "active"
        self.db.flush()

    def create(self, data: GoalCreate, ip: str | None) -> CareerGoal:
        values = data.model_dump(exclude={"skills", "make_primary"})
        goal = CareerGoal(user_id=self.user.id, **values)
        self.db.add(goal)
        self.db.flush()
        self._set_skills(goal, data.skills)
        if data.make_primary or self.repo.primary_goal() is None:
            self._make_primary(goal)
        audit.record(self.db, "career_goal.create", user_id=self.user.id, entity_type="career_goal", entity_id=goal.id, ip_address=ip)
        return goal

    def create_from_template(self, data: GoalFromTemplate, ip: str | None) -> CareerGoal:
        t = GOAL_TEMPLATES_BY_KEY.get(data.template_key)
        if t is None:
            raise NotFoundError("Unknown goal template.")
        skills = [GoalSkillIn(skill_name=s["skill"], category=s["category"], importance="required", required_level=s["level"]) for s in t["required"]]
        skills += [GoalSkillIn(skill_name=s["skill"], category=s["category"], importance="optional", required_level=s["level"]) for s in t["optional"]]
        goal = self.create(GoalCreate(
            title=t["title"], description=t["description"], min_experience_years=Decimal(str(t["min_experience_years"])),
            certification_recommendations=t["certifications"], skills=skills, make_primary=data.make_primary,
        ), ip)
        goal.template_key = t["key"]
        return goal

    def update(self, goal_id: uuid.UUID, data: GoalIn, ip: str | None) -> CareerGoal:
        goal = self.get(goal_id)
        for k, v in data.model_dump().items():
            setattr(goal, k, v)
        if goal.status == "archived" and goal.is_primary:
            goal.is_primary = False
        audit.record(self.db, "career_goal.update", user_id=self.user.id, entity_type="career_goal", entity_id=goal.id, ip_address=ip)
        self.db.flush()
        return goal

    def replace_skills(self, goal_id: uuid.UUID, skills: list[GoalSkillIn], ip: str | None) -> CareerGoal:
        goal = self.get(goal_id)
        self._set_skills(goal, skills)
        audit.record(self.db, "career_goal.skills", user_id=self.user.id, entity_type="career_goal", entity_id=goal.id,
                     ip_address=ip, details={"skills": len(skills)})
        return goal

    def make_primary(self, goal_id: uuid.UUID, ip: str | None) -> CareerGoal:
        goal = self.get(goal_id)
        self._make_primary(goal)
        audit.record(self.db, "career_goal.primary", user_id=self.user.id, entity_type="career_goal", entity_id=goal.id, ip_address=ip)
        return goal

    def delete(self, goal_id: uuid.UUID, ip: str | None) -> None:
        goal = self.get(goal_id)
        self.db.delete(goal)  # roadmaps keep existing (goal_id -> NULL)
        audit.record(self.db, "career_goal.delete", user_id=self.user.id, entity_type="career_goal", entity_id=goal_id,
                     ip_address=ip, details={"title": goal.title})

    # ------------------------------------------------------------ templates & comparison
    def templates(self) -> list[dict]:
        existing = {g.template_key for g in self.repo.goals() if g.template_key}
        return [{k: t[k] for k in ("key", "title", "description", "min_experience_years", "required", "optional",
                                   "roadmap_template")} | {"certifications": t["certifications"], "already_added": t["key"] in existing}
                for t in GOAL_TEMPLATES]

    def compare(self, goal_ids: list[uuid.UUID] | None, roadmap_estimates: dict[uuid.UUID, tuple[float, date | None]]) -> list[dict]:
        goals = [g for g in self.repo.goals(include_archived=False) if not goal_ids or g.id in goal_ids]
        levels = self.repo.profile_levels()
        out = []
        for g in goals:
            rows = analyze(requirements_for([g]), levels)
            hours, done = roadmap_estimates.get(g.id, (None, None))
            out.append({
                "goal_id": g.id, "title": g.title, "priority": g.priority, "is_primary": g.is_primary,
                "coverage": coverage(rows), "gaps_by_severity": dict(Counter(r.severity for r in rows)),
                "remaining_roadmap_hours": hours, "estimated_completion": done,
                "skills": {r.skill_name: r.severity for r in rows},
            })
        return out
