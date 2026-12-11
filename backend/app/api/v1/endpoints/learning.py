from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from fastapi import APIRouter, Query, status

from app.api.deps import DB, AppSettings, Client, Current
from app.content.roadmaps import ROADMAP_TEMPLATES, template_summary
from app.schemas.learning import (
    GapReport,
    ModuleIn,
    PhaseIn,
    PlanOut,
    PrerequisitesIn,
    ReorderIn,
    RoadmapCreate,
    RoadmapListItem,
    RoadmapOut,
    RoadmapSettings,
    StudySessionIn,
    StudySessionOut,
    TaskIn,
    TaskNotesIn,
    TaskStatusIn,
    TodayOut,
)
from app.services.gap_analysis import GapAnalysisService
from app.services.learning_dashboard import LearningDashboardService
from app.services.roadmaps import RoadmapService
from app.services.study import StudyService

router = APIRouter(tags=["learning"])


def _svc(db, current, settings) -> RoadmapService:
    return RoadmapService(db, current.user, settings)


def _tree(db, current, settings, path_id: uuid.UUID) -> dict:
    db.expire_all()  # re-read after structural changes so ordering and relationships are current
    svc = _svc(db, current, settings)
    return svc.serialize(svc.get(path_id))


# ---------------------------------------------------------------- roadmaps
@router.get("/roadmaps/templates", summary="Predefined roadmap templates")
def roadmap_templates(current: Current):
    return [template_summary(t) for t in ROADMAP_TEMPLATES]


@router.get("/roadmaps", response_model=list[RoadmapListItem])
def list_roadmaps(current: Current, db: DB, settings: AppSettings):
    return _svc(db, current, settings).list()


@router.post("/roadmaps", response_model=RoadmapOut, status_code=status.HTTP_201_CREATED,
             summary="Create a draft roadmap (template, from a goal's gaps, or blank)")
def create_roadmap(body: RoadmapCreate, current: Current, db: DB, settings: AppSettings, client: Client):
    path = _svc(db, current, settings).create(body, client.ip)
    db.commit()
    return _tree(db, current, settings, path.id)


@router.get("/roadmaps/{path_id}", response_model=RoadmapOut)
def get_roadmap(path_id: uuid.UUID, current: Current, db: DB, settings: AppSettings):
    return _tree(db, current, settings, path_id)


@router.put("/roadmaps/{path_id}", response_model=RoadmapOut, summary="Update title, schedule settings and linked goal")
def update_roadmap(path_id: uuid.UUID, body: RoadmapSettings, current: Current, db: DB, settings: AppSettings, client: Client):
    _svc(db, current, settings).update_settings(path_id, body, client.ip)
    db.commit()
    return _tree(db, current, settings, path_id)


@router.post("/roadmaps/{path_id}/actions/{action}", response_model=RoadmapOut,
             summary="activate (approve a draft), pause, resume, complete, archive, reopen")
def roadmap_action(path_id: uuid.UUID, action: Literal["activate", "pause", "resume", "complete", "archive", "reopen"],
                   current: Current, db: DB, settings: AppSettings, client: Client):
    _svc(db, current, settings).transition(path_id, action, client.ip)
    db.commit()
    return _tree(db, current, settings, path_id)


