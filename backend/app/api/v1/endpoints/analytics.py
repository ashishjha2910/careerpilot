from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Query

from app.api.deps import DB, AppSettings, Current
from app.schemas.analytics import AnalyticsOut
from app.services.analytics import AnalyticsService

router = APIRouter(tags=["analytics"])


@router.get("/analytics", response_model=AnalyticsOut, summary="Learning and job-search activity for a date range (default: last 30 days)")
def analytics(current: Current, db: DB, settings: AppSettings,
              start: date | None = Query(None, alias="from"), end: date | None = Query(None, alias="to")):
    return AnalyticsService(db, current.user, settings).summary(start, end)
