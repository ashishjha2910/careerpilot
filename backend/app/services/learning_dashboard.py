"""Learning widgets for the Overview page. Recorded activity and estimates are labelled separately."""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.gaps import analyze, coverage
from app.database.models import User
from app.repositories.learning import LearningRepository
from app.services.careers import requirements_for
from app.services.gap_analysis import GapAnalysisService
from app.services.roadmaps import RoadmapService


class LearningDashboardService:
    def __init__(self, db: Session, user: User, settings: Settings):
        self.db = db
        self.user = user
        self.settings = settings
        self.repo = LearningRepository(db, user.id)
        self.roadmaps = RoadmapService(db, user, settings)

    def summary(self) -> dict:
        today_view = self.roadmaps.today_view()
        today = today_view["date"]
        goal = self.repo.primary_goal()
        goal_block = None
        if goal:
            rows = analyze(requirements_for([goal]), self.repo.profile_levels())
            goal_block = {"id": goal.id, "title": goal.title, "target_date": goal.target_date, "coverage": coverage(rows)}

        roadmaps, milestones = [], []
        for item in self.roadmaps.list():
            if item["status"] not in ("active", "paused"):
                continue
            roadmaps.append({k: item[k] for k in ("id", "title", "status", "progress", "spent_minutes", "estimated_completion", "goal_title")})
            if item["status"] == "active":
                plan = self.roadmaps.plan_view(item["id"], days=1)
                milestones += [{**m, "roadmap_title": item["title"], "roadmap_id": item["id"]}
                               for m in plan["milestones"] if m["status"] not in ("completed", "skipped") and m["estimated_date"]]
        milestones.sort(key=lambda m: m["estimated_date"])

        gaps = GapAnalysisService(self.db, self.user, self.settings).report(goal.id if goal else None)
        top_gaps = [r for r in gaps["rows"] if r["gap"] > 0][:5]
        recommended, seen = [], set()
        for r in top_gaps:
            for res in r["resources"]:
                if res["id"] not in seen:
                    seen.add(res["id"])
                    recommended.append({**res, "skill_name": r["skill_name"]})
        tz = self.roadmaps.tz
        week = []
        for i in range(6, -1, -1):
            d = today - timedelta(days=i)
            start = datetime.combine(d, datetime.min.time(), tzinfo=tz)
            week.append({"date": d, "minutes": self.repo.minutes_between(start, start + timedelta(days=1))})
        return {
            "today": today_view,
            "primary_goal": goal_block,
            "roadmaps": roadmaps,
            "upcoming_milestones": milestones[:5],
            "top_gaps": [{k: r[k] for k in ("skill_id", "skill_name", "current_level", "required_level", "severity", "priority_score")} for r in top_gaps],
            "recommended_resources": recommended[:5],
            "weekly_activity": week,
            "has_goals": bool(self.repo.goals(include_archived=False)),
        }