@router.delete("/roadmaps/{path_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_roadmap(path_id: uuid.UUID, current: Current, db: DB, settings: AppSettings, client: Client):
    _svc(db, current, settings).delete(path_id, client.ip)
    db.commit()


@router.get("/roadmaps/{path_id}/plan", response_model=PlanOut, summary="Estimated daily/weekly/monthly plan")
def roadmap_plan(path_id: uuid.UUID, current: Current, db: DB, settings: AppSettings, days: int = Query(14, ge=1, le=92)):
    return _svc(db, current, settings).plan_view(path_id, days)


@router.post("/roadmaps/{path_id}/reorder", response_model=RoadmapOut)
def reorder(path_id: uuid.UUID, body: ReorderIn, current: Current, db: DB, settings: AppSettings):
    _svc(db, current, settings).reorder(path_id, body)
    db.commit()
    return _tree(db, current, settings, path_id)


@router.post("/roadmaps/{path_id}/phases", response_model=RoadmapOut, status_code=status.HTTP_201_CREATED)
def add_phase(path_id: uuid.UUID, body: PhaseIn, current: Current, db: DB, settings: AppSettings, client: Client):
    _svc(db, current, settings).add_phase(path_id, body, client.ip)
    db.commit()
    return _tree(db, current, settings, path_id)


@router.put("/roadmap-phases/{phase_id}", response_model=RoadmapOut)
def update_phase(phase_id: uuid.UUID, body: PhaseIn, current: Current, db: DB, settings: AppSettings):
    phase = _svc(db, current, settings).update_phase(phase_id, body)
    db.commit()
    return _tree(db, current, settings, phase.path_id)


@router.delete("/roadmap-phases/{phase_id}", response_model=RoadmapOut)
def delete_phase(phase_id: uuid.UUID, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = _svc(db, current, settings)
    phase = svc.repo.phase(phase_id)
    path_id = phase.path_id if phase else None
    svc.delete_phase(phase_id, client.ip)
    db.commit()
    return _tree(db, current, settings, path_id)


@router.post("/roadmap-phases/{phase_id}/modules", response_model=RoadmapOut, status_code=status.HTTP_201_CREATED)
def add_module(phase_id: uuid.UUID, body: ModuleIn, current: Current, db: DB, settings: AppSettings):
    svc = _svc(db, current, settings)
    module = svc.add_module(phase_id, body)
    db.commit()
    return _tree(db, current, settings, svc.repo.path_id_for_module(module.id))


@router.put("/roadmap-modules/{module_id}", response_model=RoadmapOut)
def update_module(module_id: uuid.UUID, body: ModuleIn, current: Current, db: DB, settings: AppSettings):
    svc = _svc(db, current, settings)
    module = svc.update_module(module_id, body)
    db.commit()
    return _tree(db, current, settings, svc.repo.path_id_for_module(module.id))


@router.delete("/roadmap-modules/{module_id}", response_model=RoadmapOut)
def delete_module(module_id: uuid.UUID, current: Current, db: DB, settings: AppSettings):
    svc = _svc(db, current, settings)
    path_id = svc.repo.path_id_for_module(module_id) if svc.repo.module(module_id) else None
    svc.delete_module(module_id)
    db.commit()
    return _tree(db, current, settings, path_id)


@router.post("/roadmap-modules/{module_id}/tasks", response_model=RoadmapOut, status_code=status.HTTP_201_CREATED,
             summary="Add a custom task")
def add_task(module_id: uuid.UUID, body: TaskIn, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = _svc(db, current, settings)
    task = svc.add_task(module_id, body, client.ip)
    db.commit()
    return _tree(db, current, settings, svc.repo.path_id_for_task(task.id))


@router.put("/roadmap-tasks/{task_id}", response_model=RoadmapOut)
def update_task(task_id: uuid.UUID, body: TaskIn, current: Current, db: DB, settings: AppSettings):
    svc = _svc(db, current, settings)
    task = svc.update_task(task_id, body)
    db.commit()
    return _tree(db, current, settings, svc.repo.path_id_for_task(task.id))


@router.delete("/roadmap-tasks/{task_id}", response_model=RoadmapOut)
def delete_task(task_id: uuid.UUID, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = _svc(db, current, settings)
    path_id = svc.repo.path_id_for_task(task_id) if svc.repo.task(task_id) else None
    svc.delete_task(task_id, client.ip)
    db.commit()
    return _tree(db, current, settings, path_id)


@router.post("/roadmap-tasks/{task_id}/status", response_model=RoadmapOut,
             summary="Mark todo / in progress / completed / skipped / deferred")
def task_status(task_id: uuid.UUID, body: TaskStatusIn, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = _svc(db, current, settings)
    task = svc.set_status(task_id, body, client.ip)
    db.commit()
    return _tree(db, current, settings, svc.repo.path_id_for_task(task.id))


@router.put("/roadmap-tasks/{task_id}/notes", response_model=RoadmapOut)
def task_notes(task_id: uuid.UUID, body: TaskNotesIn, current: Current, db: DB, settings: AppSettings):
    svc = _svc(db, current, settings)
    task = svc.set_notes(task_id, body.notes)
    db.commit()
    return _tree(db, current, settings, svc.repo.path_id_for_task(task.id))


@router.put("/roadmap-tasks/{task_id}/prerequisites", response_model=RoadmapOut)
def task_prerequisites(task_id: uuid.UUID, body: PrerequisitesIn, current: Current, db: DB, settings: AppSettings):
    svc = _svc(db, current, settings)
    task = svc.set_prerequisites(task_id, body)
    db.commit()
    return _tree(db, current, settings, svc.repo.path_id_for_task(task.id))


# ---------------------------------------------------------------- today & study time
@router.get("/learning/today", response_model=TodayOut, summary="Today's planned tasks across active roadmaps")
def today(current: Current, db: DB, settings: AppSettings):
    return _svc(db, current, settings).today_view()


@router.get("/learning/dashboard", summary="Learning widgets for the Overview page")
def learning_dashboard(current: Current, db: DB, settings: AppSettings):
    return LearningDashboardService(db, current.user, settings).summary()


@router.get("/study-sessions", response_model=list[StudySessionOut])
def list_sessions(current: Current, db: DB, start: datetime | None = Query(None, alias="from"), end: datetime | None = Query(None, alias="to"),
                  limit: int = Query(100, ge=1, le=500)):
    return StudyService(db, current.user).list(start, end, limit)


@router.post("/study-sessions", response_model=StudySessionOut, status_code=status.HTTP_201_CREATED, summary="Log study time")
def log_session(body: StudySessionIn, current: Current, db: DB, client: Client):
    session = StudyService(db, current.user).log(body, client.ip)
    db.commit()
    return {**{c.name: getattr(session, c.name) for c in session.__table__.columns}, "task_title": None}


@router.delete("/study-sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_session(session_id: uuid.UUID, current: Current, db: DB, client: Client):
    StudyService(db, current.user).delete(session_id, client.ip)
    db.commit()


# ---------------------------------------------------------------- skill gaps
@router.get("/skill-gaps", response_model=GapReport, summary="Skill gaps for one goal or all active goals")
def skill_gaps(current: Current, db: DB, settings: AppSettings, goal_id: uuid.UUID | None = None):
    return GapAnalysisService(db, current.user, settings).report(goal_id)
