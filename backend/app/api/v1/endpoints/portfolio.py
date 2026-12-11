from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Query, status

from app.api.deps import DB, AppSettings, Client, Current
from app.schemas.portfolio import (
    CertificationIn,
    CertificationOut,
    CertificationPage,
    CertStatus,
    PortfolioSummary,
    ProjectCategory,
    ProjectIn,
    ProjectOut,
    ProjectPage,
    ProjectStatus,
    VerificationIn,
)
from app.services.portfolio import PortfolioService

router = APIRouter(tags=["projects & certifications"])


def _svc(db, current, settings) -> PortfolioService:
    return PortfolioService(db, current.user, settings)


@router.get("/portfolio/summary", response_model=PortfolioSummary, summary="Counts for the Projects & Certifications page")
def summary(current: Current, db: DB, settings: AppSettings):
    return _svc(db, current, settings).summary()


# ---------------------------------------------------------------- projects
@router.get("/projects", response_model=ProjectPage, summary="Your projects, with search, filters and pagination")
def list_projects(
    current: Current, db: DB, settings: AppSettings,
    q: str | None = Query(None, max_length=100), status_: ProjectStatus | None = Query(None, alias="status"),
    category: ProjectCategory | None = None, featured: bool | None = None, skill_id: uuid.UUID | None = None,
    sort: Literal["featured", "recent", "name", "start_date", "completion_date"] = "featured",
    limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
):
    return _svc(db, current, settings).list_projects(q=q, status=status_, category=category, featured=featured,
                                                     skill_id=skill_id, sort=sort, limit=limit, offset=offset)


@router.post("/projects", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(body: ProjectIn, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = _svc(db, current, settings)
    p = svc.create_project(body, client.ip)
    db.commit()
    return svc.serialize_project(p)


@router.get("/projects/{project_id}", response_model=ProjectOut)
def get_project(project_id: uuid.UUID, current: Current, db: DB, settings: AppSettings):
    svc = _svc(db, current, settings)
    return svc.serialize_project(svc.get_project(project_id))


@router.put("/projects/{project_id}", response_model=ProjectOut)
def update_project(project_id: uuid.UUID, body: ProjectIn, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = _svc(db, current, settings)
    p = svc.update_project(project_id, body, client.ip)
    db.commit()
    db.refresh(p)
    return svc.serialize_project(p)


@router.delete("/projects/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: uuid.UUID, current: Current, db: DB, settings: AppSettings, client: Client):
    _svc(db, current, settings).delete_project(project_id, client.ip)
    db.commit()


# ---------------------------------------------------------------- certifications
@router.get("/certifications", response_model=CertificationPage, summary="Your certifications, with search, filters and pagination")
def list_certifications(
    current: Current, db: DB, settings: AppSettings,
    q: str | None = Query(None, max_length=100), status_: CertStatus | None = Query(None, alias="status"),
    verified: bool | None = None, skill_id: uuid.UUID | None = None,
    sort: Literal["recent", "name", "issue_date", "expiry_date"] = "recent",
    limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
):
    return _svc(db, current, settings).list_certifications(q=q, status=status_, verified=verified, skill_id=skill_id,
                                                           sort=sort, limit=limit, offset=offset)


@router.post("/certifications", response_model=CertificationOut, status_code=status.HTTP_201_CREATED)
def create_certification(body: CertificationIn, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = _svc(db, current, settings)
    c = svc.create_certification(body, client.ip)
    db.commit()
    return svc.serialize_certification(c)


@router.get("/certifications/{cert_id}", response_model=CertificationOut)
def get_certification(cert_id: uuid.UUID, current: Current, db: DB, settings: AppSettings):
    svc = _svc(db, current, settings)
    return svc.serialize_certification(svc.get_certification(cert_id))


@router.put("/certifications/{cert_id}", response_model=CertificationOut)
def update_certification(cert_id: uuid.UUID, body: CertificationIn, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = _svc(db, current, settings)
    c = svc.update_certification(cert_id, body, client.ip)
    db.commit()
    db.refresh(c)
    return svc.serialize_certification(c)


@router.put("/certifications/{cert_id}/verification", response_model=CertificationOut,
            summary="Record that you have (or have not) verified this credential yourself")
def set_verification(cert_id: uuid.UUID, body: VerificationIn, current: Current, db: DB, settings: AppSettings, client: Client):
    svc = _svc(db, current, settings)
    c = svc.set_verification(cert_id, body.is_verified, body.note, client.ip)
    db.commit()
    return svc.serialize_certification(c)


@router.delete("/certifications/{cert_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_certification(cert_id: uuid.UUID, current: Current, db: DB, settings: AppSettings, client: Client):
    _svc(db, current, settings).delete_certification(cert_id, client.ip)
    db.commit()
