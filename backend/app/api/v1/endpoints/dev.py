"""Development helpers. These routes are only mounted when ENVIRONMENT=development."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import func, select

from app.api.deps import DB, AppSettings, Client, Current
from app.core.errors import ConflictError
from app.database.models import Job
from app.services import audit
from app.services.sample_data import clear_sample_data, load_sample_data

router = APIRouter(prefix="/dev", tags=["development"])


@router.post("/sample-data", summary="Load clearly-labelled sample jobs/applications (development only)")
def load(current: Current, db: DB, settings: AppSettings, client: Client):
    existing = db.scalar(select(func.count()).select_from(Job).where(Job.user_id == current.user.id, Job.is_sample.is_(True)))
    if existing:
        raise ConflictError("Sample data is already loaded. Clear it first.")
    created = load_sample_data(db, settings, current.user.id)
    audit.record(db, "dev.sample_data_loaded", user_id=current.user.id, ip_address=client.ip, details={"jobs": created})
    db.commit()
    return {"jobs_created": created}


@router.delete("/sample-data", summary="Remove all sample data (development only)")
def clear(current: Current, db: DB, client: Client):
    removed = clear_sample_data(db, current.user.id)
    audit.record(db, "dev.sample_data_cleared", user_id=current.user.id, ip_address=client.ip, details={"jobs": removed})
    db.commit()
    return {"jobs_removed": removed}
