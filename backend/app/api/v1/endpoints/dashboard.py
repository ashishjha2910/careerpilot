from __future__ import annotations

from fastapi import APIRouter

from app.api.deps import DB, AppSettings, Current
from app.schemas.dashboard import DashboardSummary
from app.services.dashboard import DashboardService

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary", response_model=DashboardSummary, summary="All Overview page data, computed from the database")
def summary(current: Current, db: DB, settings: AppSettings):
    return DashboardService(db, settings, current.user.id).summary()
