from __future__ import annotations

import time
from datetime import UTC, datetime

from fastapi import APIRouter, Response
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app import __version__
from app.api.deps import DB, AppSettings
from app.schemas.system import HealthResponse

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse, summary="Liveness + database connectivity")
def health(db: DB, settings: AppSettings, response: Response) -> HealthResponse:
    started = time.perf_counter()
    revision = None
    try:
        db.execute(text("SELECT 1"))
        revision = db.execute(text("SELECT version_num FROM alembic_version LIMIT 1")).scalar()
        database = {"status": "ok", "latency_ms": round((time.perf_counter() - started) * 1000, 2)}
    except SQLAlchemyError as exc:
        db.rollback()
        # Report the error class only; connection strings must never leak into responses.
        database = {"status": "error", "detail": type(exc).__name__}

    ok = database["status"] == "ok"
    if not ok:
        response.status_code = 503
    return HealthResponse(
        status="ok" if ok else "degraded",
        app=settings.app_name,
        version=__version__,
        environment=settings.environment,
        time=datetime.now(UTC),
        database=database,
        migration_revision=revision,
    )
