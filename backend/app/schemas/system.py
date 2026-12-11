from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class ComponentHealth(BaseModel):
    status: Literal["ok", "error"]
    latency_ms: float | None = None
    detail: str | None = None


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    app: str
    version: str
    environment: str
    time: datetime
    database: ComponentHealth
    migration_revision: str | None


class IntegrationStatus(BaseModel):
    key: str
    name: str
    kind: str
    # Honest states only. "available" = usable now without credentials (e.g. manual import).
    state: Literal["connected", "not_connected", "not_configured", "planned", "available", "needs_gmail", "error"]
    detail: str
    phase: int | None = None


class IntegrationsResponse(BaseModel):
    integrations: list[IntegrationStatus]
    llm: IntegrationStatus


class SearchHit(BaseModel):
    type: Literal["job", "skill", "page", "goal", "roadmap", "resource", "project", "certification", "interview_question"]
    id: str
    title: str
    subtitle: str | None = None
    url: str


class SearchResponse(BaseModel):
    query: str
    results: list[SearchHit]


class ActivityItem(BaseModel):
    id: uuid.UUID
    action: str
    title: str
    entity_type: str | None
    created_at: datetime
