from __future__ import annotations

import uuid

from fastapi import APIRouter, Query, status

from app.api.deps import DB, AppSettings, Client, Current
from app.schemas.careers import GoalComparison, GoalCreate, GoalFromTemplate, GoalIn, GoalOut, GoalSkillsReplace, GoalTemplateOut
from app.services.careers import CareerGoalService
from app.services.roadmaps import RoadmapService

router = APIRouter(prefix="/career-goals", tags=["career goals"])


@router.get("", response_model=list[GoalOut], summary="All career goals with skill coverage")
def list_goals(current: Current, db: DB):
    return CareerGoalService(db, current.user).list()


@router.get("/templates", response_model=list[GoalTemplateOut], summary="Starting templates for common target roles")
def templates(current: Current, db: DB):
    return CareerGoalService(db, current.user).templates()


@router.get("/compare", response_model=list[GoalComparison], summary="Compare career paths side by side")
def compare(current: Current, db: DB, settings: AppSettings, ids: list[uuid.UUID] | None = Query(None, max_length=10)):
    estimates = RoadmapService(db, current.user, settings).estimates_by_goal()
    return CareerGoalService(db, current.user).compare(ids, estimates)


@router.post("", response_model=GoalOut, status_code=status.HTTP_201_CREATED)
def create_goal(body: GoalCreate, current: Current, db: DB, client: Client):
    svc = CareerGoalService(db, current.user)
    goal = svc.create(body, client.ip)
    db.commit()
    return svc.serialize(goal)


@router.post("/from-template", response_model=GoalOut, status_code=status.HTTP_201_CREATED)
def create_from_template(body: GoalFromTemplate, current: Current, db: DB, client: Client):
    svc = CareerGoalService(db, current.user)
    goal = svc.create_from_template(body, client.ip)
    db.commit()
    return svc.serialize(goal)


@router.get("/{goal_id}", response_model=GoalOut)
def get_goal(goal_id: uuid.UUID, current: Current, db: DB):
    svc = CareerGoalService(db, current.user)
    return svc.serialize(svc.get(goal_id))


@router.put("/{goal_id}", response_model=GoalOut)
def update_goal(goal_id: uuid.UUID, body: GoalIn, current: Current, db: DB, client: Client):
    svc = CareerGoalService(db, current.user)
    goal = svc.update(goal_id, body, client.ip)
    db.commit()
    return svc.serialize(goal)


@router.put("/{goal_id}/skills", response_model=GoalOut, summary="Replace the goal's required/optional skills")
def replace_skills(goal_id: uuid.UUID, body: GoalSkillsReplace, current: Current, db: DB, client: Client):
    svc = CareerGoalService(db, current.user)
    goal = svc.replace_skills(goal_id, body.skills, client.ip)
    db.commit()
    db.refresh(goal)
    return svc.serialize(goal)


@router.post("/{goal_id}/make-primary", response_model=GoalOut)
def make_primary(goal_id: uuid.UUID, current: Current, db: DB, client: Client):
    svc = CareerGoalService(db, current.user)
    goal = svc.make_primary(goal_id, client.ip)
    db.commit()
    return svc.serialize(goal)


@router.delete("/{goal_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Delete a goal (its roadmaps are kept)")
def delete_goal(goal_id: uuid.UUID, current: Current, db: DB, client: Client):
    CareerGoalService(db, current.user).delete(goal_id, client.ip)
    db.commit()
