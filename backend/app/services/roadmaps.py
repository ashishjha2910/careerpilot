"""Learning roadmaps: path -> phase -> module -> task.

Rules enforced here:
- Roadmaps from templates or gap analysis start as drafts. Only the user activates them (D6).
- Task progress never changes profile skills (D5).
- Schedules are computed estimates from the user's own inputs (D7); recorded time comes from study_sessions.
"""

from __future__ import annotations

import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.content.resources import CATALOG
from app.content.roadmaps import ROADMAP_TEMPLATES_BY_KEY
from app.core.config import Settings
from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.core.gaps import analyze
from app.core.planning import DONE_STATUSES, Plan, PlanTask, build_plan, group_by_week, progress, would_create_cycle
from app.database.models import LearningModule, LearningPath, LearningPhase, LearningTask, User
from app.repositories.learning import LearningRepository
from app.repositories.profiles import SkillRepository
from app.schemas.learning import ModuleIn, PhaseIn, PrerequisitesIn, ReorderIn, RoadmapCreate, RoadmapSettings, TaskIn, TaskStatusIn
from app.services import audit
from app.services.careers import requirements_for
from app.services.resources import ResourceService

PLAN_DAYS_DEFAULT = 14


class RoadmapService:
    def __init__(self, db: Session, user: User, settings: Settings):
        self.db = db
        self.user = user
        self.settings = settings
        self.repo = LearningRepository(db, user.id)
        self.skills = SkillRepository(db)
        self.tz = ZoneInfo(settings.app_timezone)

    def today(self) -> date:
        return datetime.now(self.tz).date()

    def get(self, path_id: uuid.UUID) -> LearningPath:
        path = self.repo.path(path_id)
        if path is None:
            raise NotFoundError("That roadmap doesn't exist.")
        return path

    def _audit(self, action: str, entity_type: str, entity_id: uuid.UUID, ip: str | None, **details) -> None:
        audit.record(self.db, action, user_id=self.user.id, entity_type=entity_type, entity_id=entity_id, ip_address=ip, details=details or None)

    # ================================================================== creation
    def create(self, data: RoadmapCreate, ip: str | None) -> LearningPath:
        goal = None
        if data.goal_id:
            goal = self.repo.goal(data.goal_id)
            if goal is None:
                raise NotFoundError("That career goal doesn't exist.")
        days = sorted(set(data.study_days)) if data.study_days else [1, 2, 3, 4, 5]

        if data.mode == "template":
            t = ROADMAP_TEMPLATES_BY_KEY.get(data.template_key or "")
            if t is None:
                raise NotFoundError("Unknown roadmap template.")
            path = LearningPath(user_id=self.user.id, goal_id=goal.id if goal else None, title=data.title or t["title"],
                                description=t["description"], status="draft", source="template", template_key=t["key"],
                                hours_per_week=data.hours_per_week or t["hours_per_week"], study_days=days)
            self.db.add(path)
            self._build_from_template(path, t)
        elif data.mode == "from_goal":
            path = self._build_from_goal(goal, data, days)
        else:
            path = LearningPath(user_id=self.user.id, goal_id=goal.id if goal else None, title=data.title, status="draft",
                                source="custom", hours_per_week=data.hours_per_week or 7, study_days=days)
            self.db.add(path)
            self.db.flush()
        self._audit("roadmap.create", "learning_path", path.id, ip, mode=data.mode, template=data.template_key)
        return path

    def _build_from_template(self, path: LearningPath, t: dict) -> None:
        resources = ResourceService(self.db, self.user)
        modules: dict[str, tuple[list[LearningTask], list[str], LearningPhase]] = {}
        for pi, ph in enumerate(t["phases"]):
            phase = LearningPhase(title=ph["title"], description=ph["description"], sort_order=pi)
            path.phases.append(phase)
            for mi, m in enumerate(ph["modules"]):
                skill = self.skills.get_or_create(m["skill"]) if m["skill"] else None
                module = LearningModule(title=m["title"], topic=m["topic"], skill_id=skill.id if skill else None, sort_order=mi)
                phase.modules.append(module)
                tasks = []
                for ti, (title, ttype, minutes, res) in enumerate(m["tasks"]):
                    task = LearningTask(title=title, task_type=ttype, estimated_minutes=minutes, topic=m["topic"],
                                        skill_id=skill.id if skill else None, is_milestone=ttype == "milestone", sort_order=ti)
                    task.resources = [resources.add_from_catalog(k, audit_it=False) for k in res]
                    module.tasks.append(task)
                    tasks.append(task)
                modules[m["key"]] = (tasks, m["requires"], phase)
        self.db.flush()
        # Module dependencies: first task of a module waits for the last task of each module it builds on.
        for tasks, requires, _ in modules.values():
            for req in requires:
                tasks[0].prerequisites.append(modules[req][0][-1])
        # Checkpoints wait for every other module in their phase.
        for tasks, _, phase in modules.values():
            if len(tasks) == 1 and tasks[0].is_milestone:
                for other_tasks, _, other_phase in modules.values():
                    if other_phase is phase and other_tasks is not tasks:
                        tasks[0].prerequisites.append(other_tasks[-1])
        self.db.flush()

    def _build_from_goal(self, goal, data: RoadmapCreate, days: list[int]) -> LearningPath:
        rows = [r for r in analyze(requirements_for([goal]), self.repo.profile_levels()) if r.gap > 0]
        if not rows:
            raise ConflictError("Your profile already meets every skill target for this goal, so there are no gaps to plan for.")
        path = LearningPath(user_id=self.user.id, goal_id=goal.id, title=data.title or f"{goal.title}: close skill gaps",
                            description="Generated from your goal's current skill gaps, highest priority first. Review and edit before activating.",
                            status="draft", source="template", template_key="gap_based", hours_per_week=data.hours_per_week or 7,
                            study_days=days)
        self.db.add(path)
        resources = ResourceService(self.db, self.user)
        by_skill = defaultdict(list)
        for c in CATALOG:
            by_skill[c["skill"].lower()].append(c["key"])
        for pi, (label, importance) in enumerate((("Required skills", "required"), ("Optional skills", "optional"))):
            group = [r for r in rows if r.importance == importance]
            if not group:
                continue
            phase = LearningPhase(title=label, description=f"{len(group)} skill gap(s), ordered by priority.", sort_order=pi)
            path.phases.append(phase)
            for mi, r in enumerate(group):
                module = LearningModule(title=r.skill_name, topic=r.skill_name, skill_id=r.skill_id, sort_order=mi,
                                        description=f"From {r.current_level.replace('_', ' ')} to {r.required_level.replace('_', ' ')}.")
                phase.modules.append(module)
                order = 0
                for key in by_skill.get(r.skill_name.lower(), [])[:3]:
                    res = resources.add_from_catalog(key, audit_it=False)
                    t = LearningTask(title=f"Study: {res.title}", task_type="read", estimated_minutes=res.estimated_minutes or 90,
                                     topic=r.skill_name, skill_id=r.skill_id, sort_order=order)
                    t.resources = [res]
                    module.tasks.append(t)
                    order += 1
                module.tasks.append(LearningTask(title=f"Hands-on: build or configure something small that uses {r.skill_name}",
                                                 task_type="practice", estimated_minutes=180, topic=r.skill_name, skill_id=r.skill_id, sort_order=order))
                module.tasks.append(LearningTask(title=f"Write down evidence of what you can now do with {r.skill_name}; then review your profile level yourself",
                                                 task_type="assessment", estimated_minutes=30, topic=r.skill_name, skill_id=r.skill_id, sort_order=order + 1))
        self.db.flush()
        return path

    # ================================================================== planning & serialisation
    @staticmethod
    def _flatten(path: LearningPath) -> list[tuple[LearningPhase, LearningModule, LearningTask]]:
        return [(ph, m, t) for ph in p_sorted(path) for m in m_sorted(ph) for t in t_sorted(m)]

    def _plan(self, path: LearningPath, spent: dict | None = None) -> tuple[list, dict, list[PlanTask], Plan]:
        items = self._flatten(path)
        spent = self.repo.spent_by_task(t.id for _, _, t in items) if spent is None else spent
        ptasks = [
            PlanTask(id=t.id, estimated_minutes=t.estimated_minutes, status=t.status, order=i,
                     prerequisites=frozenset(p.id for p in t.prerequisites), deferred_until=t.deferred_until,
                     spent_minutes=spent.get(t.id, 0), is_milestone=t.is_milestone)
            for i, (_, _, t) in enumerate(items)
        ]
        today = self.today()
        start = max(today, path.start_date or today)
        used_today = 0
        if start == today:
            day_start = datetime.combine(today, datetime.min.time(), tzinfo=self.tz)
            used_today = self.repo.task_minutes_between((t.id for _, _, t in items), day_start, day_start + timedelta(days=1))
        plan = build_plan(ptasks, hours_per_week=float(path.hours_per_week), study_days=path.study_days, start=start,
                          start_day_used_minutes=used_today)
        return items, spent, ptasks, plan

    @staticmethod
    def _summary(path: LearningPath, plan: Plan) -> dict:
        on_track = None
        if path.target_end_date and plan.completion_date:
            on_track = plan.completion_date <= path.target_end_date
        elif path.target_end_date and plan.remaining_minutes and plan.completion_date is None:
            on_track = False
        return {
            "daily_capacity_minutes": plan.daily_capacity_minutes, "remaining_minutes": plan.remaining_minutes,
            "estimated_completion": plan.completion_date, "target_end_date": path.target_end_date, "on_track": on_track,
            "unschedulable_task_ids": plan.unschedulable, "truncated": plan.truncated, "is_estimate": True,
        }

    def serialize(self, path: LearningPath) -> dict:
        items, spent, ptasks, plan = self._plan(path)
        statuses = {t.id: t.status for _, _, t in items}
        pt_by_id = {p.id: p for p in ptasks}
        goal = self.repo.goal(path.goal_id) if path.goal_id else None
        phases = []
        for ph in p_sorted(path):
            ph_tasks = []
            modules = []
            for m in m_sorted(ph):
                tasks = []
                for t in t_sorted(m):
                    st = plan.scheduled.get(t.id)
                    tasks.append({
                        "id": t.id, "module_id": m.id, "title": t.title, "description": t.description, "topic": t.topic,
                        "task_type": t.task_type, "skill_id": t.skill_id, "skill_name": t.skill.name if t.skill else None,
                        "estimated_minutes": t.estimated_minutes, "spent_minutes": spent.get(t.id, 0), "status": t.status,
                        "deferred_until": t.deferred_until, "is_milestone": t.is_milestone, "is_custom": t.is_custom, "notes": t.notes,
                        "sort_order": t.sort_order, "started_at": t.started_at, "completed_at": t.completed_at,
                        "prerequisite_ids": [p.id for p in t.prerequisites],
                        "blocked_by": [p.id for p in t.prerequisites if statuses.get(p.id, p.status) not in DONE_STATUSES],
                        "resources": [{"id": r.id, "title": r.title, "url": r.url, "resource_type": r.resource_type, "status": r.status} for r in t.resources],
                        "planned_start": st.start if st else None,
                    })
                m_pt = [pt_by_id[t.id] for t in m.tasks]
                ph_tasks += m_pt
                modules.append({"id": m.id, "phase_id": ph.id, "title": m.title, "description": m.description, "topic": m.topic,
                                "skill_id": m.skill_id, "skill_name": m.skill.name if m.skill else None, "sort_order": m.sort_order,
                                "tasks": tasks, "progress": progress(m_pt)})
            phases.append({"id": ph.id, "title": ph.title, "description": ph.description, "sort_order": ph.sort_order,
                           "modules": modules, "progress": progress(ph_tasks)})
        data = {c.name: getattr(path, c.name) for c in LearningPath.__table__.columns}
        data.update(goal_title=goal.title if goal else None, phases=phases, progress=progress(ptasks),
                    spent_minutes=self.repo.spent_by_path().get(path.id, 0), plan=self._summary(path, plan))
        return data

    def list(self) -> list[dict]:
        goals = {g.id: g.title for g in self.repo.goals()}
        spent_paths = self.repo.spent_by_path()
        out = []
        for path in self.repo.paths():
            _, _, ptasks, plan = self._plan(path)
            out.append({"id": path.id, "title": path.title, "status": path.status, "source": path.source, "goal_id": path.goal_id,
                        "goal_title": goals.get(path.goal_id), "hours_per_week": path.hours_per_week, "progress": progress(ptasks),
                        "spent_minutes": spent_paths.get(path.id, 0), "estimated_completion": plan.completion_date,
                        "updated_at": path.updated_at})
        return out

    def plan_view(self, path_id: uuid.UUID, days: int = PLAN_DAYS_DEFAULT) -> dict:
        path = self.get(path_id)
        items, _, _, plan = self._plan(path)
        meta = {t.id: (ph, m, t) for ph, m, t in items}
        start = max(self.today(), path.start_date or self.today())
        day_list = []
        for i in range(days):
            d = start + timedelta(days=i)
            entries = [self._planned_item(path, meta[tid], minutes) for tid, minutes in plan.days.get(d, [])]
            day_list.append({"date": d, "minutes": sum(e["minutes"] for e in entries), "items": entries})
        week_tasks: dict[date, set] = defaultdict(set)
        for d, entries in plan.days.items():
            for tid, _ in entries:
                week_tasks[d - timedelta(days=d.isoweekday() - 1)].add(tid)
        weeks = [{"week_start": w, "minutes": m, "task_count": len(week_tasks[w])} for w, m in group_by_week(plan).items()]
        milestones = []
        months: dict[str, dict] = defaultdict(lambda: {"minutes": 0, "milestones": []})
        for d, entries in plan.days.items():
            months[d.strftime("%Y-%m")]["minutes"] += sum(m for _, m in entries)
        for ph, _, t in items:
            if t.is_milestone:
                st = plan.scheduled.get(t.id)
                est = st.end if st else (t.completed_at.date() if t.completed_at else None)
                milestones.append({"task_id": t.id, "title": t.title, "phase": ph.title, "estimated_date": est, "status": t.status})
                if est:
                    months[est.strftime("%Y-%m")]["milestones"].append(t.title)
        return {
            "roadmap_id": path.id, "status": path.status, "summary": self._summary(path, plan), "days": day_list, "weeks": weeks,
            "months": [{"month": k, **v} for k, v in sorted(months.items())], "milestones": milestones,
        }

    @staticmethod
    def _planned_item(path: LearningPath, meta: tuple, minutes: int) -> dict:
        ph, m, t = meta
        return {"task_id": t.id, "title": t.title, "minutes": minutes, "task_type": t.task_type, "status": t.status,
                "phase": ph.title, "module": m.title, "roadmap_id": path.id, "roadmap_title": path.title}

    def today_view(self) -> dict:
        today = self.today()
        planned, in_progress = [], []
        active = self.repo.paths(statuses=["active"])
        for path in active:
            items, _, _, plan = self._plan(path)
            meta = {t.id: (ph, m, t) for ph, m, t in items}
            planned += [self._planned_item(path, meta[tid], minutes) for tid, minutes in plan.days.get(today, [])]
            in_progress += [self._planned_item(path, x, x[2].estimated_minutes) for x in items if x[2].status == "in_progress"]
        start_today = datetime.combine(today, datetime.min.time(), tzinfo=self.tz)
        start_week = start_today - timedelta(days=today.isoweekday() - 1)
        return {
            "date": today, "planned": planned, "in_progress": in_progress,
            "minutes_logged_today": self.repo.minutes_between(start_today, start_today + timedelta(days=1)),
            "minutes_logged_this_week": self.repo.minutes_between(start_week, start_week + timedelta(days=7)),
            "streak_days": self._streak(today), "active_roadmaps": len(active),
        }

    def _streak(self, today: date) -> int:
        since = datetime.combine(today - timedelta(days=400), datetime.min.time(), tzinfo=self.tz)
        days = {ts.astimezone(self.tz).date() for ts in self.repo.session_start_times(since)}
        cursor = today if today in days else today - timedelta(days=1)
        streak = 0
        while cursor in days:
            streak += 1
            cursor -= timedelta(days=1)
        return streak

    def estimates_by_goal(self) -> dict[uuid.UUID, tuple[float, date | None]]:
        out: dict[uuid.UUID, tuple[float, date | None]] = {}
        for path in self.repo.paths(statuses=["active", "paused", "draft"]):
            if path.goal_id is None:
                continue
            _, _, _, plan = self._plan(path)
            hours, done = out.get(path.goal_id, (0.0, None))
            later = max(filter(None, [done, plan.completion_date]), default=None)
            out[path.goal_id] = (round(hours + plan.remaining_minutes / 60, 1), later)
        return out

    # ================================================================== roadmap lifecycle
    def update_settings(self, path_id: uuid.UUID, data: RoadmapSettings, ip: str | None) -> LearningPath:
        path = self.get(path_id)
        if data.goal_id and self.repo.goal(data.goal_id) is None:
            raise NotFoundError("That career goal doesn't exist.")
        for k, v in data.model_dump().items():
            setattr(path, k, v)
        self._audit("roadmap.update", "learning_path", path.id, ip)
        self.db.flush()
        return path

    def transition(self, path_id: uuid.UUID, action: str, ip: str | None) -> LearningPath:
        path = self.get(path_id)
        now = datetime.now(UTC)
        allowed = {
            "activate": {"draft"}, "pause": {"active"}, "resume": {"paused"},
            "complete": {"active", "paused"}, "archive": {"active", "paused", "completed"}, "reopen": {"completed", "archived"},
        }
        if action not in allowed:
            raise NotFoundError("Unknown roadmap action.")
        if path.status not in allowed[action]:
            hint = " Delete a draft you don't want instead." if action == "archive" and path.status == "draft" else ""
            raise ConflictError(f"Can't {action} a roadmap that is {path.status}.{hint}")
        if action == "activate":
            if not any(m.tasks for ph in path.phases for m in ph.modules):
                raise ConflictError("Add at least one task before activating this roadmap.")
            path.status, path.activated_at = "active", now
            path.start_date = path.start_date or self.today()
        elif action == "pause":
            path.status, path.paused_at = "paused", now
        elif action in ("resume", "reopen"):
            path.status, path.paused_at, path.completed_at = "active", None, None
        elif action == "complete":
            path.status, path.completed_at = "completed", now
        elif action == "archive":
            path.status = "archived"
        self._audit(f"roadmap.{action}", "learning_path", path.id, ip)
        self.db.flush()
        return path

    def delete(self, path_id: uuid.UUID, ip: str | None) -> None:
        path = self.get(path_id)
        self.db.delete(path)
        self._audit("roadmap.delete", "learning_path", path_id, ip, title=path.title)

    # ================================================================== structure editing
    def _next_order(self, model, parent_col, parent_id) -> int:
        # `max or -1` would treat an existing position 0 as "none" and hand out 0 again.
        current = self.db.scalar(select(func.max(model.sort_order)).where(parent_col == parent_id))
        return 0 if current is None else current + 1

    def _touch(self, path_id: uuid.UUID) -> None:
        self.db.execute(LearningPath.__table__.update().where(LearningPath.id == path_id).values(updated_at=func.now()))

    def add_phase(self, path_id: uuid.UUID, data: PhaseIn, ip: str | None) -> LearningPhase:
        path = self.get(path_id)
        phase = LearningPhase(path_id=path.id, sort_order=self._next_order(LearningPhase, LearningPhase.path_id, path.id), **data.model_dump())
        self.db.add(phase)
        self.db.flush()
        self._touch(path.id)
        return phase

    def update_phase(self, phase_id: uuid.UUID, data: PhaseIn) -> LearningPhase:
        phase = self.repo.phase(phase_id) or _404("phase")
        for k, v in data.model_dump().items():
            setattr(phase, k, v)
        self._touch(phase.path_id)
        self.db.flush()
        return phase

    def delete_phase(self, phase_id: uuid.UUID, ip: str | None) -> None:
        phase = self.repo.phase(phase_id) or _404("phase")
        self._touch(phase.path_id)
        self.db.delete(phase)

    def add_module(self, phase_id: uuid.UUID, data: ModuleIn) -> LearningModule:
        phase = self.repo.phase(phase_id) or _404("phase")
        skill = self.skills.get_or_create(data.skill_name) if data.skill_name else None
        module = LearningModule(phase_id=phase.id, title=data.title, description=data.description, topic=data.topic,
                                skill_id=skill.id if skill else None,
                                sort_order=self._next_order(LearningModule, LearningModule.phase_id, phase.id))
        self.db.add(module)
        self.db.flush()
        self._touch(phase.path_id)
        return module

    def update_module(self, module_id: uuid.UUID, data: ModuleIn) -> LearningModule:
        module = self.repo.module(module_id) or _404("module")
        module.title, module.description, module.topic = data.title, data.description, data.topic
        module.skill_id = self.skills.get_or_create(data.skill_name).id if data.skill_name else None
        self._touch(self.repo.path_id_for_module(module.id))
        self.db.flush()
        return module

    def delete_module(self, module_id: uuid.UUID) -> None:
        module = self.repo.module(module_id) or _404("module")
        self._touch(self.repo.path_id_for_module(module.id))
        self.db.delete(module)

    def _apply_task(self, task: LearningTask, data: TaskIn) -> None:
        task.title, task.description, task.topic, task.task_type = data.title, data.description, data.topic, data.task_type
        task.estimated_minutes, task.is_milestone, task.notes = data.estimated_minutes, data.is_milestone, data.notes
        task.skill_id = self.skills.get_or_create(data.skill_name).id if data.skill_name else None
        found = self.repo.resources_by_ids(data.resource_ids)
        if len(found) != len(set(data.resource_ids)):
            raise NotFoundError("One of the selected resources doesn't exist.")
        task.resources = found

    def add_task(self, module_id: uuid.UUID, data: TaskIn, ip: str | None) -> LearningTask:
        module = self.repo.module(module_id) or _404("module")
        task = LearningTask(module_id=module.id, is_custom=True, sort_order=self._next_order(LearningTask, LearningTask.module_id, module.id))
        self._apply_task(task, data)
        self.db.add(task)
        self.db.flush()
        path_id = self.repo.path_id_for_module(module.id)
        self._touch(path_id)
        self._audit("roadmap.task_create", "learning_task", task.id, ip)
        return task

    def update_task(self, task_id: uuid.UUID, data: TaskIn) -> LearningTask:
        task = self.repo.task(task_id) or _404("task")
        self._apply_task(task, data)
        self._touch(self.repo.path_id_for_task(task.id))
        self.db.flush()
        return task

    def delete_task(self, task_id: uuid.UUID, ip: str | None) -> None:
        task = self.repo.task(task_id) or _404("task")
        self._touch(self.repo.path_id_for_task(task.id))
        self.db.delete(task)
        self._audit("roadmap.task_delete", "learning_task", task_id, ip)

    def set_status(self, task_id: uuid.UUID, data: TaskStatusIn, ip: str | None) -> LearningTask:
        task = self.repo.task(task_id) or _404("task")
        path = self.get(self.repo.path_id_for_task(task.id))
        if path.status == "draft":
            raise ConflictError("Review and activate this roadmap before tracking progress on it.")
        if data.status == "completed" and not data.force:
            pending = [p.title for p in task.prerequisites if p.status not in DONE_STATUSES]
            if pending:
                raise ConflictError("This task builds on unfinished tasks. Complete them first, or confirm to mark it done anyway.",
                                    details={"blocked_by": pending})
        if data.deferred_until and data.deferred_until < self.today():
            raise ValidationFailedError("Defer to today or a later date.")
        now = datetime.now(UTC)
        previous = task.status
        task.status = data.status
        task.deferred_until = data.deferred_until if data.status == "deferred" else None
        task.completed_at = (task.completed_at or now) if data.status == "completed" else None
        if data.status in ("in_progress", "completed") and task.started_at is None:
            task.started_at = now
        self._touch(path.id)
        self.db.flush()
        if previous != data.status:
            self._audit("roadmap.task_status", "learning_task", task.id, ip, status=data.status, previous=previous)
        return task

    def set_notes(self, task_id: uuid.UUID, notes: str | None) -> LearningTask:
        task = self.repo.task(task_id) or _404("task")
        task.notes = notes
        self.db.flush()
        return task

    def reorder(self, path_id: uuid.UUID, data: ReorderIn) -> None:
        path = self.get(path_id)
        if data.level == "phases":
            if data.parent_id != path.id:
                raise ValidationFailedError("parent_id must be the roadmap id when reordering phases.")
            children = path.phases
        elif data.level == "modules":
            phase = next((p for p in path.phases if p.id == data.parent_id), None) or _404("phase")
            children = phase.modules
        else:
            module = next((m for p in path.phases for m in p.modules if m.id == data.parent_id), None) or _404("module")
            children = module.tasks
        if sorted(c.id for c in children) != sorted(data.ordered_ids) or len(set(data.ordered_ids)) != len(data.ordered_ids):
            raise ValidationFailedError("ordered_ids must list each item exactly once.")
        by_id = {c.id: c for c in children}
        for i, cid in enumerate(data.ordered_ids):
            by_id[cid].sort_order = i
        self._touch(path.id)
        self.db.flush()

    def set_prerequisites(self, task_id: uuid.UUID, data: PrerequisitesIn) -> LearningTask:
        task = self.repo.task(task_id) or _404("task")
        path = self.get(self.repo.path_id_for_task(task.id))
        in_path = {t.id: t for _, _, t in self._flatten(path)}
        wanted = list(dict.fromkeys(data.prerequisite_ids))
        if any(pid not in in_path for pid in wanted):
            raise ValidationFailedError("Prerequisites must be tasks in the same roadmap.")
        graph = {tid: [p.id for p in t.prerequisites] for tid, t in in_path.items() if tid != task.id}
        graph[task.id] = []
        for pid in wanted:
            if would_create_cycle(graph, task.id, pid):
                raise ConflictError(f"'{in_path[pid].title}' already depends on this task, so it can't also be its prerequisite.")
            graph[task.id].append(pid)
        task.prerequisites = [in_path[pid] for pid in wanted]
        self._touch(path.id)
        self.db.flush()
        return task


def p_sorted(path: LearningPath) -> list[LearningPhase]:
    return sorted(path.phases, key=lambda p: (p.sort_order, str(p.id)))


def m_sorted(phase: LearningPhase) -> list[LearningModule]:
    return sorted(phase.modules, key=lambda m: (m.sort_order, str(m.id)))


def t_sorted(module: LearningModule) -> list[LearningTask]:
    return sorted(module.tasks, key=lambda t: (t.sort_order, str(t.id)))


def _404(what: str):
    raise NotFoundError(f"That {what} doesn't exist.")
