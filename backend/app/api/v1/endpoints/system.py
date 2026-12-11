from __future__ import annotations

from fastapi import APIRouter, Query
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy import select

from app.api.deps import DB, AppSettings, Client, Current
from app.database.models import AuditLog
from app.integrations.registry import integration_statuses
from app.schemas.system import ActivityItem, IntegrationsResponse, SearchResponse
from app.services import audit
from app.services.audit import ACTION_TITLES
from app.services.export import export_user_data
from app.services.search import global_search

router = APIRouter(tags=["system"])


@router.get("/integrations/status", response_model=IntegrationsResponse, summary="Real connection state of every source")
def integrations_status(current: Current, db: DB, settings: AppSettings):
    return integration_statuses(db, settings, current.user.id)


@router.get("/search", response_model=SearchResponse, summary="Global search across pages, jobs and skills")
def search(current: Current, db: DB, q: str = Query(..., min_length=1, max_length=100)):
    return {"query": q, "results": global_search(db, current.user.id, q)}


@router.get("/activity", response_model=list[ActivityItem], summary="Recent account activity (notification center)")
def activity(current: Current, db: DB, limit: int = Query(20, ge=1, le=100)):
    rows = db.scalars(
        select(AuditLog).where(AuditLog.user_id == current.user.id).order_by(AuditLog.created_at.desc()).limit(limit)
    )
    return [
        {"id": r.id, "action": r.action, "entity_type": r.entity_type, "created_at": r.created_at,
         "title": ACTION_TITLES.get(r.action, r.action.replace(".", " ").replace("_", " ").capitalize())}
        for r in rows
    ]


@router.get("/export", summary="Download all your data as JSON (backup). Secrets are excluded.")
def export(current: Current, db: DB, client: Client):
    payload = export_user_data(db, current.user)
    audit.record(db, "data.export", user_id=current.user.id, ip_address=client.ip, details=payload["counts"])
    db.commit()
    stamp = payload["exported_at"].strftime("%Y%m%d-%H%M%S")
    return JSONResponse(jsonable_encoder(payload), headers={"Content-Disposition": f'attachment; filename="careerpilot-export-{stamp}.json"'})
