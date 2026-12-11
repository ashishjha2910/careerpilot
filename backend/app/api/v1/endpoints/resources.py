from __future__ import annotations

import uuid
from typing import Literal

from fastapi import APIRouter, Query, status
from pydantic import Field

from app.api.deps import DB, Client, Current
from app.schemas.common import StrictInput
from app.schemas.learning import CatalogItemOut, Difficulty, LinkCheckOut, ResourceIn, ResourceOut, ResourcePage, ResourceStatus, ResourceType
from app.services.resources import ResourceService, serialize_resource

router = APIRouter(prefix="/resources", tags=["learning hub"])


class ResourceStatePatch(StrictInput):
    status: ResourceStatus | None = None
    bookmarked: bool | None = None
    rating: int | None = Field(default=None, ge=1, le=5)
    clear_rating: bool = False


@router.get("", response_model=ResourcePage, summary="Your resource library, with filters")
def list_resources(
    current: Current, db: DB,
    q: str | None = Query(None, max_length=100), skill_id: uuid.UUID | None = None, goal_id: uuid.UUID | None = None,
    topic: str | None = Query(None, max_length=120), difficulty: Difficulty | None = None, resource_type: ResourceType | None = None,
    free_only: bool = False, status_: ResourceStatus | None = Query(None, alias="status"), bookmarked: bool | None = None,
    sort: Literal["recent", "title", "rating", "status"] = "recent", limit: int = Query(24, ge=1, le=100), offset: int = Query(0, ge=0),
):
    return ResourceService(db, current.user).list(
        q=q, skill_id=skill_id, goal_id=goal_id, topic=topic, difficulty=difficulty, resource_type=resource_type, free_only=free_only,
        status=status_, bookmarked=bookmarked, sort=sort, limit=limit, offset=offset)


@router.get("/catalog", response_model=list[CatalogItemOut], summary="Curated official resources (URLs verified when added)")
def catalog(current: Current, db: DB):
    return ResourceService(db, current.user).catalog()


@router.post("/catalog/{key}", response_model=ResourceOut, status_code=status.HTTP_201_CREATED, summary="Add a curated resource to your library")
def add_from_catalog(key: str, current: Current, db: DB, client: Client):
    r = ResourceService(db, current.user).add_from_catalog(key, client.ip)
    db.commit()
    return serialize_resource(r)


@router.post("", response_model=ResourceOut, status_code=status.HTTP_201_CREATED)
def create_resource(body: ResourceIn, current: Current, db: DB, client: Client):
    r = ResourceService(db, current.user).create(body, client.ip)
    db.commit()
    return serialize_resource(r)


@router.get("/{resource_id}", response_model=ResourceOut)
def get_resource(resource_id: uuid.UUID, current: Current, db: DB):
    return serialize_resource(ResourceService(db, current.user).get(resource_id))


@router.put("/{resource_id}", response_model=ResourceOut)
def update_resource(resource_id: uuid.UUID, body: ResourceIn, current: Current, db: DB, client: Client):
    r = ResourceService(db, current.user).update(resource_id, body, client.ip)
    db.commit()
    return serialize_resource(r)


@router.patch("/{resource_id}", response_model=ResourceOut, summary="Quick updates: status, bookmark, rating")
def patch_resource(resource_id: uuid.UUID, body: ResourceStatePatch, current: Current, db: DB, client: Client):
    r = ResourceService(db, current.user).patch_state(resource_id, status=body.status, bookmarked=body.bookmarked, rating=body.rating,
                                                       clear_rating=body.clear_rating, ip=client.ip)
    db.commit()
    return serialize_resource(r)


@router.post("/{resource_id}/check-link", response_model=LinkCheckOut, summary="Check the URL is still reachable (SSRF-safe)")
def check_resource_link(resource_id: uuid.UUID, current: Current, db: DB):
    result = ResourceService(db, current.user).check(resource_id)
    db.commit()
    return result


@router.delete("/{resource_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resource(resource_id: uuid.UUID, current: Current, db: DB, client: Client):
    ResourceService(db, current.user).delete(resource_id, client.ip)
    db.commit()
