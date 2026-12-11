"""Skill gap report: goal requirements vs. the user's own profile levels, prioritised with
job-market demand from collected jobs and roadmap order. Pure scoring lives in app.core.gaps."""

from __future__ import annotations

import uuid
from collections import defaultdict

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import NotFoundError
from app.core.gaps import analyze, coverage
from app.database.models import Skill, User
from app.repositories.learning import LearningRepository
from app.services.careers import requirements_for
from app.services.roadmaps import RoadmapService

MAX_LINKS = 3


class GapAnalysisService:
    def __init__(self, db: Session, user: User, settings: Settings):
        self.db = db
        self.user = user
        self.settings = settings
        self.repo = LearningRepository(db, user.id)

    def report(self, goal_id: uuid.UUID | None = None) -> dict:
        if goal_id:
            goal = self.repo.goal(goal_id)
            if goal is None:
                raise NotFoundError("That career goal doesn't exist.")
            goals = [goal]
        else:
            goals = [g for g in self.repo.goals(include_archived=False) if g.status in ("active", "exploring")]
        levels = self.repo.profile_levels()
        demand, jobs_analyzed = self.repo.job_skill_demand()

        # Roadmap order as a dependency signal, plus open/completed tasks per skill.
        paths = self.repo.paths(statuses=["active", "paused", "draft"])
        first_position: dict[uuid.UUID, float] = {}
        open_tasks: dict[uuid.UUID, list] = defaultdict(list)
        done_tasks: dict[uuid.UUID, int] = defaultdict(int)
        for path in paths:
            flat = RoadmapService._flatten(path)
            n = max(len(flat) - 1, 1)
            for i, (_, _, t) in enumerate(flat):
                if t.skill_id is None:
                    continue
                if path.status == "active":
                    first_position[t.skill_id] = max(first_position.get(t.skill_id, 0.0), 1 - i / n)
                if t.status == "completed":
                    done_tasks[t.skill_id] += 1
                elif t.status != "skipped" and len(open_tasks[t.skill_id]) < MAX_LINKS:
                    open_tasks[t.skill_id].append({"id": t.id, "title": t.title, "status": t.status, "roadmap_id": path.id})

        rows = analyze(requirements_for(goals), levels, demand, first_position)
        res_by_skill: dict[uuid.UUID, list] = defaultdict(list)
        for r in self.repo.resources_for_skills(row.skill_id for row in rows):
            if r.status != "completed" and len(res_by_skill[r.skill_id]) < MAX_LINKS:
                res_by_skill[r.skill_id].append({"id": r.id, "title": r.title, "url": r.url, "status": r.status})

        goal_skill_ids = {row.skill_id for row in rows}
        signal_ids = [sid for sid, n in sorted(demand.items(), key=lambda kv: -kv[1]) if sid not in goal_skill_ids][:10]
        names = {s.id: s.name for s in self.db.query(Skill).filter(Skill.id.in_(signal_ids))} if signal_ids else {}

        notes = [
            "Current levels come only from your profile. Completing tasks or resources never changes them. Update your profile when you have evidence.",
            "Priority combines gap size, goal priority, demand in your collected jobs and how early the skill appears in your active roadmap.",
        ]
        if jobs_analyzed == 0:
            notes.append("No analysed jobs yet, so market demand isn't part of the priority. It will be once JobPilot analyses job descriptions.")
        return {
            "goal_ids": [g.id for g in goals],
            "rows": [{
                **{k: getattr(row, k) for k in ("skill_id", "skill_name", "current_level", "required_level", "importance", "gap",
                                                  "severity", "priority_score", "demand_jobs", "goals", "reasons")},
                "resources": res_by_skill.get(row.skill_id, []), "open_tasks": open_tasks.get(row.skill_id, []),
                "completed_tasks": done_tasks.get(row.skill_id, 0),
            } for row in rows],
            "coverage": coverage(rows),
            "market_signals": [{"skill_id": sid, "skill_name": names.get(sid, "?"), "jobs": demand[sid],
                                "current_level": levels.get(sid, "none")} for sid in signal_ids],
            "jobs_analyzed": jobs_analyzed,
            "notes": notes,
        }

